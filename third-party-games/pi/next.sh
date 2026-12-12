#!/bin/sh
# next.sh ID: starts the game ~/games/ID on the TV the way Get Games' Play does. It names
# the game in console-play-next.json and ends the game running now, so the console
# starts the named one with no menu between. A game must be running: start the first
# from the menu.
export XDG_RUNTIME_DIR=/run/user/$(id -u)
[ -f "$HOME/games/$1/game.json" ] || { echo "no game $1"; exit 1; }
session=$(pgrep -f "^python3 $HOME/console/session.py" | head -1)
[ -n "$session" ] || { echo "the console is not running"; exit 1; }
game=""
for child in $(pgrep -P "$session"); do
    case "$(ps -o args= -p "$child")" in
        *portal/receiver.py*|*/console/launcher*) continue ;;  # the portal's receiver, the menu
    esac
    [ "$(ps -o pgid= -p "$child" | tr -d ' ')" = "$child" ] && game=$child
done
[ -n "$game" ] || { echo "no game is running: start one from the menu"; exit 1; }
printf '{"id": "%s"}\n' "$1" > "$XDG_RUNTIME_DIR/console-play-next.json"
kill -TERM "-$game"
for _ in $(seq 30); do kill -0 "$game" 2>/dev/null || break; sleep 0.2; done
kill -0 "$game" 2>/dev/null && kill -KILL "-$game"
echo "asked for $1; ended $(ps -o args= -p "$game" 2>/dev/null | cut -c1-60) (group $game)"
