#!/usr/bin/env python3
"""Draws the store's cover for the menu, pi/cover.png: an arrow dropping into a tray.

    python3 dev/make_cover.py        (needs Pillow)

In the case's colours, on a 32 x 32 grid of big squares like the menu's own art.
"""
from pathlib import Path

from PIL import Image

FIELD, FIELD_DARK, BEZEL, BONE, SHELL = "#0e5e62", "#0a4b50", "#f2796b", "#f5efe2", "#222326"
SIDE, SQUARE = 32, 16

# B the arrow, C its coral head, T the tray, S the tray's shadow.
ROWS = [
    "................................",
    "................................",
    "................................",
    "................................",
    ".............BBBBBB.............",
    ".............BBBBBB.............",
    ".............BBBBBB.............",
    ".............BBBBBB.............",
    ".............BBBBBB.............",
    ".............BBBBBB.............",
    ".............BBBBBB.............",
    ".............BBBBBB.............",
    "........CCCCCCCCCCCCCCCC........",
    ".........CCCCCCCCCCCCCC.........",
    "..........CCCCCCCCCCCC..........",
    "...........CCCCCCCCCC...........",
    "............CCCCCCCC............",
    ".............CCCCCC.............",
    "..............CCCC..............",
    "...............CC...............",
    "................................",
    ".....TT..................TT.....",
    ".....TT..................TT.....",
    ".....TT..................TT.....",
    ".....TTTTTTTTTTTTTTTTTTTTTT.....",
    ".....TTTTTTTTTTTTTTTTTTTTTT.....",
    "......SSSSSSSSSSSSSSSSSSSSSS....",
    "................................",
    "................................",
    "................................",
    "................................",
    "................................",
]
COLOURS = {"B": BONE, "C": BEZEL, "T": BONE, "S": FIELD_DARK}


def main() -> None:
    picture = Image.new("RGB", (SIDE * SQUARE, SIDE * SQUARE), FIELD)
    for y, row in enumerate(ROWS):
        for x, mark in enumerate(row):
            if mark in COLOURS:
                picture.paste(COLOURS[mark], (x * SQUARE, y * SQUARE, (x + 1) * SQUARE, (y + 1) * SQUARE))
    out = Path(__file__).resolve().parent.parent / "pi" / "cover.png"
    picture.save(out)
    print(f"wrote {out}")


if __name__ == "__main__":
    assert len(ROWS) == SIDE and all(len(row) == SIDE for row in ROWS)
    main()
