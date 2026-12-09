#!/bin/sh
# Starts the motion test from the console's menu on the Pi's real screen with extra
# arguments, watches it, leaves it with Esc and puts the menu entry back. This is the
# measurement the console's checks ask for (the top-level CLAUDE.md). It restarts the
# menu and presses keys, so nobody should be playing, and the strings sound on the TV.
# Run it on the Pi:
#
#   sh ontv.sh SECONDS 'extra game arguments'
#   sh ontv.sh 60 '--mode=strings --puppet --source=/home/pi/motion-dev/two.yuv'
#   sh ontv.sh 40 ''                                         the camera, boxes
#
# It finds the game in the menu's own order (~/console/dev/order.py), not by counting.
G=$HOME/games/motion-tracking/game.json
cp $G /tmp/motion-game.json
python3 - "$2" <<'PY'
import json, os, sys
path = os.path.expanduser('~/games/motion-tracking/game.json')
entry = json.load(open(path))
entry['command'] += ' -- --print-rates ' + sys.argv[1]
json.dump(entry, open(path, 'w'), indent=2)
PY
export XDG_RUNTIME_DIR=/run/user/$(id -u)
rm -f "$XDG_RUNTIME_DIR/console-menu-order"   # the new menu writes it as it opens
sudo systemctl restart console
presses=$(python3 $HOME/console/dev/order.py --wait --presses motion-tracking) || { cp /tmp/motion-game.json $G; exit 1; }
sleep 3
# Backspace skips the opening run, and does nothing on the games list after it.
python3 $HOME/console/dev/press.py wait:2.5 backspace wait:1 $presses wait:1 enter
cp /tmp/motion-game.json $G        # the menu has read it; put the real entry back at once
sleep 5
for i in 1 2 3 4 5 6; do
  S=$(pgrep -f "^[^ ]*godot .*--path app" | head -1)
  echo "driver: $(sudo sh -c 'cat /sys/kernel/debug/dri/*.v3d/bo_stats' | tr -s ' \n' ' ') screen ${S:+$(awk '/VmRSS/{print int($2/1024)}' /proc/$S/status) MB} CmaFree $(awk '/CmaFree/{print int($2/1024)}' /proc/meminfo) MB $(vcgencmd measure_temp)"
  sleep $(( ($1 - 12) / 6 ))
done
echo "sound: $(cat /proc/asound/card*/pcm*p/sub*/status 2>/dev/null | grep -c RUNNING) output running"
echo "processor, by thread, over 4 s:"
top -H -b -n 2 -d 4 -w 120 | awk '/^top/{n++} n==2' | grep -E "godot|console-mo|python|rpicam|v4l2|cage" | head -7 | awk '{printf "   %-10s %5s%%\n", $12, $9}'
XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 grim -l 1 /tmp/motion-ontv.png && echo "screenshot: /tmp/motion-ontv.png"
sudo python3 $HOME/console/dev/press.py esc
sleep 4
# "[motion] 15 looks a second, 66 ms each, 2 hands, 60 frames a second, 2 strings,
# 9 notes", twice a second; the first three seconds and the last five are left out.
grep -a "motion\] [0-9]" $HOME/console/console.log | tail -n +7 | head -n -10 >/tmp/motion-rates.txt
count=$(wc -l </tmp/motion-rates.txt)
column() { awk "{print \$$1}" /tmp/motion-rates.txt | sort -n; }
middle() { column $1 | sed -n "$(((count + 1) / 2))p"; }
echo "frames drawn a second: middle $(middle 11), lowest $(column 11 | head -1), highest $(column 11 | tail -1)"
echo "looks a second: middle $(middle 2), lowest $(column 2 | head -1), highest $(column 2 | tail -1); $(middle 6) ms a look"
echo "hands: $(column 9 | uniq -c | awk '{printf "%s in %d readings  ", $2, $1}')"
echo "strings: most $(column 15 | tail -1); notes sounded: $(column 17 | tail -1)"
grep -a "motion\] [a-z]\|console " $HOME/console/console.log | cut -c1-150
grep -aE "SCRIPT ERROR|MESA: error|ALSA|tracker\] (ERROR|Traceback)" $HOME/console/console.log | sort | uniq -c | head -6 | cut -c1-200
echo "left: $(pgrep -f '^[^ ]*python[^ ]* [^ ]*/console-motion( |$)|^rpicam-vid' | wc -l) tracker or camera; entry restored: $(cmp -s $G /tmp/motion-game.json && echo yes || echo NO)"
