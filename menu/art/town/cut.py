#!/usr/bin/env python3
"""Cuts out the parts of the painting of Willowbend that stand in front of people, as
masks: one for each entry of town_map.FRONT in each season's painting, the exact shape
of the thing (a tree's, the snow on a roof's).

    python3 art/town/cut.py [name ...]      (from the menu/ folder)
    python3 art/town/cut.py --season=winter only that season's (or several, with commas)
    python3 art/town/cut.py --check=DIR     also writes each cut over a plain colour, to look over

Needs torch, transformers and scipy, and Meta's SAM (facebook/sam-vit-large, 1.2 GB,
fetched the first time). The masks it writes to art/town/masks/<season>/ are kept, so make.py
runs without any of that. Run this again only after changing the painting or the cuts
below, then make.py; pi/dev/town_shot.gd stands people behind a thing to see the cut.

Each thing is cut in pieces. A piece is a box round it in the painting's pixels, points
clicked on it (plus) and on what is behind it (minus). SAM sees only the box, with a
margin, blown up: a small thing such as the well's rope then gets as fine an edge as a
house. The pieces of one thing are joined; `less` pieces are then taken out of it, for
what shows through it (the square between the well's posts, the cloth at the back of a
stall), and `keep` pieces put back, for what stands before that (the stall's baskets).
The seasons share the cuts below but where SEASON_CUTS has its own: the paintings are
the same village to the pixel, but a bare tree is not the shape of one in leaf.
"""
import sys
from pathlib import Path

import numpy as np
import torch
from PIL import Image, ImageDraw
from scipy import ndimage
from transformers import SamModel, SamProcessor

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import town_map as M  # noqa: E402

MASKS = HERE / "masks"
MARGIN = 24  # the painting's pixels shown to SAM round a piece's box
ISLAND = 300  # bits smaller than this many pixels, off on their own, are dropped
HOLE = 600  # and holes smaller than this are filled

# name -> {"more": [pieces], "less": [pieces], "keep": [pieces]}: the pieces of "more"
# joined, then those of "less" taken out, then those of "keep" put back. A piece is (box,
# plus points, minus points), and nothing of it is taken from outside its box; in "less"
# it may be an outline instead, a list of points.
CUTS = {
    "well": {
        "more": [
            ((766, 398, 896, 578), [(790, 470), (868, 470), (830, 432), (830, 525), (800, 555), (832, 492)],
             [(805, 462), (856, 462), (740, 480), (920, 480), (830, 592)]),
        ],
        # The square, seen between the posts over the far side of its wall.
        "less": [
            ((777, 442, 852, 473), [(803, 462), (857, 460)], [(832, 492), (790, 470), (868, 470), (830, 432)]),
        ],
    },
    "bakery": {
        "more": [
            ((326, 440, 730, 812), [(560, 580), (420, 640), (527, 490), (610, 670), (585, 730), (350, 680),
                                    (440, 770), (522, 772), (695, 715), (640, 745), (540, 450)],
             [(700, 520), (742, 650), (340, 520), (350, 806), (620, 806), (460, 470)]),
            # The bush on its trellis, the flowers in the stone planter and by the door,
            # and the planter at the corner with the bush over it.
            ((296, 632, 412, 772), [(350, 680), (330, 700), (380, 660), (340, 742), (362, 748)],
             [(280, 720), (300, 790), (420, 620), (318, 640)]),
            ((398, 704, 482, 770), [(430, 735), (460, 742), (415, 742)], [(440, 790), (440, 690)]),
            ((602, 708, 680, 772), [(640, 745), (620, 750), (660, 740)], [(640, 790), (640, 700)]),
            ((668, 628, 728, 750), [(695, 725), (695, 690), (692, 655)], [(740, 700), (700, 765), (735, 640)]),
        ],
    },
    "tree": {
        "more": [
            ((586, 782, 872, 1024), [(720, 850), (650, 880), (800, 880), (730, 960), (740, 1010)],
             [(600, 800), (880, 800), (900, 950), (580, 1000), (800, 1010), (840, 1005)]),
        ],
    },
    "blossom": {
        "more": [
            ((1280, 762, 1536, 1024), [(1420, 850), (1350, 900), (1500, 880), (1450, 980)],
             [(1290, 780), (1300, 1000), (1260, 900), (1354, 978), (1320, 966), (1385, 968), (1300, 962)]),
        ],
    },
    "arch": {
        "more": [
            ((286, 834, 470, 1000), [(310, 950), (360, 900), (400, 885), (443, 880), (443, 848), (310, 935), (440, 940)],
             [(380, 860), (420, 960), (300, 1010), (340, 1000)]),
        ],
    },
    "stalls": {
        "more": [
            ((1080, 402, 1332, 602), [(1200, 450), (1140, 555), (1240, 570), (1300, 545), (1100, 520), (1312, 425)],
             [(1200, 620), (1090, 420), (1320, 620)]),
            ((1330, 412, 1536, 608), [(1420, 470), (1400, 560), (1500, 570), (1370, 570), (1396, 428)],
             [(1420, 625), (1350, 420)]),
        ],
        # Under the first awning, where the grocer stands: the cloth at the back and the
        # shelf against it are behind her, the baskets and the posts before her.
        "less": [[(1130, 470), (1290, 470), (1290, 560), (1130, 560)]],
        "keep": [
            ((1084, 418, 1332, 498), [(1200, 450), (1140, 462), (1270, 450)], [(1200, 510), (1200, 410)]),
            ((1136, 530, 1202, 592), [(1168, 560)], []),
            ((1196, 546, 1254, 600), [(1224, 575)], []),
            ((1230, 496, 1290, 584), [(1262, 545), (1260, 515), (1262, 566), (1245, 570)], []),
            ((1272, 468, 1300, 600), [(1286, 540), (1286, 500), (1286, 484)], []),
        ],
    },
}




def _baskets(first=(), second=()) -> dict:
    """The stalls, with the first basket's keep taller (its produce is heaped higher in
    the other seasons than summer's), and more points on the produce of both."""
    keep = list(CUTS["stalls"]["keep"])
    keep[1] = ((1126, 505, 1200, 596), [(1150, 545), (1172, 545), (1160, 575)] + list(first), [])
    keep[2] = ((1196, 540, 1256, 600), [(1224, 575)] + list(second), [])
    return {**CUTS["stalls"], "keep": keep}


# The bridge's wall without the bits of path beside its top.
_ARCH = {**CUTS["arch"], "less": [[(270, 830), (400, 830), (300, 912), (270, 912)]]}

# season -> name -> its own cut, in place of the one above. "bare": a tree with no
# leaves, kept to its bark and the snow lying on it (bare()).
SEASON_CUTS: dict = {
    "spring": {"stalls": _baskets([(1160, 522)]), "arch": _ARCH},
    "autumn": {"stalls": _baskets(second=[(1212, 560), (1232, 560)]), "arch": _ARCH},
    "winter": {"stalls": _baskets([(1160, 525)]), "arch": _ARCH,
               "tree": {**CUTS["tree"], "bare": True}, "blossom": {**CUTS["blossom"], "bare": True}},
}


def cut(model, processor, painting: Image.Image, piece: tuple) -> np.ndarray:
    """One piece, as a mask the size of the painting."""
    box, plus, minus = piece
    x0, y0 = max(0, box[0] - MARGIN), max(0, box[1] - MARGIN)
    x1, y1 = min(painting.width, box[2] + MARGIN), min(painting.height, box[3] + MARGIN)
    k = 1024.0 / max(x1 - x0, y1 - y0)
    view = painting.crop((x0, y0, x1, y1)).resize((round((x1 - x0) * k), round((y1 - y0) * k)), Image.BICUBIC)

    def there(p):
        return [(p[0] - x0) * k, (p[1] - y0) * k]

    points = [[there(p) for p in list(plus) + list(minus)]]
    labels = [[1] * len(plus) + [0] * len(minus)]
    boxes = [[there(box[:2]) + there(box[2:])]]
    inputs = processor(view, input_points=points, input_labels=labels, input_boxes=boxes, return_tensors="pt")
    with torch.no_grad():
        out = model(**inputs, multimask_output=False)
    masks = processor.image_processor.post_process_masks(
        out.pred_masks, inputs["original_sizes"], inputs["reshaped_input_sizes"], binarize=False)
    soft = masks[0][0][0].numpy()
    small = Image.fromarray(soft.astype(np.float32)).resize((x1 - x0, y1 - y0), Image.BILINEAR)
    whole = np.zeros((painting.height, painting.width), bool)
    whole[y0:y1, x0:x1] = np.asarray(small) > 0.0
    inside = np.zeros_like(whole)
    inside[box[1]:box[3], box[0]:box[2]] = True
    return whole & inside


def outline(painting: Image.Image, points: list) -> np.ndarray:
    mask = Image.new("1", painting.size, 0)
    ImageDraw.Draw(mask).polygon([tuple(p) for p in points], fill=1)
    return np.asarray(mask)


def bare(painting: Image.Image, mask: np.ndarray) -> np.ndarray:
    """A bare tree's cut kept to its bark, the snow on it and its dark lines: the snow
    on its branches is white, and the snowfield seen between them blue. Bits with no bark
    in them (snow on the ground) are dropped."""
    hsv = np.asarray(painting.convert("HSV")).astype(np.float64)
    hue, sat, val = hsv[..., 0] * 360.0 / 255.0, hsv[..., 1] / 255.0, hsv[..., 2] / 255.0
    bark = (hue > 8) & (hue < 48) & (sat > 0.25) & (val > 0.12)
    kept = mask & (bark | ((sat < 0.14) & (val > 0.78)) | (val < 0.3))
    kept = ndimage.binary_closing(kept) & mask
    parts, count = ndimage.label(kept)
    if count:
        sizes = ndimage.sum(np.ones_like(parts), parts, range(1, count + 1))
        barks = ndimage.sum(bark, parts, range(1, count + 1))
        kept = np.isin(parts, np.nonzero((sizes >= 40) & (barks >= 5))[0] + 1)
    parts, count = ndimage.label(~kept)
    if count:
        sizes = ndimage.sum(np.ones_like(parts), parts, range(1, count + 1))
        kept |= np.isin(parts, np.nonzero(sizes < 12)[0] + 1)
    return kept


def tidy(mask: np.ndarray) -> np.ndarray:
    """Without small islands, or small holes."""
    for flip, least in ((False, ISLAND), (True, HOLE)):
        parts, count = ndimage.label(mask ^ flip)
        if count:
            sizes = ndimage.sum(np.ones_like(parts), parts, range(1, count + 1))
            small = np.nonzero(sizes < least)[0] + 1
            mask = mask ^ np.isin(parts, small)
    return mask


def main() -> None:
    only = [a for a in sys.argv[1:] if not a.startswith("--")]
    check = next((Path(a.split("=", 1)[1]) for a in sys.argv[1:] if a.startswith("--check=")), None)
    seasons = next((a.split("=", 1)[1].split(",") for a in sys.argv[1:] if a.startswith("--season=")), M.SEASONS)
    model = SamModel.from_pretrained("facebook/sam-vit-large").eval()
    processor = SamProcessor.from_pretrained("facebook/sam-vit-large")
    for season in seasons:
        painting = Image.open(M.painting(season)).convert("RGB")
        (MASKS / season).mkdir(parents=True, exist_ok=True)
        for name in CUTS:
            if not only or name in only:
                cut_one(model, processor, painting, season, name, check)


def cut_one(model, processor, painting: Image.Image, season: str, name: str, check) -> None:
    """One part in one season's painting, saved as its mask."""
    spec = SEASON_CUTS.get(season, {}).get(name, CUTS[name])
    mask = np.zeros((painting.height, painting.width), bool)
    for piece in spec["more"]:
        mask |= cut(model, processor, painting, piece)
    mask = tidy(mask)
    for piece in spec.get("less", []):
        mask &= ~(outline(painting, piece) if isinstance(piece, list) else cut(model, processor, painting, piece))
    for piece in spec.get("keep", []):
        mask |= cut(model, processor, painting, piece)
    if spec.get("bare"):
        mask = bare(painting, mask)
    Image.fromarray((mask * 255).astype(np.uint8)).convert("1").save(MASKS / season / f"{name}.png", optimize=True)
    ys, xs = np.nonzero(mask)
    print(f"cut {season} {name}: {xs.min()}..{xs.max()} x {ys.min()}..{ys.max()}")
    if check:
        check.mkdir(parents=True, exist_ok=True)
        pad = 16
        box = (max(0, xs.min() - pad), max(0, ys.min() - pad), min(painting.width, xs.max() + pad),
               min(painting.height, ys.max() + pad))
        rgb = np.asarray(painting).copy()
        rgb[~mask] = (rgb[~mask] * 0.25 + np.array([255, 0, 255]) * 0.75).astype(np.uint8)
        part = Image.fromarray(rgb).crop(box)
        zoom = max(1, min(6, 1500 // max(part.size)))
        part.resize((part.width * zoom, part.height * zoom), Image.NEAREST).save(check / f"{season}-{name}.png")


if __name__ == "__main__":
    main()
