#!/usr/bin/env bash
# Lists paths on an SD card image from a privileged Docker container, since the Mac
# cannot read the image's root partition (ext4).
#
#   os-image/list.sh [-c] [IMAGE] PATH...
#
# IMAGE is a .img file; left out, the newest in os-image/deploy/. A PATH is where the
# file will be on the Pi: the root partition is /, the boot partition /boot/firmware.
# Both are mounted read-only, and nothing on the image changes. An Orange Pi 5 image
# (orangepi5/) has one partition, with /boot in it.
#
#   -c   print the files instead of listing them
#
#   os-image/list.sh /home/pi
#   os-image/list.sh -c /etc/hostname /boot/firmware/issue.txt
#   os-image/list.sh os-image/open-game-console-lite.img /home
#
# It ends non-zero when a path is not there, so a check can rely on it. It lists from
# inside the image (with chroot), so owners are named as the image names them; that
# runs the image's own ls, which needs an arm64 machine (an Apple Silicon Mac).
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"

usage() {
	sed -n '2,19s/^# \{0,1\}//p' "$0"
}

mode=list
if [ "${1:-}" = -c ]; then
	mode=cat
	shift
fi
case "${1:-}" in
-h | --help)
	usage
	exit 0
	;;
"")
	usage >&2
	exit 2
	;;
esac

if [ -f "$1" ] && [ "${1%.img}" != "$1" ]; then
	image="$1"
	shift
else
	image="$(ls -t "$HERE"/deploy/*.img 2>/dev/null | head -n 1 || true)"
	if [ -z "$image" ]; then
		echo "list.sh: no image in os-image/deploy/; run build.sh, or name one." >&2
		exit 1
	fi
fi
if [ $# -eq 0 ]; then
	echo "list.sh: name a path to list." >&2
	exit 2
fi
image_dir="$(cd "$(dirname "$image")" && pwd)"
image_name="$(basename "$image")"
echo "$image_dir/$image_name" >&2

docker run --rm --privileged --network none \
	--volume "$image_dir:/image:ro" \
	debian:trixie bash -c '
		set -eu
		mode="$1"
		image="/image/$2"
		shift 2
		# Mount a partition by its place in the partition table, not as a device:
		# partition devices made after the container starts do not show in its /dev.
		mount_part() {
			read -r start sectors < <(partx -g -o START,SECTORS -n "$1" "$image")
			mount -o "ro,offset=$((start * 512)),sizelimit=$((sectors * 512))$3" \
				"$image" "$2"
		}
		mkdir -p /root-part
		# A Raspberry Pi image has a boot partition, then the root partition. An
		# Orange Pi 5 image (Armbian) has the root partition alone, /boot in it.
		if [ "$(partx -g -o NR "$image" | wc -l)" -le 1 ]; then
			mount_part 1 /root-part ",noload"
		else
			mount_part 2 /root-part ",noload"
			if [ -d /root-part/boot/firmware ]; then
				mount_part 1 /root-part/boot/firmware ""
			fi
		fi
		status=0
		for path in "$@"; do
			if [ "$mode" = cat ]; then
				chroot /root-part cat -- "$path" || status=1
			else
				echo "== $path"
				chroot /root-part ls -la -- "$path" || status=1
			fi
		done
		exit $status
	' list "$mode" "$image_name" "$@"
