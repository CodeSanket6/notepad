#!/usr/bin/env bash
# Build a Fedora-compatible notepad RPM with rpmbuild.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
VERSION="$(sed -n "s/.*version: *'\\([^']*\\)'.*/\\1/p" "$ROOT/meson.build" | head -1)"
VERSION="${VERSION:-11.2607.14.0}"
NAME="notepad"
TARBALL="${NAME}-${VERSION}.tar.gz"

export PATH="${HOME}/.local/bin:${PATH}"

RPMBUILD_DIR="${RPMBUILD_DIR:-$HOME/rpmbuild}"
mkdir -p "$RPMBUILD_DIR"/{BUILD,BUILDROOT,RPMS,SOURCES,SPECS,SRPMS}
mkdir -p "$ROOT/rpm" "$ROOT/dist"

echo "==> Packaging ${NAME}-${VERSION}"

STAGE="$(mktemp -d)"
cleanup() { rm -rf "$STAGE"; }
trap cleanup EXIT

SRC_DIR="${STAGE}/${NAME}-${VERSION}"
mkdir -p "$SRC_DIR"

if command -v rsync >/dev/null; then
  rsync -a \
    --exclude='.git' \
    --exclude='flatpak_build' \
    --exclude='_build' \
    --exclude='_rpmbuild' \
    --exclude='build-dir' \
    --exclude='build' \
    --exclude='__pycache__' \
    --exclude='*.pyc' \
    --exclude='*.flatpak' \
    --exclude='rpm/*.rpm' \
    --exclude='rpm/*.src.rpm' \
    --exclude='dist' \
    --exclude='.flatpak-builder' \
    "$ROOT/" "$SRC_DIR/"
else
  # Fallback without rsync
  tar -C "$ROOT" \
    --exclude='.git' \
    --exclude='flatpak_build' \
    --exclude='_build' \
    --exclude='dist' \
    --exclude='*.flatpak' \
    -cf - . | tar -C "$SRC_DIR" -xf -
fi

tar -C "$STAGE" -czf "$RPMBUILD_DIR/SOURCES/${TARBALL}" "${NAME}-${VERSION}"
cp "$SCRIPT_DIR/notepad.spec" "$RPMBUILD_DIR/SPECS/notepad.spec"

if ! command -v meson >/dev/null; then
  echo "error: meson not found (dnf install meson, or: python3 -m pip install --user meson)" >&2
  exit 1
fi
if ! command -v ninja >/dev/null; then
  echo "error: ninja not found (dnf install ninja-build, or: python3 -m pip install --user ninja)" >&2
  exit 1
fi

echo "==> Running rpmbuild (PATH=$PATH)"
# --nodeps: BuildRequires may name RPMs while meson/ninja are available via pip --user
rpmbuild -ba "$RPMBUILD_DIR/SPECS/notepad.spec" --nodeps

RPM_PATH="$(find "$RPMBUILD_DIR/RPMS" -name "${NAME}-${VERSION}-*.rpm" ! -name '*.src.rpm' | head -1)"
SRPM_PATH="$(find "$RPMBUILD_DIR/SRPMS" -name "${NAME}-${VERSION}-*.src.rpm" | head -1)"

if [[ -z "$RPM_PATH" ]]; then
  echo "error: binary RPM not found under $RPMBUILD_DIR/RPMS" >&2
  exit 1
fi

cp -f "$RPM_PATH" "$ROOT/rpm/"
cp -f "$RPM_PATH" "$ROOT/dist/"
if [[ -n "$SRPM_PATH" ]]; then
  cp -f "$SRPM_PATH" "$ROOT/rpm/"
  cp -f "$SRPM_PATH" "$ROOT/dist/"
fi

OUT_RPM="$ROOT/rpm/$(basename "$RPM_PATH")"
echo
echo "Built: $OUT_RPM"
echo "Also:  $ROOT/dist/$(basename "$RPM_PATH")"
echo
echo "Install:"
echo "  sudo dnf install -y \"$OUT_RPM\""
echo "  # or: sudo rpm -ivh \"$OUT_RPM\""
