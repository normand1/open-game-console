#!/usr/bin/env python3
"""Makes a clip to play to the tracker in place of the camera: a photo of a hand that
drifts, turns and changes size over a still background.

    make_clip.py HAND.jpg OUT.yuv [--background ROOM.png] [--seconds 6] [--size 704x528]
                 [--hand-height 0.8] [--still X,Y] [--truth OUT.json]

Then:  tracker.py --source=OUT.yuv     or     godot --path pi/app -- --source=OUT.yuv

--hand-height is the share of the photo's height that the hand takes up. --still keeps
the photo in one place, 0 to 1 across and down: 0.9,0.13 holds it on the screen's EXIT. With --truth
the middle of the photo in every frame is written out (0 to 1 across and down), to
compare with where the tracker puts its box. Needs Pillow.
"""
import argparse
import json
import math

from PIL import Image

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("hand")
parser.add_argument("out")
parser.add_argument("--background")
parser.add_argument("--seconds", type=float, default=6)
parser.add_argument("--fps", type=int, default=30)
parser.add_argument("--size", default="704x528")
parser.add_argument("--hand-height", type=float, default=0.8)
parser.add_argument("--still")
parser.add_argument("--truth")
args = parser.parse_args()

width, height = (int(n) for n in args.size.split("x"))
if args.background:
    room = Image.open(args.background).convert("RGB").resize((width, height))
else:
    room = Image.new("RGB", (width, height), (120, 115, 110))
hand = Image.open(args.hand).convert("RGBA")

frames = round(args.seconds * args.fps)
truth = []
with open(args.out, "wb") as out:
    for i in range(frames):
        t = i / frames * 2 * math.pi  # once round in the clip, so that it loops smoothly
        x = width * (0.5 + 0.32 * math.sin(t))
        y = height * (0.5 + 0.22 * math.sin(2 * t))
        tall = height * (0.32 + 0.14 * math.cos(t)) / args.hand_height  # the photo's height
        if args.still:
            x, y = (float(n) * side for n, side in zip(args.still.split(","), (width, height)))
            tall = height * 0.2 / args.hand_height
        turned = hand.resize((round(hand.width * tall / hand.height), round(tall)), Image.LANCZOS)
        turned = turned.rotate(25 * math.sin(3 * t), Image.BICUBIC, expand=True)
        frame = room.copy()
        frame.paste(turned, (round(x - turned.width / 2), round(y - turned.height / 2)), turned)
        luma, blue, red = frame.convert("YCbCr").split()
        half = (width // 2, height // 2)
        out.write(luma.tobytes() + blue.resize(half).tobytes() + red.resize(half).tobytes())
        truth.append([x / width, y / height])
if args.truth:
    with open(args.truth, "w") as file:
        json.dump(truth, file)
print(f"{frames} frames of {width}x{height} in {args.out}")
