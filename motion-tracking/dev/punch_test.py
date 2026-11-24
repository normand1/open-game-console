#!/usr/bin/env python3
"""Checks how well the tracker holds on to a hand that punches: made-up frames of a
photographed hand that rests, shoots out to one side and comes back, blurred as a
camera's exposure would blur it.

    punch_test.py HAND.jpg [--background ROOM.png] [--exposure 25] [--speed 5]
                  [--distance 1.2] [--looks 17] [--save CLIP.yuv]

--exposure is the camera's, in milliseconds: a long one smears a fast hand.
--speed is the punch's top speed in metres a second, --distance how far the player
stands from the camera in metres, --looks how many frames a second the tracker gets
through (17 on the Pi with the game running). --save writes the frames as a clip to
play to the tracker or a game with --source (640x480, 30 a second).

It prints, for the punches, how often the hand was being followed and how near the
tracker's box came to the hand at full stretch: that last is what lands a blow.
Needs the tracker's Python (numpy, Pillow, LiteRT): on the Pi, ../venv/bin/python.
"""
import argparse
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / ("pi/tracker" if (HERE.parent / "pi").exists() else "tracker")))

WIDTH, HEIGHT, FPS = 640, 480, 30
FOCAL = 368.0  # pixels: a webcam that takes in 82 degrees across 640
HAND = 0.18  # metres, wrist to fingertip


def parse() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("hand")
    parser.add_argument("--background")
    parser.add_argument("--hand-height", type=float, default=0.5,
                        help="the share of the photo's height that the hand takes up")
    parser.add_argument("--exposure", type=float, default=25.0)
    parser.add_argument("--speed", type=float, default=5.0)
    parser.add_argument("--distance", type=float, default=1.2)
    parser.add_argument("--looks", type=float, default=17.0)
    parser.add_argument("--punches", type=int, default=8)
    parser.add_argument("--save")
    return parser.parse_args()


def path(args: argparse.Namespace) -> tuple:
    """Where the hand is at each instant: a function of time, and the punches' times.

    Each punch starts from rest near the middle, reaches out about an arm's length to
    a side in turn, stops there a moment and comes back more slowly.
    """
    scale = FOCAL / args.distance  # pixels to a metre, at the player
    reach = 0.55 * scale
    top = args.speed * scale  # pixels a second
    out = reach / top * 1.5  # speeding up all the way: the mean is two thirds of the top
    punches = []
    for i in range(args.punches):
        angle = math.radians((-30, 210, 20, 160, -70, 250, 0, 180)[i % 8])
        home = np.array([WIDTH * 0.5, HEIGHT * 0.55])
        far = home + reach * np.array([math.cos(angle), -math.sin(angle)])
        far = np.clip(far, [40, 40], [WIDTH - 40, HEIGHT - 40])
        punches.append((1.0 + i * 1.2, home, far))

    def where(time: float) -> np.ndarray:
        at = punches[0][1]
        for start, home, far in punches:
            since = time - start
            if since < 0:
                break
            if since < out:
                at = home + (far - home) * (since / out) ** 1.5
            elif since < out + 0.08:
                at = far
            elif since < out + 0.08 + 0.3:
                back = (since - out - 0.08) / 0.3
                at = far + (home - far) * (0.5 - 0.5 * math.cos(math.pi * back))
            else:
                at = home
        return at

    return where, [(start, start + out + 0.08, far) for start, home, far in punches], out


def frames(args: argparse.Namespace, where) -> list:
    """The clip: each frame the average of the hand's places through one exposure."""
    if args.background:
        room = Image.open(args.background).convert("RGB").resize((WIDTH, HEIGHT))
    else:
        room = Image.new("RGB", (WIDTH, HEIGHT), (120, 115, 110))
    tall = HAND * FOCAL / args.distance / args.hand_height
    hand = Image.open(args.hand).convert("RGBA")
    hand = hand.resize((round(hand.width * tall / hand.height), round(tall)), Image.LANCZOS)
    count = round((1.0 + args.punches * 1.2) * FPS)
    steps = max(1, round(args.exposure / 4))
    clip = []
    for number in range(count):
        end = number / FPS
        total = np.zeros((HEIGHT, WIDTH, 3), dtype=np.float32)
        for step in range(steps):
            at = where(end - args.exposure / 1000 * step / steps)
            shot = room.copy()
            shot.paste(hand, (round(at[0] - hand.width / 2), round(at[1] - hand.height / 2)), hand)
            total += np.asarray(shot, dtype=np.float32)
        frame = Image.fromarray((total / steps).astype(np.uint8))
        bright, blue, red = frame.convert("YCbCr").split()
        half = (WIDTH // 2, HEIGHT // 2)
        clip.append(bright.tobytes() + blue.resize(half).tobytes() + red.resize(half).tobytes())
    return clip


def main() -> None:
    args = parse()
    where, punches, out = path(args)
    clip = frames(args, where)
    if args.save:
        Path(args.save).write_bytes(b"".join(clip))
        print(f"{len(clip)} frames of {WIDTH}x{HEIGHT} in {args.save}")

    from hands import HandTracker, Picture
    tracker = HandTracker(max_hands=1)
    # A search on the Pi takes about two looks to come back; here it is instant.
    found_later = []
    take = tracker._palms.take

    def late():
        found_later.append(take())
        return found_later.pop(0) if len(found_later) > 2 else []

    tracker._palms.take = late

    import time as clock
    followed, looks, nearest = 0, 0, [math.inf] * len(punches)
    time = 0.0
    while time < len(clip) / FPS:
        number = min(int(time * FPS), len(clip) - 1)
        hands = tracker.update(Picture(clip[number], WIDTH, HEIGHT), time)
        clock.sleep(0.02)  # for the search thread
        for i, (start, stop, far) in enumerate(punches):
            if start <= time <= stop + 0.12:
                looks += 1
                followed += bool(hands)
                for hand in hands:
                    centre = np.array([hand.box[0] + hand.box[2], hand.box[1] + hand.box[3]]) / 2
                    nearest[i] = min(nearest[i], float(np.linalg.norm(centre - far)))
        time += 1 / args.looks
    scale = FOCAL / args.distance
    print(f"exposure {args.exposure:g} ms, punch {args.speed:g} m/s at {args.distance:g} m "
          f"({args.speed * scale:.0f} pixels a second, out in {out * 1000:.0f} ms), {args.looks:g} looks a second")
    print(f"  followed in {followed} of {looks} looks during the punches")
    reached = sum(1 for far in nearest if far < 45)
    print(f"  the box came within 45 pixels of the hand at full stretch in {reached} of {len(punches)} punches"
          f" (nearest, each: {' '.join('-' if math.isinf(n) else str(round(n)) for n in nearest)})")


if __name__ == "__main__":
    main()
