#!/bin/sh
# Fetches butler, itch.io's own installer, from itch's download server into
# ~/store/butler/<version>/ and points ~/store/butler/current at it. Safe to run again.
#
#   sh get-butler.sh            the version pinned below
#   sh get-butler.sh 15.33.0    another one (its checksum is printed, not checked)
#
# The store talks to itch.io only through this program, so keep it current: itch says
# an old butler may stop working with the live site.
set -eu

PINNED=15.32.0
# sha256 of the archive for the pinned version, filled in from the first download that
# was tested. A download that does not match is refused.
SHA_linux_arm64=4f2da37785fd9cbc15052427490e4e4f5cd735a019f21554d6273fa9a3490152

VERSION=${1:-$PINNED}
case "$(uname -s)-$(uname -m)" in
  Linux-aarch64) SLUG=linux-arm64 ;;
  Linux-x86_64) SLUG=linux-amd64 ;;
  Darwin-arm64) SLUG=darwin-arm64 ;;
  Darwin-x86_64) SLUG=darwin-amd64 ;;
  *) echo "itch.io publishes no butler for $(uname -s) $(uname -m)" >&2; exit 1 ;;
esac

STORE=${STORE_HOME:-$HOME/store}
DIR=$STORE/butler/$VERSION

if [ ! -x "$DIR/butler" ]; then
  mkdir -p "$DIR"
  ARCHIVE=$DIR/butler.zip
  curl -fsSL -o "$ARCHIVE" "https://broth.itch.zone/butler/$SLUG/$VERSION/archive/default"
  SUM=$(python3 -I -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "$ARCHIVE")
  echo "butler $VERSION $SLUG sha256 $SUM"
  WANT=
  if [ "$VERSION" = "$PINNED" ]; then
    eval "WANT=\${SHA_$(echo "$SLUG" | tr - _):-}"
  fi
  if [ -n "$WANT" ] && [ "$WANT" != "$SUM" ]; then
    echo "that is not the archive this script was tested with ($WANT); leaving it in $ARCHIVE" >&2
    exit 1
  fi
  python3 -I -c 'import sys,zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])' "$ARCHIVE" "$DIR"
  chmod +x "$DIR/butler"
  rm "$ARCHIVE"
fi

ln -sfn "$VERSION" "$STORE/butler/current"
"$DIR/butler" -V
