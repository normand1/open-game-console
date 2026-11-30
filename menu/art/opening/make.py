#!/usr/bin/env python3
"""Turns the paintings in gen-images/ into the opening's pictures.

    python3 art/opening/make.py        (from the menu/ folder; needs numpy, scipy and Pillow)

Each painting is cut into layers by how far away things are (layers.py), so that
running into it the near layers can rush past while the far ones hardly move. Each
layer is whole things with hard edges: the painting's own pixels where they show, and
where nearer layers hide it, what paint.py painted there, made into pixel art in the
painting's own colours. For each painting it writes, to pi/launcher/opening/:
    <name>-0.png ...   its layers at 960 x 540 scale, farthest first, each cut down to
                       what it covers. The farthest fills the frame; every layer carries
                       on 48 pixels past it
    <name>-hand.png    the hand on its own, so it stays with the player
    <name>-depth.png   how near each part of the painting is, small (white is nearest)
and once:
    gun.png            the gun, the same in every scene
    cut.json           where every layer, hand and the gun sit, in 960 x 540 pixels, and
                       how near each layer is (0 the farthest thing in the painting, 1 the
                       nearest)

The hand and gun masks come from cut.py, the depth from depth.py and what each layer
hides from paint.py; all three are kept in art/opening/. The order the paintings play
in, and how each one moves, is in pi/launcher/opening.gd.
"""
import json

import numpy as np
from PIL import Image
from scipy import ndimage

import layers
from layers import EXTEND, SIZE, SPECK

OUT = layers.HERE.parent.parent / "pi/launcher/opening"
GUN_FROM = "portcullis"  # whose gun is used in every scene: the cleanest cut
# What is painted in is made pixel art again: shrunk by this much, each pixel given the
# nearest of the painting's own COLOURS, and grown back square. The near things in the
# paintings are drawn in pixels about 3 or 4 of these across, the far ones about 2.
CELL = {"far": 2, "near": 3}
COLOURS = 96


def pixel_art(rgb: np.ndarray, palette: Image.Image, cell: int) -> np.ndarray:
    h, w = rgb.shape[:2]
    small = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).resize((w // cell, h // cell), Image.BOX)
    small = small.quantize(palette=palette, dither=Image.Dither.NONE).convert("RGB")
    return np.asarray(small.resize((w // cell * cell, h // cell * cell), Image.NEAREST)).astype(np.float64)


def tidy(shown: np.ndarray, fixed: np.ndarray, free: np.ndarray) -> np.ndarray:
    """`shown` without specks or pinholes smaller than SPECK, changing only `free`
    pixels; a speck touching `fixed` stays."""
    parts, count = ndimage.label(shown)
    if count:
        sizes = ndimage.sum(np.ones_like(parts), parts, range(1, count + 1))
        anchored = ndimage.maximum(fixed, parts, range(1, count + 1)) > 0
        drop = np.nonzero((sizes < SPECK) & ~anchored)[0] + 1
        shown = shown & ~np.isin(parts, drop)
    holes, count = ndimage.label(~shown)
    if count:
        sizes = ndimage.sum(np.ones_like(holes), holes, range(1, count + 1))
        inside = ndimage.minimum(free, holes, range(1, count + 1)) > 0
        fill = np.nonzero((sizes < SPECK) & inside)[0] + 1
        shown = shown | np.isin(holes, fill)
    return shown


def cuts_painted_for(key: str) -> list[float]:
    path = layers.World.cuts_path_for(key)
    if not path.exists():
        raise SystemExit(f"{path.name} is missing: run art/opening/paint.py {key}")
    return json.loads(path.read_text())["cuts"]


def layer_image(world: layers.World, k: int, palette: Image.Image) -> tuple[np.ndarray, np.ndarray]:
    """Layer `k` of `world`: its colours and where it shows, at layers.CANVAS."""
    hole = layers.painted_in(world.labels, world.gone, k)
    path = world.plate_path(k)
    if not path.exists():
        raise SystemExit(f"{path.name} is missing: run art/opening/paint.py {world.key}")
    plate = np.asarray(Image.open(path).convert("RGB")).astype(np.float64)
    cell = CELL["far"] if k < world.count // 2 else CELL["near"]
    colour = np.where(hole[..., None], pixel_art(plate, palette, cell), world.rgb)
    if k == 0:
        return colour, np.ones(hole.shape, bool)
    # Of what was painted in, this layer takes what is at its distance or nearer, with
    # the edge moved onto the edge in the painting-in. Behind the hand and gun it takes
    # only what carries on the layer round them as well (layers.py gives that place the
    # depth round it), as the model paints things there no one asked for.
    near = np.asarray(Image.open(world.plate_depth_path(k))).astype(np.float64) / 255.0
    behind_hand = world.gone & (world.labels >= 0) & (world.labels <= k)
    mine = (world.band(near) >= k) & np.where(behind_hand, world.labels == k, True)
    mine = layers.guided(colour / 255.0, mine.astype(np.float64)) > 0.5
    own = layers.own(world.labels, world.gone, k)
    return colour, tidy(own | (hole & mine), own, hole)


def sprite(rgb: np.ndarray, shown: np.ndarray) -> tuple[Image.Image, list[int]]:
    """A layer at layers.CANVAS cut down to what it covers, with its top-left corner in
    frame pixels."""
    ys, xs = np.nonzero(shown)
    top, left, bottom, right = ys.min(), xs.min(), ys.max() + 1, xs.max() + 1
    rgba = np.dstack([np.clip(rgb, 0, 255), shown * 255.0]).astype(np.uint8)[top:bottom, left:right]
    return Image.fromarray(rgba, "RGBA"), [int(left - EXTEND), int(top - EXTEND)]


def body_sprite(rgb: np.ndarray, mask: np.ndarray, extend: int) -> tuple[Image.Image, list[int]]:
    """The hand or gun (at SIZE) with its cut ends carried on past the frame, cropped
    to what is there. Returns the image and its top-left corner in frame pixels."""
    rgba = np.dstack([rgb, mask * 255.0]).astype(np.uint8)
    rgba = np.pad(rgba, ((extend, extend), (extend, extend), (0, 0)), mode="edge")
    ys, xs = np.nonzero(rgba[..., 3] > 127)
    top, left = ys.min(), xs.min()
    return Image.fromarray(rgba[top:ys.max() + 1, left:xs.max() + 1], "RGBA"), [int(left - extend), int(top - extend)]


def top_left(mask: np.ndarray) -> np.ndarray:
    ys, xs = np.nonzero(mask)
    return np.array([xs.min(), ys.min()])


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.png"):  # everything here is made below
        old.unlink()
    cut = {"size": list(SIZE), "extend": EXTEND, "worlds": {}}
    gun_corners = {}
    for key in layers.NAMES:
        world = layers.World(key, cuts_painted_for(key))
        inside = (slice(EXTEND, EXTEND + SIZE[1]), slice(EXTEND, EXTEND + SIZE[0]))
        rgb = world.rgb[inside]
        palette = Image.fromarray(rgb.astype(np.uint8)).quantize(COLOURS, method=Image.Quantize.MEDIANCUT)
        made = []
        for k in range(world.count):
            colour, shown = layer_image(world, k, palette)
            image, at = sprite(colour, shown)
            image.save(OUT / f"{key}-{k}.png", optimize=True)
            made.append({"at": at, "near": round(world.nearness[k], 3)})
        cut_world = {"layers": made}
        small = Image.fromarray((world.near[inside] * 255).astype(np.uint8)).resize((96, 54), Image.BOX)
        small.save(OUT / f"{key}-depth.png", optimize=True)

        hand = layers.hand_mask(world.name)
        image, at = body_sprite(rgb, hand, EXTEND)
        image.save(OUT / f"{key}-hand.png", optimize=True)
        cut_world["hand"] = at

        # The light the gun should take on here: the picture's average colour, as a
        # multiplier around 1 (the gun is lit for the dawn castle it was cut from).
        gone = world.gone[inside]
        mean = rgb[~gone].mean(axis=0)
        cut_world["tint"] = [round(float(v), 3) for v in mean / mean.mean()]
        cut["worlds"][key] = cut_world

        gun_alone = np.asarray(layers.largest_part(layers.load_mask(world.name, "gun")).resize(SIZE, Image.BOX)) > 127
        gun_corners[key] = top_left(gun_alone)
        if key == GUN_FROM:
            # Carried on further: it is moved up below, and bobs.
            image, at = body_sprite(rgb, layers.gun_mask(world.name), 2 * EXTEND)
            image.save(OUT / "gun.png", optimize=True)
            cut["gun"] = at
            cut["gun_tint"] = cut_world["tint"]
        print("made", key, [layer["near"] for layer in made])
    # The castle's gun is held lower than most; put it where the paintings mostly have it.
    move = np.median([c for c in gun_corners.values()], axis=0) - gun_corners[GUN_FROM]
    cut["gun"] = [int(v + m) for v, m in zip(cut["gun"], move)]
    (OUT / "cut.json").write_text(json.dumps(cut, indent=1) + "\n")


if __name__ == "__main__":
    main()
