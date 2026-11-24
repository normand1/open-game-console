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
cage -d -s -- python3 "$here/session.py" >>"$here/console.log" 2>&1
status=$?
# session.py leaves this when it fails on purpose (a menu that would not start), in
# case cage does not pass its exit code on. The service then starts the console again.
[ -f "$failed" ] && status=1

# Only reached from "Exit to terminal", or if something went wrong.
if [ -t 1 ]; then
    printf '\033[?25h\033[2J\033[H'
    echo "Game menu closed. To open it again:  ~/console/start-console.sh"
    echo "Log from the last session:           $here/console.log"
fi
exit "$status"
