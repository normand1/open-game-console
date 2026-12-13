# The container build.sh works in: Debian with what unpacks, grows and mounts an image.
# Nothing of the console is in it: the image's own system installs its packages.
FROM debian:trixie
RUN apt-get update \
	&& apt-get install -y --no-install-recommends \
		ca-certificates e2fsprogs fdisk gdisk parted rsync util-linux xz-utils \
	&& rm -rf /var/lib/apt/lists/*
