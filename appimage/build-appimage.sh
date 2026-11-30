#!/usr/bin/env bash
# Build a (host GI/GTK) AppImage for Notepad.
# The AppImage bundles app code + data; runtime needs host python3 + PyGObject + GTK4 + Libadwaita + GtkSourceView5.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
VERSION="$(sed -n "s/.*version: *'\\([^']*\\)'.*/\\1/p" "$ROOT/meson.build" | head -1)"
VERSION="${VERSION:-11.2607.14.0}"
APP_ID="io.github.CodeSanket6.notepad"
ARCH="$(uname -m)"
OUT_NAME="Notepad-${VERSION}-${ARCH}.AppImage"

export PATH="${HOME}/.local/bin:${PATH}"

STAGE="$(mktemp -d)"
cleanup() { rm -rf "$STAGE"; }
trap cleanup EXIT

APPDIR="$STAGE/Notepad.AppDir"
mkdir -p "$APPDIR/usr/bin" \
  "$APPDIR/usr/share/applications" \
  "$APPDIR/usr/share/metainfo" \
  "$APPDIR/usr/share/notepad/styles" \
  "$APPDIR/usr/share/icons/hicolor" \
  "$APPDIR/usr/lib/notepad"

echo "==> Staging AppDir"

# Python package
cp "$ROOT"/src/*.py "$APPDIR/usr/lib/notepad/"
# Ensure package import name
if [[ ! -f "$APPDIR/usr/lib/notepad/__init__.py" ]]; then
  echo "# Notepad package" > "$APPDIR/usr/lib/notepad/__init__.py"
fi

# Styles + icons + desktop + metainfo
cp "$ROOT/data/styles/fluent.css" "$APPDIR/usr/share/notepad/styles/"
cp -r "$ROOT/data/icons/hicolor/"* "$APPDIR/usr/share/icons/hicolor/"
cp "$ROOT/data/${APP_ID}.desktop.in" "$APPDIR/usr/share/applications/${APP_ID}.desktop"
# AppImage top-level desktop + icon (required by appimagetool)
cp "$APPDIR/usr/share/applications/${APP_ID}.desktop" "$APPDIR/${APP_ID}.desktop"
# Prefer 256px PNG as AppDir icon
ICON_SRC="$ROOT/data/icons/hicolor/256x256/apps/${APP_ID}.png"
cp "$ICON_SRC" "$APPDIR/${APP_ID}.png"
cp "$ICON_SRC" "$APPDIR/.DirIcon"
if [[ -f "$ROOT/data/${APP_ID}.metainfo.xml.in" ]]; then
  cp "$ROOT/data/${APP_ID}.metainfo.xml.in" "$APPDIR/usr/share/metainfo/${APP_ID}.metainfo.xml"
fi

# Patch desktop Exec to AppRun-relative binary name used inside the image
sed -i 's|^Exec=.*|Exec=notepad %F|' "$APPDIR/${APP_ID}.desktop"
sed -i 's|^Exec=.*|Exec=notepad %F|' "$APPDIR/usr/share/applications/${APP_ID}.desktop"

# Internal launcher
cat > "$APPDIR/usr/bin/notepad" <<'EOF'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
ROOT="$(dirname "$HERE")"
export PKGDATADIR="$ROOT/share/notepad"
export PYTHONPATH="$ROOT/lib${PYTHONPATH:+:$PYTHONPATH}"
# Import as top-level package "notepad"
if [ -d "$ROOT/lib/notepad" ] && [ ! -d "$ROOT/lib/python3/notepad" ]; then
  # Make "import notepad" resolve: put parent of package on path (already ROOT/lib)
  :
fi
exec python3 -c "import sys; from notepad.app import main; sys.exit(main())" "$@"
EOF
chmod 0755 "$APPDIR/usr/bin/notepad"

# AppRun
cat > "$APPDIR/AppRun" <<'EOF'
#!/bin/sh
set -e
HERE="$(dirname "$(readlink -f "$0")")"
export PATH="$HERE/usr/bin:${PATH}"
export PKGDATADIR="$HERE/usr/share/notepad"
export PYTHONPATH="$HERE/usr/lib${PYTHONPATH:+:$PYTHONPATH}"
export XDG_DATA_DIRS="$HERE/usr/share:${XDG_DATA_DIRS:-/usr/local/share:/usr/share}"
exec "$HERE/usr/bin/notepad" "$@"
EOF
chmod 0755 "$APPDIR/AppRun"

# Fetch appimagetool if needed
TOOLS_DIR="${APPIMAGE_TOOLS_DIR:-$ROOT/appimage/tools}"
mkdir -p "$TOOLS_DIR"
APPIMAGETOOL="$TOOLS_DIR/appimagetool-${ARCH}.AppImage"
if [[ ! -x "$APPIMAGETOOL" ]]; then
  echo "==> Downloading appimagetool"
  URL="https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-${ARCH}.AppImage"
  if ! curl -fsSL -o "$APPIMAGETOOL" "$URL"; then
    echo "error: failed to download appimagetool from $URL" >&2
    exit 1
  fi
  chmod +x "$APPIMAGETOOL"
fi

mkdir -p "$ROOT/appimage" "$ROOT/dist"
OUT="$ROOT/appimage/$OUT_NAME"

echo "==> Running appimagetool"
# ARCH env helps appimagetool; extract-and-run avoids FUSE requirement
export ARCH
if ! APPIMAGE_EXTRACT_AND_RUN=1 "$APPIMAGETOOL" "$APPDIR" "$OUT"; then
  # Fallback: some hosts need --no-appstream
  APPIMAGE_EXTRACT_AND_RUN=1 "$APPIMAGETOOL" --no-appstream "$APPDIR" "$OUT"
fi

chmod +x "$OUT"
cp -f "$OUT" "$ROOT/dist/"

echo
echo "Built: $OUT"
echo "Also:  $ROOT/dist/$OUT_NAME"
echo
echo "Run:"
echo "  \"$OUT\""
echo "Requires host: python3, python3-gobject, GTK4, Libadwaita, GtkSourceView 5"
