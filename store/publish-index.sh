#!/bin/sh
# Publishes the index of tested games (store/index/games.json) where every console's Get
# Games fetches it (store/pi/index-url): the GitHub Pages site of the console's repo,
# beside its signature with the console's release key (TASK-15, TASK-37). Run on the Mac:
#
#   store/publish-index.sh            checks, signs, and pushes to the repo's gh-pages
#                                     branch, under index/
#   store/publish-index.sh --to DIR   checks and signs, and copies the two files to
#                                     DIR/index/ instead: a try, or another host
#
# It refuses an index the store would not use whole: every entry must pass the store's
# own checks (store/pi/backend/catalogue.py). The key is the one release.sh signs with,
# ~/.config/open-game-console/release_ed25519 (or RELEASE_KEY), checked against
# menu/pi/release-signers as a console checks it. The branch goes to the repo's
# `origin`, or INDEX_REMOTE. GitHub Pages must be set to serve the gh-pages branch, once,
# in the repo's settings. A console fetches the new index the next time Get Games opens.
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/.." && pwd)
INDEX="$HERE/index/games.json"
KEY=${RELEASE_KEY:-$HOME/.config/open-game-console/release_ed25519}
SIGNERS=${RELEASE_SIGNERS:-$REPO/menu/pi/release-signers}
NAMESPACE=open-game-console-index
SIGNER=release@open-game-console

fail() { echo "publish-index.sh: $*" >&2; exit 1; }

TO=""
case "${1:-}" in
    --to) TO=${2:?--to needs a folder} ;;
    "") ;;
    *) fail "unknown option: $1 (see the top of this file)" ;;
esac

[ -f "$KEY" ] || fail "no signing key at $KEY (menu/release.sh says how to make one)"
case "$(cd "$(dirname "$KEY")" && pwd -P)/" in
    "$REPO"/*) fail "the key $KEY is inside this repo. Keep it outside it." ;;
esac

# Every entry as the store checks it: an entry it would leave out is a mistake here.
# Built from the files in tested-games/, as they are now: one edited by hand, or a game
# file changed and not built, is not what reviewers read.
python3 "$HERE/../tested-games/build.py" --check || fail "build it first: python3 tested-games/build.py"
python3 - "$INDEX" "$HERE/pi/backend" <<'PY' || fail "the index is not ready to publish"
import json, sys
sys.path.insert(0, sys.argv[2])
import catalogue
text = open(sys.argv[1], encoding="utf-8").read()
said = []
games = catalogue.parse(text, said.append)
listed = len(json.loads(text).get("games", []))
if said or len(games) != listed:
    sys.exit("\n".join(said) or f"{listed - len(games)} entries left out")
print(f"{len(games)} games, every entry usable")
PY

stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
cp "$INDEX" "$stage/games.json"
ssh-keygen -q -Y sign -f "$KEY" -n "$NAMESPACE" "$stage/games.json"
ssh-keygen -Y verify -f "$SIGNERS" -I "$SIGNER" -n "$NAMESPACE" -s "$stage/games.json.sig" \
    <"$stage/games.json" >/dev/null || fail "the signature does not check against $SIGNERS"
echo "signed, and the signature checks against $(basename "$SIGNERS")"

if [ -n "$TO" ]; then
    mkdir -p "$TO/index"
    cp "$stage/games.json" "$stage/games.json.sig" "$TO/index/"
    echo "copied to $TO/index/"
    exit 0
fi

remote=${INDEX_REMOTE:-$(git -C "$REPO" remote get-url origin 2>/dev/null || true)}
[ -n "$remote" ] || fail "the repo has no origin: add the GitHub repo first (git remote add origin ...), or use --to"
# The site is built in a repo of its own, so nothing here touches this repo's branches.
site="$stage/site"
git init -q "$site"
if git -C "$site" fetch -q "$remote" gh-pages 2>/dev/null; then
    git -C "$site" checkout -q -B gh-pages FETCH_HEAD
else
    git -C "$site" checkout -q -b gh-pages
fi
mkdir -p "$site/index"
cp "$stage/games.json" "$stage/games.json.sig" "$site/index/"
touch "$site/.nojekyll"  # served as files, not run through Jekyll
git -C "$site" add -A
if git -C "$site" diff --cached --quiet; then
    echo "the published index is this one already"
    exit 0
fi
git -C "$site" -c user.name="$(git -C "$REPO" config user.name || echo publisher)" \
    -c user.email="$(git -C "$REPO" config user.email || echo publisher@localhost)" \
    commit -q -m "Index of tested games, $(date +%Y-%m-%d)"
git -C "$site" push -q "$remote" gh-pages
echo "pushed to $remote, gh-pages, index/"
