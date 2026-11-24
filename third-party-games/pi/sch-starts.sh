#!/bin/bash
# usage: sch-starts.sh N [launcher]   starts Spelunky Classic HD N times; says how each start went
cd ~/box64-test; L=${2:-run-sch-x64.sh}; ms() { echo $(( $(date +%s%N)/1000000 )); }
printf "#!/bin/sh\nexec /home/pi/box64-test/$L\n" > ~/run-game.sh
for n in $(seq 1 $1); do
  sudo systemctl stop kiosk 2>/dev/null; sleep 2; sudo systemctl reset-failed kiosk 2>/dev/null
  rm -f hud/fps run-sch.log; sudo systemctl start kiosk; t0=$(ms); up=""
  for i in $(seq 1 60); do sleep 0.5; systemctl is-active -q kiosk || break; [ -s hud/fps ] && { up=$(( $(ms)-t0 )); break; }; done
  [ -z "$up" ] && { echo "start $n: no frames ($(systemctl is-active kiosk)) $(grep -a -o "SIG[A-Z]* @[^(]*([^)]*)" run-sch.log | tail -1)"; continue; }
  sleep 14
  echo "start $n: frames after $up ms; 14 s later: $(systemctl is-active -q kiosk && echo "running, fps avg $(tail -16 hud/fps | awk "{s+=\$1;n++} END{printf \"%.1f\", s/n}")" || echo ENDED), avail $(awk "/MemAvailable/{print int(\$2/1024)}" /proc/meminfo) MB"
done
sudo systemctl stop kiosk 2>/dev/null
