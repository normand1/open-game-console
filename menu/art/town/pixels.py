"""Pixel art from rows of letters, and what the town's art is put together with.

A grid is a list of strings, one letter a pixel. A palette maps letters to colours;
a letter not in it, or ".", is left clear. A sprite is a dictionary of (x, y) ->
(r, g, b, a), so parts can be laid over each other at any offset before it becomes a
picture.
"""
from PIL import Image

OUTLINE = (24, 16, 28)


def hexc(text: str, alpha: int = 255) -> tuple:
    text = text.lstrip("#")
    return (int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16), alpha)


def shade(colour: tuple, by: float) -> tuple:
    """Darker (by < 1) or lighter (by > 1), keeping the hue a little warm or cool:
    shadows lean purple and lights lean yellow, as 16-bit art does."""
    r, g, b = colour[:3]
    if by < 1.0:
        r, g, b = r * by, g * by, b * (by + (1.0 - by) * 0.25)
    else:
        t = by - 1.0
        r, g, b = r + (255 - r) * t, g + (255 - g) * t, b + (255 - b) * t * 0.6
    return (int(min(255, r)), int(min(255, g)), int(min(255, b)), colour[3] if len(colour) > 3 else 255)


def lay(sprite: dict, rows: list, palette: dict, x: int = 0, y: int = 0, flip: bool = False) -> set:
    """Lays a grid onto a sprite at (x, y). Returns the pixels it set."""
    width = max((len(row) for row in rows), default=0)
    put = set()
    for j, row in enumerate(rows):
        for i, letter in enumerate(row):
            if letter == "." or letter not in palette:
                continue
            colour = palette[letter]
            if colour is None:
                continue
            at = (x + (width - 1 - i if flip else i), y + j)
            sprite[at] = colour
            put.add(at)
    return put


def outline(sprite: dict, only: set | None = None, colour: tuple | None = None) -> None:
    """A dark line round the outside of the sprite (or of the pixels in `only`, drawn
    over whatever is next to them), each pixel of it a very dark copy of the colour it
    touches. Four neighbours, not eight, which keeps corners soft."""
    inside = only if only is not None else set(sprite)
    edge = {}
    for (x, y) in inside:
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            at = (x + dx, y + dy)
            if at in inside:
                continue
            if only is None and at in sprite:
                continue
            near = sprite[(x, y)]
            edge[at] = colour or mix(near, OUTLINE, 0.82)
    sprite.update(edge)


def mix(a: tuple, b: tuple, t: float) -> tuple:
    return tuple(int(a[k] + (b[k] - a[k]) * t) for k in range(3)) + (255,)


def bounds(sprite: dict) -> tuple:
    xs = [x for x, _ in sprite]
    ys = [y for _, y in sprite]
    return min(xs), min(ys), max(xs) + 1, max(ys) + 1


def picture(sprite: dict, box: tuple) -> Image.Image:
    """The sprite as an image covering box = (x0, y0, x1, y1)."""
    x0, y0, x1, y1 = box
    image = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
    pixels = image.load()
    for (x, y), colour in sprite.items():
        if x0 <= x < x1 and y0 <= y < y1:
            pixels[x - x0, y - y0] = colour
    return image


def flip_rows(rows: list) -> list:
    width = max(len(row) for row in rows)
    return [row.ljust(width, ".")[::-1] for row in rows]


def pack(images: dict, width: int = 1024, gap: int = 1) -> tuple:
    """Shelf-packs named images into one sheet. Returns the sheet and name -> (x, y, w, h)."""
    order = sorted(images, key=lambda name: (-images[name].height, name))
    places = {}
    x = y = shelf = 0
    for name in order:
        image = images[name]
        if x + image.width > width:
            x = 0
            y += shelf + gap
            shelf = 0
        places[name] = (x, y, image.width, image.height)
        x += image.width + gap
        shelf = max(shelf, image.height)
    height = y + shelf
    sheet = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    for name, (px, py, _, _) in places.items():
        sheet.paste(images[name], (px, py))
    return sheet, places
