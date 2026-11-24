#!/usr/bin/env python3
"""Presses keys or gamepad buttons on the Pi from an SSH session, for testing the
console without anything plugged in. It creates a virtual keyboard, or with --pad a
virtual Xbox 360 controller, and plays the presses you list.

    sudo python3 ~/console/dev/press.py right right enter
    sudo python3 ~/console/dev/press.py esc:2.5          hold Esc for 2.5 seconds
    sudo python3 ~/console/dev/press.py --pad dright a wait:5 home
    sudo python3 ~/console/dev/press.py --pad start+select:1.5

Keys:    left right up down enter space esc backspace a d w s
Buttons: a b x y start select home dleft dright dup ddown
wait:N pauses for N seconds. Needs sudo for /dev/uinput.
"""
import fcntl
import os
import struct
import sys
import time

UI_SET_EVBIT, UI_SET_KEYBIT, UI_SET_ABSBIT = 0x40045564, 0x40045565, 0x40045567
UI_DEV_SETUP, UI_ABS_SETUP = 0x405C5503, 0x401C5504
UI_DEV_CREATE, UI_DEV_DESTROY = 0x5501, 0x5502
EV_SYN, EV_KEY, EV_ABS = 0, 1, 3
ABS_HAT0X, ABS_HAT0Y = 16, 17

KEYS = {
    "esc": 1, "backspace": 14, "enter": 28, "space": 57,
    "up": 103, "left": 105, "right": 106, "down": 108,
    "w": 17, "a": 30, "s": 31, "d": 32, "i": 23, "j": 36, "k": 37, "u": 22, "p": 25, "r": 19, "f11": 87, "f12": 88, "z": 44, "x": 45, "c": 46, "shift": 42, "tab": 15, "f1": 59, "f2": 60, "f4": 62,
}
BUTTONS = {
    "a": 0x130, "b": 0x131, "x": 0x133, "y": 0x134, "lb": 0x136, "rb": 0x137,
    "select": 0x13A, "start": 0x13B, "home": 0x13C, "l3": 0x13D, "r3": 0x13E,
}
DPAD = {"dleft": (ABS_HAT0X, -1), "dright": (ABS_HAT0X, 1), "dup": (ABS_HAT0Y, -1), "ddown": (ABS_HAT0Y, 1)}
# code: (min, max) for the axes an Xbox 360 pad reports
AXES = {0: (-32768, 32767), 1: (-32768, 32767), 2: (0, 255), 3: (-32768, 32767),
        4: (-32768, 32767), 5: (0, 255), ABS_HAT0X: (-1, 1), ABS_HAT0Y: (-1, 1)}


def emit(fd: int, kind: int, code: int, value: int) -> None:
    os.write(fd, struct.pack("llHHi", 0, 0, kind, code, value))


def main() -> None:
    args = sys.argv[1:]
    pad = "--pad" in args
    steps = [a for a in args if a != "--pad"]
    if not steps:
        sys.exit(__doc__)

    fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK)
    fcntl.ioctl(fd, UI_SET_EVBIT, EV_KEY)
    if pad:
        for code in BUTTONS.values():
            fcntl.ioctl(fd, UI_SET_KEYBIT, code)
        fcntl.ioctl(fd, UI_SET_EVBIT, EV_ABS)
        for code, (low, high) in AXES.items():
            fcntl.ioctl(fd, UI_SET_ABSBIT, code)
            fcntl.ioctl(fd, UI_ABS_SETUP, struct.pack("HHiiiiii", code, 0, 0, low, high, 0, 0, 0))
        identity = (3, 0x045E, 0x028E, 0x0114, b"Microsoft X-Box 360 pad")
    else:
        for code in KEYS.values():
            fcntl.ioctl(fd, UI_SET_KEYBIT, code)
        identity = (3, 0x1234, 0x5678, 1, b"Console test keyboard")
    fcntl.ioctl(fd, UI_DEV_SETUP, struct.pack("HHHH80sI", *identity, 0))
    fcntl.ioctl(fd, UI_DEV_CREATE)
    time.sleep(1.5)  # give the compositor and the game time to notice the device

    try:
        for step in steps:
            name, _, seconds = step.partition(":")
            hold = float(seconds) if seconds else 0.08
            if name == "wait":
                time.sleep(hold)
                continue
            events = []
            for part in name.split("+"):
                if pad and part in DPAD:
                    axis, value = DPAD[part]
                    events.append((EV_ABS, axis, value, 0))
                else:
                    events.append((EV_KEY, (BUTTONS if pad else KEYS)[part], 1, 0))
            for kind, code, down, _ in events:
                emit(fd, kind, code, down)
            emit(fd, EV_SYN, 0, 0)
            time.sleep(hold)
            for kind, code, _, up in events:
                emit(fd, kind, code, up)
            emit(fd, EV_SYN, 0, 0)
            time.sleep(0.25)
    finally:
        time.sleep(0.3)
        fcntl.ioctl(fd, UI_DEV_DESTROY)
        os.close(fd)


if __name__ == "__main__":
    main()
