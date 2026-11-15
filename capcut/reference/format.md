# CapCut project format (Mac, CapCut 9.x)

Learned by diffing (`scripts/diff.py`) and by scanning all ~195 local projects. Each fact says how it was verified.
Not an official format; recheck after CapCut updates.

## Basics

- A project is a folder in `~/Movies/CapCut/User Data/Projects/com.lveditor.draft/<name>/`. The edit is in
  `draft_info.json` (plain JSON; mirrored in `template-2.tmp` and `Timelines/*/draft_info.json`, write all of them).
- All times are **microseconds**, aligned to frames (30 fps: 1 frame = 33333 µs).
- `tracks[]` hold `segments[]`. A segment has `target_timerange` (where on the timeline), `source_timerange`
  (which part of the media), `clip` (scale, transform x/y, rotation, alpha), `material_id` (the main material) and
  `extra_material_refs` (speed, canvas, transitions, animations, ... by id).
- `materials.<kind>[]` hold the things segments point to. Compound clips nest a whole draft in
  `materials.drafts[].draft` (same structure inside).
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
effect cloned with fresh ids, mask config changed); file checks only, not yet confirmed by a look in CapCut.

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

- **Sandbox:** CapCut can read `~/Movies`, but shows "file not accessible" for files in folders it was never shown.
  Copy every inserted file into the project folder (e.g. `<project>/Resources/inserts/`) and point `path` there.
- **Clips shorter than 3 frames are dropped** by CapCut (video, audio and text segments alike).
- **Short pieces in a row: compute their bounds in whole frames.** `us(t)`, `us(t + 0.1)`, ... each round on their
  own (Python rounds a half to even, and float error decides what counts as a half), so 3-frame steps from 1.35 s
  came out 4, 2, 4 frames and the 2-frame piece would vanish. Seen 2026-10-30 in a file check; fixed with
  `f = round(t * 30)` and bounds `f, f + 3, f + 6`.
- **Scale 1.0 = fitted into the canvas.** To fill a width/height: `fit = min(canvas_w / w, canvas_h / h)`, then
  `scale = max(canvas_w / (w * fit), area_h / (h * fit))`.
- **Non-square pixels:** some stock clips are stored 1920x1080 but shown wider (`sample_aspect_ratio` in ffprobe).
  Multiply the width by the SAR before the scale maths, or the clip leaves a gap.
- **Transitions** sit in the outgoing segment's `extra_material_refs` (a `materials.transitions` entry).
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

## Adding a video or image overlay

Overlay tracks are `type: "video"` with `flag: 2` (the main track has `flag: 0`). Built by script and checked in
CapCut, 2026-10-19: clone an existing overlay segment (for its helper materials), give it a `materials.videos`
entry with `type` "video" (or "photo"), `path`, `width`, `height`, `duration` (µs) and `has_audio`, set
`source_timerange` {start 0, duration = slot}, `clip.scale` 1.0 (fitted) and `volume` 0. Use the file's real frame
count (ffprobe `nb_frames`), not the container duration, which can be a frame long. Exception: variable-frame-rate
phone clips. 2026-11-02, an iPhone clip tagged 60 fps had 323 frames in 5.205 s, so `nb_frames` / 60 ran 5 frames past
its end. For those, take the container duration and floor it to whole frames. Copy the file into the
project folder first (sandbox, see below). A render can later be replaced in place by a file with the same name
and frame count; the project file needs no change.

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
whose `algorithms` is empty and `path` is "" (or clone from such a clip). A shared `unique_id` is not a problem:
inserts sharing the main clip's played in several finished projects.

## Separated sound

Read 2026-10-30 from a hand-cut project (17 clips with separated sound) and a scan of 228 projects (1272 such
clips). Separating a clip's sound in CapCut sets `has_sound_separated: true` on its `materials.videos` entry and
leaves the segment's `volume` alone (1.0 in 1136 of them). The sound becomes an audio segment on its own track,
pointing to a `materials.audios` entry with `type: "video_original_sound"`, the same `path`, and `video_id` = the
video material's `id`. CapCut then plays only that audio segment: in the hand-cut project the clips were still at
volume 1.0 while the sound had been moved 0.3-0.4 s for sync, which would echo if both played.

- Anything that renders sound from the media files (previews, mixdowns, timeline audio for Whisper) must skip a
  clip's own sound when `has_sound_separated` is set. `render_preview.py` and `mixdown.py` do.
- **A material cloned from a sound-separated clip stays silent** unless `extra_type_option` is reset. The video
  material of a separated clip has `extra_type_option` 1 (132 of the 156 video materials with 1 in a scan of all
  projects, 2026-11-11, are separated; unseparated clips have 0). Seen 2026-11-11: three intro clips cloned from such
  a template clip, `has_sound_separated` set to false, `volume` 3.66, played no sound in CapCut. Whether setting
  `extra_type_option` to 0 alone brings the sound back is untested; what is proven is the sound as its own audio
  segment (a WAV of the clip's audio on an audio track). `mixdown.py` and `render_preview.py` do not know this
  field and render such a clip's sound as if it played.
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

## Things CapCut does to a project when it saves it

- **Media inside the project folder** gets stored as `##_draftpath_placeholder_<UUID>_##/Resources/...`; the
  placeholder means "this project's folder". Substitute the folder before checking whether a path exists.
  Seen 2026-10-19.
- **A whole timeline packed into one compound clip** leaves `tracks` with a single video track; the real edit
  (all tracks) is then in `materials.drafts[].draft`, with more compound clips under `subdraft/`. Seen 2026-10-19.
- It rewrites the whole `draft_info.json` from memory (it grew from 1.5 to 4.6 MB on one open, adding adjustment
  entries), which is why scripts must not write while the project is open.
