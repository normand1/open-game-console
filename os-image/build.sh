#!/usr/bin/env bash
# Builds the console's SD card image with pi-gen, Raspberry Pi's own image builder, in
# Docker. The Mac cannot write ext4, so all of it happens in a Linux container.
#
#   os-image/build.sh          the console's image, for a card that leaves the house
#   os-image/build.sh --dev    the same with this Mac's SSH key and SSH on
#
# Makes Raspberry Pi OS Lite, 64-bit, on Debian trixie, with a pi user and the name
# open-game-console, puts the console on it (stage-console/), checks it (check.sh), and
# writes it to os-image/deploy/. README.md has how long it takes and what it needs.
#
#   KEEP_WORK=1 os-image/build.sh   keeps pi-gen's work volume (every stage's files)
#   DEV_KEY=~/.ssh/other.pub os-image/build.sh --dev   another public key
#   os-image/build.sh --country=GB   the Wi-Fi country the image carries (US unless
#                                    said); the menu's Wi-Fi screen changes it

# Written for the Mac's bash 3.2.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/.." && pwd)"

# The tag 2026-10-06-raspios-trixie-arm64, the newest trixie arm64 release. wizardbox's
# /boot/firmware/issue.txt names this commit: it runs the OS this builds.
PI_GEN_URL=https://github.com/RPi-Distro/pi-gen.git
PI_GEN_COMMIT=b2cd98a9ee08a31ef7d0110ed09f2492bbd972ec
PI_GEN_DIR="$HERE/pi-gen"
DEPLOY_DIR="$HERE/deploy"
PARTS_DIR="$HERE/parts"

# The parts the image is made from, in os-image/parts/ (git ignores it).
# Godot 4.7.2, the official Linux arm64 build: the file in
# https://github.com/godotengine/godot-builds/releases/download/4.7.2-stable/Godot_v4.7.2-stable_linux.arm64.zip
# whose sha512 that release's SHA512-SUMS.txt gives. wizardbox's ~/godot/godot is the
# same file.
GODOT_FILE=Godot_v4.7.2-stable_linux.arm64
GODOT_SHA256=3fcb80f4fe794e3859360eb641d8c41d8ffe2c2e54ba1981e55a76851d5ed1f4
# Box64 0.4.4 for Get Games (store/dev/pack-box64.sh). store/pi/setup-runtimes.sh
# checks its sha256 as it unpacks it.
BOX64_FILE=box64-0.4.4-rpi4.tar.xz

DOCKER_IMAGE="open-game-console-pi-gen:${PI_GEN_COMMIT:0:12}"
CONTAINER=open-game-console-pi-gen
WORK_VOLUME=open-game-console-pi-gen-work
KEEP_WORK="${KEEP_WORK:-0}"
DEV=0
DEV_KEY="${DEV_KEY:-$HOME/.ssh/id_ed25519.pub}"
# The Wi-Fi country the image carries (TASK-10's decision): its radio is on from the first
# boot, so a console with no cable can raise its setup hotspot. The menu's Wi-Fi screen
# changes it.
COUNTRY=US
# The work volume and the image both land on the Mac's disk (Docker's disk is a file
# on it). A build with the console took 14 GB at most, the image included.
NEEDS_FREE_GB=20

usage() {
	sed -n '2,13s/^# \{0,1\}//p' "$0"
}

while [ $# -gt 0 ]; do
	case "$1" in
	-h | --help)
		usage
		exit 0
		;;
	--dev)
		DEV=1
		;;
	--country=[A-Z][A-Z])
		COUNTRY="${1#--country=}"
		;;
	*)
		echo "build.sh: unknown option: $1" >&2
		exit 2
		;;
	esac
	shift
done

if ! docker info >/dev/null 2>&1; then
	echo "build.sh: Docker is not running." >&2
	exit 1
fi
arch="$(docker info --format '{{.Architecture}}')"
if [ "$arch" != aarch64 ] && [ "$arch" != arm64 ]; then
	# pi-gen's build-docker.sh shows how to register QEMU for this. Not tried here.
	echo "build.sh: Docker's machine is $arch. This script runs pi-gen natively, on" >&2
	echo "  arm64 only (an Apple Silicon Mac)." >&2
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

# The parts, checked before the build rather than seven minutes into it.
if [ ! -f "$PARTS_DIR/$GODOT_FILE" ]; then
	echo "build.sh: os-image/parts/$GODOT_FILE is missing. Get the official build:" >&2
	echo "  curl -LO https://github.com/godotengine/godot-builds/releases/download/4.7.2-stable/$GODOT_FILE.zip" >&2
	echo "  unzip $GODOT_FILE.zip -d os-image/parts/" >&2
	exit 1
fi
godot_sum="$(shasum -a 256 "$PARTS_DIR/$GODOT_FILE" | cut -d ' ' -f 1)"
if [ "$godot_sum" != "$GODOT_SHA256" ]; then
	echo "build.sh: os-image/parts/$GODOT_FILE has sha256 $godot_sum," >&2
	echo "  not the official build's $GODOT_SHA256." >&2
	exit 1
fi
if [ ! -f "$PARTS_DIR/$BOX64_FILE" ]; then
	echo "build.sh: os-image/parts/$BOX64_FILE is missing. store/README.md (Runtimes)" >&2
	echo "  says how it is made: store/dev/pack-box64.sh, from wizardbox's Box64 tree." >&2
	exit 1
fi
if [ "$DEV" = 1 ] && [ ! -f "$DEV_KEY" ]; then
	echo "build.sh: --dev puts a public key on the image, and $DEV_KEY is not there." >&2
	echo "  Name another: DEV_KEY=~/.ssh/other.pub os-image/build.sh --dev" >&2
	exit 1
fi

# pi-gen, fetched at its pinned commit into a folder git ignores.
if [ ! -d "$PI_GEN_DIR/.git" ]; then
	rm -rf "$PI_GEN_DIR"
	mkdir -p "$PI_GEN_DIR"
	git -C "$PI_GEN_DIR" init -q
	git -C "$PI_GEN_DIR" remote add origin "$PI_GEN_URL"
fi
if [ "$(git -C "$PI_GEN_DIR" rev-parse -q --verify HEAD || true)" != "$PI_GEN_COMMIT" ]; then
	echo "Fetching pi-gen $PI_GEN_COMMIT"
	git -C "$PI_GEN_DIR" fetch -q --depth 1 origin "$PI_GEN_COMMIT"
	git -C "$PI_GEN_DIR" checkout -q --detach FETCH_HEAD
fi
if [ -n "$(git -C "$PI_GEN_DIR" status --porcelain)" ]; then
	echo "build.sh: os-image/pi-gen has been changed. Delete it and run build.sh again" >&2
	echo "  to fetch it afresh; put changes in a stage of this folder instead." >&2
	exit 1
fi

# The stages: pi-gen's Lite ones, then each os-image/stage-* folder in name order
# (stage-console). Only the last stage is made into an image, so it needs an
# EXPORT_IMAGE file.
STAGES="stage0 stage1 stage2"
STAGE_MOUNTS=()
for dir in "$HERE"/stage-*; do
	[ -d "$dir" ] || continue
	name="$(basename "$dir")"
	STAGES="$STAGES $name"
	STAGE_MOUNTS+=(--volume "$dir:/pi-gen/$name:ro")
done
EXPORT_STAGE="${STAGES##* }"

# The settings that change from build to build, read by pi-gen after pi-gen-config.
# It holds the password, so it lives outside the repo and goes when the build ends.
IMG_DATE="$(date +%Y-%m-%d)"
IMG_SUFFIX=""
[ "$DEV" = 0 ] || IMG_SUFFIX="-dev"
IMAGE="$DEPLOY_DIR/$IMG_DATE-open-game-console$IMG_SUFFIX.img"
EXTRA_DIR="$(mktemp -d)"
trap 'rm -rf "$EXTRA_DIR"' EXIT
cat >"$EXTRA_DIR/config" <<EOF
IMG_DATE=$IMG_DATE
STAGE_LIST="$STAGES"
FIRST_USER_PASS=$(openssl rand -hex 16)
WPA_COUNTRY=$COUNTRY
EOF
if [ "$DEV" = 1 ]; then
	# stage2 applies these: SSH on, this key in ~/.ssh/authorized_keys, no passwords.
	cat >>"$EXTRA_DIR/config" <<EOF
ENABLE_SSH=1
PUBKEY_SSH_FIRST_USER="$(head -n 1 "$DEV_KEY")"
PUBKEY_ONLY_SSH=1
EOF
fi

echo "Building the container for pi-gen ($DOCKER_IMAGE)"
docker build -q --build-arg BASE_IMAGE=docker.io/debian:trixie \
	-t "$DOCKER_IMAGE" "$PI_GEN_DIR" >/dev/null

version="$(cat "$REPO/menu/pi/VERSION" 2>/dev/null || echo unknown)"
commit="$(git -C "$REPO" rev-parse --short HEAD 2>/dev/null || echo none)"
if [ -n "$(git -C "$REPO" status --porcelain -- menu/pi store 2>/dev/null)" ]; then
	commit="$commit, with changes not committed"
fi
mkdir -p "$DEPLOY_DIR"
if [ "$DEV" = 1 ]; then
	echo "A dev build: SSH on, with the key in $DEV_KEY."
fi
echo "The console's software: $version, from commit $commit."
echo "Building the image: stages $STAGES."
echo "Only pi-gen's steps show here. All it says goes to os-image/deploy/build-output.log."
start=$(date +%s)
# Run in the background and wait, so Ctrl-C reaches this script and stops the
# container (pi-gen's build-docker.sh does the same).
docker run --rm --name "$CONTAINER" --privileged \
	--volume "$WORK_VOLUME:/pi-gen/work" \
	--volume "$DEPLOY_DIR:/pi-gen/deploy" \
	--volume "$HERE/pi-gen-config:/pi-gen/config:ro" \
	--volume "$EXTRA_DIR/config:/pi-gen/extra-config:ro" \
	${STAGE_MOUNTS[@]+"${STAGE_MOUNTS[@]}"} \
	--volume "$REPO/menu/pi:/console-src/menu:ro" \
	--volume "$REPO/store:/console-src/store:ro" \
	--volume "$PARTS_DIR:/console-src/parts:ro" \
	--env GIT_HASH="$PI_GEN_COMMIT" \
	--env STAGES="$STAGES" \
	--env EXPORT_STAGE="$EXPORT_STAGE" \
	--env CONSOLE_DEV="$DEV" \
	--env GODOT_FILE="$GODOT_FILE" \
	"$DOCKER_IMAGE" \
	bash -o pipefail -c '
		cd /pi-gen
		for stage in $STAGES; do
			if [ "$stage" != "$EXPORT_STAGE" ] && [ -w "$stage" ]; then
				touch "$stage/SKIP_IMAGES"
			fi
		done
		status=0
		./build.sh -c /pi-gen/extra-config 2>&1 | tee deploy/build-output.log |
			grep --line-buffered "^\[[0-9:]*\] " || status=$?
		cp -f work/*/build.log deploy/build.log 2>/dev/null
		exit $status
	' &
build_pid=$!
trap 'echo "Stopping the build"; docker stop -t 5 "$CONTAINER" >/dev/null 2>&1' INT TERM
status=0
wait "$build_pid" || status=$?
trap - INT TERM
elapsed=$(($(date +%s) - start))
echo "pi-gen ran for $((elapsed / 60)) min $((elapsed % 60)) s, and ended with status $status."

work_size="$(docker run --rm --volume "$WORK_VOLUME:/work" "$DOCKER_IMAGE" du -sh /work | cut -f 1)"
if [ "$KEEP_WORK" = 1 ]; then
	echo "pi-gen's work volume ($WORK_VOLUME) holds $work_size, and is kept."
else
	echo "pi-gen's work volume held $work_size. Removing it."
	docker volume rm "$WORK_VOLUME" >/dev/null
fi

if [ "$status" != 0 ]; then
	echo "build.sh: the build failed. The end of os-image/deploy/build-output.log:" >&2
	tail -n 30 "$DEPLOY_DIR/build-output.log" >&2 || true
	exit "$status"
fi
if [ ! -f "$IMAGE" ]; then
	echo "build.sh: pi-gen ended well, but made no $IMAGE." >&2
	exit 1
fi

# setup-pi.sh keeps cmdline.txt as it found it, in cmdline.txt.before-console, for its
# undo, but not when it writes an image (setup-pi.sh image): there the copy would be
# made before pi-gen names the root partition, and say root=ROOTDEV. An image built
# before that change may still have one: give it the partition's id. The boot partition
# is FAT, which the container can write.
docker run --rm --privileged --network none --volume "$DEPLOY_DIR:/deploy" \
	debian:trixie bash -c '
		set -eu
		image="/deploy/$1"
		read -r start sectors < <(partx -g -o START,SECTORS -n 1 "$image")
		mkdir -p /boot-part
		mount -o "offset=$((start * 512)),sizelimit=$((sectors * 512))" "$image" /boot-part
		before=/boot-part/cmdline.txt.before-console
		if [ -f "$before" ] && grep -q "root=ROOTDEV" "$before"; then
			root="$(grep -o "root=PARTUUID=[0-9a-f-]*" /boot-part/cmdline.txt)"
			sed -i "s/root=ROOTDEV/$root/" "$before"
			echo "cmdline.txt.before-console now says $root, as cmdline.txt does."
		fi
		umount /boot-part
	' fix "$(basename "$IMAGE")"

echo "The image: $IMAGE ($(du -h "$IMAGE" | cut -f 1) on disk, $(($(stat -f %z "$IMAGE") / 1024 / 1024)) MB in all)."
check_args=()
[ "$DEV" = 0 ] || check_args=(--dev)
check_args+=(--country="$COUNTRY")
"$HERE/check.sh" ${check_args[@]+"${check_args[@]}"} "$IMAGE"
