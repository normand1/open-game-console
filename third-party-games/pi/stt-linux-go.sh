#!/bin/bash
# Starts the Linux build on the TV and walks to the save screen; leaves it running.
cd ~/box64-test; G="XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0"
sudo systemctl stop kiosk 2>/dev/null; sleep 2; sudo systemctl reset-failed kiosk 2>/dev/null
printf "#!/bin/sh\nexec /home/pi/box64-test/run-stt-linux.sh\n" > ~/run-game.sh
rm -rf shots; mkdir -p shots; rm -f hud/fps run-stt.log; : > ~/kiosk.log; sudo systemctl start kiosk; t0=$(date +%s)
for i in $(seq 1 45); do sleep 1; systemctl is-active -q kiosk || { echo "ended after $(( $(date +%s)-t0 )) s"; exit 1; }; [ -s hud/fps ] && { echo "first frames after $(( $(date +%s)-t0 )) s"; break; }; done
sleep 4; sudo python3 press.py enter wait:3 enter wait:3 enter wait:6 >/dev/null 2>&1; env $G grim shots/g1-title.png
sudo python3 press.py enter wait:6 >/dev/null 2>&1; env $G grim shots/g2-saves.png
echo "kiosk: $(systemctl is-active kiosk)"
