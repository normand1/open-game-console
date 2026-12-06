# /// script
# requires-python = ">=3.10"
# dependencies = ["trimesh", "shapely", "numpy", "networkx", "rtree", "scipy", "matplotlib", "pillow"]
# ///
"""
The cover laid over the page, seen from the player's side (preview/over_the_page.png),
and where its conductive tape goes (preview/tape.png).

    uv run over_the_page.py

It cuts the printed part where it meets the bed (its face), and draws that and where each
pad meets the glass (pads.json, which pad_cover.py writes) over preview/page.png, the
picture measure.py took of the gamepad page, at the size the phone shows it. A pad that is
not over its button on the page shows here before anything is printed. The white crosses
are the middles of the page's buttons.
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import trimesh
from matplotlib.patches import FancyBboxPatch, PathPatch
from matplotlib.path import Path as MPath
from PIL import Image
from shapely.affinity import affine_transform
from shapely.geometry import Point, box

HERE = Path(__file__).resolve().parent
T = json.loads((HERE / "targets.json").read_text())
EDGE, MM = T["edge"], T["mm_a_point"]
LONG, WIDE = T["points"][1] * MM, T["points"][0] * MM      # the display's active area
PHONE = (150.01, 71.85, 13.0)


def cut(mesh, z):
    sec = mesh.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    planar, t = (sec.to_2D if hasattr(sec, "to_2D") else sec.to_planar)()
    return [affine_transform(p, [t[0, 0], t[0, 1], t[1, 0], t[1, 1], t[0, 3], t[1, 3]]) for p in planar.polygons_full]


def patch(p, **kw):
    verts, codes = [], []
    for ring in [p.exterior, *p.interiors]:
        pts = list(ring.coords)
        verts += pts
        codes += [MPath.MOVETO] + [MPath.LINETO] * (len(pts) - 2) + [MPath.CLOSEPOLY]
    return PathPatch(MPath(verts, codes), **kw)


def face(ax, mesh, **kw):
    for p in cut(mesh, 0.1):                       # the face, on the bed
        ax.add_patch(patch(p, **kw))


def frame(ax):
    ax.set_xlim(-9, PHONE[0] + 4)
    ax.set_ylim(PHONE[1] + 5, -9)
    ax.set_aspect("equal")
    ax.axis("off")


def over_the_page(mesh, pads):
    page = Image.open(HERE / "preview" / "page.png").rotate(90, expand=True)     # as the player sees it
    fig, ax = plt.subplots(figsize=(15, 8), dpi=160)
    ax.add_patch(FancyBboxPatch((0, 0), PHONE[0], PHONE[1], boxstyle=f"round,pad=0,rounding_size={PHONE[2]}",
                                fc="#18181b", ec="#55555c", lw=1.2))
    ax.imshow(page, extent=(EDGE, EDGE + LONG, EDGE + WIDE, EDGE), zorder=1)
    face(ax, mesh, fc="#7b68c9", ec="#2a2148", lw=0.5, alpha=0.62, zorder=2)
    for pad in pads.values():
        if "box" in pad:
            p = box(*pad["box"])
        else:
            (x, y), (fx, fy) = pad["c"], pad["flat"]
            p = Point(x, y).buffer(pad["r"], 64).intersection(box(x - fx, y - fy, x + fx, y + fy))
        ax.add_patch(patch(p, fc="none", ec="#ffd24a", lw=1.3, zorder=3))
    for name, b in T["boxes"].items():
        if name in ("strip", "area", "dpad"):
            continue
        ax.plot([b["cx"]], [b["cy"]], marker="+", color="white", ms=7, mew=1.2, zorder=4)
    frame(ax)
    fig.savefig(HERE / "preview" / "over_the_page.png", bbox_inches="tight", facecolor="#d8d4d2")
    plt.close(fig)


def tape(mesh, pads):
    """Where the conductive tape goes, seen from the face."""
    copper = dict(fc="#c9793a", ec="#7a4217", lw=0.8, alpha=0.9, zorder=3)
    fig, ax = plt.subplots(figsize=(15, 8), dpi=160)
    face(ax, mesh, fc="#8e7cd6", ec="#2a2148", lw=0.5, zorder=2)
    for name, pad in pads.items():
        if name == "dpad":
            (x, y), f = pad["c"], pad["flat"][1]
            ax.add_patch(patch(box(x - 6, y - f, x + 6, y + f), **copper))
            ax.add_patch(patch(box(x - f, y - 6, x + f, y + 6), **copper))
        elif "c" in pad:
            (x, y), f = pad["c"], pad["flat"][1]
            ax.add_patch(patch(box(x - 3.1, y - f, x + 3.1, y + f), **copper))
        else:
            x0, y0, x1, y1 = pad["front"]
            ax.add_patch(patch(box((x0 + x1) / 2 - 6, y0, (x0 + x1) / 2 + 6, y1), **copper))
    note = dict(fontsize=11, color="#18181b", zorder=5, arrowprops=dict(arrowstyle="-", color="#18181b", lw=0.9))
    d, a, l = pads["dpad"]["c"], pads["A"]["c"], pads["L"]["front"]
    ax.annotate("D-pad: two 12 mm strips, each right round the disc\nthrough the gaps at its flat sides, crossing in the middle",
                xy=(d[0] + 4, d[1] + 10), xytext=(8, PHONE[1] + 3.2), **note)
    ax.annotate("Each cap: one 6 mm strip right round it,\nthrough the gaps at its two flat sides",
                xy=(a[0], a[1] + 2.5), xytext=(96, PHONE[1] + 3.2), **note)
    ax.annotate("L and R: a 12 mm strip from the pad underneath,\nround the front edge, up the front and over the top",
                xy=((l[0] + l[2]) / 2 + 5, 0), xytext=(52, -5.5), **note)
    frame(ax)
    fig.savefig(HERE / "preview" / "tape.png", bbox_inches="tight", facecolor="#d8d4d2")
    plt.close(fig)


def main():
    mesh = trimesh.load(HERE / "stl" / "pad_cover.stl")
    pads = json.loads((HERE / "pads.json").read_text())
    over_the_page(mesh, pads)
    tape(mesh, pads)
    print("written to", HERE / "preview")


if __name__ == "__main__":
    main()
