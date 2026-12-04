"""python3 test_capcut.py  (macOS system fonts, no CapCut needed)"""
import capcut

# expected values read with fontTools: Arial 1491 / -431 / 2048, Helvetica.ttc font 0 1536 / -348 / 2048
assert abs(capcut.typo_height("/System/Library/Fonts/Supplemental/Arial.ttf") - 1922 / 2048) < 1e-12
assert abs(capcut.typo_height("/System/Library/Fonts/Helvetica.ttc") - 1884 / 2048) < 1e-12

# clone() and verify() on a made-up project: a clean clone passes, and every kind of damage is reported
import json, os, tempfile
seg = {"id": "S", "material_id": "V", "extra_material_refs": ["SP"], "common_keyframes": [],
       "target_timerange": {"start": 0, "duration": 1000000}, "source_timerange": {"start": 0, "duration": 1000000}}
d = {"fps": 30.0, "tracks": [{"type": "video", "segments": [seg]}],
     "materials": {"videos": [{"id": "V", "path": "##_draftpath_placeholder_X_##/clip.mp4"}], "speeds": [{"id": "SP", "speed": 1.0}]}}
with tempfile.TemporaryDirectory() as dst:
    def problems():
        for f in ("draft_info.json", "template-2.tmp"):
            json.dump(d, open(f"{dst}/{f}", "w"))
        return capcut.verify(dst)
    open(f"{dst}/clip.mp4", "w").close()
    assert problems() == []
    c = capcut.clone(d, seg, start=1000000)
    d["tracks"][0]["segments"].append(c)
    assert c["id"] != "S" and c["material_id"] != "V" and c["extra_material_refs"] != ["SP"] and seg["material_id"] == "V"
    assert len(d["materials"]["videos"]) == 2 and len(d["materials"]["speeds"]) == 2 and problems() == []
    c["target_timerange"]["start"] = 500000                                # overlap
    assert any("overlaps" in p for p in problems()); c["target_timerange"]["start"] = 1000000
    c["target_timerange"]["duration"] = 66666                              # 2 frames
    assert any("frames long" in p for p in problems()); c["target_timerange"]["duration"] = 1000000
    c["extra_material_refs"].append("nowhere")                             # dangling ref
    assert any("points to no material" in p for p in problems()); c["extra_material_refs"].pop()
    os.remove(f"{dst}/clip.mp4")                                           # media gone
    assert sum("file missing" in p for p in problems()) == 2; open(f"{dst}/clip.mp4", "w").close()
    assert problems() == []
    open(f"{dst}/template-2.tmp", "w").write("{}")                         # timeline copies disagree
    assert any("copies differ" in p for p in capcut.verify(dst))
print("ok")
