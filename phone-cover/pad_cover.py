# /// script
# requires-python = ">=3.10"
# dependencies = ["build123d"]
# ///
"""
PAD COVER - a printed front for an iPhone 17 Pro that makes the console's Super Nintendo
gamepad a pad with real buttons (parametric CAD source).

Regenerate every output file with:

    uv run pad_cover.py

One part, printed with its face on the bed. It snaps over the front of a bare phone. Each
printed button hangs in the plate on thin arms, and carries a strip of conductive tape
from where the finger rests to a pad underneath: pressed, the pad meets the glass over
that button on the page, and the phone feels a finger.

    D-pad            a disc with a shallow cone underneath, on four arms: it rocks on its
                     middle, and the side pressed lies down on the glass
    A B X Y, Select, Start
                     a cap each, on two arms, that goes straight down and settles flat
    L and R          a hood over the phone's top edge, hung from a thin web at the back
                     of that edge: pressed down from above, its front swings onto the glass

Where each button is comes from targets.json, which measure.py reads off the page itself.

Coordinates (mm): X along the phone from its top end, Y across it from its right side
(the edge that is up as the pad is held), Z from the glass into the phone. The cover's
face is at Z = -H, and that is the bed: Z is up as it prints.
"""
import json
import sys
from math import atan2, cos, degrees, radians, sin
from pathlib import Path

from build123d import *

HERE = Path(__file__).resolve().parent
TARGETS = json.loads((HERE / "targets.json").read_text())
BOX = TARGETS["boxes"]

# ---- the phone: Apple's dimensional drawing of the iPhone 17 Pro, 2025-09-09 ----------
PHONE_L, PHONE_W, PHONE_T = 150.01, 71.85, 8.75
PHONE_CORNER = 13.0              # a circle the drawn corner stays inside by 0 to 0.1 mm
SIDE_BUTTON = (46.68, 64.38)     # along the right side (the cover's top): stands 0.45 proud
CAMERA_CONTROL = (89.85, 106.95) # along the right side, flush, and felt by touch
LEFT_BUTTONS = (30.83, 68.23)    # Action, volume up and volume down, along the left side
PLATEAU_END = 48.0               # the camera plateau, 2.55 proud of the back, ends by here

# ---- the fit ---------------------------------------------------------------------------
CL = 0.30            # between the phone and the walls
WALL = 1.6
H = 3.0              # the cover's height over the glass
STRIP = 3.6          # how far the frame comes in over the front (the display starts at 2.64)
BUMP = 0.7           # more room where a wall passes a button of the phone
Z_WALL = PHONE_T + 1.25          # how far back the walls go
LIP_TOP, LIP_FOOT = 1.0, 0.7     # how far the lips reach in behind the phone
LIP_LEAD = 0.5                   # the slope on each lip's back, for the phone to ride in over
EASE = 0.6                       # the bevel round the cover's face and on each hood's top corner
LIP_CLEAR = 7.75                 # the lips' 45 degree face: depth - reach, 0.2 clear of the edge

# ---- the buttons -----------------------------------------------------------------------
GAP = 0.8            # between a pad and the glass, at rest (the tape takes 0.1 of it)
SLOT = 0.7           # every gap that goes through the plate
PLATE = 1.6
CUT = 1.2            # between one arm's end and the next arm's start
SKIRT_CLEAR = 0.15   # the walls round each button stop this far short of the glass

CAP_R, CAP_FLAT = 4.6, 3.0       # a cap: a circle with two flats for the tape to pass
CAP_ARM, CAP_TAB, CAP_T = 1.6, 1.6, 0.6
CAP_WALL = 0.8

DISC_R, DISC_FLAT = 14.0, 12.4   # the D-pad's disc, with four flats for the tape
DISC_ARM, DISC_TAB, DISC_T = 2.2, 2.4, 0.8
DISC_WALL = 1.4
DISC_APEX = 0.4                  # the cone's point to the glass, at rest (two tapes cross on it)

HOOD_W = 20.0                    # a shoulder hood, along the phone
HOOD_WALL = 1.5
HOOD_LAND = (5.0, 9.4)           # where its pad lands on the glass, in Y
HOOD_PAD_W = 17.0
VISOR = 1.4                      # the hood's front
WEB_LEN, WEB_T, WEB_W = 3.0, 0.4, 7.0   # the web it hangs from: two straps this wide
BRIDGE_Z = -0.6                  # the wall behind a hood starts here, bridged over its front

E_PETG, E_PLA = 2000.0, 3300.0   # MPa, for the sums printed at the end


# ---- helpers ---------------------------------------------------------------------------
def rect(x0, y0, x1, y1):
    return Pos((x0 + x1) / 2, (y0 + y1) / 2) * Rectangle(x1 - x0, y1 - y0)


def poly(*pts):
    return Polygon(*pts, align=None)


def ring(c, r0, r1):
    return Pos(*c) * (Circle(r1) - Circle(r0))


def wedge(c, a0, a1, far=60.0):
    pts = [c] + [(c[0] + far * cos(radians(a)), c[1] + far * sin(radians(a))) for a in (a0, (a0 + a1) / 2, a1)]
    return poly(*pts)


def ext(sketch, z0, z1):
    return Pos(0, 0, z0) * extrude(sketch, amount=z1 - z0, dir=(0, 0, 1))


def prism_x(pts, x0, x1):
    """A shape drawn in (Y, Z), made solid along X."""
    return Pos(x0, 0, 0) * extrude(Plane.YZ * poly(*pts), amount=x1 - x0, dir=(1, 0, 0))


def phone_outline(grow):
    return Pos(PHONE_L / 2, PHONE_W / 2) * RectangleRounded(PHONE_L + 2 * grow, PHONE_W + 2 * grow, PHONE_CORNER + grow)


def middle(name):
    return (BOX[name]["cx"], BOX[name]["cy"])


# ---- the frame -------------------------------------------------------------------------
def bump(a, b, edge, out, base, grow):
    """A wall stepped outward past a button, from a to b along X. `out` is -1 at the top
    edge and +1 at the foot, `base` how far outside the phone the face is elsewhere."""
    y0, y1 = edge + out * (base - 0.01), edge + out * (base + BUMP)
    back = edge - out * 0.5
    return poly((a - BUMP - grow, back), (a - BUMP - grow, y0), (a - grow / 2, y1),
                (b + grow / 2, y1), (b + BUMP + grow, y0), (b + BUMP + grow, back))


def frame():
    tops = [(SIDE_BUTTON[0] - 1.2, SIDE_BUTTON[1] + 1.2), (CAMERA_CONTROL[0] - 1.2, CAMERA_CONTROL[1] + 1.2)]
    foot = (LEFT_BUTTONS[0] - 1.2, LEFT_BUTTONS[1] + 1.2)
    cavity, outer = phone_outline(CL), phone_outline(CL + WALL)
    for a, b in tops:
        cavity += bump(a, b, 0.0, -1, CL, 0.0)
        outer += bump(a, b, 0.0, -1, CL + WALL, WALL)
    cavity += bump(*foot, PHONE_W, 1, CL, 0.0)
    outer += bump(*foot, PHONE_W, 1, CL + WALL, WALL)
    part = ext(outer - cavity, -H, Z_WALL) + ext(outer - phone_outline(-STRIP), -H, 0)
    face = part.faces().sort_by(Axis.Z)[0]
    part = chamfer(face.outer_wire().edges(), EASE)                # a bevel round the face, kind to the hands
    # The lips behind the phone, each with a 45 degree face that prints with no support.
    # The top one is past the camera plateau and between the hoods; the foot one snaps.
    top = [(-1.6, LIP_CLEAR - 1.6), (LIP_TOP, LIP_CLEAR + LIP_TOP), (LIP_TOP, Z_WALL - LIP_LEAD),
           (LIP_TOP - LIP_LEAD, Z_WALL), (-1.6, Z_WALL)]
    part += prism_x(top, PLATEAU_END + 2.0, hood_span("R")[0] - SLOT - 0.8)
    w = PHONE_W
    low = [(w + 1.6, LIP_CLEAR - 1.6), (w + 1.6, Z_WALL), (w - LIP_FOOT + LIP_LEAD, Z_WALL),
           (w - LIP_FOOT, Z_WALL - LIP_LEAD), (w - LIP_FOOT, LIP_CLEAR + LIP_FOOT)]
    part += prism_x(low, 76.0, 124.0)
    # The charging socket, at the phone's bottom end.
    part -= Pos(PHONE_L + CL + WALL / 2, PHONE_W / 2, PHONE_T / 2) * Box(WALL + 2, 14.4, 7.2)
    return part


# ---- a button on arms ------------------------------------------------------------------
def spans(n, first_cut, rc, arm, tab):
    """Where each arm's two tabs are, in degrees: [(inner tab, outer tab)]."""
    r0, r1 = rc + SLOT, rc + SLOT + arm
    cut = degrees(CUT / ((r0 + r1) / 2)) / 2
    tin, tout = degrees(tab / rc) / 2, degrees(tab / r1) / 2
    out = []
    for k in range(n):
        a = first_cut + k * 360.0 / n
        out.append((a + cut + tin + 1.0, a + 360.0 / n - cut - tout - 1.0, cut, tin, tout))
    return out


def button(c, rc, flats, arm, tab, t, wall, n, first_cut, solid):
    """A cap or a disc at c, hung on n arms that run round it: its solid, the radius of
    the hole it needs in the plate, and how thick the wall round that hole is."""
    r0, r1 = rc + SLOT, rc + SLOT + arm
    r2 = r1 + SLOT
    arms = ring(c, r0, r1)
    tabs = []
    for inner, outer, cut, tin, tout in spans(n, first_cut, rc, arm, tab):
        start = inner - tin - 1.0 - cut
        arms -= wedge(c, start - cut, start + cut)
        tabs.append(ring(c, rc - 0.5, r0 + 0.3) & wedge(c, inner - tin, inner + tin))
        tabs.append(ring(c, r1 - 0.3, r2 + 0.5) & wedge(c, outer - tout, outer + tout))
    flat = arms
    for tab2d in tabs:
        flat += tab2d
    cap2d = (Pos(*c) * Circle(rc)) & (Pos(*c) * Rectangle(2 * flats[0], 2 * flats[1]))
    return {"c": c, "solid": solid(cap2d) + ext(flat, -H, -H + t), "hole": r2, "wall": wall}


def cap_solid(cap2d):
    return ext(cap2d, -H, -GAP)


def disc_slope():
    """The cone under the D-pad: its point DISC_APEX from the glass, and GAP from it under
    the middle of each arrow on the page."""
    reach = (BOX["dright"]["cx"] - BOX["dleft"]["cx"]) / 2
    return (GAP - DISC_APEX) / reach


def disc_solid(cap2d):
    c, far = middle("dpad"), DISC_R + 1.0
    cone = revolve(Plane.XZ * poly((0, -H - 1), (far, -H - 1), (far, -DISC_APEX - disc_slope() * far), (0, -DISC_APEX)),
                   Axis.Z, 360)
    return ext(cap2d, -H, 0) & (Pos(c[0], c[1], 0) * cone)


CAPS = ["A", "B", "X", "Y", "Select", "Start"]


def buttons():
    """Every button, by its name on the page."""
    made = {name: button(middle(name), CAP_R, (CAP_R + 1, CAP_FLAT), CAP_ARM, CAP_TAB, CAP_T, CAP_WALL, 2, 0.0, cap_solid)
            for name in CAPS}
    made["dpad"] = button(middle("dpad"), DISC_R, (DISC_FLAT, DISC_FLAT), DISC_ARM, DISC_TAB, DISC_T, DISC_WALL, 4, 45.0, disc_solid)
    return made


# ---- the plate the buttons hang in -----------------------------------------------------
def hood_span(name):
    x = BOX[name]["cx"]
    return (x - HOOD_W / 2, x + HOOD_W / 2)


def plate(made):
    """The thin plate, a wall round each button that stops just short of the glass, and
    feet on those walls that reach it. The plate's edges end inside the walls' thickness,
    so no two curved faces lie on each other."""
    d = middle("dpad")
    l0, l1 = hood_span("L")
    r0, r1 = hood_span("R")
    flat = rect(9.0, 3.0, l0 - SLOT, 18.0) + rect(l1 + SLOT, 3.0, l1 + SLOT + 8.4, 17.0)      # to the top, each side of L
    flat += poly(middle("X"), middle("A"), middle("B"), middle("Y"))
    flat += rect(r0 - SLOT - 9.3, 3.0, r0 - SLOT, 26.0) + rect(r1 + SLOT, 3.0, r1 + SLOT + 9.8, 26.0)   # each side of R
    flat += rect(139.0, 24.0, PHONE_L - STRIP + 0.6, 37.0)                                    # to the right end
    s, t = middle("Select"), middle("Start")
    flat += rect(s[0], s[1] - 5.5, t[0], t[1] + 5.5)
    flat += rect(47.0, 40.0, s[0] - CAP_R, 47.0) + rect(t[0] + CAP_R, 40.0, middle("B")[0] - CAP_R, 47.0)
    for b in made.values():
        flat += Pos(*b["c"]) * Circle(b["hole"] + 0.6 * b["wall"])
    for b in made.values():
        flat -= Pos(*b["c"]) * Circle(b["hole"] + 0.4 * b["wall"])
    part = ext(flat, -H, -H + PLATE)
    for b in made.values():
        part += ext(ring(b["c"], b["hole"], b["hole"] + b["wall"]), -H, -SKIRT_CLEAR)

    def foot(name, a, half):
        b = made[name]
        return ext(ring(b["c"], b["hole"] + 0.1, b["hole"] + b["wall"] - 0.1) & wedge(b["c"], a - half, a + half), -2.0, 0)

    for a in (0, 90, 180, 270):
        part += foot("dpad", a, 7)
    mid = (middle("X")[0], middle("A")[1])
    for name in ("A", "B", "X", "Y"):
        c = middle(name)
        part += foot(name, degrees(atan2(c[1] - mid[1], c[0] - mid[0])), 18)
    for name in ("Select", "Start"):
        for a in (90, 270):
            part += foot(name, a, 18)
    part += ext(Pos(*mid) * Circle(2.4), -2.0, 0)
    return part


# ---- a shoulder hood -------------------------------------------------------------------
HOOD_IN = -(CL + WALL + WEB_LEN)                 # the hood's wall, its face toward the phone
HOOD_OUT = HOOD_IN - HOOD_WALL
PIVOT = (-(CL + WALL + WEB_LEN / 2), Z_WALL - WEB_T / 2)     # the middle of the web, in (Y, Z)


def hood_turn():
    """How far a hood turns before its pad is down, and where the pad's face is at rest:
    the patch of glass it lands on, turned back about the web."""
    yc = sum(HOOD_LAND) / 2
    lo, hi = 0.0, 0.3
    for _ in range(60):
        th = (lo + hi) / 2
        rest_z = PIVOT[1] * (1 - cos(th)) - (yc - PIVOT[0]) * sin(th)
        lo, hi = (th, hi) if rest_z > -GAP else (lo, th)
    def back(y):
        dy, dz = y - PIVOT[0], -PIVOT[1]
        return (PIVOT[0] + dy * cos(th) + dz * sin(th), PIVOT[1] - dy * sin(th) + dz * cos(th))
    return th, back(HOOD_LAND[0]), back(HOOD_LAND[1])


def hood(name):
    x0, x1 = hood_span(name)
    xm = (x0 + x1) / 2
    th, near, far = hood_turn()
    tip = far[0] + 0.3
    under = -H + VISOR
    # Its front and its top, drawn as one L in (Y, Z) with the corner the finger rides bevelled.
    part = prism_x([(HOOD_OUT + EASE, -H), (tip, -H), (tip, under), (HOOD_IN, under), (HOOD_IN, Z_WALL),
                    (HOOD_OUT, Z_WALL), (HOOD_OUT, -H + EASE)], x0, x1)
    part += prism_x([near, far, (far[0], under - 0.01), (near[0], under - 0.01)], xm - HOOD_PAD_W / 2, xm + HOOD_PAD_W / 2)
    for a in (x0 + 1.5, x1 - 1.5 - WEB_W):
        part += Pos(a + WEB_W / 2, PIVOT[0], PIVOT[1]) * Box(WEB_W, WEB_LEN + 0.8, WEB_T)
    return part, tip, th


def hood_room(name):
    """What a hood needs out of the frame: its front passes over the wall, which starts
    again behind it, bridged from one side to the other."""
    x0, x1 = hood_span(name)
    xm, wide = (x0 + x1) / 2, HOOD_W + 2 * SLOT
    reach = BOX["X"]["cy"] - (CAP_R + 2 * SLOT + CAP_ARM + CAP_WALL) - 0.1     # short of the wall round X
    front = Pos(xm, (reach - 9.0) / 2, (-H - 0.1 + BRIDGE_Z) / 2) * Box(wide, reach + 9.0, BRIDGE_Z + H + 0.1)
    shelf = Pos(xm, (reach - CL) / 2, (BRIDGE_Z + 0.01) / 2) * Box(wide, reach + CL, 0.01 - BRIDGE_Z)
    return front + shelf, reach


# ---- the whole cover -------------------------------------------------------------------
def build():
    made = buttons()
    part = frame()
    rooms = {}
    for name in ("L", "R"):
        room, rooms[name] = hood_room(name)
        part -= room
    part += plate(made)
    for b in made.values():
        part += b["solid"]
    notes = {}
    for name in ("L", "R"):
        h, tip, th = hood(name)
        fixed = part
        part += h
        notes[name] = (tip, th, rooms[name], (h & fixed).volume)
    return part, notes


def make_phone():
    """The phone, for the STEP file and the pictures: its body, plateau and buttons."""
    body = ext(phone_outline(0), 0, PHONE_T)
    try:
        body = fillet(body.edges().group_by(Axis.Z)[0] + body.edges().group_by(Axis.Z)[-1], 1.2)
    except Exception:
        pass
    body += ext(Pos(22.5, PHONE_W / 2) * RectangleRounded(43.0, PHONE_W - 2.0, 9.0), PHONE_T, PHONE_T + 2.55)
    for x, y in ((14.37, 14.37), (33.61, 14.37), (23.99, 32.36)):
        body += Pos(x, y, PHONE_T + 2.55) * Cylinder(8.1, 1.88, align=(Align.CENTER, Align.CENTER, Align.MIN))
    for a, b in (SIDE_BUTTON, (30.83, 37.73), (42.83, 54.03), (57.03, 68.23)):
        y = -0.225 if (a, b) == SIDE_BUTTON else PHONE_W + 0.225
        body += Pos((a + b) / 2, y, PHONE_T / 2) * Box(b - a, 0.45, 2.66)
    return body


def spring(n, r_mid, span, w, t, travel, e):
    """n arms that stay level at both ends: the push at full travel (N), and the strain."""
    length = radians(span) * r_mid
    return n * 12 * e * (w * t ** 3 / 12) / length ** 3 * travel, 3 * t * travel / length ** 2, length


def sums(notes):
    print("\nSprings, as straight beams (curved ones give a little more):")
    inner, outer, *_ = spans(2, 0.0, CAP_R, CAP_ARM, CAP_TAB)[0]
    r = CAP_R + SLOT + CAP_ARM / 2
    for label, e in (("PETG", E_PETG), ("PLA", E_PLA)):
        f, s, length = spring(2, r, outer - inner, CAP_ARM, CAP_T, GAP, e)
        print(f"  a cap in {label:4}: arms {length:4.1f} mm, {f:4.2f} N to the glass, strain {s * 100:4.2f} %")
    inner, outer, *_ = spans(4, 45.0, DISC_R, DISC_ARM, DISC_TAB)[0]
    r = DISC_R + SLOT + DISC_ARM / 2
    reach = (BOX["dright"]["cx"] - BOX["dleft"]["cx"]) / 2
    drop = DISC_APEX + disc_slope() * (DISC_R + 0.3)
    for label, e in (("PETG", E_PETG), ("PLA", E_PLA)):
        k, s, length = spring(1, r, outer - inner, DISC_ARM, DISC_T, 1.0, e)
        turn = k * (DISC_R + 0.3) ** 2 * 2 * disc_slope() / reach + 4 * k * DISC_APEX
        print(f"  the disc in {label:4}: arms {length:4.1f} mm, about {turn:4.2f} N on an arrow, "
              f"strain {3 * DISC_T * drop / length ** 2 * 100:4.2f} % (its rim goes down {drop:4.2f} mm)")
    tip, th, reach, joined = notes["L"]
    arm = PIVOT[1] - (Z_WALL - H) / 2
    for label, e in (("PETG", E_PETG), ("PLA", E_PLA)):
        stiff = e * (2 * WEB_W * WEB_T ** 3 / 12) / WEB_LEN
        print(f"  a hood in {label:4}: turns {degrees(th):3.1f} degrees, {stiff * th / arm:4.2f} N at the middle of its top, "
              f"web strain {WEB_T / 2 * th / WEB_LEN * 100:4.2f} %")
    sweep = th * (PIVOT[1] + H)
    print(f"  a hood's front edge is at Y {tip:4.2f} at rest and {tip + sweep:4.2f} pressed; the frame is clear to {reach:4.2f}")
    print(f"  the cone under the disc slopes {degrees(disc_slope()):3.1f} degrees")
    for name, (_, _, _, joined) in notes.items():
        print(f"  hood {name} shares {joined:5.2f} mm3 with the rest (its two webs' ends in the wall: {2 * WEB_W * 0.4 * WEB_T:5.2f})")


def main():
    for sub in ("stl", "step", "3mf"):
        (HERE / sub).mkdir(exist_ok=True)
    part, notes = build()
    printable = Pos(0, 0, H) * part
    bb = printable.bounding_box()
    print(f"pad_cover  {bb.size.X:6.1f} x {bb.size.Y:6.1f} x {bb.size.Z:5.1f} mm  zmin={bb.min.Z:+.3f}  "
          f"vol={printable.volume / 1000:5.2f} cm3  solids={len(printable.solids())}  valid={printable.is_valid}")
    export_stl(printable, str(HERE / "stl" / "pad_cover.stl"), tolerance=0.01, angular_tolerance=0.1)
    mesher = Mesher()
    printable.label = "pad_cover"
    mesher.add_shape(printable, linear_deflection=0.01, angular_deflection=0.1, part_number="pad_cover")
    mesher.write(str(HERE / "3mf" / "pad_cover.3mf"))
    part.label, part.color = "pad_cover", Color(0.42, 0.36, 0.62)
    phone = make_phone()
    phone.label, phone.color = "ref_iphone_17_pro", Color(0.2, 0.2, 0.22)
    export_step(Compound(children=[part, phone], label="pad_cover_on_phone"), str(HERE / "step" / "pad_cover_on_phone.step"))
    sums(notes)
    # Where each pad meets the glass, for over_the_page.py to draw.
    x_l, x_r = BOX["L"]["cx"], BOX["R"]["cx"]
    pads = {name: {"c": middle(name), "r": CAP_R, "flat": [CAP_R, CAP_FLAT]} for name in CAPS}
    pads["dpad"] = {"c": middle("dpad"), "r": DISC_R, "flat": [DISC_FLAT, DISC_FLAT]}
    for name, x in (("L", x_l), ("R", x_r)):
        pads[name] = {"box": [x - HOOD_PAD_W / 2, HOOD_LAND[0], x + HOOD_PAD_W / 2, HOOD_LAND[1]],
                      "front": [x - HOOD_W / 2, HOOD_OUT, x + HOOD_W / 2, round(notes[name][0], 2)]}
    (HERE / "pads.json").write_text(json.dumps(pads, indent=1) + "\n")
    print("written to", HERE)
    return part, phone


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--assembled":
        # the cover as worn, and the phone, for the pictures: uv run pad_cover.py --assembled DIR
        dst = Path(sys.argv[2])
        dst.mkdir(parents=True, exist_ok=True)
        cover, _ = build()
        export_stl(cover, str(dst / "pad_cover.stl"), tolerance=0.02, angular_tolerance=0.15)
        export_stl(make_phone(), str(dst / "ref_phone.stl"), tolerance=0.02, angular_tolerance=0.15)
        print("assembled STLs written to", dst)
    else:
        main()
