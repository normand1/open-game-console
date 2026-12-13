#!/bin/sh
# Fetches the web browser the console's streaming services play in: Chromium, from
# Raspberry Pi OS's own archive, with Raspberry Pi's settings for it and two fonts
# (11 packages and 180 MB to download on a Pi 5, 6 Dec 2026), or from Debian's on a
# system that is not Raspberry Pi OS. A console carries no browser until somebody
# wants one. Run it as pi, on the console:
#
#   sh setup-browser.sh           fetch it (asks for sudo)
#   sh setup-browser.sh --remove  take it off again, with what only it needed
#
# The menu runs this too, when OK is pressed on a streaming service with no browser
# to play in (launcher/fetch.gd, from "needs" in the service's game.json). It then
# sets CONSOLE_PROGRESS, and this says how far it is in lines the menu reads, as Get
# Games' setup scripts do (store/pi/setup-archive.sh): "@shares" for what part of the
# whole wait each stage is likely to be, "@progress N M WORDS" as a stage begins, apt's
# own "dlstatus:" and "pmstatus:" lines within one (APT::Status-Fd), and "@failed
# WORDS" for why it stopped, in words for the TV.
#
# Nothing here touches the graphics packages: Mesa is held on the image
# (os-image/README.md), and apt leaves a held package alone.
set -eu

# The fonts are for the words of pages: a console has none but the menu's own.
# rpi-chromium-mods is Raspberry Pi's settings for Chromium on its boards, in Raspberry
# Pi OS's archive alone (/etc/rpi-issue is that system's mark). On another system, an
# Orange Pi 5's Armbian, the browser is Debian's, as it comes.
PACKAGES="chromium fonts-liberation fonts-noto-color-emoji"
if [ -f "${CONSOLE_RPI_ISSUE:-/etc/rpi-issue}" ]; then PACKAGES="$PACKAGES rpi-chromium-mods"; fi

# With no terminal, sudo must fail and not wait for a password.
if [ -t 0 ]; then SUDO="sudo"; else SUDO="sudo -n"; fi
APT="apt-get -o DPkg::Lock::Timeout=120"

if [ "${1:-}" = "--remove" ]; then
  # shellcheck disable=SC2086  # the options and the packages are separate words
  $SUDO env DEBIAN_FRONTEND=noninteractive $APT purge -y --autoremove $PACKAGES
  echo "browser: removed. What a service kept (its sign-in) is in ~/.local/share/console-streaming."
  exit 0
fi

have() {
  command -v chromium >/dev/null 2>&1 || command -v chromium-browser >/dev/null 2>&1
}

STAGES=1
SHARES="100"
if ! have; then STAGES=4; SHARES="8 62 25 5"; fi
APT_SAYS=""
if [ -n "${CONSOLE_PROGRESS:-}" ]; then APT_SAYS="-o APT::Status-Fd=1"; echo "@shares $SHARES"; fi
stage() {
  if [ -n "${CONSOLE_PROGRESS:-}" ]; then echo "@progress $1 $STAGES $2"; else echo "[$1 of $STAGES] $2"; fi
}
fail() {
  if [ -n "${CONSOLE_PROGRESS:-}" ]; then echo "@failed $*"; else echo "setup-browser.sh: $*" >&2; fi
  exit 1
}

if ! have; then
  $SUDO true 2>/dev/null || fail "This console's user may not install programs: sudo wants a password."
  # shellcheck disable=SC2086  # the options and the packages are separate words
  {
    stage 1 "Fetching the list of programs"
    # An install the power stopped half-way (this one's, the time before) is finished
    # first: apt refuses to go on until it is.
    $SUDO env DEBIAN_FRONTEND=noninteractive dpkg --configure -a || true
    $SUDO $APT $APT_SAYS update || echo "apt's lists could not be fetched: trying with those there are"
    stage 2 "Downloading the browser"
    $SUDO env DEBIAN_FRONTEND=noninteractive $APT $APT_SAYS install -y --no-install-recommends --download-only $PACKAGES ||
      fail "The browser could not be downloaded. Is the console on a network?"
    stage 3 "Installing the browser"
    $SUDO env DEBIAN_FRONTEND=noninteractive $APT $APT_SAYS install -y --no-install-recommends $PACKAGES ||
      fail "The browser was downloaded, and could not be installed. The console's log has why."
  }
fi
stage "$STAGES" "Checking that it is there"
have || fail "The browser was installed, and is still not there to start."
browser=$(command -v chromium || command -v chromium-browser)
echo "browser: $("$browser" --product-version 2>/dev/null || echo "$browser")"
