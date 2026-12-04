---
name: js3d-broll
description: Lit 3D B-roll rendered in JavaScript (three.js inside the Remotion project) in under a minute per clip instead of half an hour - objects, numbers, charts as physical things and simple characters on a flat backdrop colour (the stage template: tanks that fill, numbered cubes, a clay figure), figures like the crash-test dummy, rooms, courts, and outdoor scenes lit by sun and sky (a garden with animals) - as 16:9 or 9:16 clips for a CapCut overlay. Soft shadows, depth of field, motion blur. Also glass and clear plastic (a traced clip, or two traced stills animated in 2D). Use when an edit needs a 3D animation that is not anatomy (anatomy stays /anatomy-broll), when an explainer animation should look 3D instead of drawn, when the user asks for 3D B-roll "in JavaScript" / "without Blender", or wants a Blender scene ported to JS.
---

# js3d-broll

Cycles traces random rays per pixel and averages them (~15 s per 1080x1920 frame on the M4). This skill rasterises
the whole frame with three.js 32 times and averages those passes; each pass picks one shutter time (motion blur), one
lens point (f/2 depth of field), one point on the key light's disk (soft shadows) and one sub-pixel offset (AA). Same
Monte Carlo idea, but one sample is a whole GPU frame, so a frame costs ~0.25 s.

Proven 2026-11-05 on REEL-33's dummy (`template/DummyScene.tsx`): the Blender scene ported line by line rendered in
49 s instead of 37 min 42 s, PSNR 31.2-33.0 dB per frame against Cycles' own PNGs, geometry aligned to the pixel.
Visible only side by side: no real bounce light (a static environment probe instead), so faces turned to the floor
are ~10-15/255 darker.

Built from scratch 2026-11-11 (`template/GardenScene.tsx`, no Blender original, no downloaded assets): a garden at
golden hour, 3.65 million triangles, 240 frames at 32 passes in 3 min 30 s (0.87 s per frame; a test frame 3-9 s).
That scene needed light, plants and fur the dummy never had; they are in the "Outdoor scenes" section below.

Third template 2026-11-29 (`template/StageScene.tsx`): objects, numbers, words and simple characters on one flat
backdrop colour. The fastest of the three and the one for explainer animations: three Spencer clips of 4-8 s
rendered in 19-50 s each, and Ben called them "pretty much perfect". Section "Stage scenes" below.

## Which route

| The shot | Route | Cost on the M4 |
|---|---|---|
| Objects, numbers, a chart as physical things, a simple character; glass that only has to look like glass | `StageScene.tsx` (fast, rasterised) | 0.15-0.25 s a frame: a 4-8 s clip in 19-50 s |
| A posed figure in a room, or a Blender scene to port | `DummyScene.tsx` | ~0.3 s a frame |
| Outdoors: sun, sky, plants, animals | `GardenScene.tsx` | ~0.9 s a frame |
| A product of glass or clear plastic that must look photographed, and does not turn | Trace two stills once, animate in 2D ("The same glass object in 2D") | ~45 s a still, then 5-10 s a clip |
| The same, turning | Trace every frame ("Glass and clear plastic") | ~25 s a frame: 50 min for 4 s |
| Anatomy | /anatomy-broll (Blender) | minutes a frame |

What costs time is building the object in code, not rendering: boxes, cylinders, spheres and text are minutes; a
pair of glasses took about an hour; people, faces, hands and animals as real anatomy are where it breaks (build them
as round clay shapes, or use a cut-out photo). Tracing uses the whole GPU: it made Ben's Mac lag while he edited in
CapCut, the fast routes did not. Say so before starting a traced render while he is working.

**Not for anatomy**: translucent tissue (subsurface scattering) and the Z-Anatomy meshes are untested here; use
/anatomy-broll (Ben wants anatomy to look like a medical render). Art direction as always: lit, moody 3D, never flat
(memory: B-roll art direction); for a new look show labelled variants first and insert only Ben's pick.

## Setup (once per machine)

The Remotion project `~/claude-code/animations` already has three.js and renders WebGL on the GPU
(`Config.setChromiumOpenGlRenderer("angle")` in remotion.config.ts). Copy the colour LUT in:

```bash
mkdir -p ~/claude-code/animations/public/js3d && cp ~/.claude/skills/js3d-broll/assets/agx_mhc_65.bin ~/claude-code/animations/public/js3d/
```

`GardenScene.tsx` imports the path tracer (its reference mode, see below) and the physics engine, so that template
needs three packages:

```bash
cd ~/claude-code/animations && npm i three-gpu-pathtracer@0.0.27 three-mesh-bvh && npm i --save-exact @dimforge/rapier3d-deterministic-compat@0.21.0
```

For outdoor scenes, a sky photo (23.8 MB, CC0; ask Ben before downloading, others are listed at polyhaven.com/hdris),
and for `scans: true` nine texture files from Poly Haven (18.6 MB: `bark_brown_02`, `rough_wood`, `concrete_floor_02`,
each as `_diff_2k.jpg`, `_nor_gl_2k.jpg`, `_rough_2k.jpg`; URLs from `api.polyhaven.com/files/<name>`) plus
`LeafSet004_1K-JPG_Color.jpg` and `_Opacity.jpg` from ambientcg.com (`get?file=LeafSet004_1K-JPG.zip`), all in
`public/js3d/`:

```bash
curl -L -o ~/claude-code/animations/public/js3d/spruit_sunrise_4k.hdr https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/4k/spruit_sunrise_4k.hdr
```

Without that project (any other machine), make one; the paths below then start at its folder instead:

```bash
npx create-video@latest my-3d --blank && cd my-3d && npm i three @types/three   # tested: Remotion 4.0.542 + three r187
echo 'Config.setChromiumOpenGlRenderer("angle");' >> remotion.config.ts            # GPU WebGL in headless Chrome
mkdir -p public/js3d && cp ~/.claude/skills/js3d-broll/assets/agx_mhc_65.bin public/js3d/
```

## Make a clip

1. Pick the template nearer to the shot ("Which route"): `StageScene.tsx` (objects, numbers and characters on a flat
   backdrop), `DummyScene.tsx` (studio or arena: spot + area lights, glossy floor, a posed figure) or
   `GardenScene.tsx` (outdoors: sun + sky, plants, animals, haze). Copy it to
   `~/claude-code/animations/src/<Client>/<Name>.tsx`, rename the export, register it in `src/Root.tsx` (`<Composition id=... durationInFrames fps={30} width={1080} height={1920} defaultProps={{ passes: 32 }} />`).
   Say so to Ben before touching Root.tsx; other sessions edit it too, so add lines, never rewrite it.
2. Replace the scene, keep the engine (map below). Time events to words in frames, like the dummy's touchdown on "3-5".
3. Test frames (8 passes is enough to judge pose and light, not depth of field; 3-8 s each with bundling):
   `npx remotion still src/index.ts <Id> /tmp/f60.png --frame=60 --props='{"passes":8}'` - look at them.
4. Render: `npx remotion render src/index.ts <Id> out.mp4 --image-format=png --concurrency=1` (~50 s for 150 frames),
   then drop Remotion's silent audio: `ffmpeg -i out.mp4 -an -c:v copy clip.mp4`.
5. Put it in as a full-frame overlay (capcut `format.md`: Adding a video or image overlay) on its slot.

Frames are a pure function of the frame number (fixed Halton samples per pass): two renders are bit-identical, and
Remotion may render frames in any order or in parallel tabs. Never carry state from one frame to the next.

## The template: engine vs scene (DummyScene.tsx)

Engine (keep): `rotA/mm/mv/frame/spline` (mathutils equivalents, so Blender maths ports 1:1), `ring` +
`catmullClark` + `solid/vseg/yseg/tube` (shells from profile rings, subdivided twice like a Subsurf modifier), `mat`
(Principled -> MeshPhysical: lin colour, roughness, clearcoat 0.12), the floor shader (wood + planar reflection), the
lights block, the environment probe, render targets, `mirror()`, the per-pass loop and the LUT output quad.
Scene (replace): the dummy (`LEFT`, `BONES`, profiles, `Rig`), its motion (`mainPose`, `standPose`, keys), the court
canvas, hoop and arena, the camera keys `CAM` and the fx (rings, flash, heat glow).

Coordinates: everything sits in `root`, a group turned -90 deg about X, so positions are Blender's (Z up); convert
single points with `b2t()` for things outside `root` (camera, area lights). Lens: vertical sensor 24 mm,
`fov = 2 atan(12 / lens)`. Focus: `focus` = distance to the subject along the view.

## Stage scenes: objects, numbers and characters on a flat backdrop (StageScene.tsx)

For an animation that explains something (a quantity, a ratio, a sequence, a comparison) and should look like lit
3D instead of a drawing. The demo in the template has one of each building block; `Js3dStage` in the animations
project renders it (90 frames in 24 s with bundling).

**What is in the file.** It needs three.js and the client's font file in `public/`, nothing else. `stage(canvas)` is the renderer: keep it. `build()` is the scene: replace it. It adds
objects to `scene`, and hands `frame()` two functions: `update(t)` poses everything for time `t` in frames,
`shot(t)` returns the camera. Both must be pure functions of `t` (each pass has its own moment inside the shutter,
and Remotion renders frames in any order). The three client values sit at the top: frame size, `BACKDROP`, `FONT`.

**How a frame is made.** N passes (24 for a clip, 8-16 for a test still), each a normal three.js render with:
- the key light at another point of a disk 1.1 units wide (the mean is a soft shadow);
- a second shadow-casting light from another sky direction (the mean darkens where things are close to the floor
  or to each other: contact shadow);
- the camera at another point of the lens, always aimed at `tgt` (depth of field, focus on the target);
- a sub-pixel shift (anti-aliasing) and its own time inside half a frame (motion blur).

**The flat backdrop.** The floor is a `ShadowMaterial`: it draws nothing but the shadows, so the backdrop stays one
colour and a clip sits flush on the client's colour still. The output curve is the identity below 0.76 linear, so
the backdrop keeps its exact value in the middle of the frame; the corner darkening then pulls the edges down
(a corner of `#DD4FE0` measures (186, 63, 188)). For an exactly flat backdrop set the darkening to 0 in the output
shader. Everything that casts a shadow must sit within 9 units of (0, 0.8, 0), or widen the lights' shadow cameras.

**Building blocks** (all in the template):
- *Glass*: one closed rounded block with `MAT.glass()`; whatever is inside it is a separate opaque mesh (a liquid
  growing from its floor by `scale.y`, cells that pop in). No traced refraction: it reads as clean glass, not as a
  photographed product. Two glass objects do not see each other through one another.
- *Words and numbers*: `word(text, height, layers)` stacks the same cut-out plane 12 times, the back ones darker:
  letters with thickness that cast their own shadow. `printed(text)` puts a number on every face of a box.
- *A character*: round shapes (spheres, capsules, cones) in one group, ink dots and bars for the face. It acts by
  squashing (`scale (k, s, k)` with `k = 1 / sqrt(s)`: flatter means wider), by groups that tilt (hips, neck), by
  parts that swap (eyes for crosses) and by brows that turn. Anything that must stay readable on a flattened body
  (cross eyes, a tongue) goes outside the squashing group and is placed from `s` and `k`.
- *Motion*: `pop()` for things arriving, `spring()` for the answer to a hit (past the mark, then settling), a fall
  as `height * (1 - u * u)` over nine frames so it lands on its cue, a small target shake after an impact.
- *Camera*: `orbit(target, azimuth, elevation, distance)`. A slow arc of 20-30 degrees over the clip is what makes it
  read as 3D; pull back as things are added rather than starting wide. Elevation 9-11 degrees.

**Timing.** Cues are frames from the clip's start, taken from the project: the main-track piece's timeline start,
its source start and the word times of the raw transcript give each word's frame; where the client's captions put
a keyword, use the keyword's start (that is what the viewer reads). One event per word.

**Do not repeat the captions.** When the edit has captions over the bottom of the frame, keep every object above
them (the caption zone is the preset's number) and let only numbers stand as words in the scene; a label the
caption already shows at that moment is left out.

**Colour.** Palette that held on a saturated backdrop: glass, glossy white, dark graphite, clay in a light or a
very dark tone, gold or steel for metal, one red accent. The floor's colour comes back as light from below
(the hemisphere light), so white things take a tint of the backdrop: that is what ties them to it.

**Check a clip** (all three were checked this way): frame count; no frame with pure (255, 0, 255) pixels (a broken
WebGL frame); the frame-to-frame difference at 240 x 135 peaks only where something lands. Then look at a sheet of
frames at the cues.

**Measured** (1920 x 1080, 24 passes, M4, render command as in "Make a clip"): tanks 236 frames in 50 s, cubes 121
in 19 s, average man 160 in 26 s; a test still at 12-16 passes 3-5 s. The first glass test came out milky white:
see Pitfalls.

**Into the project.** A new clip goes in as a full-frame overlay (step 5). Replacing a comp that is already in the
edit: copy the project, point that segment's video material at the new file (path, material_name, duration,
`has_audio: false`) and leave the segment where it is; `Editor/Spen/negativity/v5.py` does it and refuses when the
old file is used more than once or the new clip is shorter than the slot.

## Outdoor scenes: what GardenScene.tsx adds

Engine (keep): `photoSky` / `paintedSky` + dome + `aim()` and the sun/sky block in the pass loop, `patch`, `Scatter`, `trans`, `fur`,
`tex`, `ribbon`, `limb`, `loft`, `paint`, the haze sheets, the lens (`LENS`, `aperture`, `handheld`, the output shader). Scene (replace): the
layout constants, `growTree`'s numbers, the animals and their keys, `CAM`.

- **Light it with a photographed sky** (prop `sky`, `photoSky(name, azimuth)`). An unclipped HDRI panorama
  (polyhaven.com, CC0, `public/js3d/<name>_4k.hdr`) is read as numbers, not just shown. The brightest spot and
  everything within 2.5 deg of it becomes the sun light: direction, colour and strength measured from the photo.
  The rest of the upper half is cut into 64 x 256 cells, and each pass picks one cell in proportion to its light, so
  every sample stands for the same amount and bright sky gets more samples. Sun against sky, and both colours, are
  then a real place's: warm sun, blue shade, which the painted gradient had wrong (2026-11-11, three photos side by
  side with the painted sky). `light` (2.6 on level ground) is the exposure. Checked: 32 samples add up to the sky's
  light on level ground within 3 % of the exact sum (8 samples: 7 %, 2048: 0.4 %), same on all three photos.
  Load as FloatType: the sun in these files reaches 68 000-254 000 and half floats stop at 65 504.
  `scripts/hdri_stats.mjs` prints a photo's sun height, sun share and colours (run it inside the Remotion project).
  `sky: ""` falls back to `paintedSky()` (no file needed, every direction equally likely, `skyRad`). Set the photo in
  the composition's `defaultProps` (`{ passes: 32, sky: "spruit_sunrise" }`, Ben's pick of three for the garden).
- **Scanned surfaces and leaf shapes** (prop `scans`). Bark, fence wood and stone are Poly Haven scans (colour,
  normal and roughness map, 2k JPG) on the same UVs as the generated textures: `scan(name, repeatX, repeatY,
  normalStrength)`. Around a branch the repeat must be a whole number or a seam shows. The bark needed normal
  strength 2.5 and one tile per trunk girth; at strength 1 and two tiles it read as smooth clay from 7 m.
  Leaves are cards cut out of a scanned leaf sheet (ambientCG LeafSet004: 6 leaves, colour + opacity): each
  instance picks one of the six rectangles (`LEAVES`, measured from the opacity mask), the mask discards the rest
  in the colour pass AND in the shadow pass (`customDepthMaterial`), and only the sheet's brightness is used
  (veins, blotches) so the colour stays the instance's own. Other leaf sheets need their own `LEAVES` and
  `LEAF_LUM`. In PLAIN mode the leaves fall back to the generated shape (a baked card would be a rectangle).
  Cost: the cut-out leaves doubled the clip's render time (240 frames: 188 s -> 401 s). A card covers about three
  times the area of the old leaf shape and every fragment of it reads the mask, in two shadow passes and the picture.
- **Physics is simulated once and stored** (`@dimforge/rapier3d-deterministic-compat`, the block before the
  animation in `build`). Rapier steps the world at 240 Hz from `PRE` = 4 s before frame 0 (so whatever hangs is
  already swinging) to the end of the clip; every body's position and rotation is kept 120 times a second, and a
  frame only looks its moment up (`play(track, t)`, interpolated). Frames stay a pure function of the frame number,
  Remotion may still render them in any order, and sub-frame times still motion-blur. Never step the world per frame.
  - Colliders come from the meshes themselves (`solidMesh`: lawn patch, stones, bird bath as triangle meshes), in
    Blender coordinates with gravity on -Z. Rapier's capsules lie along Y: rotate them (`UPQ`) to stand up.
  - A body that lets go later (an apple at 1.5 s) is created at that step; until then its track holds the rest pose.
  - Something on a cord = two bodies on ball joints (cord + load), the cord with collision groups 0 so it only
    weighs. Drive it with a force, not with keys. Keep the forcing away from the pendulum's own frequency
    (sqrt(g / length), 3.2 rad/s for 0.94 m): with part of the wind at 2.9 rad/s the bird house swung +-16 deg; with
    that part moved to 4.7 rad/s and the force cut by a third it swings +-5 deg (both read from the stored track).
  - Read the stored tracks out before rendering (where each body ends, when it first bounces): the first apple lands
    beside the rabbit at frame 69, so the rabbit's keys got a startle there. Physics gives the event, keys react to it.
  - Cost: 0.1 s at build for this scene (5 bodies, 12 s at 240 Hz). The render time does not change.
- **Sunset photos have a very low sun** (8-12 deg in the three tested; a 1.5 m fence throws 10 m). `SUN_AZ` turns the
  photo so its sun comes in where nothing blocks it: 70 deg (from the right) for the garden.
- **Sky light with real occlusion.** Besides the sun, every pass adds ONE more shadow-casting directional light from
  a sky direction (`sky.pick(i)`), coloured by the sky there.
  The mean of the passes is the integral over the sky, and because each sample has its own shadow map
  the result is darker under bushes, between blades and under an animal: ambient occlusion that is measured, not
  faked. A HemisphereLight with a black sky colour adds only the lawn's bounce from below. No environment map on
  diffuse materials (it would count the sky twice); the PMREM of the dome goes on glossy things only (eyes, water).
- **Shadow maps are fitted every pass.** `aim(light, direction)` projects the garden's bounding box into the light's
  view and sets the orthographic frustum from it (sun 8192, sky 4096). The box must hold every caster whose shadow
  reaches the frame; with a low sun that is far more than the frame (a 4 m crown throws 10 m).
- **Plants are one mechanism: `Scatter`.** An InstancedBufferGeometry with our own per-instance attributes
  (position, quaternion, scale, colour, volume normal, random), composed in `begin_vertex`. Not three's
  InstancedMesh: its instance matrix is applied after `begin_vertex`, so wind could not move the final point. This
  way every later chunk (projection, world position, shadow lookup) sees the finished vertex, and the same patch on
  `customDepthMaterial` makes the shadows sway too. The garden holds 189 000 blades and 149 000 leaves this way.
- **Foliage shading.** A lawn of correctly shaded blades looks like noise. Each instance carries a "volume normal"
  (lawn: up; crown and bush: outward from the centre) and the leaf normal is blended towards it (`nb`), with the
  DOUBLE_SIDED normal flip removed. Light from behind is added inside `RE_Direct_Physical` (`trans`: backlit leaves,
  grass, wings and fur glow, and still take shadows). Blades get darker towards the foot (`root`).
- **Wind** is a function of position and `uTime`, and `uTime` is the pass's own sub-frame time, so it motion-blurs.
  Wood and leaves read the same `sway()` field, so leaves stay on their twigs without any rig.
- **Fur = shells** (`fur()`): the painted mesh drawn 18 times as instances, each pushed further out along the normal
  and combed back; a 3D hash of the skin point decides per cell how long the strand is and discards the rest.
  Per-vertex `furLen` keeps eyes and paws clear. Shell spacing must stay under 1 px or the layers show as contour
  lines at the silhouette. Fur also hides the seams between rigid parts (head, ears, body are separate meshes).
- **Animals** are lofts from a side view (`loft`: rows of y, z, half width, half height), painted per vertex
  (`paint`), moved as rigid groups with stepped spline keys. Birds move in jerks: hold a pose, change it in 3 frames.
- **Trees**: a leader that tapers to a tip with side branches along its upper part, each turned ~137 deg from the
  last and shorter the higher it sits; twigs under 2 cm carry the leaves. Forking only at the tip of each branch
  (the first attempt) gives a candelabra.
- **Haze and light shafts**: 28 camera-facing sheets of additive Lambert "air" whose normal is forced to the sun and
  which receive shadows. Summed, the air is lit except in the crown's shadow. Their depths shift every pass.
- **Look**: the painted dome is drawn 0.62x darker than it lights (a white sky otherwise), a photo as it is; glow = 8 % of the frame's own mip
  chain; FogExp2 for the far distance. Corner darkening and noise are the lens's (next section).

## The lens (GardenScene.tsx)

An ideal thin lens and a clean sensor are the last things that say "render". `LENS` at the top of the file holds
one number per flaw of a real camera, 0 = off; `plain` and `pt` run with all of them off. Try a value without
editing the file: `--props='{"passes":32,"sky":"spruit_sunrise","scans":true,"lens":{"fringe":4}}'`.

`LENS = { fstop: 2, blades: 7, squeeze: 1, distort: 0.02, fringe: 1, noise: 0.02, falloff: 1, shake: 1 }` was picked
2026-11-11 from labelled variants on the restrained side: a good real lens, not an effect. The clip with it is
`out/garden_lens.mp4` (240 frames in 6 min 46 s against 6 min 38 s for the clip before: the lens costs next to nothing).

- **Aperture shape** (`aperture(u, v, blades, squeeze)`, in the pass loop). The lens point of a pass is drawn from a
  polygon instead of a disk: the polygon is `blades` triangles around the centre, `v` picks a triangle and a place
  along its outer edge, `sqrt(u)` the way out, which spreads the points evenly. `squeeze` scales the aperture's width
  (0.5 = an anamorphic lens's tall oval). Checked: 20 000 points, none outside the heptagon, centroid 0.0000.
- **Barrel distortion and colour fringing** (output shader). The finished frame is read back at
  `q * (1 + distort * r2) / (1 + distort)`, r2 = 0 in the middle and 1 in the corners: the corners keep their place
  and the middle grows by `distort`, so no border has to be invented. Red is read `fringe` pixels further out at the
  corners and blue as far in, green stays (lateral chromatic aberration).
- **Natural fall-off** replaces the hand-set vignette: `cos^4` of each pixel's angle off the lens axis, from the real
  focal length (`uTan`). At 27 mm on the 24 mm tall sensor that is 0.70 at the top edge and 0.63 in the corners (the
  old vignette: 0.875 and 0.75).
- **Sensor noise** replaces the grain. It is added in linear light before the LUT, per colour channel, with a spread
  of `noise * sqrt(0.18 * c)`: photons arrive at random, so the spread grows with the root of the light, and `noise`
  is its share of the signal at mid grey. On screen it therefore comes out like a camera's, strongest in the dark
  and fading in the highlights (measured at 4 %, sd of noisy minus clean in G/255: 2.4-2.7 below 128, 1.2 at 160-191,
  0.8 above 192; fence 2.6, sky 1.2; at the default 2 %: fence 1.4, sky 0.7). The old grain was 1.0 everywhere.
  Seeded by the frame number.
- **Handheld** (`handheld(t, shake)`, added to the camera in `update`). Position, aim and roll each get a slow sway
  (two sines under 0.6 Hz) plus a tremor at 5 % of it (2-5 Hz), all with unrelated periods. It is a pure function of
  time, so frames stay order-independent and every pass's sub-frame time blurs it. Measured from the scene with a
  probe (project a near and a far point through the camera for all 240 frames, with `shake` 1 and 0): the picture
  wanders +-13 px (1.2 % of the width), at most 1.2 px per frame for a far point, and that speed changes by at most
  0.44 px from one frame to the next; roll -0.12 to +0.37 deg; the camera itself moves +-6 mm. For comparison the
  steady camera path alone moves the rabbit 0.5 px per frame.

What the test frames showed (frame 150, each flaw alone against the same frame without it):

- **The blade count cannot be seen at f/2 in this shot.** The background blur is at most ~10 px across and a pass
  is one sharp copy, so 32 points on a disk, a heptagon or a pentagon look the same. Control: at `fstop` 0.5 and 256
  passes the midges in the sun turn into clean disks, pentagons or tall ovals, so the sampling is right. Blades are
  worth choosing only when the blur is tens of pixels wide and there are small bright things in it. The oval does
  show at f/2: half the sideways blur (the foreground grass is visibly sharper across).
- Do not judge the aperture shape by a difference picture: another shape moves all 32 lens points, and that alone
  changes the frame by 2.4/255 on average.
- Distortion is almost invisible in a scene without straight lines near the edges; at these strengths it reads as
  the middle being a little larger.
- **Reading the frame back between its pixels costs sharpness, whatever the strength.** With the GPU's bilinear
  filter 2 % distortion took 28 % of the fine detail (mean edge strength on the rabbit and grass, native pixels:
  34.2 -> 24.6; 8 % distortion: 23.9, so it is the resampling, not the amount), and 2 px fringing took 13 %. The
  output shader therefore reads through a 4 x 4 Catmull-Rom curve (`sharp()`): 29.7 with 2 % distortion, 29.3 with
  the defaults, and with distortion and fringing at 0 the frame is the old one to 1/255. The 13 % that is left is
  the price of any distortion at 1080 px; set `distort` and `fringe` to 0 when a shot needs every pixel.
- Fringing shows only where a dark edge meets the sky near a corner: 1 px is hard to find, 2 px is there when you
  look for it, 4 px reads as a cheap lens.
- Keep the tremor under ~5 Hz. The first version had it at 4-9 Hz: at 30 fps the picture then stepped 1.6 px, 0.3 px,
  1.6 px on alternate frames (speed changing by 1.4 px between frames), which is judder, not a hand. Found by
  probing the path, confirmed in a rendered clip (largest step in the frame-to-frame difference 2.35 against 0.85
  after the change). Judge handheld motion from the probed path and a clip, never from a still.
- A full clip check after any camera change: 240 frames, no audio track, no magenta frame, and the frame-to-frame
  difference at quarter size without an outlier (here max / median 1.40, and it follows the probed camera speed,
  r = 0.83).

## Sound: a separate file, timed by the scene's own data (GardenScene.tsx)

The clip stays silent (Ben mixes audio in CapCut). Sound for it is a WAV next to it, exactly as long as the clip, and
its timing is not guessed from the picture: the scene lists everything audible itself.

```bash
cd ~/claude-code/animations
npx remotion still src/index.ts <Id> /tmp/x.png --props='{"passes":1,"sky":"spruit_sunrise","scans":true,"events":true}' 2>&1 \
  | grep -o 'EVENTS {.*}' | sed 's/^EVENTS //' > out/garden_events.json     # renders nothing, stops with the list
node ~/.claude/skills/js3d-broll/scripts/garden_sound.mjs out/garden_events.json out/garden_sound_v2.wav out/garden_sound_mix.json
```

The third argument names recordings to use (below); without it every sound is computed (`out/garden_sound.wav`).

- **`events` prop** (the block before the render targets in `build`). Contacts come from the stored physics tracks:
  a jump of more than 0.5 m/s in a body's downward speed between two samples is a contact, with its time, speed,
  place on screen (`pan`, -1 left to 1 right, beyond that off screen) and distance. Hops, pecks and dips come from
  the key tables (`HOPS`, and every key where a bird's body tips past 50 deg). `wind.tree` and `wind.lawn` are the
  two GLSL wind fields again in JS (`treeWind`, `lawnWind`), 0 to 1, one value per frame.
  Garden, 2026-11-11: 16 events; the apples land at 2.283, 4.667 and 6.408 s at 7.4-7.8 m/s (a 2.9 m fall) and
  bounce once more each.
- **`scripts/garden_sound.mjs`** (Node, no packages) places one short computed sound per contact at its time, panned
  by `pan`, scaled by 3 m / distance, and writes a 48 kHz 16-bit stereo WAV of `frames / fps` seconds plus
  `<out>.cues.json` (time, kind, id). Seeded: two runs give the same file byte for byte. It refuses to write a
  clipped file.
- **Measured** (2026-11-11): 384 000 samples = 8.000 s = the clip's 240 frames. Every sound starts within 0.01 ms of
  its cue (each event rendered alone, first sample above 2 % of its peak). earshot's own onset detector, which knows
  nothing of the script, puts them 0.3 ms from the cues (`earshot timeline garden_sound.wav --video garden_lens.mp4
  --cues garden_sound.cues.json`: 14 of 16 cues with an onset within 40 ms, chance 12 %; the other two are the
  silent dips). A cue itself is as exact as its source: physics samples are 8 ms
  apart, key frames are exact. Levels: thumps peak at -12 to -15 dBFS, hops near -31, pecks near -35.
- **Computed sounds are exact in time and wrong in character.** earshot (local models, no paid service; never its
  `llm` commands without Ben's OK) hears the computed apple thump as "a kick drum" (forced choice 85 %, "a dull
  thud" under 1 %), three noise-based thumps as snare hits, hops and pecks as key clicks. Four computed wind beds
  (band-passed noise following the gusts, grains, flicker) read as ocean waves, a crackling fire or static, never
  as leaves. Wind, leaves, birdsong and thuds are a recording's job; code keeps the timing.
- **`mix.json` puts recordings on the scene's clock** (`out/garden_sound_mix.json`; gains in dB, times in seconds,
  files 16-bit WAV at 48 kHz, made with `ffmpeg -i x.ogg -ar 48000 -c:a pcm_s16le x.wav`):
  - `bed`: an ambience from `from` seconds on, as long as the clip. Its gain rides `wind.tree`, +-`swing`/2 dB, so
    it swells with the gusts that move the crown. Measured per half second against the same bed without swing: within
    0.3 dB of the curve.
  - `songs`: phrases (`from`, `to`) placed at `at` with `gain` and `pan`, 20 ms fades. Put them where no contact
    is: the garden's contacts run from 2.23 to 6.87 s, so the blackbird phrase sits at 0.2-2.1 s. Find phrases by
    the recording's level (a gap of 0.35 s under 8 % of its peak ends one).
  - `thud`: replaces the computed apple thump, cut to its first sample above 2 % of its peak and scaled by landing
    speed as before. It starts on the cue to 0.01 ms; its loudest point comes 22 ms later (the recording's own rise).
- **The recordings** (2026-11-11, Wikimedia Commons, downloaded with Ben's OK into `out/sound_src/`, list with
  licence and source page in `SOURCES.json` there; judge every new one with `earshot describe / match / realness`
  before using it, and leave out what does not read as its name):
  - `Gentle_breeze_and_birds_singing.ogg` (public domain), bed, seconds 2.5-10.5 (12-16 s has a loud blackcap that
    would fight the contacts): reads "a quiet countryside morning", "wind in pine trees"; against "a gentle breeze
    in the leaves of a tree with birds singing" strong (z +3.4, forced choice over 99 %), p_real 0.90.
  - `Turdus_merula_2.ogg` (public domain), phrase 1.35-3.25 s: "a bird chirping" z +3.9, "a blackbird singing" z +5.0.
  - `Dull_thud.ogg` (public domain), as placed on the first apple: "a punchy impact hit" z +3.5, "a heavy thud" z +2.8, p_real 0.99. Against
    "an apple falling on grass" only weak (z +1.8 to +2.2, forced choice 1-5 %): a real thud, not yet an apple on
    turf. Better than the computed one, still the weakest part.
  - Not used: `20090610_0_ambience.ogg` (peaks at 0.1 dBFS and crows), `Birds_singing_in_garden.ogg` and
    `Common_blackbird_singing_denoised.flac` (both read right; the bed already has birds, and its phrase is 2.3 s,
    too long for the gap).
- **The mix** `out/garden_sound_v2.wav`: 8.000 s, -33.3 LUFS, true peak -13.5 dBTP (Ben sets the level in
  CapCut). earshot: "skylarks over a meadow", "a quiet countryside morning"; against "a garden with a
  breeze in the trees, birds singing and fruit falling on the grass" strong (z +3.3, forced choice over 99 %),
  p_real 0.90. Its onset detector finds all 16 cues within 100 ms and 81 % within 40 ms (chance 29 %); in a mix
  that number is blurred by the bed's own bird calls, so the exact check stays the solo one above.
- The robin's dips are cues without a sound: nothing was computed or looked for.
- When checking sync by measurement, render each event alone: with two events 50 ms apart the tail of the first
  hides the start of the second and the reading comes out as "-50 ms".

## A reference inside JS: path-trace the same scene

`three-gpu-pathtracer` traces the scene in the same headless Chrome: every bounce, no shadow maps. It is the judge,
not the renderer: on the garden (3.69 M triangles) a sample takes 1.35 s, so 64 samples = 100 s, 256 = 6 min, and the
240-frame clip at 256 samples would take 24 h. Use it for single reference frames.

```bash
cd ~/claude-code/animations   # the tracer is 0.0.27 on purpose: 0.0.28 needs three >= 0.187
npx remotion still src/index.ts <Id> ref.png --frame=150 --props='{"sky":"spruit_sunrise","pt":256}' --timeout=1200000
npx remotion still src/index.ts <Id> ours.png --frame=150 --props='{"sky":"spruit_sunrise","plain":true}'
python3 ~/.claude/skills/js3d-broll/scripts/compare.py ref.png ours.png   # PSNR at quarter size + mean colour of named boxes (edit them)
```

- `pt` and `plain` both render the PLAIN scene: instances baked to real triangles (`Scatter.baked`), no wind, no
  light through leaves, no fur shells, no haze, no lens. The tracer runs none of our shaders, so the comparison
  measures light transport only. It cannot judge the full look.
- Garden, frame 150, 2026-11-11: ours against the 256-sample reference 27.9 dB, whole frame within 2/255 (control:
  the same frame shifted 8 px = 16.9 dB; noise floor, 64 against 256 samples = 42.4 dB). What it found:
  - Shadow `normalBias` was 1.2 cm, wider than a 5 mm blade, so every blade read its neighbour's shadow and the
    lawn was 12/255 too dark. 1.5 mm fixed it (25.0 -> 27.9 dB). Keep it under the thinnest thing in the scene.
  - More shadow-map resolution changed nothing (16384 + 8192: 24.8 dB). Do not spend time there.
  - The HemisphereLight standing in for ground bounce is needed and about right: without it 24.1 dB, frame 6/255 dark.
  - The trunk stays 10/255 too bright; 6 of that is the bark bump map, which the tracer ignores.
- What the tracer needed (each one cost a black or wrong frame):
  - It stores the sky as half floats, so a sun above 65 504 is clipped and the light turns cold. Hand it a dimmed
    copy of the photo and raise `environmentIntensity` by the same factor.
  - 0.0.27 drops 3-component vertex colours when it merges meshes (black): convert them to 4 components.
  - A mirrored copy (negative scale) needs its triangles reversed when baked, or facing and normal disagree (black).
    Our own renderer hides that mistake.
  - It compiles and renders asynchronously: loop `renderSample()` with an `await` in between until `samples` is
    reached, `renderDelay = 0`, `renderToCanvas = false`, then put its `target` through our LUT stage.
  - Its sheen is far stronger than three's (the blackbird came out grey) and it has no bump maps.
  - `WebGLPathTracer` is marked deprecated in favour of a WebGPU one; pin the version.

## Glass and clear plastic: path-trace the whole clip

The rasteriser has no refraction, so a small object of glass or clear plastic (glasses, a bottle, a lens) is traced
with `three-gpu-pathtracer` for every frame instead. First done 2026-11-28 for Spencer's red-lens glasses with a
clear frame, turning on Spen magenta: `~/claude-code/animations/src/Spen/RedGlasses.tsx` (one clip, not a template;
copy its `build()` plumbing: tracer, output quad, read-back to a 2D canvas, `setScene` per frame).

- **0.0.27 renders all glass black on Apple GPUs.** `iorRatioToF0` is `pow((1 - eta) / (1 + eta), 2.0)`; the base is
  negative for every ray leaving a volume, `pow` of a negative base is NaN under Metal, and the tracer drops a path
  whose throughput is NaN. Replace it (and `pow(tanTheta, 2.0)`) with a multiplication in
  `tracer._pathTracer.material.fragmentShader` before the first sample. Found by patching the shader's `DEBUG_MODE`
  output to report which exit condition ended the path and which value was NaN; a plain glass sphere is the control.
- **Volume or film.** A transmissive material with `thickness` 0 and no `attenuationDistance` is a thin film: no
  refraction, it only tints. Give it either one and it is a solid; every mesh must then be closed and face outwards
  (the scene throws if a mesh's signed volume is not positive: that caught a NaN vertex).
- **Colour by path length.** Light that travels `d` inside keeps `attenuationColor ^ (d / attenuationDistance)`: set
  the distance to the lens's thickness and the colour to what it lets through.
- **Backdrop.** A ray that only passed through glass reads `scene.background`, a reflected one `scene.environment`.
  With a flat colour as background the object gets no dark edges and looks milky. Use one equirect map for both: the
  region behind the object is the backdrop colour exactly, the rest a dark room with strip lights. Rays the edges
  bend far enough see the room.
- **Exact backdrop colour.** Own output shader: identity below 0.76, roll-off above, then sRGB. Measured on the
  PNG: `#DD4FE0` comes out as (221, 79, 224).
- **Depth of field.** `PhysicalCamera` takes the focal length in mm and the scene in metres. In a cm scene:
  `fStop = getFocalLength() * 0.5e-3 / <lens radius in cm>`.
- **Speed.** `tiles.set(1, 1)` was about twice as fast as 2 x 2 here; `bounces` 8 with `transmissiveBounces` 12.
- **Cost** (M4, 1920x1080): about 0.17 s per sample, so 25 s per frame at 144 samples; the 120-frame clip took 50 min.
  64 samples left visible grain in the clear plastic. A test frame at 16-64 samples takes 10-20 s with bundling.
- **Checked on the finished MP4:** 120 frames, 4.000 s, no audio, the backdrop one value in every frame
  ((221, 79, 225): blue is 1 higher than in the PNG after the yuv420 encode), no (255, 0, 255) frame, frame-to-frame
  difference at quarter size max / median 1.48.
- A soft glint inside each lens's upper outer corner in the straight-on pose is the temple tip behind it, seen
  through the lens: its blur (12 px) puts it 13 cm behind the focus plane, where the tips are.

### The same glass object in 2D: two stills instead of a traced clip

When the object does not have to turn, trace it once and animate in 2D (2026-11-28, `src/Spen/RedLens.tsx`, Ben
picked it over two other looks: "B is perfect. This actually looks really realistic").

- Trace the same pose twice with a flat colour behind the glass, once black and once off-white (`RedGlasses.tsx`
  props `flat`, `paper`, `yaw`; 256 samples, 45 s each). On any backdrop `c` the picture is `E + T * c`:
  `E` = the black still (what the object adds: reflections), `T = (white - black) / white` in linear light (what it
  lets through). `Editor/Spen/redlightglasses/redlens_matte.py` writes both plus a shadow shape.
- In the comp everything drawn behind is multiplied by `T` (`mix-blend-mode: multiply`), then `E` is added
  (`plus-lighter`). The three layers must be siblings in one stacking context (`isolation: isolate` on the parent);
  a transformed wrapper around them would blend only inside itself. Move each picture with the same transform.
- Control: the lens came out as T = (0.932, 0.039, 0.012) against the material's (0.93, 0.04, 0.01).
- A clip of 87 frames renders in 5-10 s. Light that passes behind the lenses is filtered for real, so the
  backdrop can be anything 2D (a moving light, bokeh, a spectrum band).
- **A pure white `scene.background` colour stays black in 0.0.27**: its colour texture starts with a white top
  colour, the tracer only fills it when the colour differs, so white is never written. Use `#fdfdfd`.

## Measured facts (do not re-derive)

- Colour: Blender 5.2's AgX is not three.js's `AgXToneMapping` (grey 0.18 -> 118 vs 128, up to 48/255 off). The
  output quad applies Blender's own AgX + "Medium High Contrast" from `agx_mhc_65.bin` (65^3, log2 shaper over
  [-12.47393, +4.026069]); max error 1.4/255. Re-bake with `scripts/bake_lut.py` if Blender's view changes.
- Light units = Cycles' (checked with `scripts/light_units.py`): point/spot intensity `P / 4pi`, area radiance
  `P / (pi * area)` (a RectAreaLight's intensity). Spot blend 0.65 = three.js penumbra 0.41 (`scripts/spot_falloff.py`,
  rms 0.004). So Blender wattages carry over unchanged.
- Shadows come only from the key spot, softened by moving it over its radius each pass. RectAreaLights cast none.
- Glossy floor: one planar reflection per pass (camera mirrored, FOV x2 so lights outside the frame still reflect),
  lights drawn into it as emitter quads so bodies block them. Blur radius from the reflection's depth (near things
  sharp, far things soft), lobe 2a along the view and 2a*cos across, 50/40/10 % at 1x/3x/10x for GGX tails. A coat
  (0.55, roughness 0.07) and a rough base (0.3) both read from it.
- Emission (glows, rings) is plain radiance: `emissive` / MeshBasicMaterial colour above 1 is fine (half-float targets).

## Pitfalls

- Glass with three's own `transmission` (StageScene.tsx) turns milky white when `renderer.autoClear` is off and the backdrop is a manual clear: the
  shadow pass leaves white as the GL clear colour, and three clears the buffer the glass looks through with it. Set
  `scene.background = new THREE.Color(...)` instead; a colour background forces the right clear in both passes.
  Found by switching off lamps, room and thickness one at a time: still (240, 240, 240) with everything off.
- An upright glass face seen from above mirrors what lies in front of it on the floor, not the lights overhead. Its
  sheen comes from a low light card in the room map (elevation about -15 deg), not from a panel above the horizon.

- One `onBeforeCompile` function serving several variants (closure parameters) needs `customProgramCacheKey`:
  three caches the program by the function's source text and silently reuses the first variant for all.
- `vertexColors: true` on a geometry without a `color` attribute renders black. No warning.
- A JS number pasted into GLSL must be a float literal (`x.toFixed(5)`): `vBase * 700` does not compile.
- Internal shader names change between three versions (r185: `material.diffuseContribution`, not `diffuseColor`).
  Grep the chunk in `node_modules/three/src/renderers/shaders/ShaderChunk/` before patching it.
- A flat `scene.background` colour of pure white stays black in the path tracer (see "The same glass object in 2D").
- Never run two renders at once. Headless Chrome then shows the WebGL canvas as solid magenta (255, 0, 255) although
  the pixels in it are right; the same happens after the path tracer has run. `trace()` reads the pixels back with
  `gl.readPixels` and shows them on a 2D canvas; a normal render just has to run alone.
- The template packs several statements on a line. A `//` comment added in the middle of one silently removes the
  rest: that is how `scene.add(light)` vanished once and the frame went almost black. Comments at line ends only.
- Depth of field needs passes: each pass is one sharp copy of the scene, so few passes show a blur as ghost copies.
  f/1.4 at 8 passes (crown ~12 px out of focus) smeared the whole tree; f/2 at 16-32 passes was clean. Judge blur
  at 32 passes, not on the 8-pass test frames.

- `remotion still` does not print the browser console: a shader that fails to compile shows up only as a missing or
  black object. Two `onBeforeCompile` injections declaring the same variable name in `main()` did exactly that.
  GardenScene.tsx sets `renderer.debug.onShaderError` to throw the compile log, which `cancelRender` then prints.
- Comparing against a Blender clip: use its PNG frames, not the CapCut MP4 (bt709 tv-range re-encode). SSIM is
  useless on these dark frames (an MP4 against its own PNG scores 0.83); use PSNR at quarter size, mean colour of
  named regions, and edge registration with a planted-shift control for geometry.
- A screen-space reflection only contains what its camera sees; that is why its FOV is doubled.
