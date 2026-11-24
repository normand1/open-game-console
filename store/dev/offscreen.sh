#!/bin/sh
# Runs Get Games on the Pi with no TV: on a display that exists only in memory, beside
# the menu, on port 18080. It uses the stand-in daemon (demo.py) and saves a screenshot
# of the TV screen at each step, with what the screen and the store cost. It starts the
# store three times on the same folders:
#
#   1. with an older list: signs in and installs both games
#   2. with the list that ships: both offer an update, and Sonic is updated
#   3. with more room asked for than the card has: Spelunky's update is refused
#
# Run it on the Pi from a copy of the whole store folder:
#
#   rsync -a --exclude .godot store/ pi@wizardbox.local:/tmp/store-tree/
#   ssh pi@wizardbox.local 'sh /tmp/store-tree/dev/offscreen.sh'
#
# The numbers are a guide: the menu is still in memory, and a real screen is driven
# differently. The console's checks (CLAUDE.md) ask for a run from the menu on the TV.

here=$(cd "$(dirname "$0")/.." && pwd)
export XDG_RUNTIME_DIR=/run/user/$(id -u)
port=18080
out=${OUT:-/tmp/store-offscreen}
# On the card, not in /tmp: /tmp is held in memory on the Pi, with less room than an
# install must leave free.
keep=/var/tmp/store-offscreen-files
rm -rf "$out" "$keep"
mkdir -p "$out"
base=http://127.0.0.1:$port

post() { curl -s -m 60 -H 'Content-Type: application/json' -d "$2" "$base$1"; echo; }
state_of() { curl -s -m 5 "$base/api/state" | python3 -c "import json,sys; g=[x for x in json.load(sys.stdin)['games'] if x['id']=='$1'][0]; print(g['state'], g['step'], g['progress'], g['update'], g['error'])"; }
wait_for() { # game, state
    for _ in $(seq 150); do
        case "$(state_of "$1")" in "$2 "*) return 0 ;; esac
        sleep 0.2
    done
    echo "$1 never became $2: $(state_of "$1")"; return 1
}
shot() {
    display=$(ls -t "$XDG_RUNTIME_DIR" | grep -E '^wayland-[0-9]+$' | head -1)
    WAYLAND_DISPLAY=$display grim "$out/$1.png" 2>/dev/null && echo "screenshot: $out/$1.png"
}
start() { # demo.py's options
    echo "--- the store, $*"
    WLR_BACKENDS=headless WLR_LIBINPUT_NO_DEVICES=1 WAYLAND_DISPLAY= GODOT=$HOME/godot/godot \
        cage -d -- sh -c "wlr-randr --output HEADLESS-1 --custom-mode 1920x1080@60
                          exec python3 $here/dev/demo.py --port $port --screen --keep $keep $*" >>"$out/run.log" 2>&1 &
    cage=$!
    for _ in $(seq 100); do curl -s -m 1 "$base/api/state" >/dev/null && break; sleep 0.2; done
    sleep 7   # Godot's start, and the covers
}
leave() {
    echo "leave: $(post /api/leave '{}')"
    for _ in $(seq 40); do kill -0 $cage 2>/dev/null || break; sleep 0.25; done
    if kill -0 $cage 2>/dev/null; then kill $cage; echo "still running after Back: stopped"; else echo "closed by itself after Back"; fi
}

start --older
shot 1-list
echo "sign in: $(post /api/signin '{"key":"demo"}')"
echo "install: $(post /api/install '{"id":"spelunky-classic-hd"}')"
sleep 2.5
shot 2-downloading
echo "   $(state_of spelunky-classic-hd)"
wait_for spelunky-classic-hd installed
post /api/install '{"id":"sonic-time-twisted"}' >/dev/null
wait_for sonic-time-twisted installed
sleep 1
shot 3-installed

screen=$(pgrep -f "^[^ ]*godot .*--path $here/pi/screen" | head -1)
store=$(pgrep -f "^[^ ]*python3 $here/pi/backend/main.py" | head -1)
echo "processor over 4 s, by thread (100% is one core of four):"
top -H -b -n 2 -d 4 -w 120 | awk '/^top/{n++} n==2' | grep -E "godot|python|cage" | head -6 |
    awk '{printf "   %-10s %5s%%\n", $12, $9}'
echo "memory: screen $(awk '/VmRSS/{print int($2/1024)}' /proc/$screen/status 2>/dev/null) MB," \
     "store $(awk '/VmRSS/{print int($2/1024)}' /proc/$store/status 2>/dev/null) MB"
echo "driver: $(sudo cat /sys/kernel/debug/dri/fec00000.v3d/bo_stats | tr -s ' \n' ' ')"
leave

start
shot 4-update
echo "   spelunky: $(state_of spelunky-classic-hd)"
echo "   sonic: $(state_of sonic-time-twisted)"
echo "update: $(post /api/update '{"id":"sonic-time-twisted"}')"
sleep 2.5
shot 5-updating
echo "   $(state_of sonic-time-twisted)"
wait_for sonic-time-twisted installed
sleep 1
shot 6-updated
echo "   $(state_of sonic-time-twisted)"
leave

start --keep-free 100000000000000
echo "update: $(post /api/update '{"id":"spelunky-classic-hd"}')"
sleep 1
shot 7-no-room
leave

echo "--- the menu entries it wrote"
for entry in "$keep"/games/itch-*; do
    echo "$entry:"; ls "$entry" | tr '\n' ' '; echo; sed 's/^/    /' "$entry/run.sh"
done
echo "--- the store's log"
grep -a -E "installed upload|updated from|took off|not enough room" "$keep/store/logs/store.log" | cut -c1-220
grep -a -E "SCRIPT ERROR|ERROR:|Parse Error" "$out/run.log" | head -12
