# capcut-skills

Claude Code skills that edit CapCut projects directly. Claude reads and writes the project file
(`draft_info.json`), so a cut, a zoom keyframe, a mask or a full caption track lands in a normal CapCut
project that you open and finish by hand.

Mac only, CapCut desktop 9.x. CapCut's project format isn't documented, so everything the skill knows comes
from decoding real projects, and each fact in `capcut/reference/` notes how it was checked.

## Commands

| Command | What it does |
|---|---|
| `/capcut` | General CapCut work: cuts, captions, keyframes, speed, masks, blend modes, transitions, inverted captions |
| `/capcut-new` | Sets up a preset for a client from a project you styled by hand, then asks about the rest |
| `/capcut-<client>` | Edits in that client's style, once the preset exists |
| `/capcut-learn` | Takes a finished video apart (every frame measured, the frames that matter looked at, captions per spoken word, sound) and rebuilds its edit in CapCut from your footage, then compares the copy with the original |
| `/capcut-learn-project` | Adds something new to the skill: decodes it from a CapCut project, tests it in a scratch project, writes it down |
| `/capcut-clip` | Finds clips in a finished podcast; you trim and approve them in the browser, then each approved clip gets its own CapCut project |
| `/capcut-clear "<project>"` | Moves the files a finished project used out of `~/Downloads` to the Trash, keeping anything another project still uses |
| `/anatomy-broll` | Renders anatomy B-roll in Blender from real 3D models. Three scenes so far: a torn ACL, a sprained ankle and a leg warming up |
| `/js3d-broll` | Renders lit 3D B-roll in JavaScript in under a minute per clip. Three templates: a stage for objects, numbers and simple characters on a flat backdrop colour (explainer animations that look 3D), the crash-test dummy landing from REEL-33 (studio light), and a garden with animals (sun and sky, plants, fur). Also glass: a traced clip, or two traced stills animated in 2D |

Presets are private. They live in `~/.claude/skills/capcut-<client>/` and stay out of this repo.

## Install

```bash
git clone https://github.com/bendrape1-byte/capcut-skills ~/capcut-skills
~/capcut-skills/install.sh
python3 ~/.claude/skills/capcut/scripts/harvest.py
```

`install.sh` links the eight skills into `~/.claude/skills/` and creates a Python env in `~/.claude/capcut/`
with mlx-whisper (local transcription, Apple Silicon), pyphen and onnxruntime. `/capcut-learn` downloads a
sound-separation model (~149 MB, BandIt v2, weights CC BY-SA 4.0) the first time it looks for sound effects; that
code is ported from [rea-video](https://github.com/JuneYaooo/rea-video) (Apache 2.0). `harvest.py` goes through your CapCut
projects and catalogs every effect, transition, font and animation you've used, with the ids Claude needs to
clone them. The catalog stays on your machine.

You also need `ffmpeg` (`brew install ffmpeg`). To update, run `git pull` followed by `./install.sh`.

Optional, for sound effects: install [earshot](https://github.com/Leonxlnx/earshot) as its README says, then run
`sfx_catalog.py` on your SFX folders with earshot's Python. It writes `~/.claude/capcut/sfx.md` with each
file's length, loudness and the time of its loudest moment, plus what it sounds like. Claude then picks a sound
from a description and lines its peak up with the cut.

Optional, for proof cards (a pop-up of the real article behind a claim): Google Chrome and playwright-core
(`npm i -g playwright-core`). Claude screenshots the article, crops out the outlet's name, the headline and the
sentence with the number, and runs a highlighter over the number.

`/anatomy-broll` needs Blender (`brew install --cask blender`) and the Z-Anatomy models, which Claude downloads the
first time (the steps are in the skill's SKILL.md). The models are free under CC BY-SA 4.0 as long as you credit
Z-Anatomy, for example in the video's description. Expect slow renders: about 20 seconds a frame on an M4, around
25 minutes for an 80-frame clip.

## Ground rules

- Close CapCut before Claude writes a project. CapCut overwrites project files when it saves.
- Claude copies your project and writes to the copy. It never edits your originals.
- A built project isn't verified until someone has looked at it in CapCut. Claude checks the file itself and
  then tells you which timestamps to look at.
