#!/bin/bash
# Build macclean.app with Apple's free Command Line Tools — no Xcode needed.
#
#   ./build-app.sh            build into ./build/macclean.app
#   ./build-app.sh --install  build, then copy to /Applications
#
set -euo pipefail
cd "$(dirname "$0")"

INSTALL=0
if [[ "${1:-}" == "--install" ]]; then INSTALL=1; fi

if [[ "$(uname)" != "Darwin" ]]; then
  echo "Please run this on a Mac." >&2; exit 1
fi
if ! command -v swiftc >/dev/null 2>&1; then
  echo "swiftc wasn't found. Install Apple's Command Line Tools with:  xcode-select --install" >&2; exit 1
fi

BUILD="build"
APP="$BUILD/macclean.app"
TMP="$BUILD/tmp"
rm -rf "$APP" "$TMP"            # only our own previous build output
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources/engine" "$TMP"

echo "• Compiling the app…"
HOST_ARCH="$(uname -m)"          # arm64 or x86_64
OTHER_ARCH="x86_64"; [[ "$HOST_ARCH" == "x86_64" ]] && OTHER_ARCH="arm64"
compile() {  # $1 = arch
  swiftc -O -target "$1-apple-macos12.0" -framework Cocoa -framework WebKit \
    -o "$TMP/macclean-$1" app/main.swift
}
if ! compile "$HOST_ARCH" 2>"$TMP/errors.txt"; then
  echo "The Swift compiler reported a problem:" >&2
  cat "$TMP/errors.txt" >&2
  echo >&2; echo "Copy the message above and send it to whoever is helping you build macclean." >&2
  exit 1
fi
BINARIES=("$TMP/macclean-$HOST_ARCH")
if compile "$OTHER_ARCH" 2>/dev/null; then BINARIES+=("$TMP/macclean-$OTHER_ARCH"); fi
lipo -create "${BINARIES[@]}" -output "$APP/Contents/MacOS/macclean"

echo "• Copying the engine…"
cp macclean.py "$APP/Contents/Resources/engine/"
ditto macclean "$APP/Contents/Resources/engine/macclean"
find "$APP/Contents/Resources/engine" -name "__pycache__" -type d -prune -exec rm -rf {} +
cp app/Info.plist "$APP/Contents/Info.plist"

echo "• Making the icon…"
ICONSET="$TMP/AppIcon.iconset"
mkdir -p "$ICONSET"
for size in 16 32 128 256 512; do
  sips -z "$size" "$size" app/AppIcon.png --out "$ICONSET/icon_${size}x${size}.png" >/dev/null
  double=$((size * 2))
  sips -z "$double" "$double" app/AppIcon.png --out "$ICONSET/icon_${size}x${size}@2x.png" >/dev/null
done
iconutil -c icns "$ICONSET" -o "$APP/Contents/Resources/AppIcon.icns"

echo "• Signing (ad hoc, free)…"
codesign --force --deep --sign - "$APP" >/dev/null
rm -rf "$TMP"

echo "Built $APP"

if [[ $INSTALL -eq 1 ]]; then
  DEST="/Applications/macclean.app"
  if [[ -e "$DEST" ]]; then
    read -r -p "Replace the macclean already in Applications? The old copy goes to the Trash. [y/N] " answer
    if [[ ! "$answer" =~ ^[yY] ]]; then echo "Left the existing app alone."; exit 0; fi
    osascript -e 'tell application "macclean" to quit' >/dev/null 2>&1 || true
    sleep 1
    osascript -e "tell application \"Finder\" to delete (POSIX file \"$DEST\")" >/dev/null
  fi
  ditto "$APP" "$DEST"
  echo "Installed to $DEST — open it from Applications or Launchpad."
else
  echo "Open it with:  open \"$APP\"     (or run ./build-app.sh --install to put it in Applications)"
fi
