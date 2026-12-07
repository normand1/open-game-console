#!/usr/bin/env bash
# Writes the notes of a published image's release (image-VERSION) to stdout, in the
# words of the releases before it: what the image is, how to write it, what is new,
# what is on it, its sha256 and its licences.
#
#   os-image/image-notes.sh VERSION FILE.img.xz PACKAGES.txt
#
# Run from inside the repo, at the commit the image was built from, with the tags
# fetched: "what is new" is the subject of each commit since the last image that
# changed what goes on one (the menu, Get Games, the image's stages or pi-gen's
# settings), and a link to the whole of it. A change to a part that build.sh fetches
# (Godot, Box64, Mesa) is not among them: build.sh changes for its own sake too, so
# such a change is added to the notes by hand. The Image action runs it (.github/workflows/image.yml). Notes can be
# changed after: gh release edit image-VERSION --notes-file FILE.
set -euo pipefail

if [ $# -ne 3 ] || [ ! -f "$2" ] || [ ! -f "$3" ]; then
	sed -n '2,12s/^# \{0,1\}//p' "$0" >&2
	exit 2
fi
VERSION="$1"
XZ="$2"
PACKAGES="$3"
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO_URL=https://github.com/normand1/open-game-console

FILE="$(basename "$XZ")"
if command -v sha256sum >/dev/null 2>&1; then
	SUM="$(sha256sum "$XZ" | cut -d ' ' -f 1)"
else
	SUM="$(shasum -a 256 "$XZ" | cut -d ' ' -f 1)"
fi
BYTES="$(ls -ln "$XZ" | awk '{ print $5 }')"
GB="$(awk -v b="$BYTES" 'BEGIN { printf "%.2f", b / 1e9 }')"
COMMIT="$(git -C "$HERE" rev-parse --short HEAD)"
PI_GEN="$(sed -n 's/^PI_GEN_COMMIT=//p' "$HERE/build.sh" | cut -c 1-7)"
MESA="$(sed -n "s/^MESA_VERSION='\([0-9.]*\).*/\1/p" "$HERE/build.sh")"
COUNT="$(grep -c '^[hi]i ' "$PACKAGES")"
GODOT="$(sed -n 's/^GODOT_FILE=Godot_v\([0-9.]*\)-.*/\1/p' "$HERE/build.sh")"
BOX64_TAG="$(sed -n 's/^BOX64_FILE=\(.*\)\.tar\.xz$/\1/p' "$HERE/build.sh")"
BOX64="$(echo "$BOX64_TAG" | sed 's/^box64-\([0-9.]*\)-.*/\1/')"
UNPACKED="$(xz --robot --list "$XZ" | awk '$1 == "totals" { printf "%.2f", $5 / 1e9 }')"

# The last image before this one, by version.
PREVIOUS="$(git -C "$HERE" tag -l 'image-*' --sort=-v:refname | grep -vx "image-$VERSION" | head -n 1 || true)"
CHANGES=""
if [ -n "$PREVIOUS" ]; then
	CHANGES="$(cd "$HERE/.." && git log --no-merges --format='- %s' "$PREVIOUS..HEAD" -- \
		menu/pi store/pi store/index os-image/stage-console os-image/pi-gen-config |
		grep -v '^- Menu: version ' || true)"
fi

cat <<EOF
**The whole console for a microSD card**: Raspberry Pi OS with Open Game Console $VERSION on it, for a Raspberry Pi 4 or 5.

Not a release of the console's software for a running console. Those are the numbered ones ($VERSION and so on), and a console never looks here: it asks at its start when a newer one is out. A console made from an earlier image needs no new card for $VERSION.

## Install it

1. Download \`$FILE\` below ($GB GB). Leave it packed.
2. Write it to a microSD card of 8 GB or more with [Raspberry Pi Imager](https://www.raspberrypi.com/software/): for the operating system choose "Use custom", then the file, then the card. If Imager offers settings of its own (a user, a network, a key), leave them off. The image has to be written this way: copied onto the card as a file, it does nothing.
3. Put the card in the Pi, plug the Pi into the TV, and give it power. The TV shows a code for a phone's camera, and the phone is the controller from there. With no network cable the console makes a Wi-Fi network of its own within a few seconds, and the TV counts four steps from there to the home network, which is chosen on the phone.

[opengameconsole.org/install](https://opengameconsole.org/install) has the same steps, and the README has more: [The first start]($REPO_URL#the-first-start).
EOF

if [ -n "$PREVIOUS" ]; then
	echo
	echo "## What is new since the ${PREVIOUS#image-} image"
	echo
	if [ -n "$CHANGES" ]; then
		echo "$CHANGES"
	else
		echo "Nothing that goes on a card: the console's software is the same as on the ${PREVIOUS#image-} image."
	fi
	echo
	echo "Every change, the docs' included: [$PREVIOUS...image-$VERSION]($REPO_URL/compare/$PREVIOUS...image-$VERSION)."
fi

cat <<EOF

## Comments and problems

To leave a comment or report a problem, [open an issue]($REPO_URL/issues).

## What is on it

Built by \`os-image/build.sh\` from this repo at $COMMIT:

- Raspberry Pi OS Lite, 64-bit, on Debian trixie, made with [pi-gen](https://github.com/RPi-Distro/pi-gen) at \`$PI_GEN\`: $COUNT packages, with the graphics drivers (Mesa) held at $MESA. A user \`pi\` with a password nobody knows, no SSH, no key and no network saved. The Wi-Fi country is US, and the menu's Wi-Fi screen changes it.
- The console's menu, $VERSION, with Godot $GODOT to run it. Its files are release $VERSION's, file for file.
- Get Games, with butler (itch.io's installer) and [Box64 $BOX64]($REPO_URL/releases/tag/$BOX64_TAG) for x86 games.
- No games and no web browser: each downloads when a player asks for it.

\`${FILE%.img.xz}.packages.txt\` below lists every package on it, with its version. [os-image/README.md]($REPO_URL/blob/main/os-image/README.md) has the rest, and what is left off.

## Check the download

\`\`\`
$SUM  $FILE
\`\`\`

Unpacked, the image is $UNPACKED GB, and its system grows to fill the card at the first start.

## Licences

The console's own software is under the MIT licence. Raspberry Pi OS's packages come under their own: each one's is in \`/usr/share/doc/<package>/copyright\` on the card, and their source is in Raspberry Pi's and Debian's archives. What else the console carries, and where its source is, is in [menu/LICENCES.md]($REPO_URL/blob/main/menu/LICENCES.md), which the console shows under Menu, then Licences.
EOF
