#!/usr/bin/env bash
# Starts the menu from an SD card image with no board and no TV: in a container, from
# the image's own files, on a screen that exists only in memory, drawn by the processor.
# It shows that the image's system has what the menu needs to start (Godot's libraries,
# cage, Python), and nothing of the board: not its kernel, its graphics, its sound or
# how it boots.
#
#   os-image/try-menu.sh IMAGE [FOLDER]
#
# IMAGE is a .img file from build.sh or orangepi5/build.sh. It works on a copy: the
# image is not changed. Into FOLDER (a new one in /tmp unless named) go:
#
#   console.log   what the menu's session wrote, as on a console
#   remote.html   the page the menu serves phones on port 8080, if it answered
#   menu-N.png    the screen every ten seconds, on an image with grim (a dev image)
#
# It ends non-zero unless the menu's page for phones answered and the session was still
# running after 45 seconds. It needs Docker on an arm64 machine, as build.sh does.
set -euo pipefail

usage() {
	sed -n '2,18s/^# \{0,1\}//p' "$0"
}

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
image="$1"
if [ ! -f "$image" ]; then
	echo "try-menu.sh: no such image: $image" >&2
	exit 1
fi
out="${2:-$(mktemp -d /tmp/try-menu.XXXXXX)}"
mkdir -p "$out"
out="$(cd "$out" && pwd)"
image_dir="$(cd "$(dirname "$image")" && pwd)"
image_name="$(basename "$image")"
echo "Starting the menu from $image_dir/$image_name"

status=0
docker run --rm --privileged --network none \
	--volume "$image_dir:/image:ro" \
	--volume "$out:/out" \
	debian:trixie bash -c '
		set -eu
		image=/scratch.img
		cp --sparse=always "/image/$1" "$image"
		# Mount a partition by its place in the partition table, as list.sh does.
		mount_part() {
			read -r start sectors < <(partx -g -o START,SECTORS -n "$1" "$image")
			mount -o "offset=$((start * 512)),sizelimit=$((sectors * 512))" "$image" "$2"
		}
		mkdir -p /r
		# A Raspberry Pi image has a boot partition, then the root partition. An
		# Orange Pi 5 image has the root partition alone.
		if [ "$(partx -g -o NR "$image" | wc -l)" -le 1 ]; then
			mount_part 1 /r
		else
			mount_part 2 /r
			mount_part 1 /r/boot/firmware
		fi
		mount -t proc proc /r/proc
		mount -t sysfs sys /r/sys
		mount --bind /dev /r/dev
		mount -t devpts devpts /r/dev/pts
		mount -t tmpfs -o mode=1777 tmpfs /r/dev/shm # cage keeps its screen there
		mount -t tmpfs tmpfs /r/run
		mount -t tmpfs tmpfs /r/tmp
		uid="$(chroot /r id -u pi)"
		mkdir -p "/r/run/user/$uid" /r/tmp/try
		chroot /r chown pi: "/run/user/$uid" /tmp/try
		chmod 700 "/r/run/user/$uid"
		cat >/r/tmp/try/run.sh <<"RUN"
export XDG_RUNTIME_DIR=/run/user/$(id -u) HOME=/home/pi USER=pi
# A screen in memory, which cage draws with the processor, as Godot then does too.
export WLR_BACKENDS=headless WLR_RENDERER=pixman WLR_LIBINPUT_NO_DEVICES=1
cd "$HOME"
# As console.service starts it: start-console.sh, which runs cage and keeps console.log.
sh "$HOME/console/start-console.sh" >/tmp/try/start-console.log 2>&1 &
cage=$!
answered=no
for second in $(seq 60); do
	sleep 1
	kill -0 $cage 2>/dev/null || break
	if [ "$answered" = no ] && curl -s -m 2 -o /tmp/try/remote.html http://127.0.0.1:8080/; then
		answered="after $second s"
	fi
	if [ $((second % 10)) = 0 ] && command -v grim >/dev/null; then
		display=$(ls "$XDG_RUNTIME_DIR" | grep -E "^wayland-[0-9]+$" | head -n 1)
		WAYLAND_DISPLAY=$display grim "/tmp/try/menu-$((second / 10)).png" 2>>/tmp/try/grim.log || true
	fi
	[ "$second" -lt 45 ] || [ "$answered" = no ] || break
done
running=no
kill -0 $cage 2>/dev/null && running=yes
echo "the page for phones answered: $answered"
echo "the session still running at the end: $running"
pkill -u "$(id -u)" cage 2>/dev/null
wait $cage 2>/dev/null
cp "$HOME/console/console.log" /tmp/try/ 2>/dev/null
[ -s /tmp/try/grim.log ] || rm -f /tmp/try/grim.log
[ -s /tmp/try/start-console.log ] || rm -f /tmp/try/start-console.log
[ "$answered" != no ] && [ "$running" = yes ]
RUN
		status=0
		chroot /r runuser -u pi -- sh /tmp/try/run.sh || status=$?
		rm -f /r/tmp/try/run.sh
		cp -r /r/tmp/try/. /out/
		exit $status
	' try "$image_name" || status=$?

echo "What it left is in $out:"
ls "$out" | sed 's/^/  /'
if [ "$status" != 0 ]; then
	echo "try-menu.sh: the menu did not start, or did not stay up. The end of console.log:" >&2
	tail -n 20 "$out/console.log" >&2 2>/dev/null || true
fi
exit "$status"
