#!/bin/bash
# LC3X installer for macOS: copies the LC3X folder next to this file into
# Ableton Live's User Library. Double-click it in Finder, or run it in Terminal.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
SRC="$HERE/LC3X"
DEST_DIR="$HOME/Music/Ableton/User Library/Remote Scripts"
[ -f "$SRC/core.py" ] || { echo "The LC3X folder was not found next to this installer." >&2; exit 1; }
mkdir -p "$DEST_DIR"
rm -rf "$DEST_DIR/LC3X"
cp -R "$SRC" "$DEST_DIR/LC3X"
find "$DEST_DIR/LC3X" -name '__pycache__' -prune -exec rm -rf {} +
echo "LC3X installed to: $DEST_DIR/LC3X"
echo "Restart Live, then: Settings > Link, Tempo & MIDI > Control Surface = LC3X,"
echo "Input and Output = the Launch Control 3 DAW port. Turn off the stock Launch_Control_3 surface."
