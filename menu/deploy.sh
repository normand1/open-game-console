#!/bin/sh
# Copies the console software to the Pi and applies its boot setup. Run from the Mac:
#
#   ./deploy.sh                      to pi@wizardbox.local
#   PI=pi@otherbox.local ./deploy.sh
#
# Game folders in games/, if you keep any there (the repo has none: games/ is in
# .gitignore), are added to the Pi's ~/games; nothing there is ever deleted.

set -eu
PI=${PI:-pi@wizardbox.local}
cd "$(dirname "$0")"

rsync -a --delete --exclude console.log --exclude .godot --exclude __pycache__ pi/ "$PI:console/"
if [ -d games ]; then
    rsync -a games/ "$PI:games/"
fi
ssh "$PI" 'sh ~/console/setup-pi.sh'
