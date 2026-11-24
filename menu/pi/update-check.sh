#!/bin/sh
# Runs before each start of the console (ExecStartPre in console.service, as its user)
# to take back an update whose menu does not start (TASK-16.4). update.py apply leaves
# ~/.config/console/update-pending; the new menu deletes it once it has drawn and taken
# a press. Each start counts one more. Past two, the update is taken back: ~/console and
# ~/games/get-games go back to the copies apply kept, and the menu is told why.
#
# setup-pi.sh copies this out of ~/console, so a broken update cannot break it too.
set -u

state=${CONSOLE_STATE_DIR:-$HOME/.config/console}
pending=$state/update-pending
[ -f "$pending" ] || exit 0
count=$(( $(head -n 1 "$pending" | tr -cd '0-9' | cut -c1-3 || echo 0) + 0 ))
version=$(sed -n 2p "$pending")
count=$((count + 1))
if [ "$count" -le 2 ]; then
    printf '%s\n%s\n' "$count" "$version" >"$pending.part" && mv "$pending.part" "$pending"
    echo "update-check: start $count of the update to $version"
    exit 0
fi

echo "update-check: the update to $version did not start twice; taking it back"
games=${GAMES_DIR:-$HOME/games}
swap_back() {  # swap_back LIVE OLD BAD
    if [ -d "$2" ]; then
        rm -rf "$3"
        mv "$1" "$3" 2>/dev/null || true
        mv "$2" "$1"
    fi
}
swap_back "$HOME/console" "$HOME/console.old" "$HOME/console.bad"
swap_back "$games/get-games" "$games/.get-games.old" "$games/.get-games.bad"
rm -f "$pending"
printf '%s\n' "The update to $version did not start, so it was taken back." >"$state/update-notice"
exit 0
