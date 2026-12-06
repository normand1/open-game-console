#!/bin/sh
# Turns Get Games' Internet Archive source on, or off, on this console. It is off until
# someone runs this: most of the Archive's MS-DOS games are still under their makers'
# copyright, and the Archive's terms grant access "for scholarship and research
# purposes only" (store/README.md, "Internet Archive"). Run it as pi, on the console.
#
#   sh setup-archive.sh        DOSBox from apt (asks for sudo) and "archive": true in
#                              ~/store/config.json
#   sh setup-archive.sh --off  "archive": false. DOSBox stays.
#
# A phone does the same from Get Games: the Internet Archive is in its choice of
# sources, marked off, with what turning it on means and a button that runs this. Run
# by hand, Get Games reads config.json as it opens: close it and open it again.
set -eu

STORE=${STORE_HOME:-$HOME/store}

set_archive() {
  mkdir -p "$STORE"
  python3 -I - "$STORE/config.json" "$1" <<'EOF'
import json, os, sys
path, on = sys.argv[1], sys.argv[2] == "on"
try:
    with open(path) as handle:
        config = json.load(handle)
except FileNotFoundError:
    config = {}
config["archive"] = on
with open(path + ".part", "w") as handle:
    json.dump(config, handle, indent=1)
    handle.write("\n")
os.replace(path + ".part", path)
EOF
}

if [ "${1:-}" = "--off" ]; then
  set_archive off
  echo "archive: off. Close Get Games and open it again."
  exit 0
fi

# Get Games runs this too, for a phone that turns the source on: with no terminal, sudo
# must fail and not wait for a password. apt's lists first: a new card may have none.
if [ -t 0 ]; then SUDO="sudo"; else SUDO="sudo -n"; fi

# Each stage is said as it begins. For Get Games that is a line it reads
# ("@progress N M WORDS": stage N of M), to show on the phone that asked and on the TV;
# and apt is asked to say how far it is within a stage (APT::Status-Fd: "dlstatus:" and
# "pmstatus:" lines among its others). "@shares" is what part of the whole wait each
# stage is likely to be, in hundredths. setup-gog.sh does the same.
STAGES=1
SHARES="100"
if ! command -v dosbox >/dev/null 2>&1; then STAGES=4; SHARES="10 60 25 5"; fi
APT_SAYS=""
if [ -n "${GET_GAMES:-}" ]; then APT_SAYS="-o APT::Status-Fd=1"; echo "@shares $SHARES"; fi
stage() {
  if [ -n "${GET_GAMES:-}" ]; then echo "@progress $1 $STAGES $2"; else echo "[$1 of $STAGES] $2"; fi
}

if ! command -v dosbox >/dev/null 2>&1; then
  # Two minutes for whatever else has apt's lock, as a console looking for updates may.
  # shellcheck disable=SC2086  # the options are separate words
  {
    stage 1 "Fetching the list of programs"
    $SUDO apt-get -o DPkg::Lock::Timeout=120 $APT_SAYS update || echo "apt's lists could not be fetched: trying with those there are"
    stage 2 "Downloading DOSBox"
    $SUDO env DEBIAN_FRONTEND=noninteractive apt-get -o DPkg::Lock::Timeout=120 $APT_SAYS install -y --no-install-recommends --download-only dosbox
    stage 3 "Installing DOSBox"
    $SUDO env DEBIAN_FRONTEND=noninteractive apt-get -o DPkg::Lock::Timeout=120 $APT_SAYS install -y --no-install-recommends dosbox
  }
fi
stage "$STAGES" "Checking that it runs"
echo "dosbox: $(dosbox -version 2>&1 | grep -i version | head -1)"
set_archive on
if [ -n "${GET_GAMES:-}" ]; then  # Get Games ran this, and takes the source up as it is
  echo "archive: on"
else
  echo "archive: on. Close Get Games and open it again."
fi
