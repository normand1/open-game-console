#!/bin/sh
# Notes in ~/store/runtimes what this console can run. The store checks each game's
# "needs" against the folders there, and will not install a game whose needs are absent.
# Safe to run again.
#
#   sh setup-runtimes.sh [FROM]
#
#   FROM is where Box64 0.4.4 comes from: the tree it was built in, or the archive
#   store/dev/pack-box64.sh makes of that tree. Without it: ~/box64-test/box64-0.4.4
#   if that has a build, else ~/box64-0.4.4-rpi4.tar.xz if that is there.
#
#   x11           Xwayland is installed, so a game that draws with X11 gets the screen:
#                 or the console's own screen is an X server's, as on an Orange Pi 4
#                 Pro (/etc/console/display, or CONSOLE_DISPLAY=x11 while its image
#                 is made, before that file is).
#   box64-0.4.4   Box64 0.4.4 with its 32-bit mode, for games built for x86 Linux, when
#                 the libraries x86 games were found to want from apt are installed. It
#                 is copied from the tree it was built in (third-party-games/README.md
#                 has the build), or unpacked from the archive, which holds the same
#                 folder.
set -eu

# sha256 of the archive that was tested. Any other archive is refused.
# store/dev/pack-box64.sh packs the same tree to the same bytes, and says when they
# differ from these.
BOX64_SHA256=7b71e8e8a8e1d5274eee675900bba98ebd550aca774498f2ba9cabaf5ec1c201

STORE=${STORE_HOME:-$HOME/store}
RUNTIMES=$STORE/runtimes
FROM=${1:-$HOME/box64-test/box64-0.4.4}
if [ $# -eq 0 ] && [ ! -x "$FROM/build/box64" ] && [ -f "$HOME/box64-0.4.4-rpi4.tar.xz" ]; then
  FROM=$HOME/box64-0.4.4-rpi4.tar.xz
fi
mkdir -p "$RUNTIMES"

have() { dpkg -s "$1" >/dev/null 2>&1; }

if [ "${CONSOLE_DISPLAY:-}" = x11 ] || [ "$(cat /etc/console/display 2>/dev/null)" = x11 ]; then
  mkdir -p "$RUNTIMES/x11"
  echo "x11: yes, the console's own screen"
elif command -v Xwayland >/dev/null 2>&1; then
  mkdir -p "$RUNTIMES/x11"
  echo "x11: yes"
else
  rm -rf "$RUNTIMES/x11"
  echo "x11: no. sudo apt install --no-install-recommends xwayland"
fi

LACKING=
for package in libglu1-mesa libopenal1; do
  have "$package" || LACKING="$LACKING $package"
done
TO=$RUNTIMES/box64-0.4.4
if [ ! -f "$FROM" ] && [ ! -x "$FROM/build/box64" ]; then
  [ -d "$TO" ] && echo "box64-0.4.4: kept as it is ($FROM is neither a build nor the archive)" \
    || echo "box64-0.4.4: no. Give the tree Box64 0.4.4 was built in, or its archive: sh setup-runtimes.sh FROM"
elif [ -n "$LACKING" ]; then
  rm -rf "$TO"
  echo "box64-0.4.4: no. sudo apt install --no-install-recommends$LACKING"
elif [ -f "$FROM" ]; then
  SUM=$(sha256sum "$FROM" | cut -d' ' -f1)
  if [ "$SUM" != "$BOX64_SHA256" ]; then
    echo "box64-0.4.4: refused $FROM, kept as it was. Its sha256 is $SUM, and the tested archive's is $BOX64_SHA256." >&2
    exit 1
  fi
  # Unpacked beside the old folder, which is replaced only once the new one is whole.
  NEW=$RUNTIMES/.box64-0.4.4.new
  rm -rf "$NEW"
  mkdir -p "$NEW"
  python3 -I -c 'import sys,tarfile; tarfile.open(sys.argv[1]).extractall(sys.argv[2], filter="data")' "$FROM" "$NEW"
  rm -rf "$TO"
  mv "$NEW/box64-0.4.4" "$TO"
  rm -rf "$NEW"
  echo "box64-0.4.4: yes, from $FROM ($("$TO/box64" --version 2>&1 | head -1))"
else
  TREE=$FROM
  mkdir -p "$TO"
  cp "$TREE/build/box64" "$TO/box64"
  cp "$TREE/system/box64.box64rc" "$TO/box64.box64rc"
  cp "$TREE/LICENSE" "$TO/LICENSE"
  rm -rf "$TO/x86lib" "$TO/x64lib"
  cp -R "$TREE/x86lib" "$TREE/x64lib" "$TO/"
  # How the store wraps a game in it. A game's own "env" in the index is applied after
  # this one, so a 32-bit game can point BOX64_LD_LIBRARY_PATH at x86lib instead.
  cat > "$TO/runtime.json" <<'EOF'
{
  "about": "Box64 0.4.4 built from the official source with BOX32=ON",
  "exec": "{runtime}/box64",
  "env": {
    "BOX64_RCFILE": "{runtime}/box64.box64rc",
    "BOX64_LD_LIBRARY_PATH": "{runtime}/x64lib:/usr/x86_64-linux-gnu/lib",
    "BOX64_NOBANNER": "1",
    "BOX64_LOG": "0"
  }
}
EOF
  echo "box64-0.4.4: yes ($("$TO/box64" --version 2>&1 | head -1))"
fi
