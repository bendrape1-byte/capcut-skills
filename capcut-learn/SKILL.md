---
name: capcut-learn
description: Take a finished video apart and rebuild its edit in CapCut - measure every frame and the sound, list each part of the edit (cuts, framing and zooms, captions, B-roll, transitions, effects, grade, sound effects, music), map each to what the capcut skill, the user's resource catalog and presets can do, then build the closest copy and compare it with the original. Use when the user runs /capcut-learn, gives a reference video and says "make it like this", "copy this edit", "replicate this style", "learn this video", or wants to know how a video was edited.
---

# capcut-learn

Reference video in, CapCut project out that looks and sounds as close to it as the resources allow, plus a written
breakdown. Builds on the `capcut` skill: read its `SKILL.md` first. A CapCut mechanism the skill does not know yet
goes through `/capcut-learn-project`; a look worth keeping goes into a preset with `/capcut-new`.

## What to get from the user

- **The video**: a local file. Given a link, get the file first (ask, or use the usual download route).
- **Context**: what to copy (the whole edit, or only the captions / pacing / sound), whose footage the copy is built
  from, and which client or preset it is for. Without footage of their own there is nothing to build on (the
  reference has its captions burned in): deliver the breakdown and the build plan, and say so.

## 1. Measure

```sh
~/.claude/capcut/.venv/bin/python ~/.claude/skills/capcut-learn/scripts/analyze.py VIDEO OUTDIR
~/.claude/capcut/.venv/bin/python ~/.claude/skills/capcut-learn/scripts/sfx_track.py VIDEO OUTDIR
~/claude-code/earshot/.venv/bin/earshot timeline VIDEO --video VIDEO > OUTDIR/sound.txt   # if earshot is installed
```

`sfx_track.py` after `analyze.py` (it puts the word and the picture event beside each hit): splits the sound into
speech, music and effects (a separation model, ~149 MB, downloaded once; about 2.5x the video's length on 2 CPU
threads in a Linux container, untimed on a Mac) and lists the hits on the effects track in `effects.tsv`, with one
clip per distinct sound in `sfx/`.

OUTDIR goes beside the video or in the scratchpad, never into the capcut-skills repo. 15 s for a 19 s 1080x1920 ad.
The script docstring lists the files. Code covers every frame (`changes.tsv`); Claude looks only at the frames that
matter, because it sees still images and big images get shrunk before it sees them.

## 2. Look and listen

In this order:

1. `every_1s_*.png`: format, shots, framing, grade, where text sits, slow moves (keyframed zooms, fades).
2. `events_*.png` with `events.tsv`: every jump in the picture (cuts, B-roll in and out, flashes, punch-ins). The
   score does not say what kind: a cut between two shots of the same person scored 4, a picture popping in 3.5. Look.
3. `words_*.png` with `words.json`: what the captions show at each spoken word. This is the caption system: words
   per caption, how a word comes in (pop, fade, colour change), when a line clears, which words get a bigger style.
4. Detail where a sheet is too small: `analyze.py frame VIDEO T OUT.png [X Y W H]` (full size, crop in fractions).
   For a transition, take frames 2 before to 2 after the event (one frame = 1/fps s).
5. Sound: `sound.txt` (earshot) for loudness, sections, music or not; `spectrogram.png`, `loudness.tsv`.
   Sound effects: `effects.tsv` first, not the hits in `sound.txt` (those come from the full mix, where speech and
   music hide most effects). Each group's clip `sfx/F1.wav` ... goes to `earshot describe` and `earshot match`
   against the library; `stems/effects.wav` to `earshot timeline` when a stretch needs a closer listen. The
   `type` column is a coarse hint, like earshot's tags. Use the earshot skill for any judgement about sound.

## 3. Write the breakdown

`OUTDIR/breakdown.md`:

- **Header**: size, fps, length, shot count and average shot length, caption words per screen and font look,
  colours, grade, loudness, music yes or no.
- **One row per part of the edit**, in time order: time | layer (cut, framing/zoom, B-roll/overlay, transition,
  effect/flash, caption, graphic, grade, sound effect, music, voice) | what is seen or heard | CapCut route (below) |
  sure / guess.
- **Rules**: what repeats ("every cut to B-roll gets a white flash and a shutter", "keyword line every 3-5 words").
  The rules are what gets rebuilt; single rows show where they apply.

## 4. Map to resources

For each row, in this order, take the first that fits:

1. A preset that already does this look (`~/.claude/skills/capcut-*/SKILL.md`): fastest base, and its template
   project already has the fonts and effects.
2. The user's catalog `~/.claude/capcut/catalog/` (`index.md` first): every effect, transition, animation, font and
   mask they have used, with ids and a block to clone. Pick the nearest by look, and say it is the nearest.
3. The `capcut` skill: `reference/format.md` sections, its techniques (inverted captions, proof cards, punch-ins
   with `faces.py`, masks, blend modes) and scripts.
4. Sound effects: `~/.claude/capcut/sfx.md` (the user's library, tagged by earshot).
5. B-roll the footage does not have: `/js3d-broll`, `/anatomy-broll`, pictures. Say which shots are substitutes.

A row with no route is a **gap**: list it. If the gap is a CapCut feature, it goes to `/capcut-learn-project` after
the user has shown it once by hand.

## 5. Build

With the `capcut` skill's rules (copy, never the user's project; CapCut closed while writing) and the preset if
there is one. Same order and timing as the reference, scaled to the user's footage and words.

## 6. Compare

Export the copy (`capcut/reference/export.md`: the user's Export button, or `export_app.py` when they are away and
agree), then:

```sh
~/.claude/capcut/.venv/bin/python ~/.claude/skills/capcut-learn/scripts/analyze.py COPY.mp4 OUTDIR/copy
~/.claude/capcut/.venv/bin/python ~/.claude/skills/capcut-learn/scripts/analyze.py pair REFERENCE COPY.mp4 OUTDIR/pairs T1 T2 ...
```

Compare at matching moments (same rule, not the same second when the footage differs): caption look and timing,
framing, transitions, grade, pacing (shot length), loudness. Fix what is fixable, at most two rounds, then hand over
with the list of what still differs and why. `render_preview.py` is no substitute: it draws no keyframes, effects,
transitions or text animations.

## Limits (say them, do not hide them)

- **Fonts**: the closest font in the catalog, not the reference's exact font.
- **Effects, transitions, animations**: nearest match by look from the catalog, not the original id.
- **Keyframes**: start, end and size are measured; the easing curve is a guess.
- **Their B-roll, music and sound files** are not reusable: describe them, substitute, or leave a placeholder.
- **Sound effects** are hard to find under speech. Test 2026-12-04 on a 19 s 9:16 ad with 30 sound-effect clips in
  its CapCut project: earshot's tagged events on the full mix landed within 0.1 s of 6 of them. `sfx_track.py` on
  the separated effects track, 2026-12-14, synthetic effects (whoosh, ding, click, shutter, riser, pop, bass hit)
  mixed into two real soundtracks 6-14 dB under them, 16 each: AI voices and music, 11 of 16 within 0.1 s and no
  false hits (the full mix: 4 of 16); a phone-filmed ad with room sound, 5 of 16 (mix 4), and room sound leaks
  into the effects track (16 hits on the original alone). The synthetic pops and bass hits went to the music
  track in both. Not yet measured on a real edit: `sfx_track.py score OUTDIR "Project"` compares `effects.tsv`
  with a project's own sound effects (the test to run on the ad above). Treat `effects.tsv` as candidates and
  listen to each.

Measured on the same ad (ground truth: its CapCut project): all 5 main-track cuts were among the 22 events, with
scores 4 to 41. Word captions were mostly below the event threshold; `words_*.png` showed every caption state.
