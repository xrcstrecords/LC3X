#!/bin/bash
# Update LC3X from its git remote and install it into Ableton Live's User Library (macOS).
# Usage: ./install.sh [--link] [--no-pull]
#   --link     symlink instead of copying (Live then runs the repo's files directly)
#   --no-pull  install what is on disk, without git pull
set -euo pipefail
LINK=0
PULL=1
for arg in "$@"; do
  case "$arg" in
    --link) LINK=1 ;;
    --no-pull) PULL=0 ;;
    *) echo "unknown option: $arg" >&2; exit 2 ;;
  esac
done

HERE="$(cd "$(dirname "$0")" && pwd)"
if [ -d "$HERE/ableton/LC3X" ]; then REPO="$HERE"; else REPO="$(cd "$HERE/.." && pwd)"; fi
SRC="$REPO/ableton/LC3X"

if [ "$PULL" = 1 ]; then
  if git -C "$REPO" pull --ff-only --quiet; then
    echo "Pulled: up to date with the remote."
  else
    echo "WARNING: git pull failed (see above). Installing what is on disk." >&2
  fi
fi

[ -f "$SRC/core.py" ] || { echo "LC3X source not found at $SRC" >&2; exit 1; }
DEST_DIR="$HOME/Music/Ableton/User Library/Remote Scripts"
DEST="$DEST_DIR/LC3X"
mkdir -p "$DEST_DIR"
rm -rf "$DEST"
if [ "$LINK" = 1 ]; then
  ln -s "$SRC" "$DEST"
  echo "Linked $DEST -> $SRC"
else
  mkdir -p "$DEST"
  rsync -a --exclude '__pycache__' --exclude '*.pyc' "$SRC/" "$DEST/"
  echo "Copied to $DEST"
fi
echo "Installed version: $(git -C "$REPO" log -1 --format='%h %s' 2>/dev/null || echo unknown)"
echo "Restart Live (or set the Control Surface slot to None and back to LC3X)."
echo "Settings > Link, Tempo & MIDI: Control Surface LC3X, input and output = the LC3 DAW port."
