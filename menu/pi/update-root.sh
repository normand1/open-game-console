#!/bin/sh
# The root steps of an update (TASK-16.3): run through sudo by session.py once the menu
# has fetched a release and swapped ~/console for it (update.py apply). It writes what
# belongs to root, as setup-pi.sh does (the service units, the boot logo, the polkit
# rule, the helpers and their sudoers lines), then restarts the console into the new
# version.
#
# The console's user may run this, and only this, as root. So it trusts nothing that
# user can change: it copies the fetched release into a folder only root can write,
# checks the copy's signature against /etc/console/release-signers (root's own copy of
# the key, put there by setup-pi.sh) and its archive against the signed hash, and only
# then runs that copy's setup-pi.sh. A release changed after it was signed is refused.
#
#   console-update-root RELEASE_FOLDER USER
set -eu

release=${1:?"console-update-root RELEASE_FOLDER USER"}
user=${2:?"console-update-root RELEASE_FOLDER USER"}
SIGNERS=/etc/console/release-signers
NAMESPACE=open-game-console-release
SIGNER=release@open-game-console

home=$(getent passwd "$user" | cut -d: -f6)
[ -n "$home" ] || { echo "no such user: $user" >&2; exit 2; }
work=$(mktemp -d /var/lib/console-update.XXXXXX)
trap 'rm -rf "$work"' EXIT
chmod 700 "$work"

cp "$release/manifest.json" "$release/manifest.json.sig" "$work/"
if ! ssh-keygen -Y verify -f "$SIGNERS" -I "$SIGNER" -n "$NAMESPACE" -s "$work/manifest.json.sig" \
        <"$work/manifest.json" >/dev/null 2>&1; then
    echo "refused: the release's signature does not check against $SIGNERS" >&2
    exit 3
fi
archive=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["archive"])' "$work/manifest.json")
wanted=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["sha256"])' "$work/manifest.json")
case "$archive" in */* | .* | "") echo "refused: the manifest names no proper archive" >&2; exit 3 ;; esac
cp "$release/$archive" "$work/archive"
if [ "$(sha256sum "$work/archive" | cut -d' ' -f1)" != "$wanted" ]; then
    echo "refused: the archive is not the one the release signed" >&2
    exit 3
fi
mkdir "$work/x"
python3 - "$work/archive" "$work/x" <<'PY'
import sys, tarfile
with tarfile.open(sys.argv[1]) as archive:
    members = [m for m in archive.getmembers() if m.name == "console" or m.name.startswith("console/")]
    archive.extractall(sys.argv[2], members=members, filter="data")
PY

# The release's own setup, from root's copy, writing units that start the console the
# user has (its ~/console, which update.py apply has just made this release).
CONSOLE_LIVE="$home/console" sh "$work/x/console/setup-pi.sh" image "$user"
systemctl daemon-reload
udevadm control --reload 2>/dev/null || true
install -o root -g root -m 644 "$work/x/console/release-signers" "$SIGNERS"
echo "root steps done for $(cat "$work/x/console/VERSION")"
# Last: this runs inside the console's own service, which the restart stops.
systemctl --no-block restart console.service
