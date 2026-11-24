#!/usr/bin/env python3
"""Says whether the strings would take the hands in some photos for pinching.

    pinch_check.py PHOTO [PHOTO ...] [--save FOLDER]

The strings (pi/app/strings.gd) call it a pinch when the tips of the thumb and first
finger are less than 0.30 of the palm's length apart, and call it over at 0.45. This
finds the hands in each photo as the tracker would in a camera frame and prints that
share for each, so the two numbers can be checked against real hands. --save writes
each photo with the hands' points drawn on it.

Run it with the Python that has the tracker's packages: on the Pi, ../venv/bin/python.
"""
import argparse
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
for folder in (HERE.parent / "pi/tracker", HERE.parent / "tracker"):  # in the repo, on the Pi
    if folder.exists():
        sys.path.insert(0, str(folder))
from hands import HandTracker, Picture  # noqa: E402

BEGINS, ENDS = 0.30, 0.45  # PINCH_BEGINS and PINCH_ENDS in strings.gd
SIZE = (640, 480)

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("photos", nargs="+")
parser.add_argument("--save")
args = parser.parse_args()

for path in args.photos:
    # The photo as a camera frame: fitted into 640 x 480, grey round it.
    photo = Image.open(path).convert("RGB")
    photo.thumbnail(SIZE)
    frame = Image.new("RGB", SIZE, (120, 115, 110))
    frame.paste(photo, ((SIZE[0] - photo.width) // 2, (SIZE[1] - photo.height) // 2))
    luma, blue, red = frame.convert("YCbCr").split()
    half = (SIZE[0] // 2, SIZE[1] // 2)
    picture = Picture(luma.tobytes() + blue.resize(half).tobytes() + red.resize(half).tobytes(), *SIZE)

    # The search for palms runs on its own thread, so a still photo is shown a few times.
    tracker = HandTracker(max_hands=2)
    hands, settled = [], 0
    started = time.monotonic()
    while time.monotonic() - started < 4 and settled < 6:
        found = tracker.update(picture, time.monotonic())
        settled = settled + 1 if found and len(found) == len(hands) else 0
        hands = found
        time.sleep(0.05)

    name = Path(path).name
    if not hands:
        print(f"{name}: no hand found")
    draw = ImageDraw.Draw(frame)
    for hand in hands:
        p = hand.points
        dist = lambda a, b: float(((p[a] - p[b]) ** 2).sum() ** 0.5)  # noqa: E731
        palm = max(dist(0, 9), 1.4 * dist(5, 17), 8.0)
        share = dist(4, 8) / palm
        verdict = "a pinch" if share < BEGINS else "open" if share > ENDS else "between: stays as it was"
        print(f"{name}: tips {share:.2f} of the palm apart ({palm:.0f} px palm, sure {hand.score:.2f}): {verdict}")
        for x, y in p:
            draw.rectangle([x - 2, y - 2, x + 2, y + 2], fill=(245, 239, 226))
        for tip in (4, 8):
            draw.rectangle([p[tip][0] - 4, p[tip][1] - 4, p[tip][0] + 4, p[tip][1] + 4], fill=(242, 121, 107))
    if args.save:
        Path(args.save).mkdir(parents=True, exist_ok=True)
        frame.save(Path(args.save) / (Path(path).stem + ".png"))
