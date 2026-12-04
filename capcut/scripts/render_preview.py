"""Rough preview of a saved CapCut project, rendered from its draft_info.json without CapCut.

    python render_preview.py "Project name" OUT.mp4 [--transcribe] [--captions] [--mix]

Renders the main video track (cuts, scale, position) and the video tracks above it (B-roll, cards, stills: timing,
scale, position) at a third of the canvas size, so timing and framing can be checked from outside. Sound: the voice
as CapCut plays it, every piece at its place on the timeline (mixdown.py: the clips' own sound unless muted or
separated, separated sound, voice-overs); everything when no voice is found. A piece without a file (a compound
clip) is black, a missing file is named and skipped. A material's crop is applied. Not rendered: keyframes, masks,
transitions, effects, text animations. At third size a piece can lose its last frame (a one-frame flash of what is below).
--transcribe runs Whisper over the result: a word clipped by a cut shows up as a missing or garbled word.
--captions draws the text tracks: text, font file, colour, size and position from the project (first style only;
no letter spacing, stroke or shadow).
--mix plays every sound, music and sound effects too.
"""
import json, os, re, shutil, subprocess, sys, tempfile
import capcut, mixdown

ROOT = os.environ.get("CAPCUT_ROOT") or os.path.expanduser("~/Movies/CapCut/User Data/Projects/com.lveditor.draft")   # CAPCUT_ROOT: a stage (capcut.py)


def main(name, out, transcribe=False, captions=False, mix=False):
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

    def crop(m):                                                # the material's crop (corners 0..1 of the source): px size, ffmpeg filter
        c = m.get("crop") or {}
        x0, y0, x1, y1 = (c.get(k, v) for k, v in (("upper_left_x", 0), ("upper_left_y", 0), ("lower_right_x", 1), ("lower_right_y", 1)))
        w, h = m["width"] * (x1 - x0), m["height"] * (y1 - y0)
        return w, h, f"crop={w:.0f}:{h:.0f}:{m['width'] * x0:.0f}:{m['height'] * y0:.0f}," if (x0, y0, x1, y1) != (0, 0, 1, 1) else ""

    def box(s, m):                                              # picture size and top-left corner on the canvas, px
        sc, tr = s["clip"]["scale"]["x"], s["clip"]["transform"]
        w, h, _ = crop(m)
        fit = min(W / w, H / h)
        wd, hd = sc * w * fit, sc * h * fit
        return wd, hd, W / 2 * (1 + tr["x"]) - wd / 2, H / 2 * (1 - tr["y"]) - hd / 2

    vtracks = [t for t in d["tracks"] if t["type"] == "video"]
    video = vtracks[0]["segments"]
    args, fc, n = [], "", 0
    for k, s in enumerate(video):
        m = mats[s["material_id"]]
        du = s["target_timerange"]["duration"] / 1e6
        if has_file(m):
            w, h, cf = crop(m)
            wd, hd, x0, y0 = box(s, m)
            still = m.get("type") == "photo"                    # one frame: loop it for the whole piece
            args += ([] if still else ["-ss", f"{s['source_timerange']['start'] / 1e6:.3f}", "-t", f"{du:.3f}"]) + ["-i", path(m)]
            fc += (f"[{n}:v]{'loop=-1:1:0,setpts=N/30/TB,' if still else ''}{cf}crop={W / wd * w:.0f}:{H / hd * h:.0f}:{-x0 / wd * w:.0f}:{-y0 / hd * h:.0f},"
                   f"scale={w3}:{h3},fps=30,setsar=1,trim=duration={du:.3f},setpts=PTS-STARTPTS[v{k}];")
            n += 1
        else:
            fc += f"color=c=black:s={w3}x{h3}:r=30:d={du:.3f},setsar=1[v{k}];"
    nv = len(video)
    fc += "".join(f"[v{k}]" for k in range(nv)) + f"concat=n={nv}:v=1:a=0[v];"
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
            fc += (f"[{n}:v]{'loop=-1:1:0,setpts=N/30/TB,' if still else ''}{crop(m)[2]}trim=duration={du:.3f},"
                   f"scale={wd / 3 // 2 * 2:.0f}:{hd / 3 // 2 * 2:.0f},fps=30,setsar=1,"
                   f"setpts=PTS-STARTPTS+{s['target_timerange']['start'] / 1e6:.3f}/TB[o{n}];"
                   f"[{last}][o{n}]overlay={x0 / 3:.0f}:{y0 / 3:.0f}:eof_action=pass[w{n}];")
            last = f"w{n}"
            n += 1
    if captions:                                                # one drawtext per text segment, fonts copied to plain paths
        tmp, fonts, dt = tempfile.mkdtemp(), {}, []
        texts = {m["id"]: m for m in d["materials"].get("texts", [])}
        for m in d["materials"].get("text_templates", []):     # a caption template points to its text material
            r = next((r["text_material_id"] for r in m.get("text_info_resources", []) if r.get("text_material_id") in texts), None)
            if r:
                texts[m["id"]] = texts[r]
        for s in (s for t in d["tracks"] if t["type"] == "text" for s in t["segments"]):
            c = json.loads(texts[s["material_id"]]["content"])
            st = c["styles"][0]
            fp = path(st.get("font", {}))
            if not os.path.exists(fp):
                missing.add(fp or f"font of '{c['text']}'")
                continue
            if fp not in fonts:
                fonts[fp] = f"{tmp}/f{len(fonts)}{os.path.splitext(fp)[1]}"
                shutil.copy(fp, fonts[fp])
            tf = f"{tmp}/t{len(dt)}.txt"
            open(tf, "w", encoding="utf-8").write(c["text"])
            rgb = st.get("fill", {}).get("content", {}).get("solid", {}).get("color", [1, 1, 1])
            a, tr = s["target_timerange"]["start"] / 1e6, s["clip"]["transform"]
            em = 0.00573 * W * st["size"] * s["clip"]["scale"]["x"] / capcut.typo_height(fp) / 3   # format.md: Text captions
            dt.append(f"drawtext=fontfile={fonts[fp]}:textfile={tf}:expansion=none:fontsize={em:.1f}:"
                      f"fontcolor=0x{''.join(f'{round(v * 255):02X}' for v in rgb[:3])}:"
                      f"x={w3 / 2 * (1 + tr['x']):.0f}-text_w/2:y={h3 / 2 * (1 - tr['y']):.0f}-text_h/2:"
                      f"enable='between(t,{a:.3f},{a + s['target_timerange']['duration'] / 1e6:.3f})'")
        if dt:
            fc += f"[{last}]" + ",".join(dt) + "[cap];"
            last = "cap"
    st = mixdown.stems(d, f"{ROOT}/{name}")
    pieces = st["voice"] if st["voice"] and not mix else [x for v in st.values() for x in v]
    wav = tempfile.mktemp(suffix=".wav")
    if pieces:
        mixdown.render(pieces, d["duration"], wav)
        args += ["-i", wav]
    else:                                                       # a project without any sound
        args += ["-f", "lavfi", "-t", f"{d['duration'] / 1e6:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
    print("sound:", "voice" if pieces is st["voice"] else "everything", f"({len(pieces)} pieces)")
    for p in sorted(missing):
        print("missing, not rendered:", p)
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args, "-filter_complex", fc.rstrip(";"), "-map", f"[{last}]", "-map", f"{n}:a",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "28", "-c:a", "aac", out], check=True)
    if pieces:
        os.remove(wav)
    if transcribe:
        import mlx_whisper
        wav = out + ".wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", out, "-vn", "-ac", "1", "-ar", "16000", wav], check=True)
        r = mlx_whisper.transcribe(wav, path_or_hf_repo="mlx-community/whisper-large-v3-turbo")
        os.remove(wav)
        print(r["text"].strip())


if __name__ == "__main__":
    a = sys.argv
    main(a[1], a[2], "--transcribe" in a, "--captions" in a, "--mix" in a)
