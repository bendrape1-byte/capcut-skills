---
name: anatomy-broll
description: Realistic 3D anatomy B-roll for videos - a knee whose ACL tears, an ankle sprain with the outer ligaments snapping, a whole leg whose muscles warm up while the strain on the knee fades - rendered in Blender Cycles from real anatomical meshes (Z-Anatomy) as 1080x1920 clips for a CapCut overlay. Use when an edit needs an anatomy, injury, joint, ligament, tendon or muscle animation that has to look like a medical render, not a drawing.
---

# anatomy-broll

Drawn or plaster-looking anatomy undercuts a health or injury video. This renders real meshes (Z-Anatomy, built on
BodyParts3D) in Blender Cycles: ivory bone, wet cartilage, pearly ligaments made of fibres, red striated muscle, a
near-black studio with the client's colour as rim light, 50-85 mm lens at f/9-11. Built 2026-10-30 for one video:
all three scenes rendered and checked frame by frame; no second video yet.

## Setup (once per machine)

```bash
brew install --cask blender
mkdir -p ~/.claude/anatomy && cd ~/.claude/anatomy
curl -L -o Z-Anatomy.zip https://raw.githubusercontent.com/Z-Anatomy/Models-of-human-anatomy/master/Z-Anatomy.zip
unzip -q Z-Anatomy.zip -d za          # 87 MB download, 290 MB unpacked: za/Z-Anatomy/Startup.blend
blender -b za/Z-Anatomy/Startup.blend --python ~/.claude/skills/anatomy-broll/scripts/extract.py
```

`extract.py` writes `za_knee.blend`, `za_ankle.blend` and `za_leg.blend` to `~/.claude/anatomy/`: only the structures
each scene uses, positions baked in. The repo's default branch is `master` (`main` gives a 404). Z-Anatomy is
CC BY-SA 4.0: put "3D anatomy: Z-Anatomy (CC BY-SA 4.0)" in the video's description.

## Scenes

| Script | Shot | 30 fps |
|---|---|---|
| `knee.py` | ACL tear: right knee at 90°, kneecap out, from below the front. The tibia shifts forward and twists in, the ACL's fibres stretch, redden and snap, the PCL holds; red flash and a small shake on the snap | 80 frames, snap f31-38 |
| `ankle.py` | Ankle sprain from the front-outside: the foot rolls in, ATFL, CFL and PTFL snap one after another | 92 frames, snaps f31, f39, f47 |
| `leg.py` | Warm-up: whole leg with muscles. The knee glows red, a warm wave runs up from calf to hip, the muscles turn red and the knee calms while the camera pushes in to it | 128 frames, wave f6-58 |

Copy the scene into the video's work folder (the skill's copy stays generic), set `FRAMES` and the event frames so
the snap or the wave lands on its word, then:

```bash
RIM="#2F8FFF" blender -b --python knee.py -- still OUT 20 34 50    # half-size test frames: look at them first
RIM="#2F8FFF" blender -b --python knee.py -- anim OUT              # OUT/f0000.png ... (run in the background)
python3 ~/.claude/skills/anatomy-broll/scripts/encode.py OUT knee.mp4 80
```

`RIM` is the client's brand colour (sRGB hex). Put the MP4 in as a full-frame overlay (capcut `format.md`: Adding a
video or image overlay). The scenes are framed for 9:16; for 16:9 change the size in `look.reset()` and re-aim the
camera.

## How it is built

- `look.py`: Cycles on the Metal GPU, AgX "Medium High Contrast", near-black world. Bone gets colour variation and
  two bump scales in Object texture coordinates (Z-Anatomy's UVs stretch noise into wood grain); cartilage is
  subsurface plus clear coat; a ligament's "Injury" value (0-1) turns it inflamed red and glowing.
- `fibres.py`: a ligament as 40-90 fibre tubes between two footprints taken from the ends of the original ligament
  mesh, rebuilt every frame in a `frame_change_pre` handler with the same topology. `update()` gets the moving end's
  matrix, a strain glow and per-fibre snap and recoil: a snapped fibre splits at a random point, pulls back to its
  anchor and curls.
- Meshes are welded and their normals recalculated (dark marks otherwise), subdivision level 1, smooth shading.
- Light power goes with distance squared: 2-5 W area lights about 0.5 m away for a joint close-up, 25-170 W at about
  2 m for the whole leg. Brighter washed the bone out in the first test.

## Rules

- **One Cycles GPU render at a time.** Two at once crashed Blender while it compiled Metal kernels. Test on the CPU
  while a render runs: `DEVICE=CPU` renders a third of the size at 16 samples.
- About 15-20 s per 1080x1920 frame at 32 samples on an M4 (80 frames: ~25 min). `START=n` resumes at frame n.
- Keep the subject clear of where the captions sit, and look at stills before rendering the whole clip.
- `encode.py` pads a render that is still running with its last frame up to the full count, so the clip can go into
  the project early and be replaced in place later by the finished file (same name, same frame count).
