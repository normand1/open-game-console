# The container an Orange Pi 4 Pro's image is made in (build.sh): Debian's own image,
# with the tools make-image.sh works the card's image with. bsdtar unpacks Orange
# Pi's archive, which is a 7z.
FROM debian:trixie
RUN apt-get update \
	&& apt-get install -y --no-install-recommends \
		ca-certificates e2fsprogs fdisk libarchive-tools parted rsync util-linux \
	&& rm -rf /var/lib/apt/lists/*
