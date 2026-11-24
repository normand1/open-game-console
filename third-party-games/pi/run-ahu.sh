#!/bin/sh
# Runs the Windows build of All Hell Unleashed on the TV: Box64 -> Wine 10.0 (x86-64) -> the game.
wlr-randr --output HDMI-A-1 --mode 1920x1080 >/home/pi/randr.log 2>&1
unset DISPLAY   # tested with Wine on Wayland, before Xwayland was installed
. /home/pi/box64-test/env.sh
[ -f /home/pi/box64-test/extra-env.sh ] && . /home/pi/box64-test/extra-env.sh
cd /home/pi/box64-test/ahu
exec $BOX64BIN "$W/bin/wine" "All Hell Unleashed - Ultimate Edition (Fista Productions).exe" >/home/pi/box64-test/run.log 2>&1
