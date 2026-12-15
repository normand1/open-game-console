#!/bin/sh
# Tests for ../../release.sh, on the Mac or on Linux (the Release action runs it before
# it makes a release). It makes a release with a throwaway key and checks it as a
# console does: the manifest's signature, then the archive's hash.
#
#   sh dev/test_release.sh
#
# Nothing it makes stays: the key, the releases and the key it puts in the repo for a
# moment, to see release.sh refuse it, are deleted when it ends.

set -u
here=$(cd "$(dirname "$0")" && pwd -P)
menu=$(cd "$here/../.." && pwd -P)
NAMESPACE=open-game-console-release
SIGNER=release@open-game-console

work=$(mktemp -d)
inside=$here/.throwaway-release-key-$$
trap 'rm -rf "$work" "$inside" "$inside.pub"' EXIT

failures=0
ok() { echo "ok    $1"; }
bad() { echo "FAIL  $1"; failures=$((failures + 1)); }
expect() {  # what it shows; then a command that must succeed
    what=$1
    shift
    if "$@" >/dev/null 2>&1; then ok "$what"; else bad "$what"; fi
}
refuse() {  # what it shows; then a command that must fail
    what=$1
    shift
    if "$@" >/dev/null 2>&1; then bad "$what"; else ok "$what"; fi
}

key() {  # a throwaway key at $1, trusted in $1.signers
    ssh-keygen -q -t ed25519 -N "" -C throwaway -f "$1"
    echo "$SIGNER namespaces=\"$NAMESPACE\" $(cut -d ' ' -f 1,2 "$1.pub")" >"$1.signers"
}
sha() {  # a file's SHA-256, with whichever of the two tools this computer has
    if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1"; else shasum -a 256 "$1"; fi | cut -d ' ' -f 1
}
field() {  # a manifest's field: field FOLDER NAME
    python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])' "$1/manifest.json" "$2"
}
signed() {  # signed FOLDER SIGNERS: the manifest's signature alone
    ssh-keygen -Y verify -f "$2" -I "$SIGNER" -n "$NAMESPACE" -s "$1/manifest.json.sig" <"$1/manifest.json"
}
# A console's check: the signature on the manifest, then the archive against it.
check() {  # check FOLDER SIGNERS
    signed "$1" "$2" &&
        [ "$(sha "$1/$(field "$1" archive)")" = "$(field "$1" sha256)" ] &&
        [ "$(wc -c <"$1/$(field "$1" archive)" | tr -d ' ')" = "$(field "$1" size)" ]
}
flip() {  # changes the byte at offset $2 of file $1
    python3 -c 'import sys; p, at = sys.argv[1], int(sys.argv[2]); d = bytearray(open(p, "rb").read()); d[at] ^= 1; open(p, "wb").write(d)' "$1" "$2"
}
release() {  # release KEY SIGNERS FOLDER
    RELEASE_KEY=$1 RELEASE_SIGNERS=$2 sh "$menu/release.sh" "$3"
}

key "$work/key"
release "$work/key" "$work/key.signers" "$work/release" >"$work/said" 2>&1 || { cat "$work/said"; bad "release.sh made a release"; }
r=$work/release
archive=$(field "$r" archive)
version=$(cat "$menu/pi/VERSION")

expect "it wrote the archive, manifest.json and manifest.json.sig" \
    test "$(ls "$r" | tr '\n' ' ')" = "$archive manifest.json manifest.json.sig "
expect "the manifest names this version ($version)" test "$(field "$r" version)" = "$version"
expect "ssh-keygen -Y verify accepts it, and its hash and size match" check "$r" "$work/key.signers"
refuse "a key not in the signers file is refused" check "$r" "$menu/pi/release-signers"

listing=$(tar -tzf "$r/$archive")
expect "the archive holds console/ and get-games/ and nothing else" \
    test "$(echo "$listing" | cut -d / -f 1 | sort -u | tr '\n' ' ')" = "console get-games "
for path in console/VERSION console/session.py console/update.py console/release-signers console/update-url \
    console/short_hike.py console/short_hike_loading.py console/launcher/fonts/Jersey25-Regular.ttf \
    console/launcher/launcher.gd get-games/game.json get-games/backend/main.py get-games/index/games.json \
    get-games/motion-tracking/game.json get-games/motion-tracking/cover.png \
    get-games/motion-tracking/app/project.godot get-games/motion-tracking/app/main.gd; do
    expect "it holds $path" sh -c "echo \"\$1\" | grep -qx \"\$2\"" - "$listing" "$path"
done
refuse "it leaves out __pycache__, .godot, console.log, .DS_Store and ._ files" \
    sh -c "echo \"\$1\" | grep -E '(^|/)(__pycache__|\.godot|console\.log|\.DS_Store|\._[^/]*)(/|$)'" - "$listing"
# The Mac's tar lists the owner and group in two columns, Linux's as owner/group in one.
expect "everything in it belongs to root" \
    sh -c "tar -tvzf \"\$1\" | awk '\$2 != \"root/root\" && (\$3 != \"root\" || \$4 != \"root\") { exit 1 }'" - "$r/$archive"

# One changed byte anywhere in the manifest or the archive, and the check fails.
size=$(wc -c <"$r/manifest.json" | tr -d ' ')
for at in 0 $((size / 2)) $((size - 1)); do
    rm -rf "$work/changed" && cp -R "$r" "$work/changed"
    flip "$work/changed/manifest.json" "$at"
    refuse "one byte changed in the manifest (at $at of $size) fails ssh-keygen -Y verify" \
        signed "$work/changed" "$work/key.signers"
done
size=$(field "$r" size)
for at in 0 $((size / 2)) $((size - 1)); do
    rm -rf "$work/changed" && cp -R "$r" "$work/changed"
    flip "$work/changed/$archive" "$at"
    refuse "one byte changed in the archive (at $at of $size) fails the check" check "$work/changed" "$work/key.signers"
done
rm -rf "$work/changed"

refuse "release.sh will not write over a release" release "$work/key" "$work/key.signers" "$r"
key "$work/other"
refuse "release.sh refuses a key that release-signers does not name" \
    release "$work/other" "$work/key.signers" "$work/other-release"
expect "and leaves no release behind" test ! -e "$work/other-release/manifest.json"

refused_inside() {  # release.sh said why, and made nothing
    test ! -e "$work/inside/manifest.json" && grep -q "inside this repo" "$work/said"
}
key "$inside"
release "$inside" "$inside.signers" "$work/inside" >"$work/said" 2>&1
expect "release.sh refuses a key inside the repo" refused_inside
ln -s "$inside" "$work/link"
release "$work/link" "$inside.signers" "$work/inside" >"$work/said" 2>&1
expect "or a link outside it to a key inside it" refused_inside
rm -f "$inside" "$inside.pub" "$inside.signers"

if [ "$failures" -gt 0 ]; then
    echo "$failures failed"
    exit 1
fi
echo "all passed"
