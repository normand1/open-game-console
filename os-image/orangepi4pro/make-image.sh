#!/bin/bash
# Makes the console's image for an Orange Pi 4 Pro out of Orange Pi's own. build.sh runs
# this as root in its container, and hands it:
#
#   /base/$BASE_FILE   Orange Pi's image, packed as it was downloaded (read-only)
#   /parts      os-image/parts/: Godot, the Box64 archive and the two drivers' source
#   /console-src/menu, /console-src/store, /console-src/parts
#               what the console's stage copies from, as on a Raspberry Pi image
#   /os-image   this repo's os-image/, for the stage's steps
#   /deploy     where the image goes
#   /work       room to work in, on a Linux file system
#
# and, in its environment: BASE_FILE, BASE_IMG (the image's name in the archive),
# BASE_IMG_SHA256, KMOD_DIR (the drivers' folder in /parts), IMAGE_NAME, IMAGE_MB,
# GODOT_FILE, COUNTRY, OV5647 (1 for CAM1), CONSOLE_DEV (1 for a dev image)
# and DEV_PUBKEY (its key).
#
# Orange Pi's image is one ext4 partition after the boot loader, with /boot in it. This
# points its package manager at Debian's own servers, takes Docker off, installs the
# console's packages, builds the two drivers its kernel lacks, makes the pi user, runs
# the steps of stage-console/ that a Raspberry Pi image runs, with the menu on an X
# server, and takes off what belongs to one card. README.md has what each is for.
set -euo pipefail

USER_NAME=pi
WORK=/work
IMG="$WORK/image.img"
STAGE=/os-image/stage-console
# The names pi-gen gives the stage's steps, which are written for it.
export ROOTFS_DIR="$WORK/root" FIRST_USER_NAME="$USER_NAME"
export DEBIAN_FRONTEND=noninteractive LC_ALL=C
export CONSOLE_DEV GODOT_FILE MAKE_IMAGE_TRACE="${MAKE_IMAGE_TRACE:-}"
# The menu starts on an X server on this board (menu/pi/setup-pi.sh reads this).
export CONSOLE_DISPLAY=x11
ROOT="$ROOTFS_DIR"

step() { echo "[$(date +%H:%M:%S)] $*"; }
fail() { echo "make-image.sh: $*" >&2; exit 1; }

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
	for point in /etc/resolv.conf /dev/pts /dev /sys /proc /run /tmp ""; do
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

step "Unpacking Orange Pi's image ($BASE_FILE)"
mkdir -p "$ROOT"
rm -f "$IMG"
bsdtar -xOf "/base/$BASE_FILE" "$BASE_IMG" >"$IMG"
echo "$BASE_IMG_SHA256  $IMG" | sha256sum -c --status - ||
	fail "the image in $BASE_FILE is not the one build.sh names"

step "Growing it to $IMAGE_MB MB"
truncate -s "${IMAGE_MB}M" "$IMG"
[ "$(partx -g -o NR "$IMG" | wc -l)" = 1 ] || fail "Orange Pi's image has more than its one partition"
parted -s "$IMG" resizepart 1 100%
read -r start sectors < <(partx -g -o START,SECTORS -n 1 "$IMG")
LOOP="$(free_loop)"
losetup -o "$((start * 512))" --sizelimit "$((sectors * 512))" "$LOOP" "$IMG"
e2fsck -fy "$LOOP" >/dev/null || [ $? -le 1 ]
resize2fs "$LOOP" >/dev/null 2>&1

mount "$LOOP" "$ROOT"
if [ ! -f "$ROOT/boot/orangepiEnv.txt" ] || [ ! -f "$ROOT/etc/orangepi-release" ]; then
	fail "this is not Orange Pi's image: no /boot/orangepiEnv.txt in it"
fi
mount -t proc proc "$ROOT/proc"
mount -t sysfs sys "$ROOT/sys"
mount --bind /dev "$ROOT/dev"
mount -t devpts devpts "$ROOT/dev/pts"
mount -t tmpfs tmpfs "$ROOT/run"
mount -t tmpfs tmpfs "$ROOT/tmp"
# Names, while the image is worked in. Its resolv.conf is a link into /run, or a file.
if [ -L "$ROOT/etc/resolv.conf" ]; then
	target="$(readlink "$ROOT/etc/resolv.conf")"
	case "$target" in /*) ;; *) target="/etc/$target" ;; esac
	target="$(realpath -m "$ROOT$target")"
	case "$target" in "$ROOT"/run/*) ;; *) fail "the image's resolv.conf points at $target" ;; esac
	mkdir -p "$(dirname "$target")"
	cp /etc/resolv.conf "$target"
else
	touch "$ROOT/etc/resolv.conf"
	mount --bind -o ro /etc/resolv.conf "$ROOT/etc/resolv.conf"
fi
# No service is started in the image as its package is installed.
printf '#!/bin/sh\nexit 101\n' >"$ROOT/usr/sbin/policy-rc.d"
chmod 755 "$ROOT/usr/sbin/policy-rc.d"

kernel="$(ls "$ROOT/lib/modules" | head -n 1)"
step "Orange Pi $(sed -n 's/^VERSION=//p' "$ROOT/etc/orangepi-release"), kernel $kernel"

# --- where its software comes from -----------------------------------------------------
# Orange Pi's image takes Debian's packages from a mirror at Huawei Cloud, and Docker
# from one at Aliyun. Debian's own servers have the same packages, signed by the same
# keys. Docker is taken off: nothing of the console uses it.
step "Its packages from Debian's own servers, and Docker off"
cat >"$ROOT/etc/apt/sources.list" <<SOURCES
# Debian's own servers (os-image/orangepi4pro in the console's repo). Orange Pi's
# image had a mirror at Huawei Cloud here.
deb https://deb.debian.org/debian trixie main contrib non-free non-free-firmware
deb https://deb.debian.org/debian trixie-updates main contrib non-free non-free-firmware
deb https://deb.debian.org/debian trixie-backports main contrib non-free non-free-firmware
deb https://security.debian.org/debian-security trixie-security main contrib non-free non-free-firmware
SOURCES
rm -f "$ROOT/etc/apt/sources.list.d/docker.list" "$ROOT/etc/docker/daemon.json"
# Python's packages from PyPI itself, where the image names a mirror for them.
rm -f "$ROOT/etc/pip.conf" "$ROOT/root/.pip/pip.conf" "$ROOT/root/.config/pip/pip.conf" \
	"$ROOT/home/orangepi/.pip/pip.conf" "$ROOT/home/orangepi/.config/pip/pip.conf"
MIRRORS='huaweicloud|aliyun|tsinghua|ustc\.edu|mirrors\.163|npmmirror|gitee\.com|myhuaweicloud'
if grep -rIlE "$MIRRORS" "$ROOT/etc/apt" >/dev/null 2>&1; then
	grep -rIlE "$MIRRORS" "$ROOT/etc/apt" | sed 's/^/make-image.sh: still names a mirror: /' >&2
	fail "the package manager still names a mirror"
fi
# Said in the build's log, for whoever reads it: nothing is done about these.
grep -rIlE "$MIRRORS" "$ROOT/etc" "$ROOT/root" "$ROOT/home" "$ROOT/usr/lib/orangepi" "$ROOT/usr/local/etc" 2>/dev/null |
	sed "s|^$ROOT|make-image.sh: names a mirror, left as it is: |" || true
on_chroot <<EOF
docker="\$(dpkg-query -W -f '\${Package} \${db:Status-Abbrev}\n' 'docker-*' 'containerd*' 2>/dev/null | awk '\$2 ~ /^i/ { print \$1 }')"
[ -z "\$docker" ] || apt-get purge -y -qq \$docker >/dev/null
rm -rf /var/lib/docker /var/lib/containerd /usr/share/keyrings/docker-archive-keyring.gpg
apt-get -o Acquire::Retries=3 update -qq
EOF

# --- the packages -------------------------------------------------------------------
# What the console's stage names for a Raspberry Pi and Orange Pi's desktop image has
# not, with an X server's programs in place of cage's: ./packages has what each is for.
# Only these are installed: nothing is upgraded, so the kernel, the boot loader and the
# graphics driver stay the ones Orange Pi released together.
packages="$(sed -e 's/#.*//' /os-image/orangepi4pro/packages | tr -s ' \t\n' ' ')"
step "Installing the console's packages"
on_chroot <<EOF
apt-get -o Acquire::Retries=3 install --no-install-recommends -y -qq $packages >/dev/null
EOF

# --- the two drivers the kernel lacks ---------------------------------------------------
# Orange Pi's kernel is built without uinput (CONFIG_INPUT_MISC is off), which is how
# the console makes a phone a gamepad, and without xpad, for Xbox pads on USB. Both are
# Linux's own, built here as modules from kernel.org's source at the kernel's version,
# against the kernel's headers, which the image carries as a package it has not
# installed. That package builds the kernel's own tools as it is installed, and is
# taken off again after.
step "Building uinput and xpad for kernel $kernel"
# Laid out as in the kernel's source, where uinput.c reads "../input-compat.h".
mkdir -p "$ROOT/tmp/kmod/misc"
cp "/parts/$KMOD_DIR/input-compat.h" "$ROOT/tmp/kmod/"
cp "/parts/$KMOD_DIR/uinput.c" "/parts/$KMOD_DIR/xpad.c" /os-image/orangepi4pro/kmod/Makefile "$ROOT/tmp/kmod/misc/"
if [ "$OV5647" = 1 ]; then
	step "Including the OV5647 driver and console camera tools for CAM1"
	cp -R /os-image/orangepi4pro/camera "$ROOT/tmp/camera"
	while read -r _ file; do
		install -D -m 644 "/parts/ov5647-sun60iw2/$file" "$ROOT/tmp/camera/sources/$file"
	done < /os-image/orangepi4pro/camera/sources.sha256
fi
on_chroot <<EOF
dpkg -i /opt/linux-headers-current-sun60iw2_*_arm64.deb >/tmp/headers.log 2>&1 || { tail -n 20 /tmp/headers.log; exit 1; }
make -s -C /usr/src/linux-headers-$kernel M=/tmp/kmod/misc modules >/tmp/kmod.log 2>&1 || { tail -n 30 /tmp/kmod.log; exit 1; }
install -D -m 644 -t /lib/modules/$kernel/extra /tmp/kmod/misc/uinput.ko /tmp/kmod/misc/xpad.ko
if [ "$OV5647" = 1 ]; then
	(cd /tmp/camera && sh build.sh sources /usr/src/linux-headers-$kernel && sh install.sh)
else
	depmod -a $kernel
fi
echo uinput >/etc/modules-load.d/console-uinput.conf
dpkg -P linux-headers-current-sun60iw2 >/dev/null 2>&1
rm -rf /usr/src/linux-headers-$kernel
EOF
for module in uinput xpad; do
	grep -aq "vermagic=$kernel " "$ROOT/lib/modules/$kernel/extra/$module.ko" ||
		fail "$module.ko was not built for kernel $kernel"
done

# --- what makes a game draw with the graphics driver ------------------------------------
# game-env beside this script has what and why. The library it names is built here.
step "What steers a game to the graphics driver"
install -D -m 644 /os-image/orangepi4pro/sdl-es-first.c "$ROOT/tmp/sdl-es-first.c"
on_chroot <<EOF
mkdir -p /usr/local/lib/console
gcc -shared -fPIC -O2 -Wall -Werror -o /usr/local/lib/console/sdl-es-first.so /tmp/sdl-es-first.c -ldl
rm -f /tmp/sdl-es-first.c
EOF
install -D -m 644 /os-image/orangepi4pro/game-env "$ROOT/etc/console/game-env"
install -D -m 644 /os-image/orangepi4pro/dosbox.conf "$ROOT/etc/console/dosbox.conf"

# --- the system ---------------------------------------------------------------------
step "The pi user, the console's name, and no passwords anybody knows"
groups=""
for group in adm dialout cdrom sudo audio video plugdev games users input render netdev bluetooth; do
	if grep -q "^$group:" "$ROOT/etc/group"; then groups="${groups:+$groups,}$group"; fi
done
on_chroot <<EOF
# The console's user, as on a Raspberry Pi image: pi, with sudo that asks no password,
# and a password nobody knows (below).
useradd --create-home --shell /bin/bash --groups $groups $USER_NAME
echo "$USER_NAME ALL=(ALL) NOPASSWD: ALL" >/etc/sudoers.d/010_pi-nopasswd
chmod 440 /etc/sudoers.d/010_pi-nopasswd
visudo -cq -f /etc/sudoers.d/010_pi-nopasswd

# Orange Pi's image has two accounts, root and orangepi, with the password its manual
# prints, logs one in by itself on the screen and the serial port, and lets root in
# over SSH. None of that on a console: neither account has a password after this.
usermod -p '!' root
usermod -p '!' orangepi
rm -f /root/.not_logged_in_yet
rm -f /etc/systemd/system/getty@.service.d/override.conf /etc/systemd/system/serial-getty@.service.d/override.conf
rmdir /etc/systemd/system/getty@.service.d /etc/systemd/system/serial-getty@.service.d 2>/dev/null || true
sed -i 's/^#\{0,1\}PermitRootLogin .*/PermitRootLogin no/' /etc/ssh/sshd_config

# The console's name, in place of Orange Pi's (orangepi4pro).
old="\$(cat /etc/hostname)"
echo open-game-console >/etc/hostname
sed -i "s/\b\$old\b/open-game-console/g" /etc/hosts

# The network is NetworkManager's here already. Nothing waits for it as the board
# starts: turned off after NetworkManager is turned on, which turns the wait on with it.
systemctl enable NetworkManager.service avahi-daemon.service >/dev/null 2>&1
systemctl disable NetworkManager-wait-online.service >/dev/null 2>&1 || true

# The SSH server makes its host keys as it starts, if it has none: the image carries
# none, so that no two cards share them, and the menu's SSH row may start it on any day.
mkdir -p /etc/systemd/system/ssh.service.d
printf '[Service]\nExecStartPre=\nExecStartPre=/usr/bin/ssh-keygen -A\nExecStartPre=/usr/sbin/sshd -t\n' \
	>/etc/systemd/system/ssh.service.d/console-host-keys.conf
# Orange Pi's first-start script is off. It makes new host keys and then restarts the
# SSH server, which starts one that was off: seen on the first board started from this
# image, whose keys changed a minute in. The rest of it sets up a desktop, and times
# the card by writing to it.
systemctl disable orangepi-firstrun.service >/dev/null 2>&1 || true

# The desktop off, the console in its place (console.service, which setup-pi.sh makes).
systemctl disable lightdm.service >/dev/null 2>&1 || true
systemctl set-default multi-user.target >/dev/null
# Sound goes to ALSA's own devices, as on a Raspberry Pi, where the session names the
# card (ALSA_CARD): a sound server would take every game's sound to its own choice.
systemctl --global mask pulseaudio.service pulseaudio.socket >/dev/null 2>&1
# The console's own Wi-Fi network is NetworkManager's, with a dnsmasq of its own on
# port 53: the system's would hold that port.
systemctl disable dnsmasq.service hostapd.service >/dev/null 2>&1 || true
# Four more that Orange Pi's desktop starts and no console uses: a VPN server, which
# listens on the network (strongSwan, on UDP ports 500 and 4500), OpenVPN, the print
# server, and the braille display's service. Their packages stay, as Debian's.
for unit in strongswan-starter.service openvpn.service cups.service cups.socket cups.path \
	cups-browsed.service brltty.service; do
	systemctl disable "\$unit" >/dev/null 2>&1 || true
done
EOF

# pi's password: random, and kept nowhere, so nobody can log in as pi with one.
echo "$USER_NAME:$(head -c 16 /dev/urandom | od -An -tx1 | tr -d ' \n')" | chroot "$ROOT" chpasswd

# The Wi-Fi country, on the kernel's command line (menu/pi/wifi-country.sh keeps it there).
if grep -q '^extraargs=' "$ROOT/boot/orangepiEnv.txt"; then
	sed -i "s/^extraargs=.*/& cfg80211.ieee80211_regdom=$COUNTRY/" "$ROOT/boot/orangepiEnv.txt"
else
	echo "extraargs=cfg80211.ieee80211_regdom=$COUNTRY" >>"$ROOT/boot/orangepiEnv.txt"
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

# --- what the image must have, looked at before it is closed ---------------------------
[ "$(cat "$ROOT/etc/console/display")" = x11 ] || fail "the menu is not set to start on an X server"
[ -L "$ROOT/etc/systemd/system/multi-user.target.wants/console.service" ] || fail "console.service is not turned on"
[ ! -e "$ROOT/etc/systemd/system/display-manager.service" ] || fail "the desktop still starts"
for unit in orangepi-firstrun strongswan-starter openvpn cups brltty docker containerd NetworkManager-wait-online; do
	[ -z "$(find "$ROOT/etc/systemd/system" -name "$unit.service" -path '*.wants/*')" ] ||
		fail "$unit.service is still turned on"
done
if [ "$CONSOLE_DEV" != 1 ]; then
	[ -z "$(find "$ROOT/etc/systemd/system" -name 'ssh.service' -path '*.wants/*')" ] || fail "SSH is on in an image that is not a dev image"
fi
grep -q '^bootlogo=true' "$ROOT/boot/orangepiEnv.txt" || fail "setup-pi.sh did not write the boot settings"
[ -x "$ROOT/usr/bin/xinit" ] && [ -x "$ROOT/usr/bin/matchbox-window-manager" ] || fail "the X server's programs are missing"
[ -x "$ROOT/home/$USER_NAME/godot/godot" ] || fail "Godot is missing"
on_chroot <<'EOF'
python3 -B -c 'from PIL import Image, ImageDraw, ImageFont; from Xlib import display; from Xlib.ext import shape'
test -f /usr/lib/libVK_IMG.so
test -s /usr/share/vulkan/icd.d/img_icd.json
EOF
if [ "$OV5647" = 1 ]; then
	grep -q '^extra/ov5647.ko:' "$ROOT/lib/modules/$kernel/modules.dep" || fail "the OV5647 driver is missing"
	[ -x "$ROOT/usr/local/lib/console/camera/rpicam-vid" ] &&
		[ -x "$ROOT/usr/local/lib/console/camera/rpicam-hello" ] &&
		[ -f "$ROOT/etc/systemd/system/console-camera.service" ] &&
		[ -f "$ROOT/etc/systemd/system/console.service.d/ov5647.conf" ] || fail "console camera tools are missing"
fi
for name in CONSOLE_LIBS_FIRST CONSOLE_ES_FIRST CONSOLE_DOSBOX_CONF; do
	path="$(sed -n "s/^$name=//p" "$ROOT/etc/console/game-env")"
	[ -n "$path" ] && [ -e "$ROOT$path" ] || fail "game-env names $name, and the image has no $path"
done
[ -e "$ROOT/usr/local/lib/libEGL.so.1" ] || fail "the graphics driver's EGL is not where game-env says"

# --- what belongs to one card ---------------------------------------------------------
# An empty machine id: each card makes its own as it first starts.
: >"$ROOT/etc/machine-id"
rm -f "$ROOT/var/lib/dbus/machine-id" "$ROOT/var/lib/systemd/random-seed" "$ROOT/usr/sbin/policy-rc.d"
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
