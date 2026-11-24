#!/bin/sh
# Sonic Time Twisted, Linux build (32-bit x86), on the TV: Box64 in its 32-bit mode (Box32), X through Xwayland.
wlr-randr --output HDMI-A-1 --mode 1920x1080 >/home/pi/randr.log 2>&1
BOX64_WHICH=new . /home/pi/box64-test/env.sh
cd /home/pi/box64-test/stt-linux
export BOX64_LD_LIBRARY_PATH="$PWD/lib:/home/pi/box64-test/box64-0.4.4/x86lib"
[ -f /home/pi/box64-test/stt-extra-env.sh ] && . /home/pi/box64-test/stt-extra-env.sh
exec $BOX64BIN ./SonicTimeTwisted >/home/pi/box64-test/run-stt.log 2>&1
