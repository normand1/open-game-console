#!/bin/bash
# Makes the console's SD card image for an Orange Pi 4 Pro, in Docker, out of Orange
# Pi's own Debian image for the board. README.md has what the image is and why.
#
#   os-image/orangepi4pro/build.sh --base=FILE          the image, with no way in
#   os-image/orangepi4pro/build.sh --base=FILE --dev    with this Mac's SSH key, and SSH on
#   os-image/orangepi4pro/build.sh --parts              only fetches and checks the parts
#   --ov5647                                            one ribbon camera on CAM1
#   --country=GB                                        the Wi-Fi country (US without it)
#
# FILE is Orange Pi's archive as it is downloaded, which only a browser can fetch (the
# board's page on orangepi.org sends it to Google Drive). Without --base it is looked
# for in os-image/parts/. PARTS_DIR names another folder for the parts.
#
# The image is os-image/orangepi4pro/deploy/DATE-open-game-console-orangepi4pro.img.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OS_IMAGE="$(dirname "$HERE")"
REPO="$(dirname "$OS_IMAGE")"
PARTS_DIR="${PARTS_DIR:-$OS_IMAGE/parts}"
DEPLOY_DIR="$HERE/deploy"

# Orange Pi's desktop image for the board: Debian 13 (trixie) with Allwinner's kernel
# 6.6.98, and the one with the graphics driver in it. The first sum is the archive's,
# the second the image's inside it, which Orange Pi packs its own sum beside.
BASE_FILE=Orangepi4pro_1.1.0_debian_trixie_desktop_xfce_linux6.6.98.7z
BASE_SHA256=ba01dcc90cd6689d32c4ab00594baa1a90428f870dfd4e4efeacd0153eb666b3
BASE_IMG=Orangepi4pro_1.1.0_debian_trixie_desktop_xfce_linux6.6.98.img
BASE_IMG_SHA256=257db23c3c06d826578d9a9dc992c79f1c33a7775fbe748cf4c37fd5431d357c
BASE=""

# The two drivers Orange Pi's kernel is built without, from kernel.org, at its version.
KERNEL=6.6.98
KMOD_DIR=kmod-$KERNEL
KMOD_URL="https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/plain"
UINPUT_SHA256=72d2f654b8f86acc7d913b3a8702edda106e843b4310d55dd1a23e084af23f2f
XPAD_SHA256=c9e4d38788fa784eb87e761e91b34bea7612226afa75c790f8795e81525506a4
# A header of the kernel's own source that uinput.c reads, and the headers package lacks.
COMPAT_SHA256=9cdafd83fcc42d3ea22402558a1b3b3e9092d28292fc0271f162ad92fcb44c0f

# Godot and Box64 are the Raspberry Pi image's, named and pinned in ../build.sh.
pinned() { sed -n "s/^$1=//p" "$OS_IMAGE/build.sh" | head -n 1; }
GODOT_FILE="$(pinned GODOT_FILE)"
GODOT_SHA256="$(pinned GODOT_SHA256)"
eval "GODOT_URL=$(pinned GODOT_URL)"
BOX64_FILE="$(pinned BOX64_FILE)"
eval "BOX64_URL=$(pinned BOX64_URL)"
BOX64_SHA256="$(sed -n 's/^BOX64_SHA256=//p' "$REPO/store/pi/setup-runtimes.sh")"

# The image's size: Orange Pi's is 7016 MB with about 1.3 GB free, and the console
# takes less than Docker gives back. The first start grows it to fill the card.
IMAGE_MB=7400
BUILDER=open-game-console-orangepi4pro-builder
CONTAINER=open-game-console-orangepi4pro
WORK_VOLUME=open-game-console-orangepi4pro-work
DEV=0
PARTS_ONLY=0
OV5647=0
DEV_KEY="${DEV_KEY:-$HOME/.ssh/id_ed25519.pub}"
COUNTRY=US
NEEDS_FREE_GB="${NEEDS_FREE_GB:-16}"

while [ $# -gt 0 ]; do
	case "$1" in
	-h | --help)
		sed -n '2,15s/^# \{0,1\}//p' "$0"
		exit 0
		;;
	--dev) DEV=1 ;;
	--ov5647) OV5647=1 ;;
	--parts) PARTS_ONLY=1 ;;
	--base=*) BASE="${1#--base=}" ;;
	--country=[A-Z][A-Z]) COUNTRY="${1#--country=}" ;;
	*)
		echo "build.sh: unknown option: $1" >&2
		exit 2
		;;
	esac
	shift
done
[ -n "$BASE" ] || BASE="$PARTS_DIR/$BASE_FILE"

sha256_of() { shasum -a 256 "$1" 2>/dev/null | cut -d ' ' -f 1 || sha256sum "$1" | cut -d ' ' -f 1; }
# fetch URL NAME: downloads to PARTS_DIR/NAME, by way of NAME.part, so that a download
# that stops leaves nothing that looks whole.
fetch() {
	echo "Fetching $2"
	echo "  from $1"
	mkdir -p "$(dirname "$PARTS_DIR/$2")"
	if ! curl -fL --retry 3 --progress-bar -o "$PARTS_DIR/$2.part" "$1"; then
		rm -f "$PARTS_DIR/$2.part"
		echo "build.sh: could not fetch $1" >&2
		exit 1
	fi
	mv "$PARTS_DIR/$2.part" "$PARTS_DIR/$2"
}
# check FILE SHA256 WHAT: stops unless the file is the one named.
check() {
	local sum
	sum="$(sha256_of "$1")"
	if [ "$sum" != "$2" ]; then
		echo "build.sh: $1 has sha256 $sum," >&2
		echo "  not $3's $2." >&2
		exit 1
	fi
}
camera_parts() {
	local sha file repo part
	while read -r sha file; do
		case "$file" in
		*/ov5647.c) repo=robotics-lab-1904/linux-orangepi/4590a2f8f1905931e6ca943d124d9f773df7cb52 ;;
		*) repo=orangepi-xunlong/linux-orangepi/8a9be72c9006a87f786736b3aa4e2dfd971c1429 ;;
		esac
		part="ov5647-sun60iw2/$file"
		[ -f "$PARTS_DIR/$part" ] || fetch "https://raw.githubusercontent.com/$repo/$file" "$part"
		check "$PARTS_DIR/$part" "$sha" "$file"
	done < "$HERE/camera/sources.sha256"
}
get_parts() {
	if [ ! -f "$PARTS_DIR/$GODOT_FILE" ]; then
		fetch "$GODOT_URL" "$GODOT_FILE.zip"
		unzip -q -o "$PARTS_DIR/$GODOT_FILE.zip" "$GODOT_FILE" -d "$PARTS_DIR"
		rm -f "$PARTS_DIR/$GODOT_FILE.zip"
	fi
	check "$PARTS_DIR/$GODOT_FILE" "$GODOT_SHA256" "Godot's official build"
	chmod +x "$PARTS_DIR/$GODOT_FILE"
	[ -f "$PARTS_DIR/$BOX64_FILE" ] || fetch "$BOX64_URL" "$BOX64_FILE"
	check "$PARTS_DIR/$BOX64_FILE" "$BOX64_SHA256" "the tested archive"
	[ -f "$PARTS_DIR/$KMOD_DIR/uinput.c" ] || fetch "$KMOD_URL/drivers/input/misc/uinput.c?h=v$KERNEL" "$KMOD_DIR/uinput.c"
	check "$PARTS_DIR/$KMOD_DIR/uinput.c" "$UINPUT_SHA256" "kernel.org's uinput.c of Linux $KERNEL"
	[ -f "$PARTS_DIR/$KMOD_DIR/xpad.c" ] || fetch "$KMOD_URL/drivers/input/joystick/xpad.c?h=v$KERNEL" "$KMOD_DIR/xpad.c"
	check "$PARTS_DIR/$KMOD_DIR/xpad.c" "$XPAD_SHA256" "kernel.org's xpad.c of Linux $KERNEL"
	[ -f "$PARTS_DIR/$KMOD_DIR/input-compat.h" ] || fetch "$KMOD_URL/drivers/input/input-compat.h?h=v$KERNEL" "$KMOD_DIR/input-compat.h"
	check "$PARTS_DIR/$KMOD_DIR/input-compat.h" "$COMPAT_SHA256" "kernel.org's input-compat.h of Linux $KERNEL"
	if [ "$OV5647" = 1 ]; then
		camera_parts
	fi
	if [ ! -f "$BASE" ]; then
		echo "build.sh: $BASE is not there." >&2
		echo "  Download $BASE_FILE from the Orange Pi 4 Pro's page on orangepi.org" >&2
		echo "  (Debian Image, on Google Drive), and name it with --base=FILE." >&2
		exit 1
	fi
	check "$BASE" "$BASE_SHA256" "Orange Pi's $BASE_FILE"
}

if [ "$PARTS_ONLY" = 1 ]; then
	get_parts
	echo "All the parts are there, and checked."
	exit 0
fi

if ! docker info >/dev/null 2>&1; then
	echo "build.sh: Docker is not running." >&2
	exit 1
fi
arch="$(docker info --format '{{.Architecture}}')"
if [ "$arch" != aarch64 ] && [ "$arch" != arm64 ]; then
	echo "build.sh: Docker's machine is $arch. The image's own programs run as it is made," >&2
	echo "  so this needs arm64 (an Apple Silicon Mac, or an arm64 Linux machine)." >&2
	exit 1
fi
if docker ps -a --format '{{.Names}}' | grep -qx "$CONTAINER"; then
	echo "build.sh: a build is already running (container $CONTAINER)." >&2
	echo "  To stop it: docker rm -f $CONTAINER" >&2
	exit 1
fi
free_gb=$(($(df -k "$HERE" | awk 'NR == 2 { print $4 }') / 1024 / 1024))
if [ "$free_gb" -lt "$NEEDS_FREE_GB" ]; then
	echo "build.sh: ${free_gb} GB free on this disk; a build needs ${NEEDS_FREE_GB} GB." >&2
	exit 1
fi
get_parts

DEV_PUBKEY=""
if [ "$DEV" = 1 ]; then
	if [ ! -f "$DEV_KEY" ]; then
		echo "build.sh: --dev puts a public key on the image, and $DEV_KEY is not there." >&2
		exit 1
	fi
	DEV_PUBKEY="$(head -n 1 "$DEV_KEY")"
fi
IMG_SUFFIX=""
[ "$OV5647" = 0 ] || IMG_SUFFIX="-ov5647"
[ "$DEV" = 0 ] || IMG_SUFFIX="$IMG_SUFFIX-dev"
IMAGE_NAME="$(date +%Y-%m-%d)-open-game-console-orangepi4pro$IMG_SUFFIX.img"
IMAGE="$DEPLOY_DIR/$IMAGE_NAME"

echo "Building the container the image is made in ($BUILDER)"
docker build -q -t "$BUILDER" "$HERE" >/dev/null
version="$(cat "$REPO/menu/pi/VERSION" 2>/dev/null || echo unknown)"
commit="$(git -C "$REPO" rev-parse --short HEAD 2>/dev/null || echo none)"
if [ -n "$(git -C "$REPO" status --porcelain -- menu/pi store 2>/dev/null)" ]; then
	commit="$commit, with changes not committed"
fi
mkdir -p "$DEPLOY_DIR"
rm -f "$IMAGE" "${IMAGE%.img}.info"
[ "$DEV" = 0 ] || echo "A dev build: SSH on, with the key in $DEV_KEY."
echo "The console's software: $version, from commit $commit."
echo "All the build says goes to os-image/orangepi4pro/deploy/build-output.log."
start=$(date +%s)
# Run in the background and wait, so Ctrl-C reaches this script and stops the container.
docker run --rm --name "$CONTAINER" --privileged \
	--volume "$WORK_VOLUME:/work" \
	--volume "$DEPLOY_DIR:/deploy" \
	--volume "$BASE:/base/$BASE_FILE:ro" \
	--volume "$PARTS_DIR:/parts:ro" \
	--volume "$OS_IMAGE:/os-image:ro" \
	--volume "$REPO/menu/pi:/console-src/menu:ro" \
	--volume "$REPO/store:/console-src/store:ro" \
	--volume "$PARTS_DIR:/console-src/parts:ro" \
	--env BASE_FILE="$BASE_FILE" \
	--env BASE_IMG="$BASE_IMG" \
	--env BASE_IMG_SHA256="$BASE_IMG_SHA256" \
	--env KMOD_DIR="$KMOD_DIR" \
	--env OV5647="$OV5647" \
	--env IMAGE_NAME="$IMAGE_NAME" \
	--env IMAGE_MB="$IMAGE_MB" \
	--env GODOT_FILE="$GODOT_FILE" \
	--env COUNTRY="$COUNTRY" \
	--env CONSOLE_DEV="$DEV" \
	--env DEV_PUBKEY="$DEV_PUBKEY" \
	--env MAKE_IMAGE_TRACE="${MAKE_IMAGE_TRACE:-}" \
	"$BUILDER" \
	bash -o pipefail -c '
		status=0
		bash /os-image/orangepi4pro/make-image.sh 2>&1 | tee /deploy/build-output.log |
			grep --line-buffered -e "^\[[0-9:]*\] " -e "^make-image.sh: " || status=$?
		exit $status
	' &
build_pid=$!
trap 'echo "Stopping the build"; docker stop -t 5 "$CONTAINER" >/dev/null 2>&1' INT TERM
status=0
wait "$build_pid" || status=$?
trap - INT TERM
elapsed=$(($(date +%s) - start))
echo "The build ran for $((elapsed / 60)) min $((elapsed % 60)) s, and ended with status $status."
docker volume rm "$WORK_VOLUME" >/dev/null 2>&1 || true
if [ "$status" != 0 ]; then
	echo "build.sh: the build failed. The end of os-image/orangepi4pro/deploy/build-output.log:" >&2
	tail -n 30 "$DEPLOY_DIR/build-output.log" >&2 || true
	exit "$status"
fi
if [ ! -f "$IMAGE" ]; then
	echo "build.sh: the build ended well, but made no $IMAGE." >&2
	exit 1
fi
bytes="$(ls -ln "$IMAGE" | awk '{ print $5 }')"
echo "The image: $IMAGE ($(du -h "$IMAGE" | cut -f 1) on disk, $((bytes / 1024 / 1024)) MB in all)."
echo "Its sha256: $(sha256_of "$IMAGE")"
