#!/bin/bash
# usage: stt-linux-starts.sh N   starts the Linux build N times; each time walks to the title menu and picks Exit.
cd ~/box64-test; G="XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0"; ms() { echo $(( $(date +%s%N) / 1000000 )); }
printf "#!/bin/sh\nexec /home/pi/box64-test/run-stt-linux.sh\n" > ~/run-game.sh; mkdir -p shots-starts; rm -f shots-starts/*
for n in $(seq 1 $1); do
  sudo systemctl stop kiosk 2>/dev/null; sleep 2; sudo systemctl reset-failed kiosk 2>/dev/null
  rm -f hud/fps run-stt.log; : > ~/kiosk.log; sudo systemctl start kiosk; t0=$(ms); up=""
  for i in $(seq 1 90); do sleep 0.5; systemctl is-active -q kiosk || break; [ -s hud/fps ] && { up=$(( $(ms) - t0 )); break; }; done
  [ -z "$up" ] && { echo "start $n: no frames ($(systemctl is-active kiosk))"; continue; }
  sleep 3; sudo python3 press.py enter wait:3 enter wait:3 enter wait:5 >/dev/null 2>&1; env $G grim shots-starts/L$n-title.png
  if [ "$n" = "$1" ]; then
    sudo python3 press.py enter wait:5 right wait:2 enter wait:8 >/dev/null 2>&1; env $G grim shots-starts/L$n-slot2.png
    echo "start $n: frames after $up ms; second save slot: game $(systemctl is-active -q kiosk && echo "still running, fps $(tail -1 hud/fps)" || echo "ENDED: $(grep -a -o "SIGSEGV[^)]*)" run-stt.log | tail -1)")"
  else
    t1=$(ms); sudo python3 press.py down wait:1 down wait:1 enter >/dev/null 2>&1; gone=""
    for i in $(seq 1 30); do systemctl is-active -q kiosk || { gone=$(( $(ms) - t1 )); break; }; sleep 0.5; done
    echo "start $n: frames after $up ms; Exit from the title menu: ${gone:+gone $gone ms after the key script began (3.7 s of that is key presses)}${gone:-still running after 15 s}"
  fi
done
sudo systemctl stop kiosk 2>/dev/null
