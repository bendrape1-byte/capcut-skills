"""python3 test_broll_catalog.py  (needs ffmpeg; no Whisper, no CapCut, does not touch the real ~/.claude)"""
import contextlib, io, json, os, shutil, subprocess, sys, tempfile

home = tempfile.mkdtemp()
os.environ["HOME"] = home   # before the import: the module resolves ~ once
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import broll_catalog as bc


def ff(*a):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *a], check=True)


lib = f"{home}/Footage/Shoot 1"
os.makedirs(lib)
os.makedirs(f"{home}/.claude/skills/capcut-acme")
open(f"{home}/.claude/skills/capcut-acme/SKILL.md", "w").write("preset")
# 2 s red, then 3 s test pattern: one hard cut at 2.0 s; stored 320x180 with a 90 degree rotation, like phone footage
ff("-f", "lavfi", "-i", "color=c=red:s=320x180:r=30:d=2", "-f", "lavfi", "-i", "testsrc=s=320x180:r=30:d=3",
   "-filter_complex", "[0][1]concat=n=2", "-c:v", "libx264", f"{home}/a.mp4")
ff("-display_rotation", "90", "-i", f"{home}/a.mp4", "-c", "copy", f"{lib}/clip.mp4")
quiet = contextlib.redirect_stdout(io.StringIO())

with quiet:
    bc.scan("acme", [lib], talk=False)
out = f"{home}/.claude/skills/capcut-acme/broll"
cat = json.load(open(f"{out}/broll.json"))
(cid, c), = cat["clips"].items()
assert (c["width"], c["height"], c["duration"]) == (180, 320, 5.0), c   # rotation read: vertical
assert [s["in"] for s in c["scenes"]] == [0.0, 2.0] and c["scenes"][-1]["out"] == 5.0, c["scenes"]
assert all(os.path.getsize(f"{out}/{s['sheet']}") > 0 for s in c["scenes"])

# notes survive a rescan and a move to another folder
notes = f"{home}/notes.json"
json.dump({"folders": {lib: {"context": "Store opening"}},
           "clips": {cid: {"avoid": "old logo", "scenes": {"1": "red wall", "2": {"desc": "test card", "avoid": "glare"}}}}},
          open(notes, "w"))
with quiet:
    bc.note("acme", notes)
os.makedirs(f"{home}/Footage/Shoot 2")
shutil.move(f"{lib}/clip.mp4", f"{home}/Footage/Shoot 2/clip.mp4")
with quiet:
    bc.scan("acme", [f"{home}/Footage"], talk=False)
c = json.load(open(f"{out}/broll.json"))["clips"][cid]
assert c["path"].endswith("Shoot 2/clip.mp4") and not c["missing"], c
assert (c["avoid"], c["scenes"][0]["desc"], c["scenes"][1]["avoid"]) == ("old logo", "red wall", "glare"), c

# a CapCut project that shows 2.5-4.0 s of the clip counts as a use
proj = f"{home}/Movies/CapCut/User Data/Projects/com.lveditor.draft/Ep 1"
os.makedirs(proj)
json.dump({"materials": {"videos": [{"id": "m1", "path": c["path"]}]},
           "tracks": [{"segments": [{"material_id": "m1", "source_timerange": {"start": 2500000, "duration": 1500000}}]}]},
          open(f"{proj}/draft_info.json", "w"))
with quiet:
    bc.scan("acme", [], talk=False)
c = json.load(open(f"{out}/broll.json"))["clips"][cid]
assert c["used"] == [["Ep 1", 2.5, 4.0]], c["used"]
md = open(f"{out}/broll.md").read()
assert f"| {cid}/2 | 2.0 | 5.0 | test card **Avoid: glare** |" in md and "Used: Ep 1 (2.5-4.0)" in md, md

# an unknown clip id saves nothing; a vanished file stays in, marked missing
json.dump({"clips": {cid: {"context": "x"}, "nope": {"context": "y"}}}, open(notes, "w"))
try:
    bc.note("acme", notes)
    raise AssertionError("note accepted an unknown clip")
except SystemExit:
    pass
assert json.load(open(f"{out}/broll.json"))["clips"][cid]["context"] == ""
os.remove(c["path"])
with quiet:
    bc.scan("acme", [], talk=False)
c = json.load(open(f"{out}/broll.json"))["clips"][cid]
assert c["missing"] and c["scenes"][0]["desc"] == "red wall", c
assert "MISSING" in open(f"{out}/broll.md").read()

shutil.rmtree(home)
print("ok")
