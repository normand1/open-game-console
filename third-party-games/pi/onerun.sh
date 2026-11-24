#!/bin/bash
# One clean start on the TV: time to picture, fullscreen (F11), Start, then Esc and time the exit.
cd ~/box64-test; . ./env.sh; G="XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0"; ms() { echo $(( $(date +%s%N) / 1000000 )); }
T=${1:-s6}
sudo systemctl stop kiosk 2>/dev/null; $BOX64BIN $W/bin/wineserver -k 2>/dev/null; sleep 3; pkill -f "[w]ine-10.0-amd64-wow64" 2>/dev/null; sleep 1; rm -f shots-starts/$T*
: > ~/kiosk.log; rm -f run.log; sudo systemctl reset-failed kiosk 2>/dev/null; sudo systemctl start kiosk; t0=$(ms); ok=""
for i in $(seq 1 60); do sleep 1; systemctl is-active -q kiosk || { echo "died after $(( $(ms) - t0 )) ms"; break; }; b=$(sudo cat /sys/kernel/debug/dri/fec00000.v3d/bo_stats | awk "/allocated bos/{print \$3}"); [ "${b:-0}" -ge 60 ] && { echo "picture after $(( $(ms) - t0 )) ms"; ok=1; break; }; done
if [ -n "$ok" ]; then
  sleep 12; env $G grim shots-starts/$T.png; sudo python3 press.py f11 wait:8 >/dev/null 2>&1; env $G grim shots-starts/$T-f11.png
  sudo python3 press.py i wait:6 >/dev/null 2>&1; env $G grim shots-starts/$T-f11-menu.png
  sudo python3 press.py esc >/dev/null 2>&1; t1=$(ms)
  for i in $(seq 1 120); do systemctl is-active -q kiosk || { echo "kiosk ended $(( $(ms) - t1 )) ms after Esc"; break; }; [ $i = 8 ] && { echo "8 s after Esc: $(pgrep -f "[F]ista" | wc -l) game process, $(pgrep -f "[w]ine-10.0" | wc -l) wine processes"; env $G grim shots-starts/$T-afteresc.png; }; sleep 1; done
else echo "no picture within 60 s"; grep -v -E "fixme:(ntdll|nls)" run.log | tail -2 | cut -c1-160; sudo systemctl stop kiosk; fi
echo "kiosk: $(systemctl is-active kiosk)"; ls shots-starts | tr "\n" " "
