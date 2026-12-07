#!/bin/sh
# Fetches Steam Link, Valve's app for Steam Remote Play, which the streaming service of
# that name starts (steam-link/): Valve's build for Raspberry Pi OS, checked against
# Valve's signature, into ~/.local/share/SteamLink, and the packages it runs with from
# Raspberry Pi OS's own archive (36 packages and 27 MB, then Valve's 30 MB, on a Pi 5
# on 6 Dec 2026). A console carries none of it until somebody wants it. Run it as pi,
# on the console:
#
#   sh setup-steam-link.sh           fetch it, or a newer one than it has (asks for
#                                    sudo when a package is missing)
#   sh setup-steam-link.sh --remove  take it off again, with what only it needed
#
# The menu runs this when OK is pressed on Steam Link with no app to start, as it runs
# setup-browser.sh for a service played in the browser (launcher/fetch.gd, from "needs"
# in the service's game.json), and it says how far it is in the same lines: "@shares",
# "@progress N M WORDS", apt's own "dlstatus:" and "pmstatus:", and "@failed WORDS".
# Valve's download is not apt's: it says how far it is in "pmstatus:" lines of its own,
# whose words the menu shows as they are.
#
# Where it comes from. Valve's app is not in the archive. Raspberry Pi's package
# `steamlink` is a launcher that fetches it from media.steampowered.com and checks it
# with Valve's key, which the launcher carries. This fetches the same file the same
# way, with the key from that launcher, and keeps it only when it is signed by the key
# whose fingerprint is KEY: Valve's, as the launcher carried it on 6 Dec 2026. The
# launcher's own first run is left out (steam-link/run.sh says why).
#
# The app goes in whole or not at all: it is unpacked beside where it goes, written to
# the card, and swapped in by rename. A power cut once left a copy unpacked by hand as
# 141 empty files, which started and did nothing.
#
# Nothing here touches the graphics packages: Mesa is held on the image
# (os-image/README.md), and apt leaves a held package alone. CONSOLE_OS_RELEASE names
# another file than /etc/os-release, for tests (dev/test_steam_link.sh).
set -eu

# The libraries Valve's app (1.4.5) needs that the image does not carry, by trixie's
# names, the image's. With them, `ldd` found nothing missing on a Pi 5.
LIBRARIES="libavcodec61 libavutil59 libmd4c0 libxcb-image0 libxcb-keysyms1 libxcb-shape0 libxcb-xinerama0"
PACKAGES="steamlink $LIBRARIES"
KEY=BA23DAE64102FBE0BB140CE5387C648A24C0E740
TOP=$HOME/.local/share/SteamLink  # where steam-link/run.sh, and its game.json, look
WORK=$HOME/.local/share/.SteamLink-fetch  # beside it, so the swap is a rename

# With no terminal, sudo must fail and not wait for a password.
if [ -t 0 ]; then SUDO="sudo"; else SUDO="sudo -n"; fi
APT="apt-get -o DPkg::Lock::Timeout=120"

installed() {
  dpkg-query -W -f='${Status}' "$1" 2>/dev/null | grep -q "install ok installed"
}

if [ "${1:-}" = "--remove" ]; then
  rm -rf "$TOP" "$WORK"
  # The libraries are marked as there for another package's sake, so apt's autoremove
  # takes only those that no other package needs.
  have=""
  for package in $LIBRARIES; do
    if installed "$package"; then have="$have $package"; fi
  done
  # shellcheck disable=SC2086  # the options and the packages are separate words
  if [ -n "$have" ]; then $SUDO apt-mark auto $have >/dev/null; fi
  # shellcheck disable=SC2086
  $SUDO env DEBIAN_FRONTEND=noninteractive $APT purge -y --autoremove steamlink
  echo "steam-link: removed. What it kept (its pairing with computers, its settings) is in"
  # shellcheck disable=SC2088  # the words name the folders, for a person to read
  echo "~/.local/share/Valve Corporation and ~/.config/Valve Corporation."
  exit 0
fi

missing=""
for package in $PACKAGES; do
  if ! installed "$package"; then missing="$missing $package"; fi
done

STAGES=2
SHARES="90 10"
if [ -n "$missing" ]; then STAGES=5; SHARES="10 30 20 35 5"; fi
APT_SAYS=""
if [ -n "${CONSOLE_PROGRESS:-}" ]; then APT_SAYS="-o APT::Status-Fd=1"; echo "@shares $SHARES"; fi
step=0
stage() {
  step=$((step + 1))
  if [ -n "${CONSOLE_PROGRESS:-}" ]; then echo "@progress $step $STAGES $1"; else echo "[$step of $STAGES] $1"; fi
}
fail() {
  if [ -n "${CONSOLE_PROGRESS:-}" ]; then echo "@failed $*"; else echo "setup-steam-link.sh: $*" >&2; fi
  exit 1
}
mb() {
  awk -v b="$1" 'BEGIN { printf "%.1f MB", b / 1048576 }'
}

if [ -n "$missing" ]; then
  $SUDO true 2>/dev/null || fail "This console's user may not install programs: sudo wants a password."
  # shellcheck disable=SC2086  # the options and the packages are separate words
  {
    stage "Fetching the list of programs"
    # An install the power stopped half-way is finished first: apt refuses to go on
    # until it is.
    $SUDO env DEBIAN_FRONTEND=noninteractive dpkg --configure -a || true
    $SUDO $APT $APT_SAYS update || echo "apt's lists could not be fetched: trying with those there are"
    stage "Downloading what Steam Link runs with"
    $SUDO env DEBIAN_FRONTEND=noninteractive $APT $APT_SAYS install -y --no-install-recommends --download-only $missing ||
      fail "What Steam Link runs with could not be downloaded. Is the console on a network?"
    stage "Installing what Steam Link runs with"
    $SUDO env DEBIAN_FRONTEND=noninteractive $APT $APT_SAYS install -y --no-install-recommends $missing ||
      fail "What Steam Link runs with was downloaded, and could not be installed. The console's log has why."
  }
fi

stage "Downloading Steam Link"
# Valve's address for this system, as Raspberry Pi's launcher makes it.
codename=$(sed -n 's/^VERSION_CODENAME=//p' "${CONSOLE_OS_RELEASE:-/etc/os-release}" 2>/dev/null | tr -d '"' | head -1)
arch=$(dpkg --print-architecture 2>/dev/null || true)
for word in "$codename" "$arch"; do
  case "$word" in
    "" | *[!a-z0-9]*) fail "Steam Link is made for Raspberry Pi OS, and this console's system could not be told." ;;
  esac
done
base="https://media.steampowered.com/steamlink/rpi/$codename/$arch"
latest=$(curl -fsSL --max-time 30 "$base/public_build.txt" 2>/dev/null | head -1 | tr -d '\r') || latest=""
case "$latest" in
  *[!A-Za-z0-9._/:-]*) latest="" ;;
  "$base"/steamlink-*.tar.gz) ;;
  *) latest="" ;;
esac
[ -n "$latest" ] || fail "Valve's server did not say which Steam Link to fetch. Is the console on a network?"

if [ -s "$TOP/bin/shell" ] && [ "$(cat "$TOP/.version" 2>/dev/null)" = "$latest" ]; then
  stage "Checking it"
  echo "steam-link: $(cat "$TOP/version.txt" 2>/dev/null || echo "$latest") is there, and is the newest"
  exit 0
fi

archive=${latest##*/}
umask 077  # as Valve's launcher keeps its files
rm -rf "$WORK"
mkdir -p "$WORK"
trap 'rm -rf "$WORK"' EXIT
size=$(curl -fsSIL --max-time 30 "$latest" 2>/dev/null | tr -d '\r' |
  awk 'tolower($1) == "content-length:" { n = $2 } END { print n + 0 }') || size=0
curl -fsSL --max-time 900 -o "$WORK/$archive" "$latest" 2>/dev/null &
fetching=$!
while kill -0 "$fetching" 2>/dev/null; do
  if [ -n "${CONSOLE_PROGRESS:-}" ] && [ "$size" -gt 0 ]; then
    have=0
    if [ -f "$WORK/$archive" ]; then have=$(wc -c <"$WORK/$archive" | tr -d ' '); fi
    echo "pmstatus:steam-link:$((${have:-0} * 100 / size)):$(mb "${have:-0}") of $(mb "$size")"
  fi
  sleep 1
done
wait "$fetching" || fail "Steam Link could not be downloaded. Is the console on a network?"
if [ -n "${CONSOLE_PROGRESS:-}" ] && [ "$size" -gt 0 ]; then
  echo "pmstatus:steam-link:100:$(mb "$size") of $(mb "$size")"
fi
curl -fsSL --max-time 60 -o "$WORK/$archive.sig" "$latest.sig" 2>/dev/null ||
  fail "Steam Link's signature could not be downloaded. Is the console on a network?"

stage "Checking it"
launcher=$(command -v steamlink || echo /usr/bin/steamlink)
mkdir -p "$WORK/gnupg"
sed -n '/BEGIN PGP PUBLIC KEY BLOCK/,/END PGP PUBLIC KEY BLOCK/p' "$launcher" 2>/dev/null >"$WORK/valve.asc" || true
[ -s "$WORK/valve.asc" ] || fail "Valve's key is not on this console, so Steam Link cannot be checked."
GNUPGHOME="$WORK/gnupg" gpg --batch --dearmor <"$WORK/valve.asc" >"$WORK/valve.gpg" 2>/dev/null ||
  fail "Valve's key could not be read, so Steam Link cannot be checked."
# gpgv says whose signature it found good, by the fingerprint of the signer's main key.
signer=$(GNUPGHOME="$WORK/gnupg" gpgv --status-fd 1 --keyring "$WORK/valve.gpg" "$WORK/$archive.sig" "$WORK/$archive" 2>/dev/null |
  awk '$1 == "[GNUPG:]" && $2 == "VALIDSIG" { print $NF }') || signer=""
[ "$signer" = "$KEY" ] || fail "Steam Link arrived, and is not as Valve signed it, so it was not kept."

mkdir "$WORK/unpacked"
tar -xzf "$WORK/$archive" -C "$WORK/unpacked" 2>/dev/null || fail "Steam Link could not be unpacked. Is the card full?"
new=$WORK/unpacked/steamlink
[ -s "$new/bin/shell" ] || fail "Steam Link was unpacked, and its program is not in it."
echo "$latest" >"$new/.version"
if command -v ldd >/dev/null 2>&1; then
  for qt in "$new"/Qt-*; do break; done
  lacking=$(LD_LIBRARY_PATH="$new/lib:$qt/lib" ldd "$new/bin/shell" "$qt/plugins/platforms/libqxcb.so" 2>/dev/null |
    awk '/not found/ { print $1 }' | sort -u | tr '\n' ' ')
  [ -z "$lacking" ] || fail "Steam Link needs libraries this console has not got: ${lacking% }."
fi

sync
rm -rf "$TOP.old"
if [ -e "$TOP" ]; then mv "$TOP" "$TOP.old"; fi
mv "$new" "$TOP"
sync
rm -rf "$TOP.old"
echo "steam-link: $(cat "$TOP/version.txt" 2>/dev/null || echo "$archive")"
