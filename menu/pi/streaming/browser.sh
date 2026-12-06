#!/bin/sh
# Starts the console's web browser on one page, full screen, for a streaming service.
# A service's run.sh calls it from its own folder:
#
#   sh ../browser.sh ID URL
#
# ID names the service, and the folder it keeps its own profile in: its sign-in, its
# cookies and its cache (~/.local/share/console-streaming/ID, or under
# CONSOLE_STREAMING_HOME). A factory reset erases them all (../reset.py).
#
# The browser is Chromium, fetched by setup-browser.sh the first time a service is
# started (the menu asks first). It is given the whole screen under the console's
# compositor and no way to another page: no address bar, no tabs, no first-run
# questions. The page is left with the console's way out of any game, Home held on a
# gamepad: session.py stops the browser, which is why its mark of a clean exit is put
# right here before each start. Otherwise it would open on "Restore pages?".
set -eu

id=${1:?"browser.sh ID URL"}
url=${2:?"browser.sh ID URL"}

browser=$(command -v chromium || command -v chromium-browser || true)
if [ -z "$browser" ]; then
  echo "browser.sh: no browser on this console. sh $(dirname "$0")/setup-browser.sh fetches one." >&2
  exit 127
fi

profile=${CONSOLE_STREAMING_HOME:-$HOME/.local/share/console-streaming}/$id
mkdir -p "$profile"
prefs=$profile/Default/Preferences
if [ -f "$prefs" ]; then
  sed -i.bak -e 's/"exited_cleanly":false/"exited_cleanly":true/' \
    -e 's/"exit_type":"[^"]*"/"exit_type":"Normal"/' "$prefs" && rm -f "$prefs.bak"
fi

# What the browser says it is: itself, on the board it is on. Chromium says "Linux
# x86_64" on every Linux; the true word matters to YouTube, which gives its page for
# TVs to a browser on an ARM board and sends one on a desktop to its other site (seen
# from a Mac on 6 Dec 2026, with no TV's name in the words).
version=$("$browser" --product-version 2>/dev/null | head -1 | cut -d. -f1)
case "$version" in "" | *[!0-9]*) version=140 ;; esac  # no number: a browser that did not say
agent="Mozilla/5.0 (X11; Linux $(uname -m)) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/$version.0.0.0 Safari/537.36"

# Under the console's compositor (cage) the one window has the screen. Elsewhere, such
# as a desk with X11, Chromium finds its own way.
platform=""
if [ -n "${WAYLAND_DISPLAY:-}" ]; then platform="--ozone-platform=wayland"; fi

# shellcheck disable=SC2086  # $platform is one word, or none
exec "$browser" $platform --kiosk --user-data-dir="$profile" --user-agent="$agent" \
  --no-first-run --no-default-browser-check --noerrdialogs --hide-crash-restore-bubble \
  --disable-session-crashed-bubble --disable-notifications --password-store=basic \
  --disable-features=Translate,MediaRouter --overscroll-history-navigation=0 --disable-pinch \
  --autoplay-policy=no-user-gesture-required --disk-cache-size=104857600 \
  ${CONSOLE_BROWSER_FLAGS:-} "$url"
