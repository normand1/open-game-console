#!/bin/sh
# Runs the game on the Pi with no TV: on a display that exists only in memory, beside
# the menu. Reports the tracker's rates, the graphics driver's buffers and memory, and
# saves a screenshot. Run it on the Pi:
#
#   sh ~/games/motion-tracking/dev/offscreen.sh SECONDS [arguments for the game]
#   sh ~/games/motion-tracking/dev/offscreen.sh 30 --source=$HOME/clip.yuv --hands=1
#   sh ~/games/motion-tracking/dev/offscreen.sh 60 --mode=strings --puppet --source=$HOME/clip.yuv
#
# It runs the command in game.json, as the menu would. The numbers are a guide only:
# the menu is still in memory, and a real screen is driven differently. The console's
# checks (the top-level CLAUDE.md) ask for a run from the menu on the TV.

seconds=${1:?how many seconds to run for}
shift
export XDG_RUNTIME_DIR=/run/user/$(id -u)
game=$(dirname "$(dirname "$(readlink -f "$0")")")
log=/tmp/motion-offscreen.log
shot=/tmp/motion-offscreen.png
cd "$game" || exit 1
command=$(python3 -c "import json; print(json.load(open('game.json'))['command'])")
# Godot's own arguments come before " -- " and the game's after it, which the command
# may or may not already have. Silence is one of Godot's: without it the strings would
# sound on the TV.
case "$command" in
    *" -- "*) command="${command%% -- *} --audio-driver Dummy -- ${command#* -- }" ;;
    *) command="$command --audio-driver Dummy --" ;;
esac

WLR_BACKENDS=headless WLR_LIBINPUT_NO_DEVICES=1 WAYLAND_DISPLAY= GODOT=$HOME/godot/godot \
    cage -d -- sh -c "wlr-randr --output HEADLESS-1 --custom-mode 1920x1080@60
                      $command --print-rates $*" >$log 2>&1 &
cage=$!

sleep $((seconds > 8 ? seconds - 7 : 1))
display=$(ls -t "$XDG_RUNTIME_DIR" | grep -E '^wayland-[0-9]+$' | head -1)
# Matched from the start of the command line, so that the shells whose own command
# lines quote these do not count.
screen=$(pgrep -f "^[^ ]*godot .*--path app" | head -1)
tracker=$(pgrep -f "^[^ ]*python[^ ]* [^ ]*/console-motion( |$)" | head -1)
echo "processor, by thread, over 4 s (100% is one core of four):"
top -H -b -n 2 -d 4 -w 120 | awk '/^top/{n++} n==2' | grep -E "godot|console-mo|python|rpicam|v4l2|cage" | head -8 |
    awk '{printf "   %-10s %5s%%\n", $12, $9}'
echo "memory: screen $(awk '/VmRSS/{print int($2/1024)}' /proc/$screen/status 2>/dev/null) MB," \
     "tracker $(awk '/VmRSS/{print int($2/1024)}' /proc/$tracker/status 2>/dev/null) MB"
echo "driver: $(sudo sh -c 'cat /sys/kernel/debug/dri/*.v3d/bo_stats' | tr -s ' \n' ' ')"
WAYLAND_DISPLAY=$display grim $shot 2>/dev/null && echo "screenshot: $shot"
sleep 3

if kill -0 $cage 2>/dev/null; then
    kill $cage
    echo "still running after $seconds s: stopped"
else
    echo "the game ended by itself"
fi
sleep 2

# "[motion] 25 looks a second, 40 ms each, 1 hands, 25 frames a second, 0 strings,
# 0 notes", twice a second; the first two seconds are left out.
grep -a "motion\] [0-9]" $log | tail -n +5 >/tmp/motion-rates.txt
count=$(wc -l </tmp/motion-rates.txt)
if [ "$count" -gt 0 ]; then
    column() { awk "{print \$$1}" /tmp/motion-rates.txt | sort -n; }
    echo "looks a second: middle $(column 2 | sed -n "$(((count + 1) / 2))p")," \
         "lowest $(column 2 | head -1), highest $(column 2 | tail -1)"
    echo "ms a look: middle $(column 6 | sed -n "$(((count + 1) / 2))p")"
    echo "frames drawn a second: middle $(column 11 | sed -n "$(((count + 1) / 2))p")," \
         "lowest $(column 11 | head -1), highest $(column 11 | tail -1)"
    echo "strings: most $(column 15 | tail -1); notes sounded: $(column 17 | tail -1)"
    echo "hands: $(column 9 | uniq -c | awk '{printf "%s in %d readings  ", $2, $1}')"
fi
grep -a "motion\] [a-z]" $log
grep -aE "SCRIPT ERROR|MESA: error|tracker\] (ERROR|Traceback)" $log | cut -c1-200
left=$(pgrep -f "^[^ ]*python[^ ]* [^ ]*/console-motion( |$)|^rpicam-vid" | wc -l)
[ "$left" -gt 0 ] && echo "left running: $left tracker or camera processes"
echo "log: $log"
