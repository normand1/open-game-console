#!/bin/sh
# Packs the store's Box64 0.4.4 runtime from the tree it was built in on the Pi into one
# archive, os-image/parts/box64-0.4.4-rpi4.tar.xz, with its sha256 beside it. The
# archive is too large for git and is kept out of it. Run it from the Mac:
#
#   sh store/dev/pack-box64.sh                          from pi@wizardbox.local
#   PI=pi@192.168.1.3 SSH_OPTS="-o HostKeyAlias=wizardbox.local" sh store/dev/pack-box64.sh
#
# On the Pi, setup-runtimes.sh fills a runtime folder from the tree in a scratch place,
# so the archive holds what a console gets from the tree: box64, box64.box64rc,
# x86lib, x64lib, runtime.json and Box64's LICENSE. tar packs it with fixed dates,
# owners and order, so the same tree packs to the same bytes. The tree is only read,
# and the scratch place is removed.
#
# setup-runtimes.sh refuses an archive whose sha256 is not the one written in it. When
# this prints a new sum, put it there.
set -eu
PI=${PI:-pi@wizardbox.local}
TREE=${TREE:-box64-test/box64-0.4.4}   # on the Pi, from its home folder
cd "$(dirname "$0")/../.."
NAME=box64-0.4.4-rpi4.tar.xz
OUT=os-image/parts
mkdir -p "$OUT"

# This side's setup-runtimes.sh goes to the Pi on ssh's input and fills the folder that
# is packed. The archive comes back on ssh's output.
# shellcheck disable=SC2086,SC2029
ssh ${SSH_OPTS:-} "$PI" "set -eu
  tmp=\$(mktemp -d /var/tmp/pack-box64.XXXXXX)
  trap 'rm -rf \"\$tmp\"' EXIT
  cat > \"\$tmp/setup-runtimes.sh\"
  STORE_HOME=\"\$tmp/store\" sh \"\$tmp/setup-runtimes.sh\" \"\$HOME/$TREE\" >&2
  test -x \"\$tmp/store/runtimes/box64-0.4.4/box64\"
  test -f \"\$tmp/store/runtimes/box64-0.4.4/LICENSE\"
  tar --create --format=gnu --sort=name --mtime='2026-11-20 00:00Z' \\
      --owner=0 --group=0 --numeric-owner --mode=u+rwX,go+rX,go-w \\
      -C \"\$tmp/store/runtimes\" -f \"\$tmp/runtime.tar\" box64-0.4.4
  nice xz -6 -T1 -c \"\$tmp/runtime.tar\"" \
  < store/pi/setup-runtimes.sh > "$OUT/$NAME.part"

LISTED=$(tar -tJf "$OUT/$NAME.part")
for want in box64 box64.box64rc LICENSE runtime.json x86lib/ x64lib/; do
  echo "$LISTED" | grep -qx "box64-0.4.4/$want" || {
    echo "box64-0.4.4/$want is not in the archive; left in $OUT/$NAME.part" >&2
    exit 1
  }
done
mv "$OUT/$NAME.part" "$OUT/$NAME"
SUM=$(shasum -a 256 "$OUT/$NAME" | cut -d' ' -f1)
echo "$SUM  $NAME" > "$OUT/$NAME.sha256"
echo "$OUT/$NAME: $(wc -c < "$OUT/$NAME" | tr -d ' ') bytes, $(echo "$LISTED" | grep -vc '/$') files"
echo "sha256 $SUM"
PINNED=$(sed -n 's/^BOX64_SHA256=//p' store/pi/setup-runtimes.sh)
if [ "$PINNED" = "$SUM" ]; then
  echo "store/pi/setup-runtimes.sh takes it."
else
  echo "store/pi/setup-runtimes.sh holds $PINNED, and will refuse this archive until that line is $SUM."
fi
