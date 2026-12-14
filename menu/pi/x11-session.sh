#!/bin/sh
# What an X server started by start-console.sh runs, on a console whose graphics driver
# draws for X11 programs alone: a window manager that gives each window the whole
# screen with no title bar, as cage does under Wayland, then the session. The server
# is stopped when the session ends, and the window manager with it.
#
# Without the window manager a game is the size it asked for, in a corner of the
# screen: nothing else acts on a program's wish to be full-screen.

here=$(dirname "$(readlink -f "$0")")

if command -v matchbox-window-manager >/dev/null 2>&1; then
    matchbox-window-manager -use_titlebar no -use_cursor no &
else
    echo "x11-session.sh: no matchbox-window-manager, so a game may not fill the screen"
fi
exec python3 "$here/session.py"
