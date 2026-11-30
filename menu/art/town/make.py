#!/usr/bin/env python3
"""Makes the pictures and the map for the Town screen saver: the painting of
Willowbend with its people, animals and fairs drawn as pixel art over it.

    python3 art/town/make.py             (from the menu/ folder; needs Pillow)
    python3 art/town/make.py --check=DIR also writes pictures to look over into DIR:
                                         every frame, and the map over the painting

It writes, to pi/launcher/town/:
    willowbend.webp  the painting (gen-images/villages/willowbend.png), at WebP's
                     quality 92: a fifth of the size, and no change to see on a TV
    front.png        the parts of it that stand in front of people, cut out of that
                     same WebP, so they match the picture they are drawn over, each
                     to its own shape (masks/, which cut.py makes)
    folk.png         every frame of every person, animal, bubble and prop, packed
    town.json        where each frame is in folk.png, and its foot; the cast; the
                     map (where people walk, doors, seats, windows, chimneys, water)

The people (and the dog) are cut from the painted sheets in
gen-images/villages/willowbend-sprites/ and put together again in folk.py, with the
cast below; their things and the other animals are in things.py, the stalls, tents
and rides in props.py, and the map in town_map.py. The saver itself is
pi/launcher/town.gd.
"""
import json
import math
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import folk  # noqa: E402
import props as P  # noqa: E402
import town_map as M  # noqa: E402
from pixels import bounds, hexc, lay, outline, pack, picture  # noqa: E402
from things import ANIMALS, FLY_PALS, ITEMS, bubbles  # noqa: E402

MENU = HERE.parent.parent
REPO = MENU.parent
PAINTING = REPO / "gen-images" / "villages" / "willowbend.png"
OUT = MENU / "pi" / "launcher" / "town"
MASKS = HERE / "masks"
CELL = 8  # the walking grid's squares, in the painting's pixels
EDGE = 3  # the painting's pixels a front part keeps past its edge, clear

# ---------------------------------------------------------------------- the cast
# Each person: how they look (folk.figure's person: the sheet their body and head come
# from, a hat, new colours, a build), and their kit: what they carry and do beyond what
# everyone does. Tobin, Rosa and Lena are three of the sheets as they were painted; the
# fourth, the lad on the bridge, is everyone else's build, in their colours.

SKIN = {"light": "f2c8a2", "fair": "e8b48a", "tan": "d0965e", "brown": "a86c45", "deep": "7a4a32"}


def look(body: str, wear=None, build: str = "", apron: bool = False, skin: str = "", **colours) -> dict:
    """A person for folk.figure: `wear` is the hat (None for the sheet's own), the rest
    their colours by part."""
    if skin:
        colours["skin"] = SKIN[skin]
    out = {"body": body, "colours": colours, "build": build, "apron": apron}
    if wear is not None:
        out["hat"] = wear
    return out


CAST = {
    "bram": {  # the miller: sacks of flour to the bakery
        "look": look("traveler", "cap", "stout", True, "tan", hair="5a3a2a", top="d8c8a0", trim="b89868",
                     belt="6a4a2a", bottom="7a5a3a"),
        "kit": ["lift:sack", "lift:crate", "lift:plank", "sweep", "hammer", "strike"],
    },
    "hilde": {  # the baker
        "look": look("well", "chef", "", True, "fair", hair="8a4a2a", top="d870a8", bottom="f2e8e4", trim="f6f0f0"),
        "kit": ["hold:loaves", "hold:pie", "lift:crate", "sweep", "eat:bread"],
    },
    "tobin": {  # the old fisherman, on the dock: the angler as painted
        "look": look("angler"),
        "kit": ["fish", "lift:fish", "lift:bigfish", "lift:boot", "hold:bucket", "side:cane"],
    },
    "pip": {  # a boy, always running
        "look": look("traveler", None, "kid", False, "fair", hair="8a5a2a", top="3f8f4a", trim="e0c050",
                     bottom="6b4a30"),
        "kit": ["fishd", "lift:fish", "lift:boot", "eat:sweet", "hold:ball", "eat:apple"],
    },
    "nell": {  # a girl with her hair in bunches
        "look": look("well", None, "kid", False, "light", hair="e8c05a", top="4f7fd0", bottom="f4f0f8"),
        "kit": ["hold:flowers", "eat:sweet", "eat:apple"],
    },
    "wren": {  # the third of the children
        "look": look("traveler", None, "kid", False, "deep", hair="1e1414", top="e0a030", trim="c04040",
                     bottom="6a4a2a"),
        "kit": ["hold:ball", "eat:sweet", "eat:apple", "lift:fish"],
    },
    "mira": {  # the flower seller, who waters every window box
        "look": look("well", "flower", "", False, "light", hair="b8542a", top="a888d8", bottom="ece4f4"),
        "kit": ["hold:flowers", "water", "eat:apple"],
    },
    "garrick": {  # the town guard
        "look": look("traveler", "helmet", "", False, "tan", hair="3a2a1a", top="8a8e9a", trim="c04040",
                     bottom="4a3a3a", boots="3a2a22"),
        "kit": ["side:spear", "hold:lantern", "lift:plank", "hammer", "strike"],
    },
    "oswin": {  # the elder, who feeds the birds
        "look": look("angler", None, "", False, "", hat="5a7a4a", top="4a8a5a", bottom="3a5a3a"),
        "kit": ["side:cane", "hold:book", "eat:bread"],
    },
    "dale": {  # the farmer
        "look": look("traveler", "straw", "", False, "tan", hair="6a4a2a", top="c04a3a", trim="e8d8b0",
                     bottom="3e5f9a"),
        "kit": ["lift:greens", "lift:crate", "lift:plank", "hold:basket", "push", "hammer", "strike"],
    },
    "rosa": {  # the grocer, behind the stall in the painting: the shopper as painted
        "look": look("shopper"),
        "kit": ["hold:basket"],
    },
    "lena": {  # draws water at the well: the well girl as painted
        "look": look("well"),
        "kit": ["crank", "hold:bucket", "hold:basket"],
    },
    "finn": {  # the courier, over the bridge with the letters: the bridge lad, in other colours
        "look": look("traveler", None, "", False, "light", hair="e8c870", top="2f8f86", trim="1f5f58",
                     bottom="5a4a3a"),
        "kit": ["hold:letter", "eat:apple"],
    },
    "ada": {  # out walking with Theo
        "look": look("well", None, "", False, "brown", hair="1e1418", top="c83a4a", bottom="f0e6dc"),
        "kit": ["hold:flowers", "eat:sweet"],
    },
    "theo": {
        "look": look("traveler", None, "", False, "light", hair="7a4a24", top="5a7a3a", trim="d8c080",
                     bottom="5a4430"),
        "kit": ["hold:basket", "lift:crate", "lift:plank", "eat:sweet", "hammer", "strike"],
    },
    "marta": {  # keeps the inn, the house with the lantern
        "look": look("well", None, "", True, "fair", hair="b0aab0", top="8a5a3a", bottom="6a4a3a"),
        "kit": ["hold:pie", "sweep", "hold:lantern"],
    },
    "quill": {  # the travelling merchant
        "look": look("traveler", "straw", "", False, "tan", hair="2a1a14", top="7a2a4a", trim="f0c040",
                     bottom="4a3a3a", hat="5a3a6a"),
        "kit": ["hold:pot", "lift:crate"],
    },
    "lucius": {  # the fair's ringmaster
        "look": look("traveler", "top", "", False, "light", hair="2a1a14", top="c02a2a", trim="f0e0c0",
                     bottom="1e1e2a"),
        "kit": ["wand"],
    },
    "jinx": {  # juggles at the fair
        "look": look("traveler", "jester", "", False, "fair", hair="c0502c", top="8a3aa8", trim="e8b030",
                     bottom="e8b030"),
        "kit": ["juggle"],
    },
    "corwin": {  # plays the lute
        "look": look("traveler", "straw", "", False, "tan", hair="d8b060", top="2a8a5a", trim="f4ead0",
                     bottom="5a3a2a", hat="b03a3a"),
        "kit": ["strum"],
    },
    "wizard": {  # comes on fair nights, for the fireworks
        "look": look("angler", "wizard", "", False, "", top="7a58b8", bottom="5a4090", boots="4a3060"),
        "kit": ["wand"],
    },
}

# Visitors on market and fair days: made at random, the same each time this runs.
VISITORS = 12


def visitors() -> dict:
    rng = random.Random(7)
    tops = ["c84a4a", "4a78c8", "5a9a5a", "d8a030", "8a5ab0", "2a9a9a", "d86a3a", "6a6a7a",
            "b8a070", "e07aa8"]
    bottoms = ["5a4430", "3e4f7a", "4a4a54", "6a5a3a", "2e3a2e", "f0e8dc", "e8dcc8"]
    hairs = ["2a1a14", "5a3a20", "8a5a2a", "c8a050", "e8d080", "b04a2a", "1e1418", "8a8a8a"]
    out = {}
    for i in range(VISITORS):
        kid = i % 4 == 3
        body = rng.choice(["traveler", "traveler", "well", "shopper"] if not kid else ["traveler", "well"])
        hat = None
        if not kid and body == "traveler":
            hat = rng.choice([None, None, None, "straw", "cap"])
        elif not kid and body == "well":
            hat = rng.choice([None, None, "flower"])
        # The bridge lad's build with red hair is a hero from a famous game: not here.
        hair = rng.choice([h for h in hairs if body != "traveler" or h != "b04a2a"])
        colours = dict(hair=hair, top=rng.choice(tops), bottom=rng.choice(bottoms),
                       trim=rng.choice(tops), hat=rng.choice(tops))
        if body == "shopper":
            colours = dict(hat=rng.choice(tops), top=rng.choice(tops), hair=rng.choice(hairs))
        out[f"visitor{i}"] = {
            "look": look(body, hat, "kid" if kid else ("stout" if body == "traveler" and rng.random() < 0.2 else ""),
                         False, rng.choice(list(SKIN)), **colours),
            "kit": ["hold:basket"] if body == "shopper" else ["hold:basket", "eat:sweet", "eat:apple", "lift:crate"],
        }
    return out


# ---------------------------------------------------------------------- frames


def frames_of(who: str, spec: dict) -> dict:
    """Every frame one person needs, named who/clip/way/n, each with its marks. A
    shopper (who holds a basket in both hands) keeps her own arms: clips that need
    others are left out, and the saver shows her standing instead."""
    p = spec["look"]
    own = p["body"] == "shopper"
    I = ITEMS
    out = {}

    def add(clip, way, n, legs="stand", arms=None, **kwargs):
        if own and arms is not None:
            return
        marks = {}
        out[f"{who}/{clip}/{way}/{n}"] = (folk.figure(p, way, legs, arms, marks=marks, **kwargs), marks)

    for way in "dus":
        add("stand", way, 0)
        add("walk", way, 0, "step1")
        add("walk", way, 1, "step3")
    add("blink", "d", 0, face="blink")
    add("blink", "s", 0, face="blink")
    add("talk", "d", 0, arms="talk", face="talk")
    add("talk", "d", 1, face="talk")
    add("talk", "s", 0, arms="talk", face="talk")
    add("talk", "s", 1, face="talk")
    add("talk", "u", 0, arms="talk")
    add("laugh", "d", 0, face="shut")
    add("laugh", "d", 1, arms="hold", face="talk", head_dy=-1)
    add("wave", "d", 0, arms="wave", face="talk")
    add("wave", "d", 1, arms="wave2", face="talk")
    add("wave", "s", 0, arms="wave")
    add("cheer", "d", 0, arms="cheer", face="talk")
    add("cheer", "u", 0, arms="cheer")
    add("sit", "d", 0, "sit")
    add("sit", "s", 0, "sit")
    add("sittalk", "d", 0, "sit", face="talk")
    add("sleep", "d", 0, "sit", face="shut", head_dy=1)
    add("kneel", "s", 0, "kneel", arms="reach")

    for entry in spec["kit"]:
        kind, _, thing = entry.partition(":")
        if kind in ("lift", "hold", "side"):
            if own and entry == "hold:basket":  # hers is already in her hands
                for way in "dus":
                    clip = "hold_basket"
                    add(clip, way, 0)
                    add(clip, way, 1, "step1")
                    add(clip, way, 2, "step3")
                continue
            pose = {"lift": "lift", "hold": "hold", "side": None}[kind]
            for way in "dus":
                at = "12" if kind == "lift" or (kind == "hold" and way == "d") else "1"
                where = "back" if (way == "u" and kind == "hold") else "front"
                held = [(I[thing], where, at)]
                clip = f"{kind}_{thing}"
                for n, legs in ((0, "stand"), (1, "step1"), (2, "step3")):
                    if pose is None:  # in the hand the sheet swings, beside them
                        marks = {}
                        out[f"{who}/{clip}/{way}/{n}"] = (folk.figure(p, way, legs, None, held=held, marks=marks), marks)
                    else:
                        add(clip, way, n, legs, pose, held=held)
        elif kind == "eat":
            add(f"eat_{thing}", "d", 0, arms="eat", held=[(I[thing], "front", "1")], face="shut")
            add(f"eat_{thing}", "d", 1, arms="hold", held=[(I[thing], "front", "12")], face="talk")
        elif kind == "fish":
            for clip, legs in (("fish", "sit"), ("fishstand", "stand")):
                add(clip, "s", 0, legs, "raise", held=[(I["rod_back"], "back", "1")])
                add(clip, "s", 1, legs, "aloft", held=[(I["rod_up"], "front", "1")])
                add(clip, "s", 2, legs, "reach", held=[(I["rod_out"], "front", "1")])
                add(clip, "s", 3, legs, "reach", held=[(I["rod_bent"], "front", "1")])
        elif kind == "fishd":
            add("fishd", "d", 0, arms="hold", held=[(I["rod_down"], "front", "12")])
            add("fishd", "d", 1, arms="hold", held=[(I["rod_down"], "front", "12")], head_dy=1)
        elif kind == "sweep":
            add("sweep", "s", 0, arms="low", held=[(I["broom"], "front", "1")])
            add("sweep", "s", 1, arms="back", held=[(I["broom2"], "front", "1")])
        elif kind == "hammer":
            add("hammer", "s", 0, "kneel", "raise", held=[(I["hammer_up"], "back", "1")])
            add("hammer", "s", 1, "kneel", "reach", held=[(I["hammer_down"], "front", "1")])
        elif kind == "strike":
            add("strike", "s", 0, "stand", "raise", held=[(I["hammer_up"], "back", "1")])
            add("strike", "s", 1, "step1", "low", held=[(I["hammer_down"], "front", "1")])
        elif kind == "strum":
            add("strum", "d", 0, arms="strum", held=[(I["lute"], "front", "1")], face="talk")
            add("strum", "d", 1, arms="strum2", held=[(I["lute"], "front", "1")])
        elif kind == "juggle":
            add("juggle", "d", 0, arms="juggle", face="talk")
            add("juggle", "d", 1, arms="juggle2")
        elif kind == "crank":
            add("crank", "u", 0, arms="crank")
            add("crank", "u", 1, arms="crank2")
        elif kind == "water":
            add("water", "s", 0, arms="reach", held=[(I["can"], "front", "1")])
        elif kind == "wand":
            add("wand", "s", 0, arms="raise", held=[(I["wand"], "back", "1")])
            add("wand", "s", 1, arms="aloft", held=[(I["wand"], "front", "1")])
            add("wand", "d", 0, arms="wave", face="talk")
        elif kind == "push":
            add("push", "s", 0, "step1", "low")
            add("push", "s", 1, "stand", "low")
    return out


def dog_frames() -> dict:
    """The village dog, from its own sheet: standing and walking each way, and sitting
    and lying side on, made from its standing frame."""
    src = folk.sheet_raw("village-dog")
    out = {}
    for way in "dus":
        out[f"dog/stand/{way}"] = (src[way + "0"], {})
        out[f"dog/walk/{way}/0"] = (src[way + "1"], {})
        out[f"dog/walk/{way}/1"] = (src[way + "3"], {})
    side = src["s0"]
    xs = [x for x, _ in side]
    mid = (min(xs) + max(xs)) // 2
    floor = max(y for _, y in side)
    # Sitting: the back half down on its haunches; lying: all of it down, legs folded.
    sit = {}
    for (x, y), c in side.items():
        if x < mid - 1:
            if y <= floor - 4:
                sit[(x, y + 4)] = c
        else:
            sit[(x, y)] = c
    out["dog/sit"] = (sit, {})
    lie = {(x, y + 5): c for (x, y), c in side.items() if y <= floor - 5}
    out["dog/lie"] = (lie, {})
    return out


def animal_frames() -> dict:
    out = {}
    for name, (pal, poses) in ANIMALS.items():
        pals = [pal] if name != "fly" else FLY_PALS
        for k, colours in enumerate(pals):
            key = name if name != "fly" else f"fly{k}"
            for pose, rows in poses.items():
                sprite = {}
                lay(sprite, rows, colours)
                outline(sprite)
                width, height = max(len(r) for r in rows), len(rows)
                foot = (width // 2, height)
                out[f"{key}/{pose}"] = ({(x - foot[0], y - foot[1]): c for (x, y), c in sprite.items()}, {})
    return out


def bubble_frames() -> dict:
    out = {}
    for name, (rows, pal) in bubbles().items():
        sprite = {}
        lay(sprite, rows, pal)
        outline(sprite)
        # The bubble's tail at (0, 0), so it can sit on a head.
        out[f"bubble/{name}"] = ({(x - 3, y - 11): c for (x, y), c in sprite.items()}, {})
    z = {}
    lay(z, ["ZZZZ", "..Z.", ".Z..", "ZZZZ"], {"Z": hexc("dde6ff")})
    outline(z)
    out["bubble/z"] = (z, {})
    drop = {}
    lay(drop, [".B.", "BBB", "BKB", ".B."], {"B": hexc("6aa8e8"), "K": hexc("d8ecff")})
    outline(drop)
    out["bubble/sweat"] = (drop, {})
    return out


def prop_frames() -> dict:
    out = {}

    def put(name, sprite):
        out[f"prop/{name}"] = (sprite, {})

    for colour, goods in (("red", ["apples", "pumpkins"]), ("blue", ["bread", "cheese"]),
                          ("green", ["cabbages", "carrots"]), ("gold", ["jars", "flowers"]),
                          ("plum", ["fish", "pots"])):
        stall = P.stall(colour, goods)
        put(f"stall_{colour}_back", stall["back"])
        put(f"stall_{colour}_front", stall["front"])
    booth = P.booth()
    put("booth_back", booth["back"])
    put("booth_front", booth["front"])
    sweets = P.sweets()
    put("sweets_back", sweets["back"])
    put("sweets_front", sweets["front"])
    for i in range(2):
        put(f"big_top/{i}", P.big_top(i))
        put(f"cartwheel/{i}", P.cartwheel(i))
    for i in range(8):
        put(f"carousel/{i}", P.carousel(i))
        put(f"wheel/{i}", P.wheel(i))
    put("wheel_stand", P.wheel_stand())
    put("fortune", P.fortune())
    put("striker", P.striker())
    colours = [hexc("d84a4a"), hexc("4a78d0"), hexc("f0c040"), hexc("5ab05a"), hexc("b070d8")]
    for i, colour in enumerate(colours):
        put(f"gondola/{i}", P.gondola(colour))
        put(f"balloon/{i}", P.balloon(colour))
        put(f"flag/{i}", P.flag(colour))
        put(f"kite/{i}", P.kite(colour))
        put(f"pennant/{i}/0", P.pennant_pole(0, colour))
        put(f"pennant/{i}/1", P.pennant_pole(1, colour))
    put("wagon", P.wagon())
    put("rug", P.rug())
    put("canopy", P.canopy())
    put("blanket", P.blanket())
    put("ball", P.ball())
    put("barrow", P.barrow())
    put("crates", P.crate_stack())
    put("sign", P.sign())
    put("bulb", P.lantern_bulb())
    # A soft shadow for feet, and ripples on water.
    for name, (w, h) in (("shadow", (12, 4)), ("shadow_big", (22, 6))):
        c = {}
        for y in range(h):
            for x in range(w):
                if ((x + 0.5 - w / 2) / (w / 2)) ** 2 + ((y + 0.5 - h / 2) / (h / 2)) ** 2 <= 1:
                    c[(x - w // 2, y - h // 2)] = (24, 30, 20, 70)
        put(name, c)
    for i, r in enumerate((3, 5, 7)):
        c = {}
        for k in range(r * 8):
            a = k / (r * 8) * math.tau
            c[(int(round(r * math.cos(a))), int(round(r * 0.45 * math.sin(a))))] = (230, 245, 255, 170 - i * 40)
        put(f"ripple/{i}", c)
    return out


# ---------------------------------------------------------------------- the map


def walk_grid() -> list:
    """The painting in CELL squares: "#" a person may stand there, "d" the deer may,
    "." neither."""
    size = (1536, 1024)
    people = Image.new("L", size, 0)
    deer = Image.new("L", size, 0)
    for poly in M.WALK:
        ImageDraw.Draw(people).polygon(poly, fill=255)
    for poly in M.DEER_WALK:
        ImageDraw.Draw(deer).polygon(poly, fill=255)
    for front in M.FRONT.values():  # nobody stands where a thing stands
        if "block" in front:
            ImageDraw.Draw(people).polygon(front["block"], fill=0)
    for poly in M.WALK_AFTER:
        ImageDraw.Draw(people).polygon(poly, fill=255)
    rows = []
    for gy in range(size[1] // CELL):
        row = []
        for gx in range(size[0] // CELL):
            at = (gx * CELL + CELL // 2, gy * CELL + CELL // 2)
            row.append("#" if people.getpixel(at) else ("d" if deer.getpixel(at) else "."))
        rows.append("".join(row))
    return rows


def cut_fronts(painting: Image.Image) -> tuple:
    """Each front part cut out of the painting by its mask, packed. Returns the sheet
    and each part's place in it, where it goes on the painting, and its foot.

    A part keeps the painting's colours for EDGE pixels past its edge, clear. Drawn
    over the painting it then meets it with no line: a clear pixel that was black would
    darken the edge wherever the two are blended."""
    images = {}
    where = {}
    for name, front in M.FRONT.items():
        mask = Image.open(MASKS / f"{name}.png").convert("L").point(lambda v: 255 if v > 127 else 0)
        near = mask.filter(ImageFilter.MaxFilter(2 * EDGE + 1))
        x0, y0, x1, y1 = near.getbbox()
        part = Image.new("RGBA", painting.size, (0, 0, 0, 0))
        part.paste(painting, (0, 0), near)
        part.putalpha(mask)
        images[name] = part.crop((x0, y0, x1, y1))
        where[name] = {"at": [x0, y0], "foot": front["foot"]}
    sheet, places = pack(images, width=1024, gap=2)
    for name in where:
        where[name]["src"] = list(places[name])
    return sheet, where


def main() -> None:
    check = None
    for arg in sys.argv[1:]:
        if arg.startswith("--check="):
            check = Path(arg.split("=", 1)[1])
    OUT.mkdir(parents=True, exist_ok=True)
    Image.open(PAINTING).convert("RGB").save(OUT / "willowbend.webp", quality=92, method=6)
    painting = Image.open(OUT / "willowbend.webp").convert("RGB")

    fronts, front_places = cut_fronts(painting.convert("RGBA"))
    fronts.save(OUT / "front.png", optimize=True)

    cast = dict(CAST)
    cast.update(visitors())
    frames = {}
    for who, spec in cast.items():
        frames.update(frames_of(who, spec))
    fine = set(frames)  # drawn at half the size: the people, and the dog below
    frames.update(animal_frames())
    for old in [name for name in frames if name.startswith("dog/")]:
        del frames[old]
    dogs = dog_frames()
    frames.update(dogs)
    fine |= set(dogs)
    frames.update(bubble_frames())
    frames.update(prop_frames())

    images = {}
    offsets = {}
    tips = {}
    for name, (sprite, marks) in frames.items():
        box = bounds(sprite)
        images[name] = picture(sprite, box)
        offsets[name] = (box[0], box[1])
        if "tip" in marks:
            tips[name] = list(marks["tip"])
    sheet, places = pack(images, width=1024)
    sheet.save(OUT / "folk.png", optimize=True)

    data = {
        "painting": [1536, 1024],
        "cell": CELL,
        # x, y, width, height in folk.png; the top left from the foot; and for the
        # people and the dog, 0.5: each of their pixels is half an old one.
        "frames": {name: list(places[name]) + list(offsets[name]) + ([0.5] if name in fine else [])
                   for name in sorted(frames)},
        "tips": tips,
        "cast": {who: {"kit": spec["kit"], "kid": spec["look"]["build"] == "kid"} for who, spec in cast.items()},
        "fronts": front_places,
        "walk": walk_grid(),
        "spots": {k: list(v) for k, v in M.SPOTS.items()},
        "windows": [list(w) for w in M.WINDOWS],
        "lamps": [list(p) for p in M.LAMPS],
        "chimneys": [list(p) for p in M.CHIMNEYS],
        "water": [[list(p) for p in poly] for poly in M.WATER],
        "ducks": [[list(p) for p in M.DUCK_LOOP], [list(p) for p in M.DUCK_LOOP2]],
        "fall": [list(p) for p in M.FALL],
    }
    (OUT / "town.json").write_text(json.dumps(data, separators=(",", ":")) + "\n")
    print(f"{len(frames)} frames, folk.png {sheet.width} x {sheet.height}, "
          f"front.png {fronts.width} x {fronts.height}")

    if check:
        check.mkdir(parents=True, exist_ok=True)
        big = sheet.resize((sheet.width * 2, sheet.height * 2), Image.NEAREST)
        backing = Image.new("RGBA", big.size, (96, 140, 72, 255))
        backing.alpha_composite(big)
        backing.save(check / "folk.png")
        overlay = painting.convert("RGBA")
        draw = ImageDraw.Draw(overlay, "RGBA")
        for gy, row in enumerate(data["walk"]):
            for gx, letter in enumerate(row):
                if letter != ".":
                    fill = (0, 255, 0, 60) if letter == "#" else (255, 140, 0, 60)
                    draw.rectangle((gx * CELL, gy * CELL, gx * CELL + CELL - 1, gy * CELL + CELL - 1), fill=fill)
        overlay.save(check / "walk.png")
        print(f"wrote {check}/folk.png and {check}/walk.png")


if __name__ == "__main__":
    main()
