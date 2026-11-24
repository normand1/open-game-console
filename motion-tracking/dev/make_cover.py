#!/usr/bin/env python3
"""Draws the menu cover, pi/cover.png: a hand with a box on it, in the console's colours.

    python3 dev/make_cover.py        (needs Pillow)
"""
from pathlib import Path

from PIL import Image, ImageDraw

FIELD, BONE, BEZEL, SHELL = "#0e5e62", "#f5efe2", "#f2796b", "#222326"
PIXEL = 16  # screen pixels to one pixel of the drawing
HAND = """
........##........
.....##.##.##.....
.....##.##.##.....
.....##.##.##.##..
.....##.##.##.##..
.....##.##.##.##..
.....##.##.##.##..
.....##.##.##.##..
.##..##.##.##.##..
.##..###########..
.###.###########..
..##############..
..##############..
...#############..
....############..
....############..
.....##########...
......########....
......########....
......########....
""".split()

side = 512
cover = Image.new("RGB", (side, side), FIELD)
draw = ImageDraw.Draw(cover)
wide, tall = len(HAND[0]) * PIXEL, len(HAND) * PIXEL
left, top = (side - wide) // 2, (side - tall) // 2
for row, line in enumerate(HAND):
    for column, mark in enumerate(line):
        if mark == "#":
            x, y = left + column * PIXEL, top + row * PIXEL
            draw.rectangle([x, y, x + PIXEL - 1, y + PIXEL - 1], fill=BONE)
# The box, two drawing pixels clear of the hand, with a dark edge as on the screen.
gap = 2 * PIXEL
box = [left - gap, top - gap, left + wide + gap - 1, top + tall + gap - 1]
draw.rectangle([box[0] - 4, box[1] - 4, box[2] + 4, box[3] + 4], outline=SHELL, width=PIXEL + 8)
draw.rectangle(box, outline=BEZEL, width=PIXEL)

out = Path(__file__).resolve().parent.parent / "pi/cover.png"
cover.save(out)
print(out)
