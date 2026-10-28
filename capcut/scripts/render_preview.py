"""Rough preview of a saved CapCut project, rendered from its draft_info.json without CapCut.

    python render_preview.py "Project name" OUT.mp4 [--transcribe]

Renders the main video track (cuts, scale, position) and the video tracks above it (B-roll, cards, stills: timing,
scale, position) at a third of the canvas size, so timing and framing can be checked from outside. Sound: the main
track's own where a piece is not muted; if every piece is muted, the longest audio track (a voice laid on its own
track; the first audio track is often music or a sound effect). A piece without a file (a compound clip) is black and
silent, a missing file is named and skipped. Not rendered: keyframes, masks, transitions, effects, captions, sound effects.
--transcribe runs Whisper over the result: a word clipped by a cut shows up as a missing or garbled word.
"""
import json, os, re, subprocess, sys

ROOT = os.path.expanduser("~/Movies/CapCut/User Data/Projects/com.lveditor.draft")


def main(name, out, transcribe=False):
    d = json.load(open(f"{ROOT}/{name}/draft_info.json"))
    W, H = d["canvas_config"]["width"], d["canvas_config"]["height"]
    w3, h3 = W // 3 // 2 * 2, H // 3 // 2 * 2
    mats = {m["id"]: m for v in d["materials"].values() if isinstance(v, list) for m in v if isinstance(m, dict) and "id" in m}
    path = lambda m: re.sub(r"##_draftpath_placeholder_[^#]+_##", f"{ROOT}/{name}", m.get("path", ""))   # media in the project folder
    missing = set()

    def has_file(m):
        if m.get("path") and not os.path.exists(path(m)):
            missing.add(path(m))
        return bool(m.get("path")) and os.path.exists(path(m))

    def box(s, m):                                              # picture size and top-left corner on the canvas, px
        sc, tr = s["clip"]["scale"]["x"], s["clip"]["transform"]
        fit = min(W / m["width"], H / m["height"])
        wd, hd = sc * m["width"] * fit, sc * m["height"] * fit
        return wd, hd, W / 2 * (1 + tr["x"]) - wd / 2, H / 2 * (1 - tr["y"]) - hd / 2

    vtracks = [t for t in d["tracks"] if t["type"] == "video"]
    video = vtracks[0]["segments"]
    sound = [has_file(m) and m.get("has_audio") and s.get("volume", 1) > 0.01 for s in video for m in [mats[s["material_id"]]]]
    own = any(sound)
    args, fc, n = [], "", 0
    for k, s in enumerate(video):
        m = mats[s["material_id"]]
        du = s["target_timerange"]["duration"] / 1e6
        if has_file(m):
            w, h = m["width"], m["height"]
            wd, hd, x0, y0 = box(s, m)
            still = m.get("type") == "photo"                    # one frame: loop it for the whole piece
            args += ([] if still else ["-ss", f"{s['source_timerange']['start'] / 1e6:.3f}", "-t", f"{du:.3f}"]) + ["-i", path(m)]
            fc += (f"[{n}:v]{'loop=-1:1:0,setpts=N/30/TB,' if still else ''}crop={W / wd * w:.0f}:{H / hd * h:.0f}:{-x0 / wd * w:.0f}:{-y0 / hd * h:.0f},"
                   f"scale={w3}:{h3},fps=30,setsar=1,trim=duration={du:.3f},setpts=PTS-STARTPTS[v{k}];")
            n += 1
        else:
            fc += f"color=c=black:s={w3}x{h3}:r=30:d={du:.3f},setsar=1[v{k}];"
        if own:
            fc += (f"[{n - 1}:a]atrim=duration={du:.3f},asetpts=PTS-STARTPTS," if sound[k] else f"aevalsrc=0:d={du:.3f},") + \
                  f"aformat=sample_rates=48000:channel_layouts=stereo[a{k}];"
    nv = len(video)
    fc += "".join(f"[v{k}]" for k in range(nv)) + f"concat=n={nv}:v=1:a=0[v];"
    if own:
        fc += "".join(f"[a{k}]" for k in range(nv)) + f"concat=n={nv}:v=0:a=1[a];"
    else:
        audio = max((t["segments"] for t in d["tracks"] if t["type"] == "audio"), key=lambda ss: sum(s["target_timerange"]["duration"] for s in ss))
        for j, s in enumerate(audio):
            du = s["source_timerange"]["duration"] / 1e6
            args += ["-ss", f"{s['source_timerange']['start'] / 1e6:.3f}", "-t", f"{du:.3f}", "-i", path(mats[s["material_id"]])]
            fc += f"[{n}:a]atrim=duration={du:.3f},asetpts=PTS-STARTPTS,aformat=sample_rates=48000:channel_layouts=stereo[t{j}];"
            n += 1
        fc += "".join(f"[t{j}]" for j in range(len(audio))) + f"concat=n={len(audio)}:v=0:a=1[a];"
    last = "v"
    for t in vtracks[1:]:                                       # tracks above the main one, bottom to top
        for s in t["segments"]:
            m = mats[s["material_id"]]
            if not has_file(m):
                continue
            wd, hd, x0, y0 = box(s, m)
            du = s["target_timerange"]["duration"] / 1e6
            still = m.get("type") == "photo"                    # a still repeats its one frame (any image format)
            args += ([] if still else ["-ss", f"{s['source_timerange']['start'] / 1e6:.3f}", "-t", f"{du:.3f}"]) + ["-i", path(m)]
            fc += (f"[{n}:v]{'loop=-1:1:0,setpts=N/30/TB,' if still else ''}trim=duration={du:.3f},"
                   f"scale={wd / 3 // 2 * 2:.0f}:{hd / 3 // 2 * 2:.0f},fps=30,setsar=1,"
                   f"setpts=PTS-STARTPTS+{s['target_timerange']['start'] / 1e6:.3f}/TB[o{n}];"
                   f"[{last}][o{n}]overlay={x0 / 3:.0f}:{y0 / 3:.0f}:eof_action=pass[w{n}];")
            last = f"w{n}"
            n += 1
    for p in sorted(missing):
        print("missing, not rendered:", p)
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args, "-filter_complex", fc.rstrip(";"), "-map", f"[{last}]", "-map", "[a]",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "28", "-c:a", "aac", out], check=True)
    if transcribe:
        import mlx_whisper
        wav = out + ".wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", out, "-vn", "-ac", "1", "-ar", "16000", wav], check=True)
        r = mlx_whisper.transcribe(wav, path_or_hf_repo="mlx-community/whisper-large-v3-turbo")
        os.remove(wav)
        print(r["text"].strip())


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], "--transcribe" in sys.argv)
