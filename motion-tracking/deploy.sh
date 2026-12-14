#!/bin/sh
# Puts the motion tracking test on the Pi as a game in the console's menu. Run from
# the Mac:
#
#   ./deploy.sh                      to pi@wizardbox.local
#   PI=pi@otherbox.local ./deploy.sh
#
# It needs the console's tracker there too (~/console-motion), which deploy.sh in the
# Open Game Console Motion library puts on. The menu lists a new game the next time it
# opens: after a game, or `sudo systemctl restart console`.

set -eu
PI=${PI:-pi@wizardbox.local}
cd "$(dirname "$0")"

# A developer copy replaces the menu link, never the app inside Get Games.
ssh "$PI" 'if [ "$(readlink games/motion-tracking)" = get-games/motion-tracking ]; then unlink games/motion-tracking; fi'
# venv/ is what an older version of this game made there for a tracker of its own. It
# is left alone: `rm -r ~/games/motion-tracking/venv` on the Pi takes it away.
rsync -a --delete --exclude venv --exclude dev --exclude .godot pi/ "$PI:games/motion-tracking/"
rsync -a --delete dev/ "$PI:games/motion-tracking/dev/"
if ! ssh "$PI" 'test -x ~/console-motion/venv/bin/console-motion'; then
    echo "The tracker is not on $PI. Run deploy.sh in the Open Game Console Motion library as well."
fi
echo "Motion Tracking Test is on $PI."
