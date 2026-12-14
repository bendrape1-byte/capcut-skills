#!/bin/sh
# Link the skills into ~/.claude/skills and set up the shared Python env. Safe to run again after a git pull.
set -e
REPO=$(cd "$(dirname "$0")" && pwd)
SKILLS=~/.claude/skills
DATA=~/.claude/capcut
mkdir -p "$SKILLS" "$DATA"

for s in capcut capcut-new capcut-learn capcut-learn-project capcut-clear capcut-clip anatomy-broll js3d-broll; do
  if [ -e "$SKILLS/$s" ] && [ ! -L "$SKILLS/$s" ]; then
    echo "$SKILLS/$s exists and is not a link from this repo - move it away first"; exit 1
  fi
  ln -sfn "$REPO/$s" "$SKILLS/$s"
  echo "linked /$s"
done

if [ ! -x "$DATA/.venv/bin/python" ]; then
  python3 -m venv "$DATA/.venv"
  "$DATA/.venv/bin/pip" install -q mlx-whisper pyphen   # mlx-whisper needs Apple Silicon
fi
# capcut-learn's sfx_track.py: sound separation on the CPU (an existing env gets it on the next run too)
"$DATA/.venv/bin/python" -c "import onnxruntime, numpy" 2>/dev/null || "$DATA/.venv/bin/pip" install -q onnxruntime numpy
command -v ffmpeg >/dev/null || echo "ffmpeg missing: brew install ffmpeg"
command -v blender >/dev/null || echo "blender missing (only /anatomy-broll needs it): brew install --cask blender"
echo "done. Next: python3 $SKILLS/capcut/scripts/harvest.py  (catalog of your CapCut resources)"
