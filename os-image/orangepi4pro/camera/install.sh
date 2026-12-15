#!/bin/sh
# Run as root from the build directory. systemd picks this up at the next
# boot, or after a daemon-reload and restart of the console service.
set -eu
here=$(dirname "$(readlink -f "$0")")
kernel=6.6.98-sun60iw2
bin=/usr/local/lib/console/camera
units=/etc/systemd/system
test -d "/lib/modules/$kernel"
test -x ./rpicam-vid
test "$(/usr/sbin/modinfo -F vermagic ./ov5647.ko)" = "$(/usr/sbin/modinfo -k "$kernel" -F vermagic imx219)"
install -D -m 644 ov5647.ko "/lib/modules/$kernel/extra/ov5647.ko"
depmod -a "$kernel"
install -D -m 755 rpicam-vid "$bin/rpicam-vid"
ln -sfn rpicam-vid "$bin/rpicam-hello"
install -D -m 644 "$here/console-camera.service" "$units/console-camera.service"
install -D -m 644 "$here/ov5647.conf" "$units/console.service.d/ov5647.conf"
