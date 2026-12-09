#!/bin/sh
# Tests the streaming services' scripts with stand-ins for sudo, apt-get, dpkg and the
# browser, so it needs no Pi, no network and no browser:
#
#   sh pi/dev/test_streaming.sh
#
# streaming/setup-browser.sh: the lines it says for the menu (the stages, their shares,
# a failure in words), that it downloads before it installs, that a console with a
# browser is asked for nothing, and --remove. streaming/browser.sh: what the browser is
# started with (the page, a profile for the service, the board's own name in what it
# says it is), the mark of a clean exit put right, and what it says with no browser.
# streaming/*/game.json: each service played in the browser names a command, how it is
# played and what it needs (Steam Link's are in test_steam_link.sh). The real apt and
# the real Chromium are tried on a console, not here.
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

# The stand-ins. Each notes what it was asked in $WORK/asked. apt-get "installs" the
# browser by putting a chromium beside itself, unless told to fail (APT_FAILS names
# the step: download or install).
cat >"$BIN/sudo" <<'EOF'
#!/bin/sh
if [ -n "${SUDO_REFUSES:-}" ]; then echo "sudo: a password is required" >&2; exit 1; fi
[ "$1" = "-n" ] && shift
[ "$1" = "env" ] && { shift; while [ "${1#*=}" != "$1" ]; do shift; done; }
exec "$@"
EOF
cat >"$BIN/dpkg" <<'EOF'
#!/bin/sh
echo "dpkg $*" >>"$ASKED"
EOF
cat >"$BIN/apt-get" <<'EOF'
#!/bin/sh
echo "apt-get $*" >>"$ASKED"
case " $* " in
  *" update "*) echo "Hit:1 http://deb.debian.org/debian trixie InRelease" ;;
  *" --download-only "*)
    [ "${APT_FAILS:-}" = "download" ] && { echo "E: Failed to fetch" >&2; exit 100; }
    echo "Get:1 http://archive.raspberrypi.com/debian trixie/main arm64 chromium arm64 1:156.0.8078.129-1~deb13u1+rpt1 [98.2 MB]"
    case " $* " in *" APT::Status-Fd=1 "*) echo "dlstatus:1:50.0000:Retrieving file 1 of 11 (20s remaining)" ;; esac ;;
  *" install "*)
    [ "${APT_FAILS:-}" = "install" ] && { echo "E: Sub-process /usr/bin/dpkg returned an error code (1)" >&2; exit 100; }
    case " $* " in *" APT::Status-Fd=1 "*) echo "pmstatus:chromium:40.0000:Unpacking chromium (arm64)" ;; esac
    cp "$(dirname "$0")/browser-to-be" "$(dirname "$0")/chromium" ;;
  *" purge "*) rm -f "$(dirname "$0")/chromium" ;;
esac
EOF
cat >"$BIN/browser-to-be" <<'EOF'
#!/bin/sh
if [ "${1:-}" = "--product-version" ]; then echo "156.0.8078.129"; exit 0; fi
for word in "$@"; do echo "$word"; done >"$STARTED"
EOF
cat >"$BIN/uname" <<'EOF'
#!/bin/sh
echo aarch64
EOF
chmod +x "$BIN"/*

ASKED=$WORK/asked
STARTED=$WORK/started
export ASKED STARTED
# Only the stand-ins and the system's own tools: a browser of this machine's is not found.
# What a run is told goes first, as words (run NAME=VALUE sh ...): written before a
# function's name, sh would keep it for every run after.
run() { env PATH="$BIN:/usr/bin:/bin" HOME="$WORK/home" "$@"; }

# ------------------------------------------------------------- setup-browser.sh
: >"$ASKED"
run CONSOLE_PROGRESS=1 sh "$STREAMING/setup-browser.sh" >"$WORK/out" 2>&1 </dev/null
check "a fetch for the menu ends well" [ $? -eq 0 ]
check "it says each stage's share of the wait first" [ "$(head -1 "$WORK/out")" = "@shares 8 62 25 5" ]
check "four stages, in order" [ "$(grep -c '^@progress [1-4] 4 ' "$WORK/out")" -eq 4 ]
check "the download is a stage of its own, before the install" line_before "@progress 2 4 Downloading" "@progress 3 4 Installing" "$WORK/out"
check "apt is asked to download first, and to install after" line_before "--download-only" "install -y --no-install-recommends chromium" "$ASKED"
check "it finishes an install the power stopped, before asking apt" line_before "dpkg --configure -a" "apt-get" "$ASKED"
check "apt's own progress goes to the menu" has "dlstatus:1:50.0000" "$WORK/out"
check "nothing it was not asked for is installed" has "--no-install-recommends" "$ASKED"
check "it waits for another apt and does not fail on its lock" has "DPkg::Lock::Timeout=120" "$ASKED"
check "it ends by saying which browser is there" has "browser: 156.0.8078.129" "$WORK/out"
check "and the browser is there" [ -x "$BIN/chromium" ]

: >"$ASKED"
run CONSOLE_PROGRESS=1 sh "$STREAMING/setup-browser.sh" >"$WORK/out" 2>&1 </dev/null
check "with a browser already there: one stage" [ "$(head -2 "$WORK/out" | tr '\n' '|')" = "@shares 100|@progress 1 1 Checking that it is there|" ]
check "and nothing is asked of apt" [ ! -s "$ASKED" ]

run sh "$STREAMING/setup-browser.sh" --remove >"$WORK/out" 2>&1 </dev/null
check "--remove takes it off again" [ ! -e "$BIN/chromium" ]
check "and says where a service's sign-in is kept" has "console-streaming" "$WORK/out"

run APT_FAILS=download CONSOLE_PROGRESS=1 sh "$STREAMING/setup-browser.sh" >"$WORK/out" 2>&1 </dev/null
check "a download that fails ends badly" [ $? -ne 0 ]
check "and says why in words for the TV" has "@failed The browser could not be downloaded. Is the console on a network?" "$WORK/out"
check "with nothing installed" lacks "@progress 3 4" "$WORK/out"

run APT_FAILS=install CONSOLE_PROGRESS=1 sh "$STREAMING/setup-browser.sh" >"$WORK/out" 2>&1 </dev/null
check "an install that fails says so" has "@failed The browser was downloaded, and could not be installed." "$WORK/out"

run SUDO_REFUSES=1 CONSOLE_PROGRESS=1 sh "$STREAMING/setup-browser.sh" >"$WORK/out" 2>&1 </dev/null
check "a console whose user may not install programs is told so" has "@failed This console's user may not install programs" "$WORK/out"

run sh "$STREAMING/setup-browser.sh" >"$WORK/out" 2>&1 </dev/null
check "by hand it says its stages in plain words" has "[2 of 4] Downloading the browser" "$WORK/out"
check "and none of the menu's lines" lacks "@" "$WORK/out"

# ------------------------------------------------------------------ browser.sh
rm -f "$STARTED"
(cd "$STREAMING/youtube" && run sh ../browser.sh tube "https://example.org/tv") >"$WORK/out" 2>&1
check "the browser is started on the page" [ "$(tail -1 "$STARTED")" = "https://example.org/tv" ]
check "full screen, with no way to another page" has "--kiosk" "$STARTED"
check "in a profile of the service's own" has "--user-data-dir=$WORK/home/.local/share/console-streaming/tube" "$STARTED"
check "it says what it is, on the board it is on, at its own version" \
  has "--user-agent=Mozilla/5.0 (X11; Linux aarch64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/156.0.0.0 Safari/537.36" "$STARTED"
check "with no first-run questions" has "--no-first-run" "$STARTED"
check "no Wayland here, so it is not told to use it" lacks "--ozone-platform" "$STARTED"

(cd "$STREAMING/youtube" && run WAYLAND_DISPLAY=wayland-0 CONSOLE_BROWSER_FLAGS="--one --two" sh ../browser.sh tube "https://example.org/tv") >"$WORK/out" 2>&1
check "under the console's compositor it is" [ "$(head -1 "$STARTED")" = "--ozone-platform=wayland" ]
check "extra flags are passed on, a word each" [ "$(grep -c -e '^--one$' -e '^--two$' "$STARTED")" -eq 2 ]

prefs=$WORK/home/.local/share/console-streaming/tube/Default/Preferences
mkdir -p "$(dirname "$prefs")"
printf '{"profile":{"exit_type":"Crashed","exited_cleanly":false,"name":"x"}}' >"$prefs"
(cd "$STREAMING/youtube" && run sh ../browser.sh tube "https://example.org/tv") >"$WORK/out" 2>&1
check "a browser the console stopped does not open on a question" \
  [ "$(cat "$prefs")" = '{"profile":{"exit_type":"Normal","exited_cleanly":true,"name":"x"}}' ]
check "and nothing is left beside its settings" [ "$(ls "$(dirname "$prefs")")" = "Preferences" ]

# A browser that answers the question of its version with words, not a number.
cat >"$BIN/chromium" <<'EOF2'
#!/bin/sh
if [ "${1:-}" = "--product-version" ]; then echo "Opening in existing browser session."; exit 0; fi
for word in "$@"; do echo "$word"; done >"$STARTED"
EOF2
(cd "$STREAMING/youtube" && run sh ../browser.sh tube "https://example.org/tv") >"$WORK/out" 2>&1
check "a browser that does not say its version is given a plain one, and no words of its own" \
  has "Chrome/140.0.0.0 Safari/537.36" "$STARTED"
cp "$BIN/browser-to-be" "$BIN/chromium"

(cd "$STREAMING/youtube" && run CONSOLE_STREAMING_HOME="$WORK/elsewhere" sh ../browser.sh tube "https://example.org/tv") >"$WORK/out" 2>&1
check "CONSOLE_STREAMING_HOME names another place for the profiles" has "--user-data-dir=$WORK/elsewhere/tube" "$STARTED"

rm -f "$BIN/chromium"
cp "$BIN/browser-to-be" "$BIN/chromium-browser"
rm -f "$STARTED"
(cd "$STREAMING/youtube" && run sh ../browser.sh tube "https://example.org/tv") >"$WORK/out" 2>&1
check "a browser by its older name is found too" [ -s "$STARTED" ]
rm -f "$BIN/chromium-browser"
(cd "$STREAMING/youtube" && run sh ../browser.sh tube "https://example.org/tv") >"$WORK/out" 2>&1
check "with no browser it stops as a program that is not there does" [ $? -eq 127 ]
check "and says how one is fetched" has "setup-browser.sh fetches one" "$WORK/out"

# ---------------------------------------------------------------- the services
cp "$BIN/browser-to-be" "$BIN/chromium"
for service in "$STREAMING"/*/; do
  name=$(basename "$service")
  # The services played in the browser. Steam Link is an app: dev/test_steam_link.sh.
  grep -qF '"setup": "sh ../setup-browser.sh"' "$service/game.json" || continue
  check "$name: its game.json names a command, how it is played and what it needs" python3 - "$service/game.json" <<'EOF'
import json, sys
entry = json.load(open(sys.argv[1]))
assert entry["title"] and entry["command"] and entry["streaming"] is True
assert set(entry["input"]) <= {"phones", "pad", "keyboard", "mouse", "hands"} and "pad" in entry["input"]
assert {"dup", "ddown", "dleft", "dright", "a", "b"} <= set(entry["keys"])
needs = entry["needs"]
assert needs["program"] and needs["what"] and needs["setup"].startswith("sh ../")
EOF
  check "$name: it has a label for its tape" [ -s "$service/cover.png" ]
  rm -f "$STARTED"
  (cd "$service" && run sh -c "$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["command"])' "$service/game.json")") >"$WORK/out" 2>&1
  check "$name: its command starts the browser on a page, in a profile of its own" \
    sh -c "tail -1 '$STARTED' | grep -q '^https://' && grep -qF -- '--user-data-dir=$WORK/home/.local/share/console-streaming/$name' '$STARTED'"
done
(cd "$STREAMING/youtube" && run sh run.sh) >"$WORK/out" 2>&1
check "youtube: the page is YouTube's own for TVs" [ "$(tail -1 "$STARTED")" = "https://www.youtube.com/tv" ]
check "youtube: kept to no hosts, so no extension" lacks "--load-extension" "$STARTED"
check "youtube: and the features as they were" has "--disable-features=Translate,MediaRouter" "$STARTED"
check "youtube: not for children" python3 -c 'import json, sys; assert json.load(open(sys.argv[1]))["children"] is False' "$STREAMING/youtube/game.json"

# ------------------------------------------------- a page kept to its own hosts
(cd "$STREAMING/youtube-kids" && run sh run.sh) >"$WORK/out" 2>&1
keep=$WORK/home/.local/share/console-streaming/youtube-kids/keep-in
check "youtube-kids: the page is YouTube Kids' own site" [ "$(tail -1 "$STARTED")" = "https://www.youtubekids.com/" ]
check "youtube-kids: for children, as an entry that says nothing is" \
  python3 -c 'import json, sys; assert "children" not in json.load(open(sys.argv[1]))' "$STREAMING/youtube-kids/game.json"
check "youtube-kids: phones open on the touchpad" \
  python3 -c 'import json, sys; assert json.load(open(sys.argv[1]))["input"][0] == "mouse"' "$STREAMING/youtube-kids/game.json"
check "youtube-kids: the browser is given the extension that keeps it in, and no other" \
  sh -c "grep -qxF -- '--load-extension=$keep' '$STARTED' && grep -qxF -- '--disable-extensions-except=$keep' '$STARTED'"
check "youtube-kids: and told to take it, as Chrome's own builds no longer do by themselves" \
  has "--disable-features=Translate,MediaRouter,DisableLoadExtensionCommandLineSwitch" "$STARTED"
check "youtube-kids: the extension's rules let its hosts' pages through and refuse every other page" \
  python3 - "$keep" <<'EOF'
import json, sys
from pathlib import Path
keep = Path(sys.argv[1])
manifest = json.loads((keep / "manifest.json").read_text())
assert manifest["manifest_version"] == 3 and manifest["permissions"] == ["declarativeNetRequest"]
assert manifest["declarative_net_request"]["rule_resources"][0]["path"] == "rules.json"
allow, block = json.loads((keep / "rules.json").read_text())
assert allow["action"]["type"] == "allow" and block["action"]["type"] == "block"
assert allow["priority"] > block["priority"]
assert allow["condition"]["requestDomains"] == ["youtubekids.com", "accounts.google.com", "accounts.youtube.com"]
assert allow["condition"]["resourceTypes"] == block["condition"]["resourceTypes"] == ["main_frame"]
assert set(block["condition"]) == {"resourceTypes"}  # every page, whatever its host
EOF
(cd "$STREAMING/youtube" && run sh ../browser.sh spaced "https://example.org/" example.org) >"$WORK/out" 2>&1
check "a host is written once, as it was named" \
  python3 -c 'import json, sys; assert json.load(open(sys.argv[1]))[0]["condition"]["requestDomains"] == ["example.org"]' \
  "$WORK/home/.local/share/console-streaming/spaced/keep-in/rules.json"
for bad in "Example.org" "example.org/path" ".example.org" "example..org" "" "x\"y"; do
  rm -f "$STARTED"
  (cd "$STREAMING/youtube" && run sh ../browser.sh tube "https://example.org/" "$bad") >"$WORK/out" 2>&1
  check "a host's name of \"$bad\" is refused, and nothing started" sh -c "[ $? -eq 2 ] && [ ! -e '$STARTED' ]"
done

echo "$((ran - failed)) of $ran tests passed"
[ "$failed" -eq 0 ]
