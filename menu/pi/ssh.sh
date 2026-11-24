#!/bin/sh
# Turns the console's SSH server on or off, for the SSH row of the menu's system menu
# (shown only while a keyboard is plugged in). Sessions already open stay open: the
# Debian unit stops only the listening server.
#
# setup-pi.sh copies this to /usr/local/sbin/console-ssh, owned by root, and lets the
# console's user run that copy, and only that, as root. It takes one argument.
set -eu

case "${1:-}" in
    on) systemctl enable --now ssh.service ;;
    off) systemctl disable --now ssh.service ;;
    *) echo "usage: console-ssh on|off" >&2; exit 2 ;;
esac
