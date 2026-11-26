"""The townsfolk, cut from the painted sprite sheets in
gen-images/villages/willowbend-sprites/ and put together again in new colours and poses.

Each sheet is one person walking, in 48 x 48 frames: its rows face the TV, left, right
and away, its columns stand, step, stand and step. labels/<sheet>.png is the same sheet
with each pixel marked with what it is (LETTERS: hair, face, hat, top, sleeve, hand,
boot...), so a pixel can take a new colour and keep its own light and shade, and a part
can come off one and go on another: a head on another body, the straw hat on another
head. The sheets only walk, so every other pose (lifting, fishing, waving, sitting) is a
frame with its arms or legs taken off and new ones drawn in that person's colours.

A person is:
    body     the sheet their clothes and build come from (SOURCES)
    head     the sheet their hair and face come from: the same one, or another
    hat      the head's own (None), "" for none, or one of HATS
    colours  new colours for parts (PARTS), as hex; a part not given keeps its own
    build    "" or "kid" (rows taken out) or "stout" (columns put in)
    apron    True for the shopper's apron over the body

figure() makes one frame of one, its feet at (0, 0), each pixel 1 of the painting's
fine pixels (half of the old ones: town.gd draws these at half the size).
"""
import math
from functools import lru_cache
from pathlib import Path

from PIL import Image

from pixels import hexc

HERE = Path(__file__).resolve().parent
SHEETS = HERE.parents[2] / "gen-images" / "villages" / "willowbend-sprites"
LABELS = HERE / "labels"
CELL = 48
FOOT = (24, 45)  # the middle of the feet in a cell, which becomes a frame's (0, 0)
CELLS = {"d0": (0, 0), "d1": (1, 0), "d3": (3, 0), "s0": (0, 2), "s1": (1, 2), "s3": (3, 2),
         "u0": (0, 3), "u1": (1, 3), "u3": (3, 3)}
# A pixel's label in labels/*.png is its letter's place here, plus one. Upper case is the
# near arm or leg (face on, the one on the left), lower case the other.
LETTERS = "HSEMTBCLRPpKkOoWwAaNnXG"
PART = {"H": "hair", "S": "skin", "N": "skin", "n": "skin", "K": "skin", "k": "skin",
        "T": "hat", "B": "beard", "C": "top", "A": "sleeve", "a": "sleeve", "L": "trim",
        "G": "belt", "R": "apron", "P": "bottom", "p": "bottom", "W": "socks", "w": "socks",
        "O": "boots", "o": "boots"}  # E (eyes), M (mouth) and X (the basket) keep theirs
PARTS = sorted(set(PART.values()))
HEAD = set("HSEMTB")
ARMS = set("AaNn")
LEGS = set("PpKkWwOo")
INK = (20, 12, 14, 255)
MOUTH = (112, 34, 40, 255)

# Where things are on each sheet, in its cells: the top of the body (where a head from
# another sheet sits), the shoulders, how long an arm is, how much of it is sleeve, the
# hips (for sitting), the eyes (for a hat) and the mouth (for talking), face on (d) and
# side on (s, facing right).
SOURCES = {
    "angler": dict(file="dock-angler", top={"d": 24, "s": 22, "u": 22}, shoulder={"d": 25, "s": 25, "u": 25},
                   arm=11, sleeve=0.92, hip=35, dress=False,
                   eyes={"d": (23.5, 20), "s": (27, 19)}, mouth={"d": (23, 25), "s": (29, 23)},
                   kid=[], stout=False),
    "traveler": dict(file="bridge-traveler", top={"d": 21, "s": 21, "u": 21}, shoulder={"d": 22, "s": 22, "u": 22},
                     arm=11, sleeve=0.35, hip=35, dress=False,
                     eyes={"d": (23, 15.5), "s": (26.5, 15)}, mouth={"d": (23, 18), "s": (28, 18)},
                     kid=[24, 26, 28, 32, 35, 36]),
    "shopper": dict(file="market-shopper", top={"d": 19, "s": 19, "u": 19}, shoulder={"d": 20, "s": 21, "u": 20},
                    arm=9, sleeve=0.5, hip=31, dress=True,
                    eyes={"d": (24, 15.5), "s": (30.5, 13.5)}, mouth={"d": (24, 18), "s": (31, 17)},
                    kid=[22, 24, 26, 32, 34, 36]),
    "well": dict(file="well-villager", top={"d": 22, "s": 22, "u": 22}, shoulder={"d": 23, "s": 24, "u": 23},
                 arm=10, sleeve=0.45, hip=30, dress=True,
                 eyes={"d": (24, 17.5), "s": (28, 17)}, mouth={"d": (23.5, 20), "s": (29, 20)},
                 kid=[25, 27, 29, 32, 34, 36]),
}


# ---------------------------------------------------------------------- colour
# OKLab: lightness and two colour axes, so a pixel can move to a new hue and keep how
# much lighter or darker it was than the part it belongs to.

def _lin(v: float) -> float:
    v /= 255.0
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def _gam(v: float) -> int:
    v = min(1.0, max(0.0, v))
    v = 12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055
    return int(round(v * 255))


def oklab(c: tuple) -> tuple:
    r, g, b = (_lin(v) for v in c[:3])
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    return (0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
            1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
            0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s)


def rgb(lab: tuple, alpha: int = 255) -> tuple:
    L, a, b = lab
    l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
    return (_gam(4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s),
            _gam(-1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s),
            _gam(-0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s), alpha)


def _recolour(c: tuple, ref: tuple, to: tuple) -> tuple:
    """A pixel of a part whose middle colour is `ref`, for the part in colour `to`."""
    L, a, b = oklab(c)
    Ls, As, Bs = ref
    Lt, At, Bt = to
    w = min(1.0, max(0.0, (L - 0.1) / 0.2))  # an outline follows only a little
    cs, ct = math.hypot(As, Bs), math.hypot(At, Bt)
    C, h = math.hypot(a, b), math.atan2(b, a)
    if cs > 0.03:
        nC, nh = C * min(3.0, ct / cs), h + math.atan2(Bt, At) - math.atan2(Bs, As)
    else:  # grey to begin with: its hue is noise
        nC, nh = ct * min(1.6, (C + 0.01) / (cs + 0.01)), math.atan2(Bt, At)
    # Lightness moves with the part, its range narrowing toward black or white.
    d = L - Ls
    span = min(Lt, 1.0 - Lt) / max(0.05, min(Ls, 1.0 - Ls))
    nL = Lt + d * min(1.25, max(0.55, span))
    nL = L + (nL - L) * w
    na, nb = nC * math.cos(nh), nC * math.sin(nh)
    return rgb((nL, a + (na - a) * w, b + (nb - b) * w), c[3])


def tone(colour: tuple, dl: float) -> tuple:
    """A colour lighter or darker in OKLab, shadows leaning cool and lights warm."""
    L, a, b = oklab(colour)
    return rgb((min(0.97, max(0.05, L + dl)), a + dl * -0.02, b + dl * 0.06))


# ---------------------------------------------------------------------- the sheets

class Sheet:
    """One reference sheet: its frames as {(x, y): (colour, letter)} in cell
    coordinates, and the middle colour of each part, to recolour from."""

    def __init__(self, name: str):
        spec = SOURCES[name]
        self.name = name
        self.spec = spec
        im = Image.open(SHEETS / (spec["file"] + ".png")).convert("RGBA")
        marks = Image.open(LABELS / (spec["file"] + ".png"))
        self.frames = {}
        seen: dict = {}
        for key, (cx, cy) in CELLS.items():
            px = {}
            for y in range(CELL):
                for x in range(CELL):
                    c = im.getpixel((cx * CELL + x, cy * CELL + y))
                    if c[3] < 128:
                        continue
                    k = marks.getpixel((cx * CELL + x, cy * CELL + y))
                    letter = LETTERS[k - 1] if k else "C"
                    px[(x, y)] = (c[:3] + (255,), letter)
                    part = PART.get(letter)
                    if part:
                        seen.setdefault(part, []).append(oklab(c))
            self.frames[key] = px
        self.ref = {}
        for part, labs in seen.items():
            mid = [p for p in labs if 0.3 <= p[0] <= 0.92] or labs
            mid.sort()
            ls = sorted(p[0] for p in mid)
            as_ = sorted(p[1] for p in mid)
            bs = sorted(p[2] for p in mid)
            n = len(mid) // 2
            self.ref[part] = (ls[n], as_[n], bs[n])


@lru_cache(None)
def sheet(name: str) -> Sheet:
    return Sheet(name)


def sheet_raw(file: str) -> dict:
    """A sheet with no labels (the dog), as it is: {frame: {(x, y): colour}} from the
    foot."""
    im = Image.open(SHEETS / (file + ".png")).convert("RGBA")
    out = {}
    for key, (cx, cy) in CELLS.items():
        px = {}
        for y in range(CELL):
            for x in range(CELL):
                c = im.getpixel((cx * CELL + x, cy * CELL + y))
                if c[3] >= 128:
                    px[(x - FOOT[0], y - FOOT[1])] = c[:3] + (255,)
        out[key] = px
    return out


def _paint(px: dict, src: Sheet, colours: dict) -> dict:
    """{(x, y): (colour, letter)} -> the same with each part in its new colour."""
    out = {}
    targets = {}
    for part, hexcol in colours.items():
        if hexcol and part in src.ref:
            targets[part] = oklab(hexc(hexcol))
    if "sleeve" not in colours and "top" in targets and "sleeve" in src.ref:
        targets["sleeve"] = targets["top"]
    if "socks" not in colours and "bottom" in targets and "socks" in src.ref:
        targets["socks"] = targets["bottom"]
    for xy, (c, letter) in px.items():
        part = PART.get(letter)
        if part in targets:
            c = _recolour(c, src.ref[part], targets[part])
        out[xy] = (c, letter)
    return out


# ---------------------------------------------------------------------- hats
# Hats drawn here, for the ones no sheet wears. Letters: o outline, 1 to 5 the hat's
# colour dark to light, a to e its band's, w a white, y a gold. Each has the row its
# brim rests on ("at", which sits 3 rows above the eyes) and the column of its middle.

HATS = {
    "top": {"colour": "2a2630", "band": "b02a2a", "at": 12,
            "d": ["....oooooooo....",
                  "...o35444332o...",
                  "...o35443321o...",
                  "...o35433321o...",
                  "...o34433221o...",
                  "...o34333221o...",
                  "...odeedccbao...",
                  "...ocddcbbaao...",
                  "...o24333211o...",
                  ".ooo24333211ooo.",
                  "o24444433332221o",
                  "o11111111111111o",
                  ".oooooooooooooo."],
            "s": ["...oooooooo...",
                  "..o35444332o..",
                  "..o35443321o..",
                  "..o35433321o..",
                  "..o34433221o..",
                  "..o34333221o..",
                  "..odeedccbao..",
                  "..ocddcbbaao..",
                  "..o24333211o..",
                  "ooo24333211ooo",
                  "o244443333221o",
                  "o111111111111o",
                  ".oooooooooooo."]},
    "helmet": {"colour": "a8acb8", "band": "c89a40", "at": 9,
               "d": ["......oooo......",
                     "....oo5544oo....",
                     "...o55554443o...",
                     "..o5555444332o..",
                     "..o5554444322o..",
                     ".o455444443321o.",
                     ".o445444433221o.",
                     "oeeeddddddccbbao",
                     "obddccccccbbaaao",
                     ".oooooooooooooo."],
               "s": [".....oooo.....",
                     "...oo5544oo...",
                     "..o55554443o..",
                     ".o5555444332o.",
                     ".o5554444322o.",
                     "o455444443321o",
                     "o445444433221o",
                     "oeeeddddddccbo",
                     "obddcccccbbao.",
                     ".ooooooooooo.."]},
    "chef": {"colour": "f2f0ea", "band": "d8d4cc", "at": 12,
             "d": [".....oooooo.....",
                   "...oo555544oo...",
                   "..o55555554443o.",
                   ".o5555545554433o",
                   ".o5554455544433o",
                   ".o5555555544333o",
                   "..o55555544433o.",
                   "..o45555544332o.",
                   "...o4555443322o.",
                   "...oeeeeddddcco.",
                   "...oeddddcccbbo.",
                   "...odccccbbbaao.",
                   "...oooooooooooo."],
             "s": ["....oooooo....",
                   "..oo5555443o..",
                   ".o5555555443o.",
                   "o555554555433o",
                   "o555445554433o",
                   "o555555554433o",
                   ".o5555554433o.",
                   ".o4555554332o.",
                   "..o45554332o..",
                   "..oeeeddddco..",
                   "..oedddccbbo..",
                   "..odcccbbaao..",
                   "..oooooooooo.."]},
    "wizard": {"colour": "7a58b8", "band": "f2c14e", "at": 13,
               "d": ["...........oo.........",
                     "..........o43o........",
                     ".........o543o........",
                     ".........o5432o.......",
                     "........o55432o.......",
                     "........o5y432o.......",
                     ".......o554y321o......",
                     ".......o5544321o......",
                     "......o55443321o......",
                     "......oeeddccbao......",
                     ".....oddddcccbbao.....",
                     "..oooo4444333221oooo..",
                     ".o44455554443333222o..",
                     "o2233333333322221111o.",
                     ".oooooooooooooooooooo."],
               "s": ["............oo.......",
                     "...........o43o......",
                     "..........o543o......",
                     "..........o5432o.....",
                     ".........o55432o.....",
                     ".........o5y432o.....",
                     "........o554y321o....",
                     "........o5544321o....",
                     ".......o55443321o....",
                     ".......oeeddccbao....",
                     "......oddddcccbbao...",
                     "...oooo4444333221ooo.",
                     ".oo4455554443333222o.",
                     "o22333333333222211o..",
                     ".ooooooooooooooooo..."]},
    "jester": {"colour": "e8b030", "band": "8a3aa8", "at": 9,
               "d": ["y..................y",
                     "Yo................oY",
                     ".o4o............odo.",
                     ".o54o..........odco.",
                     "..o54oo......oodcbo.",
                     "..o5544oooooodddcbo.",
                     "...o5544443eeddcbo..",
                     "...o5544433dddccbo..",
                     "...oyyyYyyyYyyyYyo..",
                     "....oooooooooooooo.."],
               "s": [".........y....",
                     "........oYo..",
                     "y......odco..",
                     "Yo....oddco...",
                     ".o4oooodcbo...",
                     ".o5544eddbo...",
                     "..o544eddcbo..",
                     "..o544dddccbo.",
                     "..oyyyYyyyYyo.",
                     "...oooooooooo."]},
    "cap": {"colour": "f0ece2", "band": "d8d0c0", "at": 7,
            "d": ["....oooooooo....",
                  "..oo55554443oo..",
                  ".o555554444332o.",
                  ".o555444443322o.",
                  "o45444443333221o",
                  "o44444333332221o",
                  "oeeeedddddcccbao",
                  ".oooooooooooooo."],
            "s": ["...oooooooo....",
                  ".oo55554443oo..",
                  "o555554444332o.",
                  "o555444443322o.",
                  "o45444443333221o",
                  "o44444333332221o",
                  "oeeeeeddddcccbao",
                  ".ooooooooooooooo"]},
    "flower": {"colour": "f06a9a", "band": "f8d050", "at": 4, "keep_hair": True, "side": -7,
               "d": [".oo.oo.",
                     "o45o54o",
                     ".o5eb5o",
                     "o45o42o",
                     ".oo.oo."],
               "s": [".oo.oo.",
                     "o45o54o",
                     ".o5eb5o",
                     "o45o42o",
                     ".oo.oo."]},
}
for _hat in HATS.values():
    _hat.setdefault("u", _hat["d"])
    for _way in ("d", "s", "u"):
        _w = max(len(r) for r in _hat[_way])
        _hat[_way] = [r.ljust(_w, ".") for r in _hat[_way]]
    _hat["mid"] = {w: (len(_hat[w][0]) - 1) / 2.0 for w in ("d", "s", "u")}


def _ramp(colour: tuple) -> list:
    return [tone(colour, d) for d in (-0.3, -0.16, -0.04, 0.08, 0.18)]


def _hat_palette(hat: tuple, band: tuple) -> dict:
    pal = {"o": INK, "w": (244, 240, 230, 255), "y": (240, 196, 72, 255), "Y": (178, 124, 40, 255)}
    for i, c in enumerate(_ramp(hat)):
        pal[str(i + 1)] = c
    for i, c in enumerate(_ramp(band)):
        pal["abcde"[i]] = c
    return pal


# ---------------------------------------------------------------------- arms and legs
# A pose says, for each view, where each elbow and hand is from its shoulder, in fine
# pixels for an arm 10 long. Face on and away the first arm is the one on the left and
# the second is mirrored; side on the first is the near arm (drawn over the body) and the
# second the far one (behind it), or None where it is hidden.

POSES = {
    "down": {"d": ((-0.5, 5, -0.5, 9.5), "m"), "s": ((0, 5, 0.5, 10), None), "u": ((-0.5, 5, -0.5, 9.5), "m")},
    "hold": {"d": ((-1, 5, 3.5, 7.5), "m"), "s": ((1.5, 5, 5.5, 5.5), (0.5, 5, 4.5, 5.5)),
             "u": ((-1, 5, 3.5, 7.5), "m")},
    "lift": {"d": ((-1.5, -4.5, 1.5, -9.5), "m"), "s": ((1, -5, 2, -10), (0, -5, 1, -10)),
             "u": ((-1.5, -4.5, 1.5, -9.5), "m")},
    "cheer": {"d": ((-3, -4, -5, -9), "m"), "s": ((1, -5, 2.5, -10), (-1, -5, -1.5, -10)),
              "u": ((-3, -4, -5, -9), "m")},
    "wave": {"d": ((-4, -3, -5, -8), (-0.5, 5, -0.5, 9.5)), "s": ((2, -4, 3, -9.5), None),
             "u": ((-4, -3, -5, -8), (-0.5, 5, -0.5, 9.5))},
    "wave2": {"d": ((-4, -3, -2.5, -8.5), (-0.5, 5, -0.5, 9.5)), "s": ((2, -4, 5, -8.5), None),
              "u": ((-4, -3, -2.5, -8.5), (-0.5, 5, -0.5, 9.5))},
    "talk": {"d": ((-1.5, 5, -5, 6), (-0.5, 5, -0.5, 9.5)), "s": ((2, 4.5, 6.5, 4), None),
             "u": ((-1.5, 5, -5, 6), (-0.5, 5, -0.5, 9.5))},
    "eat": {"d": ((-1, 5, 5.5, -1.5), (-0.5, 5, -0.5, 9.5)), "s": ((2, 4, 5, -2), None),
            "u": ((-1, 5, 5.5, -1.5), (-0.5, 5, -0.5, 9.5))},
    "reach": {"d": ((-1, 4, 3, 6), "m"), "s": ((4.5, 2, 9.5, 2.5), (3.5, 2, 8.5, 2.5)),
              "u": ((-1, 4, 3, 6), "m")},
    "low": {"d": ((-1, 5, 2, 9), "m"), "s": ((3, 4.5, 7, 8), (2, 4.5, 6, 8)), "u": ((-1, 5, 2, 9), "m")},
    "back": {"d": ((-0.5, 5, -0.5, 9.5), "m"), "s": ((-2, 5, -4.5, 9), None), "u": ((-0.5, 5, -0.5, 9.5), "m")},
    "raise": {"d": ((-1.5, -4.5, 1.5, -9.5), "m"), "s": ((-2, -5, -5, -8.5), (-3, -4.5, -6, -8)),
              "u": ((-1.5, -4.5, 1.5, -9.5), "m")},
    "aloft": {"d": ((-1.5, -4.5, 1.5, -9.5), "m"), "s": ((3, -4.5, 7.5, -8), (2, -4.5, 6.5, -8)),
              "u": ((-1.5, -4.5, 1.5, -9.5), "m")},
    "juggle": {"d": ((-2, 4, 1.5, 1), (-2, 4, 1.5, 4)), "s": ((2, 4, 6, 1), None), "u": ((-2, 4, 1.5, 1), "m")},
    "juggle2": {"d": ((-2, 4, 1.5, 4), (-2, 4, 1.5, 1)), "s": ((2, 4, 6, 3), None), "u": ((-2, 4, 1.5, 4), "m")},
    "strum": {"d": ((-3, 3, -6, 0), (1, 5, 3, 7.5)), "s": ((2, 4.5, 6, 3), None), "u": ((-3, 3, -6, 0), "m")},
    "strum2": {"d": ((-3, 3, -6, 0), (1, 5, 3, 9)), "s": ((2, 4.5, 6, 5), None), "u": ((-3, 3, -6, 0), "m")},
    # Away from the TV, turning the well's handle: the hands at the sides, one up as
    # the other goes down.
    "crank": {"d": ((-1, 4, 2, 3), (-1, 4, 2, 7)), "s": ((3, 3, 8, 1), None),
              "u": ((-2, 3, -1.5, 3.5), (-1.5, 4.5, -1, 8))},
    "crank2": {"d": ((-1, 4, 2, 7), (-1, 4, 2, 3)), "s": ((3, 3, 8, 5), None),
               "u": ((-1.5, 4.5, -1, 8), (-2, 3, -1.5, 3.5))},
}
# Lifting and cheering reach up past the top of the head, behind it (_overhead).
OVERHEAD = {"lift", "cheer"}
# Away from the TV, hands in front of the body are behind it.
BEHIND_AWAY = {"hold", "reach", "low", "eat", "strum", "strum2", "juggle", "juggle2"}


def _overhead(arms: str, view: str, near: tuple, top: float, length: float) -> tuple:
    """Pose specs (for an arm `length` long) that put the hands at the top of the head:
    on it to lift, above and out to cheer."""
    k = 10.0 / length
    up = top + (3 if arms == "lift" else 1) - near[1]
    if view == "s":
        if arms == "lift":
            return ((1 * k, up / 2 * k, 2.5 * k, up * k), (-0.5 * k, up / 2 * k, 0.5 * k, up * k))
        return ((2 * k, up / 2 * k, 3.5 * k, up * k), (-2 * k, up / 2 * k, -3 * k, up * k))
    if arms == "lift":
        spec = (-3 * k, up / 2 * k, 1.5 * k, up * k)
    else:
        spec = (-4 * k, up / 2 * k, -5.5 * k, up * k)
    return (spec, "m")


def _segments(px: dict, pts: list, radius: float, colours: tuple, ink: tuple, ring: bool = True,
              label: str = "f") -> None:
    """A limb through `pts`, `radius` thick, shaded as if lit from the upper left:
    colours is (dark, middle, light). With `ring`, outlined in ink first ("#"); its
    pixels are labelled `label`, so a limb drawn before the colours are changed (legs,
    to sit) changes with them."""
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    x0, x1 = int(math.floor(min(xs) - radius - 2)), int(math.ceil(max(xs) + radius + 2))
    y0, y1 = int(math.floor(min(ys) - radius - 2)), int(math.ceil(max(ys) + radius + 2))
    fill = {}
    edge = set()
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            cx, cy = x + 0.5, y + 0.5
            best, side = 1e9, 0.0
            for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                dx, dy = bx - ax, by - ay
                n2 = dx * dx + dy * dy or 1e-9
                t = max(0.0, min(1.0, ((cx - ax) * dx + (cy - ay) * dy) / n2))
                qx, qy = ax + t * dx, ay + t * dy
                d = math.hypot(cx - qx, cy - qy)
                if d < best:
                    best = d
                    side = ((cx - qx) * -0.6 + (cy - qy) * -0.8) / max(radius, 0.5)
            if best <= radius:
                fill[(x, y)] = colours[2] if side > 0.45 else (colours[0] if side < -0.45 else colours[1])
            elif best <= radius + 1.0:
                edge.add((x, y))
    if ring:
        for xy in edge:
            px[xy] = (ink, "#")
    for xy, c in fill.items():
        px[xy] = (c, label)


def _ramp_of(px: dict, letters: str, fallback: tuple) -> tuple:
    cols = [c for c, l in px.values() if l in letters]
    cols = [c for c in cols if oklab(c)[0] > 0.32] or cols
    if not cols:
        return (tone(fallback, -0.14), fallback, tone(fallback, 0.1))
    cols.sort(key=lambda c: oklab(c)[0])
    pick = lambda f: cols[min(len(cols) - 1, int(len(cols) * f))]
    return (pick(0.3), pick(0.66), pick(0.92))


def _arm(px: dict, shoulder: tuple, spec: tuple, length: float, mirror: bool, sleeve: tuple,
         skin: tuple, sleeve_part: float) -> tuple:
    """Draws one arm from a pose spec; returns where its hand is."""
    k = length / 10.0
    ex, ey, hx, hy = spec
    if mirror:
        ex, hx = -ex, -hx
    sx, sy = shoulder
    elbow = (sx + ex * k, sy + ey * k)
    hand = (sx + hx * k, sy + hy * k)
    # The sleeve runs from the shoulder for its share of the arm, then skin.
    total = math.hypot(ex * k, ey * k) + math.hypot((hx - ex) * k, (hy - ey) * k)
    cut = total * sleeve_part
    pts_sleeve, pts_skin = [shoulder], []
    run = 0.0
    path = [shoulder, elbow, hand]
    for a, b in zip(path, path[1:]):
        seg = math.hypot(b[0] - a[0], b[1] - a[1])
        if run + seg <= cut:
            pts_sleeve.append(b)
        elif run >= cut:
            pts_skin.append(b)
        else:
            t = (cut - run) / seg
            mid = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            pts_sleeve.append(mid)
            pts_skin += [mid, b]
        run += seg
    layer = {}
    if len(pts_skin) >= 2:
        _segments(layer, pts_skin, 1.2, skin, INK)
    if len(pts_sleeve) >= 2:
        _segments(layer, pts_sleeve, 1.5, sleeve, INK)
    _segments(layer, [hand, (hand[0] + 0.01, hand[1] + 0.01)], 1.5, skin, INK)
    # An outline pixel only where nothing of this arm is: rings drawn later sit over fill.
    for xy, v in layer.items():
        if v[1] == "#" and xy in px and px[xy][1] == "f":
            continue
        px[xy] = v
    return (int(round(hand[0] - 0.5)), int(round(hand[1] - 0.5)))


# ---------------------------------------------------------------------- the frame

def figure(person: dict, way: str, legs: str = "stand", arms: str | None = None, face: str = "",
           head_dy: int = 0, held: list | None = None, marks: dict | None = None) -> dict:
    """One frame of a person: {(x, y): colour}, the middle of their feet at (0, 0).

    way: d (toward the TV), u (away), s (side on, facing right). legs: "stand", "step1",
    "step3" (the sheet's two steps), "sit" or "kneel". arms: None for the sheet's own,
    else a pose in POSES. face: "", "blink", "shut" (laughing, asleep) or "talk".
    held: (thing, "back" or "front", hand: "1", "2" or "12") with thing from things.ITEMS;
    a thing's tip goes into marks["tip"]."""
    body_name = person["body"]
    head_name = person.get("head") or body_name
    src = sheet(body_name)
    spec = src.spec
    colours = person.get("colours", {})
    kid = person.get("build") == "kid"
    stout = person.get("build") == "stout"
    view = "s" if way == "s" else way
    key = view + {"stand": "0", "step1": "1", "step3": "3", "sit": "0", "kneel": "0"}[legs]
    frame = src.frames[key]

    body = {xy: v for xy, v in frame.items() if v[1] not in HEAD}
    own_sleeves = _paint({xy: v for xy, v in src.frames[view + "0"].items() if v[1] in "Aa"}, src, colours)
    if head_name == body_name and person.get("hat") is None:
        head = {xy: v for xy, v in frame.items() if v[1] in HEAD}
        head_src = src
    else:
        head_src = sheet(head_name)
        head = {xy: v for xy, v in head_src.frames[view + "0"].items() if v[1] in HEAD}
    hands = {}

    # The sheet's own arms come off for a pose; where they covered the body, the body's
    # own cloth is drawn across, and where they stood beside it an outline is left.
    if arms is not None:
        gone = {xy for xy, v in body.items() if v[1] in ARMS or (v[1] == "X")}
        _take_off(body, gone)

    drop = 0  # how far the body comes down to sit
    if legs in ("sit", "kneel"):
        drop = _seat(body, src, view, legs, colours)

    body = _paint(body, src, colours)
    head = _paint(head, head_src, colours)
    head = _face(head, head_src, view, face)

    # The head on the body: where another sheet's body begins, and as far down as the
    # body has come.
    top_here = spec["top"][view]
    top_there = head_src.spec["top"][view]
    hx = 0
    if view == "s" and head_src is not src:
        hx = int(math.floor(spec["eyes"]["s"][0] - head_src.spec["eyes"]["s"][0] + 0.5))
    hy = top_here - top_there + head_dy + drop
    head = {(x + hx, y + hy): v for (x, y), v in head.items()}

    hat = person.get("hat")
    if hat is not None and hat != _own_hat(head_name):
        head = _put_hat(head, head_src, view, hat, colours, (hx, hy))

    # Children lose rows below the shoulders; stout people gain two columns.
    shoulder_y = spec["shoulder"][view] + drop
    if kid:
        rows = [r + drop for r in spec["kid"]]
        body = _drop_rows(body, rows)
        n = sum(1 for r in rows if r > shoulder_y)
        head = {(x, y + n): v for (x, y), v in head.items()}
        shoulder_y += n
    if stout:
        body = _widen(body)

    if arms is None:
        for letter, name in (("N", "1"), ("n", "2")):
            pts = [xy for xy, v in body.items() if v[1] == letter]
            if pts:
                hands[name] = (round(sum(p[0] for p in pts) / len(pts)), max(p[1] for p in pts) - 1)
    length = spec["arm"] * (0.8 if kid else 1.0)
    sleeve = _ramp_of(own_sleeves or body, "AaC", hexc(colours.get("sleeve") or colours.get("top") or "808080"))
    skin = _ramp_of(head, "S", hexc("e0a070"))
    sleeve_part = spec["sleeve"]
    widen = 1 if stout else 0
    if view == "s":
        near_sh, far_sh = (21.5 + widen, shoulder_y), (19.5, shoulder_y)
    else:
        near_sh, far_sh = (16 - widen, shoulder_y), (31 + widen, shoulder_y)

    back_layer, mid_layer, front_layer = {}, {}, {}
    if arms is not None:
        first, second = POSES[arms][view]
        if arms in OVERHEAD:
            top = min(y for _, y in head) if head else shoulder_y - 16
            first, second = _overhead(arms, view, near_sh, top, length)
        if view == "s":
            if second:
                hands["2"] = _arm(back_layer, far_sh, second, length, False,
                                  tuple(tone(c, -0.08) for c in sleeve), tuple(tone(c, -0.08) for c in skin), sleeve_part)
            near = mid_layer if arms in OVERHEAD or arms == "raise" else front_layer
            hands["1"] = _arm(near, near_sh, first, length, False, sleeve, skin, sleeve_part)
        else:
            behind = view == "u" and arms in BEHIND_AWAY
            target = back_layer if behind else (mid_layer if arms in OVERHEAD else front_layer)
            hands["1"] = _arm(target, near_sh, first, length, False, sleeve, skin, sleeve_part)
            spec2 = first if second == "m" else second
            hands["2"] = _arm(target, far_sh, spec2, length, True, sleeve, skin, sleeve_part)
    if "1" in hands and "2" in hands:
        hands["12"] = ((hands["1"][0] + hands["2"][0]) // 2, min(hands["1"][1], hands["2"][1]))
    elif "1" in hands:
        hands["12"] = hands["1"]

    # Lay it all down, back to front.
    layers = [back_layer]
    items_back, items_front = {}, {}
    for thing in held or []:
        target = items_back if thing[1] == "back" else items_front
        _hold(target, thing, hands, marks)
    layers += [items_back, body]
    if person.get("apron") and view != "u":
        layers.append(_apron(view, src, colours, drop, body))
    layers += [mid_layer, head, front_layer, items_front]
    out = {}
    for layer in layers:
        for xy, v in layer.items():
            out[xy] = v[0] if isinstance(v, tuple) and len(v) == 2 and isinstance(v[0], tuple) else v
    if marks is not None and "tip" in marks:
        tx, ty = marks["tip"]
        marks["tip"] = (tx - FOOT[0], ty - FOOT[1])
    return {(x - FOOT[0], y - FOOT[1]): c for (x, y), c in out.items()}


def _own_hat(name: str):
    return {"angler": "straw", "shopper": "kerchief"}.get(name, "")


def _take_off(body: dict, gone: set) -> None:
    """Takes pixels off a body: holes inside it are filled from the cloth beside them in
    the same row, and the edge left where an arm stood beside it gets an outline."""
    keep = {xy: v for xy, v in body.items() if xy not in gone}
    fill = {}
    for (x, y) in gone:
        left = next((keep[(x - d, y)] for d in range(1, 7) if (x - d, y) in keep), None)
        right = next((keep[(x + d, y)] for d in range(1, 7) if (x + d, y) in keep), None)
        if left and right:
            # Prefer the cloth over an outline pixel.
            pick = left if oklab(left[0])[0] > 0.2 else right
            fill[(x, y)] = pick
            continue
        up = next(((d, keep[(x, y - d)]) for d in range(1, 12) if (x, y - d) in keep), None)
        down = next(((d, keep[(x, y + d)]) for d in range(1, 12) if (x, y + d) in keep), None)
        if up and down:  # a hole down the middle (a basket gone): the nearer cloth
            fill[(x, y)] = up[1] if up[0] <= down[0] else down[1]
    body.clear()
    body.update(keep)
    body.update(fill)
    for (x, y) in gone:
        if (x, y) in body:
            continue
        if any((x + dx, y + dy) in keep and oklab(keep[(x + dx, y + dy)][0])[0] > 0.2
               for dx, dy in ((1, 0), (-1, 0))):
            body[(x, y)] = (INK, "#")


def _seat(body: dict, src: Sheet, view: str, legs: str, colours: dict) -> int:
    """Takes the legs off below the hips and draws them sitting (or kneeling, side on):
    returns how far the body above has come down."""
    spec = src.spec
    hip = spec["hip"]
    trousers = _ramp_of(body, "Pp", hexc(colours.get("bottom") or "606070"))
    boots = _ramp_of(body, "Oo", hexc(colours.get("boots") or "6a4024"))
    upper = {xy: v for xy, v in body.items() if xy[1] < hip or (spec["dress"] and xy[1] < hip + 4)}
    drop = 5 if legs == "sit" else 4
    moved = {(x, y + drop): v for (x, y), v in upper.items()}
    body.clear()
    body.update(moved)
    h = hip + drop
    floor = 44
    legs_layer = {}
    if view == "s":
        if legs == "sit":
            # thigh forward, shin down, the boot at the floor
            knee = (29.5, h + 1.0)
            _segments(legs_layer, [(23.5, h), knee], 2.0, trousers, INK, label="P")
            _segments(legs_layer, [knee, (29.5, floor - 2.5)], 1.7, trousers, INK, label="P")
            _segments(legs_layer, [(29.0, floor - 1.5), (32.0, floor - 1.5)], 1.6, boots, INK, label="O")
        else:
            # one knee on the ground behind, the other foot flat in front
            _segments(legs_layer, [(22.5, h), (19.5, floor - 1.5), (15.5, floor - 1.5)], 1.8, trousers, INK, label="P")
            _segments(legs_layer, [(14.0, floor - 1.5), (15.5, floor - 1.5)], 1.6, boots, INK, label="O")
            knee = (28.5, h + 1.0)
            _segments(legs_layer, [(23.5, h), knee, (28.5, floor - 2.5)], 1.9, trousers, INK, label="P")
            _segments(legs_layer, [(28.0, floor - 1.5), (31.5, floor - 1.5)], 1.6, boots, INK, label="O")
    else:
        for lx in (21.0, 27.0):
            _segments(legs_layer, [(lx, h), (lx, floor - 2.5)], 1.8, trousers, INK, label="P")
            _segments(legs_layer, [(lx - 0.5, floor - 1.2), (lx + 0.5, floor - 1.2)], 1.8, boots, INK, label="O")
    for xy, v in legs_layer.items():
        if xy not in body or v[1] != "#":
            body.setdefault(xy, v)
    return drop


def _drop_rows(px: dict, rows: list) -> dict:
    """Takes rows out (cell rows), everything above them coming down to close up."""
    rows = sorted(set(rows))
    out = {}
    for (x, y), v in px.items():
        if y in rows:
            continue
        below = sum(1 for r in rows if r > y)
        out[(x, y + below)] = v
    return out


def _widen(px: dict) -> dict:
    """Two more columns in the middle (23 and 24 again)."""
    out = {}
    for (x, y), v in px.items():
        if x <= 23:
            out[(x - 1, y)] = v
        if x >= 24:
            out[(x + 1, y)] = v
        if x == 23:
            out[(x, y)] = v
        if x == 24:
            out[(x, y)] = v
    return out


def _face(head: dict, src: Sheet, view: str, face: str) -> dict:
    if not face or view == "u":
        return head
    out = dict(head)
    eyes = [xy for xy, v in head.items() if v[1] == "E"]
    if face in ("blink", "shut") and eyes:
        skins = [(xy, v[0]) for xy, v in head.items() if v[1] == "S"]
        for (x, y) in eyes:
            near = min(skins, key=lambda s: abs(s[0][0] - x) + abs(s[0][1] - y))[1] if skins else (200, 150, 110, 255)
            out[(x, y)] = (near, "S")
        if face == "shut":
            low = max(y for _, y in eyes)
            for (x, y) in eyes:
                if y == low:
                    out[(x, y)] = (INK, "E")
    if face == "talk":
        mx, my = src.spec["mouth"][view]
        if view == "s":
            out[(int(mx), int(my))] = (MOUTH, "M")
        else:
            out[(int(mx), int(my))] = (MOUTH, "M")
            out[(int(mx) + 1, int(my))] = (MOUTH, "M")
    return out


def _put_hat(head: dict, head_src: Sheet, view: str, hat: str, colours: dict, offset: tuple) -> dict:
    """Takes the head's own hat off and puts another on: one cut from a sheet, or one of
    HATS. Hair above the new hat's brim goes; the rest shows below it."""
    out = {xy: v for xy, v in head.items() if v[1] != "T"}
    if not hat:
        return out
    ex, ey = head_src.spec["eyes"]["s" if view == "s" else "d"]
    ex, ey = ex + offset[0], ey + offset[1]
    layer = {}
    if hat in ("straw", "kerchief"):
        donor = sheet({"straw": "angler", "kerchief": "shopper"}[hat])
        dx, dy = donor.spec["eyes"]["s" if view == "s" else "d"]
        sx, sy = int(math.floor(ex - dx + 0.5)), int(math.floor(ey - dy + 0.5))
        cut = {(x + sx, y + sy): v for (x, y), v in donor.frames[view + "0"].items() if v[1] == "T"}
        layer = _paint(cut, donor, {"hat": colours.get("hat")} if colours.get("hat") else {})
    else:
        drawn = HATS[hat]
        rows = drawn[view]
        pal = _hat_palette(hexc(colours.get("hat") or drawn["colour"]),
                           hexc(colours.get("band") or drawn["band"]))
        ax, ay = drawn["mid"][view], drawn["at"]
        # The brim sits 3 rows above the eyes; side on the hat's middle is 4 behind them.
        bx = ex - (4 if view == "s" else 0) + drawn.get("side", 0) * (0 if view == "s" else 1)
        by = ey - 3
        if drawn.get("side") and view == "s":
            bx -= 3
        ox, oy = int(math.floor(bx - ax + 0.5)), int(math.floor(by - ay + 0.5))
        for j, row in enumerate(rows):
            for i, letter in enumerate(row):
                if letter in pal:
                    layer[(ox + i, oy + j)] = (pal[letter], "T")
    if not layer:
        return out
    if hat in HATS and HATS[hat].get("keep_hair"):
        out.update(layer)
        return out
    brim = max(y for _, y in layer)
    xs = [x for x, _ in layer]
    left, right = min(xs), max(xs)
    for (x, y), v in list(out.items()):
        if v[1] == "H" and (y < brim - 2 or (left <= x <= right and y <= brim)):
            del out[(x, y)]
    out.update(layer)
    # Hair cut off at a hat can leave a stray pixel or two: they go.
    for (x, y), v in list(out.items()):
        if v[1] == "H" and sum((x + dx, y + dy) in out for dx in (-1, 0, 1) for dy in (-1, 0, 1)) <= 3:
            del out[(x, y)]
    return out


def _apron(view: str, src: Sheet, colours: dict, drop: int, body: dict) -> dict:
    """The shopper's apron, laid over another body at its waist."""
    donor = sheet("shopper")
    first = 26 if view == "s" else 32  # below the basket the shopper holds
    cut = {xy: v for xy, v in donor.frames[view + "0"].items()
           if v[1] == "R" and xy[1] >= first and oklab(v[0])[0] > 0.45}
    dy = src.spec["hip"] - donor.spec["hip"] + drop
    out = {(x, y + dy): v for (x, y), v in cut.items()
           if (x, y + dy) in body and y + dy < 44 - (2 if view == "s" else 1)}
    return _paint(out, donor, {"apron": colours.get("apron")} if colours.get("apron") else {})


def _hold(layer: dict, held: tuple, hands: dict, marks: dict | None) -> None:
    """A thing from things.ITEMS in a hand: its rows made twice the size, its grip ("g")
    on the hand and its tip ("T"), if any, into marks."""
    from pixels import lay, outline
    thing, _, at = held
    x, y = hands.get(at, (24, 30)) if isinstance(at, str) else at
    rows = thing["rows"]
    gx, gy = _find(rows, "g")
    small = {}
    lay(small, rows, thing["palette"])
    big = {}
    for (i, j), c in small.items():
        for dx in (0, 1):
            for dy in (0, 1):
                big[(2 * i + dx, 2 * j + dy)] = c
    outline(big, colour=INK)
    ox, oy = x - 2 * gx, y - 2 * gy
    for (i, j), c in big.items():
        layer[(i + ox, j + oy)] = (c, "i")
    if marks is not None and any("T" in row for row in rows):
        tx, ty = _find(rows, "T")
        marks["tip"] = (ox + 2 * tx, oy + 2 * ty)


def _find(rows: list, letter: str) -> tuple:
    for j, row in enumerate(rows):
        i = row.find(letter)
        if i >= 0:
            return i, j
    return len(rows[0]) // 2, len(rows) - 1
