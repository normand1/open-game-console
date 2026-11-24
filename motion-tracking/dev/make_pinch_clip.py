#!/usr/bin/env python3
"""Makes a clip that works the strings with photos of real hands, to play to the
tracker in place of the camera: the whole way from the picture to a note, with nobody
there.

    make_pinch_clip.py PINCH.jpg OPEN.png OUT.yuv [--background ROOM.png] [--size 704x528]

PINCH is a photo of a hand with the tips of its thumb and first finger together, OPEN
one of an open hand. In the clip two open hands close into pinches, draw apart, and
open again, which should leave a string between where the pinches were. Then one open
hand comes down through the middle of the picture and back up, which should sound the
string twice. It lasts ten seconds and goes round.

Then:  sh dev/offscreen.sh 45 --mode=strings --source=OUT.yuv     (on the Pi)

Needs Pillow.
"""
import argparse

from PIL import Image, ImageOps

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("pinch")
parser.add_argument("open")
parser.add_argument("out")
parser.add_argument("--background")
parser.add_argument("--size", default="704x528")
parser.add_argument("--fps", type=int, default=30)
parser.add_argument("--hand-height", type=float, default=0.42, help="each photo's height, as a share of the picture's")
args = parser.parse_args()

width, height = (int(n) for n in args.size.split("x"))
if args.background:
    room = Image.open(args.background).convert("RGB").resize((width, height))
else:
    room = Image.new("RGB", (width, height), (120, 115, 110))


def fitted(path: str) -> Image.Image:
    photo = Image.open(path).convert("RGBA")
    tall = round(height * args.hand_height)
    return photo.resize((round(photo.width * tall / photo.height), tall), Image.LANCZOS)


pinch, open_hand = fitted(args.pinch), fitted(args.open)
# The hand on the left of the picture is the mirror image of the one on the right.
photos = {"pinch": (ImageOps.mirror(pinch), pinch), "open": (ImageOps.mirror(open_hand), open_hand)}

# Each hand's steps: (seconds, which photo, x, y), the photo's middle moving evenly
# from one step to the next, 0 to 1 across and down. None: the hand is out of sight.
LEFT = [(0.0, "open", 0.36, 0.55), (1.0, "pinch", 0.36, 0.55), (2.0, "pinch", 0.36, 0.55),
        (4.0, "pinch", 0.2, 0.55), (4.5, "open", 0.2, 0.55), (5.5, None, 0, 0)]
RIGHT = [(0.0, "open", 0.64, 0.55), (1.0, "pinch", 0.64, 0.55), (2.0, "pinch", 0.64, 0.55),
         (4.0, "pinch", 0.8, 0.5), (4.5, "open", 0.8, 0.5), (5.5, None, 0, 0),
         (6.0, "open", 0.5, 0.25), (6.6, "open", 0.5, 0.25), (7.4, "open", 0.5, 0.85),
         (7.9, "open", 0.5, 0.85), (8.7, "open", 0.5, 0.25), (9.2, None, 0, 0)]
SECONDS = 10.0


def place(steps: list, time: float):
    """Which photo and where, at `time`: (name, x, y), or None."""
    at = max(i for i, step in enumerate(steps) if step[0] <= time)
    _, name, x, y = steps[at]
    if name is None:
        return None
    if at + 1 < len(steps) and steps[at + 1][1] is not None:
        after = steps[at + 1]
        share = (time - steps[at][0]) / (after[0] - steps[at][0])
        x, y = x + (after[2] - x) * share, y + (after[3] - y) * share
    return name, x, y


frames = round(SECONDS * args.fps)
with open(args.out, "wb") as out:
    for i in range(frames):
        frame = room.copy()
        for side, steps in enumerate((LEFT, RIGHT)):
            placed = place(steps, i / args.fps)
            if placed:
                photo = photos[placed[0]][side]
                frame.paste(photo, (round(placed[1] * width - photo.width / 2),
                                    round(placed[2] * height - photo.height / 2)), photo)
        luma, blue, red = frame.convert("YCbCr").split()
        half = (width // 2, height // 2)
        out.write(luma.tobytes() + blue.resize(half).tobytes() + red.resize(half).tobytes())
print(f"{frames} frames of {width}x{height} in {args.out}")
