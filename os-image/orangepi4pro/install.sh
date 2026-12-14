#!/bin/sh
# Makes a console of an Orange Pi 4 Pro that runs Orange Pi's own Debian, over SSH.
# There is no image file for this board yet: README.md has why, and what this does.
#
#   os-image/build.sh --parts                       once: fetches Godot and Box64
#   os-image/orangepi4pro/install.sh orangepi@ADDRESS
#
# It copies the console to the board, then runs make-console.sh there as root, asking
# for the board's password when sudo wants it. The board then starts on the console
# and not on its desktop. Safe to run again, after a change to the console's files.
set -eu

BOARD=${1:?"install.sh USER@ADDRESS, the board's user and its address on the network"}
HERE=$(cd "$(dirname "$0")" && pwd)
OS_IMAGE=$(dirname "$HERE")
REPO=$(dirname "$OS_IMAGE")
PARTS=$OS_IMAGE/parts

# Godot and Box64 are the Raspberry Pi image's, named and pinned in ../build.sh.
pinned() { sed -n "s/^$1=//p" "$OS_IMAGE/build.sh" | head -n 1; }
GODOT_FILE="$(pinned GODOT_FILE)"
GODOT_SHA256="$(pinned GODOT_SHA256)"
BOX64_FILE="$(pinned BOX64_FILE)"
BOX64_SHA256="$(sed -n 's/^BOX64_SHA256=//p' "$REPO/store/pi/setup-runtimes.sh")"
sum() { shasum -a 256 "$1" | cut -d' ' -f1; }
for part in "$GODOT_FILE:$GODOT_SHA256" "$BOX64_FILE:$BOX64_SHA256"; do
	file=$PARTS/${part%%:*}
	[ -f "$file" ] || { echo "install.sh: $file is not there. Run os-image/build.sh --parts first." >&2; exit 1; }
	[ "$(sum "$file")" = "${part#*:}" ] || { echo "install.sh: $file is not the file build.sh names." >&2; exit 1; }
done

user=${BOARD%%@*}
copy() { rsync -a --delete --exclude console.log --exclude .godot --exclude __pycache__ --exclude .DS_Store "$@"; }
echo "== Copying the console to $BOARD"
ssh "$BOARD" 'mkdir -p ~/console ~/godot ~/games/get-games ~/console-parts'
copy "$REPO/menu/pi/" "${BOARD}:console/"
copy "$REPO/store/pi/" "$REPO/store/index" "${BOARD}:games/get-games/"
rsync -a "$PARTS/$GODOT_FILE" "${BOARD}:godot/godot"
rsync -a "$PARTS/$BOX64_FILE" "$HERE/make-console.sh" "${BOARD}:console-parts/"
echo "== Setting it up there (sudo asks for the board's password)"
ssh -t "$BOARD" "chmod +x ~/godot/godot && sudo sh ~/console-parts/make-console.sh $user ~/console-parts/$BOX64_FILE"
echo "== Done. Restart the board to start it on the console:  ssh -t $BOARD sudo systemctl reboot"
