#!/bin/bash
# usage: play.sh LABEL   starts the game on the TV, plays the same scripted keys, samples, then quits with Esc.
cd ~/box64-test; . ./env.sh
L=$1; $BOX64BIN $W/bin/wineserver -k 2>/dev/null
: > ~/kiosk.log; rm -f run.log shots/*.png ahu/Screenshots/*
sudo systemctl reset-failed kiosk 2>/dev/null; sudo systemctl start kiosk
t0=$(date +%s)
for i in $(seq 1 30); do sleep 2; systemctl is-active -q kiosk || { echo "$L: EXITED EARLY at $(( $(date +%s)-t0 ))s"; tail -2 run.log | cut -c1-160; exit 1; }
  n=$(sudo cat /sys/kernel/debug/dri/fec00000.v3d/bo_stats | awk "/allocated bos/{print \$3}"); [ "${n:-0}" -ge 60 ] && break; done
echo "$L: picture up after about $(( $(date +%s)-t0 ))s"
sleep 8
./sample.sh 85 5 > samples-$L.txt 2>&1 &
sudo python3 press.py wait:8 i wait:6 i wait:6 u wait:6 i wait:5 i wait:5 d:3 k d:2 j d:2 k+d:1 d:3 j j d:4 k+d:1.5 a:2 d:5 k j d:6 k+d:1 d:6 wait:3 >/dev/null 2>&1
wait
cut -c1-200 samples-$L.txt | sed -n "3p;8p;13p;17p"
sudo python3 press.py esc wait:8 >/dev/null 2>&1
systemctl is-active -q kiosk && { echo "still up after Esc, stopping"; sudo systemctl stop kiosk; }
rm -rf shots-$L; cp -r shots shots-$L
