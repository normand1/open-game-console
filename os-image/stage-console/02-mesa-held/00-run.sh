#!/bin/bash -e
# Holds the image's Mesa (the graphics drivers) at the version build.sh names in
# MESA_VERSION, whose six packages it has put in os-image/parts/mesa-held/ and checked.
#
# pi-gen takes whatever Raspberry Pi's archive has on the day. The image built on
# 5 Dec 2026 took Mesa 26.2.8 where the one published two days before has 26.2.7, and
# on a Pi 5 its menu closed as soon as it started, over and over. The same build with
# 26.2.7 put back started. The hold keeps a later "apt upgrade" from bringing the newer
# one in. README.md, "Mesa is held at 26.2.7", has when to let go.

SRC=/console-src/parts/mesa-held
PACKAGES="libegl-mesa0 libgbm1 libgl1-mesa-dri libglx-mesa0 mesa-libgallium mesa-vulkan-drivers"

mkdir -p "${ROOTFS_DIR}/var/tmp/mesa-held"
for package in ${PACKAGES}; do
	cp "${SRC}/${package}_${MESA_VERSION}_arm64.deb" "${ROOTFS_DIR}/var/tmp/mesa-held/"
done

on_chroot <<EOF
set -e
dpkg -i /var/tmp/mesa-held/*.deb
rm -rf /var/tmp/mesa-held
apt-mark hold ${PACKAGES}
dpkg -l | grep -iE "mesa|libgbm" | awk '{print "mesa-held:", \$1, \$2, \$3}'
EOF
