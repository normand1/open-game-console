#!/usr/bin/env bash
# Checks an SD card image before it goes on a card: first that nothing of one console
# and no way in over the network is on it, then that the console is. Each check reads
# the image with list.sh. It stops at the first check not met, and ends non-zero.
#
#   os-image/check.sh [--dev] [--country=US] [--board=orangepi5] [IMAGE]
#
# IMAGE is a .img file; left out, the newest in os-image/deploy/. build.sh runs this at
# the end of each build. It takes about 20 seconds: each check starts a container.
#
#   --dev   for an image from build.sh --dev: an SSH key and SSH on are then required,
#           not refused. Everything else is checked the same.
#   --country=XX   the Wi-Fi country the image should carry (build.sh --country); US
#           unless said.
#   --board=orangepi5   for an image from orangepi5/build.sh, which is Armbian and not
#           Raspberry Pi OS: what is of one console and what the console is are the
#           same, and where the system keeps them differs. Name the image too.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
LIST="$HERE/list.sh"
USER_NAME=pi
H=/home/$USER_NAME

usage() {
	sed -n '2,17s/^# \{0,1\}//p' "$0"
}

DEV=0
COUNTRY=US
BOARD=pi
IMAGE=""
while [ $# -gt 0 ]; do
	case "$1" in
	-h | --help)
		usage
		exit 0
		;;
	--dev) DEV=1 ;;
	--country=[A-Z][A-Z]) COUNTRY="${1#--country=}" ;;
	--board=pi | --board=orangepi5) BOARD="${1#--board=}" ;;
	*.img) IMAGE="$1" ;;
	*)
		echo "check.sh: not an option or an image: $1" >&2
		exit 2
		;;
	esac
	shift
done
if [ -z "$IMAGE" ]; then
	IMAGE="$(ls -t "$HERE"/deploy/*.img 2>/dev/null | head -n 1 || true)"
	if [ -z "$IMAGE" ]; then
		echo "check.sh: no image in os-image/deploy/; run build.sh, or name one." >&2
		exit 1
	fi
fi
if [ ! -f "$IMAGE" ]; then
	echo "check.sh: no such image: $IMAGE" >&2
	exit 1
fi

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
OUT="$TMP/out"   # the last listing
ERR="$TMP/err"   # what list.sh said on stderr
FILE="$TMP/file" # the last file read

if [ "$DEV" = 1 ]; then
	echo "Checking $IMAGE, as a dev image."
else
	echo "Checking $IMAGE."
fi

ok() { echo "  ok    $*"; }
fail() {
	echo "  FAIL  $1"
	shift
	for detail in "$@"; do
		[ -z "$detail" ] || printf '%s\n' "$detail" | sed 's/^/        /'
	done
	echo "check.sh: the image does not pass." >&2
	exit 1
}
# list.sh failed for a reason other than a missing path: the check could not be made.
broken() {
	sed 's/^/        /' "$ERR" >&2
	echo "check.sh: list.sh could not read the image." >&2
	exit 2
}
missing() { grep -i 'no such' "$ERR" | sed 's/^ls: //' || true; }

# Lists PATH... into $OUT. True if all are there, false if one is missing.
listed() {
	if "$LIST" "$IMAGE" "$@" >"$OUT" 2>"$ERR"; then
		return 0
	fi
	grep -q "No such file or directory" "$ERR" || broken
	return 1
}
# Lists PATH into $OUT; it has to be there.
must_list() {
	listed "$1" || fail "$1 is on the image" "$(missing)"
}
# True if PATH is not on the image.
absent() {
	! listed "$1"
}
# Reads the file at PATH into $FILE, which is left empty if the file is not there.
read_file() {
	if "$LIST" -c "$IMAGE" "$1" >"$FILE" 2>"$ERR"; then
		return 0
	fi
	grep -q "No such file or directory" "$ERR" || broken
	: >"$FILE"
}
# The names in the listing in $OUT, on one line, without . and ..
names() {
	awk 'NF >= 9 && $1 != "==" && $9 != "." && $9 != ".." { printf "%s ", $9 }' "$OUT"
}
# True if the listing in $OUT has an entry named NAME.
has_entry() {
	awk -v name="$1" 'NF >= 9 && $1 != "==" && $9 == name { found = 1 } END { exit !found }' "$OUT"
}

if [ "$BOARD" = orangepi5 ]; then
	# Armbian keeps the kernel, its settings and its boot script in the root partition.
	BOOT=/boot
	listed /boot/armbianEnv.txt ||
		fail "an Orange Pi 5 image: Armbian's /boot/armbianEnv.txt is on it" "$(missing)"
else
	BOOT=/boot/firmware
	! listed /boot/armbianEnv.txt ||
		fail "a Raspberry Pi image" "it has Armbian's /boot/armbianEnv.txt: check it with --board=orangepi5"
fi

echo "Nothing of one console, and no way in:"

if [ "$DEV" = 1 ]; then
	listed "$H/.ssh/authorized_keys" ||
		fail "a dev image has a key in ~/.ssh/authorized_keys" "it has none"
	read_file "$H/.ssh/authorized_keys"
	ok "~/.ssh/authorized_keys holds $(grep -c . "$FILE") key (dev)"
else
	absent "$H/.ssh/authorized_keys" || fail "no ~/.ssh/authorized_keys" "$(cat "$OUT")"
	ok "no ~/.ssh/authorized_keys"
fi
absent /root/.ssh/authorized_keys || fail "no /root/.ssh/authorized_keys" "$(cat "$OUT")"
ok "no /root/.ssh/authorized_keys"

must_list /etc/systemd/system/multi-user.target.wants
if [ "$DEV" = 1 ]; then
	has_entry ssh.service ||
		fail "SSH on (dev): ssh.service enabled" "it is not in multi-user.target.wants"
	read_file /etc/ssh/sshd_config
	grep -q '^PasswordAuthentication no' "$FILE" ||
		fail "SSH takes keys only (dev): PasswordAuthentication no in sshd_config"
	ok "SSH on, and it takes keys only (dev)"
else
	! has_entry ssh.service ||
		fail "SSH off: ssh.service not enabled" "it is in multi-user.target.wants"
	must_list /etc/systemd/system/sockets.target.wants
	! has_entry ssh.socket || fail "SSH off: ssh.socket not enabled"
	if [ "$BOARD" = orangepi5 ]; then
		ok "SSH off: ssh.service and ssh.socket not enabled"
	else
		must_list /boot/firmware
		! has_entry ssh && ! has_entry ssh.txt ||
			fail "SSH off: no file named ssh or ssh.txt on the boot partition"
		ok "SSH off: ssh.service and ssh.socket not enabled, no ssh file on the boot partition"
	fi
fi
if [ "$BOARD" = orangepi5 ]; then
	# Armbian's image logs root in by itself, on the screen and the serial port, with a
	# password everybody knows, and asks for a user there. make-image.sh takes all of
	# that off and makes the pi user.
	absent /root/.not_logged_in_yet ||
		fail "no questions at the first login: no /root/.not_logged_in_yet"
	absent /etc/systemd/system/getty@.service.d/override.conf ||
		fail "root is not logged in by itself on the screen" "$(cat "$OUT")"
	absent /etc/systemd/system/serial-getty@.service.d/override.conf ||
		fail "root is not logged in by itself on the serial port" "$(cat "$OUT")"
	read_file /etc/shadow
	grep -q '^root:!:' "$FILE" || fail "root has no password to log in with (Armbian's is 1234)"
	grep -q "^$USER_NAME:\\\$" "$FILE" || fail "the $USER_NAME user, with a password nobody knows"
	read_file /etc/ssh/sshd_config
	grep -q '^PermitRootLogin no' "$FILE" || fail "PermitRootLogin no in sshd_config"
	read_file /etc/sudoers.d/010_pi-nopasswd
	grep -qx "$USER_NAME ALL=(ALL) NOPASSWD: ALL" "$FILE" ||
		fail "$USER_NAME has sudo that asks no password, as on a Raspberry Pi image" "$(cat "$FILE")"
	ok "no first-login questions, root logged in nowhere and with no password, and the $USER_NAME user"
else
	must_list /etc/systemd/system/multi-user.target.wants
	! has_entry userconfig.service ||
		fail "no question for a user name at the first boot: userconfig.service not enabled"
	ok "userconfig.service (the first boot's question for a user name) not enabled"
fi

if listed "$H/.config/console"; then
	[ -z "$(names)" ] || fail "nothing in ~/.config/console" "it holds: $(names)"
fi
ok "no ~/.config/console/guide-seen, nor anything else the menu keeps there"

must_list /etc/NetworkManager/system-connections
[ -z "$(names)" ] || fail "no saved network in /etc/NetworkManager/system-connections" "it holds: $(names)"
read_file /etc/wpa_supplicant/wpa_supplicant.conf
! grep -q '^[[:space:]]*network=' "$FILE" ||
	fail "no network in /etc/wpa_supplicant/wpa_supplicant.conf"
ok "no saved Wi-Fi network"

if listed "$H/store"; then
	for name in butler.db butler.db-wal butler.db-shm installs; do
		! has_entry "$name" || fail "no ~/store/$name (an itch.io sign-in, installed games)"
	done
fi
if listed "$H/games"; then
	games="$(names | tr ' ' '\n' | grep '^itch-' | tr '\n' ' ' || true)"
	[ -z "$games" ] || fail "no game installed from itch.io" "found: $games"
fi
ok "no ~/store/butler.db, and no game installed through it"

# PortMaster's games may have their own licences: a player downloads one when they ask,
# and the image carries none of them, nor PortMaster's list.
if listed "$H/store"; then
	! has_entry portmaster || fail "no ~/store/portmaster (PortMaster's list, its games)"
fi
if listed "$H/games"; then
	games="$(names | tr ' ' '\n' | grep '^portmaster-' | tr '\n' ' ' || true)"
	[ -z "$games" ] || fail "no game installed from PortMaster" "found: $games"
fi
absent "$H/.local/share/PortMaster" || fail "no ~/.local/share/PortMaster (Get Games puts it there when it opens)"
ok "no game from PortMaster, nor its list"

# Motion Tracking's games are downloaded when a player asks, and the first of them
# fetches the hand tracker they need (store/pi/backend/tracker.py).
if listed "$H/store"; then
	! has_entry motion || fail "no ~/store/motion (what Motion Tracking was fetching)"
fi
if listed "$H/games"; then
	games="$(names | tr ' ' '\n' | grep '^motion-' | tr '\n' ' ' || true)"
	[ -z "$games" ] || fail "no game installed from Motion Tracking" "found: $games"
fi
absent "$H/console-motion" || fail "no ~/console-motion (the hand tracker, fetched with the first game that needs it)"
ok "no game from Motion Tracking, nor the hand tracker"

# GOG: a player's sign-in (its tokens are in ~/store/gog/auth.json) and their games.
# The source is off on the image: a console's owner turns it on, from a phone in Get
# Games, which runs store/pi/setup-gog.sh (the scripts are looked for below).
if listed "$H/store"; then
	! has_entry gog || fail "no ~/store/gog (a GOG sign-in, its games)"
	if has_entry config.json; then
		read_file "$H/store/config.json"
		! grep -q '"gog": *true' "$FILE" || fail "GOG not turned on in ~/store/config.json (setup-gog.sh --off)"
		! grep -q '"archive": *true' "$FILE" ||
			fail "the Internet Archive not turned on in ~/store/config.json (setup-archive.sh --off)"
	fi
	! has_entry archive || fail "no ~/store/archive (games from the Internet Archive)"
fi
if listed "$H/games"; then
	games="$(names | tr ' ' '\n' | grep '^gog-\|^archive-' | tr '\n' ' ' || true)"
	[ -z "$games" ] || fail "no game installed from GOG or the Internet Archive" "found: $games"
fi
ok "no GOG sign-in, and no game from GOG or the Internet Archive"

# Games sent from a computer (store/pi/portal): none on the image, no computer trusted,
# and no RetroArch, which setup-portal.sh fetches the first time a ROM arrives.
if listed "$H/store"; then
	! has_entry sent || fail "no ~/store/sent (games sent from a computer)"
	! has_entry roms || fail "no ~/store/roms (RetroArch's saves and settings)"
fi
if listed "$H/games"; then
	games="$(names | tr ' ' '\n' | grep '^rom-\|^sent-' | tr '\n' ' ' || true)"
	[ -z "$games" ] || fail "no game sent from a computer" "found: $games"
fi
absent "$H/.config/console/computers.json" ||
	fail "no computer trusted to send games (~/.config/console/computers.json)"
absent /usr/bin/retroarch || fail "no RetroArch (setup-portal.sh fetches it when a ROM first arrives)"
ok "no game sent from a computer, no computer trusted, and no RetroArch"

must_list /etc/ssh
keys="$(names | tr ' ' '\n' | grep '^ssh_host_' | tr '\n' ' ' || true)"
[ -z "$keys" ] || fail "no SSH host keys (each card makes its own)" "found: $keys"
if [ "$BOARD" = orangepi5 ]; then
	read_file /etc/systemd/system/ssh.service.d/console-host-keys.conf
	grep -qx 'ExecStartPre=/usr/bin/ssh-keygen -A' "$FILE" ||
		fail "the SSH server makes its host keys as it starts (ssh.service.d/console-host-keys.conf)"
	read_file /etc/default/armbian-firstrun
	! grep -q '^OPENSSHD_REGENERATE_HOST_KEYS=true' "$FILE" ||
		fail "Armbian's first start does not start the SSH server to make its keys"
	ok "no SSH host keys; the SSH server makes them as it first starts"
else
	must_list /etc/systemd/system/sysinit.target.wants
	has_entry regenerate_ssh_host_keys.service ||
		fail "the first boot makes the SSH host keys: regenerate_ssh_host_keys.service enabled"
	ok "no SSH host keys; regenerate_ssh_host_keys.service makes them at the first boot"
fi

read_file /etc/machine-id
machine_id="$(cat "$FILE")"
[ -z "$machine_id" ] || [ "$machine_id" = uninitialized ] ||
	fail "no machine id: /etc/machine-id empty or \"uninitialized\"" "it is $machine_id"
# On Armbian the root partition can be written as the system starts, and a machine id of
# "uninitialized" would then make that a first boot, which turns on every service the
# image has off, SSH among them. An empty one does not.
[ "$BOARD" != orangepi5 ] || [ -z "$machine_id" ] ||
	fail "an empty /etc/machine-id" "it says $machine_id"
if listed /var/lib/dbus/machine-id; then
	grep -q -- '-> /etc/machine-id' "$OUT" ||
		fail "no machine id of D-Bus's own in /var/lib/dbus/machine-id" "$(cat "$OUT")"
fi
ok "no machine id (/etc/machine-id says \"$machine_id\"): the first boot makes one"

if [ "$BOARD" = orangepi5 ]; then
	read_file /etc/hostname
	[ "$(cat "$FILE")" = open-game-console ] ||
		fail "the console is named open-game-console" "/etc/hostname says $(cat "$FILE")"
	ok "named open-game-console, not as Armbian names the board"
else
	read_file /boot/firmware/config.txt
	! grep -q '^[[:space:]]*total_mem=' "$FILE" ||
		fail "no total_mem line in config.txt (wizardbox's 1 GB)"
	ok "no total_mem line in config.txt"

	# cloud-init reads these at the first boot, and Raspberry Pi Imager writes a user, a
	# key and a network into them. As built they are pi-gen's examples, all comments.
	for file in user-data network-config; do
		read_file "/boot/firmware/$file"
		set_lines="$(grep -v '^[[:space:]]*\(#.*\)\{0,1\}$' "$FILE" || true)"
		[ -z "$set_lines" ] || fail "nothing set in the boot partition's $file" "$set_lines"
	done
	ok "the boot partition's user-data and network-config set nothing"
fi

echo "The console on it:"

listed "$H/console/start-console.sh" "$H/console/setup-pi.sh" "$H/console/VERSION" \
	"$H/console/launcher/project.godot" ||
	fail "the menu at ~/console" "$(missing)"
absent "$H/console/console.log" || fail "no console.log in ~/console"
read_file "$H/console/VERSION"
ok "the menu at ~/console, version $(cat "$FILE")"

must_list "$H/godot/godot"
awk -v path="$H/godot/godot" -v user="$USER_NAME" \
	'$9 == path { good = ($1 ~ /^-rwx/ && $3 == user) } END { exit !good }' "$OUT" ||
	fail "Godot at ~/godot/godot, $USER_NAME's and runnable" "$(cat "$OUT")"
ok "Godot at ~/godot/godot"

listed "$H/games/get-games/game.json" "$H/games/get-games/index/games.json" \
	"$H/games/get-games/backend/main.py" ||
	fail "Get Games at ~/games/get-games, with its index" "$(missing)"
listed "$H/games/get-games/motion-tracking/game.json" "$H/games/get-games/motion-tracking/app/project.godot" ||
	fail "Motion Tracking Test inside Get Games" "$(missing)"
# What a phone turns GOG and the Internet Archive on with: nothing else on a card does.
listed "$H/games/get-games/setup-gog.sh" "$H/games/get-games/setup-archive.sh" ||
	fail "Get Games' scripts that turn GOG and the Internet Archive on" "$(missing)"
must_list "$H/games"
others="$(awk 'NF >= 9 && $1 ~ /^d/ && $9 != "." && $9 != ".." && $9 != "get-games" { printf "%s ", $9 }' "$OUT")"
[ -z "$others" ] || fail "only Get Games in ~/games" "also: $others"
ok "Get Games at ~/games/get-games, and no other game"

# What takes games from a computer on the network: session.py starts it from here, and
# it tells the network it is there through Avahi, with Python's D-Bus module.
listed "$H/games/get-games/portal/receiver.py" "$H/games/get-games/portal/page/index.html" \
	"$H/games/get-games/portal/send.py" "$H/games/get-games/setup-portal.sh" \
	/usr/lib/python3/dist-packages/dbus/__init__.py /usr/sbin/avahi-daemon ||
	fail "the receiver for games sent from a computer, and what it announces itself with" "$(missing)"
ok "the receiver for games sent from a computer, python3-dbus and Avahi"

listed "$H/store/butler/current/butler" "$H/store/runtimes/x11" \
	"$H/store/runtimes/box64-0.4.4/box64" "$H/store/runtimes/box64-0.4.4/runtime.json" ||
	fail "butler and the runtimes in ~/store" "$(missing)"
ok "butler in ~/store/butler, the runtimes x11 and box64-0.4.4 in ~/store/runtimes"

must_list "$H"
wrong="$(awk -v user="$USER_NAME" '$9 ~ /^(console|godot|games|store)$/ && $3 != user { printf "%s ", $9 }' "$OUT")"
[ -z "$wrong" ] || fail "~/console, ~/godot, ~/games and ~/store are $USER_NAME's" "not: $wrong"
ok "~/console, ~/godot, ~/games and ~/store are $USER_NAME's"

listed /etc/systemd/system/multi-user.target.wants/console.service \
	/etc/systemd/system/sysinit.target.wants/console-preload.service \
	/etc/systemd/system/multi-user.target.wants/console-standby.service \
	/usr/local/sbin/console-standby ||
	fail "console.service, console-preload.service and console-standby.service enabled" "$(missing)"
ok "console.service, console-preload.service and console-standby.service enabled"

read_file /etc/plymouth/plymouthd.conf
grep -q '^Theme=gameconsole' "$FILE" ||
	fail "the boot logo is the default theme: Theme=gameconsole in /etc/plymouth/plymouthd.conf" "$(cat "$FILE")"
listed /usr/share/plymouth/themes/gameconsole/gameconsole.plymouth ||
	fail "the boot logo's theme in /usr/share/plymouth/themes/gameconsole" "$(missing)"
ok "the boot logo (gameconsole) is the default theme"

if [ "$BOARD" = orangepi5 ]; then
	# What starts the board: Armbian's kernel, its device tree for this board, and the
	# boot script that reads armbianEnv.txt.
	listed /boot/Image /boot/uInitrd /boot/boot.scr /boot/dtb/rockchip/rk3588s-orangepi-5.dtb ||
		fail "the kernel, its start-up files, the boot script and the Orange Pi 5's device tree in /boot" "$(missing)"
	ok "the kernel, the boot script and the Orange Pi 5's device tree in /boot"

	# The quiet boot, as setup-pi.sh writes it into Armbian's boot settings.
	read_file /boot/armbianEnv.txt
	for line in bootlogo=true console=serial; do
		grep -qx "$line" "$FILE" || fail "a quiet boot: $line in armbianEnv.txt" "$(cat "$FILE")"
	done
	grep -q '^rootdev=UUID=' "$FILE" || fail "armbianEnv.txt names the root partition" "$(cat "$FILE")"
	cmdline="$(sed -n 's/^extraargs=//p' "$FILE")"
	for word in quiet console=tty3 vt.global_cursor_default=0; do
		case " $cmdline " in
		*" $word "*) ;;
		*) fail "a quiet boot: $word in armbianEnv.txt's extraargs" "it says: $cmdline" ;;
		esac
	done
	read_file /boot/armbianEnv.txt.before-console
	grep -q '^rootdev=UUID=' "$FILE" ||
		fail "armbianEnv.txt.before-console, for setup-pi.sh's undo, names the root partition" "$(cat "$FILE")"
	ok "a quiet boot: bootlogo=true, console=serial, and quiet console=tty3 in armbianEnv.txt's extraargs"

	# The Wi-Fi country, for a Wi-Fi adapter plugged in: the board has no radio.
	case " $cmdline " in
	*" cfg80211.ieee80211_regdom=$COUNTRY "*) ;;
	*) fail "the Wi-Fi country $COUNTRY in armbianEnv.txt's extraargs" "it says: $cmdline" ;;
	esac
	read_file /var/lib/NetworkManager/NetworkManager.state
	! grep -q '^WirelessEnabled=false' "$FILE" ||
		fail "NetworkManager leaves the radio on" "NetworkManager.state says WirelessEnabled=false"
	ok "the Wi-Fi country $COUNTRY in armbianEnv.txt's extraargs, and the radio not held off"

	# The network is NetworkManager's, which the menu's Wi-Fi screen speaks to, and not
	# systemd-networkd's, which Armbian's minimal image gives its cable to.
	listed /etc/systemd/system/multi-user.target.wants/NetworkManager.service \
		/etc/systemd/system/multi-user.target.wants/avahi-daemon.service ||
		fail "NetworkManager and Avahi enabled" "$(missing)"
	must_list /etc/systemd/system/multi-user.target.wants
	! has_entry systemd-networkd.service || fail "systemd-networkd not enabled: the network is NetworkManager's"
	must_list /etc/netplan
	! has_entry 10-dhcp-all-interfaces.yaml ||
		fail "netplan does not give the cable to systemd-networkd" "/etc/netplan has 10-dhcp-all-interfaces.yaml"
	read_file /etc/netplan/armbian.yaml
	grep -q 'renderer: NetworkManager' "$FILE" ||
		fail "netplan hands the network to NetworkManager (/etc/netplan/armbian.yaml)" "$(cat "$FILE")"
	ok "the network is NetworkManager's, with Avahi for the console's name"
else
	read_file /boot/firmware/cmdline.txt
	cmdline="$(cat "$FILE")"
	for word in quiet splash console=tty3; do
		case " $cmdline " in
		*" $word "*) ;;
		*) fail "a quiet boot: $word in cmdline.txt" "it says: $cmdline" ;;
		esac
	done
	for file in cmdline.txt cmdline.txt.before-console; do
		read_file "/boot/firmware/$file"
		! grep -q ROOTDEV "$FILE" ||
			fail "$file names the root partition" "it says root=ROOTDEV, pi-gen's placeholder"
	done
	read_file /boot/firmware/config.txt
	grep -q '^disable_splash=1' "$FILE" || fail "a quiet boot: disable_splash=1 in config.txt"
	ok "a quiet boot: quiet splash console=tty3 in cmdline.txt, disable_splash=1 in config.txt"

	# The Wi-Fi country (TASK-10's decision), set by pi-gen's WPA_COUNTRY through raspi-config:
	# without it the radio stays off, and a console with no cable could not raise its
	# setup hotspot.
	case " $cmdline " in
	*" cfg80211.ieee80211_regdom=$COUNTRY "*) ;;
	*) fail "the Wi-Fi country $COUNTRY in cmdline.txt" "it says: $cmdline" ;;
	esac
	read_file /var/lib/NetworkManager/NetworkManager.state
	! grep -q '^WirelessEnabled=false' "$FILE" ||
		fail "NetworkManager leaves the radio on" "NetworkManager.state says WirelessEnabled=false"
	ok "the Wi-Fi country $COUNTRY in cmdline.txt, and the radio not held off"
fi

listed /etc/polkit-1/rules.d/50-console-wifi.rules \
	/usr/local/sbin/console-wifi-country /etc/sudoers.d/console-wifi ||
	fail "the Wi-Fi polkit rule, the country helper and its sudoers file" "$(missing)"
read_file /etc/sudoers.d/console-wifi
grep -qx "$USER_NAME ALL=(root) NOPASSWD: /usr/local/sbin/console-wifi-country" "$FILE" ||
	fail "the sudoers line lends console-wifi-country to $USER_NAME" "$(cat "$FILE")"
ok "the Wi-Fi polkit rule, console-wifi-country, and its sudoers line"

listed /usr/local/sbin/console-ssh /etc/sudoers.d/console-ssh \
	/usr/local/sbin/console-timezone /etc/sudoers.d/console-timezone \
	/etc/udev/rules.d/70-console-uinput.rules ||
	fail "the other root helpers and the uinput rule" "$(missing)"
ok "console-ssh, console-timezone, their sudoers files, and the uinput rule"

# Without these an Xbox Series pad pairs over Bluetooth and then does nothing.
read_file /etc/bluetooth/main.conf
for setting in "Privacy = device" "MinConnectionInterval = 7" "MaxConnectionInterval = 9" \
	"ConnectionSupervisionTimeout = 200"; do
	grep -qx "$setting" "$FILE" ||
		fail "the Bluetooth settings an Xbox pad needs" "/etc/bluetooth/main.conf lacks: $setting"
done
ok "the Bluetooth settings an Xbox pad needs, in /etc/bluetooth/main.conf"

# The packages stage-console asks for, installed, and for an Orange Pi 5 those of
# orangepi5/packages too: what Raspberry Pi OS Lite has and Armbian's image has not.
wanted="$({
	sed -e 's/#.*//' "$HERE/stage-console/00-packages/00-packages-nr"
	[ "$BOARD" != orangepi5 ] || sed -e 's/#.*//' "$HERE/orangepi5/packages"
} | tr -s ' \t\n' '\n' | grep . || true)"
read_file /var/lib/dpkg/status
lacking=""
for package in $wanted; do
	awk -v p="$package" '
		$1 == "Package:" { name = $2 }
		# "install ok installed", or "hold ok installed" for a package held at its version.
		$1 == "Status:" && name == p && $0 ~ / ok installed$/ { found = 1 }
		END { exit !found }
	' "$FILE" || lacking="$lacking $package"
done
[ -z "$lacking" ] || fail "the console's packages installed" "not installed:$lacking"
if [ "$BOARD" = orangepi5 ]; then
	ok "the $(echo "$wanted" | grep -c .) packages of stage-console/00-packages/00-packages-nr and orangepi5/packages installed"
	# Mesa is Debian's own here, and not held: the hold below is for Raspberry Pi's
	# archive, whose Mesa changes under a build.
	mesa="$(awk '$1 == "Package:" { name = $2 } $1 == "Version:" && name == "libgl1-mesa-dri" { print $2 }' "$FILE")"
	ok "Mesa $mesa, Debian's (not held)"
	echo "The image passes."
	exit 0
fi
ok "the $(echo "$wanted" | grep -c .) packages of stage-console/00-packages/00-packages-nr installed"

# Mesa at the version build.sh holds it at, and held: a newer one closed the menu as it
# started (README.md, "Mesa is held at 26.2.7").
held="$(sed -n "s/^MESA_VERSION='\\(.*\\)'$/\\1/p" "$HERE/build.sh")"
[ -n "$held" ] || fail "build.sh names the Mesa to hold" "no MESA_VERSION line in build.sh"
wrong=""
for package in libegl-mesa0 libgbm1 libgl1-mesa-dri libglx-mesa0 mesa-libgallium mesa-vulkan-drivers; do
	awk -v p="$package" -v v="$held" '
		$1 == "Package:" { name = $2; status = "" }
		$1 == "Status:" && name == p { status = $0 }
		$1 == "Version:" && name == p && status == "Status: hold ok installed" && $2 == v { found = 1 }
		END { exit !found }
	' "$FILE" || wrong="$wrong $package"
done
[ -z "$wrong" ] || fail "Mesa held at $held" "not held at that version:$wrong"
ok "Mesa held at $held"

echo "The image passes."
