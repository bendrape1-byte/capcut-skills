---
name: capcut
description: Edit CapCut (desktop, macOS) projects by script - cuts, captions, keyframes, zooms, speed, masks, blend modes, transitions, adjustment layers, inverted captions - by reading and writing the project's draft_info.json directly. Use whenever the user wants something done in or to a CapCut project, asks how CapCut stores something, wants captions/B-roll/effects added to a CapCut timeline, or names a CapCut project. Client styles live in separate preset skills (capcut-<client>) that build on this one.
---

# capcut

Everything here is client-neutral CapCut knowledge. Client styles (template project, fonts, caption look, sound,
rules) are **presets**: separate skills named `capcut-<client>` in `~/.claude/skills/`, made with `/capcut-new`.
New CapCut knowledge goes in here with `/capcut-learn`. `/capcut-clear` frees disk space after an edit.

Mac only, CapCut desktop 9.x. The project format is not official; every fact in `reference/` says how it was verified.

## Paths

- Projects: `~/Movies/CapCut/User Data/Projects/com.lveditor.draft/<project name>/`
- CapCut's resource cache: `~/Library/Containers/com.lemon.lvoverseas/Data/Movies/CapCut/User Data/Cache/effect/`
- Python with mlx-whisper and pyphen: `~/.claude/capcut/.venv/bin/python` (made by `install.sh`)
- Per-user data, never committed: `~/.claude/capcut/` (catalog of the user's resources, venv)

## Rules

1. **CapCut must be closed while a script writes.** It overwrites project files on save and quit. `capcut.save()` and
   `capcut.copy_project()` refuse to run while it is open.
2. **Never edit the user's project in place.** Copy it (`capcut.copy_project(src, new_name)`) and write the copy.
   For a revision, build under a new name (`… v2`) so the user's own tweaks survive.
3. **Write every copy of the timeline** (`draft_info.json`, `template-2.tmp`, `Timelines/*/…`); `capcut.save()` does.
4. **Unverified until seen in CapCut.** Check everything you can from the file (refs resolve, no overlaps, all
   timeline copies equal), then tell the user exactly what to look at and where (timestamps). Do not drive CapCut
   with computer use unless the user asks for it.
5. When a preset is in use, client choices come from the preset; CapCut mechanics come from here.

## Files

| File | What |
|---|---|
| `reference/format.md` | The project format: tracks, segments, materials, keyframes, easing, speed, masks, blend modes, helper materials, sandbox and other gotchas |
| `reference/inverted-captions.md` | Single-word captions that invert the picture behind them (adjustment layer + flipped luma curve + Text mask) |
| `scripts/capcut.py` | Helpers: `copy_project`, `load`, `save`, `keyframe`, `us` (seconds -> frame-aligned µs), `new_id` |
| `scripts/inverted_captions.py` | Whole-timeline inverted captions from one template word |
| `scripts/diff.py` | What changed between two projects; how new features get decoded |
| `scripts/harvest.py` | Builds `~/.claude/capcut/catalog/` from all the user's projects: every effect, transition, animation, mask, font, sticker with its id and a full block to clone. Run once per machine, again when the user has used new resources |
| `scripts/render_preview.py` | Rough MP4 of a project's main track without CapCut (cuts and framing only), optional Whisper check for clipped words |
| `scripts/sfx_catalog.py` | Builds `~/.claude/capcut/sfx.md` from sound-effect folders: what each file sounds like (earshot tags), length, loudness, onset and peak time. Runs in earshot's venv, not the capcut one |
| `scripts/broll_catalog.py` | A client's own footage, scene by scene: cuts, contact sheets, speech, where it was used, plus descriptions and rules written once. Lives in the preset (`capcut-<client>/broll/`) |

Read `reference/format.md` before writing anything to a project. For a resource (effect, transition, font ...)
look it up in `~/.claude/capcut/catalog/index.md`; if the catalog is missing, run `harvest.py`.

Sound effects: pick by description from `~/.claude/capcut/sfx.md` (run `sfx_catalog.py <folder>` for a folder
that is not in it yet) and place by the peak, not the file start: a whoosh is loudest mid-file, so start its
segment `peak` seconds before the cut. earshot lives in `~/claude-code/earshot` (install: its README); its tags
say what a sound is, not whether it suits the edit.

## Client B-roll

A client's own footage is usable only once it is described: `IMG_4021.MOV` says nothing. `broll_catalog.py` keeps
one library per preset in `~/.claude/skills/capcut-<client>/broll/` (private, like the preset). Run it with the capcut
venv python. The footage stays where it is and must stay there, because projects point at it: a fixed folder, not
`~/Downloads` (`/capcut-clear` keeps library files anyway). On Google Drive for Desktop, mark the folder "Available
offline", or the scan downloads every file and CapCut may show the clips as missing.

**Describe** (once per clip, in batches of about ten):
1. `broll_catalog.py scan <client> "<folder>"`: scenes, contact sheets, speech, earlier uses. Later scans without a
   folder rescan every folder known so far and only read new files.
2. `broll_catalog.py todo <client>` lists the scenes without a description and their contact sheets (frames left
   to right, then the next row, at the times shown). Read each sheet and describe what is visible: subject, action,
   framing (close, wide, top-down), camera movement as far as the frames show it, light, and flaws (blur, shake,
   overexposed, a person looking into the lens). Name nobody and no place that the frames do not prove: "a woman
   behind the counter", not "the founder".
3. Write the descriptions to a JSON file and merge it with `broll_catalog.py note <client> notes.json`:
   ```json
   {"folders": {"~/…/Shoot Munich": {"context": "Store opening Munich, 2026-09", "avoid": ""}},
    "clips": {"e6f4ba85": {"context": "...", "avoid": "...", "scenes": {"1": "close-up, hands fold a shirt, steady",
                                                                          "2": {"desc": "...", "avoid": "old logo on the wall"}}}}}
   ```
4. Ask the user what only they know, folder by folder (one folder is usually one shoot): what it was, who is in it,
   what it fits, and what must not be shown (people who left, old branding, internal only). Put it in `context` and
   `avoid`. Never fill these in from a guess.

**Use:** read or grep `broll.md` (each scene row starts with `<clip>/<scene>`; the `### <clip>` heading above it has
the file). Skip anything with Avoid or MISSING. Prefer parts no project has Used yet. Place a scene with
`source_timerange.start` = its in, and a duration that stays before its out (the out is a cut in the source file);
adding an overlay clip: `reference/format.md`. Name the clip and scene you used when telling the user what to check.

## Working pattern

```python
import sys, os; sys.path.insert(0, os.path.expanduser("~/.claude/skills/capcut/scripts"))
import capcut
dst = capcut.copy_project("My project", "My project v2")
d = capcut.load(dst)
seg = next(t for t in d["tracks"] if t["type"] == "video")["segments"][0]
capcut.keyframe(seg, "KFTypeScaleX", [(0, 1.0), (1, 1.5)])   # zoom 1.0 -> 1.5 over the first second
capcut.save(dst, d)
```

New segments: clone an existing segment of the same kind with all its `extra_material_refs` (fresh ids for the
segment and every cloned material). That brings the helper materials CapCut expects (format.md, last sections).

Transcripts: mlx-whisper `mlx-community/whisper-large-v3-turbo` with `word_timestamps=True`. For an already-cut
timeline, render the main track's audio first (see `timeline_audio()` in `inverted_captions.py`) so word times
equal timeline times. Whisper invents words in the last ~0.1 s of a clip (many zero-length words: drop them) and
can garble very short words differently from run to run ("really" / "literally"); flag those spots for the user
to check by ear instead of guessing. Check captions against the transcript by text (every spoken word on screen
exactly once), and make sure such a check can fail before trusting a pass.

## Something not covered here

Decode it, do not guess: have the user make a copy of a project, change exactly one thing in the copy, then
`diff.py "before" "after"`. Then follow `/capcut-learn` to write it down and, if worth it, code it.
