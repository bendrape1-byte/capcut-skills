# Background removal (cut-out) by script

CapCut's "Remove background" (auto cut-out) on a video clip, set from outside CapCut. Typical use: a picture between
the speaker and their own background (a waving flag, a map, a skyline behind the person). Decoded from a user's hand
edit on 2026-11-05 and verified by writing the same day, three ways (below).

## The layering (hand edit)
1. Duplicate the speaker's clip and put the copy on an overlay track, above the main track.
2. Put the picture (e.g. a flag clip) on an overlay track between the main track and the copy, same time range.
   Track order is layer order (format.md), so the order is: main track → picture → copy.
3. Tick "Remove background" on the copy: only the person (and other foreground objects) stays visible on top.
4. Mute the copy (the main track plays the voice) and lower the picture's opacity, e.g. `clip.alpha` 0.24.
The copy keeps the original's framing and keyframes (scale, position, push-ins), so both move together.
Muting by hand wrote `volume` 0.001 (-60 dB, still a sound source); by script write 0.

## In the file
- The cut-out sits on the copy's **video material**: `matting.flag` 3 = ticked; `matting.path` =
  `<draft placeholder>/matting/<folder>` (the same `##_draftpath_placeholder_…_##` prefix as the media paths);
  `matting.custom_matting_id` an upper-case UUID. Everything else in `matting` stays at its defaults.
- The mask is a cache in the project folder, `matting/<folder>/2/`:
  - `mask/<µs>`: one raw 8-bit grey image per source frame, 448x256 for a 16:9 source (stretched, not letterboxed),
    255 = keep; the file name is the frame's source time in µs (ffprobe `pts_time` × 1e6, rounded);
  - `maskinfo/<µs>`: `{"boundingBox": {"left", "top", "right", "bottom" (0-1), "width": 448, "height": 256}}`;
  - `mocf`: `{"desc": {"num": N}, "data": "t1,t2,…,"}` (the frame times, CapCut ends the list with a comma);
  - `matting_result.json`: `{"result_time_range": [{"end": µs, "start": µs}]}`.
  CapCut's own result covers more source time than the clip (computed around it); ~110 KB per frame.

## What CapCut does with a script-written clip (verified by writing, 2026-11-05)
- `flag` 3 and an empty `path`: on opening, CapCut computes the mask into a new `matting/` folder, but the clip shows
  **no** cut-out and the path stays empty: the box is ticked, the copy covers the picture.
- The path written to that computed folder (CapCut closed, then reopened): the cut-out shows.
- Own masks (Apple Vision, foreground instances) written in the layout above, path set: the cut-out shows, clean.
  CapCut kept those masks byte for byte, moved them into a folder named its own way, added frames outside the
  clip and rewrote the path itself, so the folder name a script picks does not matter. The user judged CapCut's own
  mask slightly more accurate at the edges.

## Script
`scripts/cutout.py "<project>" [--own]` (CapCut closed): links every ticked clip with an empty path to a folder
CapCut computed that covers its source range; with `--own` it writes Vision masks (`fgmask.swift`) for the rest;
then checks every ticked clip (folder there, frame list = mask files, range covers the clip). Two ways to a cut-out:
- best edges: write the layering with `flag` 3 and an empty path → the user opens and closes the project once →
  `cutout.py` links CapCut's masks;
- one pass: write the layering, then `cutout.py --own`.
A portrait (9:16) source is not verified: the script assumes 256x448.
