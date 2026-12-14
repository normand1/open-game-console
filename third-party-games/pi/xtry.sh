#!/bin/sh
# xtry.sh ID WAIT SECONDS LABEL [NAME=VALUE ...]: on a console whose screen is an X
# server's, starts the game ~/games/ID as the console does, with more in its
# environment for this start, waits WAIT seconds for it to come up, and measures it for
# SECONDS (xlook.sh). For trying what makes a game draw with the graphics driver.
#
#   sh xtry.sh portmaster-abuse 12 15 abuse-egl SDL_OPENGL_ES_DRIVER=1
#
# The game's run.sh is kept as run.sh.orig the first time and written from it each time,
# so a start with no NAME=VALUE is the game as it was installed: mv run.sh.orig back to
# run.sh when done, or the next trial's script is what the console starts. With a game on the
# screen it is started as Get Games' Play starts one (next.sh); from the menu, by the
# presses that lead to it from where the menu opens.
here=$(cd "$(dirname "$0")" && pwd)
export XDG_RUNTIME_DIR="/run/user/$(id -u)"
id=$1
wait=$2
seconds=$3
label=$4
shift 4
run=$HOME/games/$id/run.sh
[ -f "$run" ] || { echo "no game $id"; exit 1; }
[ -f "$run.orig" ] || cp "$run" "$run.orig"
extra=""
for pair in "$@"; do extra="${extra}export $pair
"; done
awk -v extra="$extra" '/^mkdir -p / && !done { printf "%s", extra; done = 1 } { print }' "$run.orig" >"$run"
if ! sh "$here/next.sh" "$id" 2>/dev/null | grep -q "^asked for"; then
	presses=$(python3 "$HOME/console/dev/order.py" --presses "$id") || exit 1
	# Backspace wakes a menu that is resting, and does nothing on the games' row.
	python3 "$HOME/console/dev/press.py" backspace wait:1.5 $presses enter >/dev/null
fi
sleep "$wait"
sh "$here/xlook.sh" "$seconds" "$label"
log=$(sed -n 's/^exec .* >\(.*\) 2>&1$/\1/p' "$run" | tail -n 1)
[ -z "$log" ] || grep -a -i -m 4 -E "renderer|version string|vendor string|GL_RENDERER|OpenGL ES|llvmpipe|PowerVR" "$log" | cut -c1-150 | sed 's/^/  log: /'
pgrep -f "$HOME/console/launcher" >/dev/null && echo "  THE MENU IS UP: the game is not running"
exit 0
