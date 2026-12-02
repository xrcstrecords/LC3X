#!/bin/bash
# Build the portable package: dist/LC3X-<version>.zip with the script folder,
# both installers, the manual and the licence.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
VERSION="$(sed -n "s/^__version__ = '\(.*\)'/\1/p" "$REPO/ableton/LC3X/__init__.py")"
NAME="LC3X-$VERSION"
STAGE="$(mktemp -d)/$NAME"
mkdir -p "$STAGE/docs"
rsync -a --exclude '__pycache__' --exclude '*.pyc' --exclude '*.rsls*' "$REPO/ableton/LC3X/" "$STAGE/LC3X/"
cp "$REPO/package/install-macos.command" "$REPO/package/install-windows.bat" "$STAGE/"
cp "$REPO/LICENSE" "$STAGE/"
cp "$REPO/README.md" "$STAGE/README.md"
cp -R "$REPO/docs/MANUAL.md" "$REPO/docs/images" "$STAGE/docs/"
mkdir -p "$REPO/dist"
rm -f "$REPO/dist/$NAME.zip"
(cd "$(dirname "$STAGE")" && zip -qr -X "$REPO/dist/$NAME.zip" "$NAME")
echo "$REPO/dist/$NAME.zip"
