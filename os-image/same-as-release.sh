#!/usr/bin/env bash
# Checks that an SD card image carries a release of the console's software exactly: the
# files of ~/console and ~/games/get-games on the image against those of the release's
# archive (console-VERSION.tar.gz, which release.sh makes), file for file, by sha256.
#
#   os-image/same-as-release.sh [--board=orangepi4pro] IMAGE ARCHIVE
#
#   gh release download v0.3.8 --pattern 'console-*.tar.gz' --dir /tmp/release
#   os-image/same-as-release.sh os-image/deploy/2026-12-06-open-game-console.img \
#       /tmp/release/console-0.3.8.tar.gz
#
# It reads the image in a privileged Linux container, as list.sh does, and changes
# nothing. It ends non-zero, listing what differs, unless both hold the same files.
# A console made from the image then starts at that release, and takes the next one
# from the same address as every console that updated to it.
set -euo pipefail

partition=2
if [ "${1:-}" = --board=orangepi4pro ]; then
	# Orange Pi's boot loader precedes a single ext4 partition containing /boot.
	partition=1
	shift
fi
if [ $# -ne 2 ] || [ ! -f "$1" ] || [ ! -f "$2" ]; then
	sed -n '2,16s/^# \{0,1\}//p' "$0" >&2
	exit 2
fi
image_dir="$(cd "$(dirname "$1")" && pwd)"
archive_dir="$(cd "$(dirname "$2")" && pwd)"

docker run --rm --privileged --network none \
	--volume "$image_dir:/image:ro" \
	--volume "$archive_dir:/archive:ro" \
	debian:trixie bash -c '
		set -euo pipefail
		image="/image/$1"
		read -r start sectors < <(partx -g -o START,SECTORS -n "$3" "$image")
		mkdir -p /root-part /release
		mount -o "ro,noload,offset=$((start * 512)),sizelimit=$((sectors * 512))" \
			"$image" /root-part
		tar -xzf "/archive/$2" -C /release
		# Each side as "sha256  path", with the image'"'"'s games/get-games named as the
		# archive names it.
		(cd /release && find console get-games -type f -print0 | sort -z |
			xargs -0 sha256sum) >/release.sums
		(cd /root-part/home/pi && find console games/get-games -type f -print0 | sort -z |
			xargs -0 sha256sum | sed "s#  games/get-games/#  get-games/#") >/image.sums
		files=$(wc -l </release.sums)
		if diff /release.sums /image.sums >/differ; then
			echo "same-as-release.sh: the image holds the release, file for file: $files files."
		else
			echo "same-as-release.sh: the image and the release differ (< the release, > the image):" >&2
			grep "^[<>]" /differ | head -n 40 >&2
			exit 1
		fi
	' check "$(basename "$1")" "$(basename "$2")" "$partition"
