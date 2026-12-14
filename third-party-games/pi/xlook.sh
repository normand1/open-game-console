#!/bin/sh
# xlook.sh SECONDS LABEL: on a console whose screen is an X server's (an Orange Pi 4
# Pro), counts the pictures put on the screen for SECONDS (xframes.py), and says what
# the busiest programs took of a core over the same time, the memory left and the heat.
# Then it saves a screenshot as ~/bench/shots/LABEL.png: after the count, since taking
# one costs the game a frame.
export DISPLAY="${DISPLAY:-:0}"
here=$(cd "$(dirname "$0")" && pwd)
seconds=$1
shift
label=$*
name=$(printf '%s' "$label" | tr -c 'A-Za-z0-9._-' '-')
mkdir -p "$HOME/bench/shots"
top -b -d "$seconds" -n 2 -w 200 >"/tmp/xlook-top.$$" 2>/dev/null &
python3 "$here/xframes.py" "$seconds" "$label"
wait
# top's second listing is over the time between its two.
awk '/^top - /{n++} n==2 && /^ *[0-9]+ /{print}' "/tmp/xlook-top.$$" | head -3 |
	awk '{printf "  %s%% of a core: %s\n", $9, $12}'
rm -f "/tmp/xlook-top.$$"
heat=0
for zone in /sys/class/thermal/thermal_zone*/temp; do
	[ -r "$zone" ] || continue
	now=$(cat "$zone")
	[ "$now" -gt "$heat" ] && heat=$now
done
echo "  memory left: $(free -m | awk 'NR==2{print $7}') MB; hottest: $((heat / 1000)) C"
xfce4-screenshooter -f -s "$HOME/bench/shots/$name.png" 2>/dev/null ||
	xwd -root -silent >"$HOME/bench/shots/$name.xwd" 2>/dev/null
