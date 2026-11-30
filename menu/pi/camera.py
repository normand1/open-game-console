#!/usr/bin/env python3
"""The cameras the hand-tracking games may use, for the menu's Camera screen
(launcher/camera.gd). The choice is kept in ~/.config/console/camera.json, and
session.py hands it to a game in CONSOLE_CAMERA, which the motion library's tracker reads.

    python3 camera.py list --out=FILE          the cameras plugged in, and the one
                                               Automatic takes
    python3 camera.py preview ID --out=FILE    a small grey picture from that camera,
                                               five times a second, until stopped

A camera's ID is its name under /dev/v4l/by-id (else by-path), which stays the same
when it is unplugged and plugged back in, as /dev/videoN does not. "ribbon" is the Pi's
own camera on its ribbon connector, and "auto" whichever Automatic takes: as the
tracker does with no choice, the first USB webcam, else the ribbon camera.

`list` answers as the menu's other helpers do, in JSON written whole to FILE when it
ends. `preview` writes each picture whole over FILE (a temporary file, renamed): a line
"WIDTH HEIGHT NUMBER", NUMBER counting the pictures from 1, then each pixel's brightness,
a byte each, row by row, mirrored as the tracker shows a player. It stops by itself when the menu that started it has gone, so
a menu that quits for a game never leaves it holding the camera the game wants.

CONSOLE_CAMERA_FAKE=FILE stands in for the cameras: a JSON file
{"cameras": [{"id": "...", "name": "...", "kind": "usb"}, ...]}, whose previews are
moving stripes. CAMERA_SYS and CAMERA_DEV name another /sys and /dev, and RPICAM_HELLO,
RPICAM_VID and V4L2_CTL other programs, for dev/test_camera.py.
"""
import json
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

SYS = Path(os.environ.get("CAMERA_SYS") or "/sys")
DEV = Path(os.environ.get("CAMERA_DEV") or "/dev")
RPICAM_HELLO = os.environ.get("RPICAM_HELLO") or "rpicam-hello"
RPICAM_VID = os.environ.get("RPICAM_VID") or "rpicam-vid"
V4L2_CTL = os.environ.get("V4L2_CTL") or "v4l2-ctl"
FAKE = os.environ.get("CONSOLE_CAMERA_FAKE", "")
SIZE = (320, 240)
RATE = 5  # pictures a second: enough to tell one camera from another, and cheap
LONGEST = 15 * 60  # seconds a preview runs at most, whatever happens to the menu


class Failed(Exception):
    def __init__(self, why: str, detail: str = "") -> None:
        super().__init__(detail or why)
        self.why = why
        self.detail = detail


# ---------------------------------------------------------------------- finding them

def stable_id(device: Path) -> str:
    """The name for `device` that survives unplugging: its link in /dev/v4l/by-id, else
    in by-path (the USB socket it is in), else the device itself."""
    target = os.path.realpath(device)
    for folder in ("by-id", "by-path"):
        try:
            links = sorted((DEV / "v4l" / folder).iterdir())
        except OSError:
            continue
        for link in links:
            if link.name.endswith("-video-index0") and os.path.realpath(link) == target:
                return str(link)
    return str(device)


def usb_cameras() -> list[dict]:
    """Each USB webcam, by the first of its video devices (the others are its metadata,
    and on some an infrared camera), in the order the tracker would look at them."""
    found = []
    nodes = (SYS / "class" / "video4linux").glob("video*")
    for node in sorted(nodes, key=lambda path: int(path.name[len("video"):] or 0)):
        try:
            on_usb = "/usb" in os.path.realpath(node / "device")
            first = (node / "index").read_text().strip() == "0"
            name = (node / "name").read_text().splitlines()[0].strip()
        except (OSError, ValueError, IndexError):
            continue
        if on_usb and first:
            device = DEV / node.name
            found.append({"id": stable_id(device), "name": name or node.name, "kind": "usb",
                          "device": str(device)})
    # Two of the same camera: number the second and after, so the list tells them apart.
    seen: dict[str, int] = {}
    for camera in found:
        seen[camera["name"]] = seen.get(camera["name"], 0) + 1
        if seen[camera["name"]] > 1:
            camera["name"] += f" {seen[camera['name']]}"
    return found


def ribbon_cameras() -> list[dict]:
    """The camera on the Pi's ribbon connector, if libcamera finds one there. A webcam
    can be in libcamera's list too: it is left out, as usb_cameras() has it."""
    try:
        listed = subprocess.run([RPICAM_HELLO, "--list-cameras"], capture_output=True, text=True,
                                timeout=15).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    for line in listed.splitlines():
        entry = re.match(r"\s*\d+\s*:\s*(\S+).*\((.*)\)\s*$", line)
        if entry and "usb" not in entry[2].lower():
            return [{"id": "ribbon", "name": f"Pi camera ({entry[1]})", "kind": "ribbon"}]
    return []


def cameras() -> list[dict]:
    if FAKE:
        return json.loads(Path(FAKE).read_text()).get("cameras", [])
    return usb_cameras() + ribbon_cameras()


def look() -> dict:
    found = cameras()
    return {"ok": True, "cameras": found, "auto": found[0]["id"] if found else ""}


def resolve(choice: str, found: list[dict]) -> dict | None:
    """The camera `choice` names, among those found; "auto" is the first."""
    if choice in ("", "auto"):
        return found[0] if found else None
    for camera in found:
        if camera["id"] == choice:
            return camera
    return None


# ------------------------------------------------------------------------ previews

def write_picture(out: str, width: int, height: int, number: int, grey: bytes) -> None:
    part = out + ".part"
    with open(part, "wb") as file:
        file.write(b"%d %d %d\n" % (width, height, number))
        file.write(grey)
    os.replace(part, out)


def mirrored(grey: bytes, width: int, height: int) -> bytes:
    return b"".join(grey[row * width:(row + 1) * width][::-1] for row in range(height))


def read_exactly(stream, size: int) -> bytes | None:
    data = bytearray()
    while len(data) < size:
        chunk = stream.read(size - len(data))
        if not chunk:
            return None
        data += chunk
    return bytes(data)


def open_usb(device: str) -> tuple[subprocess.Popen, int, int, int]:
    """v4l2-ctl streaming `device` small and slow, as YUYV: two bytes a pixel, the
    brightness first."""
    # The preview of the row before may hold the camera a moment longer: try a few times.
    for attempt in range(4):
        asked = subprocess.run(
            [V4L2_CTL, "--device", device, f"--set-fmt-video=width={SIZE[0]},height={SIZE[1]},pixelformat=YUYV",
             f"--set-parm={RATE}", "--get-fmt-video"], capture_output=True, text=True, timeout=15).stdout
        if "Width/Height" in asked:
            break
        time.sleep(0.5)
    given = re.search(r"Width/Height\s*:\s*(\d+)/(\d+)", asked)
    if not given or "'YUYV'" not in asked:
        raise Failed("camera", f"{device} does not send YUYV pictures")
    width, height = int(given[1]), int(given[2])
    process = subprocess.Popen([V4L2_CTL, "--device", device, "--stream-mmap", "--stream-to=-"],
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    return process, width, height, width * height * 2


def ribbon_row(width: int) -> int:
    """How many bytes rpicam-vid writes for each row of brightness.

    A Pi 5 pads every row: its image processor (PiSP) makes a row of colour a multiple
    of 64 bytes long, and a row of brightness twice that. That is 384 bytes for 320
    pixels, measured on a Pi 5 with rpicam-apps 1.13. Read as if it had no padding,
    the picture comes out sheared and different every time.
    """
    if any((SYS / "bus" / "platform" / "devices").glob("*.pisp_be")):
        return 2 * (-(-(width // 2) // 64) * 64)
    return width


def open_ribbon() -> tuple[subprocess.Popen, int, int, int]:
    """rpicam-vid sending YUV 4:2:0: each picture's brightness first, then its colour."""
    width, height = SIZE
    process = subprocess.Popen(
        [RPICAM_VID, "--nopreview", "--timeout", "0", "--codec", "yuv420", "--width", str(width),
         "--height", str(height), "--framerate", str(RATE), "--output", "-"],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    return process, width, height, ribbon_row(width) * height * 3 // 2


def preview(choice: str, out: str) -> None:
    # Stopped by the menu: leave through the `finally` below, which lets the camera go.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    parent = os.getppid()
    if parent == 1:  # the menu has gone already
        return
    began = time.monotonic()

    def go_on() -> bool:
        return os.getppid() == parent and time.monotonic() - began < LONGEST

    camera = resolve(choice, cameras())
    if camera is None:
        raise Failed("missing", f"no camera {choice} is plugged in")
    if FAKE:
        width, height = SIZE
        shift = sum(camera["id"].encode()) % 40
        step = 1
        while go_on():
            row = bytes(40 + 170 * (((x + shift + step * 6) // 20) % 2) for x in range(width))
            write_picture(out, width, height, step, row * height)
            step += 1
            time.sleep(1 / RATE)
        return
    if camera["kind"] == "ribbon":
        process, width, height, frame = open_ribbon()
        row = ribbon_row(width)
    else:
        process, width, height, frame = open_usb(camera["device"])
    number = 0
    try:
        while go_on():
            data = read_exactly(process.stdout, frame)
            if data is None:
                raise Failed("camera", f"{camera['name']} stopped sending pictures")
            if camera["kind"] != "ribbon":
                grey = data[0::2]
            else:  # each row's pixels, without what a Pi 5 puts after them
                grey = b"".join(data[y * row:y * row + width] for y in range(height))
            number += 1
            write_picture(out, width, height, number, mirrored(grey, width, height))
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()


# ------------------------------------------------------------------------------ main

def main() -> None:
    out = ""
    args = []
    for arg in sys.argv[1:]:
        if arg.startswith("--out="):
            out = arg[len("--out="):]
        else:
            args.append(arg)
    if args[:1] == ["preview"] and len(args) == 2 and out:
        try:
            preview(args[1], out)
        except (Failed, OSError, subprocess.TimeoutExpired) as error:
            sys.exit(f"camera.py: {error}")
        return
    try:
        if args[:1] == ["list"]:
            answer = look()
        else:
            answer = {"ok": False, "why": "usage", "detail": __doc__.strip().splitlines()[0]}
    except Failed as failed:
        answer = {"ok": False, "why": failed.why, "detail": failed.detail}
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        answer = {"ok": False, "why": "error", "detail": str(error)}
    text = json.dumps(answer)
    if not out:
        print(text)
        return
    part = out + ".part"
    with open(part, "w") as file:
        file.write(text)
    os.replace(part, out)


if __name__ == "__main__":
    main()
