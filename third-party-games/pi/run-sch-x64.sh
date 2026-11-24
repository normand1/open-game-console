#!/bin/sh
# Spelunky Classic HD 1.2.2, Linux x86-64 build (from its AppImage), on the TV: Box64 0.4.4, X through Xwayland.
wlr-randr --output HDMI-A-1 --mode 1920x1080 >/home/pi/randr.log 2>&1
BOX64_WHICH=new . /home/pi/box64-test/env.sh
cd /home/pi/box64-test/sch-x64/squashfs-root/usr/bin
# libraries Box64 does not wrap come from the ones the AppImage bundles
export BOX64_LD_LIBRARY_PATH="$BOX64_LD_LIBRARY_PATH:/home/pi/box64-test/sch-x64/squashfs-root/usr/lib"
# a native PulseAudio client library for Box64 to wrap, private to this game (not installed system-wide)
export LD_LIBRARY_PATH=/home/pi/box64-test/native-libs/lib
[ -f /home/pi/box64-test/sch-extra-env.sh ] && . /home/pi/box64-test/sch-extra-env.sh
exec $BOX64BIN ./SpelunkyClassicHD >/home/pi/box64-test/run-sch.log 2>&1
