#!/bin/sh
# Tests the Spawn tape's scripts with stand-ins for sudo, apt, dpkg, mpv and python3,
# so it needs no Pi, no network and no Mac:
#
#   sh pi/dev/test_stream.sh
#
# streaming/setup-stream.sh: the lines it says for the menu (the stages, their shares,
# a failure in words), that it downloads before it installs, that a console with the
# player is asked for nothing, and --remove. streaming/spawn/run.sh: what it starts.
# streaming/spawn/game.json: how it is played, what it needs, and that a console set
# for children leaves it out. The client itself is dev/test_stream_client.py. The real
# apt, the real player and a real Mac are tried on a console, not here.
set -u

HERE=$(cd "$(dirname "$0")/.." && pwd)
STREAMING=$HERE/streaming
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
BIN=$WORK/bin
mkdir -p "$BIN" "$WORK/home"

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

# The stand-ins. Each notes what it was asked in $ASKED. apt-get installs the player
# by putting an `mpv` beside the stand-ins, and takes it off again.
cat >"$BIN/sudo" <<'EOF2'
#!/bin/sh
if [ -n "${SUDO_REFUSES:-}" ]; then echo "sudo: a password is required" >&2; exit 1; fi
[ "$1" = "-n" ] && shift
[ "$1" = "env" ] && { shift; while [ "${1#*=}" != "$1" ]; do shift; done; }
exec "$@"
EOF2
cat >"$BIN/dpkg" <<'EOF2'
#!/bin/sh
echo "dpkg $*" >>"$ASKED"
EOF2
cat >"$BIN/apt-get" <<'EOF2'
#!/bin/sh
echo "apt-get $*" >>"$ASKED"
case " $* " in
  *" update "*) echo "Hit:1 http://deb.debian.org/debian trixie InRelease" ;;
  *" --download-only "*)
    [ "${APT_FAILS:-}" = "download" ] && { echo "E: Failed to fetch" >&2; exit 100; }
    echo "dlstatus:1:40.0:Retrieving mpv" ;;
  *" install "*)
    [ "${APT_FAILS:-}" = "install" ] && { echo "E: Sub-process /usr/bin/dpkg returned an error code (1)" >&2; exit 100; }
    [ "${APT_FAILS:-}" = "nothing" ] || cp "$(dirname "$0")/player-to-be" "$(dirname "$0")/mpv" ;;
  *" purge "*) rm -f "$(dirname "$0")/mpv" ;;
esac
EOF2
cat >"$BIN/player-to-be" <<'EOF2'
#!/bin/sh
echo "mpv v0.40.0 Copyright (c) 2000-2025 mpv/MPlayer/mplayer2 projects"
EOF2
# python3 notes how it was started, and from where.
cat >"$BIN/python3" <<'EOF2'
#!/bin/sh
{ echo "pwd=$(pwd)"; for word in "$@"; do echo "arg=$word"; done; } >"$STARTED"
EOF2
chmod +x "$BIN"/*

ASKED=$WORK/asked
STARTED=$WORK/started
export ASKED STARTED
# Only the stand-ins and the system's own tools. What a run is told goes first, as
# words (run NAME=VALUE sh ...): written before a function's name, sh would keep it.
run() { env PATH="$BIN:/usr/bin:/bin" HOME="$WORK/home" "$@"; }
setup() { run "$@" sh "$STREAMING/setup-stream.sh" >"$WORK/out" 2>&1 </dev/null; }

# ---------------------------------------------------------------- setup-stream.sh
: >"$ASKED"
setup CONSOLE_PROGRESS=1
check "a fetch for the menu ends well" [ $? -eq 0 ]
check "it says each stage's share of the wait first" [ "$(head -1 "$WORK/out")" = "@shares 15 45 35 5" ]
check "four stages, in order" [ "$(grep -c '^@progress [1-4] 4 ' "$WORK/out")" -eq 4 ]
check "the stages say what they do" sh -c "grep -qx '@progress 2 4 Downloading the player' '$WORK/out' && grep -qx '@progress 4 4 Checking that it is there' '$WORK/out'"
check "apt's own lines are asked for, and passed on" sh -c "grep -qF -- '-o APT::Status-Fd=1' '$ASKED' && grep -q '^dlstatus:' '$WORK/out'"
check "it downloads the player before it installs it" line_before "--download-only mpv" "install -y --no-install-recommends mpv" "$ASKED"
check "an install the power stopped is finished first" line_before "dpkg --configure -a" "apt-get" "$ASKED"
check "it waits for another apt and does not fail on its lock" has "DPkg::Lock::Timeout=120" "$ASKED"
check "only the player is asked for: nothing it merely recommends" sh -c "! grep '^apt-get' '$ASKED' | grep -v -e ' update$' -e '--no-install-recommends'"
check "the player is there, and it says which" has "player: mpv v0.40.0" "$WORK/out"
check "nothing failed" lacks "@failed" "$WORK/out"

: >"$ASKED"
setup CONSOLE_PROGRESS=1
check "with the player there, it ends well" [ $? -eq 0 ]
check "and asks apt for nothing" lacks "apt-get" "$ASKED"
check "in one stage" sh -c "[ \"\$(head -1 '$WORK/out')\" = '@shares 100' ] && grep -qx '@progress 1 1 Checking that it is there' '$WORK/out'"

: >"$ASKED"
run sh "$STREAMING/setup-stream.sh" --remove >"$WORK/out" 2>&1 </dev/null
check "--remove takes the player off, with what only it needed" has "purge -y --autoremove mpv" "$ASKED"
check "and says where the computers it was added to are kept" has ".config/console/stream.json" "$WORK/out"

for case in "APT_FAILS=download|@failed The player could not be downloaded. Is the console on a network?" \
  "APT_FAILS=install|@failed The player was downloaded, and could not be installed." \
  "APT_FAILS=nothing|@failed The player was installed, and is still not there to start." \
  "SUDO_REFUSES=1|@failed This console's user may not install programs"; do
  told=${case%%|*}
  setup CONSOLE_PROGRESS=1 "$told"
  check "$told: it fails" [ $? -ne 0 ]
  check "$told: and says why in words for the TV" has "${case#*|}" "$WORK/out"
done

setup
check "run by hand, it ends well" [ $? -eq 0 ]
check "and says its stages as words" has "[1 of 4] Fetching the list of programs" "$WORK/out"

# ------------------------------------------------------------------- spawn/run.sh
rm -f "$STARTED"
(cd "$STREAMING/spawn" && run sh run.sh --host 192.0.2.8) >"$WORK/out" 2>&1
check "the tape starts the console's side of the stream" has "arg=../stream_client.py" "$STARTED"
check "from its own folder" has "pwd=$STREAMING/spawn" "$STARTED"
check "with what it was given" sh -c "grep -qx 'arg=--host' '$STARTED' && grep -qx 'arg=192.0.2.8' '$STARTED'"
check "and that program is there" [ -s "$STREAMING/stream_client.py" ]

# ----------------------------------------------------------------- spawn/game.json
check "spawn: its game.json names a command, how it is played and what it needs" python3 - "$STREAMING/spawn/game.json" <<'EOF2'
import json, sys
entry = json.load(open(sys.argv[1]))
assert entry["title"] == "Spawn" and entry["command"] == "sh run.sh" and entry["streaming"] is True
# A page is chosen with a pointer, so phones open on the touchpad, with the gamepad a
# key away. The client reads the devices itself: no keys are pressed for it, which a
# keyboard plugged in would press twice. And it has no page of its own for phones.
assert entry["input"][0] == "mouse" and set(entry["input"]) == {"mouse", "pad", "keyboard"} and "keys" not in entry
needs = entry["needs"]
assert needs["program"] == "mpv" and needs["what"] and needs["about"] and needs["setup"] == "sh ../setup-stream.sh"
# It is not Spawn's own, and says so where the menu shows it.
assert "Not made by Spawn" in entry["description"] and "Home" in entry["info"]
EOF2
check "spawn: a console set for children leaves it out" \
  python3 -c 'import json, sys; assert json.load(open(sys.argv[1]))["children"] is False' "$STREAMING/spawn/game.json"
check "spawn: it has a label for its tape" [ -s "$STREAMING/spawn/cover.png" ]
check "spawn: the label is one the label script draws" grep -qF '"spawn": ("Spawn",' "$HERE/../art/make_streaming_art.py"

echo "$((ran - failed)) of $ran tests passed"
[ "$failed" -eq 0 ]
