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
                     same WebP, so they match the picture they are drawn over
    folk.png         every frame of every person, animal, bubble and prop, packed
    town.json        where each frame is in folk.png, and its foot; the cast; the
                     map (where people walk, doors, seats, windows, chimneys, water)

The people are put together in folk.py, their things and the animals are in
things.py, the stalls, tents and rides in props.py, and the map in town_map.py. The
saver itself is pi/launcher/town.gd.
"""
import json
import math
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw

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
CELL = 8  # the walking grid's squares, in the painting's pixels

# ---------------------------------------------------------------------- the cast
# Each person: how they look (folk.palette's arguments and folk's parts), and their
# kit: what they carry and do beyond what everyone does.

CAST = {
    "bram": {  # the miller: sacks of flour to the bakery
        "colours": dict(skin="tan", hair="5a3a2a", shirt="d8c8a0", trousers="7a5a3a",
                        hat="f2f0ea", band="d8d0c0", beard="5a3a2a"),
        "hair": "short", "hat": "cap", "beard": "moustache", "build": "stout", "apron": True,
        "kit": ["lift:sack", "lift:crate", "lift:plank", "sweep", "hammer", "strike"],
    },
    "hilde": {  # the baker
        "colours": dict(skin="fair", hair="8a4a2a", shirt="d870a8", trousers="d870a8",
                        hat="f6f4ee", band="e4dccc"),
        "hair": "bun", "hat": "chef", "dress": "long", "apron": True,
        "kit": ["hold:loaves", "hold:pie", "lift:crate", "sweep", "eat:bread"],
    },
    "tobin": {  # the old fisherman, on the dock
        "colours": dict(skin="fair", hair="eeeeee", shirt="5f86b0", trousers="5a5a6a",
                        hat="e0b860", band="b04030", beard="f4f4f4"),
        "hair": "bald", "hat": "straw", "beard": "full",
        "kit": ["fish", "lift:fish", "lift:bigfish", "lift:boot", "hold:bucket", "side:cane"],
    },
    "pip": {  # a boy, always running
        "colours": dict(skin="fair", hair="d0582c", shirt="3f8f4a", trousers="6b4a30"),
        "hair": "spiky", "build": "kid",
        "kit": ["fishd", "lift:fish", "lift:boot", "eat:sweet", "hold:ball", "eat:apple"],
    },
    "nell": {  # a girl with pigtails
        "colours": dict(skin="light", hair="e8c05a", shirt="4f7fd0", trousers="4f7fd0"),
        "hair": "tails", "build": "kid", "dress": "short",
        "kit": ["hold:flowers", "eat:sweet", "eat:apple"],
    },
    "wren": {  # the third of the children
        "colours": dict(skin="deep", hair="2a1a1a", shirt="e0a030", trousers="6a4a2a"),
        "hair": "curly", "build": "kid",
        "kit": ["hold:ball", "eat:sweet", "eat:apple", "lift:fish"],
    },
    "mira": {  # the flower seller, who waters every window box
        "colours": dict(skin="light", hair="b8542a", shirt="a888d8", trousers="a888d8",
                        hat="f06a9a", band="f8d050"),
        "hair": "long", "hat": "flower", "dress": "long",
        "kit": ["hold:flowers", "water", "eat:apple"],
    },
    "garrick": {  # the town guard
        "colours": dict(skin="tan", hair="3a2a1a", shirt="8a8e9a", trousers="4a3a3a",
                        hat="a8acb8", band="c04040", boots="3a2a22"),
        "hair": "short", "hat": "helmet",
        "kit": ["side:spear", "hold:lantern", "lift:plank", "hammer", "strike"],
    },
    "oswin": {  # the elder, who feeds the birds
        "colours": dict(skin="light", hair="f0f0f0", shirt="4a8a5a", trousers="4a8a5a",
                        beard="f4f4f4"),
        "hair": "bald", "beard": "full", "dress": "long",
        "kit": ["side:cane", "hold:book", "eat:bread"],
    },
    "dale": {  # the farmer
        "colours": dict(skin="tan", hair="6a4a2a", shirt="c04a3a", trousers="3e5f9a",
                        hat="e0b860", band="6a4a2a"),
        "hair": "short", "hat": "straw",
        "kit": ["lift:greens", "lift:crate", "lift:plank", "hold:basket", "push", "hammer", "strike"],
    },
    "rosa": {  # the grocer, behind the stall in the painting
        "colours": dict(skin="brown", hair="3a2418", shirt="5a9a5a", trousers="5a9a5a",
                        hat="e8c050", band="c04040"),
        "hair": "bob", "hat": "kerchief", "dress": "long", "apron": True,
        "kit": ["hold:basket", "lift:greens", "eat:apple"],
    },
    "lena": {  # draws water at the well
        "colours": dict(skin="fair", hair="2a2a3a", shirt="2a9a9a", trousers="2a9a9a",
                        hat="f4ead0", band="c8b890"),
        "hair": "long", "hat": "bandana", "dress": "long",
        "kit": ["crank", "hold:bucket", "hold:basket"],
    },
    "finn": {  # the courier
        "colours": dict(skin="light", hair="e8c878", shirt="3a5aa8", trousers="5a4a3a",
                        hat="3a5aa8", band="f0c040"),
        "hair": "short", "hat": "cap",
        "kit": ["hold:letter", "eat:apple"],
    },
    "ada": {  # out walking with Theo
        "colours": dict(skin="brown", hair="1e1418", shirt="c83a4a", trousers="c83a4a"),
        "hair": "long", "dress": "long",
        "kit": ["hold:flowers", "eat:sweet"],
    },
    "theo": {
        "colours": dict(skin="light", hair="7a4a24", shirt="3a7a4a", trousers="5a4430"),
        "hair": "short",
        "kit": ["hold:basket", "lift:crate", "lift:plank", "eat:sweet", "hammer", "strike"],
    },
    "marta": {  # keeps the inn, the house with the lantern
        "colours": dict(skin="fair", hair="b0aab0", shirt="8a5a3a", trousers="8a5a3a"),
        "hair": "bun", "dress": "long", "apron": True,
        "kit": ["hold:pie", "sweep", "hold:lantern"],
    },
    "quill": {  # the travelling merchant
        "colours": dict(skin="tan", hair="2a1a14", shirt="7a2a4a", trousers="7a2a4a",
                        hat="3a6a4a", band="f0c040", beard="2a1a14"),
        "hair": "short", "hat": "feather", "beard": "moustache", "dress": "long",
        "kit": ["hold:pot", "lift:crate"],
    },
    "lucius": {  # the fair's ringmaster
        "colours": dict(skin="light", hair="2a1a14", shirt="c02a2a", trousers="1e1e2a",
                        hat="1e1e28", band="c02a2a", beard="2a1a14"),
        "hair": "short", "hat": "top", "beard": "moustache",
        "kit": ["wand"],
    },
    "jinx": {  # juggles at the fair
        "colours": dict(skin="fair", hair="c0502c", shirt="8a3aa8", trousers="e8b030",
                        hat="e8b030", band="f4ead0"),
        "hair": "short", "hat": "jester",
        "kit": ["juggle"],
    },
    "corwin": {  # plays the lute
        "colours": dict(skin="tan", hair="d8b060", shirt="2a8a5a", trousers="5a3a2a",
                        hat="c03a3a", band="f4ead0"),
        "hair": "short", "hat": "feather",
        "kit": ["strum"],
    },
    "wizard": {  # comes on fair nights, for the fireworks
        "colours": dict(skin="light", hair="f0f0f0", shirt="7a58b8", trousers="7a58b8",
                        hat="9a78d0", band="f2c14e", beard="f4f4f4"),
        "hair": "bald", "hat": "wizard", "beard": "full", "dress": "long",
        "kit": ["wand"],
    },
}

# Visitors on market and fair days: made at random, the same each time this runs.
VISITORS = 12


def visitors() -> dict:
    rng = random.Random(7)
    hairs = ["short", "bob", "long", "bun", "curly", "spiky", "tails"]
    hats = ["", "", "", "straw", "cap", "kerchief", "feather", "bandana", "hood"]
    shirts = ["c84a4a", "4a78c8", "5a9a5a", "d8a030", "8a5ab0", "2a9a9a", "d86a3a", "6a6a7a",
              "b8a070", "e07aa8"]
    trousers = ["5a4430", "3e4f7a", "4a4a54", "6a5a3a", "2e3a2e"]
    hair_cols = ["2a1a14", "5a3a20", "8a5a2a", "c8a050", "e8d080", "b04a2a", "1e1418", "8a8a8a"]
    out = {}
    for i in range(VISITORS):
        kid = i % 4 == 3
        hair = rng.choice(hairs if not kid else ["spiky", "tails", "bob", "curly"])
        dress = rng.random() < 0.4 and not hair == "spiky"
        hat = rng.choice(hats) if not kid else ""
        shirt = rng.choice(shirts)
        out[f"visitor{i}"] = {
            "colours": dict(skin=rng.choice(list(folk.SKINS)), hair=rng.choice(hair_cols),
                            shirt=shirt, trousers=shirt if dress else rng.choice(trousers),
                            hat=rng.choice(shirts) if hat else "", band=rng.choice(hair_cols)),
            "hair": hair, "hat": hat, "dress": "long" if dress else "",
            "build": "kid" if kid else ("stout" if rng.random() < 0.2 else ""),
            "kit": ["hold:basket", "eat:sweet", "eat:apple", "lift:crate"],
        }
    return out


def person(spec: dict) -> dict:
    out = {k: v for k, v in spec.items() if k not in ("colours", "kit") and v}
    out["palette"] = folk.palette(**spec["colours"])
    return out


# ---------------------------------------------------------------------- frames


def frames_of(who: str, spec: dict) -> dict:
    """Every frame one person needs, named who/clip/way/n, each with its marks."""
    p = person(spec)
    F = folk.figure
    I = ITEMS
    out = {}

    def add(clip, way, n, *args, **kwargs):
        marks = {}
        out[f"{who}/{clip}/{way}/{n}"] = (F(p, way, *args, marks=marks, **kwargs), marks)

    for way in "dus":
        add("stand", way, 0, "down", "stand")
        if way == "s":
            add("walk", way, 0, "swing", "step")
            add("walk", way, 1, "swing2", "step")
        else:
            add("walk", way, 0, "swing", "step")
            add("walk", way, 1, "swing", "step", mirror_upper=True, mirror_lower=True)
    add("blink", "d", 0, "down", "stand", face="blink")
    add("blink", "s", 0, "down", "stand", face="blink")
    add("talk", "d", 0, "talk", "stand", face="talk")
    add("talk", "d", 1, "down", "stand", face="talk")
    add("talk", "s", 0, "talk", "stand", face="talk")
    add("talk", "s", 1, "down", "stand", face="talk")
    add("talk", "u", 0, "talk", "stand")
    add("laugh", "d", 0, "down", "stand", face="shut")
    add("laugh", "d", 1, "hold", "stand", face="talk", head_dy=-1)
    add("wave", "d", 0, "wave", "stand", face="talk")
    add("wave", "d", 1, "wave2", "stand", face="talk")
    add("wave", "s", 0, "wave", "stand")
    add("cheer", "d", 0, "cheer", "stand", face="talk")
    add("cheer", "u", 0, "cheer", "stand")
    add("sit", "d", 0, "down", "sit")
    add("sit", "s", 0, "down", "sit")
    add("sittalk", "d", 0, "talk", "sit", face="talk")
    add("sleep", "d", 0, "down", "sit", face="shut", head_dy=1)
    add("kneel", "s", 0, "reach", "kneel")

    for entry in spec["kit"]:
        kind, _, thing = entry.partition(":")
        if kind in ("lift", "hold", "side"):
            upper = {"lift": "lift", "hold": "hold", "side": "down"}[kind]
            for way in "dus":
                at = "12" if kind == "lift" or (kind == "hold" and way == "d") else "1"
                where = "back" if (way == "u" and kind == "hold") else "front"
                held = [(I[thing], where, at)]
                clip = f"{kind}_{thing}"
                add(clip, way, 0, upper, "stand", held=held)
                if way == "s":
                    add(clip, way, 1, upper, "step", held=held)
                    add(clip, way, 2, upper, "step", held=held)
                else:
                    add(clip, way, 1, upper, "step", held=held)
                    add(clip, way, 2, upper, "step", mirror_lower=True, held=held)
        elif kind == "eat":
            add(f"eat_{thing}", "d", 0, "eat", "stand", held=[(I[thing], "front", "1")], face="shut")
            add(f"eat_{thing}", "d", 1, "hold", "stand", held=[(I[thing], "front", "12")], face="talk")
        elif kind == "fish":
            add("fish", "s", 0, "raise", "sit", held=[(I["rod_back"], "back", "1")])
            add("fish", "s", 1, "aloft", "sit", held=[(I["rod_up"], "front", "1")])
            add("fish", "s", 2, "reach", "sit", held=[(I["rod_out"], "front", "1")])
            add("fish", "s", 3, "reach", "sit", held=[(I["rod_bent"], "front", "1")])
            add("fishstand", "s", 0, "raise", "stand", held=[(I["rod_back"], "back", "1")])
            add("fishstand", "s", 1, "aloft", "stand", held=[(I["rod_up"], "front", "1")])
            add("fishstand", "s", 2, "reach", "stand", held=[(I["rod_out"], "front", "1")])
            add("fishstand", "s", 3, "reach", "stand", held=[(I["rod_bent"], "front", "1")])
        elif kind == "fishd":
            add("fishd", "d", 0, "hold", "stand", held=[(I["rod_down"], "front", "12")])
            add("fishd", "d", 1, "hold", "stand", held=[(I["rod_down"], "front", "12")], head_dy=1)
        elif kind == "sweep":
            add("sweep", "s", 0, "low", "stand", held=[(I["broom"], "front", "1")])
            add("sweep", "s", 1, "back", "stand", held=[(I["broom2"], "front", "1")])
        elif kind == "hammer":
            add("hammer", "s", 0, "raise", "kneel", held=[(I["hammer_up"], "back", "1")])
            add("hammer", "s", 1, "reach", "kneel", held=[(I["hammer_down"], "front", "1")])
        elif kind == "strike":
            add("strike", "s", 0, "raise", "stand", held=[(I["hammer_up"], "back", "1")])
            add("strike", "s", 1, "low", "step", held=[(I["hammer_down"], "front", "1")])
        elif kind == "strum":
            add("strum", "d", 0, "strum", "stand", held=[(I["lute"], "front", "1")], face="talk")
            add("strum", "d", 1, "strum2", "stand", held=[(I["lute"], "front", "1")])
        elif kind == "juggle":
            add("juggle", "d", 0, "juggle", "stand", face="talk")
            add("juggle", "d", 1, "juggle2", "stand")
        elif kind == "crank":
            add("crank", "u", 0, "crank", "stand")
            add("crank", "u", 1, "crank2", "stand")
        elif kind == "water":
            add("water", "s", 0, "reach", "stand", held=[(I["can"], "front", "1")])
        elif kind == "wand":
            add("wand", "s", 0, "raise", "stand", held=[(I["wand"], "back", "1")])
            add("wand", "s", 1, "aloft", "stand", held=[(I["wand"], "front", "1")])
            add("wand", "d", 0, "wave", "stand", face="talk")
        elif kind == "push":
            add("push", "s", 0, "low", "step")
            add("push", "s", 1, "low", "stand")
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
    for name, front in M.FRONT.items():  # nobody stands inside a thing that hides them
        if name in ("well", "stalls"):
            ImageDraw.Draw(people).polygon(front["outline"], fill=0)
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
    """Each front part cut out of the painting, packed. Returns the sheet and each
    part's place in it, where it goes on the painting, and its foot."""
    images = {}
    where = {}
    for name, front in M.FRONT.items():
        xs = [x for x, _ in front["outline"]]
        ys = [y for _, y in front["outline"]]
        box = (max(0, min(xs)), max(0, min(ys)), min(1536, max(xs)), min(1024, max(ys)))
        mask = Image.new("L", painting.size, 0)
        ImageDraw.Draw(mask).polygon(front["outline"], fill=255)
        part = Image.new("RGBA", painting.size, (0, 0, 0, 0))
        part.paste(painting, (0, 0), mask)
        images[name] = part.crop(box)
        where[name] = {"at": [box[0], box[1]], "foot": front["foot"]}
    sheet, places = pack(images, width=1024)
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
    frames.update(animal_frames())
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
        "frames": {name: list(places[name]) + list(offsets[name]) for name in sorted(frames)},
        "tips": tips,
        "cast": {who: {"kit": spec["kit"], "kid": spec.get("build") == "kid"} for who, spec in cast.items()},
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
