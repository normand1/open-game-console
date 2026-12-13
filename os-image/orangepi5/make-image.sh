#!/bin/bash
# Makes the console's image for an Orange Pi 5 out of Armbian's. build.sh runs this as
# root in its container, and hands it:
#
#   /parts      os-image/parts/: Armbian's image, Godot and the Box64 archive (read-only)
#   /console-src/menu, /console-src/store, /console-src/parts
#               what the console's stage copies from, as on a Raspberry Pi image
#   /os-image   this repo's os-image/, for the stage's steps and the package lists
#   /deploy     where the image goes
#   /work       room to work in, on a Linux file system
#
# and, in its environment: BASE_FILE (Armbian's image, packed), IMAGE_NAME, IMAGE_MB,
# GODOT_FILE, COUNTRY, CONSOLE_DEV (1 for a dev image) and DEV_PUBKEY (its key).
#
# Armbian's image is one ext4 partition after the boot loader, with /boot in it. This
# grows it, installs the console's packages in it, makes the pi user, hands the network
# to NetworkManager, runs the steps of stage-console/ that a Raspberry Pi image runs,
# and takes off what belongs to one card. README.md has what each is for.
set -euo pipefail

USER_NAME=pi
WORK=/work
IMG="$WORK/image.img"
STAGE=/os-image/stage-console
# The names pi-gen gives the stage's steps, which are written for it.
export ROOTFS_DIR="$WORK/root" FIRST_USER_NAME="$USER_NAME"
export DEBIAN_FRONTEND=noninteractive LC_ALL=C
export CONSOLE_DEV GODOT_FILE MAKE_IMAGE_TRACE="${MAKE_IMAGE_TRACE:-}"
ROOT="$ROOTFS_DIR"

step() { echo "[$(date +%H:%M:%S)] $*"; }

# Runs the script on its standard input in the image, as pi-gen's on_chroot does.
on_chroot() {
	chroot "$ROOTFS_DIR" /bin/bash -e ${MAKE_IMAGE_TRACE:+-x} "$@"
}
export -f on_chroot

# The next free loop device, made if the container's /dev has no file for it yet.
free_loop() {
	local loop
	loop="$(losetup -f)"
	[ -b "$loop" ] || mknod "$loop" b 7 "${loop#/dev/loop}"
	echo "$loop"
}

LOOP=""
unmount_all() {
	local point
	for point in /dev/pts /dev /sys /proc /run /tmp ""; do
		if mountpoint -q "$ROOT$point"; then
			umount "$ROOT$point" 2>/dev/null || umount -l "$ROOT$point" || true
		fi
	done
	if [ -n "$LOOP" ]; then
		losetup -d "$LOOP" 2>/dev/null || true
		LOOP=""
	fi
}
trap unmount_all EXIT

step "Unpacking Armbian's image ($BASE_FILE)"
mkdir -p "$ROOT"
rm -f "$IMG"
xz -dc -T0 "/parts/$BASE_FILE" >"$IMG"

step "Growing it to $IMAGE_MB MB"
truncate -s "${IMAGE_MB}M" "$IMG"
sgdisk -e "$IMG" >/dev/null # the partition table's second copy, moved to the new end
parted -s "$IMG" resizepart 1 100%
if [ "$(partx -g -o NR "$IMG" | wc -l)" != 1 ]; then
	echo "make-image.sh: Armbian's image has more than its one partition" >&2
	exit 1
fi
read -r start sectors < <(partx -g -o START,SECTORS -n 1 "$IMG")
LOOP="$(free_loop)"
losetup -o "$((start * 512))" --sizelimit "$((sectors * 512))" "$LOOP" "$IMG"
e2fsck -fy "$LOOP" >/dev/null || [ $? -le 1 ]
resize2fs "$LOOP" >/dev/null 2>&1

mount "$LOOP" "$ROOT"
if [ ! -f "$ROOT/boot/armbianEnv.txt" ] || [ ! -f "$ROOT/etc/armbian-release" ]; then
	echo "make-image.sh: this is not Armbian's image: no /boot/armbianEnv.txt in it" >&2
	exit 1
fi
mount -t proc proc "$ROOT/proc"
mount -t sysfs sys "$ROOT/sys"
mount --bind /dev "$ROOT/dev"
mount -t devpts devpts "$ROOT/dev/pts"
mount -t tmpfs tmpfs "$ROOT/run"
mount -t tmpfs tmpfs "$ROOT/tmp"
# Names, while the image is worked in: its resolv.conf points into /run.
mkdir -p "$ROOT/run/systemd/resolve"
cp /etc/resolv.conf "$ROOT/run/systemd/resolve/stub-resolv.conf"
cp /etc/resolv.conf "$ROOT/run/systemd/resolve/resolv.conf"
# No service is started in the image as its package is installed.
printf '#!/bin/sh\nexit 101\n' >"$ROOT/usr/sbin/policy-rc.d"
chmod 755 "$ROOT/usr/sbin/policy-rc.d"

kernel="$(basename "$(readlink "$ROOT/boot/Image")")"
step "Armbian $(sed -n 's/^VERSION=//p' "$ROOT/etc/armbian-release"), kernel ${kernel#vmlinuz-}"

# --- the packages -------------------------------------------------------------------
# The list both boards share, then what Raspberry Pi OS Lite has and Armbian's minimal
# image has not. Only these are installed: nothing is upgraded, so the kernel and the
# boot loader stay the ones Armbian released together.
packages="$(sed -e 's/#.*//' "$STAGE/00-packages/00-packages-nr" /os-image/orangepi5/packages | tr -s ' \t\n' ' ')"
step "Installing the console's packages"
on_chroot <<EOF
apt-get -o Acquire::Retries=3 update -qq
apt-get -o Acquire::Retries=3 install --no-install-recommends -y -qq $packages
dpkg-query -W -f 'mesa: \${Package} \${Version}\n' libgl1-mesa-dri mesa-vulkan-drivers
EOF

# --- the system ---------------------------------------------------------------------
step "The pi user, the console's name, and the network"
groups=""
for group in adm dialout cdrom sudo audio video plugdev games users input render netdev; do
	if grep -q "^$group:" "$ROOT/etc/group"; then groups="${groups:+$groups,}$group"; fi
done
on_chroot <<EOF
# The console's user, as on a Raspberry Pi image: pi, with sudo that asks no password,
# and a password nobody knows (below). Armbian would ask for a user at the first login.
useradd --create-home --shell /bin/bash --groups $groups $USER_NAME
echo "$USER_NAME ALL=(ALL) NOPASSWD: ALL" >/etc/sudoers.d/010_pi-nopasswd
chmod 440 /etc/sudoers.d/010_pi-nopasswd
visudo -cq -f /etc/sudoers.d/010_pi-nopasswd

# Armbian's image has a root password everybody knows (1234), logs root in by itself on
# the screen and the serial port, and asks its questions there. None of that on a console.
usermod -p '!' root
rm -f /root/.not_logged_in_yet
rm -f /etc/systemd/system/getty@.service.d/override.conf /etc/systemd/system/serial-getty@.service.d/override.conf
rmdir /etc/systemd/system/getty@.service.d /etc/systemd/system/serial-getty@.service.d 2>/dev/null || true
sed -i 's/^#\{0,1\}PermitRootLogin .*/PermitRootLogin no/' /etc/ssh/sshd_config

# The console's name, in place of Armbian's (orangepi5).
old="\$(cat /etc/hostname)"
echo open-game-console >/etc/hostname
sed -i "s/\b\$old\b/open-game-console/g" /etc/hosts

# The network is NetworkManager's, as on a Raspberry Pi: the menu's Wi-Fi screen and
# the console's own network for a phone speak to it (wifi.py). Armbian's minimal image
# gives its cable to systemd-networkd through netplan; this is what its images with
# NetworkManager have in that file's place.
rm -f /etc/netplan/10-dhcp-all-interfaces.yaml
cat >/etc/netplan/armbian.yaml <<NETPLAN
# The console's networks are NetworkManager's (os-image/orangepi5 in the console's repo).
network:
  version: 2
  renderer: NetworkManager
NETPLAN
chmod 600 /etc/netplan/armbian.yaml
systemctl disable systemd-networkd.service systemd-networkd.socket \
	systemd-networkd-wait-online.service systemd-network-generator.service 2>/dev/null || true
systemctl disable NetworkManager-wait-online.service 2>/dev/null || true
systemctl enable NetworkManager.service avahi-daemon.service

# Avahi answers for the console's name on the network. systemd-resolved, which Armbian
# runs for looking names up, would answer for it too.
mkdir -p /etc/systemd/resolved.conf.d
printf '[Resolve]\nMulticastDNS=no\nLLMNR=no\n' >/etc/systemd/resolved.conf.d/console.conf

# The SSH server makes its host keys as it starts, if it has none: the image carries
# none, so that no two cards share them, and the menu's SSH row may start it on any day.
# Armbian's own first start would make them, and start the server to do it.
mkdir -p /etc/systemd/system/ssh.service.d
cat >/etc/systemd/system/ssh.service.d/console-host-keys.conf <<UNIT
[Service]
ExecStartPre=
ExecStartPre=/usr/bin/ssh-keygen -A
ExecStartPre=/usr/sbin/sshd -t
UNIT
if [ -f /etc/default/armbian-firstrun ]; then
	sed -i 's/^OPENSSHD_REGENERATE_HOST_KEYS=.*/OPENSSHD_REGENERATE_HOST_KEYS=false/' /etc/default/armbian-firstrun
	grep -H OPENSSHD_REGENERATE_HOST_KEYS /etc/default/armbian-firstrun
fi
EOF

# pi's password: random, and kept nowhere, so nobody can log in as pi with one.
echo "$USER_NAME:$(head -c 16 /dev/urandom | od -An -tx1 | tr -d ' \n')" | chroot "$ROOT" chpasswd

# The Wi-Fi country, on the kernel's command line (menu/pi/wifi-country.sh keeps it
# there): the board has no radio of its own, and an adapter plugged in starts with it.
if grep -q '^extraargs=' "$ROOT/boot/armbianEnv.txt"; then
	sed -i "s/^extraargs=.*/& cfg80211.ieee80211_regdom=$COUNTRY/" "$ROOT/boot/armbianEnv.txt"
else
	echo "extraargs=cfg80211.ieee80211_regdom=$COUNTRY" >>"$ROOT/boot/armbianEnv.txt"
fi

if [ "$CONSOLE_DEV" = 1 ]; then
	step "A dev image: SSH on, with the key given, and no passwords"
	install -d -m 700 "$ROOT/home/$USER_NAME/.ssh"
	printf '%s\n' "$DEV_PUBKEY" >"$ROOT/home/$USER_NAME/.ssh/authorized_keys"
	chmod 600 "$ROOT/home/$USER_NAME/.ssh/authorized_keys"
	on_chroot <<EOF
chown -R $USER_NAME:$USER_NAME /home/$USER_NAME/.ssh
sed -i '/^#\{0,1\}PasswordAuthentication /d' /etc/ssh/sshd_config
echo 'PasswordAuthentication no' >>/etc/ssh/sshd_config
systemctl enable ssh.service >/dev/null 2>&1
EOF
fi

# --- the console: the steps a Raspberry Pi image runs --------------------------------
step "The console: the menu, Godot, Get Games, butler and its runtimes, setup-pi.sh"
bash -e "$STAGE/01-console/00-run.sh"
step "What only a dev image has"
bash -e "$STAGE/02-dev/00-run.sh"
step "Nothing of one console left on it"
bash -e "$STAGE/03-leave-out/00-run.sh"

# --- what belongs to one card ---------------------------------------------------------
# An empty machine id, as Armbian's image has: each card makes its own as it first
# starts, and systemd does not take that start for a first one (which would turn on
# every service the image has off, SSH among them).
: >"$ROOT/etc/machine-id"
rm -f "$ROOT/var/lib/dbus/machine-id" "$ROOT/var/lib/systemd/random-seed"
rm -f "$ROOT/usr/sbin/policy-rc.d"
on_chroot <<EOF
apt-get clean
rm -rf /var/lib/apt/lists/*
find /var/log -type f -exec truncate -s 0 {} +
dpkg-query -W -f '\${Package} \${Version}\n' >/tmp/packages
EOF
cp "$ROOT/tmp/packages" "/deploy/${IMAGE_NAME%.img}.info"
used="$(df -m --output=used "$ROOT" | tail -n 1 | tr -d ' ')"

step "Closing the image: $used MB used of its $IMAGE_MB"
fstrim "$ROOT" 2>/dev/null || true
unmount_all
LOOP="$(free_loop)"
losetup -o "$((start * 512))" --sizelimit "$((sectors * 512))" "$LOOP" "$IMG"
e2fsck -fy "$LOOP" >/dev/null || [ $? -le 1 ]
losetup -d "$LOOP"
LOOP=""
trap - EXIT
cp --sparse=always "$IMG" "/deploy/$IMAGE_NAME"
rm -f "$IMG"
step "Made /deploy/$IMAGE_NAME"
