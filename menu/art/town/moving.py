#!/usr/bin/env python3
"""Makes the parts of the painting of Willowbend that move: its water, and the mill's
wheel, in each season's painting.

    python3 art/town/moving.py                 (from the menu/ folder; numpy, scipy, Pillow)
    python3 art/town/moving.py --season=winter only that season's (or several, with commas)
    python3 art/town/moving.py --check=DIR     also writes pictures to look over into DIR

It writes, to pi/launcher/town/<season>/:
    water.webp   the water's frames, side by side: the painting's own water with its
                 ripples carried along the river, clear wherever there is none
    wheel.webp   the wheel's, turned a little more each frame; none in winter, when
                 it is painted with snow on it and stands still
    moving.json  where each goes on the painting, how its frames are laid out, how
                 fast they play, and the rectangles of a frame worth drawing

The saver (pi/launcher/town.gd) draws the frame of the moment over the painting, the
wheel first: the water that falls from its hub is in front of it.

The water. What is water is told by its colour, inside an outline drawn loosely round
the river. Each pixel is given a way to flow and how far, from lines drawn down the
river (FLOWS). A frame takes each pixel's ripples from a little way upstream; two
copies half a turn apart are faded through each other, so the one that jumps back to
start again is never the one on show. Only the ripples move: the water's own light and
shade, blurred, stays where it was painted.

The wheel. Its face is drawn again each frame, turned: the rim with its joints and the
ten spokes, in the wood's colours as they were painted at each place, so the light
stays where it was while the wood turns under it. The boards on its near side only
ever go straight up, so they are one painted board, moved. The hub, the far rim and
everything round the wheel are the painting's.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import town_map as M  # noqa: E402

MENU = HERE.parent.parent
MASKS = HERE / "masks"
OUT = MENU / "pi" / "launcher" / "town"
QUALITY = 92  # WebP's, as the painting's

# ---------------------------------------------------------------------- the water

WATER_FRAMES = 8
WATER_FPS = 7.5  # a frame every four of the saver's own
# Where the river is, loosely: what is blue inside these is water.
RIVER = [
    [(0, 170), (120, 190), (260, 300), (420, 320), (470, 250), (524, 250), (535, 340), (560, 352), (500, 380),
     (480, 470), (440, 480), (330, 600), (340, 640), (230, 700), (215, 880), (150, 900), (0, 900)],
    [(325, 940), (480, 930), (540, 1024), (320, 1024)],
]
# Petals and lily flowers float on it, and stay as painted: what is pink inside these.
FLOATS = [(330, 370, 480, 490), (280, 560, 356, 616)]
# In winter, ice lies along the banks: paler than the water, and as white as foam at
# its edge. Then water is only the darker blue, and foam only where the water falls or
# runs fast, inside these.
ICY = {"winter"}
FOAM = [(478, 260, 530, 362), (0, 380, 60, 480), (60, 600, 160, 700), (60, 760, 160, 830)]
# The way it flows: points down a stream, how far its ripples are carried in a turn (in
# the painting's pixels), and how many turns a loop. Each pixel takes after the lines
# near it.
FLOWS = [
    ([(0, 215), (40, 222), (85, 240)], 20, 1),
    ([(15, 390), (25, 440), (30, 500), (45, 550), (80, 590)], 26, 1),
    ([(495, 348), (450, 352), (400, 370), (360, 420), (330, 480), (310, 540), (280, 585), (230, 580), (150, 575)], 10, 1),
    ([(200, 400), (300, 440)], 8, 1),
    ([(90, 590), (130, 630), (160, 680), (150, 730), (130, 790), (115, 840), (140, 870)], 30, 1),
    ([(350, 975), (420, 990), (480, 1015), (520, 1024)], 22, 1),
    ([(514, 268), (506, 290), (498, 318), (492, 344)], 30, 3),  # the fall from the wheel's hub
]
SHADE = 5.0  # the blur that tells the water's shade from its ripples
SWIRL = 28.0  # how far apart, in pixels, the water is at different points of its turn


def outline_mask(size: tuple, outlines: list) -> np.ndarray:
    mask = Image.new("1", size, 0)
    for points in outlines:
        ImageDraw.Draw(mask).polygon(points, fill=1)
    return np.array(mask, dtype=bool)


def hsv_of(image: Image.Image) -> tuple:
    hsv = np.asarray(image.convert("HSV")).astype(np.float64)
    return hsv[..., 0] * 360.0 / 255.0, hsv[..., 1] / 255.0, hsv[..., 2] / 255.0


def without_small(mask: np.ndarray, least: int) -> np.ndarray:
    parts, count = ndimage.label(mask)
    if not count:
        return mask
    sizes = ndimage.sum(np.ones_like(parts), parts, range(1, count + 1))
    return np.isin(parts, np.nonzero(sizes >= least)[0] + 1)


def water_mask(painting: Image.Image, season: str) -> np.ndarray:
    rgb = np.asarray(painting).astype(np.float64)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    hue, sat, val = hsv_of(painting)
    blue = (hue > 165) & (hue < 222) & (sat > 0.28) & (val > 0.18) & (b > r + 18)
    light = (val > 0.70) & (sat < 0.40) & (b >= r - 10)
    if season in ICY:
        blue &= (val < 0.62) & (sat > 0.5)
        foam = np.zeros_like(light)
        for x0, y0, x1, y1 in FOAM:
            foam[y0:y1, x0:x1] = True
        light &= foam
    river = outline_mask(painting.size, RIVER)
    for name in ("bakery", "arch"):  # their roof and their shade are blue too
        front = np.asarray(Image.open(MASKS / season / f"{name}.png").convert("L")) > 127
        river &= ~ndimage.binary_dilation(front, iterations=3)
    water = blue & river
    for _ in range(6):  # foam and glints: light pixels that touch water
        water |= ndimage.binary_dilation(water) & light & river
    floats = np.zeros_like(water)
    for x0, y0, x1, y1 in FLOATS:
        floats[y0:y1, x0:x1] = True
    floats &= (r > b + 25) & (r > 150) & (g < r - 20)
    floats = ndimage.binary_dilation(floats, iterations=3)
    water &= ~floats
    water = without_small(water, 150)
    water |= ~without_small(~water, 40) & ~floats  # dark ripples and single pixels inside it
    # A pixel in from its edge: the last one is the bank's colour and the water's, mixed.
    return ndimage.binary_erosion(water)


def flow_field(shape: tuple) -> tuple:
    """For each pixel: the way the water goes (x, y), how far it is carried in a turn,
    and how many turns a loop."""
    h, w = shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    vx = np.zeros(shape)
    vy = np.zeros(shape)
    far = np.zeros(shape)
    total = np.zeros(shape)
    nearest = np.full(shape, np.inf)
    turns = np.ones(shape)
    for points, carry, count in FLOWS:
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            sx, sy = x1 - x0, y1 - y0
            length = math.hypot(sx, sy)
            along = np.clip(((xx - x0) * sx + (yy - y0) * sy) / (length * length), 0.0, 1.0)
            gap = np.hypot(xx - (x0 + along * sx), yy - (y0 + along * sy))
            weight = 1.0 / (gap * gap + 100.0) ** 1.5
            vx += weight * sx / length
            vy += weight * sy / length
            far += weight * carry
            total += weight
            turns = np.where(gap < nearest, float(count), turns)
            nearest = np.minimum(nearest, gap)
    size = np.hypot(vx, vy) + 1e-9
    return vx / size, vy / size, far / total, turns


def water_frames(painting: Image.Image, season: str) -> tuple:
    """The frames as RGBA arrays the size of the water's box, and that box."""
    rgb = np.asarray(painting).astype(np.float64)
    water = water_mask(painting, season)
    h, w = water.shape
    ys, xs = np.nonzero(water)
    box = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
    part = (slice(box[1], box[3]), slice(box[0], box[2]))

    # The water alone: whatever is not water is painted over from the nearest water, so
    # a ripple carried from under a bank or a lily is still a ripple.
    index = ndimage.distance_transform_edt(~water, return_distances=False, return_indices=True)
    plate = rgb[index[0], index[1]]
    shade = np.stack([ndimage.gaussian_filter(plate[..., c], SHADE) for c in range(3)], -1)
    ripples = plate - shade

    vx, vy, far, turns = (field[part] for field in flow_field(water.shape))
    rng = np.random.default_rng(3)
    swirl = ndimage.gaussian_filter(rng.random((h, w)), SWIRL)
    swirl = ((swirl - swirl.min()) / (swirl.max() - swirl.min()))[part]
    yy, xx = np.mgrid[box[1]:box[3], box[0]:box[2]].astype(np.float64)

    frames = []
    alpha = (water[part] * 255).astype(np.uint8)
    for f in range(WATER_FRAMES):
        t = f / (2.0 * WATER_FRAMES)
        mixed = np.zeros_like(shade[part])
        power = np.zeros(mixed.shape[:2])
        for half in (0.0, 0.5):
            turn = (t * turns + swirl + half) % 1.0
            show = 1.0 - np.abs(2.0 * turn - 1.0)
            from_x = np.clip(np.rint(xx - (turn - 0.5) * far * vx).astype(int), 0, w - 1)
            from_y = np.clip(np.rint(yy - (turn - 0.5) * far * vy).astype(int), 0, h - 1)
            mixed += show[..., None] * ripples[from_y, from_x]
            power += show * show
        # Two sets of ripples half shown are fainter than one: divided back to full strength.
        colour = np.clip(shade[part] + mixed / np.sqrt(power)[..., None], 0, 255).astype(np.uint8)
        frames.append(np.dstack([colour, alpha]))
    return frames, box, water


def rectangles(mask: np.ndarray, box: tuple, most: int = 12) -> list:
    """A few rectangles that cover the mask (in the painting's pixels) without much
    else: it is cut at the row or column that saves the most, over and over."""
    def bounds(m, x0, y0):
        ys, xs = np.nonzero(m)
        return [x0 + int(xs.min()), y0 + int(ys.min()), int(xs.max() - xs.min()) + 1, int(ys.max() - ys.min()) + 1]

    rects = [bounds(mask, box[0], box[1])]
    while len(rects) < most:
        best = None
        for i, (x, y, w, h) in enumerate(rects):
            m = mask[y - box[1]:y - box[1] + h, x - box[0]:x - box[0] + w]
            for axis, length in ((0, h), (1, w)):
                for cut in range(8, length - 8, 4):
                    a = m[:cut] if axis == 0 else m[:, :cut]
                    b = m[cut:] if axis == 0 else m[:, cut:]
                    if not a.any() or not b.any():
                        continue
                    ra = bounds(a, x, y)
                    rb = bounds(b, x + (cut if axis == 1 else 0), y + (cut if axis == 0 else 0))
                    saved = w * h - ra[2] * ra[3] - rb[2] * rb[3]
                    if best is None or saved > best[0]:
                        best = (saved, i, ra, rb)
        if best is None or best[0] < 2000:
            break
        _, i, ra, rb = best
        rects[i:i + 1] = [ra, rb]
    return rects


# ---------------------------------------------------------------------- the wheel

WHEEL_BOX = (480, 162, 640, 362)  # what the wheel's frames cover, in the painting's pixels
FACE = (530.7, 264.0)  # the middle of the wheel's face
REACH = (41.7, 86.0)  # how far its rim reaches from there, across and up
HUB = (525.0, 267.0)  # the hub stands out toward us, so the spokes meet a little off the middle
RIM = 0.76  # where the rim's face begins, of the way out
HUB_REACH = 0.30  # and where a spoke leaves the hub
SPOKES = 10
SPOKE_AT = 6.0  # where one of them is as painted, in degrees round from the right, clockwise
SPOKE_WIDE = 6.4  # a spoke's width, in the painting's pixels
JOINTS = 20  # joints in the rim
JOINT_AT = 2.0
DEEP = 9  # how far the rim's edge shows to the right of its face: the boards start there
BOARD = (582, 230, 620, 249)  # the painted board all of them are made from
BOARDS = 15
BOARD_AT = -17.3  # where on the wheel that board is, in degrees round from the right
BOARD_SEEN = 78.0  # boards farther round than this are behind the wheel's top or foot
WHEEL_STEP = 3.0  # degrees a frame
WHEEL_FPS = 10
CELL = 2  # the wheel's face is drawn in squares this big, as the painting's pixels are


def face_coords(xx: np.ndarray, yy: np.ndarray) -> tuple:
    """For points of the painting: how far out from the hub toward the rim (1 at its
    outer edge), and the angle round the face, in degrees from the right, clockwise."""
    ux, uy = xx - HUB[0], yy - HUB[1]
    ox, oy = (HUB[0] - FACE[0]) / REACH[0], (HUB[1] - FACE[1]) / REACH[1]
    dx, dy = ux / REACH[0], uy / REACH[1]
    a = dx * dx + dy * dy + 1e-12
    b = 2.0 * (ox * dx + oy * dy)
    c = ox * ox + oy * oy - 1.0
    s = (-b + np.sqrt(b * b - 4.0 * a * c)) / (2.0 * a)
    return 1.0 / s, np.degrees(np.arctan2(oy + s * dy, ox + s * dx))


def spread(colours: np.ndarray, known: np.ndarray, blur: float) -> np.ndarray:
    """The colours of the known pixels, blurred, and carried on over the rest."""
    weight = ndimage.gaussian_filter(known.astype(np.float64), blur)
    out = np.stack([ndimage.gaussian_filter(colours[..., c] * known, blur) for c in range(3)], -1)
    out /= np.maximum(weight, 1e-6)[..., None]
    thin = weight < 0.05
    if thin.any() and (~thin).any():
        index = ndimage.distance_transform_edt(thin, return_distances=False, return_indices=True)
        out = out[index[0], index[1]]
    return out


def wheel_frames(painting: Image.Image, water: np.ndarray) -> tuple:
    x0, y0, x1, y1 = WHEEL_BOX
    w, h = x1 - x0, y1 - y0
    crop = painting.crop(WHEEL_BOX)
    rgb = np.asarray(crop).astype(np.float64)
    hue, sat, val = hsv_of(crop)
    wood = (hue > 12) & (hue < 52) & (sat > 0.38) & (val > 0.34)
    green = (hue > 60) & (hue < 150) & (sat > 0.35) & (val > 0.45)  # grass before the wheel
    wet = water[y0:y1, x0:x1]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    xx += x0 + 0.5
    yy += y0 + 0.5
    out_, _ = face_coords(xx, yy)
    face = out_ <= 1.0
    hole = out_ < RIM

    # What is seen through the wheel, with no spokes: the dark between them, carried
    # over where the spokes, the hub and the falling water were.
    dark = hole & ~wood & ~wet & ~green & (val < 0.45)
    dark = ndimage.binary_erosion(dark)
    index = ndimage.distance_transform_edt(~dark, return_distances=False, return_indices=True)
    behind = rgb[index[0], index[1]]
    behind = np.stack([ndimage.gaussian_filter(behind[..., c], 1.2) for c in range(3)], -1)

    # The wood's colour at each place, without its grain: the rim's and the spokes' apart.
    rim_wood = wood & face & ~hole & ~wet
    spoke_wood = wood & hole & (out_ > HUB_REACH + 0.06) & ~wet
    rim_colour = spread(rgb, rim_wood, 8.0)
    spoke_colour = spread(rgb, spoke_wood, 8.0)

    # The hub, as painted: the wood round the middle, and its outline.
    hub = wood & (out_ < HUB_REACH + 0.04)
    hub = ndimage.binary_dilation(ndimage.binary_closing(hub, iterations=2), iterations=1) & (out_ < HUB_REACH + 0.08)

    # The boards: all the painted ones taken out, and one kept to put back as many.
    bx0, by0, bx1, by1 = (BOARD[0] - x0, BOARD[1] - y0, BOARD[2] - x0, BOARD[3] - y0)
    board = rgb[by0:by1, bx0:bx1].copy()
    board_wood = ndimage.binary_dilation(wood[by0:by1, bx0:bx1], iterations=1)
    angle_y = np.clip((yy - FACE[1]) / REACH[1], -1.0, 1.0)
    edge = FACE[0] + REACH[0] * np.sqrt(1.0 - angle_y * angle_y) + DEEP  # the rim's edge at each row
    beside = np.abs(yy - FACE[1]) < REACH[1] * math.sin(math.radians(BOARD_SEEN))
    lane = (xx >= edge - 1.0) & (xx <= edge + (BOARD[2] - BOARD[0]) - 2.0) & ~face & beside
    gaps = lane & ~ndimage.binary_dilation(wood, iterations=1) & (val < 0.5)
    index = ndimage.distance_transform_edt(~gaps, return_distances=False, return_indices=True)
    no_boards = rgb.copy()
    fill = rgb[index[0], index[1]]
    fill = np.stack([ndimage.gaussian_filter(fill[..., c], 1.0) for c in range(3)], -1)
    no_boards[lane] = fill[lane]
    board_light = spread(rgb, wood & lane, 7.0).mean(axis=-1)
    board_light /= max(1.0, float(board_light[by0:by1, bx0:bx1].mean()))

    # The face in squares.
    cw, ch = w // CELL, h // CELL
    cy, cx = np.mgrid[0:ch, 0:cw].astype(np.float64)
    cx = x0 + (cx + 0.5) * CELL
    cy = y0 + (cy + 0.5) * CELL
    c_out, c_round = face_coords(cx, cy)

    def small(a):
        return a[CELL // 2::CELL, CELL // 2::CELL][:ch, :cw]

    c_rim, c_spoke, c_behind = small(rim_colour), small(spoke_colour), small(behind)
    rng = np.random.default_rng(11)
    grain = 1.0 + 0.045 * (rng.random((36, 48)) - 0.5) * 2.0  # by place on the wheel, so it turns with it
    moving = face | lane
    moving = ndimage.binary_dilation(moving, iterations=2)
    frames = []
    # A loop ends when the spokes and the boards are both back where they began.
    count = int(round(math.lcm(360 // SPOKES, 360 // BOARDS) / WHEEL_STEP))
    for f in range(count):
        turn = -f * WHEEL_STEP  # the near side goes up: anticlockwise as we see it
        picture = no_boards.copy()

        # The boards, each the painted one moved to its place and lit as that place is.
        angles = [(BOARD_AT + turn + k * 360.0 / BOARDS + 180.0) % 360.0 - 180.0 for k in range(BOARDS)]
        for angle in sorted(angles, key=abs, reverse=True):  # the middle ones are nearest us
            if abs(angle) > BOARD_SEEN:
                continue
            rad = math.radians(angle)
            px = int(round(FACE[0] + REACH[0] * math.cos(rad) + DEEP - x0))
            py = int(round(FACE[1] + REACH[1] * math.sin(rad) - (by1 - by0) / 2.0 - y0))
            top, left = max(0, py), max(0, px)
            bottom, right = min(h, py + by1 - by0), min(w, px + bx1 - bx0)
            if bottom <= top or right <= left:
                continue
            here = (slice(top, bottom), slice(left, right))
            there = (slice(top - py, bottom - py), slice(left - px, right - px))
            put = board_wood[there] & lane[here]
            lit = np.clip(board[there] * board_light[here][..., None], 0, 255)
            picture[here] = np.where(put[..., None], lit, picture[here])

        # The face: rim and spokes as squares of wood, then their edges. A spoke is as
        # wide on the picture whichever way it points, as the painted ones are.
        local = (c_round - turn) % 360.0
        spokes = np.zeros(c_out.shape, bool)
        for k in range(SPOKES):
            rad = math.radians(SPOKE_AT + turn + k * 360.0 / SPOKES)
            vx = FACE[0] - HUB[0] + REACH[0] * math.cos(rad)
            vy = FACE[1] - HUB[1] + REACH[1] * math.sin(rad)
            ax, ay = HUB[0] + HUB_REACH * vx, HUB[1] + HUB_REACH * vy
            sx, sy = (RIM + 0.03 - HUB_REACH) * vx, (RIM + 0.03 - HUB_REACH) * vy
            along = np.clip(((cx - ax) * sx + (cy - ay) * sy) / (sx * sx + sy * sy), 0.0, 1.0)
            spokes |= np.hypot(cx - (ax + along * sx), cy - (ay + along * sy)) < SPOKE_WIDE / 2.0
        rim = (c_out >= RIM) & (c_out <= 1.0)
        spokes &= ~rim
        joint_at = (local - JOINT_AT) % (360.0 / JOINTS)
        # how far round from the last joint, in the painting's pixels
        past = np.radians(joint_at) * c_out * np.hypot(REACH[0] * np.sin(np.radians(c_round)),
                                                       REACH[1] * np.cos(np.radians(c_round)))
        joint = rim & (past < CELL)
        solid = spokes | rim
        g = grain[(c_out * 35.0).astype(int) % 36, (local / 360.0 * 48.0).astype(int) % 48]
        colour = np.where(rim[..., None], c_rim, c_spoke) * g[..., None]
        # Lit from above: a square of wood under open air is brighter, one over it darker.
        above = np.roll(solid, 1, axis=0)
        below = np.roll(solid, -1, axis=0)
        colour = np.where((solid & ~above)[..., None], colour * 1.18 + 12.0, colour)
        colour = np.where((solid & ~below)[..., None], colour * 0.78, colour)
        # Each piece of the rim catches the light along its edge past the joint.
        colour = np.where((rim & (past >= CELL) & (past < 2 * CELL))[..., None], colour * 1.12 + 8.0, colour)
        cells = np.where(solid[..., None], colour, c_behind)
        # A dark line round the wood, as the painting has: the squares next to it.
        near = ndimage.binary_dilation(solid, structure=np.ones((3, 3), bool)) & ~solid
        cells = np.where(near[..., None], c_behind * 0.4, cells)
        cells = np.where(joint[..., None], colour * 0.36, cells)
        big = np.repeat(np.repeat(cells, CELL, axis=0), CELL, axis=1)
        picture[face] = np.clip(big, 0, 255)[face]

        picture[hub] = rgb[hub]
        keep = green & ~ndimage.binary_erosion(face, iterations=3)  # the grass in front of its foot
        picture[keep] = rgb[keep]
        alpha = (moving * 255).astype(np.uint8)
        frames.append(np.dstack([np.clip(picture, 0, 255).astype(np.uint8), alpha]))
    return frames, WHEEL_BOX, moving


# ---------------------------------------------------------------------- writing

def save(frames: list, name: str, across: int, folder: Path) -> int:
    """The frames in one picture, `across` to a row. Returns the file's size."""
    h, w = frames[0].shape[:2]
    down = -(-len(frames) // across)
    sheet = np.zeros((down * h, across * w, 4), np.uint8)
    for i, frame in enumerate(frames):
        sheet[(i // across) * h:(i // across + 1) * h, (i % across) * w:(i % across + 1) * w] = frame
    path = folder / f"{name}.webp"
    # exact: the colours of clear pixels are kept, so an edge blends to water and not to black
    Image.fromarray(sheet).save(path, quality=QUALITY, method=6, exact=True)
    return path.stat().st_size


def main() -> None:
    check = next((Path(a.split("=", 1)[1]) for a in sys.argv[1:] if a.startswith("--check=")), None)
    seasons = next((a.split("=", 1)[1].split(",") for a in sys.argv[1:] if a.startswith("--season=")), M.SEASONS)
    for season in seasons:
        make(season, check)


def make(season: str, check) -> None:
    painting = Image.open(M.painting(season)).convert("RGB")
    folder = OUT / season
    folder.mkdir(parents=True, exist_ok=True)

    water, water_box, wet = water_frames(painting, season)
    data = {}
    moving = {}
    # Drawn in this order. "at" and "size" are a frame's place on the painting,
    # "across" how many frames are in a row of the picture, and "parts" the
    # rectangles of a frame (x, y, width, height on the painting) to draw.
    if season != "winter":
        wheel, wheel_box, turning = wheel_frames(painting, wet)
        data["wheel"] = {"at": list(wheel_box[:2]), "size": [wheel_box[2] - wheel_box[0], wheel_box[3] - wheel_box[1]],
                         "frames": len(wheel), "across": 6, "fps": WHEEL_FPS,
                         "parts": rectangles(turning, wheel_box, 1)}
        moving["wheel"] = (wheel, wheel_box)
    data["water"] = {"at": list(water_box[:2]), "size": [water_box[2] - water_box[0], water_box[3] - water_box[1]],
                     "frames": len(water), "across": 4, "fps": WATER_FPS,
                     "parts": rectangles(wet[water_box[1]:water_box[3], water_box[0]:water_box[2]], water_box)}
    moving["water"] = (water, water_box)
    for name, (frames, _) in moving.items():
        size = save(frames, name, data[name]["across"], folder)
        part = data[name]
        covered = sum(r[2] * r[3] for r in part["parts"])
        print(f"{season} {name}: {part['frames']} frames of {part['size'][0]} x {part['size'][1]}, {size // 1024} KB, "
              f"{len(part['parts'])} rectangles of {covered} pixels")
    (folder / "moving.json").write_text(json.dumps(data, separators=(",", ":")) + "\n")

    if check:
        check.mkdir(parents=True, exist_ok=True)
        base = np.asarray(painting).copy()
        for f in range(max(len(frames) for frames, _ in moving.values())):
            full = base.copy()
            for frames, box in moving.values():
                frame = frames[f % len(frames)]
                region = full[box[1]:box[3], box[0]:box[2]]
                shown = frame[..., 3] > 127
                region[shown] = frame[..., :3][shown]
            Image.fromarray(full).crop((0, 150, 660, 1024)).save(check / f"{season}-moving-{f:02d}.png")
        print(f"wrote {check}/{season}-moving-*.png")

if __name__ == "__main__":
    main()
