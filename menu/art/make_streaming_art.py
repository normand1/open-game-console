#!/usr/bin/env python3
"""Draws the label of each streaming service the console carries: the cover.png in its
folder under pi/streaming/, which the menu puts on a video tape.

    python3 art/make_streaming_art.py        (from the menu/ folder; needs Pillow)

A label is the sticker of a tape somebody recorded at home and wrote on: cream paper,
three stripes, the service's name in the menu's big letters, and ruled lines under it.
It carries the service's name and nothing of its maker's own artwork.

To add a service, add its folder's name and what to write to LABELS, and run this.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

MENU = Path(__file__).resolve().parent.parent
FONTS = MENU / "pi" / "launcher" / "fonts"
SIDE = 448  # what the menu keeps of a cover, for up to sixteen entries

PAPER = (0xE9, 0xE2, 0xCD)
INK = (0x26, 0x26, 0x2B)
RULE = (0xC9, 0xBF, 0xA4)
STRIPES = [(0xF2, 0x79, 0x6B), (0xD8, 0xA9, 0x3A), (0x34, 0xBD, 0xB5)]  # coral, gold, turquoise

# folder under pi/streaming -> the name written on its tape, and the small words under it
LABELS = {
    "youtube": ("YouTube", "STREAMING"),
    "youtube-kids": ("YouTube Kids", "FOR CHILDREN"),
    "steam-link": ("Steam Link", "FROM A COMPUTER"),
    "spawn": ("Spawn", "FROM A MAC"),
}


def fitted(text: str, font: Path, width: int, largest: int) -> ImageFont.FreeTypeFont:
    """The font at the biggest size, in whole steps of 8, at which `text` is `width` wide or less."""
    size = largest
    while size > 16:
        made = ImageFont.truetype(str(font), size)
        if made.getlength(text) <= width:
            return made
        size -= 8
    return ImageFont.truetype(str(font), 16)


def label(name: str, small: str) -> Image.Image:
    image = Image.new("RGB", (SIDE, SIDE), PAPER)
    draw = ImageDraw.Draw(image)
    # The stripes, across the top and again, thinner, along the foot.
    y = 40
    for colour in STRIPES:
        draw.rectangle([0, y, SIDE, y + 23], fill=colour)
        y += 24
    y = SIDE - 52
    for colour in STRIPES:
        draw.rectangle([0, y, SIDE, y + 7], fill=colour)
        y += 8
    # The name, as big as the paper lets it be, its middle on the paper's.
    font = fitted(name, FONTS / "Jersey25-Regular.ttf", SIDE - 56, 176)
    box = draw.textbbox((0, 0), name, font=font)
    x = (SIDE - (box[2] - box[0])) // 2 - box[0]
    top = 214 - (box[3] - box[1]) // 2 - box[1]
    draw.text((x, top), name, font=font, fill=INK)
    # Ruled lines to write on, and the small words on the first.
    for i in range(2):
        line = 306 + i * 44
        draw.rectangle([36, line, SIDE - 36, line + 3], fill=RULE)
    words = ImageFont.truetype(str(FONTS / "Jersey10-Regular.ttf"), 40)
    draw.text((40, 306 - 40), small, font=words, fill=STRIPES[0])
    return image


def main() -> None:
    for folder, (name, small) in LABELS.items():
        out = MENU / "pi" / "streaming" / folder / "cover.png"
        label(name, small).save(out, optimize=True)
        print(f"{out.relative_to(MENU)}: {name}")


if __name__ == "__main__":
    main()
