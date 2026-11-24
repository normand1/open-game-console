#!/usr/bin/env python3
"""What a console in someone else's house can have read out: for the menu's About
screen (launcher/about.gd) and its notice when the power supply is too weak.

    python3 about.py --out=FILE

writes one JSON answer, whole (renamed into place):

    {"ok": true, "version": "0.1.0", "name": "open-game-console",
     "wired": "192.168.1.3", "wifi": "192.168.1.13",
     "free": 21208924160, "size": 30805991424,
     "temperature": 56.9,
     "power_low_now": false, "power_low_since_start": false,
     "hot_now": false, "slowed_now": false,
     "system": "Debian GNU/Linux 13 (trixie)", "kernel": "6.18.50+rpt-rpi-v8",
     "model": "Raspberry Pi 4 Model B Rev 1.2"}

A value it cannot read is null, or "" for words. The power and heat flags are the
firmware's (vcgencmd get_throttled): bit 0 under-voltage now, 16 since power-on, 2
throttled now, 3 at the soft temperature limit now.

CONSOLE_ABOUT_FAKE=FILE answers with the values in FILE (JSON) over the real ones,
to see the screen's warning without a weak power supply.
"""
import json
import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOME = Path.home()


def run(*command: str) -> str:
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def addresses() -> tuple[str, str]:
    """The first private IPv4 address on a cable and on Wi-Fi, from `ip`."""
    wired = wifi = ""
    for line in run("ip", "-4", "-o", "addr", "show").splitlines():
        parts = line.split()
        if len(parts) < 4 or parts[1] == "lo":
            continue
        address = parts[3].split("/")[0]
        if parts[1].startswith("wl"):
            wifi = wifi or address
        else:
            wired = wired or address
    return wired, wifi


def temperature() -> float | None:
    try:
        return round(int(Path("/sys/class/thermal/thermal_zone0/temp").read_text()) / 1000, 1)
    except (OSError, ValueError):
        said = run("vcgencmd", "measure_temp")  # temp=56.9'C
        try:
            return float(said.split("=")[1].split("'")[0])
        except (IndexError, ValueError):
            return None


def throttled() -> int | None:
    said = run("vcgencmd", "get_throttled")  # throttled=0x50000
    try:
        return int(said.split("=")[1], 16)
    except (IndexError, ValueError):
        return None


def release() -> str:
    try:
        for line in Path("/etc/os-release").read_text().splitlines():
            if line.startswith("PRETTY_NAME="):
                return line.split("=", 1)[1].strip('"')
    except OSError:
        pass
    return ""


def about() -> dict:
    try:
        version = (HERE / "VERSION").read_text().strip()
    except OSError:
        version = ""
    wired, wifi = addresses()
    disk = shutil.disk_usage(HOME)
    flags = throttled()
    try:
        model = Path("/proc/device-tree/model").read_text().strip("\0 \n")
    except OSError:
        model = ""
    answer = {
        "ok": True, "version": version, "name": socket.gethostname(),
        "wired": wired, "wifi": wifi, "free": disk.free, "size": disk.total,
        "temperature": temperature(),
        "power_low_now": None if flags is None else bool(flags & 1),
        "power_low_since_start": None if flags is None else bool(flags & (1 << 16)),
        "slowed_now": None if flags is None else bool(flags & (1 << 2)),
        "hot_now": None if flags is None else bool(flags & (1 << 3)),
        "system": release(), "kernel": os.uname().release, "model": model,
    }
    fake = os.environ.get("CONSOLE_ABOUT_FAKE")
    if fake:
        try:
            answer.update(json.loads(Path(fake).read_text()))
        except (OSError, ValueError) as error:
            answer["fake_error"] = str(error)
    return answer


def main() -> None:
    out = ""
    for arg in sys.argv[1:]:
        if arg.startswith("--out="):
            out = arg[len("--out="):]
    text = json.dumps(about())
    if not out:
        print(text)
        return
    part = out + ".part"
    with open(part, "w") as file:
        file.write(text)
    os.replace(part, out)


if __name__ == "__main__":
    main()
