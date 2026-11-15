---
name: capcut
description: Edit CapCut (desktop, macOS) projects by script - cuts, captions, keyframes, zooms, speed, masks, blend modes, transitions, adjustment layers, inverted captions - by reading and writing the project's draft_info.json directly. Use whenever the user wants something done in or to a CapCut project, asks how CapCut stores something, wants captions/B-roll/effects added to a CapCut timeline, or names a CapCut project. Client styles live in separate preset skills (capcut-<client>) that build on this one.
---

# capcut

Everything here is client-neutral CapCut knowledge. Client styles (template project, fonts, caption look, sound,
rules) are **presets**: separate skills named `capcut-<client>` in `~/.claude/skills/`, made with `/capcut-new`.
New CapCut knowledge goes in here with `/capcut-learn`. `/capcut-clear` frees disk space after an edit.
`/anatomy-broll` renders realistic anatomy B-roll (Blender) to drop in as an overlay.

Mac only, CapCut desktop 9.x. The project format is not official; every fact in `reference/` says how it was verified.

## Paths

- Projects: `~/Movies/CapCut/User Data/Projects/com.lveditor.draft/<project name>/`
- CapCut's resource cache: `~/Library/Containers/com.lemon.lvoverseas/Data/Movies/CapCut/User Data/Cache/effect/`
- Python with mlx-whisper and pyphen: `~/.claude/capcut/.venv/bin/python` (made by `install.sh`)
- Per-user data, never committed: `~/.claude/capcut/` (catalog of the user's resources, venv)
- Sending a finished export to the user's phone: `~/.claude/capcut/phone.md`, when it exists, says how on this
  machine. Only when the user asks for it.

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

## Faster by hand

These take the user seconds in CapCut and take a script minutes to hours (measured 2026-11-10 over 43 sessions).
When a request is one of them, say so before starting: name the hand route and what the script cost last time.
Do it by script only if the user then asks for it anyway.

| Request | By hand in CapCut | By script, measured |
|---|---|---|
| Cut the subject out of a clip (text or a picture behind a person) | Duplicate the clip onto the track above, mute the copy, Remove background (auto removal): ~10 s a clip | 22-52 min a video, and two of four videos were unfinished the next morning (2026-11-09). CapCut computes its mask only while the project is open and does not link it, so `cutout.py` writes Apple Vision masks frame by frame. CapCut's own mask is also the more accurate one. If asked anyway: `reference/cutout-background.md` |
| Export, while the user is at the Mac | The Export button | `export_app.py` takes the mouse and CapCut for about a minute (47 s for a 29 s clip, 2026-11-10). Use it when the user is away or asks for it. Never computer use for this: its approvals can only be clicked at the Mac, 3 attempts and 0 exports while the user was away (`reference/export.md`) |
| A tweak to one clip or a few, when that is the whole request: move, swap, replace, resize, retime, reword one caption | Drag it, or Replace: seconds | 2-7 min each, plus the user quitting and reopening CapCut, because every scripted change is a new project version that is built and checked. By script when it rides along with a rebuild that happens anyway, or repeats across many clips |

Add a row only with a measurement: what was asked, how long the script took, how long it takes by hand.

## Files

| File | What |
|---|---|
| `reference/format.md` | The project format: tracks, segments, materials, keyframes, easing, speed, masks, blend modes, helper materials, sandbox and other gotchas |
| `reference/inverted-captions.md` | Single-word captions that invert the picture behind them (adjustment layer + flipped luma curve + Text mask) |
| `reference/proof-cards.md` | Pop-ups of the real article behind a claim: source, capture, card, placement and keyframes |
| `reference/cutout-background.md` | Background removal by script: a picture between a person and their background (copy of the clip on top, cut out), the `matting` fields and CapCut's mask cache |
| `reference/export.md` | Export through CapCut itself with nobody at the Mac: what CapCut exposes to UI scripting, what its Export dialog does, limits |
| `scripts/export_app.py`, `scripts/ui.swift` | `export_app.py "Project" [--quit]`: opens the project from the home page, exports with CapCut's own dialog, checks the file's length, closes; `ui.swift` lists CapCut's named controls and clicks a point |
| `scripts/capcut.py` | Helpers: `copy_project`, `load`, `save`, `keyframe`, `us` (seconds -> frame-aligned µs), `new_id`, `typo_height` (a font's line height: caption size and wrap, format.md) |
| `scripts/inverted_captions.py` | Whole-timeline inverted captions from one template word |
| `scripts/diff.py` | What changed between two projects; how new features get decoded |
| `scripts/harvest.py` | Builds `~/.claude/capcut/catalog/` from all the user's projects: every effect, transition, animation, mask, font, sticker with its id and a full block to clone. Run once per machine, again when the user has used new resources |
| `scripts/render_preview.py` | Rough MP4 of a saved project without CapCut: main track plus the video tracks above it (cuts, framing, B-roll timing), the voice as CapCut plays it, optional Whisper check for clipped words; `--captions` draws the text tracks with their fonts, `--mix` plays every sound |
| `scripts/mixdown.py` | Every sound in the project as CapCut plays it: voice / sfx / music stems and the mix, plus each sound effect's loudness against the voice |
| `scripts/cutout.py`, `scripts/fgmask.swift` | Background removal: link the masks CapCut computed, or write own masks (Apple Vision) in CapCut's format; check every cut-out clip |
| `scripts/faces.py` | Face box per main-track piece (Apple Vision, `faces.swift`) and the clip scale/position that puts the face at a set size and height; punch-ins are a bigger size |
| `scripts/proof_card.py`, `scripts/article_shot.js` | Proof-card PNGs (highlighter in 4 steps) from an article screenshot; the screenshot itself with phrase positions (headless Chrome) |
| `scripts/comet_shot.py` | A Perplexity Comet answer (dark mode) as a Shottr screenshot with its yellow highlighter, rendered from a few lines of text: proof screenshots without the user's computer (`reference/proof-cards.md`, last section) |
| `scripts/sfx_catalog.py` | Builds `~/.claude/capcut/sfx.md` from sound-effect folders: what each file sounds like (earshot tags), length, loudness, onset and peak time. Runs in earshot's venv, not the capcut one |

Read `reference/format.md` before writing anything to a project. For a resource (effect, transition, font ...)
look it up in `~/.claude/capcut/catalog/index.md`; if the catalog is missing, run `harvest.py`.

Sound effects: pick by description from `~/.claude/capcut/sfx.md` (run `sfx_catalog.py <folder>` for a folder
that is not in it yet) and place by the peak, not the file start: a whoosh is loudest mid-file, so start its
segment `peak` seconds before the cut. earshot lives in `~/claude-code/earshot` (install: its README); its tags
say what a sound is, not whether it suits the edit.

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
equal timeline times; when the clips' sound is separated (format.md), use `mixdown.py`'s `voice.wav` instead. Whisper invents words in the last ~0.1 s of a clip (many zero-length words: drop them) and
can garble very short words differently from run to run ("really" / "literally"); flag those spots for the user
to check by ear instead of guessing. Check captions against the transcript by text (every spoken word on screen
exactly once), and make sure such a check can fail before trusting a pass.

Jump cuts from `silencedetect`: a fixed noise threshold only fits the recording it was tuned on. Speakers often drop
20-30 dB at the end of a phrase, so on a quieter recording the same threshold cuts word endings (2026-10-21: -38 dB
turned "the rest of my life" into "the rent" on a clip peaking 8 dB lower; -50 dB, well above its -80 dB room floor,
kept every word). Transcribe the cut audio and read it before captioning; lower the threshold if endings vanish.

## Something not covered here

Decode it, do not guess: have the user make a copy of a project, change exactly one thing in the copy, then
`diff.py "before" "after"`. Then follow `/capcut-learn` to write it down and, if worth it, code it.
