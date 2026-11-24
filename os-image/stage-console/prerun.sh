#!/bin/bash -e
# pi-gen runs this before the stage's steps: the console's stage starts from a copy of
# stage2's system (Raspberry Pi OS Lite).

if [ ! -d "${ROOTFS_DIR}" ]; then
	copy_previous
fi
