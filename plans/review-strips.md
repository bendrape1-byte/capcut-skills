# Plan: review strips — let Claude see an edit the way the viewer sees it

Status: planned 2026-11-15, not started. Ben wants it built in its own session, after the Omar Costco video
("Costco2 Omar v1") is finished. Build it in `~/claude-code/capcut-skills/capcut/`; commit only after Ben has seen the
diff and said go.

## Why

Claude has no way to watch a video or hear sound. It sees still images (a vision model, and big images get shrunk
before it sees them) and reads numbers. Today it "checks" an edit with:

- `draft_info.json`: exact timing, scale, volume, but no picture;
- `scripts/render_preview.py`: Claude's own rough re-render of the project. It does **not** draw keyframes (punch-ins,
  fades), text animations (the caption pop-in), effects, transitions or masks, and draws captions as whole phrases.
  So Claude reviews a different video than the one Ben and the client see;
- contact sheets at 1 fps tiled 15x7: each frame ~130 px wide, too small to read a caption or judge a picture;
- `scripts/mixdown.py`: sound as dB numbers. Compound-clip audio that CapCut writes after "enhance voice" style
  edits (`Resources/combination/*_audio.m4a`) is encoded and unreadable by ffmpeg, so those seconds are not measured.

On "Costco2 Omar v1" (2026-11-15) the punch-ins were invisible in the preview; Claude had to crop frames by hand with
the keyframe maths to check them, and the first 12 s of sound could not be measured at all.

Goal: for every moment that matters, one picture Claude can read at a glance that shows **CapCut's real render**,
what is being said, and what is heard. Time turned into space, like a storyboard.

## What to build

`capcut/scripts/review_strips.py "Project name" OUTDIR [--export FILE] [--vs "Other project" --vs-export FILE]`

### 1. The real render
- Default source: a CapCut export of the project, not `render_preview.py`. `scripts/export_app.py "Project"` exports
  with CapCut's own Export button (takes the real mouse for about a minute; the Mac must be awake; read
  `reference/export.md`). It uses whatever settings the Export dialog had last time, usually Ben's 4K 60 fps; that is
  fine, downscale afterwards. Ask Ben before running it (it moves his mouse and brings CapCut to the front), and never
  on a project he has open: opening a project makes CapCut save it again.
- `--export FILE`: use an existing export (e.g. `~/Movies/CapCut/<name>/<name>.mp4`) instead.
- Fallback when there is no export: `render_preview.py` output, with a red "PREVIEW, NOT CAPCUT" banner on every strip.
- Check the export matches the project: duration within 0.1 s of `draft_info.json` `duration` (export_app.py does this).

### 2. The events to look at (from `draft_info.json`)
- Every overlay segment (video tracks with `flag` 2, photos and videos): in-point and out-point.
- Every punch-in: main-track segments with `KFTypeScaleX` keyframes; times of the first keyframe above 1.0 and of the
  return to 1.0 (keyframe `time_offset` is source time: subtract `source_timerange.start`, divide by speed; see
  `reference/format.md`, Keyframes).
- Every sound-effect segment (audio tracks that are not the voice; reuse `mixdown.stems()`): its start, plus its
  onset/peak from `~/.claude/capcut/sfx.md` where the file is listed.
- Jump cuts on the main track.
- Merge events closer than 0.3 s into one.

### 3. One strip per event
- 5 frames: event start - 0.2 s, start (the hit), start + 0.15 s, mid, end; each about 360 px wide (portrait 9:16),
  full frame, not cropped, so the caption and the picture are both visible.
- Under each frame: the timestamp, the caption word on screen / the word being spoken at that frame (from the text
  materials' `words`, see `capcut/SKILL.md` and `capcut-omar`), and the name + volume of any sound effect starting
  within ±0.1 s.
- Under the frames: a waveform of the export's audio over the strip's time span, with the word boundaries and each
  sound-effect onset drawn as ticks. The export's audio includes the encoded compound-clip sound, so nothing is deaf.
- Title line: event type, track, file name (picture or SFX), start-end.

### 4. Pages sized for Claude's eyes
- 4-5 strips per PNG page, long side at most ~1600 px (bigger images are shrunk before Claude sees them and text
  becomes unreadable). Write `OUTDIR/page_01.png` ... and `OUTDIR/index.md` listing which event is on which page.
- A first page with the whole timeline as a lane chart (main track, overlays, captions, SFX) so Claude can pick
  where to look.

### 5. Before vs after (`--vs`)
- Same events, two renders side by side: Ben's hand edit next to Claude's build (or v1 next to v2). This is how Claude
  learns Ben's eye, not just his numbers. Match events by time; mark events only one side has.

## Tests (ponytail: one small `test_review_strips.py`)
- Positive control: a pop-up at a known time in a known export must appear in the "hit" frame and not in the
  "start - 0.2 s" frame (pixel difference in the picture's box). Use "Costco2 Omar v1": costco logo at 0.87 s, punch-in on
  "99% fat free" at 4.20-4.87 s.
- Negative control: the same check one second away from any overlay must find nothing.
- The word labels: every caption word of the project appears on some strip exactly when the export shows it.

## Test material on this Mac
- "Costco2 Omar v1" (Claude's build, 2026-11-15) and Ben's version of it after his fixes.
- Ben's own Omar edits with exports: `~/Movies/CapCut/1031/`, `Goymart8/`, `TallowVsSeedoil/` (projects of the same
  names; TallowVsSeedoil's project folder is `1026-copy`).

## Done means
- On "Costco2 Omar v1": the strips show the 7 punch-ins zoomed and the fades on the Costco logo and the gigachad, which
  the old preview could not; the first 12 s have a waveform.
- `capcut/SKILL.md` Files table and Working pattern say: review with review strips from a real export; the preview
  is only a fallback.
- Report what Claude still cannot judge from strips (rhythm across many cuts, how funny something lands) so Ben
  knows what he still has to look at himself.
