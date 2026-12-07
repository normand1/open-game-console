#!/bin/sh
# Tests Steam Link's scripts with stand-ins for sudo, apt, dpkg, curl, gpg, gpgv, ldd
# and Valve's app, so it needs no Pi, no network and no Steam:
#
#   sh pi/dev/test_steam_link.sh
#
# streaming/setup-steam-link.sh: the lines it says for the menu (the stages, their
# shares, a failure in words), that it asks apt only for what is missing and downloads
# before it installs, that it fetches the build Valve names for the system, that it
# keeps only what Valve's key signed and what has its program and libraries, that a
# failed fetch leaves the app there as it was, that a console with the newest is asked
# for nothing, and --remove. streaming/steam-link/run.sh: what the app is started with,
# and what it says with no app. streaming/steam-link/game.json: how it is played, what
# it needs, and that a console set for children leaves it out. Valve's real app, its
# real signature and the real apt are tried on a console, not here.
set -u

HERE=$(cd "$(dirname "$0")/.." && pwd)
STREAMING=$HERE/streaming
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
BIN=$WORK/bin
MEDIA=$WORK/media
mkdir -p "$BIN" "$WORK/home" "$WORK/installed" "$MEDIA"

ran=0
failed=0
check() {  # check WHAT COMMAND...: the command says whether it holds
  ran=$((ran + 1))
  what=$1
  shift
  if "$@" >/dev/null 2>&1; then echo "ok    $what"; else echo "FAIL  $what"; failed=$((failed + 1)); fi
}
has() { grep -qF -- "$1" "$2"; }
lacks() { ! grep -qF -- "$1" "$2"; }
line_before() { [ "$(grep -nF -- "$1" "$3" | head -1 | cut -d: -f1)" -lt "$(grep -nF -- "$2" "$3" | head -1 | cut -d: -f1)" ]; }

URL=https://media.steampowered.com/steamlink/rpi/trixie/arm64

# The stand-ins. Each notes what it was asked in $ASKED. A package is installed when
# $INSTALLED has a file of its name; apt-get installs by making one, and the launcher
# package puts a `steamlink` beside the stand-ins with a key block in it.
cat >"$BIN/sudo" <<'EOF'
#!/bin/sh
if [ -n "${SUDO_REFUSES:-}" ]; then echo "sudo: a password is required" >&2; exit 1; fi
[ "$1" = "-n" ] && shift
[ "$1" = "env" ] && { shift; while [ "${1#*=}" != "$1" ]; do shift; done; }
exec "$@"
EOF
cat >"$BIN/dpkg" <<'EOF'
#!/bin/sh
if [ "$1" = "--print-architecture" ]; then echo arm64; exit 0; fi
echo "dpkg $*" >>"$ASKED"
EOF
cat >"$BIN/dpkg-query" <<'EOF'
#!/bin/sh
for word in "$@"; do package=$word; done
if [ -e "$INSTALLED/$package" ]; then printf 'install ok installed'; else exit 1; fi
EOF
cat >"$BIN/apt-mark" <<'EOF'
#!/bin/sh
echo "apt-mark $*" >>"$ASKED"
EOF
cat >"$BIN/apt-get" <<'EOF'
#!/bin/sh
echo "apt-get $*" >>"$ASKED"
packages=""
for word in "$@"; do case "$word" in -* | *=* | update | install | purge) ;; *) packages="$packages $word" ;; esac; done
case " $* " in
  *" update "*) echo "Hit:1 http://deb.debian.org/debian trixie InRelease" ;;
  *" --download-only "*)
    [ "${APT_FAILS:-}" = "download" ] && { echo "E: Failed to fetch" >&2; exit 100; }
    echo "Get:1 http://deb.debian.org/debian trixie/main arm64 libavcodec61 arm64 7:7.1.5-0+deb13u1 [5,822 kB]" ;;
  *" install "*)
    [ "${APT_FAILS:-}" = "install" ] && { echo "E: Sub-process /usr/bin/dpkg returned an error code (1)" >&2; exit 100; }
    for package in $packages; do : >"$INSTALLED/$package"; done
    case " $packages " in *" steamlink "*) cp "$(dirname "$0")/launcher-to-be" "$(dirname "$0")/steamlink" ;; esac ;;
  *" purge "*)
    for package in $packages; do rm -f "$INSTALLED/$package"; done
    rm -f "$(dirname "$0")/steamlink" ;;
esac
EOF
cat >"$BIN/launcher-to-be" <<'EOF'
#!/bin/bash
# Raspberry Pi's launcher, as far as this test needs it: Valve's key, in its text.
cat <<__EOF__ >/dev/null
-----BEGIN PGP PUBLIC KEY BLOCK-----

mQENBFakeKeyForTheTest
-----END PGP PUBLIC KEY BLOCK-----
__EOF__
EOF
# curl serves $MEDIA for Valve's address, and fails on whatever CURL_FAILS names.
cat >"$BIN/curl" <<'EOF'
#!/bin/sh
out=""; head=""; url=""
while [ $# -gt 0 ]; do
  case "$1" in
    -o) out=$2; shift ;;
    -*I*) head=1 ;;
    -*) ;;
    *) url=$1 ;;
  esac
  shift
done
echo "curl $url${head:+ (head)}" >>"$ASKED"
case "$url" in https://media.steampowered.com/*) file=$MEDIA/${url#https://media.steampowered.com/} ;; *) exit 6 ;; esac
case "$url" in *"${CURL_FAILS:-no such thing}"*) exit 22 ;; esac
[ -f "$file" ] || exit 22
if [ -n "$head" ]; then printf 'HTTP/1.1 200 OK\r\nContent-Length: %s\r\n\r\n' "$(wc -c <"$file" | tr -d ' ')"; exit 0; fi
if [ -n "$out" ]; then cp "$file" "$out"; else cat "$file"; fi
EOF
cat >"$BIN/gpg" <<'EOF'
#!/bin/sh
echo "gpg $*" >>"$ASKED"
case " $* " in *" --dearmor "*) cat ;; *) exit 2 ;; esac
EOF
# gpgv finds the signature good, by Valve's key unless GPGV_KEY names another, or bad.
cat >"$BIN/gpgv" <<'EOF'
#!/bin/sh
echo "gpgv $*" >>"$ASKED"
[ "${GPGV_SAYS:-good}" = "bad" ] && { echo "[GNUPG:] BADSIG 387C648A24C0E740 Valve"; exit 1; }
key=${GPGV_KEY:-BA23DAE64102FBE0BB140CE5387C648A24C0E740}
echo "[GNUPG:] GOODSIG 387C648A24C0E740 Valve Steam Link Release Key"
echo "[GNUPG:] VALIDSIG $key 2025-10-27 1761602400 0 4 0 1 10 00 $key"
EOF
cat >"$BIN/ldd" <<'EOF'
#!/bin/sh
[ -n "${LDD_LACKS:-}" ] && printf '\t%s => not found\n' "$LDD_LACKS"
exit 0
EOF
chmod +x "$BIN"/*
printf 'PRETTY_NAME="Debian GNU/Linux 13 (trixie)"\nVERSION_CODENAME=trixie\n' >"$WORK/os-release"

# Valve's builds: an app whose program notes how it was started.
build() {  # build VERSION: puts Valve's build of that version on the stand-in server
  rm -rf "$WORK/build"
  mkdir -p "$WORK/build/steamlink/bin" "$WORK/build/steamlink/lib" "$WORK/build/steamlink/Qt-5.14.1/lib" \
    "$WORK/build/steamlink/Qt-5.14.1/plugins/platforms" "$MEDIA/steamlink/rpi/trixie/arm64"
  cat >"$WORK/build/steamlink/bin/shell" <<'APP'
#!/bin/sh
{ echo "pwd=$(pwd)"; env; echo "args=$*"; } >"$STARTED"
APP
  chmod +x "$WORK/build/steamlink/bin/shell"
  : >"$WORK/build/steamlink/Qt-5.14.1/plugins/platforms/libqxcb.so"
  echo "$1" >"$WORK/build/steamlink/version.txt"
  archive=steamlink-rpi-trixie-arm64-$1.tar.gz
  tar -czf "$MEDIA/steamlink/rpi/trixie/arm64/$archive" -C "$WORK/build" steamlink
  echo "signature" >"$MEDIA/steamlink/rpi/trixie/arm64/$archive.sig"
  echo "$URL/$archive" >"$MEDIA/steamlink/rpi/trixie/arm64/public_build.txt"
}

ASKED=$WORK/asked
STARTED=$WORK/started
INSTALLED=$WORK/installed
export ASKED STARTED INSTALLED MEDIA
APP=$WORK/home/.local/share/SteamLink
# Only the stand-ins and the system's own tools. What a run is told goes first, as
# words (run NAME=VALUE sh ...): written before a function's name, sh would keep it.
run() { env PATH="$BIN:/usr/bin:/bin" HOME="$WORK/home" CONSOLE_OS_RELEASE="$WORK/os-release" "$@"; }
setup() { run "$@" sh "$STREAMING/setup-steam-link.sh" >"$WORK/out" 2>&1 </dev/null; }

# ---------------------------------------------------------- setup-steam-link.sh
build 1.4.5.327
: >"$ASKED"
setup CONSOLE_PROGRESS=1
check "a fetch for the menu ends well" [ $? -eq 0 ]
check "it says each stage's share of the wait first" [ "$(head -1 "$WORK/out")" = "@shares 10 30 20 35 5" ]
check "five stages, in order" [ "$(grep -c '^@progress [1-5] 5 ' "$WORK/out")" -eq 5 ]
check "the stages say what they do" sh -c "grep -qx '@progress 4 5 Downloading Steam Link' '$WORK/out' && grep -qx '@progress 5 5 Checking it' '$WORK/out'"
check "apt's own lines are asked for" has "-o APT::Status-Fd=1" "$ASKED"
check "it downloads what it runs with before it installs it" line_before "--download-only" "install -y --no-install-recommends steamlink" "$ASKED"
check "every package it needs is asked for" has "install -y --no-install-recommends steamlink libavcodec61 libavutil59 libmd4c0 libxcb-image0 libxcb-keysyms1 libxcb-shape0 libxcb-xinerama0" "$ASKED"
check "it waits for another apt and does not fail on its lock" has "DPkg::Lock::Timeout=120" "$ASKED"
check "it asks Valve which build is the newest, for this system" has "curl $URL/public_build.txt" "$ASKED"
check "Valve's download says how far it is, in words of its own" grep -q '^pmstatus:steam-link:[0-9]*:.* MB of .* MB$' "$WORK/out"
check "the build is checked against the launcher's key" sh -c "grep -q '^gpgv --status-fd 1 --keyring .*/valve.gpg .*1.4.5.327.tar.gz.sig .*1.4.5.327.tar.gz$' '$ASKED'"
check "the app is in place" [ -x "$APP/bin/shell" ]
check "with the build it came from noted" [ "$(cat "$APP/version.txt" "$APP/.version")" = "1.4.5.327
$URL/steamlink-rpi-trixie-arm64-1.4.5.327.tar.gz" ]
check "nothing is left of the fetch" sh -c "[ ! -e '$WORK/home/.local/share/.SteamLink-fetch' ] && [ ! -e '$APP.old' ]"
check "nothing failed" lacks "@failed" "$WORK/out"

: >"$ASKED"
setup CONSOLE_PROGRESS=1
check "with the newest there, it ends well" [ $? -eq 0 ]
check "and asks apt for nothing, and downloads nothing" sh -c "! grep -q -e '^apt-get' -e 'tar.gz' '$ASKED'"
check "in two stages" sh -c "[ \"\$(head -1 '$WORK/out')\" = '@shares 90 10' ] && grep -qx '@progress 2 2 Checking it' '$WORK/out'"

build 1.4.6.100
setup CONSOLE_PROGRESS=1
check "a newer build on Valve's server is fetched" [ "$(cat "$APP/version.txt")" = "1.4.6.100" ]
check "in place of the old one, whole" sh -c "[ ! -e '$APP.old' ] && [ -x '$APP/bin/shell' ]"

rm -f "$INSTALLED/libmd4c0"
: >"$ASKED"
setup CONSOLE_PROGRESS=1
check "only the package that is missing is asked for" has "install -y --no-install-recommends libmd4c0" "$ASKED"
check "and not the ones there" lacks "libavcodec61" "$ASKED"

# What is not kept. Each leaves the app there as it was.
build 1.4.7.1
for case in "GPGV_SAYS=bad|is not as Valve signed it" \
  "GPGV_KEY=0000000000000000000000000000000000000000|is not as Valve signed it" \
  "LDD_LACKS=libavcodec.so.62|Steam Link needs libraries this console has not got: libavcodec.so.62." \
  "CURL_FAILS=1.4.7.1.tar.gz|@failed Steam Link could not be downloaded. Is the console on a network?" \
  "CURL_FAILS=.sig|@failed Steam Link's signature could not be downloaded." \
  "CURL_FAILS=public_build|@failed Valve's server did not say which Steam Link to fetch."; do
  told=${case%%|*}
  said=${case#*|}
  setup CONSOLE_PROGRESS=1 "$told"
  check "$told: it fails" [ $? -ne 0 ]
  check "$told: and says why in words for the TV" has "$said" "$WORK/out"
  check "$told: the app is there as it was" [ "$(cat "$APP/version.txt")" = "1.4.6.100" ]
  check "$told: and nothing is left of the fetch" [ ! -e "$WORK/home/.local/share/.SteamLink-fetch" ]
done

echo "https://media.steampowered.com/steamlink/rpi/trixie/arm64/../../../elsewhere/x.tar.gz" >"$MEDIA/steamlink/rpi/trixie/arm64/public_build.txt"
setup CONSOLE_PROGRESS=1
check "a build Valve's server names somewhere odd is not fetched" has "@failed Valve's server did not say which Steam Link to fetch." "$WORK/out"
echo "https://elsewhere.example/steamlink-rpi-trixie-arm64-9.tar.gz" >"$MEDIA/steamlink/rpi/trixie/arm64/public_build.txt"
setup CONSOLE_PROGRESS=1
check "nor one on another server" has "@failed Valve's server did not say which Steam Link to fetch." "$WORK/out"

printf 'PRETTY_NAME="Something"\n' >"$WORK/other-release"
setup CONSOLE_PROGRESS=1 CONSOLE_OS_RELEASE="$WORK/other-release"
check "a system that does not say its name is told so" has "@failed Steam Link is made for Raspberry Pi OS" "$WORK/out"

build 1.4.7.1
rm -f "$BIN/steamlink"
setup CONSOLE_PROGRESS=1
check "with no launcher, there is no key, and nothing is kept" has "@failed Valve's key is not on this console" "$WORK/out"

rm -f "$INSTALLED"/*
for case in "APT_FAILS=download|@failed What Steam Link runs with could not be downloaded. Is the console on a network?" \
  "APT_FAILS=install|@failed What Steam Link runs with was downloaded, and could not be installed." \
  "SUDO_REFUSES=1|@failed This console's user may not install programs"; do
  told=${case%%|*}
  setup CONSOLE_PROGRESS=1 "$told"
  check "$told: it fails, and says why in words for the TV" has "${case#*|}" "$WORK/out"
done

build 1.4.5.327
setup
check "run by hand, it ends well" [ $? -eq 0 ]
check "and says its stages as words" has "[1 of 5] Fetching the list of programs" "$WORK/out"

mkdir -p "$WORK/home/.local/share/Valve Corporation/SteamLink"
: >"$WORK/home/.local/share/Valve Corporation/SteamLink/paired_steamid.txt"
: >"$ASKED"
run sh "$STREAMING/setup-steam-link.sh" --remove >"$WORK/out" 2>&1 </dev/null
check "--remove takes the app off" [ ! -e "$APP" ]
check "and the launcher" has "purge -y --autoremove steamlink" "$ASKED"
check "and leaves the libraries to apt, to take if nothing else needs them" \
  has "apt-mark auto libavcodec61 libavutil59 libmd4c0 libxcb-image0 libxcb-keysyms1 libxcb-shape0 libxcb-xinerama0" "$ASKED"
check "and keeps the pairing, saying where it is" sh -c "[ -e '$WORK/home/.local/share/Valve Corporation/SteamLink/paired_steamid.txt' ] && grep -qF 'Valve Corporation' '$WORK/out'"

# ------------------------------------------------------------------ steam-link/run.sh
rm -f "$STARTED"
(cd "$STREAMING/steam-link" && run sh run.sh) >"$WORK/out" 2>&1
check "with no app it stops as a program that is not there does" [ $? -eq 127 ]
check "and says how it is fetched" has "setup-steam-link.sh fetches it" "$WORK/out"

setup
mkdir -p "$APP/.tmp" && : >"$APP/.tmp/left-over"
(cd "$STREAMING/steam-link" && run LD_LIBRARY_PATH=/before sh run.sh --one two) >"$WORK/out" 2>&1
check "the app is started" [ -s "$STARTED" ]
check "from its own folder" has "pwd=$APP" "$STARTED"
check "with what it was given" has "args=--one two" "$STARTED"
check "with its own libraries and Qt's first" has "LD_LIBRARY_PATH=$APP/lib:$APP/Qt-5.14.1/lib:/before" "$STARTED"
check "and Qt's plugins" has "QT_PLUGIN_PATH=$APP/Qt-5.14.1/plugins" "$STARTED"
check "drawing its menus through Xwayland" has "QT_QPA_PLATFORM=xcb" "$STARTED"
check "with Valve's own layouts of controllers" has "SDL_GAMECONTROLLERCONFIG_FILE=$WORK/home/.local/share/Valve Corporation/SteamLink/controller_map.txt" "$STARTED"
check "and a folder of its own for what it leaves, emptied first" sh -c "grep -qxF 'TMPDIR=$APP/.tmp' '$STARTED' && [ ! -e '$APP/.tmp/left-over' ]"

# ----------------------------------------------------------- steam-link/game.json
check "steam-link: its game.json names a command, how it is played and what it needs" python3 - "$STREAMING/steam-link/game.json" <<'EOF'
import json, sys
entry = json.load(open(sys.argv[1]))
assert entry["title"] == "Steam Link" and entry["command"] == "sh run.sh" and entry["streaming"] is True
# The app reads the pad itself, as an Xbox 360 pad: phones open on the gamepad, and no
# keys are pressed for it, which a controller plugged in would press twice.
assert entry["input"][0] == "pad" and "keys" not in entry
needs = entry["needs"]
assert needs["program"] == "~/.local/share/SteamLink/bin/shell"
assert needs["what"] and needs["about"] and needs["setup"] == "sh ../setup-steam-link.sh"
EOF
check "steam-link: a console set for children leaves it out" \
  python3 -c 'import json, sys; assert json.load(open(sys.argv[1]))["children"] is False' "$STREAMING/steam-link/game.json"
check "steam-link: it has a label for its tape" [ -s "$STREAMING/steam-link/cover.png" ]

echo "$((ran - failed)) of $ran tests passed"
[ "$failed" -eq 0 ]
