#!/bin/bash -e
# Puts the console on the image as menu/deploy.sh and store/deploy.sh put it on a Pi,
# then runs the menu's own setup (setup-pi.sh image) in the image.
#
# build.sh shares these into pi-gen's container, read-only:
#   /console-src/menu    the repo's menu/pi/
#   /console-src/store   the repo's store/
#   /console-src/parts   os-image/parts/: Godot and the Box64 archive
# and names the Godot file in GODOT_FILE, having checked its sha256.

SRC=/console-src
USER_NAME="${FIRST_USER_NAME}"
USER_HOME="${ROOTFS_DIR}/home/${USER_NAME}"
BOX64_ARCHIVE=box64-0.4.4-rpi4.tar.xz

# The menu, at ~/console: menu/pi/ without what deploy.sh leaves out.
rsync -a --delete --exclude console.log --exclude .godot --exclude __pycache__ \
	--exclude .DS_Store "${SRC}/menu/" "${USER_HOME}/console/"

# Godot, at ~/godot/godot, where the menu and the games look for it.
install -D -m 755 "${SRC}/parts/${GODOT_FILE}" "${USER_HOME}/godot/godot"

# Get Games, at ~/games/get-games: store/pi/ and the index of tested games beside it.
mkdir -p "${USER_HOME}/games/get-games"
rsync -a --delete --exclude .godot --exclude __pycache__ --exclude .DS_Store \
	"${SRC}/store/pi/" "${SRC}/store/index" "${USER_HOME}/games/get-games/"

# The Box64 archive, for setup-runtimes.sh to check and unpack. /var/tmp, not /tmp:
# pi-gen mounts an empty /tmp over the image's own while it runs a step in it.
install -m 644 "${SRC}/parts/${BOX64_ARCHIVE}" "${ROOTFS_DIR}/var/tmp/${BOX64_ARCHIVE}"

on_chroot <<EOF
set -e
chown -R ${USER_NAME}:${USER_NAME} /home/${USER_NAME}/console /home/${USER_NAME}/godot /home/${USER_NAME}/games

# As store/deploy.sh runs them on a Pi, as the console's user: butler from itch.io's
# server (get-butler.sh refuses a download whose sha256 is not the tested one), and
# ~/store/runtimes (setup-runtimes.sh refuses an archive whose sha256 is not).
runuser -u ${USER_NAME} -- env HOME=/home/${USER_NAME} USER=${USER_NAME} \
	sh /home/${USER_NAME}/games/get-games/get-butler.sh
runuser -u ${USER_NAME} -- env HOME=/home/${USER_NAME} USER=${USER_NAME} \
	sh /home/${USER_NAME}/games/get-games/setup-runtimes.sh /var/tmp/${BOX64_ARCHIVE}
rm -f /var/tmp/${BOX64_ARCHIVE}

# setup-runtimes.sh says "no" to a runtime and goes on, so look for both.
test -x /home/${USER_NAME}/store/butler/current/butler
test -d /home/${USER_NAME}/store/runtimes/x11
test -x /home/${USER_NAME}/store/runtimes/box64-0.4.4/box64

# The boot logo, the quiet boot, the menu's services, the Wi-Fi rule, the root helpers.
sh /home/${USER_NAME}/console/setup-pi.sh image ${USER_NAME}
EOF
