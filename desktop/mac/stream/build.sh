#!/bin/sh
# Builds "Console Stream.app" for this Mac from the Swift files here, into build/
# beside this script. It needs Apple's command line tools (xcode-select --install),
# and nothing else: no Xcode project, no account. The app is signed for this Mac alone
# ("ad hoc"), so macOS opens it here without asking. Copied to another Mac it is a
# download from an unknown developer, which that Mac's owner must allow: build it
# there instead.
#
#   sh build.sh              build/Console Stream.app
#   sh build.sh --install    and a copy in /Applications
#
# macOS asks two things of whoever opens it, once each: whether it may find devices on
# the local network (a console finds the Mac by its announcement there), and, the
# first time a console plays, whether it may record the screen and its sound (it
# records its own window and nothing else). An app built again is a new app to macOS,
# which may ask again.
set -eu

HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../../.." && pwd)
PAGE=$REPO/store/pi/portal/page          # the console's own icon is the app's
VERSION=$(cat "$REPO/menu/pi/VERSION")
APP="$HERE/build/Console Stream.app"

command -v swiftc >/dev/null 2>&1 || {
  echo "build.sh: no swiftc. Install Apple's command line tools: xcode-select --install" >&2
  exit 1
}

rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"

# The Dock's icon, in each size macOS asks for, from the console's own.
ICONS=$HERE/build/icon.iconset
rm -rf "$ICONS"
mkdir -p "$ICONS"
for SIZE in 16 32 128 256 512; do
  sips -z "$SIZE" "$SIZE" "$PAGE/icon.png" --out "$ICONS/icon_${SIZE}x${SIZE}.png" >/dev/null
  sips -z "$((SIZE * 2))" "$((SIZE * 2))" "$PAGE/icon.png" --out "$ICONS/icon_${SIZE}x${SIZE}@2x.png" >/dev/null
done
iconutil -c icns "$ICONS" -o "$APP/Contents/Resources/icon.icns"
rm -rf "$ICONS"

# The page --probe opens: what a stream is tried with, with no game.
cp "$HERE/probe.html" "$APP/Contents/Resources/"

cat >"$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
	<key>CFBundleName</key><string>Console Stream</string>
	<key>CFBundleDisplayName</key><string>Console Stream</string>
	<key>CFBundleIdentifier</key><string>org.opengameconsole.stream</string>
	<key>CFBundleExecutable</key><string>ConsoleStream</string>
	<key>CFBundleIconFile</key><string>icon</string>
	<key>CFBundlePackageType</key><string>APPL</string>
	<key>CFBundleShortVersionString</key><string>$VERSION</string>
	<key>CFBundleVersion</key><string>$VERSION</string>
	<key>LSMinimumSystemVersion</key><string>14.0</string>
	<key>LSApplicationCategoryType</key><string>public.app-category.games</string>
	<key>NSHighResolutionCapable</key><true/>
	<key>NSPrincipalClass</key><string>NSApplication</string>
	<key>NSLocalNetworkUsageDescription</key>
	<string>So that your Open Game Console can find this Mac and play from it.</string>
	<key>NSBonjourServices</key>
	<array><string>_ogcstream._tcp</string></array>
</dict>
</plist>
PLIST

swiftc -O -swift-version 5 -target "$(uname -m)-apple-macos14.0" \
  -framework AppKit -framework WebKit -framework Network -framework ScreenCaptureKit \
  -framework VideoToolbox -framework CoreMedia -framework CryptoKit \
  -o "$APP/Contents/MacOS/ConsoleStream" \
  "$HERE/main.swift" "$HERE/Wire.swift" "$HERE/Capture.swift" "$HERE/Input.swift" "$HERE/Pads.swift"
codesign --force --sign - "$APP" >/dev/null 2>&1 || echo "build.sh: could not sign it: macOS may ask before opening it"

echo "built: $APP"
if [ "${1:-}" = "--install" ]; then
  rm -rf "/Applications/Console Stream.app"
  cp -R "$APP" /Applications/
  echo "installed: /Applications/Console Stream.app"
fi
