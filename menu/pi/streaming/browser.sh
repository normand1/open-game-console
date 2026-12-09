#!/bin/sh
# Starts the console's web browser on one page, full screen, for a streaming service.
# A service's run.sh calls it from its own folder:
#
#   sh ../browser.sh ID URL [HOST...]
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
#
# HOSTs, if any are named, are the only places the browser opens a page: in its window
# or a new one, by a link or by the page's own doing. A page of another host is
# refused (Chromium says it "has been blocked by an extension"), and Home leaves it.
# The page may still fetch what it needs from anywhere (pictures, video, the player's
# own calls): only a whole page is refused. A HOST stands for its subdomains too. It
# is done by an extension made here in the service's profile (keep-in/), of one rule
# for Chromium's declarativeNetRequest, given to the browser at each start with no
# other extension beside it. YouTube Kids keeps to its own site so: its one link out
# leads to YouTube, which a console set for children leaves out.
set -eu

id=${1:?"browser.sh ID URL [HOST...]"}
url=${2:?"browser.sh ID URL [HOST...]"}
shift 2
for host in "$@"; do
  case "$host" in
    "" | *[!a-z0-9.-]* | .* | *. | *..*) echo "browser.sh: \"$host\" is not a host's name" >&2; exit 2 ;;
  esac
done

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

# The hosts a page is kept to, as above. Each start writes the extension again, so it
# is always the hosts named now. The rule that lets a host's pages through comes first
# (its priority is higher) and the one that refuses every other page second. Chrome's
# own builds stopped taking --load-extension in version 137, unless a feature puts it
# back; Chromium takes it as it always did, and is told the same in case.
features="Translate,MediaRouter"
keep=""
if [ $# -gt 0 ]; then
  keep=$profile/keep-in
  mkdir -p "$keep"
  hosts=""
  for host in "$@"; do hosts="$hosts${hosts:+, }\"$host\""; done
  cat >"$keep/manifest.json" <<MANIFEST
{
  "manifest_version": 3,
  "name": "Keep $id to its own pages",
  "version": "1",
  "description": "Written by the console's browser.sh at each start: pages open only on $*.",
  "permissions": ["declarativeNetRequest"],
  "declarative_net_request": {"rule_resources": [{"id": "keep-in", "enabled": true, "path": "rules.json"}]}
}
MANIFEST
  cat >"$keep/rules.json" <<RULES
[
  {"id": 1, "priority": 2, "action": {"type": "allow"},
   "condition": {"requestDomains": [$hosts], "resourceTypes": ["main_frame"]}},
  {"id": 2, "priority": 1, "action": {"type": "block"},
   "condition": {"resourceTypes": ["main_frame"]}}
]
RULES
  features="$features,DisableLoadExtensionCommandLineSwitch"
fi

# The extension's two flags, or none: set as the command's own words, so that a profile
# whose folder has a space in its name is still one word each.
if [ -n "$keep" ]; then
  set -- --load-extension="$keep" --disable-extensions-except="$keep"
fi

# shellcheck disable=SC2086  # $platform is one word, or none
exec "$browser" $platform --kiosk --user-data-dir="$profile" --user-agent="$agent" \
  --no-first-run --no-default-browser-check --noerrdialogs --hide-crash-restore-bubble \
  --disable-session-crashed-bubble --disable-notifications --password-store=basic \
  --disable-features="$features" --overscroll-history-navigation=0 --disable-pinch \
  --autoplay-policy=no-user-gesture-required --disk-cache-size=104857600 \
  "$@" ${CONSOLE_BROWSER_FLAGS:-} "$url"
