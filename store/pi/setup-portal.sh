#!/bin/sh
# Fetches what the console plays the games a computer sends it with (store/README.md,
# "From a computer"). Nothing of these is on the SD card image: the receiver runs this
# the first time a game of either kind arrives, and a console's owner can by hand, as
# pi, on the console.
#
#   sh setup-portal.sh roms   RetroArch and the cores for the consoles whose ROMs it
#                             plays, from Debian (asks for sudo: about 230 MB, most of
#                             it RetroArch's own pictures and fonts, which Debian's
#                             package will not go without), and libretro's profiles for
#                             gamepads, into ~/store/runtimes/retroarch-profiles
#   sh setup-portal.sh gog    DOSBox, ScummVM and innoextract, as setup-gog.sh fetches
#                             them, for a GOG installer sent from a computer. The GOG
#                             source of Get Games, which signs in to an account, is left
#                             as it was: on or off.
set -eu

STORE=${STORE_HOME:-$HOME/store}
HERE=$(dirname "$(readlink -f "$0")")
# The receiver runs this with no terminal: sudo must then fail and not wait for a
# password (the console's user needs none on a card made by os-image/build.sh).
if [ -t 0 ]; then SUDO="sudo"; else SUDO="sudo -n"; fi

# Each stage is said as it begins, as setup-gog.sh says its own. For the receiver that
# is a line it reads ("@progress N M WORDS": stage N of M), to show on the computer
# that sent the game and on the TV; apt is asked to say how far it is within a stage
# (APT::Status-Fd: "dlstatus:" and "pmstatus:" lines among its others); and "@shares"
# says what part of the whole wait each stage is likely to be, in hundredths, for the
# bar that shows the whole. The shares here are a guess: no console has run this yet.
STAGES=1
APT_SAYS=""
if [ -n "${PORTAL:-}" ]; then APT_SAYS="-o APT::Status-Fd=1"; fi
stage() {
  if [ -n "${PORTAL:-}" ]; then echo "@progress $1 $STAGES $2"; else echo "[$1 of $STAGES] $2"; fi
}

# The cores are roms.py's SYSTEMS: a core added there is added here.
PACKAGES="retroarch libretro-nestopia libretro-snes9x libretro-gambatte libretro-mgba libretro-genesisplusgx"
# libretro's gamepad profiles (MIT), at the version of Debian 13's RetroArch: by these
# RetroArch knows which button of a controller is which. Debian does not package them.
# Any other file is refused.
PROFILES_VERSION=1.20.0
PROFILES_COMMIT=e7881a84d9a5fc1569f6d50f675dce7fdd7a0480
PROFILES_URL=https://github.com/libretro/retroarch-joypad-autoconfig/archive/$PROFILES_COMMIT.tar.gz
PROFILES_SHA256=eb625512b195543417b5e01c731920417b99b2f3d02de2f4ddd42c045d0bac23

roms() {
  MISSING=""
  for PACKAGE in $PACKAGES; do
    dpkg -s "$PACKAGE" >/dev/null 2>&1 || MISSING="$MISSING $PACKAGE"
  done
  if [ -n "$MISSING" ]; then
    STAGES=4
    if [ -n "${PORTAL:-}" ]; then echo "@shares 4 55 35 6"; fi
    # Two minutes for whatever else has apt's lock, as a console looking for updates may.
    # Downloading is a stage of its own, since it is most of the wait.
    # shellcheck disable=SC2086  # the options and the names are separate words
    {
      stage 1 "Fetching the list of programs"
      $SUDO apt-get -o DPkg::Lock::Timeout=120 $APT_SAYS update || echo "apt's lists could not be fetched: trying with those there are"
      stage 2 "Downloading RetroArch and its cores"
      $SUDO env DEBIAN_FRONTEND=noninteractive apt-get -o DPkg::Lock::Timeout=120 $APT_SAYS install -y --no-install-recommends --download-only $MISSING
      stage 3 "Installing RetroArch and its cores"
      $SUDO env DEBIAN_FRONTEND=noninteractive apt-get -o DPkg::Lock::Timeout=120 $APT_SAYS install -y --no-install-recommends $MISSING
    }
  fi
  stage "$STAGES" "Fetching the profiles for gamepads"
  echo "retroarch: $(retroarch --version 2>&1 | head -1)"

  # The profiles: RetroArch reads the folder named for its gamepad driver, udev. The
  # console's own profile for the pad a phone is (roms.py writes it there) stands in
  # for libretro's of the same pad. Without these, phones and Xbox 360 pads still play.
  TO=$STORE/runtimes/retroarch-profiles/udev
  MARK=$TO/.libretro-$PROFILES_COMMIT
  if [ ! -f "$MARK" ]; then
    NEW=$(mktemp -d "${TMPDIR:-/tmp}/console-profiles.XXXXXX")
    trap 'rm -rf "$NEW"' EXIT
    if curl -fsSL -o "$NEW/profiles.tar.gz" "$PROFILES_URL"; then
      SUM=$(sha256sum "$NEW/profiles.tar.gz" | cut -d' ' -f1)
      if [ "$SUM" = "$PROFILES_SHA256" ]; then
        mkdir -p "$NEW/out" "$TO"
        tar -xzf "$NEW/profiles.tar.gz" -C "$NEW/out" --strip-components=1 \
          "retroarch-joypad-autoconfig-$PROFILES_COMMIT/udev" "retroarch-joypad-autoconfig-$PROFILES_COMMIT/COPYING"
        rm -f "$NEW/out/udev/Microsoft X-Box 360 pad.cfg"
        find "$NEW/out/udev" -maxdepth 1 -type f -name '*.cfg' -exec cp {} "$TO/" \;
        cp "$NEW/out/COPYING" "$TO/LICENSE-libretro-profiles"
        rm -f "$TO"/.libretro-*
        : >"$MARK"
        echo "gamepad profiles: libretro's $PROFILES_VERSION ($(find "$TO" -name '*.cfg' | wc -l | tr -d ' ') in all)"
      else
        echo "gamepad profiles: refused the download. Its sha256 is $SUM, and the tested one's is $PROFILES_SHA256." >&2
      fi
    else
      echo "gamepad profiles: could not be fetched. Phones and Xbox 360 pads play without them."
    fi
  else
    echo "gamepad profiles: libretro's $PROFILES_VERSION, already here"
  fi
  echo "roms: ready"
}

# Whether Get Games' GOG source is on now: "true", "false" or "unset".
gog_source() {
  python3 -I - "$STORE/config.json" <<'EOF'
import json, sys
try:
    with open(sys.argv[1]) as handle:
        config = json.load(handle)
except (OSError, ValueError):
    config = {}
value = config.get("gog") if isinstance(config, dict) else None
print("true" if value is True else "false" if value is False else "unset")
EOF
}

put_gog_source() {
  python3 -I - "$STORE/config.json" "$1" <<'EOF'
import json, os, sys
path, was = sys.argv[1], sys.argv[2]
try:
    with open(path) as handle:
        config = json.load(handle)
except (OSError, ValueError):
    sys.exit(0)
if not isinstance(config, dict):
    sys.exit(0)
if was == "unset":
    config.pop("gog", None)
else:
    config["gog"] = was == "true"
with open(path + ".part", "w") as handle:
    json.dump(config, handle, indent=1)
    handle.write("\n")
os.replace(path + ".part", path)
EOF
}

gog() {
  # setup-gog.sh is the one place that knows which programs, and which innoextract. It
  # ends by turning the GOG source on, which nobody asked for here: that is put back.
  WAS=$(gog_source)
  trap 'put_gog_source "$WAS"' EXIT
  # Run for the receiver, it says its stages as it says them for Get Games.
  if [ -n "${PORTAL:-}" ]; then GET_GAMES=1 sh "$HERE/setup-gog.sh"; else sh "$HERE/setup-gog.sh"; fi
  put_gog_source "$WAS"
  trap - EXIT
  echo "gog installers: ready (the GOG source is as it was: $WAS)"
}

case "${1:-}" in
  roms) roms ;;
  gog) gog ;;
  *)
    echo "usage: sh setup-portal.sh roms|gog" >&2
    exit 2
    ;;
esac
