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
