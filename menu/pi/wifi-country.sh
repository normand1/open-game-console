#!/bin/sh
# Sets the console's Wi-Fi country and turns its radio on. Raspberry Pi OS keeps the
# radio off until a country is set, since each country allows its own channels.
#
# The menu's Wi-Fi screen runs this through sudo (wifi.py). setup-pi.sh copies it to
# /usr/local/sbin/console-wifi-country, owned by root, and lets the console's user run
# that copy, and only that, as root. It takes one argument: a two-letter country code.
set -eu

code=${1:-}
case "$code" in
    [A-Z][A-Z]) ;;
    *) echo "not a country code: $code" >&2; exit 2 ;;
esac
if ! grep -q "^$code	" /usr/share/zoneinfo/iso3166.tab; then
    echo "no such country: $code" >&2
    exit 2
fi

# Writes the country into the boot command line (cfg80211.ieee80211_regdom), applies it
# now where it can, and turns the radio on.
raspi-config nonint do_wifi_country "$code"
rfkill unblock wifi 2>/dev/null || true
nmcli radio wifi on
