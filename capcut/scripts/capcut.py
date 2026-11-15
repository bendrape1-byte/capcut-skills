"""Small helpers to edit CapCut projects by script. Format notes: ../reference/format.md

    import capcut
    dst = capcut.copy_project("0615 (1)", "0615 kf-test")    # never edits the source project
    d = capcut.load(dst)
    capcut.keyframe(segment, "KFTypeScaleX", [(0, 1.0), (1, 1.5)])
    capcut.save(dst, d)
"""
import copy, glob, json, os, shutil, struct, subprocess, time, uuid

ROOT = os.path.expanduser("~/Movies/CapCut/User Data/Projects/com.lveditor.draft")
FPS = 30

new_id = lambda: str(uuid.uuid4()).upper()
us = lambda sec: round(round(sec * FPS) * 1e6 / FPS)   # seconds -> frame-aligned microseconds


def capcut_closed():
    return subprocess.run(["pgrep", "-f", "CapCut.app/Contents/MacOS"], capture_output=True).returncode != 0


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
