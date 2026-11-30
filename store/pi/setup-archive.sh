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
# Get Games reads config.json as it opens: close it and open it again from the menu.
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

command -v dosbox >/dev/null 2>&1 || sudo apt-get install -y --no-install-recommends dosbox
echo "dosbox: $(dosbox -version 2>&1 | grep -i version | head -1)"
set_archive on
echo "archive: on. Close Get Games and open it again."
