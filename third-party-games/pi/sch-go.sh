#!/bin/bash
# usage: sch-go.sh [launcher]   starts Spelunky Classic HD on the TV with frame-rate logging; leaves it running
cd ~/box64-test; G="XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0"; L=${1:-run-sch-x64.sh}
[ -f ~/run-game.sh.before-box64 ] || cp ~/run-game.sh ~/run-game.sh.before-box64
sudo systemctl stop kiosk 2>/dev/null; sleep 2; sudo systemctl reset-failed kiosk 2>/dev/null
printf "#!/bin/sh\nexec /home/pi/box64-test/$L\n" > ~/run-game.sh
mkdir -p hud shots; rm -f hud/fps run-sch.log shots/*; : > ~/kiosk.log
printf "export GALLIUM_HUD=fps\nexport GALLIUM_HUD_DUMP_DIR=/home/pi/box64-test/hud\n$EXTRA\n" > sch-extra-env.sh
sudo systemctl start kiosk; t0=$(date +%s%N)
for i in $(seq 1 90); do sleep 0.5; systemctl is-active -q kiosk || { echo "ended after $(( ($(date +%s%N)-t0)/1000000 )) ms"; grep -a -v -E "Joystick|mapping|^GL_|^GLX_" run-sch.log | tail -6 | cut -c1-200; exit 1; }; [ -s hud/fps ] && { echo "first frames after $(( ($(date +%s%N)-t0)/1000000 )) ms"; break; }; done
sleep 8; env $G grim shots/a0.png; echo "kiosk: $(systemctl is-active kiosk); fps: $(tail -4 hud/fps | tr "\n" " ")"
