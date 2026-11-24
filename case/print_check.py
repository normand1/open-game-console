# /// script
# requires-python = ">=3.10"
# dependencies = ["trimesh", "shapely", "numpy", "networkx", "rtree", "scipy"]
# ///
"""
What the slicer does not warn about, checked layer by layer on print-orientation STLs:

    uv run print_check.py ribcage/stl/*.stl

Both of the Fossil Rib Cage's failed prints sliced with no warning.  Each would have
been caught here:

1. A part must start on the bed as one piece.  The rib cage's first shell started as
   seven, some 2 mm wide, with the first bridges laid across them.
2. Nothing may lean for long while it stands alone.  The first cage's ribs were legs
   37 mm tall and 22 mm out of plumb before they met.  A leg that leans sinks when the
   nozzle presses on its top, so the next layer lands on something that has moved.

The STL is cut every 0.2 mm and each separate piece of a layer is followed upward until
it joins another piece or splits.  For each such run:

    foot    its size where the run starts (narrow x long, mm) and its thinnest area
    tall    how long it stays separate
    lean    how far its middle moves sideways over that height
    slope   the steepest it leans from upright over any 2 mm of height
    gives   how far its top moves per newton pushed sideways (mm/N)
    sinks   how far its top sinks per newton pressed straight down (mm/N): nothing for
            an upright piece, a lot for one that leans the thin way

`gives` and `sinks` are beam bending with the start of the run held fixed and
E = 3000 MPa.  They are for comparing parts, not for predicting a print.  Measured the
same way:

    printed      Arcade Wedge shell, grille bars   gives 0.47   sinks 0.03   slope 31
    failed       rib cage's first cage, rib legs   gives 0.17   sinks 0.09   slope 50

Lines marked LOOK are a second piece on the bed under 100 mm2, a piece that starts in
mid-air, or a piece that sinks more than 0.04, a line drawn between those two parts and
no better founded than that.
"""
import sys
import warnings
from math import atan, degrees

import numpy as np
import trimesh
from shapely.affinity import affine_transform
from shapely.geometry.polygon import orient

warnings.filterwarnings("ignore")
H, E = 0.2, 3000.0           # layer height (mm), stiffness of the plastic (MPa)
MIN_TALL = 5.0               # runs shorter than this are not listed
SINK_LIMIT = 0.04


def layer(mesh, z):
    sec = mesh.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    if sec is None:
        return []
    planar, t = (sec.to_2D if hasattr(sec, "to_2D") else sec.to_planar)()
    polys = [affine_transform(p, [t[0, 0], t[0, 1], t[1, 0], t[1, 1], t[0, 3], t[1, 3]]) for p in planar.polygons_full]
    return [p for p in polys if p.area > 0.05]


def moments(p):
    """(Ixx, Iyy, Ixy) of a polygon about its own middle."""
    c = p.centroid
    ixx = iyy = ixy = 0.0
    p = orient(p)
    for ring in [p.exterior, *p.interiors]:
        xy = np.asarray(ring.coords) - [c.x, c.y]
        x0, y0, x1, y1 = xy[:-1, 0], xy[:-1, 1], xy[1:, 0], xy[1:, 1]
        a = x0 * y1 - x1 * y0
        ixx += ((y0 * y0 + y0 * y1 + y1 * y1) * a).sum() / 12
        iyy += ((x0 * x0 + x0 * x1 + x1 * x1) * a).sum() / 12
        ixy += ((x0 * y1 + 2 * x0 * y0 + 2 * x1 * y1 + x1 * y0) * a).sum() / 24
    return ixx, iyy, ixy


def gives(polys):
    """Top's sideways movement per newton, bending the weak way."""
    top, out = len(polys) * H, 0.0
    for i, p in enumerate(polys):
        ixx, iyy, ixy = moments(p)
        weak = (ixx + iyy) / 2 - (((ixx - iyy) / 2) ** 2 + ixy ** 2) ** 0.5
        out += (top - (i + 0.5) * H) ** 2 * H / (E * max(weak, 1e-6))
    return out


def sinks(polys):
    """Top's sag per newton pressed straight down on it."""
    top, out = polys[-1].centroid, 0.0
    for p in polys:
        dx, dy = top.x - p.centroid.x, top.y - p.centroid.y
        d2 = dx * dx + dy * dy
        if d2 < 1e-12:
            continue
        ixx, iyy, ixy = moments(p)
        across = (iyy * dx * dx + 2 * ixy * dx * dy + ixx * dy * dy) / d2
        out += d2 * H / (E * max(across, 1e-6))
    return out


def slope(polys, span=10):
    best = 0.0
    for i in range(len(polys) - span):
        best = max(best, polys[i].centroid.distance(polys[i + span].centroid) / (span * H))
    return degrees(atan(best))


def foot(p):
    xs, ys = p.minimum_rotated_rectangle.exterior.coords.xy
    a = ((xs[1] - xs[0]) ** 2 + (ys[1] - ys[0]) ** 2) ** 0.5
    b = ((xs[2] - xs[1]) ** 2 + (ys[2] - ys[1]) ** 2) ** 0.5
    return f"{min(a, b):4.1f} x {max(a, b):5.1f} mm"


def runs_of(layers):
    """Chains of pieces, one per layer, that neither split nor join: dict(k0, why, polys)."""
    runs, ids_below = [], []
    for k, polys in enumerate(layers):
        ids = []
        below = layers[k - 1] if k else []
        parents = [[i for i, q in enumerate(below) if q.intersects(p) and q.intersection(p).area > 0.01] for p in polys]
        children = [sum(i in ps for ps in parents) for i in range(len(below))]
        for p, ps in zip(polys, parents):
            if len(ps) == 1 and children[ps[0]] == 1:
                runs[ids_below[ps[0]]]["polys"].append(p)
                ids.append(ids_below[ps[0]])
            else:
                why = "bed" if k == 0 else "air" if not ps else "join" if len(ps) > 1 else "split"
                runs.append(dict(k0=k, why=why, polys=[p]))
                ids.append(len(runs) - 1)
        ids_below = ids
    return runs


def check(path):
    mesh = trimesh.load(path)
    layers = [layer(mesh, (k + 0.5) * H) for k in range(int(round(mesh.bounds[1][2] / H)))]
    runs = runs_of(layers)
    looks = 0

    on_bed = sorted((r for r in runs if r["why"] == "bed"), key=lambda r: -r["polys"][0].area)
    print(f"== {path}: {len(layers)} layers, starts on the bed as {len(on_bed)} piece(s)")
    for r in on_bed[1:]:
        p = r["polys"][0]
        mark = "LOOK" if p.area < 100 else "    "
        looks += p.area < 100
        print(f"   {mark} on the bed apart from the largest: {foot(p)}, {p.area:6.1f} mm2, {len(r['polys']) * H:5.1f} mm before it joins or splits")
    for r in runs:
        if r["why"] == "air":
            p = r["polys"][0]
            looks += 1
            print(f"   LOOK starts in mid-air at z {r['k0'] * H:5.1f}: {foot(p)}, {p.area:6.1f} mm2")

    rows = {}
    for r in runs:
        polys, k0 = r["polys"], r["k0"]
        tall = len(polys) * H
        alone = all(len(layers[k0 + i]) > 1 for i in range(len(polys)))
        if r["why"] == "join" or not alone or tall < MIN_TALL:
            continue
        g, s = gives(polys), sinks(polys)
        if g < 0.02 and s < 0.005:
            continue
        lean = polys[0].centroid.distance(polys[-1].centroid)
        key = (foot(polys[0]), round(tall), round(lean), round(k0 * H))
        best = rows.get(key)
        row = (s, g, tall, lean, slope(polys), min(p.area for p in polys), k0 * H, foot(polys[0]))
        rows[key] = (max(best[0], row) if best else row, (best[1] if best else 0) + 1)
    for (s, g, tall, lean, sl, thin, z0, ft), count in sorted(rows.values(), key=lambda v: (-v[0][0], -v[0][1])):
        mark = "LOOK" if s > SINK_LIMIT else "    "
        looks += s > SINK_LIMIT
        print(f"   {mark} {count:2d} x foot {ft} ({thin:5.1f} mm2 thinnest) from z {z0:5.1f}: {tall:5.1f} mm tall, "
              f"leans {lean:4.1f} mm, slope {sl:2.0f} deg, gives {g:5.3f}, sinks {s:5.3f}")
    return looks


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    total = sum(check(path) for path in sys.argv[1:])
    print(f"{total} line(s) marked LOOK" if total else "nothing marked LOOK")
