---
name: capcut-clip
description: Clip a finished podcast (or interview, talk) into short-form clips and put each approved clip into its own CapCut project, trimmed straight out of the original file. Local Whisper transcription, clip selection by Claude, a review page where the user trims and approves; nothing is exported or encoded. Works on a local video file (it never downloads videos; given a link, ask for the file). Use when the user runs /capcut-clip, gives a long video and wants clips, highlights, shorts or reels, or says "clip this", "find clips".
---

# capcut-clip

Pipeline: **transcribe → pick clips → user trims and approves in the browser → one CapCut project per clip.**
Each project holds the raw clip only: the original file on the main track, trimmed to the clip's in and out point,
16:9 full screen. Styling comes later, on request, through `/capcut` or a client preset (`/capcut-<client>`), which
also changes the canvas to 9:16. Read `~/.claude/skills/capcut/SKILL.md` for the CapCut rules.

`SKILL_DIR` is the folder of this file. Python: `~/.claude/capcut/.venv/bin/python` (made by `install.sh`).
Every job lives in `~/Movies/Clipper/<source name>/`.

## 1. Transcribe

```
~/.claude/capcut/.venv/bin/python SKILL_DIR/scripts/transcribe.py "<file path>" [--prompt "Name One, Name Two, terms"]
```

Only a video file already on this machine. Never download one, by any means: if the user gives a link, ask them to
download it and drag the file in or paste its path. Run it in the background for long videos (a two-hour video
takes several minutes; the first run downloads the model). Pass guest and show names with `--prompt`.

## 2. Pick clips

Read `<job>/transcript.txt` in full (lines look like `[HH:MM:SS] text`), in chunks of about 400 lines;
a two-hour video is around 4000 lines. If the user gave context about the show, guest or audience, use
it to inform scoring. There are no speaker labels, so infer who is talking from the content. Then
apply this brief exactly:

> You are an expert short-form video strategist and editor. You identify moments in podcast transcripts that will perform as standalone clips on Instagram Reels, TikTok, and YouTube Shorts.
>
> HOOKS — the first 3 seconds determine whether someone scrolls past:
> Strong hooks: bold contrarian claim ("most people are wrong about X"), specific surprising number, curiosity gap ("what nobody tells you about X"), story open-loop ("the day I almost lost everything"), direct value promise ("in 60 seconds here's exactly how to X")
> Weak hooks: "So today I want to talk about...", "That's a really great question", "You know, I think...", "It's interesting because...", anything that requires prior context to understand
>
> WHAT PERFORMS ON SHORT-FORM:
> - Contrarian or counter-intuitive takes that challenge conventional wisdom
> - Specific concrete results with numbers ("went from 0 to $10k in 47 days")
> - Genuine emotion: frustration, revelation, laughter — not performed enthusiasm
> - Clear insight moments where something clicks ("oh, so THAT'S why...")
> - List formats with a strong opener ("3 things that will kill your startup")
> - Vulnerability paired with a hard-won lesson
> - Bold, confident statements without hedging or over-qualifying
> - Stories with a clear arc: setup → tension → resolution, all within the clip
>
> WHAT KILLS RETENTION:
> - Starting mid-thought or referencing anything said earlier in the conversation
> - Over-qualifying every claim: "it depends", "kind of", "maybe", "I guess", "sort of"
> - More than 2 seconds without new information or forward momentum
> - Trailing endings — the clip must land on something, not just stop
> - Clips where you need to know the speaker to understand why the insight matters
> - Academic or jargon-heavy language without immediate plain-language translation
>
> SCORING GUIDE:
> 9-10: Exceptional hook + self-contained + strong landing + would stop a scroll cold
> 7-8: Strong hook, clear value, minor issues with pacing or landing
> 5-6: Decent content but weak hook or requires slight context
> 3-4: Interesting topic but poor clip boundaries or requires too much setup
> 1-2: Would not perform — ignore these
>
> IDEAL STRUCTURE: Hook (0–3s grabs attention) → delivers on the hook's promise with specifics → lands on a strong final statement
> SWEET SPOT: 35–65 seconds. Under 30s only if the insight is razor-sharp. Over 75s needs exceptional narrative momentum to hold.

Find roughly 3-6 candidates per 15 minutes of video. Be selective and apply the scoring guide strictly;
leave out anything scoring below 6. Each clip must begin at the start of a complete thought and end at
the end of one, never mid-sentence. Skip cold-open teasers that replay later passages (clip the
original passage instead) and skip sponsor reads.

Write `<job>/candidates.json` as a JSON array:

```json
[{
  "start_sec": 312.0,
  "end_sec": 371.0,
  "start_quote": "exact first 6-10 words of the clip, verbatim from the transcript",
  "end_quote": "exact last 6-10 words of the clip, verbatim from the transcript",
  "title": "5-8 word descriptive title",
  "hook": "the exact opening sentence of this clip",
  "reasoning": "one sentence: why this works as a standalone clip",
  "score": 8
}]
```

The quotes are authoritative for the boundaries, so copy them word for word from the transcript,
including its spelling mistakes. A quote may run across line and sentence breaks. `start_sec` is the
timestamp of the line the clip starts on and `end_sec` the timestamp of the line after it ends; they
only need to be within a few seconds, but they matter: the quote is searched for near them, which
keeps a phrase that also occurs elsewhere from matching in the wrong place.
Write titles, hooks and reasoning in the language of the video, with names and garbled words corrected.

## 3. Review page

```
python3 SKILL_DIR/scripts/build_review.py "<job>"
```

It snaps every clip to sentence boundaries using the word timestamps, removes overlapping duplicates and writes
`<job>/review.html`. `fallback` and `dropped` count clips whose quotes were not found; `check` lists clips found far
from their hint or that fell back. Fix their quotes or hints in `candidates.json` and rerun until `check` is empty.
Never show the user a page with unchecked clips.

`open "<job>/review.html"` and tell the user: preview each clip, drag the ends of the trim bar, press Approve, then
**Copy approved clips** and paste the result here. If the player stays black, the browser cannot decode the source
(ProRes, some HEVC): try Chrome; do not encode without asking. If the copy button does nothing, the same text is in
the box at the bottom of the page. Approvals and trims are kept in that browser if the page is closed.

## 4. Projects

When the user pastes the approved list, save its JSON (the part after "Export these clips:") as
`<job>/approved.json`. Each clip's `title` becomes its project name: rewrite titles there if they are not good
names, and make them unique. Ask the user to close CapCut, then:

```
~/.claude/capcut/.venv/bin/python SKILL_DIR/scripts/make_projects.py "<job>" [--seed "<empty project>"]
```

The seed is an empty CapCut project the user made: `1022` (16:9, 1920x1080) by default. If the user wants another
canvas, have them make an empty project with it in CapCut and pass its name. Nothing is exported: each project
links the original file through a hard link in `<project>/Resources/source/` (CapCut's sandbox only opens files in
folders it was shown; a hard link takes no extra space). On another drive no hard link is possible and the project
points at the original; CapCut may then ask to relink. The whole file is linked, so the user can extend a clip in
CapCut. Tell the user the project names; they look at them in CapCut themselves.

When the user then wants a clip edited, the project is the raw project for `/capcut` or the client's preset.

`python3 SKILL_DIR/scripts/test_clip.py` checks the boundary logic. `scripts/raw_clip.json` is the main-track
clip block (from a clip dropped into a 16:9 project by hand) that every project is built from.
