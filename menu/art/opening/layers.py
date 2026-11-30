"""How each painting is cut into layers by distance, shared by paint.py and make.py.

A painting is cut where nothing in it is: at distances where the depth jumps from one
thing to the next (the edge of an arch, a log, a door), not across a floor or a wall
that runs away from the camera, which would tear as its two halves moved apart. Each
cut's edge is then moved onto the edge in the painting itself, as depth maps blur
there, and specks are given to what is round them. Every layer is whole things with
hard edges.

Layer 0 is the farthest, and fills the frame. Each nearer layer takes a few pixels
more than its own things, so their outlines go with them rather than staying behind
as a ghost on the layer behind.
"""
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

import fill

HERE = Path(__file__).resolve().parent
PAINTINGS = HERE.parent.parent.parent / "gen-images"
MASKS = HERE / "masks"
DEPTH = HERE / "depth"
PLATES = HERE / "plates"

SIZE = (960, 540)
# How far past the frame every layer carries on (in SIZE's pixels), so the camera can bob
# and turn without its edges showing. It is painted in like what the layers hide.
EXTEND = 48
CANVAS = (SIZE[0] + 2 * EXTEND, SIZE[1] + 2 * EXTEND)
CUTS = 3  # four layers a painting
BINS = 200  # nearness is weighed in steps of 1/BINS
GAP = 0.07  # cuts at least this far apart in nearness
LEAST = 0.04  # each layer holds at least this share of the painting
SMOOTH = 0.025  # neighbours nearer in nearness than this are on one surface
REACH = 2  # pixels each layer takes round its own things, and each painting-in goes past them
SPECK = 120  # a piece of a layer smaller than this (in pixels) joins what is round it
SIGHT = 14  # how far above the cut of the gun its sight reaches (pixels)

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


def picture(name: str) -> np.ndarray:
    """The painting at SIZE, as floats 0 to 255."""
    image = Image.open(PAINTINGS / f"{name}.png").convert("RGB").resize(SIZE, Image.LANCZOS)
    return np.asarray(image).astype(np.float64)


def load_mask(name: str, part: str) -> Image.Image:
    return Image.open(MASKS / f"{name} {part}.png").convert("L").point(lambda v: 255 if v > 127 else 0)


def largest_part(mask: Image.Image) -> Image.Image:
    """Drops the specks a cut leaves away from the hand or gun itself."""
    parts, count = ndimage.label(np.asarray(mask) > 0)
    if count == 0:
        return mask
    sizes = ndimage.sum(np.ones_like(parts), parts, range(1, count + 1))
    return Image.fromarray(((parts == np.argmax(sizes) + 1) * 255).astype(np.uint8))


def down_to_bottom(mask: Image.Image) -> Image.Image:
    """Everything under the gun's top edge, to the bottom of the frame: takes in the bit
    of hand holding it and the end of the barrel, which the cut sometimes misses."""
    a = np.asarray(mask) > 0
    out = a.copy()
    for x in np.nonzero(a.any(axis=0))[0]:
        out[np.argmax(a[:, x]):, x] = True
    return Image.fromarray((out * 255).astype(np.uint8))


def hand_mask(name: str) -> np.ndarray:
    """The hand, at SIZE, hard-edged."""
    return np.asarray(largest_part(load_mask(name, "hand")).resize(SIZE, Image.BOX)) > 127


def gun_mask(name: str) -> np.ndarray:
    """The gun and what holds it, down to the bottom of the frame, at SIZE."""
    gun = largest_part(load_mask(name, "gun")).resize(SIZE, Image.BOX)
    return np.asarray(down_to_bottom(gun.point(lambda v: 255 if v > 127 else 0))) > 127


def without_sight(rgb: np.ndarray, gun: np.ndarray, gone: np.ndarray) -> np.ndarray:
    """`rgb` with the gun's front sight painted out from the pixels round it. The cut of
    the gun stops below the sight, which would stay behind on the world and slide away
    from the gun as a ghost of it."""
    top = np.nonzero(gun)[0].min()
    bump = np.nonzero(gun[top:top + 4].any(axis=0))[0]  # the top of the gun, where it sits
    sight = np.zeros_like(gun)
    sight[max(top - SIGHT, 0):top + 2, max(bump.min() - 5, 0):bump.max() + 6] = True
    sight &= ~gun
    return fill.complete(rgb, sight, ~sight & ~gone)


def gone_mask(name: str) -> np.ndarray:
    """The hand and gun, which are painted out of the world, and a little round them."""
    return ndimage.binary_dilation(hand_mask(name) | gun_mask(name), iterations=REACH + 1)


def smooth_fill(values: np.ndarray, known: np.ndarray) -> np.ndarray:
    """The unknown values, filled smoothly from the known ones round them (push-pull)."""
    levels = []
    c, a = values * known, known.astype(np.float64)
    while True:
        levels.append((c, a))
        h, w = a.shape
        if h <= 1 and w <= 1:
            break
        ph, pw = h + h % 2, w + w % 2
        c = np.pad(c, ((0, ph - h), (0, pw - w)))
        a = np.pad(a, ((0, ph - h), (0, pw - w)))
        c = c.reshape(ph // 2, 2, pw // 2, 2).sum(axis=(1, 3))
        a = a.reshape(ph // 2, 2, pw // 2, 2).sum(axis=(1, 3))
        cap = np.maximum(a, 1.0)
        c, a = c / cap, a / cap
    out = levels[-1][0] / max(levels[-1][1].item(), 1e-6)
    for c, a in reversed(levels[:-1]):
        h, w = a.shape
        up = np.asarray(Image.fromarray(out.astype(np.float32), "F").resize((w, h), Image.BILINEAR))
        out = c + up * (1.0 - a)
    return out


def nearness(name: str, gone: np.ndarray) -> np.ndarray:
    """depth.py's map, stretched so the scenery runs from 0 to 1 (the hand and gun,
    nearest of all, would otherwise squash it), with the hand and gun's place given the
    depth of what is round it."""
    near = np.asarray(Image.open(DEPTH / f"{name}.png")).astype(np.float64) / 65535.0
    low, high = np.percentile(near[~gone], [1.0, 99.5])
    near = np.clip((near - low) / (high - low), 0.0, 1.0)
    return np.where(gone, smooth_fill(near, ~gone), near)


def seam_cost(near: np.ndarray, gone: np.ndarray) -> np.ndarray:
    """For a cut at each nearness step: how many pairs of neighbouring pixels on one
    smooth surface it would part. Low at distances nothing smooth runs through."""
    change = np.zeros(BINS + 1)
    for a, b, ok in (
        (near[:, :-1], near[:, 1:], ~gone[:, :-1] & ~gone[:, 1:]),
        (near[:-1, :], near[1:, :], ~gone[:-1, :] & ~gone[1:, :]),
    ):
        low, high = np.minimum(a, b)[ok], np.maximum(a, b)[ok]
        smooth = high - low < SMOOTH
        np.add.at(change, np.clip((low[smooth] * BINS).astype(int) + 1, 0, BINS), 1)
        np.add.at(change, np.clip((high[smooth] * BINS).astype(int) + 1, 0, BINS), -1)
    return np.cumsum(change)[:BINS]


def choose_cuts(near: np.ndarray, gone: np.ndarray) -> list[float]:
    """The CUTS nearnesses that part the fewest smooth surfaces, kept GAP apart, with
    LEAST of the painting in every layer."""
    cost = seam_cost(near, gone)
    counts = np.histogram(near[~gone], bins=BINS, range=(0.0, 1.0))[0]
    # The share of the painting farther than a cut at each step.
    farther = np.concatenate([[0.0], np.cumsum(counts) / counts.sum()])
    steps = np.arange(BINS)
    # total[k][s]: the least cost of k + 1 cuts with the last at step s (by the steps
    # before it, kept in `came`), each layer so far wide and big enough.
    total = np.where(farther[:BINS] >= LEAST, cost, np.inf)
    total[0] = np.inf
    came = []
    for _ in range(CUTS - 1):
        allowed = ((steps[:, None] - steps[None, :] >= GAP * BINS)
                   & (farther[steps][:, None] - farther[steps][None, :] >= LEAST))
        options = np.where(allowed, total[None, :], np.inf)
        came.append(options.argmin(axis=1))
        total = cost + options.min(axis=1)
    total = np.where(1.0 - farther[:BINS] >= LEAST, total, np.inf)
    last = int(total.argmin())
    if not np.isfinite(total[last]):
        raise ValueError("no way to cut this painting into layers that big")
    cuts = [last]
    for back in reversed(came):
        cuts.insert(0, int(back[cuts[0]]))
    return [s / BINS for s in cuts]


def guided(guide: np.ndarray, p: np.ndarray, r: int = 4, eps: float = 1e-3) -> np.ndarray:
    """He, Sun and Tang's guided filter: p smoothed, but with its edges moved onto the
    edges in `guide` (a colour picture, 0 to 1)."""
    def box(x):
        return ndimage.uniform_filter(x, size=(2 * r + 1, 2 * r + 1) + (1,) * (x.ndim - 2), mode="nearest")
    mean_i, mean_p = box(guide), box(p)
    cov = box(guide * p[..., None]) - mean_i * mean_p[..., None]
    var = np.empty(guide.shape[:2] + (3, 3))
    for i in range(3):
        for j in range(3):
            var[..., i, j] = box(guide[..., i] * guide[..., j]) - mean_i[..., i] * mean_i[..., j]
    a = np.linalg.solve(var + eps * np.eye(3), cov[..., None])[..., 0]
    b = mean_p - (a * mean_i).sum(-1)
    return (box(a) * guide).sum(-1) + box(b)


def no_specks(labels: np.ndarray, count: int) -> np.ndarray:
    """Every piece of a layer smaller than SPECK takes the layer round it."""
    for _ in range(4):
        changed = False
        for k in range(count):
            parts, n = ndimage.label(labels == k)
            if n == 0:
                continue
            sizes = ndimage.sum(np.ones_like(parts), parts, range(1, n + 1))
            small = np.isin(parts, np.nonzero(sizes < SPECK)[0] + 1)
            if small.any():
                # The nearest layer round each speck grows over it, a step at a time.
                grown = ndimage.grey_dilation(np.where(small, -1, labels), size=3)
                while (grown[small] < 0).any():
                    grown = np.where(grown < 0, ndimage.grey_dilation(grown, size=3), grown)
                labels = np.where(small, grown, labels)
                changed = True
        if not changed:
            break
    return labels


def assign(rgb: np.ndarray, near: np.ndarray, cuts: list[float]) -> np.ndarray:
    """Which layer every pixel is in: by distance, with the edges between layers moved
    onto the painting's own edges."""
    rough = np.digitize(near, cuts)
    count = len(cuts) + 1
    score = np.stack([guided(rgb / 255.0, (rough == k).astype(np.float64)) for k in range(count)], -1)
    return no_specks(score.argmax(-1), count)


def grow(mask: np.ndarray, by: int = REACH) -> np.ndarray:
    return ndimage.binary_dilation(mask, iterations=by) if by > 0 else mask


def painted_in(labels: np.ndarray, gone: np.ndarray, layer: int) -> np.ndarray:
    """Where layer `layer` has to be painted in: under everything nearer, and the hand
    and gun, with REACH to spare, and past the frame (where `labels` is -1)."""
    return grow((labels > layer) | gone) | (labels < 0)


def own(labels: np.ndarray, gone: np.ndarray, layer: int) -> np.ndarray:
    """The painting's own pixels that layer `layer` shows: its things and REACH round
    them, less what is painted in."""
    return grow(labels >= layer) & ~painted_in(labels, gone, layer)


def pad(a: np.ndarray, value=None) -> np.ndarray:
    """`a`, at SIZE, put in the middle of CANVAS: carried on to its edges, or `value`."""
    widths = ((EXTEND, EXTEND), (EXTEND, EXTEND)) + ((0, 0),) * (a.ndim - 2)
    if value is None:
        return np.pad(a, widths, mode="edge")
    return np.pad(a, widths, constant_values=value)


class World:
    """One painting, cut into layers: its picture, the hand and gun's place, its
    nearness, the cuts and which layer each pixel is in. Everything is at CANVAS's
    size, the painting in the middle of it; past its edges the layer is -1."""

    def __init__(self, key: str, cuts: list[float] | None = None):
        """With no `cuts`, they are chosen; make.py passes the ones paint.py painted for."""
        self.key = key
        self.name = NAMES[key]
        rgb = picture(self.name)
        gone = gone_mask(self.name)
        near = nearness(self.name, gone)
        self.cuts = choose_cuts(near, gone) if cuts is None else list(cuts)
        self.count = len(self.cuts) + 1
        labels = assign(rgb, near, self.cuts)
        rgb = without_sight(rgb, gun_mask(self.name), gone)
        # The layers' nearness: the middle of what each holds.
        self.nearness = [float(np.median(near[(labels == k) & ~gone])) for k in range(self.count)]
        self.rgb, self.gone, self.near = pad(rgb), pad(gone, False), pad(near)
        self.labels = pad(labels, -1)

    def band(self, near: np.ndarray) -> np.ndarray:
        return np.digitize(near, self.cuts)

    def cuts_path(self) -> Path:
        return self.cuts_path_for(self.key)

    @staticmethod
    def cuts_path_for(key: str) -> Path:
        return PLATES / f"{key}.json"

    def plate_path(self, layer: int) -> Path:
        return PLATES / f"{self.key}-{layer}.webp"

    def plate_depth_path(self, layer: int) -> Path:
        return PLATES / f"{self.key}-{layer}-near.png"
