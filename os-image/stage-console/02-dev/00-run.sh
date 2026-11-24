#!/bin/bash -e
# build.sh --dev only (CONSOLE_DEV=1). The SSH key and SSH on come from pi-gen's own
# settings, which build.sh adds for --dev (stage2 applies them). This adds what the
# repo's scripts use over SSH: grim takes the screenshots in menu/README.md and the
# dev/ontv.sh scripts.

if [ "${CONSOLE_DEV:-0}" != 1 ]; then
	echo "Not a dev build: nothing to add."
	exit 0
fi

on_chroot <<EOF
apt-get -o Acquire::Retries=3 install --no-install-recommends -y grim
EOF
