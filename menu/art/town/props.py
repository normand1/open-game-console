"""The things put up on the meadow: market stalls, the merchant's wagon, the fair's
tents and rides, kites and a picnic. Drawn here with a few shapes each, then outlined.

Each returns sprites keyed by name, the middle of the thing's foot at (0, 0). A stall
someone stands in comes as two: "...back" (behind the seller) and "...front".
"""
import math

from pixels import hexc, shade, outline, mix

# ---------------------------------------------------------------------- drawing


def rect(c: dict, x0: int, y0: int, x1: int, y1: int, col) -> None:
    for y in range(y0, y1):
        for x in range(x0, x1):
            c[(x, y)] = col


def line(c: dict, x0: int, y0: int, x1: int, y1: int, col) -> None:
    dx, dy = abs(x1 - x0), -abs(y1 - y0)
    sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
    err = dx + dy
    while True:
        c[(x0, y0)] = col
        if x0 == x1 and y0 == y1:
            return
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x0 += sx
        if e2 <= dx:
            err += dx
            y0 += sy


def disc(c: dict, cx: float, cy: float, rx: float, ry: float, col) -> None:
    for y in range(int(cy - ry) - 1, int(cy + ry) + 2):
        for x in range(int(cx - rx) - 1, int(cx + rx) + 2):
            if ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2 <= 1.0:
                c[(x, y)] = col


def ring(c: dict, cx: float, cy: float, r: float, col) -> None:
    steps = int(r * 8)
    for i in range(steps):
        a = i / steps * math.tau
        c[(int(round(cx + r * math.cos(a) - 0.5)), int(round(cy + r * math.sin(a) - 0.5)))] = col


def moved(c: dict, dx: int, dy: int) -> dict:
    return {(x + dx, y + dy): v for (x, y), v in c.items()}


def done(c: dict, dx: int, dy: int) -> dict:
    """Outlined, and moved so (dx, dy) in it is the foot."""
    outline(c)
    return moved(c, -dx, -dy)


# ---------------------------------------------------------------------- colours

CREAM = hexc("f4ead0")
CREAM_D = hexc("d8c8a4")
RED = hexc("d84a4a")
RED_D = hexc("a83038")
GOLD = hexc("f0c040")
GOLD_D = hexc("b88a28")
WOOD = hexc("a8743e")
WOOD_D = hexc("7a5028")
WOOD_L = hexc("c8945a")
DARK = hexc("3a2430")

AWNINGS = {
    "red": (hexc("d84a4a"), CREAM),
    "blue": (hexc("4a78d0"), CREAM),
    "green": (hexc("4a9a5a"), CREAM),
    "gold": (hexc("e8a030"), hexc("fff0c8")),
    "plum": (hexc("9a68c8"), CREAM),
}

GOODS = {
    "apples": [hexc("d84038"), hexc("e86a50"), hexc("a82a2a")],
    "pumpkins": [hexc("e8862a"), hexc("f0a040"), hexc("b8601a")],
    "cabbages": [hexc("7ac05a"), hexc("a0d878"), hexc("4a8a3a")],
    "carrots": [hexc("f08a2a"), hexc("6ab048"), hexc("d06a1a")],
    "bread": [hexc("d89a48"), hexc("f0c880"), hexc("a86a2a")],
    "flowers": [hexc("e86a9a"), hexc("f8d050"), hexc("b080e0")],
    "jars": [hexc("e8a830"), hexc("f8d878"), hexc("b87818")],
    "cheese": [hexc("f8d870"), hexc("fff0b0"), hexc("d8a838")],
    "fish": [hexc("8ab8d8"), hexc("d8ecf4"), hexc("5a8aa8")],
    "pots": [hexc("c87a48"), hexc("e8a878"), hexc("9a5428")],
}


def goods_row(c: dict, x0: int, x1: int, y: int, kind: str, seed: int = 0) -> None:
    """A heap of round things in crates along a counter top, the heap's foot at y."""
    cols = GOODS[kind]
    x = x0
    i = seed
    while x + 4 <= x1:
        rect(c, x, y - 2, x + 5, y + 1, WOOD_D)  # the crate's rim
        for k, (dx, dy) in enumerate(((0, -3), (2, -3), (1, -5), (3, -4))):
            col = cols[(i + k) % 3]
            if kind == "carrots":
                rect(c, x + dx, y - 6 + dy // 2, x + dx + 1, y - 3 + dy // 2, col)
            elif kind == "bread":
                rect(c, x + dx - 1, y - 4 + dy // 3, x + dx + 2, y - 2 + dy // 3, col)
            else:
                disc(c, x + dx + 1, y + dy + 1, 1.3, 1.2, col)
        i += 1
        x += 6


# ---------------------------------------------------------------------- stalls


def stall(colour: str, goods: list) -> dict:
    """A market stall seen from the front: posts, a striped awning with a scalloped
    edge, and a counter of goods. 40 x 34."""
    stripe, base = AWNINGS[colour]
    back = {}
    rect(back, 2, 4, 4, 34, WOOD)
    rect(back, 36, 4, 38, 34, WOOD)
    rect(back, 4, 14, 36, 26, shade(base, 0.55))  # the cloth at the back, in shadow
    for y in range(2, 14):
        grow = (y - 2) // 4
        for x in range(1 - grow, 39 + grow):
            band = ((x + 40) // 5) % 2
            col = stripe if band else base
            back[(x, y)] = shade(col, 1.08) if y < 5 else (shade(col, 0.88) if y > 11 else col)
    for x in range(-2, 42):
        band = ((x + 40) // 5) % 2
        col = stripe if band else base
        depth = 2 if (x + 40) % 5 in (1, 2, 3) else 1
        for y in range(14, 14 + depth):
            back[(x, y)] = shade(col, 0.82)
    front = {}
    rect(front, 0, 24, 40, 26, WOOD_L)  # the counter's top board
    rect(front, 1, 26, 39, 34, WOOD)
    for x in range(4, 38, 6):
        rect(front, x, 26, x + 1, 34, WOOD_D)
    rect(front, 1, 33, 39, 34, WOOD_D)
    for i, kind in enumerate(goods[:2]):
        goods_row(front, 3 + i * 18, 3 + i * 18 + 16, 24, kind, i)
    return {"back": done(back, 20, 34), "front": done(front, 20, 34)}


def booth() -> dict:
    """The fair's game: knock down bottles. Prizes hang at the back. 40 x 38."""
    back = {}
    rect(back, 2, 6, 4, 38, WOOD)
    rect(back, 36, 6, 38, 38, WOOD)
    rect(back, 4, 14, 36, 28, hexc("5a3a5a"))
    prizes = [hexc("e8a060"), hexc("f0a0c8"), hexc("80c0f0"), hexc("a0e080"), hexc("f8e070")]
    for i, x in enumerate(range(6, 34, 6)):
        col = prizes[i % len(prizes)]
        disc(back, x + 2, 18, 2.2, 2.0, col)  # a bear's head
        disc(back, x + 2, 22, 2.4, 2.4, col)
        back[(x + 1, 17)] = DARK
        back[(x + 3, 17)] = DARK
    for y in range(0, 14):
        grow = y // 5
        for x in range(1 - grow, 39 + grow):
            band = ((x + 40) // 4) % 2
            col = RED if band else hexc("f8e070")
            back[(x, y)] = shade(col, 1.1) if y < 3 else (shade(col, 0.86) if y > 11 else col)
    for x in range(-1, 41):
        band = ((x + 40) // 4) % 2
        col = RED if band else hexc("f8e070")
        for y in range(14, 14 + (2 if (x + 40) % 4 in (1, 2) else 1)):
            back[(x, y)] = shade(col, 0.8)
    front = {}
    rect(front, 0, 28, 40, 30, WOOD_L)
    rect(front, 1, 30, 39, 38, RED)
    for x in range(1, 39):
        for y in range(30, 38):
            if (x + y) % 6 == 0:
                front[(x, y)] = hexc("f8e070")
    rect(front, 1, 37, 39, 38, RED_D)
    for i, x in enumerate((8, 12, 10, 26, 30, 28)):  # bottles in two pyramids
        y = 27 if i % 3 < 2 else 24
        rect(front, x, y - 3, x + 2, y + 1, hexc("6ab0a0") if i % 2 else hexc("d0e8f0"))
        front[(x, y - 4)] = hexc("4a7a70")
    return {"back": done(back, 20, 38), "front": done(front, 20, 38)}


def sweets() -> dict:
    """A cart of candy floss under a striped umbrella. 30 x 40."""
    pink, white = hexc("f08ab8"), hexc("fde8f0")
    back = {}
    rect(back, 14, 8, 16, 30, hexc("b0b0bc"))
    for y in range(0, 9):
        half = 3 + y * 2
        for x in range(15 - half, 15 + half):
            ang = (x - 15) / (y + 1.0)
            band = int(math.floor(ang * 2.2)) % 2
            col = pink if band else white
            back[(x, y)] = shade(col, 1.08) if y < 2 else (shade(col, 0.85) if y == 8 else col)
    front = {}
    rect(front, 2, 24, 28, 34, pink)
    rect(front, 2, 24, 28, 26, white)
    for x in range(4, 27, 5):
        rect(front, x, 27, x + 3, 32, white)
    rect(front, 2, 33, 28, 34, shade(pink, 0.7))
    for cx in (7, 23):
        disc(front, cx, 36, 3.6, 3.6, WOOD_D)
        disc(front, cx, 36, 2.0, 2.0, WOOD_L)
        front[(cx, 36)] = WOOD_D
    for i, x in enumerate((6, 11, 16, 21)):  # floss on sticks along the top
        disc(front, x + 1, 19, 2.4, 2.2, pink if i % 2 else white)
        rect(front, x + 1, 21, x + 2, 24, CREAM)
    return {"back": done(back, 15, 39), "front": done(front, 15, 39)}


def big_top(frame: int) -> dict:
    """The fair's big striped tent, its flag in one of two places. 66 x 58."""
    c = {}
    apex_x, apex_y, eave = 33, 8, 26
    for y in range(apex_y, eave):
        t = (y - apex_y) / (eave - apex_y)
        half = int(2 + t * 31)
        for x in range(apex_x - half, apex_x + half + 1):
            ang = (x - apex_x) / (y - apex_y + 2.0)
            band = int(math.floor(ang * 2.6 + 10)) % 2
            col = RED if band else CREAM
            if x > apex_x + half * 0.45:
                col = shade(col, 0.84)
            c[(x, y)] = col
    for x in range(0, 67):  # the scalloped eave
        band = (x // 6) % 2
        col = GOLD if band else RED_D
        deep = 3 if x % 6 in (2, 3) else 2
        for y in range(eave, eave + deep):
            c[(x, y)] = col
    for y in range(eave + 2, 58):
        for x in range(3, 64):
            band = ((x - 3) // 6) % 2
            col = RED if band else CREAM
            if x > 50:
                col = shade(col, 0.82)
            c[(x, y)] = col
    rect(c, 26, 38, 41, 58, DARK)  # the way in, with its flaps tied back
    for k in range(0, 20):
        y = 38 + k
        c[(26 + k // 4, y)] = CREAM_D
        c[(40 - k // 4, y)] = CREAM_D
    for k in range(0, 6):
        c[(25 - k // 3, 38 + k)] = CREAM
        c[(41 + k // 3, 38 + k)] = CREAM
    rect(c, 3, 56, 64, 58, shade(RED, 0.6))
    rect(c, 32, 0, 34, 9, WOOD_D)  # the pole and its flag
    wave = (0, 1, 1, 0) if frame == 0 else (1, 0, 0, 1)
    for i in range(7):
        for j in range(4):
            c[(34 + i, j + wave[i % 4] - (i > 4))] = GOLD if j < 3 else GOLD_D
    return done(c, 33, 58)


def fortune() -> dict:
    """A small purple tent with stars on it. 34 x 34."""
    plum, plum_d = hexc("8a5ac0"), hexc("5e3a8a")
    c = {}
    for y in range(4, 34):
        t = (y - 4) / 30.0
        half = int(1 + t * 16)
        for x in range(17 - half, 17 + half + 1):
            c[(x, y)] = plum_d if x > 17 + half * 0.4 else plum
    for (x, y) in ((12, 16), (20, 13), (9, 26), (25, 24), (16, 22)):
        c[(x, y)] = GOLD
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            c[(x + dx, y + dy)] = GOLD_D
    rect(c, 14, 26, 21, 34, DARK)
    for k in range(8):
        c[(14 + k // 3, 26 + k)] = plum
        c[(20 - k // 3, 26 + k)] = plum_d
    rect(c, 16, 0, 18, 5, GOLD)
    return done(c, 17, 34)


def striker() -> dict:
    """Ring the bell: a tall post with a scale and a bell on top. 14 x 50."""
    c = {}
    rect(c, 5, 6, 9, 46, WOOD_L)
    rect(c, 8, 6, 9, 46, WOOD)
    bands = [hexc("d84040"), hexc("f08a30"), hexc("f8d040"), hexc("8ad050"), hexc("4ab0d0")]
    for i in range(5):
        rect(c, 5, 8 + i * 7, 8, 12 + i * 7, bands[i])
    disc(c, 7, 4, 3.5, 3.0, GOLD)
    rect(c, 5, 5, 10, 7, GOLD_D)
    rect(c, 1, 46, 13, 50, hexc("7a7a88"))
    rect(c, 2, 45, 12, 46, hexc("d84040"))
    return done(c, 7, 50)


def carousel(frame: int, frames: int = 8) -> dict:
    """A roundabout of horses under a striped roof, turned a little each frame. 56 x 50."""
    blue, blue_d = hexc("4a6ad0"), hexc("34489a")
    c = {}
    cx = 28
    behind, before = [], []
    for i in range(4):
        a = (frame / frames + i / 4.0) * math.pi * 0.5 * 4 / 4 + i * math.pi / 2
        a = i * math.pi / 2 + frame / frames * math.pi / 2
        x = cx + 21 * math.cos(a)
        depth = math.sin(a)
        bob = int(round(1.5 * math.sin(a * 2)))
        (before if depth > 0 else behind).append((x, depth, bob, math.cos(a + math.pi / 2) < 0))
    # The floor and its skirt.
    disc(c, cx, 44, 26, 4.5, WOOD_L)
    rect(c, 2, 44, 55, 49, RED)
    for x in range(2, 55, 4):
        c[(x, 46)] = GOLD
    for (x, depth, bob, left) in behind:
        _pony(c, x, 37 + bob - 2, left, 0.8)
    rect(c, cx - 2, 14, cx + 2, 44, GOLD)
    rect(c, cx + 1, 14, cx + 2, 44, GOLD_D)
    for (x, depth, bob, left) in before:
        rect(c, int(x), 14, int(x) + 1, 38 + bob, GOLD_D)
        _pony(c, x, 37 + bob, left, 1.0)
    for y in range(2, 13):  # the roof
        half = int(4 + (y - 2) * 2.5)
        for x in range(cx - half, cx + half + 1):
            ang = (x - cx) / (y + 1.0)
            band = int(math.floor(ang * 2.4 + 10)) % 2
            col = blue if band else CREAM
            if x > cx + half * 0.5:
                col = shade(col, 0.84)
            c[(x, y)] = col
    for x in range(1, 56):
        band = (x // 5) % 2
        for y in range(13, 13 + (3 if x % 5 in (1, 2, 3) else 2)):
            c[(x, y)] = GOLD if band else blue_d
    disc(c, cx, 1.5, 2.2, 2.0, GOLD)
    return done(c, cx, 49)


def _pony(c: dict, x: float, y: float, left: bool, light: float) -> None:
    body = shade(hexc("f8f4ec"), light)
    mane = shade(hexc("e08a3a"), light)
    saddle = shade(hexc("d84a6a"), light)
    rows = [
        "......HH.",
        ".....HBBE",
        "BBBBBBBB.",
        "BBSSBBBB.",
        "BBBBBBB..",
        ".B.B..B.B",
    ]
    for j, row in enumerate(rows):
        for i, letter in enumerate(row):
            if letter == ".":
                continue
            px = int(x) - 4 + (8 - i if left else i)
            col = {"B": body, "H": mane, "S": saddle, "E": DARK}[letter]
            c[(px, int(y) - 6 + j)] = col


def wheel(frame: int, frames: int = 8) -> dict:
    """The Ferris wheel's rim and spokes, turned a little each frame (its gondolas are
    hung on it in the game). 61 x 61, its hub at (0, 0)."""
    c = {}
    r = 28
    steel, steel_d = hexc("e8e4f0"), hexc("a8a4c0")
    ring(c, 30, 30, r, steel)
    ring(c, 30, 30, r - 1, steel_d)
    for i in range(8):
        a = (i + frame / frames) * math.tau / 8
        line(c, 30, 30, int(round(30 + (r - 1) * math.cos(a))), int(round(30 + (r - 1) * math.sin(a))), steel_d)
    disc(c, 30, 30, 3, 3, GOLD)
    c[(30, 30)] = GOLD_D
    outline(c)
    return moved(c, -30, -30)


def wheel_stand() -> dict:
    """The legs the Ferris wheel turns on: a hub 34 rows up. 50 x 36."""
    c = {}
    line(c, 25, 0, 6, 34, WOOD_D)
    line(c, 26, 0, 7, 34, WOOD)
    line(c, 25, 0, 44, 34, WOOD_D)
    line(c, 26, 0, 45, 34, WOOD)
    line(c, 14, 20, 37, 20, WOOD_D)
    rect(c, 2, 34, 50, 36, hexc("7a7a88"))
    return done(c, 25, 36)


def gondola(colour: tuple) -> dict:
    c = {}
    rect(c, 3, 0, 4, 3, hexc("a8a4c0"))
    rect(c, 0, 3, 7, 4, shade(colour, 1.2))
    rect(c, 0, 4, 7, 8, colour)
    rect(c, 1, 5, 6, 6, shade(colour, 0.7))
    return done(c, 3, 0)


def pennant_pole(frame: int, colour: tuple) -> dict:
    c = {}
    rect(c, 0, 2, 2, 34, WOOD)
    rect(c, 1, 2, 2, 34, WOOD_D)
    disc(c, 1, 1, 1.5, 1.5, GOLD)
    for i in range(6):
        for j in range(3 - i // 2):
            c[(2 + i, 3 + j + (i % 2 if frame else 0))] = colour
    return done(c, 1, 34)


# ---------------------------------------------------------------------- the merchant


def wagon() -> dict:
    """A covered wagon side on, its shafts to the left. 48 x 34 (the wheels are apart)."""
    c = {}
    canvas, canvas_d = hexc("f0e6cc"), hexc("c8b890")
    for x in range(10, 46):
        top = 2 + int(abs(x - 28) ** 2 / 60)
        for y in range(top, 18):
            c[(x, y)] = canvas_d if y > 14 or x > 40 else canvas
        if (x - 10) % 7 == 0:
            for y in range(top, 18):
                c[(x, y)] = canvas_d
    rect(c, 8, 18, 46, 26, WOOD)
    rect(c, 8, 18, 46, 19, WOOD_L)
    for x in range(12, 46, 8):
        rect(c, x, 19, x + 1, 26, WOOD_D)
    rect(c, 0, 22, 9, 23, WOOD_D)  # shafts
    rect(c, 46, 20, 48, 23, WOOD_D)
    rect(c, 26, 9, 32, 15, hexc("b04848"))  # a painted sign of a pot
    return done(c, 26, 34)


def cartwheel(frame: int) -> dict:
    c = {}
    disc(c, 6, 6, 6, 6, WOOD_D)
    disc(c, 6, 6, 4.6, 4.6, (0, 0, 0, 0))
    c = {k: v for k, v in c.items() if v[3] > 0}
    for i in range(4):
        a = (i + frame / 2.0) * math.pi / 4
        line(c, 6 + int(round(5 * math.cos(a))), 6 + int(round(5 * math.sin(a))),
             6 - int(round(5 * math.cos(a))), 6 - int(round(5 * math.sin(a))), WOOD)
    c[(6, 6)] = GOLD_D
    outline(c)
    return moved(c, -6, -12)


def rug() -> dict:
    """The merchant's rug and wares. 40 x 16."""
    c = {}
    red, red_d = hexc("b03a3a"), hexc("7e2430")
    for y in range(8, 16):
        skew = (16 - y) // 2
        for x in range(skew, 36 + skew):
            edge = y in (8, 15) or x in (skew, 35 + skew)
            c[(x, y)] = GOLD if edge else (red_d if (x + y) % 4 == 0 else red)
    wares = [
        ((5, 9), "pot", hexc("c87a48")), ((11, 10), "vase", hexc("4a8ad0")),
        ((17, 9), "lamp", GOLD), ((23, 10), "bottle", hexc("8ad08a")),
        ((27, 10), "bottle", hexc("d08ad0")), ((31, 9), "chest", WOOD),
    ]
    for (x, y), kind, col in wares:
        if kind == "pot":
            disc(c, x + 2, y - 1, 2.6, 2.4, col)
            rect(c, x + 1, y - 4, x + 4, y - 3, shade(col, 0.7))
        elif kind == "vase":
            rect(c, x + 1, y - 6, x + 3, y, col)
            rect(c, x, y - 4, x + 4, y - 1, col)
            rect(c, x + 3, y - 4, x + 4, y - 1, shade(col, 0.7))
        elif kind == "lamp":
            rect(c, x, y - 2, x + 5, y, col)
            rect(c, x + 4, y - 3, x + 6, y - 2, col)
            rect(c, x + 1, y - 4, x + 3, y - 2, shade(col, 1.2))
        elif kind == "bottle":
            rect(c, x, y - 4, x + 3, y, col)
            rect(c, x + 1, y - 6, x + 2, y - 4, shade(col, 0.7))
        else:
            rect(c, x, y - 4, x + 6, y, col)
            rect(c, x, y - 5, x + 6, y - 4, WOOD_L)
            c[(x + 3, y - 3)] = GOLD
    return done(c, 20, 16)


def canopy() -> dict:
    """Shade over the merchant's rug: two poles and a striped cloth. 44 x 34."""
    teal, gold = hexc("2a9a9a"), hexc("f0c040")
    c = {}
    rect(c, 2, 6, 4, 34, WOOD)
    rect(c, 40, 6, 42, 34, WOOD)
    for y in range(2, 10):
        for x in range(0, 44):
            band = (x // 4) % 2
            col = teal if band else gold
            c[(x, y)] = shade(col, 0.85) if y > 7 else col
    for x in range(0, 44):
        if x % 4 in (1, 2):
            c[(x, 10)] = shade(teal if (x // 4) % 2 else gold, 0.8)
    return done(c, 22, 34)


# ---------------------------------------------------------------------- other days


def kite(colour: tuple) -> dict:
    c = {}
    for y in range(11):
        half = y if y <= 4 else (10 - y) * 4 // 6
        for x in range(5 - half, 5 + half + 1):
            c[(x, y)] = shade(colour, 1.2) if x < 5 and y < 5 else (shade(colour, 0.8) if x > 5 and y > 4 else colour)
    line(c, 5, 0, 5, 10, shade(colour, 0.6))
    line(c, 1, 4, 9, 4, shade(colour, 0.6))
    return done(c, 5, 10)


def blanket() -> dict:
    c = {}
    red = hexc("d85050")
    for y in range(0, 12):
        skew = (12 - y) // 2
        for x in range(skew, 28 + skew):
            check = ((x - skew) // 4 + y // 3) % 2
            c[(x, y)] = red if check else CREAM
    rect(c, 21, -5, 28, 0, WOOD_L)  # a basket with its lid up
    rect(c, 21, -5, 28, -4, WOOD_D)
    rect(c, 22, -8, 27, -5, WOOD)
    return done(c, 16, 12)


def ball() -> dict:
    c = {}
    disc(c, 2, 2, 2.2, 2.2, hexc("e84848"))
    c[(1, 1)] = hexc("f8b0a0")
    rect(c, 0, 2, 5, 3, hexc("f8f0e0"))
    return done(c, 2, 4)


def barrow() -> dict:
    """A wheelbarrow of vegetables, its handles to the left. 22 x 14."""
    c = {}
    for y in range(4, 10):
        for x in range(6 + (y - 4) // 2, 20 - (y - 4) // 2):
            c[(x, y)] = WOOD if y < 8 else WOOD_D
    line(c, 0, 4, 7, 8, WOOD_D)
    for (x, col) in ((8, hexc("e8862a")), (11, hexc("7ac05a")), (14, hexc("d84038")), (17, hexc("7ac05a"))):
        disc(c, x, 3, 1.8, 1.6, col)
    disc(c, 15, 11, 2.6, 2.6, WOOD_D)
    c[(15, 11)] = GOLD_D
    rect(c, 10, 10, 11, 14, WOOD_D)
    return done(c, 12, 14)


def crate_stack() -> dict:
    c = {}
    for (x, y) in ((0, 6), (8, 6), (4, 0)):
        rect(c, x, y, x + 8, y + 6, WOOD)
        rect(c, x, y, x + 8, y + 1, WOOD_L)
        line(c, x, y + 1, x + 7, y + 5, WOOD_D)
    return done(c, 8, 12)


def sign() -> dict:
    """A board on two legs with a painted fish on it, by the dock."""
    c = {}
    rect(c, 2, 6, 3, 16, WOOD_D)
    rect(c, 11, 6, 12, 16, WOOD_D)
    rect(c, 0, 0, 14, 8, WOOD_L)
    rect(c, 0, 7, 14, 8, WOOD)
    disc(c, 7, 4, 3.5, 1.8, hexc("5a9ac0"))
    c[(4, 4)] = DARK
    c[(11, 3)] = c[(11, 5)] = hexc("5a9ac0")
    return done(c, 7, 16)


def lantern_bulb() -> dict:
    c = {}
    rect(c, 0, 0, 3, 4, hexc("f8b048"))
    rect(c, 1, 1, 2, 3, hexc("fff0b0"))
    return done(c, 1, 4)


def balloon(colour: tuple) -> dict:
    c = {}
    disc(c, 3, 3, 3, 3.4, colour)
    c[(2, 1)] = shade(colour, 1.5)
    c[(3, 7)] = shade(colour, 0.7)
    return done(c, 3, 8)


def flag(colour: tuple) -> dict:
    c = {}
    for j in range(4):
        for i in range(3 - j * 3 // 4, -1, -1):
            c[(1 + i - (3 - j * 3 // 4) // 2, j)] = colour
    return done(c, 1, 0)


def spark_star(colour: tuple) -> dict:
    c = {}
    for (x, y) in ((1, 0), (0, 1), (1, 1), (2, 1), (1, 2)):
        c[(x, y)] = colour
    c[(1, 1)] = mix(colour, (255, 255, 255, 255), 0.6)
    return moved(c, -1, -1)
