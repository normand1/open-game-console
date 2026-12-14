#!/bin/sh
# Sets the console's Wi-Fi country and turns its radio on. Raspberry Pi OS keeps the
# radio off until a country is set, since each country allows its own channels. An
# Orange Pi 5 has no radio of its own: there this is for a Wi-Fi adapter plugged in.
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
# now where it can, and turns the radio on. Raspberry Pi OS has a tool for all three.
# Armbian (an Orange Pi 5) makes its command line from the extraargs line of
# /boot/armbianEnv.txt, so the country goes there, in place of any it has. Orange Pi's
# own system (an Orange Pi 4 Pro) is made from Armbian and does the same from
# /boot/orangepiEnv.txt.
ENV=/boot/armbianEnv.txt
[ -f "$ENV" ] || [ ! -f /boot/orangepiEnv.txt ] || ENV=/boot/orangepiEnv.txt
if command -v raspi-config >/dev/null 2>&1; then
    raspi-config nonint do_wifi_country "$code"
elif [ -f "$ENV" ]; then
    args=$(sed -n 's/^extraargs=//p' "$ENV" | tail -n 1 |
        sed 's/ *cfg80211\.ieee80211_regdom=[A-Za-z0-9]*//g; s/^ *//')
    rest=$(grep -v '^extraargs=' "$ENV" || true)
    {
        [ -z "$rest" ] || printf '%s\n' "$rest"
        printf 'extraargs=%s\n' "${args:+$args }cfg80211.ieee80211_regdom=$code"
    } >"$ENV.part"
    mv "$ENV.part" "$ENV"
    iw reg set "$code" 2>/dev/null || true
else
    echo "this system has nowhere known to keep a Wi-Fi country" >&2
    exit 1
fi
rfkill unblock wifi 2>/dev/null || true
nmcli radio wifi on
