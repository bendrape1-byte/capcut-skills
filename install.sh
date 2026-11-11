#!/bin/sh
# Link the skills into ~/.claude/skills and set up the shared Python env. Safe to run again after a git pull.
set -e
REPO=$(cd "$(dirname "$0")" && pwd)
SKILLS=~/.claude/skills
DATA=~/.claude/capcut
mkdir -p "$SKILLS" "$DATA"

for s in capcut capcut-new capcut-learn capcut-clear capcut-clip js3d-broll; do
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
command -v ffmpeg >/dev/null || echo "ffmpeg missing: brew install ffmpeg"
echo "done. Next: python3 $SKILLS/capcut/scripts/harvest.py  (catalog of your CapCut resources)"
