#!/bin/sh
# Signs the console's own list of games (store/index/motion-tracking.xml, built from the
# files in feeds/ by build.py) and copies it, with its signature, to a folder: the
# website's, which serves it at https://opengameconsole.org/feeds/motion-tracking.xml.
# Run on the Mac:
#
#   feeds/publish.sh --to DIR      checks, signs, and copies motion-tracking.xml and
#                                  motion-tracking.xml.sig to DIR
#
# The website's repo runs it as `npm run feeds` (into its public/feeds/), and is then
# deployed. A console fetches the list each time Get Games opens, and takes it only with
# the signature: made with the key release.sh signs with,
# ~/.config/open-game-console/release_ed25519 (or RELEASE_KEY), for the namespace
# open-game-console-feed, and checked here against menu/pi/release-signers as a console
# checks it.
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/.." && pwd)
FEED="$REPO/store/index/motion-tracking.xml"
KEY=${RELEASE_KEY:-$HOME/.config/open-game-console/release_ed25519}
SIGNERS=${RELEASE_SIGNERS:-$REPO/menu/pi/release-signers}
NAMESPACE=open-game-console-feed
SIGNER=release@open-game-console

fail() { echo "publish.sh: $*" >&2; exit 1; }

case "${1:-}" in
    --to) TO=${2:?--to needs a folder} ;;
    *) fail "say where to: --to DIR (see the top of this file)" ;;
esac

[ -f "$KEY" ] || fail "no signing key at $KEY (menu/release.sh says how to make one)"
case "$(cd "$(dirname "$KEY")" && pwd -P)/" in
    "$REPO"/*) fail "the key $KEY is inside this repo. Keep it outside it." ;;
esac

# Built from the files as they are now, and read whole by the store's own reader.
python3 "$HERE/build.py" --check || fail "build it first: python3 feeds/build.py"

stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
cp "$FEED" "$stage/motion-tracking.xml"
ssh-keygen -q -Y sign -f "$KEY" -n "$NAMESPACE" "$stage/motion-tracking.xml"
ssh-keygen -Y verify -f "$SIGNERS" -I "$SIGNER" -n "$NAMESPACE" -s "$stage/motion-tracking.xml.sig" \
    <"$stage/motion-tracking.xml" >/dev/null || fail "the signature does not check against $SIGNERS"
echo "signed, and the signature checks against $(basename "$SIGNERS")"

mkdir -p "$TO"
cp "$stage/motion-tracking.xml" "$stage/motion-tracking.xml.sig" "$TO/"
echo "copied to $TO/"
