"""Paints a hole in a picture from the picture's own pixels (PatchMatch image completion).

The hole is filled coarse to fine. At each size, every small square round a pixel near
the hole is matched to the most alike square wholly inside the part it may copy from
(Barnes et al.'s PatchMatch: start anywhere, take a neighbour's match if it is better,
try a few at random nearby), and each pixel of the hole becomes what the squares over
it say it should be (Wexler et al.'s completion). At full size each pixel of the hole
is copied from one pixel of the picture, so what is painted in is the painting's own
pixels in a new arrangement: its colours, its grain and its pixel size, with no smear.
"""
import numpy as np
from scipy import ndimage

PATCH = 3  # squares are 2 * PATCH + 1 pixels across
SMALLEST = 24  # the coarsest size's short side, in pixels
ROUNDS = (6, 4, 3, 3, 2, 2)  # times each size is improved, coarsest first
SEARCH = 2  # rounds of PatchMatch within each


def _window():
    r = np.arange(-PATCH, PATCH + 1)
    return [(int(dy), int(dx)) for dy in r for dx in r]


class _Level:
    """One size: the picture (padded by PATCH), what is hole, and where squares may be
    copied from."""

    def __init__(self, image: np.ndarray, hole: np.ndarray, source: np.ndarray):
        self.h, self.w = hole.shape
        self.image = np.pad(image, ((PATCH, PATCH), (PATCH, PATCH), (0, 0)), mode="edge")
        self.hole = hole
        whole = np.ones((2 * PATCH + 1, 2 * PATCH + 1), bool)
        valid = ndimage.binary_erosion(source, whole, border_value=0)
        self.valid = valid
        self.sources = np.argwhere(valid)
        # The squares that touch the hole: their middles.
        target = ndimage.binary_dilation(hole, whole)
        self.ty, self.tx = np.nonzero(target)
        self.index = np.full(hole.shape, -1)
        self.index[self.ty, self.tx] = np.arange(len(self.ty))

    def distance(self, sy: np.ndarray, sx: np.ndarray, which=slice(None)) -> np.ndarray:
        ty, tx = self.ty[which] + PATCH, self.tx[which] + PATCH
        sy, sx = sy + PATCH, sx + PATCH
        total = np.zeros(len(ty))
        for dy, dx in _window():
            diff = self.image[ty + dy, tx + dx] - self.image[sy + dy, sx + dx]
            total += (diff * diff).sum(-1)
        return total

    def random_sources(self, count: int, rng) -> np.ndarray:
        return self.sources[rng.integers(len(self.sources), size=count)]

    def ok(self, sy: np.ndarray, sx: np.ndarray) -> np.ndarray:
        inside = (sy >= 0) & (sx >= 0) & (sy < self.h) & (sx < self.w)
        good = np.zeros(len(sy), bool)
        good[inside] = self.valid[sy[inside], sx[inside]]
        return good

    def improve(self, nnf: np.ndarray, rng) -> tuple[np.ndarray, np.ndarray]:
        """PatchMatch: better matches for every square, from its neighbours' and at random."""
        best = self.distance(nnf[:, 0], nnf[:, 1])

        def consider(candidate):
            good = self.ok(candidate[:, 0], candidate[:, 1])
            if not good.any():
                return
            pick = np.nonzero(good)[0]
            d = self.distance(candidate[pick, 0], candidate[pick, 1], pick)
            better = d < best[pick]
            nnf[pick[better]] = candidate[pick[better]]
            best[pick[better]] = d[better]

        for _ in range(SEARCH):
            for step in (4, 2, 1):
                for oy, ox in ((0, step), (step, 0), (0, -step), (-step, 0)):
                    ny, nx = self.ty + oy, self.tx + ox
                    inside = (ny >= 0) & (nx >= 0) & (ny < self.h) & (nx < self.w)
                    q = np.full(len(self.ty), -1)
                    q[inside] = self.index[ny[inside], nx[inside]]
                    has = q >= 0
                    candidate = nnf.copy()
                    candidate[has] = nnf[q[has]] - (oy, ox)
                    candidate[~has] = -1
                    consider(candidate)
            radius = max(self.h, self.w)
            while radius >= 1:
                jitter = rng.integers(-radius, radius + 1, size=nnf.shape)
                consider(nnf + jitter)
                radius //= 2
        return nnf, best

    def vote(self, nnf: np.ndarray, best: np.ndarray, values: np.ndarray) -> np.ndarray:
        """What the squares over each pixel say it should be: `values` (padded like the
        picture) at the matched places, weighted by how well each square matched."""
        sigma = max(float(np.percentile(best, 75)), 1e-6)
        weight = np.exp(-best / (2.0 * sigma))
        size = self.h * self.w
        total = np.zeros((size, values.shape[-1]))
        weights = np.zeros(size)
        for dy, dx in _window():
            py, px = self.ty + dy, self.tx + dx
            inside = (py >= 0) & (px >= 0) & (py < self.h) & (px < self.w)
            flat = py[inside] * self.w + px[inside]
            got = values[nnf[inside, 0] + dy + PATCH, nnf[inside, 1] + dx + PATCH]
            w = weight[inside]
            weights += np.bincount(flat, w, size)
            for c in range(values.shape[-1]):
                total[:, c] += np.bincount(flat, w * got[:, c], size)
        out = total / np.maximum(weights, 1e-9)[:, None]
        return out.reshape(self.h, self.w, -1)


def _shrink(image, hole, source):
    h, w = hole.shape
    h2, w2 = h // 2, w // 2
    image = image[:2 * h2, :2 * w2].reshape(h2, 2, w2, 2, -1).mean(axis=(1, 3))
    hole = hole[:2 * h2, :2 * w2].reshape(h2, 2, w2, 2).any(axis=(1, 3))
    source = source[:2 * h2, :2 * w2].reshape(h2, 2, w2, 2).all(axis=(1, 3))
    return image, hole, source


def _smooth(image: np.ndarray, known: np.ndarray) -> np.ndarray:
    """The unknown pixels coloured from the known round them: a start for the coarsest."""
    out = image.copy()
    filled = known.copy()
    while not filled.all():
        grown = ndimage.binary_dilation(filled) & ~filled
        total = np.zeros_like(out)
        count = np.zeros(filled.shape)
        for oy, ox in ((0, 1), (1, 0), (0, -1), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            shifted = np.roll(np.roll(out * filled[..., None], oy, 0), ox, 1)
            have = np.roll(np.roll(filled, oy, 0), ox, 1)
            total += shifted
            count += have
        out[grown] = total[grown] / np.maximum(count[grown], 1)[:, None]
        filled |= grown
    return out


def complete(image: np.ndarray, hole: np.ndarray, source: np.ndarray, seed: int = 0) -> np.ndarray:
    """`image` (H x W x C) with `hole` painted in from squares wholly inside `source`."""
    rng = np.random.default_rng(seed)
    sizes = [(image, hole, source & ~hole)]
    whole = np.ones((2 * PATCH + 1, 2 * PATCH + 1), bool)
    while min(sizes[-1][1].shape) // 2 >= SMALLEST:
        smaller = _shrink(*sizes[-1])
        # A size with too few whole squares to copy from is too coarse to help.
        if ndimage.binary_erosion(smaller[2], whole, border_value=0).sum() < 50:
            break
        sizes.append(smaller)
    sizes.reverse()

    nnf = None
    previous = None  # the coarser size, once there is one
    current = None
    for depth, (picture, gap, allowed) in enumerate(sizes):
        level = _Level(picture, gap, allowed)
        if len(level.sources) == 0:
            raise ValueError("nothing to paint the hole from")
        if current is None:
            start = _smooth(picture, ~gap)
        else:
            # The coarser answer, grown to this size, where the hole is.
            up = np.repeat(np.repeat(current, 2, 0), 2, 1)
            up = np.pad(up, ((0, gap.shape[0] - up.shape[0]), (0, gap.shape[1] - up.shape[1]), (0, 0)), mode="edge")
            start = np.where(gap[..., None], up, picture)
        level.image[PATCH:-PATCH, PATCH:-PATCH] = start
        # Matches: grown from the coarser ones where there are any, else at random.
        fresh = level.random_sources(len(level.ty), rng)
        if nnf is not None:
            py, px = level.ty // 2, level.tx // 2
            inside = (py < previous.h) & (px < previous.w)
            q = np.full(len(level.ty), -1)
            q[inside] = previous.index[py[inside], px[inside]]
            has = q >= 0
            fresh[has] = nnf[q[has]] * 2 + np.stack([level.ty[has] % 2, level.tx[has] % 2], -1)
            bad = ~level.ok(fresh[:, 0], fresh[:, 1])
            fresh[bad] = level.random_sources(int(bad.sum()), rng)
        nnf = fresh
        rounds = ROUNDS[min(depth, len(ROUNDS) - 1)]
        for _ in range(rounds):
            nnf, best = level.improve(nnf, rng)
            voted = level.vote(nnf, best, level.image)
            inner = level.image[PATCH:-PATCH, PATCH:-PATCH]
            inner[gap] = voted[gap]
        current = level.image[PATCH:-PATCH, PATCH:-PATCH].copy()
        previous = level

    # At full size each pixel of the hole is copied whole from the middle of its own
    # square's match, so it stays a sharp pixel of the painting.
    level = previous
    nnf, best = level.improve(nnf, rng)
    hy, hx = np.nonzero(hole)
    k = level.index[hy, hx]
    out = image.copy()
    out[hy, hx] = image[nnf[k, 0], nnf[k, 1]]
    return out
