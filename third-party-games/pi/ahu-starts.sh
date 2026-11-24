#!/bin/bash
# usage: ahu-starts.sh N   starts All Hell Unleashed N times on the TV, cleanly, and says how each start went.
cd ~/box64-test; . ./env.sh; G="XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0"
ms() { echo $(( $(date +%s%N) / 1000000 )); }
clean() { sudo systemctl stop kiosk 2>/dev/null; $BOX64BIN $W/bin/wineserver -k 2>/dev/null; sleep 2; for p in $(pgrep -f "[w]ine-10.0-amd64"); do kill -9 $p 2>/dev/null; done; sudo systemctl reset-failed kiosk 2>/dev/null; sleep 1; }
mkdir -p shots-starts; rm -f shots-starts/*
printf "#!/bin/sh\nexec /home/pi/box64-test/run-ahu.sh\n" > ~/run-game.sh; chmod +x ~/run-game.sh
for n in $(seq 1 $1); do
  clean; : > ~/kiosk.log; rm -f run.log; sudo systemctl start kiosk; t0=$(ms); up=""
  for i in $(seq 1 60); do sleep 1; systemctl is-active -q kiosk || break
    b=$(sudo cat /sys/kernel/debug/dri/fec00000.v3d/bo_stats | awk "/allocated bos/{print \$3}"); [ "${b:-0}" -ge 60 ] && { up=$(( $(ms) - t0 )); break; }; done
  if [ -z "$up" ]; then
    if systemctl is-active -q kiosk; then echo "start $n: HUNG, no picture after 60 s"; else echo "start $n: DIED after $(( $(ms) - t0 )) ms: $(grep -v -E "fixme:(ntdll|nls)" run.log | tail -1 | cut -c1-110)"; fi; continue; fi
  sleep 12; env $G grim shots-starts/a$n.png
  cpu=$(top -b -n 1 | awk "NR>7 && /All/ {print \$9; exit}")
  sudo python3 press.py i wait:5 >/dev/null 2>&1; env $G grim shots-starts/a$n-menu.png
  t1=$(ms); sudo python3 press.py esc >/dev/null 2>&1; gone=""
  for i in $(seq 1 45); do systemctl is-active -q kiosk || { gone=$(( $(ms) - t1 )); break; }; sleep 1; done
  echo "start $n: picture after $up ms, game cpu ${cpu}%, after Esc: ${gone:+gone in $gone ms}${gone:-still there after 45 s}"
done
clean
