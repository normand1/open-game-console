#!/bin/sh
# Sets the console's time zone. The menu runs this once, with the zone the first phone
# to reach its remote is set to (launcher.gd), so the clock and the Wi-Fi screen's
# guess at the country are the household's, not the image's default.
#
# setup-pi.sh copies this to /usr/local/sbin/console-timezone, owned by root, and lets
# the console's user run that copy, and only that, as root. It takes one argument: a
# zone's name, such as America/Chicago, which must name a file under
# /usr/share/zoneinfo.
set -eu

zone=${1:-}
case "$zone" in
    "" | /* | *..* | *//* | */) echo "not a time zone: $zone" >&2; exit 2 ;;
esac
if ! printf '%s' "$zone" | grep -Eq '^[A-Za-z0-9_+-]+(/[A-Za-z0-9_+-]+)*$'; then
    echo "not a time zone: $zone" >&2
    exit 2
fi
file=$(realpath -e "/usr/share/zoneinfo/$zone" 2>/dev/null) || { echo "no such time zone: $zone" >&2; exit 2; }
case "$file" in
    /usr/share/zoneinfo/*) ;;
    *) echo "not a time zone: $zone" >&2; exit 2 ;;
esac
[ -f "$file" ] || { echo "no such time zone: $zone" >&2; exit 2; }

timedatectl set-timezone "$zone"
