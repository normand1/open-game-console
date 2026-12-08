#!/bin/sh
# Fetches the player a stream from a computer is shown in (stream_client.py, which the
# Spawn tape starts): mpv, from Raspberry Pi OS's own archive (33 packages and 25 MB
# to download on a Pi 5, 8 Dec 2026). Raspberry Pi's build of it decodes HEVC with the
# board's own decoder. A console carries no player until somebody wants one. Run it as
# pi, on the console:
#
#   sh setup-stream.sh           fetch it (asks for sudo)
#   sh setup-stream.sh --remove  take it off again, with what only it needed
#
# The menu runs this too, when OK is pressed on a service that plays from a computer
# with no player to show it in (launcher/fetch.gd, from "needs" in the service's
# game.json). It then sets CONSOLE_PROGRESS, and this says how far it is in the lines
# setup-browser.sh says: "@shares", "@progress N M WORDS", apt's own "dlstatus:" and
# "pmstatus:", and "@failed WORDS" for why it stopped, in words for the TV.
#
# Nothing here touches the graphics packages: Mesa is held on the image
# (os-image/README.md), and apt leaves a held package alone.
set -eu

PACKAGES="mpv"

# With no terminal, sudo must fail and not wait for a password.
if [ -t 0 ]; then SUDO="sudo"; else SUDO="sudo -n"; fi
APT="apt-get -o DPkg::Lock::Timeout=120"

if [ "${1:-}" = "--remove" ]; then
  # shellcheck disable=SC2086  # the options and the packages are separate words
  $SUDO env DEBIAN_FRONTEND=noninteractive $APT purge -y --autoremove $PACKAGES
  echo "player: removed. The computers this console was added to are in ~/.config/console/stream.json."
  exit 0
fi

have() {
  command -v mpv >/dev/null 2>&1
}

STAGES=1
SHARES="100"
if ! have; then STAGES=4; SHARES="15 45 35 5"; fi
APT_SAYS=""
if [ -n "${CONSOLE_PROGRESS:-}" ]; then APT_SAYS="-o APT::Status-Fd=1"; echo "@shares $SHARES"; fi
stage() {
  if [ -n "${CONSOLE_PROGRESS:-}" ]; then echo "@progress $1 $STAGES $2"; else echo "[$1 of $STAGES] $2"; fi
}
fail() {
  if [ -n "${CONSOLE_PROGRESS:-}" ]; then echo "@failed $*"; else echo "setup-stream.sh: $*" >&2; fi
  exit 1
}

if ! have; then
  $SUDO true 2>/dev/null || fail "This console's user may not install programs: sudo wants a password."
  # shellcheck disable=SC2086  # the options and the packages are separate words
  {
    stage 1 "Fetching the list of programs"
    # An install the power stopped half-way is finished first: apt refuses to go on
    # until it is.
    $SUDO env DEBIAN_FRONTEND=noninteractive dpkg --configure -a || true
    $SUDO $APT $APT_SAYS update || echo "apt's lists could not be fetched: trying with those there are"
    stage 2 "Downloading the player"
    $SUDO env DEBIAN_FRONTEND=noninteractive $APT $APT_SAYS install -y --no-install-recommends --download-only $PACKAGES ||
      fail "The player could not be downloaded. Is the console on a network?"
    stage 3 "Installing the player"
    $SUDO env DEBIAN_FRONTEND=noninteractive $APT $APT_SAYS install -y --no-install-recommends $PACKAGES ||
      fail "The player was downloaded, and could not be installed. The console's log has why."
  }
fi
stage "$STAGES" "Checking that it is there"
have || fail "The player was installed, and is still not there to start."
echo "player: $(mpv --version 2>/dev/null | head -1 || echo mpv)"
