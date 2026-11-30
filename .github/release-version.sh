#!/bin/sh
# For the Release action (workflows/release.yml), before it makes anything: reads
# menu/pi/VERSION and stops, with what to do about it, unless that version can be
# released. Run from the top of the repo, with gh signed in (GH_TOKEN) and
# GITHUB_REPOSITORY, GITHUB_OUTPUT and HAVE_KEY set as the action sets them.
#
# It stops when:
#   the file does not hold a version like 0.4.0
#   the key to sign with is not there (the secret RELEASE_SIGNING_KEY)
#   that version is released already, or its tag is there with no release
#   it is not above the newest release: a console takes only a version above its own
#     (update.py's newer()), so it would reach nobody
# A draft of the version, left by a run that stopped while it was uploading, is cleared.
set -eu

fail() {
    echo "::error file=menu/pi/VERSION::$*"
    exit 1
}
is_version() {
    case $1 in
        '' | *[!0-9.]* | .* | *. | *..*) return 1 ;;
    esac
}
above() {  # above A B: A comes after B, number by number, as newer() has it
    python3 -c 'import sys
a, b = (tuple(map(int, v.split("."))) for v in sys.argv[1:3])
sys.exit(0 if a > b else 1)' "$1" "$2"
}

version=$(cat menu/pi/VERSION)
is_version "$version" || fail "menu/pi/VERSION holds \"$version\", not a version like 0.4.0."

if [ "${HAVE_KEY:-}" != true ]; then
    echo "::error::The secret RELEASE_SIGNING_KEY is not set, so the release cannot be signed. menu/README.md, \"Updates\", has how to set it."
    exit 1
fi

state=$(gh release view "v$version" --json isDraft --jq .isDraft 2>/dev/null || echo none)
case $state in
    true)
        echo "Clearing a draft of $version that an earlier run left."
        gh release delete "v$version" --yes
        ;;
    false) fail "Version $version is released already. Raise menu/pi/VERSION on main, then run this again." ;;
esac
if gh api "repos/$GITHUB_REPOSITORY/git/ref/tags/v$version" --silent 2>/dev/null; then
    fail "The tag v$version is there already, with no release. Delete the tag, or raise menu/pi/VERSION on main."
fi

latest=$(gh release view --json tagName --jq .tagName 2>/dev/null || true)
latest=${latest#v}
if [ -n "$latest" ]; then
    if ! is_version "$latest"; then
        echo "::warning::The newest release is tagged \"$latest\", which is not a version: $version was not compared with it."
    elif ! above "$version" "$latest"; then
        fail "Version $version is not above the newest release, $latest, so no console would take it. Raise menu/pi/VERSION on main."
    fi
fi

echo "Releasing $version${latest:+ (the newest release is $latest)}."
echo "version=$version" >>"$GITHUB_OUTPUT"
