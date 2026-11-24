#!/usr/bin/env python3
"""Turns the paintings in gen-images/ into the opening's pictures.

    python3 art/opening/make.py        (from the menu/ folder; needs numpy and Pillow)

Each painting is cut into layers by how far away things are, so that running into it
the near layers can rush past while the far ones hardly move. For each painting it
writes, to pi/launcher/opening/:
    <name>-0.png ...   its layers at 960 x 540 scale, farthest first. Each holds what
                       is at its distance, with what the nearer layers hide behind them
                       painted in, and is cut down to what it covers.
    <name>-hand.png    the hand on its own, so it stays with the player
    <name>-depth.png   how near each part of the painting is, small (white is nearest)
and once:
    gun.png            the gun, the same in every scene
    cut.json           where every layer, hand and the gun sit, in 960 x 540 pixels, and
                       how near each layer is (0 the farthest thing in the painting, 1 the
                       nearest)

The hand and gun masks come from cut.py, the depth from depth.py; both are kept in
art/opening/. The order the paintings play in, and how each one moves, is in
pi/launcher/opening.gd.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
MENU = HERE.parent.parent
PAINTINGS = MENU.parent / "gen-images"
MASKS = HERE / "masks"
DEPTH = HERE / "depth"
OUT = MENU / "pi/launcher/opening"

SIZE = (960, 540)
# How far past the frame the hand and gun carry on (in 960 x 540 pixels), so they can
# bob without their cut ends showing.
EXTEND = 48
# Where one layer ends and the next begins: the share of the painting farther away than
# each cut. Cutting by share rather than by distance gives every layer something in it
# however a painting's depth is spread. SOFT is how soft each cut is, in nearness.
LAYERS = [0.35, 0.55, 0.72, 0.87]
SOFT = 0.03
GUN_FROM = "portcullis"  # whose gun is used in every scene: the cleanest cut

NAMES = {
    "portcullis": "Dawn Run Under the Portcullis-1",
    "desert": "Sandstorm sprint to the pyramids-2",
    "temple": "Sunlit Temple Vault-1",
    "jungle": "Reaching Hand at the Vine Curtain",
    "forest": "Duck Beneath the Moonlit Trunk",
    "manor": "Pushing Into the Haunted Victorian Hall-2",
    "bulkhead": "Sprinting Through a Closing Bulkhead-2",
    "fissure": "Pixel Leap Across an Alien Fissure-1",
}


def load_mask(name: str, part: str) -> Image.Image:
    return Image.open(MASKS / f"{name} {part}.png").convert("L").point(lambda v: 255 if v > 127 else 0)


def largest_part(mask: Image.Image) -> Image.Image:
    """Drops the specks a cut leaves away from the hand or gun itself."""
    a = np.asarray(mask) > 0
    seen = np.zeros_like(a)
    best, best_count = a, 0
    # Flood the part each sampled pixel is in; the biggest part wins. Specks no sample
    # lands on are left out either way.
    ys, xs = np.nonzero(a)
    step = max(1, len(ys) // 400)
    for y, x in zip(ys[::step], xs[::step]):
        if seen[y, x]:
            continue
        work = mask.copy()
        ImageDraw.floodfill(work, (int(x), int(y)), 128)
        part = np.asarray(work) == 128
        seen |= part
        if part.sum() > best_count:
            best, best_count = part, part.sum()
    return Image.fromarray(best.astype(np.uint8) * 255)


def down_to_bottom(mask: Image.Image) -> Image.Image:
    """Everything under the gun's top edge, to the bottom of the frame: takes in the bit
    of hand holding it and the end of the barrel, which the cut sometimes misses."""
    a = np.asarray(mask) > 0
    out = a.copy()
    for x in np.nonzero(a.any(axis=0))[0]:
        out[np.argmax(a[:, x]):, x] = True
    return Image.fromarray((out * 255).astype(np.uint8))


def smooth_fill(rgb: np.ndarray, known: np.ndarray) -> np.ndarray:
    """The unknown pixels, coloured smoothly from the known ones round them (push-pull)."""
    levels = []
    c, a = rgb * known[..., None], known.astype(np.float64)
    while True:
        levels.append((c, a))
        h, w = a.shape
        if h <= 1 and w <= 1:
            break
        ph, pw = h + h % 2, w + w % 2
        c = np.pad(c, ((0, ph - h), (0, pw - w), (0, 0)))
        a = np.pad(a, ((0, ph - h), (0, pw - w)))
        c = c.reshape(ph // 2, 2, pw // 2, 2, 3).sum(axis=(1, 3))
        a = a.reshape(ph // 2, 2, pw // 2, 2).sum(axis=(1, 3))
        cap = np.maximum(a, 1.0)
        c, a = c / cap[..., None], a / cap
    colour = levels[-1][0] / max(levels[-1][1].item(), 1e-6)
    for c, a in reversed(levels[:-1]):
        h, w = a.shape
        colour = c + resize(colour, (w, h)) * (1.0 - a)[..., None]
    return colour


def resize(rgb: np.ndarray, size: tuple[int, int]) -> np.ndarray:
    return np.stack([np.asarray(Image.fromarray(rgb[..., i].astype(np.float32), "F").resize(
        size, Image.BILINEAR)) for i in range(3)], axis=-1)


def blur(rgb: np.ndarray, sigma: float) -> np.ndarray:
    reach = int(sigma * 3)
    weights = np.exp(-0.5 * (np.arange(-reach, reach + 1) / sigma) ** 2)
    weights /= weights.sum()
    for axis in (0, 1):
        pad = [(0, 0)] * 3
        pad[axis] = (reach, reach)
        padded = np.pad(rgb, pad, mode="edge")
        size = rgb.shape[axis]
        rgb = sum(wt * np.take(padded, range(i, i + size), axis=axis) for i, wt in enumerate(weights))
    return rgb


def nearest_known(known: np.ndarray, needed: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """For every `needed` pixel, the row and column of a known pixel near it, grown
    outward from the edge of each hole one step at a time."""
    h, w = known.shape
    ys, xs = np.mgrid[0:h, 0:w]
    sy, sx = np.where(known, ys, -1), np.where(known, xs, -1)
    while (sy[needed] < 0).any():
        for axis, step in ((0, 1), (0, -1), (1, 1), (1, -1)):
            ny, nx = np.roll(sy, step, axis), np.roll(sx, step, axis)
            edge = [slice(None), slice(None)]
            edge[axis] = 0 if step == 1 else -1
            ny[tuple(edge)] = -1  # no wrapping round the frame
            take = (sy < 0) & (ny >= 0)
            sy[take], sx[take] = ny[take], nx[take]
    return sy, sx


def fill_holes(rgb: np.ndarray, known: np.ndarray, needed: np.ndarray | None = None) -> np.ndarray:
    """Paints over the unknown pixels (those that are `needed`; the rest are left as
    they come). The colour comes from a smooth fill; the texture from the picture just
    outside the hole, mirrored into it, so a stone wall carries on as stone rather than
    as a smear."""
    h, w = known.shape
    ys, xs = np.mgrid[0:h, 0:w]
    needed = ~known if needed is None else needed & ~known
    sy, sx = nearest_known(known, needed)
    sy, sx = np.where(sy < 0, ys, sy), np.where(sx < 0, xs, sx)
    my = np.clip(2 * sy - ys, 0, h - 1)
    mx = np.clip(2 * sx - xs, 0, w - 1)
    # A mirror image that lands in a hole takes that spot's nearest known pixel instead.
    my, mx = np.where(known[my, mx], my, sy[my, mx]), np.where(known[my, mx], mx, sx[my, mx])
    mirror = rgb[my, mx]
    textured = smooth_fill(rgb, known) + grain(rgb, known, needed)
    # Right at the edge the mirror image is the better match. Deeper in it only repeats
    # the edge in streaks, so the colour is smooth there and the grain is the picture's own.
    near = np.clip(1.0 - (np.hypot(ys - sy, xs - sx) - 6.0) / 12.0, 0.0, 1.0)[..., None]
    out = mirror * near + textured * (1.0 - near)
    return np.where(needed[..., None], out, rgb)


def grain(rgb: np.ndarray, known: np.ndarray, needed: np.ndarray, block: int = 16) -> np.ndarray:
    """Fine detail for a hole: square patches of the known picture's detail, picked at
    random, so a filled patch of wall or sand has the grain of wall or sand."""
    # Light and dark only, at most of its strength, and from the calmer half of the
    # picture: colour or a sharp edge copied in reads as confetti.
    light = (rgb - blur(rgb, 3.0)).mean(axis=2, keepdims=True)
    detail = np.repeat(light * 0.7, 3, axis=2)
    h, w = known.shape
    sources = [(y, x) for y in range(0, h - block, block // 2) for x in range(0, w - block, block // 2)
               if known[y:y + block, x:x + block].all()]
    out = np.zeros_like(rgb)
    if not sources:
        return out
    busy = [float(np.abs(light[y:y + block, x:x + block]).mean()) for y, x in sources]
    calm = np.median(busy)
    sources = [source for source, b in zip(sources, busy) if b <= calm]
    pick = np.random.default_rng(len(sources))
    for y in range(0, h, block):
        for x in range(0, w, block):
            if needed[y:y + block, x:x + block].any():
                sy, sx = sources[pick.integers(len(sources))]
                patch = detail[sy:sy + block, sx:sx + block]
                out[y:y + block, x:x + block] = patch[:min(block, h - y), :min(block, w - x)]
    return out


def sprite(rgb: np.ndarray, alpha: np.ndarray, extend: int = EXTEND) -> tuple[Image.Image, list[int]]:
    """The cut-out with its edges carried on past the frame, cropped to what is there.
    Returns the image and its top-left corner in frame pixels."""
    rgba = np.clip(np.dstack([rgb, alpha]), 0, 255).astype(np.uint8)
    rgba = np.pad(rgba, ((extend, extend), (extend, extend), (0, 0)), mode="edge")
    ys, xs = np.nonzero(rgba[..., 3] > 8)
    top, left = ys.min(), xs.min()
    crop = rgba[top:ys.max() + 1, left:xs.max() + 1]
    return Image.fromarray(crop, "RGBA"), [int(left - extend), int(top - extend)]


def top_left(mask: Image.Image) -> np.ndarray:
    ys, xs = np.nonzero(np.asarray(mask) > 127)
    return np.array([xs.min(), ys.min()])


def smoothstep(low: float, high: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - low) / (high - low), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def nearness(name: str, gone: np.ndarray) -> np.ndarray:
    """depth.py's map, stretched so the scenery runs from 0 to 1 (the hand and gun,
    nearest of all, would otherwise squash it), with the hand and gun's place given the
    depth of what is round it."""
    near = np.asarray(Image.open(DEPTH / f"{name}.png")).astype(np.float64) / 65535.0
    low, high = np.percentile(near[~gone], [1.0, 99.5])
    near = np.clip((near - low) / (high - low), 0.0, 1.0)
    filled = smooth_fill(np.repeat(near[..., None], 3, axis=2), ~gone)[..., 0]
    return np.where(gone, filled, near)


def layers(key: str, rgb: np.ndarray, near: np.ndarray, gone: np.ndarray) -> list[dict]:
    """Cuts the painting into layers by nearness and writes them. Returns each one's
    place and nearness for cut.json."""
    cuts = list(np.quantile(near[~gone], LAYERS))
    for k in range(1, len(cuts)):  # keep the cuts apart, or two layers are one
        cuts[k] = max(cuts[k], cuts[k - 1] + 0.06)
    cuts = [-1.0] + cuts + [2.0]
    made = []
    for k in range(len(cuts) - 1):
        low, high = cuts[k], cuts[k + 1]
        # Everything at this distance or nearer is in the layer...
        alpha = np.ones_like(near) if k == 0 else smoothstep(low - SOFT, low + SOFT, near)
        mine = (near >= low) & (near < high)
        if (alpha > 0.5).mean() < 0.002 or mine.sum() < 200:
            continue  # nothing at this distance
        # ...but only what is at this distance is shown as it is. Where nearer things
        # are, the layer shows what they hide: its own surroundings, carried on.
        known = (near >= low - SOFT) & (near < high + SOFT) & ~gone
        colour = fill_holes(rgb, known, alpha > 0.004)
        image, at = sprite(colour, alpha * 255.0)
        image.save(OUT / f"{key}-{len(made)}.png", optimize=True)
        made.append({"at": at, "near": round(float(np.median(near[mine])), 3)})
    return made


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.png"):  # everything here is made below
        old.unlink()
    cut = {"size": list(SIZE), "extend": EXTEND, "worlds": {}}
    gun_corners = {}
    for key, name in NAMES.items():
        painting = Image.open(PAINTINGS / f"{name}.png").convert("RGB").resize(SIZE, Image.LANCZOS)
        rgb = np.asarray(painting).astype(np.float64)
        hand = largest_part(load_mask(name, "hand")).resize(SIZE, Image.BOX)
        gun_alone = largest_part(load_mask(name, "gun")).resize(SIZE, Image.BOX)
        gun_corners[key] = top_left(gun_alone)
        gun = down_to_bottom(gun_alone)

        # The hand and gun (and a few pixels round them) are painted out of the world.
        gone = Image.fromarray(np.maximum(np.asarray(hand), np.asarray(gun)))
        gone = np.asarray(gone.filter(ImageFilter.MaxFilter(11))) > 8
        near = nearness(name, gone)
        world = {"layers": layers(key, rgb, near, gone)}
        small = Image.fromarray((near * 255).astype(np.uint8)).resize((96, 54), Image.BOX)
        small.save(OUT / f"{key}-depth.png", optimize=True)

        image, at = sprite(rgb, np.asarray(hand))
        image.save(OUT / f"{key}-hand.png", optimize=True)
        world["hand"] = at

        # The light the gun should take on here: the picture's average colour, as a
        # multiplier around 1 (the gun is lit for the dawn castle it was cut from).
        mean = rgb[~gone].mean(axis=0)
        world["tint"] = [round(float(v), 3) for v in mean / mean.mean()]
        cut["worlds"][key] = world

        if key == GUN_FROM:
            # Carried on further: it is moved up below, and bobs.
            image, at = sprite(rgb, np.asarray(gun), extend=2 * EXTEND)
            image.save(OUT / "gun.png", optimize=True)
            cut["gun"] = at
            cut["gun_tint"] = world["tint"]
        print("made", key, [layer["near"] for layer in world["layers"]])
    # The castle's gun is held lower than most; put it where the paintings mostly have it.
    move = np.median([c for c in gun_corners.values()], axis=0) - gun_corners[GUN_FROM]
    cut["gun"] = [int(v + m) for v, m in zip(cut["gun"], move)]
    (OUT / "cut.json").write_text(json.dumps(cut, indent=1) + "\n")


if __name__ == "__main__":
    main()
