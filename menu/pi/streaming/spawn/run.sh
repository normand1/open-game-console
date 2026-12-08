#!/bin/sh
# Spawn's games on the TV, played from a Mac on the network. Spawn's games draw with
# WebGPU, which no Raspberry Pi's browser gives a page, so the console cannot draw
# them itself: a Mac running Console Stream (desktop/mac/stream in the console's
# repository) draws them, and ../stream_client.py shows its picture here, plays its
# sound, and sends back what the console's keyboards, mice and gamepads do.
# ../setup-stream.sh fetches the player it shows the picture in.
exec python3 ../stream_client.py "$@"
