#!/usr/bin/env bash
# Builds the console's SD card image for an Orange Pi 5, in Docker. Raspberry Pi OS does
# not start on that board, so this image is Armbian's (Debian trixie, the mainline
# kernel) with the console put on it as ../build.sh puts it on Raspberry Pi OS.
#
#   os-image/orangepi5/build.sh          the console's image, for a card that leaves the house
#   os-image/orangepi5/build.sh --dev    the same with this Mac's SSH key and SSH on
#   os-image/orangepi5/build.sh --parts  only fetches and checks the parts in os-image/parts/
#
# Fetches Armbian's image at a pinned version, checks it, and makes the console's from it
# in a container (make-image.sh), then checks that (../check.sh --board=orangepi5), and
# writes it to os-image/orangepi5/deploy/. README.md has what is on it, how long it
# takes, and what has been checked: no Orange Pi has been started from one yet.
#
#   KEEP_WORK=1 os-image/orangepi5/build.sh   keeps the work volume (the last image's files)
#   DEV_KEY=~/.ssh/other.pub os-image/orangepi5/build.sh --dev   another public key
#   os-image/orangepi5/build.sh --country=GB   the Wi-Fi country the image carries (US
#                                    unless said), for a Wi-Fi adapter plugged in

# Written for the Mac's bash 3.2, and for Linux on arm64.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
OS_IMAGE="$(cd "$HERE/.." && pwd)"
REPO="$(cd "$OS_IMAGE/.." && pwd)"
PARTS_DIR="$OS_IMAGE/parts"
DEPLOY_DIR="$HERE/deploy"

# Armbian's image for the board: Debian 13 (trixie), minimal, with its "current" kernel,
# which is the mainline one. README.md, "Why this Armbian", has why this and not the one
# with Rockchip's kernel. The sha256 is the one Armbian publishes beside the file.
BASE_FILE=Armbian_26.11.3_Orangepi5_trixie_current_6.18.65_minimal.img.xz
BASE_URL=https://dl.armbian.com/orangepi5/archive/$BASE_FILE
BASE_SHA256=af46ebc7ee394aa9836a8480b048090f391101a3a47dad5dff3ae058f08ff855

# Godot and Box64 are the Raspberry Pi image's, named and pinned in ../build.sh.
pinned() { sed -n "s/^$1=//p" "$OS_IMAGE/build.sh" | head -n 1; }
GODOT_FILE="$(pinned GODOT_FILE)"
GODOT_SHA256="$(pinned GODOT_SHA256)"
eval "GODOT_URL=$(pinned GODOT_URL)"
BOX64_FILE="$(pinned BOX64_FILE)"
eval "BOX64_URL=$(pinned BOX64_URL)"
BOX64_SHA256="$(sed -n 's/^BOX64_SHA256=//p' "$REPO/store/pi/setup-runtimes.sh")"

# The image's size. The console takes about 2.7 GB of it, and the first start grows
# the partition to fill the card.
IMAGE_MB=3800
BUILDER=open-game-console-orangepi5-builder
CONTAINER=open-game-console-orangepi5
WORK_VOLUME=open-game-console-orangepi5-work
KEEP_WORK="${KEEP_WORK:-0}"
DEV=0
PARTS_ONLY=0
DEV_KEY="${DEV_KEY:-$HOME/.ssh/id_ed25519.pub}"
COUNTRY=US
NEEDS_FREE_GB="${NEEDS_FREE_GB:-12}"

usage() {
	sed -n '2,18s/^# \{0,1\}//p' "$0"
}

while [ $# -gt 0 ]; do
	case "$1" in
	-h | --help)
		usage
		exit 0
		;;
	--dev) DEV=1 ;;
	--parts) PARTS_ONLY=1 ;;
	--country=[A-Z][A-Z]) COUNTRY="${1#--country=}" ;;
	*)
		echo "build.sh: unknown option: $1" >&2
		exit 2
		;;
	esac
	shift
done

sha256_of() {
	if command -v shasum >/dev/null 2>&1; then
		shasum -a 256 "$1" | cut -d ' ' -f 1
	else
		sha256sum "$1" | cut -d ' ' -f 1
	fi
}

# fetch URL NAME: downloads to os-image/parts/NAME, by way of NAME.part, so that a
# download that stops leaves nothing that looks whole.
fetch() {
	echo "Fetching $2"
	echo "  from $1"
	mkdir -p "$PARTS_DIR"
	if ! curl -fL --retry 3 --progress-bar -o "$PARTS_DIR/$2.part" "$1"; then
		rm -f "$PARTS_DIR/$2.part"
		echo "build.sh: could not fetch $1" >&2
		exit 1
	fi
	mv "$PARTS_DIR/$2.part" "$PARTS_DIR/$2"
}

# check_part NAME SHA256 WHAT: stops unless os-image/parts/NAME is the file named.
check_part() {
	local sum
	sum="$(sha256_of "$PARTS_DIR/$1")"
	if [ "$sum" != "$2" ]; then
		echo "build.sh: os-image/parts/$1 has sha256 $sum," >&2
		echo "  not $3's $2." >&2
		echo "  Delete it and run this again to fetch it afresh." >&2
		exit 1
	fi
}

get_parts() {
	if [ -z "$GODOT_FILE" ] || [ -z "$GODOT_SHA256" ] || [ -z "$BOX64_FILE" ] || [ -z "$BOX64_SHA256" ]; then
		echo "build.sh: ../build.sh and store/pi/setup-runtimes.sh no longer name Godot and Box64" >&2
		echo "  as this script reads them (GODOT_FILE, GODOT_SHA256, BOX64_FILE, BOX64_SHA256)." >&2
		exit 1
	fi
	if [ ! -f "$PARTS_DIR/$BASE_FILE" ]; then
		fetch "$BASE_URL" "$BASE_FILE"
	fi
	check_part "$BASE_FILE" "$BASE_SHA256" "Armbian"
	if [ ! -f "$PARTS_DIR/$GODOT_FILE" ]; then
		fetch "$GODOT_URL" "$GODOT_FILE.zip"
		unzip -q -o "$PARTS_DIR/$GODOT_FILE.zip" "$GODOT_FILE" -d "$PARTS_DIR"
		rm -f "$PARTS_DIR/$GODOT_FILE.zip"
	fi
	check_part "$GODOT_FILE" "$GODOT_SHA256" "Godot's official build"
	chmod +x "$PARTS_DIR/$GODOT_FILE"
	if [ ! -f "$PARTS_DIR/$BOX64_FILE" ]; then
		fetch "$BOX64_URL" "$BOX64_FILE"
	fi
	check_part "$BOX64_FILE" "$BOX64_SHA256" "the tested archive"
}

if [ "$PARTS_ONLY" = 1 ]; then
	get_parts
	echo "os-image/parts/ has $BASE_FILE, $GODOT_FILE and $BOX64_FILE, all checked."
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
		echo "  Name another: DEV_KEY=~/.ssh/other.pub os-image/orangepi5/build.sh --dev" >&2
		exit 1
	fi
	DEV_PUBKEY="$(head -n 1 "$DEV_KEY")"
fi

IMG_SUFFIX=""
[ "$DEV" = 0 ] || IMG_SUFFIX="-dev"
IMAGE_NAME="$(date +%Y-%m-%d)-open-game-console-orangepi5$IMG_SUFFIX.img"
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
if [ "$DEV" = 1 ]; then
	echo "A dev build: SSH on, with the key in $DEV_KEY."
fi
echo "The console's software: $version, from commit $commit."
echo "All the build says goes to os-image/orangepi5/deploy/build-output.log."
start=$(date +%s)
# Run in the background and wait, so Ctrl-C reaches this script and stops the container.
docker run --rm --name "$CONTAINER" --privileged \
	--volume "$WORK_VOLUME:/work" \
	--volume "$DEPLOY_DIR:/deploy" \
	--volume "$PARTS_DIR:/parts:ro" \
	--volume "$OS_IMAGE:/os-image:ro" \
	--volume "$REPO/menu/pi:/console-src/menu:ro" \
	--volume "$REPO/store:/console-src/store:ro" \
	--volume "$PARTS_DIR:/console-src/parts:ro" \
	--env BASE_FILE="$BASE_FILE" \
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
		bash /os-image/orangepi5/make-image.sh 2>&1 | tee /deploy/build-output.log |
			grep --line-buffered -e "^\[[0-9:]*\] " -e "^make-image.sh: " -e "^mesa: " || status=$?
		exit $status
	' &
build_pid=$!
trap 'echo "Stopping the build"; docker stop -t 5 "$CONTAINER" >/dev/null 2>&1' INT TERM
status=0
wait "$build_pid" || status=$?
trap - INT TERM
elapsed=$(($(date +%s) - start))
echo "The build ran for $((elapsed / 60)) min $((elapsed % 60)) s, and ended with status $status."

if [ "$KEEP_WORK" = 1 ]; then
	echo "The work volume ($WORK_VOLUME) is kept."
else
	docker volume rm "$WORK_VOLUME" >/dev/null 2>&1 || true
fi

if [ "$status" != 0 ]; then
	echo "build.sh: the build failed. The end of os-image/orangepi5/deploy/build-output.log:" >&2
	tail -n 30 "$DEPLOY_DIR/build-output.log" >&2 || true
	exit "$status"
fi
if [ ! -f "$IMAGE" ]; then
	echo "build.sh: the build ended well, but made no $IMAGE." >&2
	exit 1
fi

bytes="$(ls -ln "$IMAGE" | awk '{ print $5 }')"
echo "The image: $IMAGE ($(du -h "$IMAGE" | cut -f 1) on disk, $((bytes / 1024 / 1024)) MB in all)."
check_args=(--board=orangepi5)
[ "$DEV" = 0 ] || check_args+=(--dev)
check_args+=(--country="$COUNTRY")
"$OS_IMAGE/check.sh" "${check_args[@]}" "$IMAGE"
