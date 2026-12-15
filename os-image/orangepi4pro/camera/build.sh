#!/bin/sh
# Run from a scratch directory on the board or in the image chroot.
# $1 is the pinned source tree. $2, if given, is a prepared kernel header tree.
set -eu
here=$(dirname "$(readlink -f "$0")")
source_dir=$(realpath "$1")
kernel=6.6.98-sun60iw2
headers=${2:-}
if [ -z "$headers" ]; then
    # Keep the running system's headers and packages intact. The tools in
    # Orange Pi's package were built for x86, so rebuild them for arm64 here.
    test "$(uname -r)" = "$kernel"
    dpkg-deb -x /opt/linux-headers-current-sun60iw2_*_arm64.deb .
    headers="$PWD/usr/src/linux-headers-$kernel"
    (
        cd "$headers"
        find scripts -type f \( -name '*.o' -o -name fixdep -o -name mk_elfconfig \
            -o -name conf -o -name modpost \) -exec mv {} {}.cross \;
        make -s -j4 olddefconfig
        make -s -j4 scripts
        make -s -j4 M=scripts/mod/
    )
fi

# Only copy sources listed in the manifest, never a Makefile or a stale .o.
mkdir driver
(
    cd driver
    while read -r _ file; do
        install -D -m 644 "$source_dir/$file" "$file"
    done < "$here/sources.sha256"
    sha256sum --check --status "$here/sources.sha256"
    patch -s --fuzz=0 -p1 < "$here/ov5647.patch"
    sensor="$PWD/bsp/drivers/vin/modules/sensor"
    printf 'obj-m := ov5647.o\nccflags-y += -I%s/bsp/include\n' "$PWD" > "$sensor/Kbuild"
    make -s -j4 -C "$headers" M="$sensor" modules
    cp "$sensor/ov5647.ko" ..
)
test "$(/usr/sbin/modinfo -F vermagic ./ov5647.ko)" = "$(/usr/sbin/modinfo -k "$kernel" -F vermagic imx219)"
cc -std=gnu11 -O3 -Wall -Wextra -Werror "$here/capture.c" "$here/picture.c" -lm -o rpicam-vid
