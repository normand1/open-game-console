#!/usr/bin/env python3
"""Presses keys or gamepad buttons on the Pi from an SSH session, for testing the
console without anything plugged in. It makes a virtual keyboard, or with --pad a
virtual Xbox 360 controller (both from ../vpad.py), and plays the presses you list.

    python3 ~/console/dev/press.py right right enter
    python3 ~/console/dev/press.py wait:2.5 esc:2.5 hold Esc for 2.5 seconds, once the console
                                                    has found the new keyboard (it looks every 2 s)
    python3 ~/console/dev/press.py --pad dright a wait:5 home
    python3 ~/console/dev/press.py --pad start+select:1.5
    python3 ~/console/dev/press.py --unknown-pad a b      a pad no layout knows (vpad.UnknownPad)

Keys:    left right up down enter space esc backspace tab shift ctrl alt, a to z, 0 to 9
Buttons: a b x y lb rb start select home l3 r3 dleft dright dup ddown
wait:N pauses for N seconds. The console's user may make these devices once
setup-pi.sh has run. Before that, it needs sudo.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import vpad  # noqa: E402


def main() -> None:
    args = sys.argv[1:]
    unknown = "--unknown-pad" in args
    pad = "--pad" in args or unknown
    steps = [a for a in args if a not in ("--pad", "--unknown-pad")]
    if not steps:
        sys.exit(__doc__)

    for step in steps:  # a wrong name stops it here, before anything is pressed
        name = step.partition(":")[0]
        for part in name.split("+"):
            known = (part in vpad.BUTTONS or part in vpad.DPAD) if pad else part in vpad.KEYS
            if name != "wait" and not known:
                sys.exit(f"No {'button' if pad else 'key'} is called \"{part}\".\n{__doc__}")

    try:
        device = vpad.UnknownPad() if unknown else vpad.Pad() if pad else vpad.Keyboard()
    except OSError as error:
        sys.exit(f"Could not open {vpad.UINPUT}: {error}")
    time.sleep(1.5)  # give the compositor and the game time to notice the device

    try:
        for step in steps:
            name, _, seconds = step.partition(":")
            hold = float(seconds) if seconds else 0.08
            if name == "wait":
                time.sleep(hold)
                continue
            parts = name.split("+")
            device.change({part: True for part in parts})
            time.sleep(hold)
            device.change({part: False for part in parts})
            time.sleep(0.25)
    finally:
        time.sleep(0.3)
        device.close()


if __name__ == "__main__":
    main()
