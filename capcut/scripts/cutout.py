"""Background removal ("Remove background") on video clips, written from outside CapCut: reference/cutout-background.md.

    python cutout.py "<project>" [--own]     CapCut closed

A clip to cut out has `matting.flag` 3 on its video material (box ticked). CapCut computes the mask into
<project>/matting/<folder>/2/ when it opens the project, but leaves `matting.path` empty, so nothing is cut out
until the path is written. This script:
  - links every clip with flag 3 and an empty path to a folder CapCut computed that covers the clip's source range;
  - with --own, writes the masks itself for the clips left (Apple Vision, fgmask.swift; slightly less exact than
    CapCut's, needs no CapCut step);
  - then checks every flag-3 clip: folder exists, frame list = mask files, the range covers the clip.
"""
import glob, hashlib, json, os, re, shutil, subprocess, sys, tempfile
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import capcut

PH = re.compile(r"##_draftpath_placeholder_[^#]+_##")
HERE = os.path.dirname(os.path.abspath(__file__))


def clips(d):
    """(segment, video material) for every clip whose material has background removal ticked."""
    mats = {m["id"]: m for m in d["materials"]["videos"]}
    return [(s, mats[s["material_id"]]) for t in d["tracks"] if t["type"] == "video" for s in t["segments"]
            if s["material_id"] in mats and (mats[s["material_id"]].get("matting") or {}).get("flag") == 3]


def src_range(s):
    return s["source_timerange"]["start"], s["source_timerange"]["start"] + s["source_timerange"]["duration"]   # µs


def placeholder(d, dst):
    """The draft-path prefix CapCut uses in this project's media paths (or the folder itself)."""
    m = next((PH.search(v["path"]) for v in d["materials"]["videos"] if PH.search(v.get("path", ""))), None)
    return m.group(0) if m else dst


def cache(folder):
    """(frame times µs, covered range) of a matting folder, or None."""
    try:
        mocf = json.load(open(f"{folder}/2/mocf")); r = json.load(open(f"{folder}/2/matting_result.json"))["result_time_range"][0]
        return [int(x) for x in mocf["data"].split(",") if x.strip()], (r["start"], r["end"])   # CapCut ends the list with ","
    except (OSError, ValueError, KeyError, IndexError):
        return None


def own_masks(src, a, b, out):
    """Masks for the source frames in [a, b] µs into out/2 in CapCut's layout: mask/<µs> raw 8 bit at 448x256 (16:9;
    CapCut's own size), maskinfo/<µs> bounding box, mocf frame list, matting_result.json covered range."""
    a, b = a / 1e6 - 0.1, b / 1e6 + 0.1
    r = subprocess.run(["ffprobe", "-v", "error", "-read_intervals", f"{max(0, a - 3)}%{b + 1}", "-select_streams", "v:0",
                        "-show_entries", "frame=pts_time:stream=width,height", "-of", "csv=p=0", src], capture_output=True, text=True).stdout
    T = sorted({float(x) for x in re.findall(r"\d+\.\d+", r)}); T = [t for t in T if a - 1e-4 <= t < b]
    w, h = map(int, re.search(r"^(\d+),(\d+)$", r, re.M).groups()) if re.search(r"^(\d+),(\d+)$", r, re.M) else (16, 9)
    size = (448, 256) if w >= h else (256, 448)                       # ponytail: portrait size not seen in CapCut yet
    tmp = tempfile.mkdtemp()
    subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-copyts", "-i", src, "-fps_mode", "passthrough",
                    "-vf", "scale=1920:-2" if w >= h else "scale=-2:1920", f"{tmp}/%06d.png"], check=True)
    frames = sorted(glob.glob(f"{tmp}/*.png"))
    assert len(frames) == len(T), f"{len(frames)} frames extracted, {len(T)} in the source range"
    subprocess.run(["swift", f"{HERE}/fgmask.swift", tmp, *frames], check=True, capture_output=True)
    shutil.rmtree(out, ignore_errors=True); os.makedirs(f"{out}/2/mask"); os.makedirs(f"{out}/2/maskinfo")
    us = [round(t * 1e6) for t in T]
    for f, u in zip(frames, us):
        m = np.asarray(Image.open(f[:-4] + ".pgm").convert("L").resize(size, Image.BILINEAR))
        open(f"{out}/2/mask/{u}", "wb").write(m.tobytes())
        ys, xs = np.nonzero(m > 127)
        bb = ({"left": xs.min() / size[0], "top": ys.min() / size[1], "right": (xs.max() + 1) / size[0], "bottom": (ys.max() + 1) / size[1]}
              if len(xs) else {"left": 0, "top": 0, "right": 0, "bottom": 0})
        open(f"{out}/2/maskinfo/{u}", "w").write(json.dumps({"boundingBox": dict(bb, width=size[0], height=size[1])}, indent="\t"))
    open(f"{out}/2/mocf", "w").write(json.dumps({"desc": {"num": len(us)}, "data": ",".join(map(str, us))}, indent="\t"))
    open(f"{out}/2/matting_result.json", "w").write(json.dumps({"result_time_range": [{"end": us[-1], "start": us[0]}]}, separators=(",", ":")))
    shutil.rmtree(tmp)
    return len(us)


def check(d, dst):
    """Problems with the flag-3 clips (empty list = all linked and covered)."""
    bad = []
    for s, m in clips(d):
        a, b = src_range(s); c = cache(PH.sub(dst, m["matting"]["path"])) if m["matting"]["path"] else None
        if not c: bad.append((s["target_timerange"]["start"] / 1e6, "no mask linked")); continue
        n = len(os.listdir(f"{PH.sub(dst, m['matting']['path'])}/2/mask"))
        if n != len(c[0]): bad.append((s["target_timerange"]["start"] / 1e6, f"{n} masks, {len(c[0])} listed"))
        if not (c[1][0] <= a + 40000 and b - 40000 <= c[1][1]): bad.append((s["target_timerange"]["start"] / 1e6, "range does not cover the clip"))
    return bad


def main(name, own=False):
    dst = f"{capcut.ROOT}/{name}"; d = capcut.load(dst); ph = placeholder(d, dst)
    folders = {f: cache(f) for f in glob.glob(f"{dst}/matting/*")}
    changed = 0
    for s, m in clips(d):
        if m["matting"]["path"]: continue
        a, b = src_range(s); src = PH.sub(dst, m["path"])
        hit = next((f for f, c in folders.items() if c and c[1][0] <= a + 40000 and b - 40000 <= c[1][1]), None)
        if not hit and own:
            hit = f"{dst}/matting/{hashlib.md5(f'{src}{a}{b}'.encode()).hexdigest()}"
            print(f"  own masks at {s['target_timerange']['start'] / 1e6:.2f} s:", own_masks(src, a, b, hit), "frames")
        if hit:
            m["matting"]["path"] = f"{ph}/matting/{os.path.basename(hit)}"; changed += 1
    if changed: capcut.save(dst, d)
    bad = check(d, dst)
    print(f"{len(clips(d))} clips with background removal, {changed} linked now; problems: {bad or 'none'}")
    return bad


if __name__ == "__main__":
    main(sys.argv[1], "--own" in sys.argv)
