#!/bin/bash
# usage: stt-intro.sh LABEL   starts whatever ~/run-game.sh points at, steps through the intro to the title, reports Mesa HUD fps per screen
cd ~/box64-test; . ./env.sh; G="XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0"; L=$1
sudo systemctl stop kiosk 2>/dev/null; $BOX64BIN $W/bin/wineserver -k 2>/dev/null; sleep 2
rm -rf shots; mkdir -p shots; rm -f hud/fps run-stt.log; : > ~/kiosk.log
sudo systemctl reset-failed kiosk 2>/dev/null; sudo systemctl start kiosk; t0=$(date +%s)
for i in $(seq 1 60); do sleep 1; systemctl is-active -q kiosk || { echo "$L: game ended after $(( $(date +%s)-t0 )) s"; grep -v -E "fixme:|stop_polling" run-stt.log | tail -3 | cut -c1-200; exit 1; }; [ -s hud/fps ] && break; done
echo "$L: first frames after $(( $(date +%s)-t0 )) s"
phase() { n0=$(wc -l < hud/fps); sleep "$2"; env $G grim shots/$1.png; tail -n +$((n0+3)) hud/fps | awk -v p="$1" "{s+=\$1; n++; if(min==\"\"||\$1<min)min=\$1; if(\$1>max)max=\$1} END{if(n) printf \"  %-10s avg %.1f  min %.1f  max %.1f fps (%d samples)\n\", p, s/n, min, max, n}"; }
phase warning 10
sudo python3 press.py enter >/dev/null 2>&1; phase logo 5
sudo python3 press.py enter >/dev/null 2>&1; phase credits 8
sudo python3 press.py enter >/dev/null 2>&1; phase title 10
~/box64-test/threads.sh "[S]onicTimeTwisted.exe" 4
echo "avail=$(awk "/MemAvailable/{print int(\$2/1024)}" /proc/meminfo)MB swap=$(awk "NR==2{print int(\$4/1024)}" /proc/swaps)MB $(vcgencmd measure_temp) $(sudo cat /sys/kernel/debug/dri/fec00000.v3d/bo_stats | tr -s " \n" " ")"
