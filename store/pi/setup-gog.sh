#!/bin/sh
# Turns Get Games' GOG source on, or off, on this console. It is off until someone runs
# this: GOG has no sign-in for other launchers, so the source signs in as GOG Galaxy
# does, which GOG's User Agreement (11.1(e)) does not allow without GOG's leave
# (store/README.md, "GOG"). Run it as pi, on the console.
#
#   sh setup-gog.sh        ScummVM, DOSBox and Debian's innoextract from apt (asks for
#                          sudo), innoextract 1.13.0 into ~/store/runtimes, and
#                          "gog": true in ~/store/config.json
#   sh setup-gog.sh --off  "gog": false. The programs stay.
#
# Get Games reads config.json as it opens: close it and open it again from the menu.
set -eu

STORE=${STORE_HOME:-$HOME/store}
RUNTIMES=$STORE/runtimes
# innoextract 1.13.0, the fork Debian packages from forky on (Debian 13 has 1.9, from
# 2020, which stops on some of GOG's newer installers). Its release's ARM64 build, as
# tested; any other file is refused.
INNO_VERSION=1.13.0
INNO_URL=https://github.com/crazy-max/innoextract/releases/download/v$INNO_VERSION/innoextract-linux-arm64
INNO_SHA256=e3852c6225f1b6043025fbfb459d6f8c38c5418f6c3a18720f525a0161d37969
INNO_LICENSE=https://raw.githubusercontent.com/crazy-max/innoextract/v$INNO_VERSION/LICENSE

set_gog() {
  mkdir -p "$STORE"
  python3 -I - "$STORE/config.json" "$1" <<'EOF'
import json, os, sys
path, on = sys.argv[1], sys.argv[2] == "on"
try:
    with open(path) as handle:
        config = json.load(handle)
except FileNotFoundError:
    config = {}
config["gog"] = on
with open(path + ".part", "w") as handle:
    json.dump(config, handle, indent=1)
    handle.write("\n")
os.replace(path + ".part", path)
EOF
}

if [ "${1:-}" = "--off" ]; then
  set_gog off
  echo "gog: off. Close Get Games and open it again."
  exit 0
fi

# ScummVM and DOSBox: Debian's own, which the store starts in place of the ones GOG
# packs for PCs. innoextract: Debian's, for when the newer one below will not run.
sudo apt-get install -y --no-install-recommends scummvm dosbox innoextract

TO=$RUNTIMES/innoextract-$INNO_VERSION
NEW=$RUNTIMES/.innoextract-$INNO_VERSION.new
rm -rf "$NEW"
mkdir -p "$NEW"
curl -fsSL -o "$NEW/innoextract" "$INNO_URL"
SUM=$(sha256sum "$NEW/innoextract" | cut -d' ' -f1)
if [ "$SUM" != "$INNO_SHA256" ]; then
  rm -rf "$NEW"
  echo "innoextract-$INNO_VERSION: refused the download. Its sha256 is $SUM, and the tested one's is $INNO_SHA256." >&2
  exit 1
fi
chmod 755 "$NEW/innoextract"
curl -fsSL -o "$NEW/LICENSE" "$INNO_LICENSE" || echo "innoextract-$INNO_VERSION: its licence could not be fetched"
if "$NEW/innoextract" --version >/dev/null 2>&1; then
  rm -rf "$TO"
  mv "$NEW" "$TO"
  echo "innoextract-$INNO_VERSION: yes ($("$TO/innoextract" --version | head -1))"
else
  LACKS=$(ldd "$NEW/innoextract" 2>/dev/null | grep 'not found' | awk '{print $1}' | tr '\n' ' ')
  rm -rf "$NEW"
  echo "innoextract-$INNO_VERSION: it does not run here (lacking: ${LACKS:-?}): Debian's $(innoextract --version | head -1) is used"
fi

echo "scummvm: $(scummvm --version | head -1)"
echo "dosbox: $(dosbox -version 2>&1 | grep -i version | head -1)"
set_gog on
echo "gog: on. Close Get Games and open it again."
