#!/bin/sh
# Reads the programs the menu needs into memory while the boot logo is still on screen.
# console-preload.service runs it in the background early in boot. Without it, those
# programs load from the SD card after the logo has gone, and the screen stays black
# for about two seconds longer.
#
# Measured on a Pi 4 (power-on to the menu's first frame / black time after the logo):
#   no preload               20.4 s / 7.4 s
#   this list                19.5 s / 5.1 s
#   this list + the graphics driver's own libraries (libLLVM, 118 MB)
#                            19.5 s / 5.3 s   - more to read than boot has time for

here=$(dirname "$(readlink -f "$0")")
godot=${GODOT:-$HOME/godot/godot}

# The libraries cage and Godot link against.
libs=$(ldd /usr/bin/cage "$godot" 2>/dev/null | awk '$2 == "=>" && $3 ~ /^\// { print $3 }' | sort -u)

# shellcheck disable=SC2086
cat /usr/bin/cage $libs /usr/lib/*/libgallium-*.so /usr/lib/*/dri/*.so \
    /usr/bin/python3 /usr/bin/wlr-randr "$here"/session.py \
    "$godot" "$here"/launcher/* "$here"/launcher/*/* >/dev/null 2>&1
exit 0
