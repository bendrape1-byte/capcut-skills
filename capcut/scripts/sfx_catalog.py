"""Catalog folders of sound effects by ear: what each file sounds like, its length, loudness and when it peaks.

    ~/claude-code/earshot/.venv/bin/python sfx_catalog.py "<SFX folder>" [more folders]

Needs earshot (github.com/Leonxlnx/earshot) installed in its own venv; it loads its models once (~30 s), then a few
seconds per file. Writes ~/.claude/capcut/sfx.json and sfx.md. Running again adds folders to the catalog, re-reads only
changed files and drops files that are gone. Tags are earshot readings (z >= 3 strong), not taste.
"""
import json, os, sys

from earshot import api, audio, features

OUT = os.path.expanduser("~/.claude/capcut")   # per user: it names your files, never commit it
EXTS = (".wav", ".mp3", ".m4a", ".aif", ".aiff", ".flac", ".ogg")


def onset_peak(path):
    """(first onset, loudest moment) in seconds from the file start, on earshot's 5 / 10 ms RMS envelopes"""
    t = features.envelope_times(audio.to_mono(audio.load(path)))
    return t["attack_at"], t["peak_at"]


def entry(path):
    r = api.describe(path)
    m = r["measurements"]
    onset, peak = onset_peak(path)
    return {"file": path, "mtime": os.path.getmtime(path), "duration": r["duration"], "onset_at": onset,
            "peak_at": peak, "lufs": m.get("lufs"), "peak_dbfs": m.get("peak_dbfs"),
            "tags": [[t["term"], round(t["z"], 1)] for t in r.get("top_tags", [])[:3]],
            "audioset": (r.get("audioset") or [{}])[0].get("label")}


def write(cat):
    os.makedirs(OUT, exist_ok=True)
    es = sorted(cat.values(), key=lambda e: e["file"])
    json.dump(es, open(f"{OUT}/sfx.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    lines = ["# Sound effects", "",
             "Tags: earshot readings, z >= 3 strong, 2.5-3 plausible, below that unsure. onset / peak: seconds from the",
             "file start to the first sound / the loudest moment. Put the peak on the cut (start the segment `peak`",
             "seconds early), not the file start. Full numbers in sfx.json.", ""]
    folder = None
    for e in es:
        if os.path.dirname(e["file"]) != folder:
            folder = os.path.dirname(e["file"])
            lines += [f"## {folder}", "", "| file | s | onset | peak | LUFS | sounds like | AudioSet |", "|---|---|---|---|---|---|---|"]
        tags = ", ".join(f"{t} {z:+.1f}" for t, z in e["tags"])
        lufs = "-" if e["lufs"] is None else e["lufs"]   # too short to meter
        lines.append(f"| {os.path.basename(e['file'])} | {e['duration']:.2f} | {e['onset_at']} | {e['peak_at']} | "
                     f"{lufs} | {tags} | {e['audioset'] or '-'} |")
    open(f"{OUT}/sfx.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")


def main(folders):
    path = f"{OUT}/sfx.json"
    cat = {e["file"]: e for e in json.load(open(path, encoding="utf-8"))} if os.path.exists(path) else {}
    cat = {f: e for f, e in cat.items() if os.path.exists(f)}
    for root in folders:
        root = os.path.abspath(os.path.expanduser(root))
        files = sorted(os.path.join(d, n) for d, _, ns in os.walk(root) for n in ns
                       if n.lower().endswith(EXTS) and not n.startswith("."))
        for i, f in enumerate(files, 1):
            if f in cat and cat[f]["mtime"] == os.path.getmtime(f):
                continue
            try:
                cat[f] = entry(f)
                print(f"[{i}/{len(files)}] {os.path.relpath(f, root)}: {cat[f]['tags'][:1]}", flush=True)
            except Exception as e:   # one broken file must not stop the whole folder
                print(f"[{i}/{len(files)}] skipped {os.path.relpath(f, root)}: {e}", flush=True)
        write(cat)   # after each folder, so a crash later keeps what is done
    print(f"{len(cat)} sounds -> {OUT}/sfx.md")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1:])
