#!/bin/sh
# Makes a release of the console's software: what a console's Update fetches. Run on
# the Mac, or by the Release action on GitHub (../.github/workflows/release.yml), which
# then publishes what this makes:
#
#   ./release.sh                     into ~/console-releases/VERSION
#   ./release.sh FOLDER
#
# A release is three files in a folder, and the folder is what goes on the host:
#   console-VERSION.tar.gz   pi/ as console/, and ../store/pi/ with ../store/index as
#                            get-games/: what deploy.sh and store/deploy.sh copy
#   manifest.json            the version, the archive's name, size and SHA-256, and
#                            about how much room it takes unpacked
#   manifest.json.sig        the manifest signed with ssh-keygen -Y sign
#
# A console trusts the signature, not the host: pi/update.py checks it against the
# console's release-signers, then the archive against the manifest. It takes only a
# version above its own, so raise pi/VERSION first. A version once released is never
# made again: release.sh will not write over a folder that holds a manifest.
#
# The key is ~/.config/open-game-console/release_ed25519, or RELEASE_KEY: the Release
# action has a key of its own, from a secret. It must be outside this repo, and
# release.sh refuses one inside it. To make a new one, then put its .pub in
# pi/release-signers as the line there shows:
#   ssh-keygen -t ed25519 -C "open game console release" -f ~/.config/open-game-console/release_ed25519

set -eu
cd "$(dirname "$0")"
MENU=$(pwd -P)
REPO=$(dirname "$MENU")
KEY=${RELEASE_KEY:-$HOME/.config/open-game-console/release_ed25519}
SIGNERS=${RELEASE_SIGNERS:-$MENU/pi/release-signers}
# Both are in update.py too: a signature made for another name or purpose is refused.
NAMESPACE=open-game-console-release
SIGNER=release@open-game-console

fail() {
    echo "release.sh: $*" >&2
    exit 1
}

VERSION=$(cat pi/VERSION)
case $VERSION in
    '' | *[!0-9.]* | .* | *. | *..*) fail "pi/VERSION holds \"$VERSION\", not a version like 0.2.0" ;;
esac
OUT=${1:-$HOME/console-releases/$VERSION}

[ -f "$KEY" ] || fail "no signing key at $KEY (the top of release.sh says how to make one)"
# Where the key really is, through any links: a private key in the repo is one commit
# away from being published.
case "$(readlink -f "$KEY")" in
    "$REPO"/*) fail "the key $KEY is inside this repo ($REPO). Keep it outside, as ~/.config/open-game-console/release_ed25519." ;;
esac
[ -e "$OUT/manifest.json" ] && fail "$OUT already holds a release. Raise pi/VERSION, or delete that folder."

if [ -n "$(git -C "$REPO" status --porcelain -- menu/pi store/pi store/index 2>/dev/null)" ]; then
    echo "Note: menu/pi, store/pi or store/index have changes not committed. They are in the release."
fi

stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT

# What deploy.sh and store/deploy.sh leave out, and the Mac's folder files.
rsync -a --exclude console.log --exclude .godot --exclude __pycache__ --exclude .DS_Store \
    pi/ "$stage/console/"
rsync -a --exclude .godot --exclude __pycache__ --exclude .DS_Store \
    ../store/pi/ ../store/index "$stage/get-games/"

# Owned by root, with no Mac metadata: a console unpacks it as its own user, and the
# root helper to come must not hand files to whoever had this Mac's user number there.
# The Mac's tar and Linux's ask for that in different words.
name=console-$VERSION.tar.gz
case $(tar --version 2>/dev/null) in
    *bsdtar*) owned="--no-xattrs --uid 0 --gid 0 --uname root --gname root"
        [ "$(uname)" = Darwin ] && owned="--no-mac-metadata $owned" ;;
    *) owned="--owner=root:0 --group=root:0" ;;
esac
# shellcheck disable=SC2086  # $owned is several words
COPYFILE_DISABLE=1 tar $owned -czf "$stage/$name" -C "$stage" console get-games
size=$(wc -c <"$stage/$name" | tr -d ' ')
if command -v sha256sum >/dev/null 2>&1; then
    sha=$(sha256sum "$stage/$name" | cut -d ' ' -f 1)
else
    sha=$(shasum -a 256 "$stage/$name" | cut -d ' ' -f 1)
fi
# The room it takes unpacked, counted in the disk's blocks: a console refuses to fetch
# without room for this and the archive.
unpacked=$(du -sk "$stage/console" "$stage/get-games" | awk '{ kb += $1 } END { print kb * 1024 }')

cat >"$stage/manifest.json" <<EOF
{
  "format": 1,
  "version": "$VERSION",
  "archive": "$name",
  "size": $size,
  "sha256": "$sha",
  "unpacked": $unpacked
}
EOF

ssh-keygen -q -Y sign -f "$KEY" -n "$NAMESPACE" "$stage/manifest.json"
# Checked as a console will check it, so a key that does not match release-signers is
# found here and not on every console.
ssh-keygen -Y verify -f "$SIGNERS" -I "$SIGNER" -n "$NAMESPACE" \
    -s "$stage/manifest.json.sig" <"$stage/manifest.json" >/dev/null ||
    fail "the signature does not check against $SIGNERS: is $KEY the key named there?"

mkdir -p "$OUT"
mv "$stage/$name" "$stage/manifest.json" "$stage/manifest.json.sig" "$OUT/"
echo "Release $VERSION is in $OUT: $name, $((size / 1048576)) MB, with manifest.json and manifest.json.sig."
echo "Publish those three files as one GitHub release (README.md, \"Updates\"): the consoles look at pi/update-url."
