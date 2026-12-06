#!/bin/sh
# Builds "Open Game Console.app" for this Mac from main.swift, into build/ beside this
# script. It needs Apple's command line tools (xcode-select --install), and nothing
# else: no Xcode project, no account. The app is signed for this Mac alone ("ad hoc"),
# so macOS opens it here without asking. Copied to another Mac it is a download from
# an unknown developer, which that Mac's owner must allow: build it there instead.
#
#   sh build.sh              build/Open Game Console.app
#   sh build.sh --install    and a copy in /Applications
set -eu

HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../.." && pwd)
PAGE=$REPO/store/pi/portal/page          # the console's page: its icon and fonts are the app's
VERSION=$(cat "$REPO/menu/pi/VERSION")
APP="$HERE/build/Open Game Console.app"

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

# For the window's first screen, while it looks for a console.
cp "$PAGE/icon.png" "$PAGE/jersey10.ttf" "$PAGE/jersey25.ttf" "$PAGE/OFL.txt" "$APP/Contents/Resources/"

cat >"$APP/Contents/Info.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
	<key>CFBundleName</key><string>Open Game Console</string>
	<key>CFBundleDisplayName</key><string>Open Game Console</string>
	<key>CFBundleIdentifier</key><string>org.opengameconsole.send</string>
	<key>CFBundleExecutable</key><string>OpenGameConsole</string>
	<key>CFBundleIconFile</key><string>icon</string>
	<key>CFBundlePackageType</key><string>APPL</string>
	<key>CFBundleShortVersionString</key><string>$VERSION</string>
	<key>CFBundleVersion</key><string>$VERSION</string>
	<key>LSMinimumSystemVersion</key><string>12.0</string>
	<key>LSApplicationCategoryType</key><string>public.app-category.utilities</string>
	<key>NSHighResolutionCapable</key><true/>
	<key>NSPrincipalClass</key><string>NSApplication</string>
	<!-- The console is on the home network, and speaks plain http there. -->
	<key>NSAppTransportSecurity</key>
	<dict>
		<key>NSAllowsLocalNetworking</key><true/>
		<key>NSAllowsArbitraryLoadsInWebContent</key><true/>
	</dict>
	<key>NSLocalNetworkUsageDescription</key>
	<string>To find your Open Game Console on this network and send it games.</string>
	<key>NSBonjourServices</key>
	<array><string>_ogconsole._tcp</string></array>
	<!-- Any file or folder may be dropped on the Dock icon; this is the program to
	     open none of them with by default. -->
	<key>CFBundleDocumentTypes</key>
	<array>
		<dict>
			<key>CFBundleTypeName</key><string>Game</string>
			<key>CFBundleTypeRole</key><string>Viewer</string>
			<key>LSHandlerRank</key><string>None</string>
			<key>LSItemContentTypes</key>
			<array><string>public.item</string><string>public.folder</string></array>
		</dict>
	</array>
</dict>
</plist>
EOF

swiftc -O -swift-version 5 -target "$(uname -m)-apple-macos12.0" \
  -framework AppKit -framework WebKit -framework Network \
  -o "$APP/Contents/MacOS/OpenGameConsole" "$HERE/main.swift"
codesign --force --sign - "$APP" >/dev/null 2>&1 || echo "build.sh: could not sign it: macOS may ask before opening it"

echo "built: $APP"
if [ "${1:-}" = "--install" ]; then
  rm -rf "/Applications/Open Game Console.app"
  cp -R "$APP" /Applications/
  echo "installed: /Applications/Open Game Console.app"
fi
