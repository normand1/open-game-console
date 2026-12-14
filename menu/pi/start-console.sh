#!/bin/sh
# Opens the game menu on this screen. console.service runs it at boot; you can also run
# it yourself from a terminal on the TV.
#
# To show a name other than "open game console" in the logo animation:
#   export CONSOLE_NAME="my console"

here=$(dirname "$(readlink -f "$0")")

# cage puts one full-screen app on the TV with no desktop. -d stops apps drawing their
# own title bar (which left a black strip under the menu); -s keeps Ctrl+Alt+F2 working.
# The log of the last session starts with which build of the console wrote it.
echo "open game console $(cat "$here/VERSION" 2>/dev/null || echo "of an unknown version")" >"$here/console.log"
failed=${XDG_RUNTIME_DIR:-/tmp}/console-failed
rm -f "$failed"
started=$(date +%s)
# A console whose graphics driver draws for X11 programs alone has "x11" in
# /etc/console/display (setup-pi.sh writes it when told to: an Orange Pi 4 Pro's driver,
# from the chip's maker, is such a one, and under cage every program that draws with it
# crashes). There an X server with no desktop takes cage's place, on this terminal's
# own screen: -s 0 and -dpms keep it from blanking the TV, -nocursor leaves no arrow.
display=$(cat "${CONSOLE_DISPLAY_FILE:-/etc/console/display}" 2>/dev/null || true)
if [ "$display" = x11 ]; then
    xinit "$here/x11-session.sh" -- "${CONSOLE_X_DISPLAY:-:0}" "vt${XDG_VTNR:-1}" \
        -keeptty -quiet -nocursor -nolisten tcp -s 0 -dpms >>"$here/console.log" 2>&1
else
    cage -d -s -- python3 "$here/session.py" >>"$here/console.log" 2>&1
fi
status=$?
lasted=$(( $(date +%s) - started ))
# session.py leaves this when it fails on purpose (a menu that would not start), in
# case cage does not pass its exit code on (xinit never does). The service then starts the console again.
[ -f "$failed" ] && status=1

# Only reached from "Exit to terminal", or if something went wrong.
if [ -t 1 ]; then
    printf '\033[?25h\033[2J\033[H'
    echo "Game menu closed. To open it again:  ~/console/start-console.sh"
    echo "Log from the last session:           $here/console.log"
    # A menu that fails as it starts is started again, and fails again, for as long as
    # the console is on. The end of its log then, held on the TV long enough to read or
    # to photograph: a console with no network and no keyboard has no other way to say
    # why. (Its first owner's did this on 5 Dec 2026, with the two lines above for two
    # seconds at a time.)
    if [ "$status" != 0 ] && [ "$lasted" -lt 60 ]; then
        echo
        echo "It failed $lasted s after starting, and starts again in a moment. The end of its log:"
        echo
        tail -n 24 "$here/console.log" | cut -c 1-200
        sleep 15
    fi
fi
exit "$status"
