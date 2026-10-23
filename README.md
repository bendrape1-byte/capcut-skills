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
| `/capcut-learn` | Adds something new to the skill: decodes it, tests it in a scratch project, writes it down |
| `/capcut-clear "<project>"` | Moves the files a finished project used out of `~/Downloads` to the Trash, keeping anything another project still uses |

Presets are private. They live in `~/.claude/skills/capcut-<client>/` and stay out of this repo.

## Install

```bash
git clone https://github.com/bendrape1-byte/capcut-skills ~/capcut-skills
~/capcut-skills/install.sh
python3 ~/.claude/skills/capcut/scripts/harvest.py
```

`install.sh` links the four skills into `~/.claude/skills/` and creates a Python env in `~/.claude/capcut/`
with mlx-whisper (local transcription, Apple Silicon) and pyphen. `harvest.py` goes through your CapCut
projects and catalogs every effect, transition, font and animation you've used, with the ids Claude needs to
clone them. The catalog stays on your machine.

You also need `ffmpeg` (`brew install ffmpeg`). To update, run `git pull` followed by `./install.sh`.

Optional, for sound effects: install [earshot](https://github.com/Leonxlnx/earshot) as its README says, then run
`sfx_catalog.py` on your SFX folders with earshot's Python. It writes `~/.claude/capcut/sfx.md` with each
file's length, loudness and the time of its loudest moment, plus what it sounds like. Claude then picks a sound
from a description and lines its peak up with the cut.

Optional, for a client's own B-roll: keep their footage in a fixed folder (not `~/Downloads`) and run
`broll_catalog.py scan <client> "<folder>"` with the capcut env's Python. It splits every clip into scenes and saves a
contact sheet for each. Claude then describes each scene once, asks you for what only you know (who, where, what must
never be shown) and writes it to `broll.md` in the client's preset. Edits then pick footage by description and use
the right seconds of the right file. The library stays in the private preset.

## Ground rules

- Close CapCut before Claude writes a project. CapCut overwrites project files when it saves.
- Claude copies your project and writes to the copy. It never edits your originals.
- A built project isn't verified until someone has looked at it in CapCut. Claude checks the file itself and
  then tells you which timestamps to look at.
