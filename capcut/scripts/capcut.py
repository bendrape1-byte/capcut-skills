"""Small helpers to edit CapCut projects by script. Format notes: ../reference/format.md

    import capcut
    dst = capcut.copy_project("0615 (1)", "0615 kf-test")    # never edits the source project
    d = capcut.load(dst)
    capcut.keyframe(segment, "KFTypeScaleX", [(0, 1.0), (1, 1.5)])
    capcut.save(dst, d)
"""
import copy, glob, json, os, re, shutil, struct, subprocess, sys, time, uuid

REAL = os.path.expanduser("~/Movies/CapCut/User Data/Projects/com.lveditor.draft")
# CAPCUT_ROOT=<folder>: a stage. Build there while CapCut is open (copies of the source projects in it), then
# install() moves a finished project into CapCut's folder once it is closed (format.md, Facts from a working builder).
ROOT = os.environ.get("CAPCUT_ROOT") or REAL
FPS = 30

new_id = lambda: str(uuid.uuid4()).upper()
us = lambda sec: round(round(sec * FPS) * 1e6 / FPS)   # seconds -> frame-aligned microseconds


def capcut_closed(real=False):
    """A stage is not CapCut's folder: nothing in it is CapCut's to overwrite, so it counts as closed there."""
    return (ROOT != REAL and not real) or subprocess.run(["pgrep", "-f", "CapCut.app/Contents/MacOS"], capture_output=True).returncode != 0


def install(stage, name):
    """Move the staged project `name` into CapCut's folder (CapCut closed), rewrite the stage's paths in it, list it."""
    global ROOT
    assert capcut_closed(real=True), "CapCut is running - it rewrites its project list on quit"
    src, dst = f"{stage}/{name}", f"{REAL}/{name}"
    assert os.path.isdir(src) and not os.path.exists(dst), f"{src} missing or {dst} exists"
    shutil.move(src, dst)
    for p in glob.glob(f"{dst}/**/*", recursive=True):
        if os.path.isfile(p) and p.endswith((".json", ".tmp", ".bak")):
            t = open(p, encoding="utf-8", errors="surrogateescape").read()
            if stage in t:
                open(p, "w", encoding="utf-8", errors="surrogateescape").write(t.replace(stage, REAL))
    ROOT = REAL
    touch(dst)
    return dst


def copy_project(src, name):
    """Copy project src to a new project called name and return its folder."""
    assert capcut_closed(), "CapCut is running - close it first, it rewrites its project list on quit"
    dst = f"{ROOT}/{name}"
    assert not os.path.exists(dst), f"'{name}' already exists"
    shutil.copytree(f"{ROOT}/{src}", dst)
    meta = json.load(open(f"{dst}/draft_meta_info.json", encoding="utf-8"))
    meta.update(draft_id=new_id(), draft_name=name, draft_fold_path=dst)
    json.dump(meta, open(f"{dst}/draft_meta_info.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    return dst


def load(dst):
    return json.load(open(f"{dst}/draft_info.json", encoding="utf-8"))


def save(dst, d):
    """CapCut keeps several copies of the timeline; all of them must agree."""
    assert capcut_closed(), "CapCut is running - it would overwrite this project"
    out = json.dumps(d, ensure_ascii=False, separators=(",", ":"))
    for p in sum((glob.glob(f"{dst}/{g}") for g in ("draft_info.json*", "template-2.tmp",
                  "Timelines/*/draft_info.json*", "Timelines/*/template-2.tmp")), []):
        open(p, "w", encoding="utf-8").write(out)
    touch(dst)


def touch(dst):
    """Put the project first in CapCut's project list, as if it had just been edited there.

    CapCut lists projects by tm_draft_modified (µs), stored in the project's draft_meta_info.json and in its
    entry in root_meta_info.json; only CapCut's own saves bump it. A copied project keeps its source's time.
    """
    now = int(time.time() * 1e6)
    mp = f"{dst}/draft_meta_info.json"
    meta = json.load(open(mp, encoding="utf-8"))
    meta["tm_draft_modified"] = now
    json.dump(meta, open(mp, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    rp = f"{ROOT}/root_meta_info.json"
    if ROOT != REAL:                       # a stage has no project list: install() lists the project
        return
    root = json.load(open(rp, encoding="utf-8"))
    store = root["all_draft_store"]
    entry = next((e for e in store if e["draft_fold_path"] == dst), None)
    if entry:
        store.remove(entry)
    else:                                  # not listed yet: clone a neighbour's entry and point it here
        entry = copy.deepcopy(store[0])
        entry.update(draft_fold_path=dst, draft_json_file=f"{dst}/draft_info.json", draft_cover=f"{dst}/draft_cover.jpg",
                     tm_draft_create=meta.get("tm_draft_create", now), tm_draft_removed=0)
    entry.update(draft_id=meta["draft_id"], draft_name=meta["draft_name"], tm_draft_modified=now,
                 tm_duration=meta.get("tm_duration", entry.get("tm_duration", 0)))
    store.insert(0, entry)
    json.dump(root, open(rp, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


def typo_height(font):
    """(OS/2 sTypoAscender - sTypoDescender) / unitsPerEm of a .ttf/.otf (first font of a .ttc). CapCut sizes text
    by it: em px = 0.00573 x canvas width x size x clip.scale / typo_height (format.md: Text captions)."""
    b = open(font, "rb").read()
    o = struct.unpack(">I", b[12:16])[0] if b[:4] == b"ttcf" else 0
    n = struct.unpack(">H", b[o + 4:o + 6])[0]
    tab = {b[o + 12 + 16 * i:o + 16 + 16 * i]: struct.unpack(">I", b[o + 20 + 16 * i:o + 24 + 16 * i])[0] for i in range(n)}
    asc, desc = struct.unpack(">hh", b[tab[b"OS/2"] + 68:tab[b"OS/2"] + 72])
    return (asc - desc) / struct.unpack(">H", b[tab[b"head"] + 18:tab[b"head"] + 20])[0]


def materials(d):
    """{id: (kind, material)} for every material of a draft."""
    return {x["id"]: (k, x) for k, v in d["materials"].items() if isinstance(v, list)
            for x in v if isinstance(x, dict) and "id" in x}


def clone(d, seg, start=None, dur=None):
    """A copy of seg with fresh ids for the segment, its main material and every helper material it points to
    (extra_material_refs); the copied materials are added to d. start / dur (µs) set where it sits on the timeline.
    Append the result to a track yourself.

    Everything else comes along unchanged: keyframes (they are in source time, clear common_keyframes for a new
    slot), a transition, the crop and any AI edit of the material (format.md: reset the crop, clear the AI edit),
    the sound-extracted bit (format.md: Separated sound). Not enough for a compound clip (its subdraft/ folder) or
    a template caption (its texts material hangs off the template): format.md.
    """
    m, s = materials(d), copy.deepcopy(seg)
    def fresh(ref):
        if ref not in m:
            return ref
        kind, x = m[ref]
        x = copy.deepcopy(x)
        x["id"] = new_id()
        d["materials"][kind].append(x)
        return x["id"]
    s.update(id=new_id(), material_id=fresh(seg["material_id"]),
             extra_material_refs=[fresh(r) for r in seg.get("extra_material_refs", [])])
    if start is not None:
        s["target_timerange"]["start"] = start
    if dur is not None:
        s["target_timerange"]["duration"] = dur
    return s


def verify(dst):
    """What a saved project's files show to be wrong, as lines; [] = nothing found. For projects written by script.

    Checks: all timeline copies identical, every material a segment points to exists, no two segments of a track
    overlap, none is under 3 frames (CapCut drops those), every video / audio file is there. Looks inside compound
    clips too. It cannot see what only CapCut shows; say so when handing over.
    """
    copies = sum((glob.glob(f"{dst}/{g}") for g in ("draft_info.json", "template-2.tmp",
                 "Timelines/*/draft_info.json", "Timelines/*/template-2.tmp")), [])
    out = [] if len({open(p, "rb").read() for p in copies}) == 1 else [f"{len(copies)} timeline copies differ"]
    def check(d, where, outer=()):
        m, frame = {**dict.fromkeys(outer), **materials(d)}, 1e6 / (d.get("fps") or FPS)     # outer: see the compound note below
        for i, t in enumerate(d["tracks"]):
            segs = sorted(t["segments"], key=lambda s: s["target_timerange"]["start"])
            for s in segs:
                a, n = s["target_timerange"]["start"], s["target_timerange"]["duration"]
                at = f"{where}track {i} ({t['type']}) at {a / 1e6:.2f} s"
                out.extend(f"{at}: points to no material ({r})"
                           for r in [s["material_id"]] + s.get("extra_material_refs", []) if r not in m)
                if n < 3 * frame - 1:
                    out.append(f"{at}: {n / frame:.1f} frames long, CapCut drops clips under 3")
            out.extend(f"{where}track {i} ({t['type']}) at {b['target_timerange']['start'] / 1e6:.2f} s: overlaps the piece before"
                       for a, b in zip(segs, segs[1:])
                       if a["target_timerange"]["start"] + a["target_timerange"]["duration"] > b["target_timerange"]["start"])
        for k in ("videos", "audios"):
            for x in d["materials"].get(k, []):
                path = re.sub(r"##_draftpath_placeholder_[^#]*_##", dst, x.get("path") or "")
                if path and not os.path.exists(path):
                    out.append(f"{where}{k}: file missing: {path}")
        for x in d["materials"].get("drafts") or []:
            if isinstance(x.get("draft"), dict):
                # a compound inside a compound points at its `drafts` entry in the project around it (seen in a
                # hand-made project of 2026-12-03: four such references, all defined one level up)
                check(x["draft"], f"{where}compound '{x.get('name', '')}' > ", tuple(m))
    check(load(dst), "")
    return out


def keyframe(seg, prop, points, curve="Line"):
    """Animate one property of a segment. points = [(seconds from the segment's start, value), ...].

    time_offset is in source-media time: source start + timeline seconds x speed (verified, format.md).
    Replaces earlier keyframes of the same property.
    """
    base, speed = (seg.get("source_timerange") or {}).get("start", 0), seg.get("speed") or 1.0
    zero = {"x": 0.0, "y": 0.0}
    kfs = [{"id": new_id(), "curveType": curve, "time_offset": base + round(us(t) * speed), "left_control": dict(zero),
            "right_control": dict(zero), "values": [float(v)], "string_value": "", "graphID": ""} for t, v in points]
    seg["common_keyframes"] = [k for k in seg["common_keyframes"] if k["property_type"] != prop]
    seg["common_keyframes"].append({"id": new_id(), "material_id": "", "property_type": prop, "keyframe_list": kfs})


if __name__ == "__main__":                 # python3 capcut.py verify "Project name"
    assert sys.argv[1:2] == ["verify"] and len(sys.argv) == 3, 'usage: capcut.py verify "Project name"'
    problems = verify(f"{ROOT}/{sys.argv[2]}")
    print("\n".join(problems) or "nothing found in the files (not seen in CapCut)")
    sys.exit(bool(problems))
