"""Approved clips -> one CapCut project per clip, trimmed straight out of the original file. Nothing is exported.

~/.claude/capcut/.venv/bin/python make_projects.py JOB_DIR [--seed NAME]

Each project is a copy of the seed (an empty project made in CapCut: "1022" is 16:9 1920x1080) with one main-track
segment: the original file, source_timerange = the clip's in and out point. The whole file stays linked, so the
editor can drag either end out again in CapCut. CapCut must be closed.
"""
import copy, json, os, re, subprocess, sys, uuid
from pathlib import Path

sys.path.insert(0, os.path.expanduser("~/.claude/skills/capcut/scripts"))
import capcut

SEED = "1022"
TEMPLATE = json.load(open(Path(__file__).with_name("raw_clip.json"), encoding="utf-8"))


def probe(src):
    out = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
                     "stream=codec_type,width,height:format=duration", "-of", "json", str(src)]))
    v = next(s for s in out["streams"] if s["codec_type"] == "video")
    return v["width"], v["height"], int(float(out["format"]["duration"]) * 1e6), \
        any(s["codec_type"] == "audio" for s in out["streams"])


def link_source(src, dst):
    """CapCut's sandbox only opens files in folders it was shown, so the source goes into the project folder as a
    hard link: same file, no extra disk space. On another drive a hard link is impossible; then the original path
    is used and CapCut may ask to relink it."""
    p = Path(dst) / "Resources" / "source" / src.name
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(src, p)
        return p
    except OSError:
        return src


def build(name, src, start, end, seed=SEED):
    dst = capcut.copy_project(seed, name)
    d = capcut.load(dst)
    assert not d["tracks"], f"seed '{seed}' must be an empty project"
    w, h, dur, audio = probe(src)
    t = copy.deepcopy(TEMPLATE)

    v = t["video"]
    v.update(id=capcut.new_id(), path=str(link_source(src, dst)), material_name=src.name, duration=dur,
             width=w, height=h, has_audio=audio, unique_id=uuid.uuid4().hex, local_material_id=str(uuid.uuid4()))
    d["materials"]["videos"] = [v]
    refs = []
    for kind, m in t["helpers"]:
        m["id"] = capcut.new_id()
        d["materials"].setdefault(kind, []).append(m)
        refs.append(m["id"])

    a = capcut.us(start)
    length = min(capcut.us(end), dur) - a
    seg = t["segment"]
    seg.update(id=capcut.new_id(), material_id=v["id"], extra_material_refs=refs,
               source_timerange={"start": a, "duration": length}, target_timerange={"start": 0, "duration": length})
    d["tracks"] = [dict(t["track"], id=capcut.new_id(), segments=[seg])]
    d["duration"] = length

    mp = f"{dst}/draft_meta_info.json"
    meta = json.load(open(mp, encoding="utf-8"))
    meta["tm_duration"] = length
    json.dump(meta, open(mp, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    capcut.save(dst, d)
    return dst


def main():
    job = Path(sys.argv[1]).expanduser().resolve()
    seed = sys.argv[sys.argv.index("--seed") + 1] if "--seed" in sys.argv else SEED
    src = Path(json.loads((job / "job.json").read_text())["source"])
    clips = json.loads((job / "approved.json").read_text())["clips"]
    if not clips:
        sys.exit("no approved clips")
    made = [build(" ".join(re.sub(r"[/:\\]", " ", c["title"]).split()), src, c["start"], c["end"], seed) for c in clips]
    print(json.dumps([os.path.basename(p) for p in made], ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
