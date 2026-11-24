#!/bin/sh
# Turns the console's Bluetooth radio on or off. It is soft-blocked as Raspberry Pi OS
# starts, and only root may unblock it; systemd keeps the state through a restart, so a
# pad paired once comes back after a power-off.
#
# setup-pi.sh copies this to /usr/local/sbin/console-bluetooth, owned by root, and lets
# the console's user run that copy, and only that, as root. It takes one argument.
set -eu
case "${1:-}" in
    on) /usr/sbin/rfkill unblock bluetooth ;;
    off) /usr/sbin/rfkill block bluetooth ;;
    *) echo "usage: console-bluetooth on|off" >&2; exit 2 ;;
esac
