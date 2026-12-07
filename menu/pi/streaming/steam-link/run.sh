#!/bin/sh
# Steam Link on the TV: Valve's app for Steam Remote Play, which plays the games of a
# computer running Steam, on the same network, here. ../setup-steam-link.sh fetches the
# app into ~/.local/share/SteamLink, where game.json's "needs" looks for it.
#
# This sets what Valve's own steamlink.sh sets, then starts the app. It leaves out that
# script's first run, which uses sudo to add udev rules (every USB device to the group
# plugdev, every hidraw device to input) that would change how other games see
# controllers, and waits for Return. Nor does it look for a newer app as it starts:
# setup-steam-link.sh, run again, fetches one.
#
# The console's gamepad for phones, and a controller plugged in, reach the app's SDL
# as Xbox 360 pads. Its menus are drawn through Xwayland, which cage starts: its Qt has
# no Wayland plugin. The stream's own picture goes to the screen through Wayland.
set -u

TOP="$HOME/.local/share/SteamLink"
if [ ! -x "$TOP/bin/shell" ]; then
  echo "steam-link: there is no Steam Link app in $TOP: sh ../setup-steam-link.sh fetches it" >&2
  exit 127
fi
for QTDIR in "$TOP"/Qt-*; do break; done  # Valve's app carries one Qt
export QTDIR
export TMPDIR="$TOP/.tmp"
rm -rf "$TMPDIR"
mkdir -p "$TMPDIR"
export PATH="$TOP/bin:$PATH"
export QT_PLUGIN_PATH="$QTDIR/plugins"
export LD_LIBRARY_PATH="$TOP/lib:$QTDIR/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export SDL_GAMECONTROLLERCONFIG_FILE="${XDG_DATA_HOME:-$HOME/.local/share}/Valve Corporation/SteamLink/controller_map.txt"
export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-xcb}"
cd "$TOP" || exit 1
exec shell "$@"
