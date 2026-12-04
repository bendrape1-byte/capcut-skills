# CapCut project format (Mac, CapCut 9.x)

Learned by diffing (`scripts/diff.py`) and by scanning all ~195 local projects. Each fact says how it was verified.
Not an official format; recheck after CapCut updates.

## Basics

- A project is a folder in `~/Movies/CapCut/User Data/Projects/com.lveditor.draft/<name>/`. The edit is in
  `draft_info.json` (plain JSON; mirrored in `template-2.tmp` and `Timelines/*/draft_info.json`, write all of them).
- All times are **microseconds**, aligned to frames (30 fps: 1 frame = 33333 µs).
- `tracks[]` hold `segments[]`. A segment has `target_timerange` (where on the timeline), `source_timerange`
  (which part of the media), `clip` (scale, transform x/y, rotation, alpha, flip), `material_id` (the main material) and
  `extra_material_refs` (speed, canvas, transitions, animations, ... by id).
- `materials.<kind>[]` hold the things segments point to. Compound clips nest a whole draft in
  `materials.drafts[].draft` (same structure inside).
- **Track order is layer order:** a track later in `tracks[]` is drawn over the ones before it; the main track is
  first. Seen 2026-11-05 in a hand edit (main track, a picture above it, a cut-out copy of the speaker on top:
  `cutout-background.md`) and in a script-built long-form project of the same week; `render_preview.py` and
  `export.py` draw in that order.
- CapCut must be closed while a script writes a project; it overwrites files on save.

## Resources (effects, transitions, animations, fonts, masks)

A resource-backed material has `resource_id`/`effect_id` plus `path` into
`~/Library/Containers/com.lemon.lvoverseas/Data/Movies/CapCut/User Data/Cache/effect/<id>/<hash>`.
**The id is what counts.** If the cache folder is gone, CapCut downloads it again when the project opens and
rewrites `path` to the new `<hash>` folder. Verified 2026-10-15 on "0615 (1)" (Shake, Smoke). Not yet verified
for a project built by script. Full blocks to clone: `~/.claude/capcut/catalog/<kind>.json` (run `scripts/harvest.py` first).

## Keyframes

Verified by diff 2026-10-15 ("0615 (1)" vs "0615 (1)-copy": saturation 19 -> 0 over ~1 s on the adjustment layer).
**Verified by writing, 2026-10-15:** project "0615 kf-test", built with `scripts/capcut.py keyframe()`, opened in
CapCut: saturation 0.39 -> -1.0 over 2 s turned grey, and a ScaleX/PositionX/PositionY/Rotation set on a clip
trimmed 8.97 s into its source zoomed 1.0 -> 1.5 in its first second. Writing keyframes by script works.

Keyframes live **on the segment**, in `segment.common_keyframes[]`, one entry per animated property:

```json
{"id": "<uuid>", "material_id": "", "property_type": "KFTypeSaturation",
 "keyframe_list": [
   {"id": "<uuid>", "curveType": "Line", "time_offset": 0,       "values": [0.3876],
    "left_control": {"x": 0.0, "y": 0.0}, "right_control": {"x": 0.0, "y": 0.0}, "string_value": "", "graphID": ""},
   {"id": "<uuid>", "curveType": "Line", "time_offset": 1166666, "values": [0.0],
    "left_control": {"x": 0.0, "y": 0.0}, "right_control": {"x": 0.0, "y": 0.0}, "string_value": "", "graphID": ""}]}
```

- **`time_offset` is in source-media time: `source_timerange.start` + (seconds into the segment x `speed`),
  not timeline time.** A clip trimmed to start 3.97 s into its file has its first keyframe at 3966666.
  Verified by scan (1894 of 1916 segments fit; only 953 fit "from segment start") and by the kf-test write.
- The top-level `keyframes` dict stays empty; ignore it.
- CapCut also set the static value on the material (`effects[saturation].value`) to the last keyframe value.
  Write both, the keyframes win during playback.
- Value scale for adjustments: UI 19 is stored as 0.3876, so **stored = UI / 50** (UI range -50..50).
  Verified for saturation at 19 and -50 (written -1.0 shows full grey); other adjustments probably use the same scale. Check with one diff before relying on it.
- Changing the adjustment gives its `effects` material and its `placeholders` entry new ids; the segment's
  `material_id` follows. Ids only need to be unique and consistent.
- **A zoom goes in `clip.scale` (and `KFTypeScaleX`), never in `segment.uniform_scale.value`.** That field stays
  `{"on": true, "value": 1.0}`. Scan 2026-11-18: 1.0 on all 9,288 segments that have it in 79 projects, 5,792 of
  them scaled (an earlier scan, 2026-11-04: all 3,538 scaled clips). Seen 2026-11-04: two builds that also wrote
  the zoom into `uniform_scale.value` showed their zoomed clips stretched wherever those clips had ScaleX keyframes
  too; the next build wrote 1.0 and the user saw them right.

### Property types used in your projects (scan of all projects, count = keyframe tracks)

| property_type | uses | values look like |
|---|---|---|
| KFTypeScaleX | 1704 | 2.03 (1.0 = fitted to canvas; the uniform scale: a ScaleX keyframe alone zooms both axes, verified by kf-test) |
| KFTypePositionX / KFTypePositionY | 410 each | -1..1 per half canvas, like `clip.transform` |
| KFTypeRotation | 369 | degrees |
| KFTypeVolume | 84 | 1.0 = 100 % |
| KFTypeAlpha | 45 | 0..1 (opacity) |
| KFTypeCommonMask* (Feather, PositionX/Y, Rotation, SizeWidth/Height, RoundCorner, Expansion) | 4-44 | mask parameters |
| KFTypeScaleY | 24 | only when width/height are unlinked |
| KFTypeBrightness, KFTypeContrast, KFTypeSaturation, KFTypeBlack, KFTypeVignetting | 1-6 | adjustment values (/50) |
| KFTypeLUT, KFTypePrimaryColorWheelIntensity | 1-8 | 0..1 |
| KFTypeEffectAdjustParam1, `effects_adjust_*` (blur, rotate, intensity, speed, size, ...) | 1-17 | parameters of a video effect, 0..1 |
| KFTypeContourPath | 1 | pen-mask outline points |

### Easing (`curveType`)

`Line` (linear, 5869 uses), `FreeCurveInOut` (713), `FreeCurveIn` (79), `FreeCurveOut` (64), `CurveInOut`,
`CurveOut`. Eased keyframes carry bezier handles: `right_control` points to the next keyframe, `left_control`
back to the previous one, `x` in µs and `y` in value units, e.g.
`{"curveType": "FreeCurveInOut", "right_control": {"x": 816000.0, "y": 0.0139}}`.
**Preset "Quad Ease"** (verified by diff 2026-10-15, B-roll at 0 s in "0615 (1)-copy (1)", and matches older
projects): both keyframes get `curveType: "FreeCurveInOut"`. Handles, with span = time between the two keyframes and
delta = value change:
- first keyframe: `right_control = {x: 0.48 * span, y: 0.04 * delta}`
- second keyframe: `left_control = {x: -0.48 * span, y: -0.04 * delta}` and `graphID` = id of a new entry in the
  top-level `keyframe_graph_list`: `{"id": <uuid>, "resource_id": "7418179015053152769", "resource_name": "Quad Ease",
  "source_platform": 1, "graph_points": []}`. One graph entry per keyframe track (PositionX, PositionY, ScaleX each).
- Rotation (unchanged value) stays `Line`.
Other presets: not yet decoded.

## Speed (constant)

Verified by diff 2026-10-15 (B-roll at 3.27 s set to 1.57x):
- `segment.speed = 1.57` and the segment's `speeds` material (in `extra_material_refs`) `speed = 1.57`, `mode: 0`,
  `curve_speed: null`.
- `target_timerange.duration = source_timerange.duration / speed` (3558667 / 1.57 = 2266667).
- Existing keyframes are left untouched because they are in source time (see Keyframes).
Speed ramps (`curve_speed`): not yet decoded.

**What else has to move: not worked out.** By the format, a script that changes a clip's speed changes that one
segment: every other segment, on every track, keeps its own `target_timerange`. So everything after the clip
(later clips, captions, sound effects, music) has to be shifted by the script, and a caption over the clip cut or
stretched, with its `words` times if it has them (Text captions). Not tested, and there is no helper: one
per-video script has done the same for removed pauses (voice split, captions shortened, effects moved), nothing
for speed. `inverted_captions.py` stops on a main track that mixes speeds.

## Mirror (flip)

Written by script 2026-11-18 and checked on CapCut's own export, not by a look in the editor: a 16:9 project with
38 main-track clips, six of them punch-ins (`clip.scale` 1.168, `transform.x` -0.023). Frames of the new export
against the export from before the change: 54-59 dB PSNR against the old frame mirrored, 16 dB against the old
frame as it was, punch-ins included. No hand-made flip existed in any local project to diff against.

- `clip.flip.horizontal = true` on the segment mirrors the clip's picture inside the clip. Nothing else in the
  segment or its material changes. `flip.vertical` sits next to it; not tested.
- The flip does not touch position: `clip.transform` moves the already flipped picture. A clip that is off centre
  (a punch-in framed on a face) needs `transform.x` negated as well, or the zoom lands where the face used to be.
  Flip plus negated x is the exact mirror of what the clip showed before. By the same geometry `rotation` and the
  values of `KFTypePositionX` / `KFTypeRotation` keyframes change sign; all of those were 0 in the test, so that
  part is not verified.
- Mirroring a person moves them to the other side of the frame. Whatever was placed beside them (a picture next
  to the face, an off-centre caption) is still on the old side and can now cover them: negate its `transform.x`
  too, without flipping it. Centred things stay. In the test nine pictures at x ±0.53..0.62 moved; captions and
  full-screen overlays at x 0 did not.
- Readable things in the footage itself (signs, logos, shirt prints) read backwards afterwards, and tattoos or a
  hair parting change sides. Look at a frame before delivering.
- Not decoded: what a mask, or an effect limited by a mask, does on a flipped clip (whether `centerX` follows the
  flip).

## Masks

Verified by diff 2026-10-15 (Circle mask on the B-roll at 1.33 s): a `materials.common_mask` entry, referenced from the
segment's `extra_material_refs`:
```json
{"type": "mask", "name": "Circle", "resource_type": "circle", "category": "video", "resource_id": "7374021188315517456",
 "path": ".../Cache/effect/1068046525/<hash>",
 "config": {"width": 0.28, "height": 0.5, "centerX": 0.0, "centerY": 0.0, "rotation": 0.0, "feather": 0.0,
            "expansion": 0.0, "roundCorner": 0.0, "invert": false, "aspectRatio": 1.0}}
```
Mask resources sit under numeric cache folders (not named by resource_id). Other shapes: `~/.claude/capcut/catalog/common_mask.json`
(Split, Rectangle, Filmstrip, Pen). Animate with `KFTypeCommonMask*` keyframes.

**Mask position:** `config.centerX/centerY` are in half-canvas units: centerY = UI Y in px / (canvas height / 2),
positive = up (centerX presumably the same with the width). Read from three hand-moved Text masks on a 1920x1080
canvas, 2026-10-19 (0.5416 = 292 px, 0.5925 = 320 px, 0.1164 = 63 px); written as 292 / 540 into a project the
user then finished and exported without complaint.

### An effect on a clip, limited by a mask

Read by diff 2026-11-15 from a hand-made project (Blur on a clip, Rectangle mask on the effect, inverted, so
everything but one region of the picture is blurred). Written by script the same day into three projects (the
effect cloned with fresh ids, mask config changed). Verified 2026-11-16: the user opened them in CapCut, the blur
sits where the mask numbers put it.

An effect applied to a clip is a `materials.video_effects` entry referenced from the segment's
`extra_material_refs` (`apply_target_type: 0`, `render_index: 11000`, `time_range: null`). Blur:
`effect_id` = `resource_id` = `7399464929830423813`, strength in
`adjust_params: [{"name": "effects_adjust_blur", "value": 0.5, "default_value": 0.5}]`.

The mask sits inside the effect, not in `common_mask`: `enable_mask: true` and
```json
"effect_mask": [{"id": "<own id>", "type": "video_effect", "category": "effect", "name": "Rectangle",
  "resource_type": "rectangle", "resource_id": "7374021450748924432", "path": ".../Cache/effect/1036120016/<hash>",
  "config": {"width": 0.1455, "height": 0.1270, "centerX": 0.0054, "centerY": 0.7395, "rotation": 0.0,
             "feather": 0.12, "expansion": 0.0, "roundCorner": 0.0, "invert": true, "aspectRatio": 1.0}}]
```
(plus an empty `text_config`). `invert: true` = the effect acts everywhere except inside the shape. When cloning,
give the effect and its `effect_mask[0]` new ids.

**Units are fractions of the clip, not of the canvas:** `width`/`height` = share of the clip's own width/height,
`centerX`/`centerY` = -1..1 from the clip's centre to its edge, y up. The mask travels with the clip, so
`clip.scale` and `clip.transform` do not enter. Two hand-placed masks on a 1512x982 clip in a 1080x1920 canvas,
each on a region whose position was measured in the source frame: region 215x121 px centred at (759.5, 126.5) read
0.1455 x 0.1270 at (0.0054, 0.7395) = 220x125 px at (760, 128); a region centred at (545, 246.5) read
(-0.2795, 0.4985) = (545, 246). In half-canvas units both would lie outside the clip. The half-canvas note above
was measured on a layer that fills the canvas, where both rules give the same numbers; a `common_mask` on a
smaller clip has not been measured.

Some effects in that project held two `effect_mask` entries (a default 0.32 x 0.5 rectangle at the centre, not
inverted, beside the placed one). How several masks combine is not decoded.

**Putting a point of the clip at the canvas centre** (to frame the masked region): with `k` = the fit factor
(canvas_w / clip_w for a clip fitted to the width) and (cx, cy) in source px,
`transform.x = -(cx - W/2) * k * scale / (canvas_w / 2)`, `transform.y = (cy - H/2) * k * scale / (canvas_h / 2)`.
The video still covers the canvas while `|x px| <= W*k*scale/2 - canvas_w/2` (same with heights for y). A
hand-framed segment matched this within 20 px (x) and 52 px (y); a second one, whose region lies near the clip's
top edge, sat 6 px inside that cover limit.

### A 16:9 picture inside a 9:16 canvas: the letterbox layer

The user's own technique, read from his hand edit of `m8b2_9-s2_v1` on 2026-12-03. He made it in CapCut and looked
at it there; a script has not written one yet. The problem it solves: on a 9:16 canvas a 16:9 clip at scale 1.0 is a
band across the middle (fitted to the width, black above and below). Any zoom (`clip.scale` > 1, a punch-in
keyframe) makes the picture taller than the band, so it spills into the black and the video stops looking 16:9.
His answer is one layer that masks the band, so every zoom, pan or B-roll under it is cropped to the 16:9 window:

- **A black picture over the whole ad:** CapCut's library image `黑` ("black", 300x170, `type: "photo"`, path in
  `Cache/onlineMaterial/`), one segment from 0 to the end on its own video track. Scaled to cover the canvas
  (`clip.scale` 3.19: fitted to 1080 wide it is 1080x612, so ×3.19 = 3450x1955 covers 1080x1920).
- **A Rectangle `common_mask` on it, `invert: true`:** the black shows everywhere except inside the rectangle.
  `width` 1.002, `height` 0.309, centre 0/0. Mask units are fractions of the clip's own displayed size (see above):
  0.309 × 1955 px = 605 px ≈ the band, 1080 × 9/16 = 607.5 px; width 1.0 × 3450 px is wider than the canvas.
  To compute it: `height = canvas_w * 9/16 / (fit_h * scale)`, where fit_h is the picture's height fitted to the canvas.
- **Track order:** above the main video, the adjustment layer and any B-roll; below the captions and the badge, so
  text can still sit across the band edge if wanted. Track order = layer order (Basics).

With it in place, picture changes stay free: punch-ins, B-roll and framing under it are always seen as a 16:9 band.
A 16:9 clip (B-roll, a 1920x1080 transparent caption clip) at scale 1.0 fills exactly the band. Not decoded: whether
a flat colour block (the canvas background) would do the same; his way needs no new resource.

## Blend modes

Verified by diff 2026-10-15 ("Screen" on a new B-roll at 5.53 s): a `materials.effects` entry with `type: "mix_mode"`,
referenced from the segment's `extra_material_refs`, `value` = opacity of the blend (1.0):
`{"type": "mix_mode", "name": "Screen", "effect_id": "871339", "resource_id": "6758325170760323597",
  "path": "/Applications/CapCut.app/Contents/MacOS/../Resources/MixMode/d9c1d4ca7ab91df4f48d12b339f2da88", "value": 1.0}`
Blend modes ship inside the app (no download). The full list is
`/Applications/CapCut.app/Contents/Resources/MixMode/MixMode.json`: effectId / resourceId / folder for 10 modes,
by internal name: color_filter (= Screen, verified), multiply_blend_mode, over_lay, soft_light, glare_pc, bright_en,
dark_en, color_dodge, darken_color, linear_deepening. UI name of the others is a guess until used once.

## A new segment needs its helper materials

A clip added by hand came with one each of: `speeds`, `placeholder_infos`, `canvases` (canvas_color),
`material_animations`, `sound_channel_mappings`, `material_colors`, `vocal_separations` (plus `loudnesses` on
copies). Cloning an existing segment with all its `extra_material_refs` brings
these along; that path is proven.

## Inverted captions

Adjustment layer + flipped luma curve + Text mask, one segment per word: `inverted-captions.md`.

## Facts from a working builder (a client preset that built full edits, CapCut 9.4, 2026-10-13)

- **Staging while CapCut is open (2026-12-03):** `CAPCUT_ROOT=<folder>` makes `capcut.py`, `mixdown.py`,
  `render_preview.py` and `faces.py` work in that folder instead of CapCut's (put copies of the source projects
  there); `capcut_closed()` is true in a stage. When CapCut is closed, `capcut.install(stage, name)` moves the finished
  project in, rewrites the stage's paths inside it and lists it. A stage path must not be a prefix of anything else.
- **Sandbox:** CapCut can read `~/Movies`, but shows "file not accessible" for files in folders it was never shown.
  Copy every inserted file into the project folder (e.g. `<project>/Resources/inserts/`) and point `path` there.
- **Clips shorter than 3 frames are dropped** by CapCut (video, audio and text segments alike).
- **Short pieces in a row: compute their bounds in whole frames.** `us(t)`, `us(t + 0.1)`, ... each round on their
  own (Python rounds a half to even, and float error decides what counts as a half), so 3-frame steps from 1.35 s
  came out 4, 2, 4 frames and the 2-frame piece would vanish. Seen 2026-10-30 in a file check; fixed with
  `f = round(t * 30)` and bounds `f, f + 3, f + 6`.
- **Timeline ranges from frames: duration = us(end) - us(start)**, never us(length): both round on their own and
  a piece can end 1 µs after the next one starts, which `verify` reports as an overlap (2026-11-23).
- **Scale 1.0 = fitted into the canvas.** To fill a width/height: `fit = min(canvas_w / w, canvas_h / h)`, then
  `scale = max(canvas_w / (w * fit), area_h / (h * fit))`.
- **Non-square pixels:** some stock clips are stored 1920x1080 but shown wider (`sample_aspect_ratio` in ffprobe).
  Multiply the width by the SAR before the scale maths, or the clip leaves a gap.
- **Transitions** sit in the outgoing segment's `extra_material_refs` (a `materials.transitions` entry, `duration`
  in µs). From a script-built long-form project, 2026-11-04/05:
  - CapCut fills a transition by repeating the outgoing clip's last frame, **its sound included**. On a talking clip
    the end of the sentence played twice (heard by the user). Fix that held: take the sound off that clip so it
    plays from an audio track (Separated sound, below); heard right the next day.
  - On opening a project CapCut floors each transition's length to an even number of frames: 0.375 -> 0.333 s,
    0.24 -> 0.2 s, 0.405 -> 0.4 s; 0.333 and 0.467 stay.
  - Lengths CapCut gives by default: Slide Left 0.333 s, Glare II and Black Fade 0.467 s (also the most common
    values in a scan of 79 projects, 2026-11-18).
- **Other Macs:** resource paths contain the home folder of whoever made the template
  (`/Users/<name>/Library/Containers/com.lemon.lvoverseas/...`). Replace it with the current user's home when
  building from someone else's template.
- **New project from a template:** copy the folder, then in `draft_meta_info.json` set a new `draft_id`,
  `draft_name`, `draft_fold_path` and `tm_duration` (µs). CapCut lists it without any other registration.
  `draft_cover.jpg` (and `Timelines/*/draft_cover.jpg`) is the thumbnail; any JPEG works.

## Text captions (normal text, not masks)

Seen in hand-made projects and cloned by a working builder, 2026-10-19: a text segment's `material_id` points to a
`materials.texts` entry whose `content` is a JSON string: `{"text": "...", "styles": [{"range": [0, len], "font":
{"path": ...}, "size": 15, "fill": {...}}]}`. To reuse a hand-styled caption, clone the segment with all its
`extra_material_refs`, then change `text` and every style's `range` (re-serialise `content`). Position and size are
the segment's `clip.transform` / `clip.scale`; in/out animations ("Path Writing", "Fade In") come along in its
`material_animations` ref.

**Size and line wrap.** CapCut sizes text by the font's typo line height:
**em px = 0.00573 x canvas width x `size` x `clip.scale` / typo height**, typo height = (OS/2 `sTypoAscender` -
`sTypoDescender`) / `unitsPerEm` (`capcut.typo_height(font)`), and the text material's `letter_spacing` adds
`letter_spacing` x em per gap between characters. Measured 2026-10-30 in 6 exports: 7 fonts (Montserrat Bold and
Light, Object Black, Europa Grotesk, Helvetica Neue Bold, Cinderblox, Bradley Hand), 1080x1920 and 1920x1080
canvases, 22 caption widths all within 3 % (5 more thrown out after looking: background in the caption colour, or a
second caption overlapping). One factor for all fonts was off by up to 25 %; scaling with the canvas height instead
of the width was 1.79x off on 16:9.

Every text material has `line_max_width` 0.82 (all 11922 in a scan of 228 projects): a line wraps once it is wider
than about 0.82 x canvas width at `clip.scale` 1. In one export a phrase at 88 % of that stayed on one line and one
at 98 % wrapped, so keep lines under ~90 %. Check a caption before writing it, with the font from `styles[].font.path`:

```python
from PIL import ImageFont
em = 0.00573 * 1080 * size / capcut.typo_height(font_path)        # px at clip.scale 1 on a 1080-wide canvas
w = em * (ImageFont.truetype(font_path, 100).getlength(text) / 100 + letter_spacing * (len(text) - 1))
assert w < 0.9 * 0.82 * 1080, f"would wrap: {text}"
```

**Caption templates and word timings.** A caption made with one of CapCut's subtitle templates (auto captions with
a template applied) is linked differently from plain text: the segment's `material_id` points to a
`materials.text_templates` entry (`type: "text_template_subtitle"`, `resource_id` = the template, e.g.
7331663868449557766, one word popping in at a time), and that entry's `text_info_resources[0].text_material_id`
points on to the `texts` material (with a second `extra_material_refs` list in there); the segment's own refs hold
the caption animation and the text effect. The `texts` material carries the word timings the template animates by:
`words: {"start_time": [...], "end_time": [...], "text": [...]}`, milliseconds from the segment's start, one entry
per word and one per space (`"alright", " ", "you", " "`). Read 2026-11-04 from five hand-made projects, the links
again 2026-11-18; scan 2026-11-18: 402 `text_templates`, 412 of 4,708 text materials with `words`. To write one,
clone the caption segment, its template entry and the `texts` material behind it (a clone of the segment's refs
alone, like `capcut.clone()`, leaves every copy sharing one `texts` material), then set `content` (text and style
ranges) and `words`. **Does not work (2026-11-18):** 75 captions written this way (Safeway's 逐字弹出黑体 caption cloned with fresh ids, `content` and `words` set, also on a caption track with `flag` 1) showed only the template's sample text "THE QUICK BROWN FOX" at 0 s and nothing elsewhere in CapCut's player. The look was rebuilt as plain one-word texts instead (ZY Resolve 14, white, text shadow, Zoom In 0.15 s), which CapCut played and exported: Omar Group calls `code/omar_caps.py`.

CapCut's auto captions break at every cut. The hand routine around it (the user's, 2026-10-14): pack the timeline
into one compound clip, generate the captions on it, apply the template, undo the compound. A script writes
captions directly, so a phrase can simply run across cuts.

**Background box.** On the `texts` material: `background_style` (0 = none in 4,463 of 4,708 text materials, 2 in
200, 1 in 45; scan 2026-11-18), `background_color` (`"#000000"`), `background_alpha`, `background_round_radius`,
`background_width` / `background_height`, `background_vertical_offset` / `background_horizontal_offset`. Read
2026-11-17 from a hand-styled caption (style 2, alpha 0.416, radius 0.27: a dark rounded box). Verified by writing,
2026-11-18: 51 captions cloned from that one block with other texts, opened and exported by the user. What
styles 1 and 2 differ in is not decoded.

## Adding a video or image overlay

Overlay tracks are `type: "video"` with `flag: 2` (the main track has `flag: 0`). Built by script and checked in
CapCut, 2026-10-19: clone an existing overlay segment (for its helper materials), give it a `materials.videos`
entry with `type` "video" (or "photo"), `path`, `width`, `height`, `duration` (µs) and `has_audio`, set
`source_timerange` {start 0, duration = slot}, `clip.scale` 1.0 (fitted) and `volume` 0. Use the file's real frame
count (ffprobe `nb_frames`), not the container duration, which can be a frame long. Exception: variable-frame-rate
phone clips. 2026-11-02, an iPhone clip tagged 60 fps had 323 frames in 5.205 s, so `nb_frames` / 60 ran 5 frames past
its end. For those, take the container duration and floor it to whole frames. Copy the file into the
project folder first (sandbox: Facts from a working builder, above). A render can later be replaced in place by a
file with the same name and frame count; the project file needs no change.

**A clip with transparency: premultiplied alpha.** CapCut shows a ProRes 4444 MOV's alpha (an end card, seen by the
user 2026-11-28) and reads it as premultiplied: colour x alpha has to be in the colour channels. Seen in an export
2026-12-02: a caption clip written with white in the colour channels everywhere and the text only in the alpha
(straight alpha) showed every half-transparent word as a solid white block, and soft edges too heavy; hard-edged
opaque shapes look the same either way, which is why the end card passed.

**Phone clips stored sideways.** A phone clip filmed upright can be stored rotated, with a rotation tag in its
metadata. Cut the excerpt upright with ffmpeg first (it applies the tag when it re-encodes; one build used
1080x1920 at 30 fps) and insert that file. Done 2026-10-26 for a creator's phone clips; whether CapCut honours the
tag on a material written by script was not tested.

**Reset the crop.** A cloned `materials.videos` entry keeps the crop its template clip had (`crop`: four corners
in 0..1 of the source, plus `crop_ratio`, `crop_scale`). Seen 2026-10-21: an overlay cloned from a photo the user
had cropped to a strip showed the new 1080x1920 render as that strip. Set `crop` to the full frame
(upper_left 0,0 / upper_right 1,0 / lower_left 0,1 / lower_right 1,1), `crop_ratio` "free", `crop_scale` 1.0
whenever a cloned material gets a new file.

**Clear the AI edit.** A cloned `materials.videos` entry also keeps any CapCut AI edit its template clip had:
`video_algorithm.algorithms` (e.g. `InPaintingEraseGamePlay`, CapCut's "Remove the text") and `video_algorithm.path`,
the result video in the project's `aigc_material/`. CapCut plays that result instead of the material's own file.
Seen 2026-11-04: a 5 s render cloned from an overlay the user had run "Remove the text" on showed that overlay's
0.9 s result and then its last frame. The path, CapCut's import of the new file and `render_preview.py` were all
correct, so only CapCut showed it. Whenever a cloned material gets a new file, copy `video_algorithm` from a material
whose `algorithms` is empty and `path` is "" (or clone from such a clip). A shared `unique_id` is not a problem on
a video material: inserts sharing the main clip's played in several finished projects. (On an extracted-sound audio
piece it may be one: Separated sound, "`unique_id` on the audio piece", open.)

## Separated sound

Read 2026-10-30 from a hand-cut project (17 clips with separated sound) and a scan of 228 projects (1272 such
clips). Separating a clip's sound in CapCut sets `has_sound_separated: true` on its `materials.videos` entry and
leaves the segment's `volume` alone (1.0 in 1136 of them). The sound becomes an audio segment on its own track,
pointing to a `materials.audios` entry with `type: "video_original_sound"`, the same `path`, and `video_id` = the
video material's `id`. CapCut then plays only that audio segment: in the hand-cut project the clips were still at
volume 1.0 while the sound had been moved 0.3-0.4 s for sync, which would echo if both played.

- Anything that renders sound from the media files (previews, mixdowns, timeline audio for Whisper) must skip a
  clip's own sound when `has_sound_separated` or bit 1 (next point) is set. `render_preview.py` and `mixdown.py` do.
- **Bit 1 of the video material's `extra_type_option` is what silences a clip, not `has_sound_separated`.**
  Settled by ear in a script-built long-form project, 2026-11-04/05, in both directions:
  - a build that set only `has_sound_separated: true` on 53 clips left them playing their own sound under the
    extracted copy (doubled, the mix clipped); the next build also set the bit (`extra_type_option | 1`) and they
    were silent;
  - a clip copied from a separated or extracted one stays silent until the bit is cleared (`& ~1`): about 19 s
    that such copies had muted in two builds played again once it was cleared, and the user heard that build as
    right.

  So extracting or separating by script = set the flag and the bit; a clone that should sound = clear both. The
  same cause was seen again 2026-11-11: three intro clips cloned from a separated template clip,
  `has_sound_separated` false, `volume` 3.66, no sound in CapCut. (That note called clearing the bit untested; the
  build above had tested it six days earlier, in a preset this file did not know. What 2026-11-11 did prove is the
  other way out: the sound as its own audio segment, a WAV of the clip's audio on an audio track.)
  Scans: 2026-11-05, every one of the 1,280 clips CapCut had extracted itself had option 1, 56 more had 3;
  2026-11-11, 132 of 156 video materials with option 1 were separated; 2026-11-18 (79 projects, 4,027 video
  materials), option 0 with the flag off 3,484, 1 with the flag on 335, 1 with the flag off 81 (silent copies),
  2 with the flag off 125, 3 with the flag on 2. What bit 2 means is not decoded.
  `mixdown.py` (and `render_preview.py`, which takes its sound from it) treats a clip as silent when the flag or
  bit 1 is set (since 2026-12-03; before, a bit-1 clip with the flag off was rendered as if it played).
- **`unique_id` on the audio piece: open.** Two observations, not reconciled:
  - 2026-11-04: an extracted-sound piece (`video_original_sound`) written by script with the `unique_id` of the
    template piece it was cloned from played no sound under some B-roll; the next build wrote `unique_id: ""` and
    the sound was there. One build, and it changed other things too.
  - Scan 2026-11-18: of 871 `video_original_sound` materials, 809 carry a `unique_id` that another audio material
    in the same project carries too, 50 have none, 12 one of their own (hand-made and script-built projects, not
    told apart). And on video materials a shared `unique_id` plays (Adding a video or image overlay, above).

  Until one is tested alone, `""` on a new extracted piece is the only variant seen working from a script.
- **Isolate voice / Remove voice** on an audio piece is its `vocal_separations` helper material: `choice` 0 = off
  (6,884 of 7,094 in the scan of 2026-11-18), 1 and 2 = the two halves, the separated sound in `production_path`
  (`<project>/Resources/audioAlg/….wav`), `time_range` = the source range it covers. Which number is which is read
  from use, not from a one-change diff: 2 = Isolate voice (the speaker copies in seven hand-made projects, raised
  up to x3.2, each beside a `choice` 1 twin at 1.0; a quoted voice in another), 1 = Remove voice (the twin, and
  pieces at music-bed volume, 0.06-0.64, in eleven more projects, one of them identified as a song). The hand routine for a quiet voice: extract the clip's audio twice,
  one copy each way, raise the voice copy and lower the background a little.
- Splitting such a clip by cloning gives the clone a new video material id, which no `video_id` points to. The flag
  comes along in the copy, but whether CapCut goes by the flag or by `video_id` is untested, so also set the clone's
  `volume` to 0 (done in a build 2026-10-30, not yet checked in CapCut).
- The type alone does not mark the speaker: sound effects cut from a video file are `video_original_sound` too
  (29 whooshes in a script-built project, their `video_id` pointing to no clip in it). The speaker's sound is the
  one whose file is also on a video track.
- Other audio material types in the scan: `extract_music` (1708, sound pulled from a media file), `music` (149),
  `record` (1, a voice-over).

## Project list order

CapCut's home screen lists projects by `tm_draft_modified` (µs since 1970), kept in the project's
`draft_meta_info.json` and in its entry in `<projects>/root_meta_info.json` (`all_draft_store`, newest first). Only
CapCut's own saves bump it, so a project built by script kept its source's time and sat near the bottom.
`capcut.save()` now calls `touch()`: time = now in both files, entry moved to the front (with the project's current
`draft_id`, which was stale in the list). Verified 2026-10-21: "0921 (1) Wence v1" showed first after a script touch.

**Folder name ≠ project name.** The name CapCut shows is `draft_name` (in `draft_meta_info.json` and in the project's
`all_draft_store` entry); the folder is `draft_fold_path`. Renaming a project inside CapCut changes only `draft_name`,
the folder keeps its old name: "Target market TRIAL" sat in the folder `1115` (seen 2026-11-18). To find a project by
the name the user says, look it up in `all_draft_store`, not by folder. To rename one by script (CapCut closed):
rename the folder, replace the old folder path in the project's `.json` / `.bak` / `.tmp` text files, set
`draft_name` and `draft_fold_path` in the meta, and `draft_name`, `draft_fold_path`, `draft_json_file`, `draft_cover`
in its list entry (`capcut-spencer/scripts/final.py` does this).

## Things CapCut does to a project when it saves it

- **Media inside the project folder** gets stored as `##_draftpath_placeholder_<UUID>_##/Resources/...`; the
  placeholder means "this project's folder". Substitute the folder before checking whether a path exists.
  Seen 2026-10-19.
- **A whole timeline packed into one compound clip** leaves `tracks` with a single video track; the real edit
  (all tracks) is then in `materials.drafts[].draft`, with more compound clips under `subdraft/`. Seen 2026-10-19.
- **A compound clip also lives in a folder:** its `materials.drafts[]` entry has `draft_file_path` =
  `<project>/subdraft/<folder>/…` (`draft_content.json`, `sub_draft_config.json`, a cover). Cloning a compound clip
  into another project: the segment, its `drafts` material and that folder (`shutil.copytree`). Done by script
  2026-10-25 for an end card that later builds reused; cloning without the folder was not tried.
- **A project deleted in CapCut is not erased:** it moves to `<projects>/.recycle_bin/<name>/`. A deleted base or
  template project was copied back out of there, 2026-11-05.
- It rewrites the whole `draft_info.json` from memory (it grew from 1.5 to 4.6 MB on one open, adding adjustment
  entries), which is why scripts must not write while the project is open.
