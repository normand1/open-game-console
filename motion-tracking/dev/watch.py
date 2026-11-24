#!/usr/bin/env python3
"""Runs the tracker and prints what it sends, a line a second: for testing it with no
screen attached.

    watch.py [--seconds 10] [--save FRAME.png] [--python PYTHON] [tracker arguments]

--save writes the last frame as a picture with the boxes drawn on it (needs Pillow).
Run it with the Python that has the tracker's packages: on the Pi, ../venv/bin/python.
"""
import argparse
import struct
import subprocess
import sys
import time
from pathlib import Path

HEADER = struct.Struct("<4sBBHIHHffII")
TRACKER = Path(__file__).resolve().parent.parent / "pi/tracker/tracker.py"
if not TRACKER.exists():  # on the Pi, dev/ sits beside tracker/
    TRACKER = Path(__file__).resolve().parent.parent / "tracker/tracker.py"

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("--seconds", type=float, default=10)
parser.add_argument("--save")
parser.add_argument("--python", default=sys.executable)
args, for_tracker = parser.parse_known_args()

tracker = subprocess.Popen([args.python, str(TRACKER), *for_tracker], stdout=subprocess.PIPE)


def read(count: int) -> bytes:
    data = tracker.stdout.read(count)
    if len(data) < count:
        raise EOFError
    return data


started = time.monotonic()
second = started
frames, spent_all, with_hand, first_number, number = 0, [], 0, None, 0
last = None
try:
    while time.monotonic() - started < args.seconds:
        magic, kind, count, _, number, width, height, spent, rate, first, second_block = HEADER.unpack(read(HEADER.size))
        assert magic == b"MTRK", magic
        records, picture = read(first), read(second_block)
        if kind != 1:
            print("tracker says:", records.decode())
            continue
        first_number = first_number or number
        hands = [struct.unpack_from("<I6f", records, i * 196) for i in range(count)]
        frames += 1
        spent_all.append(spent)
        with_hand += bool(hands)
        last = (width, height, hands, picture)
        if time.monotonic() - second >= 1:
            second = time.monotonic()
            boxes = "  ".join(f"#{h[0]} at {h[3] + h[5] / 2:.2f},{h[4] + h[6] / 2:.2f} {h[5]:.2f}x{h[6]:.2f} sure {h[1]:.2f}" for h in hands)
            print(f"{rate:5.1f} a second  {spent:5.1f} ms  {count} hands  {boxes}", flush=True)
except EOFError:
    print("the tracker stopped")
finally:
    tracker.terminate()

if frames:
    spent_all.sort()
    seen = number - first_number + 1
    print(f"{frames} frames in {time.monotonic() - started:.1f} s, {seen - frames} of the camera's skipped; "
          f"a hand in {100 * with_hand // frames}% of them; "
          f"finding took {spent_all[len(spent_all) // 2]:.1f} ms in the middle, {spent_all[int(len(spent_all) * 0.95)]:.1f} ms at worst 5%")
if args.save and last and last[3]:
    from PIL import Image, ImageDraw
    width, height, hands, picture = last
    n = width * height
    planes = (Image.frombytes("L", (width, height), picture[:n]),
              Image.frombytes("L", (width // 2, height // 2), picture[n:n + n // 4]).resize((width, height)),
              Image.frombytes("L", (width // 2, height // 2), picture[n + n // 4:]).resize((width, height)))
    image = Image.merge("YCbCr", planes).convert("RGB")
    draw = ImageDraw.Draw(image)
    for hand in hands:
        left, top, wide, tall = hand[3] * width, hand[4] * height, hand[5] * width, hand[6] * height
        draw.rectangle([left, top, left + wide, top + tall], outline=(242, 121, 107), width=3)
    image.save(args.save)
    print("saved", args.save)
