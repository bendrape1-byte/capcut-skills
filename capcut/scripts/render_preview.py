"""Rough preview of a saved CapCut project, rendered from its draft_info.json without CapCut.

    python render_preview.py "Project name" OUT.mp4 [--transcribe]

Renders the main video track (cuts, scale, position) at a third of the canvas size with the first audio track, so timing and
framing can be checked from outside. Not rendered: transitions, effects, captions, sound effects.
--transcribe runs Whisper over the result: a word clipped by a cut shows up as a missing or garbled word.
"""
import json, os, subprocess, sys

ROOT = os.path.expanduser("~/Movies/CapCut/User Data/Projects/com.lveditor.draft")


def main(name, out, transcribe=False):
    d = json.load(open(f"{ROOT}/{name}/draft_info.json"))
    W, H = d["canvas_config"]["width"], d["canvas_config"]["height"]
    mats = {m["id"]: m for v in d["materials"].values() if isinstance(v, list) for m in v if isinstance(m, dict) and "id" in m}
    video = next(t for t in d["tracks"] if t["type"] == "video")["segments"]
    audio = next(t for t in d["tracks"] if t["type"] == "audio")["segments"]
    args, fc, n = [], "", 0
    for s in video:
        m = mats[s["material_id"]]
        w, h, sc, tr = m["width"], m["height"], s["clip"]["scale"]["x"], s["clip"]["transform"]
        fit = min(W / w, H / h)
        wd, hd = sc * w * fit, sc * h * fit                     # picture size on the canvas, px
        cx, cy = W / 2 * (1 + tr["x"]), H / 2 * (1 - tr["y"])
        du = s["target_timerange"]["duration"] / 1e6
        args += ["-ss", f"{s['source_timerange']['start'] / 1e6:.3f}", "-t", f"{du:.3f}", "-i", m["path"]]
        fc += (f"[{n}:v]crop={W / wd * w:.0f}:{H / hd * h:.0f}:{(wd / 2 - cx) / wd * w:.0f}:{(hd / 2 - cy) / hd * h:.0f},"
               f"scale={W // 3 // 2 * 2}:{H // 3 // 2 * 2},fps=30,setsar=1,trim=duration={du:.3f},setpts=PTS-STARTPTS[v{n}];")
        n += 1
    nv = n
    for s in audio:
        du = s["source_timerange"]["duration"] / 1e6
        args += ["-ss", f"{s['source_timerange']['start'] / 1e6:.3f}", "-t", f"{du:.3f}", "-i", mats[s["material_id"]]["path"]]
        fc += f"[{n}:a]atrim=duration={du:.3f},asetpts=PTS-STARTPTS[a{n}];"
        n += 1
    fc += "".join(f"[v{i}]" for i in range(nv)) + f"concat=n={nv}:v=1:a=0[v];"
    fc += "".join(f"[a{i}]" for i in range(nv, n)) + f"concat=n={n - nv}:v=0:a=1[a]"
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args, "-filter_complex", fc, "-map", "[v]", "-map", "[a]",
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
