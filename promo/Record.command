#!/bin/zsh
set -eu
cd "${0:A:h}"
mkdir -p out
swiftc -suppress-warnings capture/record.swift -o out/record
movie="$PWD/out/Console-$(date +%Y%m%d-%H%M%S).mp4"
echo "Recording My Games and Send games only. Drag Star Catch.nes onto Drop games here now. Recording stops after 30 seconds."
out/record "$movie" 30
echo "Saved $movie"
