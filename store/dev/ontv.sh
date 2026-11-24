#!/bin/sh
# Starts Get Games from the console's menu on the Pi's own TV, the way a player does,
# presses its keys, and goes back to the menu. Run it on the Pi:
#
#   ssh pi@wizardbox.local 'sh ~/store-dev/ontv.sh'      (after: scp dev/ontv.sh there)
#
# It restarts the menu first, so the menu sees the entry, and it TAKES THE TV from
# whatever is on it. It uses the real butler and ~/store, and signs nothing in: what it
# checks is the start from the menu, the hand-over of the phones' address, the TV
# screen's keys, and the way back. Screenshots go in /tmp/store-ontv.

export XDG_RUNTIME_DIR=/run/user/$(id -u)
out=/tmp/store-ontv
rm -rf "$out"; mkdir -p "$out"
base=http://127.0.0.1:8080
press="sudo python3 $HOME/console/dev/press.py"
shot() { WAYLAND_DISPLAY=wayland-0 grim "$out/$1.png" 2>/dev/null && echo "screenshot: $out/$1.png"; }
now() { date +%s.%N; }
since() { python3 -c "import sys; print('%.1f s' % ($(now) - $1))"; }
page() { curl -s -m 2 "$base/" 2>/dev/null; }
is_remote() { page | grep -q 'name="console-remote"'; }
is_store() { curl -s -m 2 "$base/api/state" 2>/dev/null | grep -q '"games"'; }

sudo systemctl restart console
for _ in $(seq 120); do is_remote && break; sleep 0.5; done
is_remote || { echo "the menu's remote never answered"; exit 1; }
$press backspace wait:1.5       # past the opening run (on the games list it does nothing)
shot 0-menu
echo "the menu's order: $(python3 "$HOME/console/dev/order.py" | tr '\n' ' ')"
presses=$(python3 "$HOME/console/dev/order.py" --presses get-games) || exit 1

$press wait:0.1 $presses
began=$(now)
$press enter                    # Get Games is last: after every game
for _ in $(seq 200); do is_store && break; sleep 0.1; done
is_store || { echo "the store never answered"; tail -5 "$HOME/console/console.log"; exit 1; }
echo "store answering phones $(since "$began") after Enter"
page | grep -q 'name="console-remote"' && echo "WRONG: its page would be taken for the remote" \
    || echo "its page is not the remote's: a phone on the remote opens it"
for _ in $(seq 100); do pgrep -f "godot .*get-games/screen" >/dev/null && break; sleep 0.1; done
sleep 5
shot 1-store
curl -s -m 3 "$base/api/state" | python3 -c "
import json, sys
s = json.load(sys.stdin)
print('ready', s['ready'], '| account', s['account'], '| sign-in by', s['signin'], '| address', s['address'], '| notice', repr(s['notice']))
for g in s['games']: print('  ', g['id'], g['state'], '| cover', g['cover'], '|', g['error'])"

$press down wait:0.6
shot 2-second-chosen
$press up wait:0.3 enter wait:0.8      # Install with nobody signed in
shot 3-install-refused

screen=$(pgrep -f "^[^ ]*godot .*get-games/screen" | head -1)
store=$(pgrep -f "^python3 backend/main.py" | head -1)
butler=$(pgrep -f "butler daemon" | head -1)
rss() { awk '/VmRSS/{print int($2/1024)}' "/proc/$1/status" 2>/dev/null; }
echo "memory: screen $(rss "$screen") MB, store $(rss "$store") MB, butler $(rss "$butler") MB; free: $(free -m | awk 'NR==2{print $7}') MB available"
echo "driver: $(sudo cat /sys/kernel/debug/dri/fec00000.v3d/bo_stats | tr -s ' \n' ' ')"
echo "processor over 3 s: $(top -b -n 2 -d 3 -w 120 | awk '/^top/{n++} n==2' | grep -E "godot|python|butler" | awk '{printf "%s %s%%  ", $12, $9}')"

began=$(now)
$press esc
for _ in $(seq 200); do is_remote && break; sleep 0.1; done
is_remote && echo "menu's remote back $(since "$began") after Esc" || echo "the menu never came back"
sleep 2
shot 4-menu-again
pgrep -af "butler daemon|backend/main.py|get-games/screen" | cut -c1-70
echo "(nothing of the store's above = it closed cleanly)"
grep -a -E "starting Get Games|Get Games ended|store " "$HOME/console/console.log" | tail -8
echo "console=$(systemctl is-active console) kiosk=$(systemctl is-active kiosk)"
