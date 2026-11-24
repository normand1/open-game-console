#!/bin/sh
# Makes the Python environment the hand tracker runs in (venv/, about 150 MB, needs the
# internet the first time). deploy.sh runs this on the Pi; it is safe to run again.

set -eu
cd "$(dirname "$(readlink -f "$0")")"

if [ ! -x venv/bin/python ]; then
    python3 -m venv venv || { echo "No venv module: sudo apt install python3-venv"; exit 1; }
fi
venv/bin/pip install --quiet --disable-pip-version-check -r requirements.txt

command -v rpicam-vid >/dev/null || echo "rpicam-vid is missing: sudo apt install rpicam-apps-lite"
command -v v4l2-ctl >/dev/null || echo "v4l2-ctl is missing, which a USB webcam needs: sudo apt install v4l-utils"

usb_camera() {
    for device in /sys/class/video4linux/video*; do
        case "$(readlink -f "$device/device")" in */usb*) return 0 ;; esac
    done
    return 1
}
if ! usb_camera && command -v rpicam-hello >/dev/null &&
        ! rpicam-hello --list-cameras 2>/dev/null | grep -q "^ *0 :"; then
    echo "No camera found. Plug in a USB webcam, or check the ribbon camera's cable."
fi
echo "Motion tracking test is set up."
