#!/bin/sh
# Spelunky Classic HD 1.2.2, the native ARM64 Linux build: no Box64 at all. X through Xwayland.
wlr-randr --output HDMI-A-1 --mode 1920x1080 >/home/pi/randr.log 2>&1
cd /home/pi/box64-test/sch-arm64
export LD_LIBRARY_PATH=/home/pi/box64-test/native-libs/lib
[ -f /home/pi/box64-test/sch-extra-env.sh ] && . /home/pi/box64-test/sch-extra-env.sh
exec ./SpelunkyClassicHD >/home/pi/box64-test/run-sch.log 2>&1
