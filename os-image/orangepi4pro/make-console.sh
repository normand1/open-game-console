#!/bin/sh
# Run as root on an Orange Pi 4 Pro that runs Orange Pi's own Debian (its desktop
# image, which is the one with the graphics driver), with the console's files in the
# user's home already: install.sh copies them and runs this. These are the steps an
# image's build would run, on the board itself.
#
#   make-console.sh USER BOX64_ARCHIVE
set -eu

USER_NAME=${1:?"make-console.sh USER BOX64_ARCHIVE"}
BOX64=${2:?"make-console.sh USER BOX64_ARCHIVE"}
HOME_DIR=$(getent passwd "$USER_NAME" | cut -d: -f6)
[ "$(id -u)" = 0 ] || { echo "make-console.sh runs as root" >&2; exit 1; }
[ -f /boot/orangepiEnv.txt ] || { echo "make-console.sh: this is not Orange Pi's own system" >&2; exit 1; }
step() { echo "== $*"; }
as_user() { runuser -u "$USER_NAME" -- env HOME="$HOME_DIR" USER="$USER_NAME" "$@"; }

# The X server's own programs, and a window manager that gives each window the whole
# screen (menu/pi/x11-session.sh). The rest is what the console's other images carry:
# ../stage-console/00-packages and ../orangepi5/packages have what each is for. cage
# and its tools are left out, since nothing draws under them here.
step "Packages"
export DEBIAN_FRONTEND=noninteractive
apt-get install -y -q --no-install-recommends \
	xinit matchbox-window-manager x11-xserver-utils \
	libegl1 libgles2 libxkbcommon0 plymouth plymouth-themes libglu1-mesa libopenal1 \
	libxfixes3 libxcursor1 libxi6 libxinerama1 libxcomposite1 libxdamage1 libxtst6 libxkbcommon-x11-0 \
	libsdl2-2.0-0 libsdl2-mixer-2.0-0 libsdl2-net-2.0-0 libfluidsynth3 python3-dbus \
	network-manager dnsmasq-base nftables polkitd avahi-daemon libnss-mdns udisks2 \
	unzip 7zip bzip2 v4l-utils python3-venv unattended-upgrades alsa-ucm-conf >/dev/null

step "Get Games: butler and its runtimes"
as_user sh "$HOME_DIR/games/get-games/get-butler.sh"
as_user sh "$HOME_DIR/games/get-games/setup-runtimes.sh" "$BOX64"

# In its image form: this script is root already, and the board is restarted after.
step "The console, started on an X server"
CONSOLE_DISPLAY=x11 sh "$HOME_DIR/console/setup-pi.sh" image "$USER_NAME"

step "The desktop off, the console in its place"
systemctl disable lightdm.service 2>/dev/null || true
systemctl set-default multi-user.target
# Sound goes to ALSA's own devices, as on a Raspberry Pi, where the session names the
# card (ALSA_CARD): a sound server would take every game's sound to its own choice.
systemctl --global mask pulseaudio.service pulseaudio.socket
# The console's own Wi-Fi network is NetworkManager's, with a dnsmasq of its own on
# port 53: the system's would hold that port.
systemctl disable --now dnsmasq.service hostapd.service 2>/dev/null || true

step "Set up, for $USER_NAME. The board starts on the console from its next start."
