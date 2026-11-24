#!/usr/bin/env python3
"""Draws the console's logo (the front of the printed case, as pixel art) and
writes every copy of it that the boot logo and the menu need, with the console's name
for the boot logo.

    python3 art/make_art.py        (from the menu/ folder; needs Pillow for the name)

Edit ROWS or COLOURS below, run it again, then run ./deploy.sh. The name is NAME in
pi/launcher/launcher.gd, which the menu's intro types out; this reads it from there.
"""
import re
import struct
import zlib
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

MENU = Path(__file__).resolve().parent.parent

COLOURS = {
    ".": (0, 0, 0, 0),
    "C": (0xF2, 0x79, 0x6B, 255),  # bezel, coral
    "T": (0x34, 0xBD, 0xB5, 255),  # front panel, turquoise
    "K": (0x4A, 0x4B, 0x50, 255),  # shell, charcoal as it looks lit
    "D": (0x1D, 0x1E, 0x21, 255),  # button, vents, screw holes
}

# 34 x 28. The launcher's intro relies on two things here: the panel's top row
# spans columns 7-26 and rows 3-22, and the button sits at columns 14-19, rows 8-13.
ROWS = [
    ".....CCCCCCCCCCCCCCCCCCCCCCCC.....",
    "....CCCCCCCCCCCCCCCCCCCCCCCCCC....",
    "....CCCCCCCCCCCCCCCCCCCCCCCCCC....",
    "....CCCTTTTTTTTTTTTTTTTTTTTCCC....",
    "....CCCTTTTTTTTTTTTTTTTTTTTCCC....",
    "....CCCTTTTTTTTTTTTTTTTTTTTCCC....",
    "...CCCTTTTTTTTTTTTTTTTTTTTTTCCC...",
    "...CCCTTTTTTTTTTTTTTTTTTTTTTCCC...",
    "...CCCTTTTTTTTTDDDDTTTTTTTTTCCC...",
    "...CCCTTTTTTTTDDDDDDTTTTTTTTCCC...",
    "...CCCTTTTTTTTDDDDDDTTTTTTTTCCC...",
    "...CCCTTTTTTTTDDDDDDTTTTTTTTCCC...",
    "..CCCTTTTTTTTTDDDDDDTTTTTTTTTCCC..",
    "..CCCTTTTTTTTTTDDDDTTTTTTTTTTCCC..",
    "..CCCTTTTTTTTTTTTTTTTTTTTTTTTCCC..",
    "..CCCTTTTTTTTTTTTTTTTTTTTTTTTCCC..",
    "..CCCTTDDDDDDDDTTTTDDDDDDDDTTCCC..",
    "..CCCTTTTTTTTTTTTTTTTTTTTTTTTCCC..",
    ".CCCTTTDDDDDDDDTTTTDDDDDDDDTTTCCC.",
    ".CCCTTTTTTTTTTTTTTTTTTTTTTTTTTCCC.",
    ".CCCTTTDDDDDDDDTTTTDDDDDDDDTTTCCC.",
    ".CCCTTTTTTTTTTTTTTTTTTTTTTTTTTCCC.",
    ".CCCTTTTTTTTTTTTTTTTTTTTTTTTTTCCC.",
    "KKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKK",
    "KKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKK",
    "KKDDKKKKKKKKKKKKKKKKKKKKKKKKKKDDKK",
    "KKDDKKKKKKKKKKKKKKKKKKKKKKKKKKDDKK",
    "KKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKK",
]


def png(path: Path, width: int, height: int, pixels: bytes) -> None:
    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    raw = b"".join(b"\0" + pixels[y * width * 4:(y + 1) * width * 4] for y in range(height))
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )


def icon(scale: int) -> tuple[int, int, bytes]:
    out = bytearray()
    for row in ROWS:
        line = b"".join(bytes(COLOURS[ch]) * scale for ch in row)
        out += line * scale
    return len(ROWS[0]) * scale, len(ROWS) * scale, bytes(out)


def name_image(name: str, scale: int) -> tuple[int, int, bytes]:
    """The name in Jersey 25, one font pixel to `scale` screen pixels, as the menu's
    intro draws it. Its baseline is exactly halfway down the image, which is how the
    boot logo lines it up with the intro's."""
    font = ImageFont.truetype(str(MENU / "pi/launcher/fonts/Jersey25-Regular.ttf"), 41)  # 1 px a font pixel
    left, top, right, bottom = font.getbbox(name, anchor="ls")
    half = max(-top, bottom)
    image = Image.new("RGBA", (right - left, 2 * half), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.fontmode = "1"  # hard pixels, as the menu draws it
    draw.text((-left, half), name, font=font, anchor="ls", fill=(0xF5, 0xEF, 0xE2, 255))
    image = image.resize((image.width * scale, image.height * scale), Image.NEAREST)
    return image.width, image.height, image.tobytes()


def main() -> None:
    assert len({len(row) for row in ROWS}) == 1, "every row must be the same width"

    # The menu scales this one itself.
    png(MENU / "pi/launcher/art/icon.png", *icon(1))

    # The boot logo can't scale without blurring, so it gets one file per screen size:
    # 6 = 720p, 9 = 1080p, 12 = 1440p, 18 = 4K (screen pixels per icon pixel).
    for scale in (6, 9, 12, 18):
        png(MENU / f"pi/boot-logo/icon-{scale}.png", *icon(scale))

    # The name under it, in the menu's font, at each size the icon comes in. The boot
    # logo can't draw text itself.
    name = re.search(r'^const NAME := "(.*)"$', (MENU / "pi/launcher/launcher.gd").read_text(), re.M).group(1)
    for scale in (6, 9, 12, 18):
        png(MENU / f"pi/boot-logo/name-{scale}.png", *name_image(name, scale // 3))

    # The three loading blocks under that are single pixels the boot logo stretches.
    png(MENU / "pi/boot-logo/block-on.png", 1, 1, bytes((0xF5, 0xEF, 0xE2, 255)))
    png(MENU / "pi/boot-logo/block-off.png", 1, 1, bytes((0x3A, 0x3B, 0x40, 255)))
    print("wrote the icon files")


if __name__ == "__main__":
    main()
