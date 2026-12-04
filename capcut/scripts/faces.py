"""Face framing for talking-head clips: where the face is in each main-track piece (Apple Vision, faces.swift), and
the clip scale and position that put it at a set height and size on the canvas.

    python faces.py "Project name"                  # median face box per main-track piece

    import faces, statistics
    found = faces.boxes(folder)                      # per main-track segment: [(source seconds, (x, y, w, h)), ...]
    box = [statistics.median(v) for v in zip(*(b for _, b in found[i]))]
    s, tx, ty = faces.frame(box, mat["width"], mat["height"], W, H, face_h=0.125, face_top=0.27)
    seg["clip"]["scale"] = {"x": s, "y": s}; seg["clip"]["transform"] = {"x": tx, "y": ty}

Boxes are fractions of the picture (origin top-left) from frames every ~0.5 s of each piece's source range. A piece
cut into parts: take the samples inside each part's source range. Someone walking in or turning away: take the
samples after they settle. A punch-in is the same call with a bigger face_h.
"""
import json, os, re, statistics, subprocess, sys, tempfile

ROOT = os.environ.get("CAPCUT_ROOT") or os.path.expanduser("~/Movies/CapCut/User Data/Projects/com.lveditor.draft")   # CAPCUT_ROOT: a stage (capcut.py)
HERE = os.path.dirname(os.path.abspath(__file__))


def boxes(folder, every=0.5):
    """Face boxes per main-track segment, in track order; frames without a face are left out."""
    d = json.load(open(f"{folder}/draft_info.json", encoding="utf-8"))
    mats = {m["id"]: m for m in d["materials"]["videos"]}
    segs = next(t for t in d["tracks"] if t["type"] == "video")["segments"]
    tmp, jobs = tempfile.mkdtemp(), []
    for i, s in enumerate(segs):
        p = re.sub(r"##_draftpath_placeholder_[^#]+_##", folder, mats[s["material_id"]].get("path", ""))
        if not os.path.exists(p):                         # compound clip or missing file: no samples
            continue
        src = s["source_timerange"]
        n = max(2, int(src["duration"] / 1e6 / every))
        for k in range(n):
            t = (src["start"] + src["duration"] * (k + 0.5) / n) / 1e6
            jpg = f"{tmp}/{i:03d}_{k:03d}.jpg"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", p, "-frames:v", "1", "-vf", "scale=540:-1", jpg])
            jobs.append((i, t, jpg))
    out = subprocess.run(["swift", f"{HERE}/faces.swift", *(j for _, _, j in jobs)], capture_output=True, text=True, check=True).stdout
    found = {p: tuple(map(float, v)) for p, *v in (line.split() for line in out.splitlines()) if len(v) == 4}
    res = [[] for _ in segs]
    for i, t, jpg in jobs:
        if jpg in found:
            res[i].append((t, found[jpg]))
    return res


def frame(box, src_w, src_h, W, H, face_h, face_top):
    """(scale, x, y) for clip.scale / clip.transform that make the face face_h of the canvas height, its top at
    face_top (fractions, from the top) and centred across. Scale 1.0 = picture fitted into the canvas (format.md)."""
    x, y, w, h = box
    fit = min(W / src_w, H / src_h)
    pw, ph = src_w * fit / W, src_h * fit / H            # picture size at scale 1, fractions of the canvas
    s = face_h / (h * ph)
    tx = -2 * s * (x + w / 2 - 0.5) * pw
    ty = 2 * (0.5 + s * (y - 0.5) * ph - face_top)
    # stop where an edge of the picture would show; a picture that cannot cover the canvas anyway is not held back
    clamp = lambda t, lim: max(-lim, min(lim, t)) if lim >= 0 else t
    return s, clamp(tx, s * pw - 1), clamp(ty, s * ph - 1)


if __name__ == "__main__":
    folder = f"{ROOT}/{sys.argv[1]}"
    segs = next(t for t in json.load(open(f"{folder}/draft_info.json", encoding="utf-8"))["tracks"] if t["type"] == "video")["segments"]
    for i, (s, found) in enumerate(zip(segs, boxes(folder))):
        med = [round(statistics.median(v), 4) for v in zip(*(b for _, b in found))] if found else None
        print(f"{i:3d}  {s['target_timerange']['start'] / 1e6:7.2f}s  faces {len(found):2d}  median x y w h {med}")
