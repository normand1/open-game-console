#!/bin/bash -e
# The stage's last step: takes off anything that belongs to one console, should a step
# before have put it there. Nothing is expected to: each line it prints names a file
# that some step made and should not have. check.sh checks the image afterwards.
#
# pi-gen itself clears the machine id as it makes the image ("uninitialized", so the
# first boot makes one), after this stage.

USER_HOME="${ROOTFS_DIR}/home/${FIRST_USER_NAME}"
DEV="${CONSOLE_DEV:-0}"

gone() {
	for path in "$@"; do
		if [ -e "$path" ] || [ -L "$path" ]; then
			echo "leave-out: removing ${path#"${ROOTFS_DIR}"}"
			rm -rf "$path"
		fi
	done
}

shopt -s nullglob

# What the menu writes as it is used: the closed guide, the time zone set from a phone,
# the order games were played in.
gone "${USER_HOME}/.config/console"

# Get Games' itch.io sign-in and installs (butler's database), and any game installed.
gone "${USER_HOME}/store/butler.db" "${USER_HOME}/store/butler.db-shm" \
	"${USER_HOME}/store/butler.db-wal" "${USER_HOME}/store/installs" \
	"${USER_HOME}/store/logs"
gone "${USER_HOME}"/games/itch-*

# Saved networks.
gone "${ROOTFS_DIR}"/etc/NetworkManager/system-connections/*
if grep -qs '^[[:space:]]*network=' "${ROOTFS_DIR}/etc/wpa_supplicant/wpa_supplicant.conf"; then
	echo "leave-out: removing /etc/wpa_supplicant/wpa_supplicant.conf, which names a network"
	rm -f "${ROOTFS_DIR}/etc/wpa_supplicant/wpa_supplicant.conf"
fi

# SSH host keys: regenerate_ssh_host_keys.service makes them at the first boot.
gone "${ROOTFS_DIR}"/etc/ssh/ssh_host_*

# wizardbox's way of acting as a 1 GB board.
if grep -qs '^[[:space:]]*total_mem=' "${ROOTFS_DIR}/boot/firmware/config.txt"; then
	echo "leave-out: removing total_mem from config.txt"
	sed -i '/^[[:space:]]*total_mem=/d' "${ROOTFS_DIR}/boot/firmware/config.txt"
fi

# A shell history from the build.
gone "${USER_HOME}/.bash_history" "${ROOTFS_DIR}/root/.bash_history"

if [ "$DEV" = 1 ]; then
	echo "A dev build: the SSH key and SSH on stay."
	exit 0
fi

# No way in over the network: no key, and SSH off until someone turns it on (a file
# named ssh on the boot partition, or the SSH row of the menu's system menu).
gone "${USER_HOME}/.ssh/authorized_keys" "${ROOTFS_DIR}/root/.ssh/authorized_keys"
gone "${ROOTFS_DIR}/boot/firmware/ssh" "${ROOTFS_DIR}/boot/firmware/ssh.txt"
on_chroot <<EOF
systemctl disable ssh.service ssh.socket 2>/dev/null || true
EOF
