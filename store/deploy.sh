#!/bin/sh
# Puts the store on the Pi as "Get Games" in the console's menu. Run from the Mac:
#
#   ./deploy.sh                      to pi@wizardbox.local
#   PI=pi@otherbox.local ./deploy.sh
#
# It copies pi/ and the index of tested games to ~/games/get-games, fetches butler
# (itch.io's installer) into ~/store/butler if it is not there, and notes in
# ~/store/runtimes what this console can run. Nothing in ~/store is ever deleted: the
# sign-in and the installed games live there. The menu lists a new entry the next time
# it opens: after a game, or `sudo systemctl restart console`.

set -eu
PI=${PI:-pi@wizardbox.local}
cd "$(dirname "$0")"

rsync -a --delete --exclude .godot --exclude __pycache__ pi/ index "$PI:games/get-games/"
ssh "$PI" 'sh ~/games/get-games/get-butler.sh && sh ~/games/get-games/setup-runtimes.sh'
echo "Get Games is on $PI."
