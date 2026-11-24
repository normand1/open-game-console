#!/bin/sh
# Sonic Time Twisted, Windows build (32-bit), on the TV: Box64 -> Wine 10.0 (x86-64, WoW64) -> the game.
wlr-randr --output HDMI-A-1 --mode 1920x1080 >/home/pi/randr.log 2>&1
unset DISPLAY   # use Wine on Wayland, not Xwayland
. /home/pi/box64-test/env.sh
export WINEDEBUG=err+all,+winediag
[ -f /home/pi/box64-test/stt-extra-env.sh ] && . /home/pi/box64-test/stt-extra-env.sh
cd /home/pi/box64-test/stt-win
exec $BOX64BIN "$W/bin/wine" SonicTimeTwisted.exe >/home/pi/box64-test/run-stt.log 2>&1
