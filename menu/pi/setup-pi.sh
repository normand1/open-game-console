#!/bin/sh
# Turns this Pi into a console: power on -> boot logo -> game menu, with no boot text
# and no login prompt. Run on the Pi (deploy.sh does it for you). Safe to run again.
# It knows two systems by their boot files: Raspberry Pi OS (cmdline.txt and config.txt)
# and Armbian, on an Orange Pi 5 (armbianEnv.txt, from which its boot script makes the
# kernel's command line), or Orange Pi's own system made from it, on an Orange Pi 4 Pro
# (orangepiEnv.txt).
#
# CONSOLE_DISPLAY=x11 in front of it has the menu start on an X server, for a console
# whose graphics driver draws for X11 programs alone (an Orange Pi 4 Pro's).
#
#   sh ~/console/setup-pi.sh          set up, or update after a change
#   sh ~/console/setup-pi.sh undo     back to a plain text boot with a login prompt
#   setup-pi.sh image USER            the same files, written into an SD card image as it
#                                     is built: run as root in the image's chroot, with
#                                     ~USER/console already in place (os-image/). What
#                                     needs a running system is left out, and the units
#                                     are enabled for its first start.
#
# What it changes outside ~/console:
#   /usr/share/plymouth/themes/gameconsole/   the boot logo (installs plymouth if needed)
#   /boot/firmware/cmdline.txt                quiet boot behind the logo; boot messages move to tty3
#   /boot/firmware/config.txt                 no rainbow square at power-on
#   /boot/armbianEnv.txt                      on Armbian, in place of those two: the same quiet boot
#   /etc/systemd/system/console.service       starts the menu on the TV when the logo is done
#   /etc/systemd/system/console-preload.service   loads the menu's programs while the logo shows
#   /etc/systemd/system/console-standby.service   a button on header pins 5 and 6 as a standby
#                                             switch (standby.py), if config.txt makes it a key
#   /usr/local/sbin/console-standby           root's copy of standby.py, which that unit runs
#   ~/.profile                               shows the text cursor again in a terminal on the TV
#   /etc/polkit-1/rules.d/50-console-wifi.rules   lets the menu scan for and join Wi-Fi networks,
#                                             and raise its own (the setup hotspot)
#   /usr/local/sbin/console-wifi-country      sets the Wi-Fi country (wifi-country.sh), run as root
#   /etc/sudoers.d/console-wifi               lets the menu run that one command as root
#   /usr/local/sbin/console-ssh               turns the SSH server on or off (ssh.sh), run as root
#   /etc/sudoers.d/console-ssh                lets the menu run that one command as root
#   /usr/local/sbin/console-timezone          sets the time zone (timezone.sh), run as root
#   /etc/sudoers.d/console-timezone           lets the menu run that one command as root
#   /usr/local/sbin/console-bluetooth         turns the Bluetooth radio on or off (bluetooth-radio.sh)
#   /etc/sudoers.d/console-bluetooth          lets the menu run that one command as root
#   /etc/bluetooth/main.conf                  the settings an Xbox pad needs to pair, in a marked block
#   /usr/local/sbin/console-update-root       an update's root steps (update-root.sh), run as root
#   /etc/sudoers.d/console-update             lets the menu run that one command as root
#   /etc/console/release-signers              root's copy of the key updates must be signed with
#   /etc/console/display                      "x11", when CONSOLE_DISPLAY=x11 asked for it
#   /usr/local/sbin/console-update-check      takes back an update whose menu will not start
#   /etc/apt/apt.conf.d/52console-unattended  OS updates: Debian's security fixes only, no reboot
#   /etc/apt/apt.conf.d/20auto-upgrades       runs them daily (installs unattended-upgrades)
#   /etc/systemd/system/apt-daily-upgrade.service.d/console.conf   not while a game runs
#   /etc/udev/rules.d/70-console-uinput.rules   lets the console make virtual controllers (vpad.py)
# The first run saves cmdline.txt and config.txt (or armbianEnv.txt) next to themselves
# as *.before-console.

set -eu

HERE=$(dirname "$(readlink -f "$0")")
# Where the console runs from, for the units: here, unless an update's root steps run
# this from root's own copy of the release (update-root.sh).
LIVE=${CONSOLE_LIVE:-$HERE}
IMAGE=""
SUDO=sudo
if [ "${1:-}" = image ]; then
    IMAGE=1
    SUDO=""
    USER=${2:?"setup-pi.sh image USER"}
    HOME=$(getent passwd "$USER" | cut -d: -f6)
    [ "$(id -u)" = 0 ] || { echo "setup-pi.sh image runs as root, in the image" >&2; exit 1; }
fi
# Runs a step that needs a running system (a service manager, the kernel), on a live Pi
# only.
live() {
    [ -n "$IMAGE" ] || "$@"
}
CMDLINE=/boot/firmware/cmdline.txt
CONFIG=/boot/firmware/config.txt
# Armbian's boot settings, one NAME=value a line. Its boot script (/boot/boot.cmd) reads
# them as the board starts. CONSOLE_ARMBIAN_ENV names another file, for tests.
ARMBIAN_ENV=${CONSOLE_ARMBIAN_ENV:-/boot/armbianEnv.txt}
# Orange Pi's own system (an Orange Pi 4 Pro) is made from Armbian, and keeps the same
# settings under its own name. CONSOLE_ORANGEPI_ENV names another file, for tests.
ORANGEPI_ENV=${CONSOLE_ORANGEPI_ENV:-/boot/orangepiEnv.txt}
[ -f "$ARMBIAN_ENV" ] || [ ! -f "$ORANGEPI_ENV" ] || ARMBIAN_ENV=$ORANGEPI_ENV
# Which display the menu is started on: a file with "x11" in it on a console whose
# graphics driver draws for X11 programs alone (start-console.sh). CONSOLE_DISPLAY=x11
# writes it, and CONSOLE_DISPLAY=wayland takes it away; with neither it is left as it is.
DISPLAY_FILE=/etc/console/display
THEME=/usr/share/plymouth/themes/gameconsole
SET_THEME=/usr/sbin/plymouth-set-default-theme
UNITS=/etc/systemd/system
POLKIT_RULE=/etc/polkit-1/rules.d/50-console-wifi.rules
COUNTRY_HELPER=/usr/local/sbin/console-wifi-country
SUDOERS=/etc/sudoers.d/console-wifi
SSH_HELPER=/usr/local/sbin/console-ssh
SSH_SUDOERS=/etc/sudoers.d/console-ssh
ZONE_HELPER=/usr/local/sbin/console-timezone
ZONE_SUDOERS=/etc/sudoers.d/console-timezone
BT_HELPER=/usr/local/sbin/console-bluetooth
BT_SUDOERS=/etc/sudoers.d/console-bluetooth
BT_CONF=/etc/bluetooth/main.conf
UPDATE_HELPER=/usr/local/sbin/console-update-root
UPDATE_SUDOERS=/etc/sudoers.d/console-update
UPDATE_SIGNERS=/etc/console/release-signers
UPDATE_CHECK=/usr/local/sbin/console-update-check
APT_RULES=/etc/apt/apt.conf.d/52console-unattended
APT_DAILY=/etc/apt/apt.conf.d/20auto-upgrades
APT_HOLD=/etc/systemd/system/apt-daily-upgrade.service.d/console.conf
UINPUT_RULE=/etc/udev/rules.d/70-console-uinput.rules
STANDBY_HELPER=/usr/local/sbin/console-standby
BEGIN='# >>> game console >>>'
END='# <<< game console <<<'

strip_profile_block() {
    [ -f "$HOME/.profile" ] || return 0
    sed -i "/^$BEGIN\$/,/^$END\$/d" "$HOME/.profile"
}

if [ "${1:-}" = undo ]; then
    sudo systemctl disable --now console-standby.service 2>/dev/null || true
    sudo systemctl disable console.service console-preload.service 2>/dev/null || true
    sudo rm -f "$UNITS/console.service" "$UNITS/console-preload.service" \
        "$UNITS/console-standby.service" "$STANDBY_HELPER"
    sudo rm -f "$POLKIT_RULE" "$COUNTRY_HELPER" "$SUDOERS" "$SSH_HELPER" "$SSH_SUDOERS" \
        "$ZONE_HELPER" "$ZONE_SUDOERS" "$UPDATE_HELPER" "$UPDATE_SUDOERS" "$UPDATE_SIGNERS" \
        "$UPDATE_CHECK" "$APT_RULES" "$APT_DAILY" "$APT_HOLD" "$BT_HELPER" "$BT_SUDOERS" \
        "$DISPLAY_FILE"
    if [ -f "$UINPUT_RULE" ]; then
        sudo rm -f "$UINPUT_RULE"
        sudo udevadm control --reload
        # Taking the rule away leaves the device as the rule made it until the next
        # start, so it is put back by hand.
        if [ -e /dev/uinput ]; then
            sudo chown root:root /dev/uinput
            sudo chmod 600 /dev/uinput
        fi
    fi
    if [ -f "$BT_CONF" ] && grep -q "^$BEGIN\$" "$BT_CONF"; then
        sudo sed -i "/^$BEGIN\$/,/^$END\$/d" "$BT_CONF"
        sudo systemctl try-restart bluetooth.service 2>/dev/null || true
    fi
    sudo systemctl daemon-reload
    [ -f "$CMDLINE.before-console" ] && sudo cp "$CMDLINE.before-console" "$CMDLINE"
    [ -f "$CONFIG.before-console" ] && sudo cp "$CONFIG.before-console" "$CONFIG"
    [ -f "$ARMBIAN_ENV.before-console" ] && sudo cp "$ARMBIAN_ENV.before-console" "$ARMBIAN_ENV"
    strip_profile_block
    echo "Undone. Restart the Pi to get the text boot and login prompt back."
    exit 0
fi

# --- boot logo -------------------------------------------------------------------
if [ ! -x "$SET_THEME" ] || ! ls /usr/lib/*/plymouth/script.so >/dev/null 2>&1; then
    echo "Installing plymouth (draws the boot logo)..."
    $SUDO apt-get update -qq
    $SUDO env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends plymouth plymouth-themes
fi

# Rebuilding the boot image takes about a minute, so only do it when the logo changed.
if ! diff -rq "$HERE/boot-logo" "$THEME" >/dev/null 2>&1 \
        || [ "$("$SET_THEME")" != gameconsole ]; then
    echo "Installing the boot logo..."
    $SUDO rm -rf "$THEME"
    $SUDO cp -r "$HERE/boot-logo" "$THEME"
    $SUDO "$SET_THEME" -R gameconsole
fi

# --- quiet boot ------------------------------------------------------------------
# The words the kernel is started with, on either system: no boot text on the TV, the
# logo, and no blinking cursor. Boot messages go to tty3 (Ctrl+Alt+F3) so that the TV's
# tty1 is blank, not full of text, in the moment between the logo and the menu.
QUIET="quiet vt.global_cursor_default=0"

# armbian_set NAME VALUE: gives Armbian's boot settings NAME=VALUE, in place of the
# line they have for NAME or as a new one. Nothing is written when it is there already.
armbian_set() {
    grep -qxF "$1=$2" "$ARMBIAN_ENV" && return 0
    rest=$(grep -v "^$1=" "$ARMBIAN_ENV" || true)
    { [ -z "$rest" ] || printf '%s\n' "$rest"; printf '%s=%s\n' "$1" "$2"; } | $SUDO tee "$ARMBIAN_ENV.part" >/dev/null
    $SUDO mv "$ARMBIAN_ENV.part" "$ARMBIAN_ENV"
}

if [ -f "$ARMBIAN_ENV" ]; then
    # Armbian. Its boot script makes the command line: "bootlogo=true" adds splash and
    # plymouth.ignore-serial-consoles, "console=serial" keeps the kernel's console off
    # tty1, and extraargs is added at the end as it is. The copy for undo is kept on an
    # image too: the file is whole here, the root partition named in it already.
    [ -f "$ARMBIAN_ENV.before-console" ] || $SUDO cp "$ARMBIAN_ENV" "$ARMBIAN_ENV.before-console"
    armbian_set bootlogo true
    armbian_set console serial
    args=$(sed -n 's/^extraargs=//p' "$ARMBIAN_ENV" | tail -n 1)
    for word in console=tty3 $QUIET; do
        case " $args " in
            *" $word "*) ;;
            *) args="${args:+$args }$word" ;;
        esac
    done
    armbian_set extraargs "$args"
elif [ -f "$CMDLINE" ]; then
    # Raspberry Pi OS. Not on an image being built: pi-gen fills in the root partition's
    # id in cmdline.txt after this runs, so a copy saved now would make `undo` leave a
    # card that cannot boot.
    if [ -z "$IMAGE" ]; then
        [ -f "$CMDLINE.before-console" ] || $SUDO cp "$CMDLINE" "$CMDLINE.before-console"
        [ -f "$CONFIG.before-console" ] || $SUDO cp "$CONFIG" "$CONFIG.before-console"
    fi

    # cmdline.txt is a single line.
    line=$(tr -d '\n' <"$CMDLINE" | sed 's/console=tty1/console=tty3/')
    for word in quiet splash plymouth.ignore-serial-consoles loglevel=3 vt.global_cursor_default=0; do
        case " $line " in
            *" $word "*) ;;
            *) line="$line $word" ;;
        esac
    done
    if [ "$line" != "$(tr -d '\n' <"$CMDLINE")" ]; then
        echo "$line" | $SUDO tee "$CMDLINE" >/dev/null
    fi

    grep -q '^disable_splash=1' "$CONFIG" || echo 'disable_splash=1' | $SUDO tee -a "$CONFIG" >/dev/null
else
    echo "setup-pi.sh: neither $CMDLINE nor $ARMBIAN_ENV is here, so the boot is left as it is:" >&2
    echo "  its text shows on the TV before the menu does." >&2
fi

# --- the menu, started by the system instead of by logging in ---------------------
# The unit takes tty1 in place of the login prompt. Like the login prompt, it waits
# for the boot logo to finish first (plymouth-quit-wait): while the logo owns tty1 it
# eats the terminal's replies, and a service starting on tty1 then can hang the boot.
$SUDO tee "$UNITS/console.service" >/dev/null <<EOF
[Unit]
Description=Game console: the game menu on the TV
After=systemd-user-sessions.service plymouth-quit-wait.service getty@tty1.service
Conflicts=getty@tty1.service
# kiosk.service (used by ~/bench.sh) wants the same screen: starting one stops the other.
Conflicts=kiosk.service
Before=kiosk.service

[Service]
User=$USER
PAMName=login
WorkingDirectory=$HOME
TTYPath=/dev/tty1
TTYReset=yes
TTYVHangup=yes
StandardInput=tty-fail
UtmpIdentifier=tty1
UtmpMode=user
# Takes back an update whose menu did not start twice running (update-check.sh).
ExecStartPre=$UPDATE_CHECK
ExecStart=$LIVE/start-console.sh
# A session that fails (a menu that would not start) is started again.
Restart=on-failure
RestartSec=2
# "Exit to terminal" ends the session on its own; put the login prompt back then
# (but not when the service was stopped on purpose, or at shutdown, or after a failure).
ExecStopPost=+/bin/sh -c '[ "\$EXIT_CODE" = exited ] && [ "\$EXIT_STATUS" = 0 ] || exit 0; systemctl --no-block start getty@tty1.service'

[Install]
WantedBy=multi-user.target
EOF

# Starts as soon as the disk is up and reads in the background at idle priority, so the
# rest of boot gets the SD card first. Nothing waits for it.
$SUDO tee "$UNITS/console-preload.service" >/dev/null <<EOF
[Unit]
Description=Game console: load the menu into memory while the boot logo is showing
DefaultDependencies=no
After=local-fs.target
Conflicts=shutdown.target
Before=shutdown.target

[Service]
Type=simple
User=$USER
Nice=19
IOSchedulingClass=idle
ExecStart=$LIVE/preload.sh

[Install]
WantedBy=sysinit.target
EOF

# A button on header pins 5 and 6 as a standby switch (standby.py). It does nothing
# until /boot/firmware/config.txt makes the button a key, which is the owner's to add
# (menu/README.md, "A power button"): GPIO3 is also I2C's clock. It runs as root, from
# root's own copy, so the menu's user cannot change what it does.
$SUDO install -o root -g root -m 755 "$HERE/standby.py" "$STANDBY_HELPER"
$SUDO tee "$UNITS/console-standby.service" >/dev/null <<EOF
[Unit]
Description=Game console: a button on header pins 5 and 6 as a standby switch

[Service]
Environment=CONSOLE_USER=$USER CONSOLE_LIVE=$LIVE
ExecStart=/usr/bin/python3 $STANDBY_HELPER
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

live $SUDO systemctl daemon-reload
$SUDO systemctl enable console.service console-preload.service console-standby.service >/dev/null 2>&1
# Restarted, so a new standby.py takes effect (on an image it starts with the first boot).
live $SUDO systemctl restart console-standby.service

# --- Wi-Fi, from the menu's Wi-Fi screen (wifi.py) ----------------------------------
# NetworkManager asks for a password before an ordinary user may scan or join a network.
# The menu has no one to ask, so its user is allowed these, and nothing else.
$SUDO mkdir -p "$(dirname "$POLKIT_RULE")"
$SUDO tee "$POLKIT_RULE" >/dev/null <<RULE
// Game console: the menu's Wi-Fi screen scans for and joins networks as $USER, and a
// console with no network raises its own for a phone to join (wifi.py setup).
polkit.addRule(function(action, subject) {
    var allowed = [
        "org.freedesktop.NetworkManager.network-control",
        "org.freedesktop.NetworkManager.wifi.scan",
        "org.freedesktop.NetworkManager.settings.modify.system",
        "org.freedesktop.NetworkManager.enable-disable-wifi",
        "org.freedesktop.NetworkManager.wifi.share.protected",
        "org.freedesktop.NetworkManager.wifi.share.open"
    ];
    if (subject.user == "$USER" && allowed.indexOf(action.id) >= 0) {
        return polkit.Result.YES;
    }
});
RULE

# Helpers the menu runs as root, each with the one sudoers line that lends it to the
# menu's user. They are copied out of ~/console so that user cannot change what they do.
lend() {  # lend HELPER_SOURCE INSTALLED_PATH SUDOERS_FILE
    $SUDO install -o root -g root -m 755 "$1" "$2"
    rule=$(mktemp)
    echo "$USER ALL=(root) NOPASSWD: $2" >"$rule"
    if $SUDO visudo -cqf "$rule"; then
        $SUDO install -o root -g root -m 440 "$rule" "$3"
    fi
    rm -f "$rule"
}

# The country is set in the boot files, which takes root.
lend "$HERE/wifi-country.sh" "$COUNTRY_HELPER" "$SUDOERS"

# --- the SSH row of the system menu (ssh.sh) -----------------------------------------
lend "$HERE/ssh.sh" "$SSH_HELPER" "$SSH_SUDOERS"

# --- the time zone, from the first phone (timezone.sh) --------------------------------
lend "$HERE/timezone.sh" "$ZONE_HELPER" "$ZONE_SUDOERS"

# --- Bluetooth controllers (bluetooth.py): the radio is soft-blocked, and only root may
# unblock it. Pairing itself needs nothing more: bluez lets the console's user.
lend "$HERE/bluetooth-radio.sh" "$BT_HELPER" "$BT_SUDOERS"

# An Xbox Series pad pairs with bluez as it comes, and then does nothing: its light
# keeps blinking and it sends no button. The pad takes the pairing as unfinished until
# the console has sent its identity key, which bluez sends only with privacy on, and
# it wants to be heard every 7.5 to 11.25 ms where bluez offers 30 to 50. The settings
# go at the head of their sections, so one the owner sets further down still wins.
# (menu/README.md, "Which controllers work", has what was seen and where this is from.)
if [ -f "$BT_CONF" ]; then
    before=$(cksum <"$BT_CONF")
    $SUDO sed -i "/^$BEGIN\$/,/^$END\$/d" "$BT_CONF"
    for section in General LE; do
        grep -q "^\[$section\]" "$BT_CONF" || printf '\n[%s]\n' "$section" | $SUDO tee -a "$BT_CONF" >/dev/null
    done
    $SUDO sed -i \
        -e "/^\[General\]/a $BEGIN\nPrivacy = device\n$END" \
        -e "/^\[LE\]/a $BEGIN\nMinConnectionInterval = 7\nMaxConnectionInterval = 9\nConnectionLatency = 0\nConnectionSupervisionTimeout = 200\n$END" \
        "$BT_CONF"
    # bluez reads the file as it starts. On a running console it is started again, the
    # once the file changes: a wireless pad in use drops, and is back at a button.
    if [ "$(cksum <"$BT_CONF")" != "$before" ] && [ -d /run/systemd/system ]; then
        $SUDO systemctl try-restart bluetooth.service || true
    fi
fi

# --- updates (update.py, update-root.sh, update-check.sh) -----------------------------
# The root steps trust only root's copy of the key; the check is copied out of
# ~/console so a broken update cannot break it.
lend "$HERE/update-root.sh" "$UPDATE_HELPER" "$UPDATE_SUDOERS"
$SUDO install -d -o root -g root -m 755 "$(dirname "$UPDATE_SIGNERS")"
$SUDO install -o root -g root -m 644 "$HERE/release-signers" "$UPDATE_SIGNERS"
$SUDO install -o root -g root -m 755 "$HERE/update-check.sh" "$UPDATE_CHECK"

# --- the display the menu starts on (start-console.sh) ---------------------------------
case "${CONSOLE_DISPLAY:-}" in
    x11) echo x11 | $SUDO tee "$DISPLAY_FILE" >/dev/null ;;
    wayland) $SUDO rm -f "$DISPLAY_FILE" ;;
    "") ;;
    *) echo "setup-pi.sh: CONSOLE_DISPLAY is x11 or wayland, not \"$CONSOLE_DISPLAY\"" >&2; exit 2 ;;
esac

# --- virtual controllers, for phones on the gamepad page (vpad.py) -------------------
# /dev/uinput is root's alone. The console's user is in the `input` group, which
# already reads every keyboard and controller, so that group gets to make them too.
rule='KERNEL=="uinput", SUBSYSTEM=="misc", GROUP="input", MODE="0660", OPTIONS+="static_node=uinput"'
if [ "$(cat "$UINPUT_RULE" 2>/dev/null)" != "$rule" ]; then
    echo "$rule" | $SUDO tee "$UINPUT_RULE" >/dev/null
    live $SUDO modprobe uinput 2>/dev/null || true
    live $SUDO udevadm control --reload
    live $SUDO udevadm trigger --action=change --sysname-match=uinput
fi

# --- OS security updates (unattended-upgrades) ---------------------------------------
# Debian's security fixes only (not its point releases, not Raspberry Pi's archive, whose
# kernel and firmware a console should get in a release of its own), never a reboot, and
# not while a game runs: session.py leaves /run/user/UID/console-game-running then, and
# the day's run is skipped. menu/README.md has what an upgrade cost beside a game.
if ! dpkg -s unattended-upgrades >/dev/null 2>&1; then
    echo "Installing unattended-upgrades (Debian's security fixes)..."
    live $SUDO apt-get update -qq
    $SUDO env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends unattended-upgrades
fi
$SUDO tee "$APT_RULES" >/dev/null <<'APT'
// Game console: Debian's security fixes, and nothing else. #clear drops what
// 50unattended-upgrades lists before this file.
#clear Unattended-Upgrade::Origins-Pattern;
Unattended-Upgrade::Origins-Pattern {
        "origin=Debian,codename=${distro_codename}-security,label=Debian-Security";
};
Unattended-Upgrade::Automatic-Reboot "false";
Unattended-Upgrade::Remove-Unused-Kernel-Packages "false";
Unattended-Upgrade::Remove-Unused-Dependencies "false";
APT
$SUDO tee "$APT_DAILY" >/dev/null <<'APT'
// Game console: look for and install security fixes once a day.
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
APT
$SUDO mkdir -p "$(dirname "$APT_HOLD")"
$SUDO tee "$APT_HOLD" >/dev/null <<'UNIT'
# Game console: the day's upgrade waits for a day with no game running at its time,
# and runs at the lowest priority for the processor and the card.
[Service]
ExecCondition=/bin/sh -c '! ls /run/user/*/console-game-running >/dev/null 2>&1'
Nice=19
IOSchedulingClass=idle
UNIT
live $SUDO systemctl daemon-reload

# Quiet boot hides the text cursor on every screen. Show it again for anyone who logs
# in at the TV after "Exit to terminal".
strip_profile_block
cat >>"$HOME/.profile" <<EOF
$BEGIN
case \$(tty) in /dev/tty[0-9]*) printf '\\033[?25h' ;; esac
$END
EOF

chmod +x "$HERE/start-console.sh" "$HERE/session.py" "$HERE/preload.sh" "$HERE/wifi.py" "$HERE/vpad.py"
if [ -n "$IMAGE" ]; then
    chown "$USER:" "$HOME/.profile"
    echo "Console set up on the image, for $USER."
else
    echo "Console set up. Restart the Pi to see it from power-on:  sudo reboot"
fi
