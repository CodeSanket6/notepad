#!/usr/bin/env bash
# Build a Debian/Ubuntu .deb for Notepad via meson DESTDIR + dpkg-deb.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
VERSION="$(sed -n "s/.*version: *'\\([^']*\\)'.*/\\1/p" "$ROOT/meson.build" | head -1)"
VERSION="${VERSION:-11.2607.14.0}"
NAME="notepad"
ARCH="all"
PKG_VER="${VERSION}-1"
DEB_NAME="${NAME}_${PKG_VER}_${ARCH}.deb"

export PATH="${HOME}/.local/bin:${PATH}"

if ! command -v meson >/dev/null; then
  echo "error: meson not found" >&2
  exit 1
fi
if ! command -v ninja >/dev/null; then
  echo "error: ninja not found" >&2
  exit 1
fi
if ! command -v dpkg-deb >/dev/null; then
  echo "error: dpkg-deb not found" >&2
  exit 1
fi

STAGE="$(mktemp -d)"
cleanup() { rm -rf "$STAGE"; }
trap cleanup EXIT

BUILD_DIR="$STAGE/build"
DESTDIR="$STAGE/root"
mkdir -p "$DESTDIR" "$ROOT/deb" "$ROOT/dist"

echo "==> Meson configure/install into DESTDIR"
meson setup "$BUILD_DIR" "$ROOT" --prefix=/usr --buildtype=release
meson compile -C "$BUILD_DIR"
DESTDIR="$DESTDIR" meson install -C "$BUILD_DIR" --no-rebuild

# Drop byte-compiled files
find "$DESTDIR" -type d -name '__pycache__' -exec rm -rf {} + 2>/dev/null || true
find "$DESTDIR" -name '*.pyc' -delete 2>/dev/null || true

# Debian control metadata
mkdir -p "$DESTDIR/DEBIAN"
PY_VER="$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
# Prefer a portable Depends set; python3 site-packages path is whatever meson used.
cat > "$DESTDIR/DEBIAN/control" <<EOF
Package: ${NAME}
Version: ${PKG_VER}
Section: editors
Priority: optional
Architecture: ${ARCH}
Maintainer: Notepad Packager <notepad@localhost>
Depends: python3 (>= 3.11), python3-gi, gir1.2-gtk-4.0, gir1.2-adw-1, gir1.2-gtksource-5
Description: Windows 11 Fluent text editor for Linux
 A modern Linux text editor inspired by Windows 11 Fluent Notepad.
 Built with GTK 4, Libadwaita, and GtkSourceView 5. Includes multi-tab
 editing, find/replace, go-to-line, Fluent theming, persistent tabs,
 and a customizable application icon (PNG/SVG).
EOF

cat > "$DESTDIR/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e
if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database -q /usr/share/applications || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -q /usr/share/icons/hicolor || true
elif command -v gtk4-update-icon-cache >/dev/null 2>&1; then
  gtk4-update-icon-cache -q /usr/share/icons/hicolor || true
fi
EOF
chmod 0755 "$DESTDIR/DEBIAN/postinst"

cat > "$DESTDIR/DEBIAN/postrm" <<'EOF'
#!/bin/sh
set -e
if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database -q /usr/share/applications || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -q /usr/share/icons/hicolor || true
fi
EOF
chmod 0755 "$DESTDIR/DEBIAN/postrm"

# Installed-Size in KiB
INSTALLED_SIZE="$(du -sk "$DESTDIR" | awk '{print $1}')"
echo "Installed-Size: ${INSTALLED_SIZE}" >> "$DESTDIR/DEBIAN/control"

echo "==> Building ${DEB_NAME}"
OUT="$ROOT/deb/${DEB_NAME}"
fakeroot dpkg-deb --build "$DESTDIR" "$OUT"
cp -f "$OUT" "$ROOT/dist/"

echo
echo "Built: $OUT"
echo "Also:  $ROOT/dist/${DEB_NAME}"
echo
echo "Install:"
echo "  sudo apt install -y \"$OUT\""
echo "  # or: sudo dpkg -i \"$OUT\""
