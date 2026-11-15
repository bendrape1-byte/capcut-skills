"""List (and with --trash, move to Trash) the Downloads files on one CapCut project's timeline.

Only clips a timeline segment points to count (compound clips included); files that were just
imported into the media pool stay. Files that any other project (including CapCut's own recycle bin) still references are kept.

    python3 clear.py "<project name>"          # dry run: show what would go
    python3 clear.py "<project name>" --trash  # move those files to the macOS Trash
"""
import difflib, json, os, pathlib, re, subprocess, sys, unicodedata

ROOT = pathlib.Path("~/Movies/CapCut/User Data/Projects/com.lveditor.draft").expanduser()
DL = os.path.expanduser("~/Downloads") + "/"
RAW = re.compile(re.escape(DL) + r'[^"\\]+')


def nfc(s):
    return unicodedata.normalize("NFC", s)  # macOS may store umlauts decomposed


def strings(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for v in x.values(): yield from strings(v)
    elif isinstance(x, list):
        for v in x: yield from strings(v)


def downloads_refs(folder):
    """Every ~/Downloads path mentioned in any .json file under folder."""
    found = set()
    for f in folder.rglob("*.json"):
        try:
            text = f.read_text(errors="ignore")
        except OSError:
            continue
        try:
            found |= {nfc(s) for s in strings(json.loads(text)) if s.startswith(DL)}
        except ValueError:  # not plain JSON: fall back to a text search so we never miss a reference
            found |= {nfc(s) for s in RAW.findall(text)}
    return found


def segment_paths(draft, out):
    """Paths of the materials a segment on this draft's timeline points to, compound clips included."""
    by_id = {m["id"]: m for v in draft.get("materials", {}).values() if isinstance(v, list)
             for m in v if isinstance(m, dict) and "id" in m}
    for t in draft.get("tracks", []):
        for seg in t.get("segments", []):
            m = by_id.get(seg.get("material_id"), {})
            if isinstance(m.get("path"), str): out.add(nfc(m["path"]))
            if isinstance(m.get("draft"), dict): segment_paths(m["draft"], out)  # compound clip
    return out


def timeline_refs(folder):
    """~/Downloads paths on the project's timelines (main + every Timelines/<id>/draft_info.json)."""
    found = set()
    for f in [folder / "draft_info.json", *folder.glob("Timelines/*/draft_info.json")]:
        try:
            segment_paths(json.loads(f.read_text()), found)
        except (OSError, ValueError):
            sys.exit(f"Could not read {f}; nothing deleted.")  # never guess which files are unused
    return {p for p in found if p.startswith(DL)}


def size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024: return f"{n:.0f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def main():
    name, trash = sys.argv[1], "--trash" in sys.argv
    project = ROOT / name
    if not (project / "draft_info.json").is_file():
        names = [p.name for p in ROOT.iterdir() if p.is_dir() and not p.name.startswith(".")]
        print(f"No project named {name!r}. Close matches: {difflib.get_close_matches(name, names, 8, 0.4)}")
        sys.exit(1)

    refs = timeline_refs(project)
    mine = {p for p in refs if os.path.isfile(p)}
    missing = len(refs) - len(mine)

    shared = {}  # file -> other projects using it
    for d in ROOT.iterdir():  # includes .recycle_bin, so trashed-but-restorable projects count too
        if d.is_dir() and d != project:
            for p in downloads_refs(d) & mine:
                shared.setdefault(p, []).append(d.name)
    # ponytail: rescans every project per run (~seconds for ~1000 projects); cache if it gets slow

    go = sorted(mine - shared.keys())
    total = sum(os.path.getsize(p) for p in go)
    print(f"Project: {name}\n\nWILL DELETE ({len(go)} files, {size(total)}):")
    for p in go: print(f"  {size(os.path.getsize(p)):>8}  {p[len(DL):]}")
    unused = sorted(p for p in downloads_refs(project) - refs if os.path.isfile(p))
    print(f"\nKEPT, imported but on no timeline ({len(unused)} files, {size(sum(os.path.getsize(p) for p in unused))})")
    print(f"\nKEPT, used by other projects ({len(shared)}):")
    for p, who in sorted(shared.items()): print(f"  {p[len(DL):]}  <- {', '.join(who[:3])}{' …' if len(who) > 3 else ''}")
    if missing: print(f"\n{missing} referenced Downloads file(s) are already gone.")

    if trash and go:
        subprocess.run(["/usr/bin/trash", *go], check=True)
        print(f"\nMoved {len(go)} files ({size(total)}) to the Trash.")
        gone = []  # remove folders left completely empty, walking up but never past ~/Downloads
        for d in sorted({os.path.dirname(p) for p in go}, key=len, reverse=True):
            while d.startswith(DL) and os.path.isdir(d) and not os.listdir(d):
                os.rmdir(d)  # refuses non-empty folders, so nothing inside can be lost
                gone.append(d[len(DL):])
                d = os.path.dirname(d)
        if gone: print(f"Removed {len(gone)} empty folder(s): {', '.join(gone)}")
    elif go:
        print("\nDry run. Nothing deleted.")


if __name__ == "__main__":
    main()
