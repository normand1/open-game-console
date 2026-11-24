#!/bin/sh
# Shows on the Pi's green light whether the camera is sending pictures, for trying a
# cable or pressing on a connector with no screen to look at. Run it on the Pi:
#
#   sh camera_watch.sh [MINUTES]      ten minutes if not said
#
# Solid green: pictures are arriving. Flashing: none. It keeps trying the camera the
# whole time and prints when pictures start and stop. At the end the light goes back
# to what it showed before (SD card activity).

minutes=${1:-10}
led=/sys/class/leds/ACT
[ -d $led ] || led=/sys/class/leds/led0
was=$(sed 's/.*\[\(.*\)\].*/\1/' $led/trigger)

light() { echo "$1" | sudo tee $led/brightness >/dev/null; }
# How many times the Pi's camera receiver has signalled a frame, on all four cores.
frames() { awk '/unicam/ {print $2 + $3 + $4 + $5}' /proc/interrupts; }

echo none | sudo tee $led/trigger >/dev/null
# rpicam-vid starts the camera again by itself each time it gets no picture.
rpicam-vid --nopreview --timeout 0 --codec yuv420 --width 640 --height 480 --output /dev/null >/dev/null 2>&1 &
camera=$!
trap 'kill $camera 2>/dev/null; echo "$was" | sudo tee $led/trigger >/dev/null' EXIT
trap 'exit 1' INT TERM  # stopped from outside: leave through the line above

end=$(($(date +%s) + minutes * 60))
last=$(frames)
arriving=no
lit=0
echo "$(date +%T) watching the camera for $minutes minutes"
while [ "$(date +%s)" -lt "$end" ]; do
    sleep 0.25
    now=$(frames)
    if [ "$now" != "$last" ]; then
        [ $arriving = no ] && echo "$(date +%T) pictures arriving"
        arriving=yes
        light 1
    else
        [ $arriving = yes ] && echo "$(date +%T) pictures stopped"
        arriving=no
        lit=$((1 - lit))
        light $lit
    fi
    last=$now
done
echo "$(date +%T) done"
