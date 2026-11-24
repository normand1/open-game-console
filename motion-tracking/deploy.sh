#!/bin/sh
# Puts the motion tracking test on the Pi as a game in the console's menu, and sets up
# the Python it needs there. Run from the Mac:
#
#   ./deploy.sh                      to pi@wizardbox.local
#   PI=pi@otherbox.local ./deploy.sh
#
# The menu lists it the next time it opens: after a game, or `sudo systemctl restart console`.

set -eu
PI=${PI:-pi@wizardbox.local}
cd "$(dirname "$0")"

rsync -a --delete --exclude venv --exclude dev --exclude .godot --exclude __pycache__ \
    pi/ "$PI:games/motion-tracking/"
rsync -a --delete dev/ "$PI:games/motion-tracking/dev/"
ssh "$PI" 'sh ~/games/motion-tracking/setup.sh'
