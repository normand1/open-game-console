# /// script
# requires-python = ">=3.10"
# dependencies = ["build123d"]
# ///
"""
MIDNIGHT GRIMOIRE - Raspberry Pi 4 Model B or Raspberry Pi 5 case shaped like a
spell book (parametric CAD source).

Regenerate every output file with:

    uv run grimoire_case.py

The two boards have their sockets in different places, so the base and the pages are
written once for each (base_pi4, pages_pi4, base_pi5, pages_pi5).  The lid, the clasp
and the trim are the same for both.

Printed parts (all print without supports):
    base        navy   bottom cover + spine, Pi posts, fan shelf, the opening under the
                       microSD card.  Printed as it stands
    lid         navy   top cover with three screw posts.  Printed face-down
    pages       cream  the page block: a ring of four walls with every opening.
                       Printed upside-down
    clasp       gold   C-shaped clip over both covers at the front.  Printed on its side
    band (x3)   gold   the bands across the spine, pressed into grooves.  On their side
    star_big (x4), star_small (x2)       gold   pressed into the top cover
    moon_full, moon_half (x2), moon_crescent (x2)   pale blue   pressed into the top cover

Coordinate frame of the assembled case (mm):
    X  left -> right as you look at the front.  The covers run from XH (the hinge,
       -51.5) to XR (+51.5); the spine sticks out to the left of XH
    Y  front (-42) -> back (+42)
    Z  up, 0 = underside of the bottom cover
"""
import sys
from math import atan2, cos, hypot, radians, sin
from pathlib import Path

from build123d import *

C, MIN, MAX = Align.CENTER, Align.MIN, Align.MAX

# ============================================================================
# PARAMETERS
# ============================================================================

# ---- envelope ----------------------------------------------------------------
XH, XR = -51.5, 51.5     # hinge line (left end of the covers) / right edge of the covers
D = 84.0                 # front to back
H = 42.0                 # top of the top cover
T_COVER = 6.4            # how thick each cover looks from the side
OVER = 3.0               # how far the covers stick out past the pages
R_COVER = 6.0            # corner radius of the covers (right-hand corners only)
WALL = 2.4               # page walls
FLOOR = 2.4              # bottom cover, inside the rim
LID_T = 3.0              # top cover, inside the rim
COVER_CH = 1.0           # bevel on the covers' outer edges
FIT = 0.25               # generic clearance between printed parts

# ---- spine -------------------------------------------------------------------
SPINE_W = 12.0           # how far the spine sticks out past the hinge
SPINE_H = 43.5           # its top stands a little above the top cover
SPINE_ZM = 21.0          # height of its widest point
SPINE_LEAN = 42.0        # the underside leans out at most this much (deg from vertical)
SPINE_EA = 9.0           # width of the rounded shoulder (the rest of the top is flat)
SPINE_WALL = 3.0
SPINE_CEIL = 34.0        # the hollow inside closes at 45 deg and ends at this height
CAP_T = 2.0              # end walls of the spine, set back level with the pages
BAND_Y = (-26.0, 0.0, 26.0)
BAND_W, BAND_T = 9.0, 2.0
BAND_DEEP = 1.2          # how deep a band sits (the rest stands proud)
TRIM_FIT = 0.1           # press fit of the bands
INLAY_FIT = 0.15         # press fit of the stars and moons

# ---- Raspberry Pi 4 Model B and Raspberry Pi 5 (official mechanical drawings)
# Both boards are 85 x 56 mm with the same four holes.  Board coordinates, mm: x from
# the microSD end along the USB-C / HDMI edge, y from that edge.
PI_L, PI_W, PI_T = 85.0, 56.0, 1.5
PI_HOLES = [(3.5, 3.5), (61.5, 3.5), (3.5, 52.5), (61.5, 52.5)]   # 58 x 49
# Where the two differ: socket centres, the height of a micro-HDMI socket, the middle
# of the processor, and the microSD card under the board (the middle of the card in y,
# and how far its end stands out past the board's edge).  The same figures as the
# Arcade Wedge's (../arcade_wedge/arcade_wedge_case.py).
PI_BOARDS = {
    4: {"name": "Raspberry Pi 4 Model B",
        "usb": (9.0, 27.0), "eth": 45.75,                  # right wall (y)
        "usbc": 11.2, "hdmi": (26.0, 39.5), "hdmi_h": 3.0, "av": 54.0,   # front wall (x)
        "soc": (29.25, 32.5), "sd": (28.0, 2.4)},
    5: {"name": "Raspberry Pi 5",
        "usb": (29.1, 47.0), "eth": 10.2,                  # Ethernet and USB change places
        "usbc": 11.2, "hdmi": (25.8, 39.2), "hdmi_h": 3.4, "av": None,   # no audio socket
        "soc": (33.1, 22.9), "sd": (27.7, 1.7)},           # both measured off the drawing:
                                                           # it gives no figure for either
}
PI_USB_OVERHANG = 3.0    # USB / Ethernet shells past the PCB edge
POST_H = 5.0             # standoff height under the PCB
POST_D = 6.4
PI_SCREW_PILOT = 2.15    # M2.5 screws self-tap into the posts
USB_FACE_INSET = 1.0     # USB faces sit this far inside the page wall's outer face
PORT_GAP = 0.4           # PCB port edge -> inner face of the front page wall
USB_HALF, ETH_HALF = 7.5, 8.4

# ---- fasteners -----------------------------------------------------------------
M3_CLEAR = 3.4
M3_PILOT = 2.8           # M3 screws self-tap into printed plastic
M3_HEAD_D = 6.6
LID_POST_D = 7.0
BOSS_D, BOSS_H = 10.0, 5.0       # raised pads in the base the three lid screws go through
CBORE = 2.6                      # pan heads sit recessed in the underside
POST_GAP = 0.15                  # lid posts stop this short, so the screws clamp the pages
LID_SCREWS = [(-44.7, -30.5), (-44.5, 31.0), (42.0, 31.0)]
FOOT_D, FOOT_RECESS = 12.4, 0.8  # stick-on 12 mm rubber feet
FEET = [(-34.0, -30.0), (-34.0, 30.0), (32.0, -30.0), (32.0, 30.0)]

# ---- fan: CanaKit Raspberry Pi Fan (RSP-FAN, 30 x 30 mm) ---------------------
# stands on a shelf against the back page wall, between two rails; the lid holds it down
FAN_SIZE = 30.0
FAN_T = 7.0              # frame thickness of the reference model
FAN_T_MAX = 7.6          # thickest fan the rails take
FAN_X = -10.0            # centre, behind the processor (a Pi 4's; a Pi 5's is 4 mm to the right)
FAN_SLOT = FAN_T_MAX + 0.2
FAN_FIT = 0.2            # side clearance
RAIL_T, RAIL_LIP = 1.6, 2.5
SPRING_T = 0.8           # the bar under the lid that presses on the fan
SPRING_SPAN = 17.0
SPRING_PRESS = 0.25      # how far the fan bends it

# ---- vents + page lines -------------------------------------------------------
LINE_PITCH = 4.4
LINE_Z0, LINE_N = 8.3, 7         # grooves that draw the pages
LINE_DEEP = 0.45
VENT_Z = [10.5 + LINE_PITCH * i for i in range(6)]   # slot centres, between the lines
VENT_H = 2.6
FAN_VENT_L = 28.0        # back wall, in front of the fan (split by a centre bar)
SIDE_VENT_GAP = 3.05     # right wall: slots this far behind the last socket opening ...
SIDE_VENT_L = 12.0       # ... and this long (y 21 to 33 on a Pi 4)
SIDE_VENT_N = 4          # how many of the slots (from the top) the right wall gets

# ---- power button: 12 mm momentary push button in the back wall ---------------
SWITCH_HOLE_D = 12.4     # 0 = no hole
SWITCH_X, SWITCH_Z = 18.0, 26.0

# ---- microSD card: reached from underneath --------------------------------------
# The card's end is 17 mm inside the spine but only 6 mm above the underside, and a
# path in through the spine would cut the middle band.  So the opening is in the
# floor, beside the spine, with a slot in the bottom of the pages' spine wall
SD_HOLE_W = 18.0         # width of the opening in the floor, across the card (0 = none)
SD_HOLE_L = 14.5         # its length, from under the spine to under the Pi's board
SD_HOLE_UNDER = 2.0      # how far it runs in under the board, past the card's end
SD_SLOT_TOP = 1.0        # the slot in the pages reaches this far above the board's underside

# ---- clasp ----------------------------------------------------------------------
CLASP_X = 32.5           # centre
CLASP_W = 20.0
CLASP_T = 3.0            # plate in front of the covers
STRAP_T, STRAP_L = 2.5, 20.0     # strap over the top cover
CLASP_HOOK_L, CLASP_HOOK_T = 4.0, 1.4   # hook under the bottom cover
CLASP_NUB = 0.6          # ridge under the strap that drops into a groove in the lid
CLASP_CH = 5.0           # bevel on the two bottom corners
MOON_R, MOON_RELIEF = 6.5, 1.5   # crescent on the clasp

# ---- top cover decoration -------------------------------------------------------
FRAME_INSET, FRAME_NOTCH, FRAME_LINE, FRAME_DEEP = 5.0, 5.0, 1.0, 0.6
INLAY_T, POCKET = 1.6, 1.2       # stars and moons: thickness / depth of their pockets
PHASE_R, PHASE_Y, PHASE_PITCH = 7.0, 5.0, 15.5
STAR_BIG, STAR_SMALL, STAR_WAIST = 6.5, 4.0, 0.42
STARS = [(-34.0, 25.0, "star_big"), (-3.0, 28.0, "star_small"), (34.0, 26.0, "star_big"),
         (-31.0, -20.0, "star_big"), (3.0, -17.0, "star_small"), (39.0, -11.5, "star_big")]

# ============================================================================
# DERIVED GEOMETRY
# ============================================================================
Z_RIM = T_COVER                          # top of the bottom cover's rim
Z_LID = H - T_COVER                      # underside of the top cover's rim
Z_CEIL = H - LID_T                       # inside face of the top cover = top of the pages
PAGE_X0 = XH + FIT                       # outer faces of the page block
PAGE_X1 = XR - OVER
PAGE_Y = D / 2 - OVER
IN_X0, IN_X1, IN_Y = PAGE_X0 + WALL, PAGE_X1 - WALL, PAGE_Y - WALL    # inner faces

# Pi placement, not turned: USB-C / HDMI / audio at the front, USB / Ethernet on the right
PI_X0 = PAGE_X1 - USB_FACE_INSET - PI_USB_OVERHANG - PI_L
PI_Y0 = -IN_Y + PORT_GAP
PI_Z = FLOOR + POST_H                    # underside of the PCB
PI_TOP = PI_Z + PI_T                     # top of the PCB (port heights are from here)

FAN_Z0 = Z_RIM + 0.1                     # the shelf the fan stands on
FAN_Y1 = IN_Y                            # the fan's outer face lies against the back wall
FAN_Y0 = FAN_Y1 - FAN_SLOT

SD_X1 = PI_X0 + SD_HOLE_UNDER            # the opening under the microSD card, from SD_X0 to SD_X1
SD_X0 = SD_X1 - SD_HOLE_L


def pi_xy(x, y):
    return (PI_X0 + x, PI_Y0 + y)


def sd_y(pi):
    """Middle of the microSD card, across the case (on a Pi 4 the board's middle)."""
    return PI_Y0 + pi["sd"][0]


def right_openings(pi):
    """The openings in the right wall as (centre, half-width, top), in board y, from
    the front: two USB stacks and Ethernet, in the board's order."""
    return sorted([(y, USB_HALF, PI_TOP + 16.6) for y in pi["usb"]] + [(pi["eth"], ETH_HALF, PI_TOP + 14.1)])


def side_vent_y(pi):
    """(y0, y1) of the vent slots in the right wall, behind the last socket opening."""
    y, hw, _ = right_openings(pi)[-1]
    y0 = PI_Y0 + y + hw + SIDE_VENT_GAP
    return y0, y0 + SIDE_VENT_L


# ============================================================================
# HELPERS
# ============================================================================
def box_between(x0, x1, y0, y1, z0, z1):
    x0, x1 = sorted((x0, x1))
    y0, y1 = sorted((y0, y1))
    z0, z1 = sorted((z0, z1))
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def cyl_y(x, z, r, y0, y1):
    """Cylinder with its axis along Y."""
    return Pos(x, (y0 + y1) / 2, z) * Rot(90, 0, 0) * Cylinder(r, abs(y1 - y0))


def union(shapes):
    out = shapes[0]
    for s in shapes[1:]:
        out = out + s
    return out


def xz_prism(pts, y0, y1):
    """Extrude a polygon drawn in the X-Z plane from y0 to y1."""
    return extrude(Plane.XZ.offset(-(y0 + y1) / 2) * Polygon(*pts, align=None),
                   amount=abs(y1 - y0) / 2, both=True)


def yz_prism(pts, x0, x1):
    """Extrude a polygon drawn in the Y-Z plane from x0 to x1."""
    return extrude(Plane.YZ.offset((x0 + x1) / 2) * Polygon(*pts, align=None),
                   amount=abs(x1 - x0) / 2, both=True)


def cover_fp(inset=0.0, x0=XH):
    """Footprint of a cover from x0 to the right edge, `inset` mm inside the front,
    right and back edges.  Only the right-hand corners are rounded."""
    x1, hy, r = XR - inset, D / 2 - inset, max(R_COVER - inset, 0.6)
    w = x1 - x0
    return (Pos((x0 + x1) / 2, 0) * RectangleRounded(w, 2 * hy, r)
            + Pos(x0 + w / 4, 0) * Rectangle(w / 2, 2 * hy))


def page_fp(inset=0.0):
    """Footprint of the page block, `inset` mm inside its outer faces."""
    return cover_fp(OVER + inset, PAGE_X0 + inset)


# ============================================================================
# SPINE PROFILE
# ============================================================================
def spine_curve(off=0.0, n=40):
    """Outer profile of the spine in X-Z, from the bed to the hinge, moved `off` mm
    outward (negative = into the plastic).

    Below its widest point it is an arc that leans out no more than SPINE_LEAN, so it
    prints without supports; above, a quarter ellipse and a short flat top."""
    lean = radians(SPINE_LEAN)
    rb = SPINE_ZM / sin(lean)
    xl = XH - SPINE_W                              # the widest point
    eb = SPINE_H - SPINE_ZM
    pts = []                                       # (x, z, normal x, normal z)
    for i in range(n + 1):
        a = -lean + lean * i / n
        pts.append((xl + rb - rb * cos(a), SPINE_ZM + rb * sin(a), -cos(a), sin(a)))
    for i in range(1, n + 1):
        b = radians(90.0 * i / n)
        nx, nz = -eb * cos(b), SPINE_EA * sin(b)   # normal of an ellipse
        k = hypot(nx, nz)
        pts.append((xl + SPINE_EA - SPINE_EA * cos(b), SPINE_ZM + eb * sin(b), nx / k, nz / k))
    pts.append((XH, SPINE_H, 0.0, 1.0))
    return [(x + off * nx, z + off * nz) for x, z, nx, nz in pts]


def spine_outer_pts():
    return spine_curve() + [(XH, 0.0)]


def spine_hollow(z_floor):
    """Sketch of the hollow inside the spine: 3 mm inside the outer profile, above
    z_floor, closed by a 45 deg ceiling so it prints, open toward the pages."""
    xo = XH + 0.5
    inner = Polygon(*(spine_curve(-SPINE_WALL) + [(xo, SPINE_H - SPINE_WALL), (xo, 0.0)]), align=None)
    keep = Polygon((xo, z_floor), (xo, SPINE_CEIL + 0.5), (XH - 40, SPINE_CEIL - 40),
                   (XH - 40, z_floor), align=None)
    return inner & keep


def band_pts(outer, inner):
    """Cross-section of a band across the spine, between two offsets of its profile."""
    return spine_curve(outer) + spine_curve(inner)[::-1]


# ============================================================================
# SHARED: openings in the page walls
# ============================================================================
def port_cutters(pi):
    """Every socket opening.  They run down to the floor: the pages are lowered over
    a Pi that is already screwed down, and the bottom cover's rim hides the rest."""
    cuts = []
    y0, y1 = -PAGE_Y - 1.0, -IN_Y + 1.0                 # through the front wall
    zb = FLOOR - 1.0
    x, _ = pi_xy(pi["usbc"], 0)                         # USB-C power
    cuts.append(box_between(x - 6.5, x + 6.5, y0, y1, zb, PI_TOP + 1.6 + 3.6))
    for xp in pi["hdmi"]:                               # 2x micro-HDMI: 4 mm above the socket's middle
        x, _ = pi_xy(xp, 0)
        cuts.append(box_between(x - 5.8, x + 5.8, y0, y1, zb, PI_TOP + pi["hdmi_h"] / 2 + 4.0))
    if pi["av"] is not None:                            # 3.5 mm AV jack (a Pi 4's; a Pi 5 has none)
        x, _ = pi_xy(pi["av"], 0)
        cuts.append(box_between(x - 4.5, x + 4.5, y0, y1, zb, PI_TOP + 3.0))
        cuts.append(cyl_y(x, PI_TOP + 3.0, 4.5, y0, y1))

    x0, x1 = IN_X1 - 1.0, PAGE_X1 + 1.0                 # through the right wall
    for yp, hw, top in right_openings(pi):              # 2x dual USB-A and Ethernet
        _, y = pi_xy(0, yp)
        cuts.append(box_between(x0, x1, y - hw, y + hw, zb, top))
    return cuts


def usb_dividers(pi):
    """(y0, y1) of the two strips of wall left between the right-hand sockets."""
    y = PI_Y0
    ops = right_openings(pi)
    return tuple((y + a + ha, y + b - hb) for (a, ha, _), (b, hb, _) in zip(ops, ops[1:]))


# ============================================================================
# PART: BASE (bottom cover + spine)
# ============================================================================
def clasp_recess():
    """Notch under the front edge that the clasp's hook slides into."""
    hw = CLASP_W / 2 + FIT
    return box_between(CLASP_X - hw, CLASP_X + hw, -D / 2 - 1, -D / 2 + CLASP_HOOK_L + 0.3,
                       -1, CLASP_HOOK_T + 0.2)


def make_base(pi):
    # tray: floor + the rim the pages stand inside
    tray = extrude(cover_fp(), Z_RIM)
    low = tray.edges().group_by(Axis.Z)[0].filter_by(lambda e: e.center().X > XH + 0.5)
    tray = chamfer(low, COVER_CH)
    top = tray.edges().group_by(Axis.Z)[-1].filter_by(lambda e: e.center().X > XH + 0.5)
    tray = chamfer(top, 0.6)
    tray -= Pos(0, 0, FLOOR) * extrude(cover_fp(OVER - FIT, XH - 1), Z_RIM)

    # spine: solid profile, hollowed between its two end walls, which sit back level
    # with the pages
    spine = xz_prism(spine_outer_pts(), -D / 2, D / 2)
    yc = PAGE_Y - CAP_T
    spine -= extrude(Plane.XZ.offset(0) * spine_hollow(FLOOR), amount=yc, both=True)
    for s in (-1, 1):
        cut = extrude(Plane.XZ.offset(-s * (PAGE_Y + 5)) * spine_hollow(Z_RIM), amount=5, both=True)
        spine -= cut
    base = tray + spine

    # grooves for the three bands
    for y in BAND_Y:
        hw = BAND_W / 2 + TRIM_FIT
        base -= xz_prism(band_pts(3.0, -(BAND_DEEP + 0.05)), y - hw, y + hw)

    # Pi standoffs
    for hx, hy in PI_HOLES:
        x, y = pi_xy(hx, hy)
        base += Pos(x, y, FLOOR - 0.01) * Cylinder(POST_D / 2, POST_H + 0.01, align=(C, C, MIN))
        base -= Pos(x, y, PI_Z - 5.5) * Cylinder(PI_SCREW_PILOT / 2, 5.6, align=(C, C, MIN))

    # pads for the three lid screws (kept clear of the page walls)
    inside = Pos(0, 0, FLOOR - 0.01) * extrude(page_fp(WALL + FIT), BOSS_H)
    for x, y in LID_SCREWS:
        base += (Pos(x, y, FLOOR - 0.01) * Cylinder(BOSS_D / 2, BOSS_H - FLOOR + 0.01, align=(C, C, MIN))) & inside
    for x, y in LID_SCREWS:
        base -= Pos(x, y, -1) * Cylinder(M3_CLEAR / 2, BOSS_H + 2, align=(C, C, MIN))
        base -= Pos(x, y, -0.01) * Cylinder(M3_HEAD_D / 2, CBORE + 0.01, align=(C, C, MIN))

    # shelf the fan stands on
    hw = FAN_SIZE / 2
    base += box_between(FAN_X - hw, FAN_X + hw, FAN_Y0 - 1.5, IN_Y - FIT, FLOOR - 0.01, FAN_Z0)

    base -= clasp_recess()
    for fx, fy in FEET:
        base -= Pos(fx, fy, -0.01) * Cylinder(FOOT_D / 2, FOOT_RECESS + 0.01, align=(C, C, MIN))

    # intake slots under the processor
    cx, cy = pi_xy(*pi["soc"])
    for i in range(-2, 3):
        base -= Pos(cx + i * 7.0, cy, -1) * extrude(SlotOverall(28, 3.0, rotation=90), FLOOR + 2)

    # opening under the microSD card, through the floor and the foot of the spine into
    # the spine's hollow.  It stops short of the spine's outer face and the middle band
    if SD_HOLE_W > 0:
        y = sd_y(pi)
        base -= box_between(SD_X0, SD_X1, y - SD_HOLE_W / 2, y + SD_HOLE_W / 2, -1, FLOOR + 0.01)
    return base


# ============================================================================
# PART: PAGES (the cream ring)
# ============================================================================
def line_cutter():
    """One page line: a V groove right round the block, at z = 0."""
    g = LINE_DEEP
    slab = Pos(0, 0, -1) * extrude(cover_fp(OVER - 1, PAGE_X0 - 1), 2)
    lo = Pos(0, 0, -1) * extrude(page_fp(), 1)
    lo = chamfer(lo.edges().group_by(Axis.Z)[-1], g)
    hi = extrude(page_fp(), 1)
    hi = chamfer(hi.edges().group_by(Axis.Z)[0], g)
    return slab - lo - hi


def fan_rails():
    """Two L-shaped rails on the back wall.  The fan drops between them from above."""
    hw = FAN_SIZE / 2 + FAN_FIT
    z0, z1 = FAN_Z0 + 0.3, Z_CEIL
    out = []
    for s in (-1, 1):
        out.append(box_between(FAN_X + s * hw, FAN_X + s * (hw + RAIL_T), FAN_Y0 - RAIL_T, IN_Y + 0.01, z0, z1))
        out.append(box_between(FAN_X + s * (hw - RAIL_LIP), FAN_X + s * (hw + RAIL_T),
                               FAN_Y0 - RAIL_T, FAN_Y0, z0, z1))
    return union(out)


def make_pages(pi):
    pages = Pos(0, 0, FLOOR + 0.05) * extrude(page_fp() - page_fp(WALL), Z_CEIL - FLOOR - 0.05)
    cut = line_cutter()
    for i in range(LINE_N):
        pages -= Pos(0, 0, LINE_Z0 + i * LINE_PITCH) * cut

    # the strips between the USB / Ethernet sockets, thickened so they are not flimsy;
    # they ramp back into the wall at 45 deg (the block prints upside-down)
    x_out, x_wall, x_in = PAGE_X1 - 0.6, IN_X1 + 0.3, IN_X1 - 3.0
    z_bot, z_top = PI_TOP + 0.6, PI_TOP + 16.6          # they start above the Pi's board
    prof = [(x_out, z_bot), (x_in, z_bot), (x_in, z_top), (x_wall, z_top + (x_wall - x_in)),
            (x_out, z_top + (x_wall - x_in))]
    for ya, yb in usb_dividers(pi):
        pages += xz_prism(prof, ya, yb)

    pages += fan_rails()
    for c in port_cutters(pi):
        pages -= c

    # exhaust slots in front of the fan (a bar down the middle keeps the bridges short)
    for z in VENT_Z:
        for s in (-1, 1):
            xa, xb = FAN_X + s * 1.0, FAN_X + s * FAN_VENT_L / 2
            pages -= box_between(xa, xb, IN_Y - 1, PAGE_Y + 1, z - VENT_H / 2, z + VENT_H / 2)
    # the same slots on the right, behind the sockets
    vy0, vy1 = side_vent_y(pi)
    for z in VENT_Z[-SIDE_VENT_N:]:
        pages -= box_between(IN_X1 - 1, PAGE_X1 + 1, vy0, vy1, z - VENT_H / 2, z + VENT_H / 2)

    if SWITCH_HOLE_D > 0:
        pages -= cyl_y(SWITCH_X, SWITCH_Z, SWITCH_HOLE_D / 2, IN_Y - 1.0, PAGE_Y + 1.0)

    # slot in the spine wall over the opening under the microSD card, open at the
    # bottom like the socket openings, for the card to pass in and out of the spine
    if SD_HOLE_W > 0:
        y = sd_y(pi)
        pages -= box_between(PAGE_X0 - 1.0, IN_X0 + 1.0, y - SD_HOLE_W / 2, y + SD_HOLE_W / 2,
                             FLOOR - 1.0, PI_Z + SD_SLOT_TOP)
    return pages


# ============================================================================
# TOP COVER DECORATION (flat shapes, drawn about their own centre)
# ============================================================================
def blunt(sk, r):
    """Round the sharp tips of a flat shape so they print and press in."""
    return offset(offset(sk, amount=-r, kind=Kind.INTERSECTION), amount=r, kind=Kind.ARC)


def star_sketch(ro):
    pts = [((ro if k % 2 == 0 else ro * STAR_WAIST) * cos(radians(45 * k)),
            (ro if k % 2 == 0 else ro * STAR_WAIST) * sin(radians(45 * k))) for k in range(8)]
    return blunt(Polygon(*pts, align=None), 0.4)


def centred(sk):
    bb = sk.bounding_box()
    return Pos(-(bb.min.X + bb.max.X) / 2, -(bb.min.Y + bb.max.Y) / 2) * sk


def moon_sketch(kind):
    """Lit side to the right.  Centred on the shape, not on the moon's disc."""
    r = PHASE_R
    if kind == "moon_full":
        return Circle(r)
    if kind == "moon_half":
        return centred(blunt(Circle(r) - Pos(-9.0, 0) * Circle(8.5), 0.5))
    return centred(blunt(Circle(r) - Pos(-3.4, 0) * Circle(6.4), 0.5))


def inlay_sketch(kind, flipped=False):
    sk = star_sketch(STAR_BIG if kind == "star_big" else STAR_SMALL) if kind.startswith("star") \
        else moon_sketch(kind)
    return mirror(sk, Plane.YZ) if flipped else sk


def inlays():
    """Everything pressed into the top cover: [(label, kind, x, y, flipped)]."""
    p = PHASE_PITCH
    out = [("moon_crescent_1", "moon_crescent", -2 * p, PHASE_Y, False),
           ("moon_half_1", "moon_half", -p - 0.5, PHASE_Y, False),
           ("moon_full", "moon_full", 0.0, PHASE_Y, False),
           ("moon_half_2", "moon_half", p + 0.5, PHASE_Y, True),
           ("moon_crescent_2", "moon_crescent", 2 * p, PHASE_Y, True)]
    out += [(f"{kind}_{i + 1}", kind, x, y, False) for i, (x, y, kind) in enumerate(STARS)]
    return out


def frame_sketch():
    """The engraved border: a rectangle with its corners bitten out."""
    x0 = XH + 0.3
    w, d = XR - x0 - 2 * FRAME_INSET, D - 2 * FRAME_INSET
    sk = Rectangle(w, d)
    for sx in (-1, 1):
        for sy in (-1, 1):
            sk -= Pos(sx * w / 2, sy * d / 2) * Circle(FRAME_NOTCH)
    return Pos((x0 + XR) / 2, 0) * (sk - offset(sk, amount=-FRAME_LINE))


# ============================================================================
# PART: LID (top cover)
# ============================================================================
LID_X0 = XH + 0.3
STRAP_END = -D / 2 + STRAP_L             # back end of the clasp's strap


def make_lid():
    lid = Pos(0, 0, Z_LID) * extrude(cover_fp(0, LID_X0), T_COVER)
    lid = chamfer(lid.edges().group_by(Axis.Z)[-1], COVER_CH)
    low = lid.edges().group_by(Axis.Z)[0].filter_by(lambda e: e.center().X > LID_X0 + 0.5)
    lid = chamfer(low, 0.6)
    lid -= Pos(0, 0, Z_LID - 1) * extrude(cover_fp(OVER - FIT, LID_X0 - 1), Z_CEIL - Z_LID + 1)

    # three posts down to the pads in the base; the screws come up from underneath
    z0 = BOSS_H + POST_GAP
    for x, y in LID_SCREWS:
        lid += Pos(x, y, z0) * Cylinder(LID_POST_D / 2, Z_CEIL - z0 + 0.01, align=(C, C, MIN))
    for x, y in LID_SCREWS:
        lid -= Pos(x, y, z0 - 0.01) * Cylinder(M3_PILOT / 2, 10.0, align=(C, C, MIN))

    # spring bar that presses the fan down onto its shelf.  It prints flat, as a
    # bridge between two pads, so it bends along its layers
    z_bar = FAN_Z0 + FAN_SIZE - SPRING_PRESS + 0.75      # underside of the bar
    yc = FAN_Y1 - FAN_SLOT / 2
    h = SPRING_SPAN / 2
    for s in (-1, 1):
        lid += box_between(FAN_X + s * h, FAN_X + s * (h + 3.0), yc - 2.5, yc + 2.5, z_bar, Z_CEIL + 0.01)
    lid += box_between(FAN_X - h - 3.0, FAN_X + h + 3.0, yc - 2.5, yc + 2.5, z_bar, z_bar + SPRING_T)
    lid += box_between(FAN_X - 1.5, FAN_X + 1.5, yc - 2.5, yc + 2.5, z_bar - 0.75, z_bar + 0.01)

    # engraved border, pockets for the stars and moons, groove for the clasp
    lid -= Pos(0, 0, H - FRAME_DEEP) * extrude(frame_sketch(), FRAME_DEEP + 1)
    for _, kind, x, y, flipped in inlays():
        pocket = offset(inlay_sketch(kind, flipped), amount=INLAY_FIT)
        lid -= Pos(x, y, H - POCKET) * extrude(pocket, POCKET + 1)
    hw = CLASP_W / 2 + FIT
    lid -= box_between(CLASP_X - hw, CLASP_X + hw, STRAP_END - 2.4, STRAP_END - 0.3,
                       H - CLASP_NUB - 0.15, H + 1)
    return lid


def make_inlay(kind, flipped=False):
    return extrude(inlay_sketch(kind, flipped), INLAY_T)


# ============================================================================
# PARTS: CLASP + BANDS
# ============================================================================
def make_clasp():
    """A C that slides on from the front: strap over the lid, plate down the front,
    hook under the base.  A ridge under the strap drops into a groove in the lid.
    It prints on its side, so the strap bends along its layers, not across them."""
    yf = -D / 2
    yo = yf - CLASP_T
    zu = H + 0.05                                    # underside of the strap
    zt = zu + STRAP_T
    ye = STRAP_END
    zh = CLASP_HOOK_T + 0.1                          # top of the hook
    n = CLASP_NUB
    pts = [(yo, 0.1), (yo, zt - 1.0), (yo + 1.0, zt), (ye, zt), (ye, zu), (ye - 0.5, zu),
           (ye - 0.9, zu - n), (ye - 1.6, zu - n), (ye - 2.2, zu), (yf - 0.1, zu),
           (yf - 0.1, zh), (yf + CLASP_HOOK_L, zh), (yf + CLASP_HOOK_L, 0.1)]
    hw = CLASP_W / 2
    clasp = yz_prism(pts, CLASP_X - hw, CLASP_X + hw)

    # bevel the two bottom corners (also what lets it print on its side)
    c = CLASP_CH
    for s in (-1, 1):
        tri = [(CLASP_X + s * (hw + 2), c + 2), (CLASP_X + s * (hw + 2), -2), (CLASP_X + s * (hw - c - 2), -2)]
        clasp -= xz_prism(tri, yo - 3, yf + CLASP_HOOK_L + 1)

    # line where the strap meets the plate
    clasp -= yz_prism([(yo - 0.01, Z_LID - 0.5), (yo + 0.5, Z_LID), (yo - 0.01, Z_LID + 0.5)],
                      CLASP_X - hw - 1, CLASP_X + hw + 1)

    # crescent moon: every side slopes at 45 deg, so it needs no supports either
    r, h = MOON_R, MOON_RELIEF
    moon = Cone(r, r - h, h, align=(C, C, MIN))
    moon -= Pos(0.42 * r, 0.3 * r, -0.01) * Cone(0.8 * r, 0.8 * r + h + 0.02, h + 0.02, align=(C, C, MIN))
    clasp += Pos(CLASP_X - 1.0, yo + 0.01, 19.0) * Rot(90, 0, 0) * moon
    return clasp


def make_band(y=0.0):
    band = xz_prism(band_pts(BAND_T - BAND_DEEP, -BAND_DEEP), y - BAND_W / 2, y + BAND_W / 2)
    return band & box_between(XH - 40, XH, y - BAND_W, y + BAND_W, 0.0, SPINE_H + 5)


# ============================================================================
# REFERENCE MODELS (fit checking and the preview only - not printed)
# ============================================================================
def make_pi(pi):
    def blk(x0, x1, y0, y1, z0, z1):          # box given in Pi board coordinates
        (cx0, cy0), (cx1, cy1) = pi_xy(x0, y0), pi_xy(x1, y1)
        return box_between(cx0, cx1, cy0, cy1, PI_TOP + z0, PI_TOP + z1)
    cx, cy = pi_xy(PI_L / 2, PI_W / 2)
    parts = [Pos(cx, cy, PI_Z) * extrude(RectangleRounded(PI_L, PI_W, 3.0), PI_T)]   # PCB
    for yp in pi["usb"]:                                             # USB-A stacks
        parts.append(blk(PI_L - 14.4, PI_L + 3.0, yp - 6.6, yp + 6.6, 0, 16.0))
    eth, usbc, av = pi["eth"], pi["usbc"], pi["av"]
    parts.append(blk(PI_L - 18.2, PI_L + 3.0, eth - 8.0, eth + 8.0, 0, 13.5))       # Ethernet
    parts.append(blk(usbc - 4.5, usbc + 4.5, -1.6, 6.0, 0, 3.2))    # USB-C
    for xp in pi["hdmi"]:
        parts.append(blk(xp - 3.3, xp + 3.3, -1.6, 6.0, 0, pi["hdmi_h"]))   # micro-HDMI
    if av is not None:
        parts.append(blk(av - 3.0, av + 3.0, 0.0, 12.0, 0, 6.0))    # AV jack body
        jx, jy = pi_xy(av, 0)
        parts.append(cyl_y(jx, PI_TOP + 3.0, 3.0, jy - 2.7, jy))    # ... and its barrel
    else:                                                            # a Pi 5's two camera sockets
        for xp in (48.7, 54.9):
            parts.append(blk(xp - 1.6, xp + 1.6, 0.7, 16.2, 0, 4.1))
        parts.append(blk(0.4, 3.0, 16.1, 20.8, 0, 4.1))             # and its power button, on the
        parts.append(blk(-0.45, 0.4, 17.4, 19.5, 0.6, 2.7))         # microSD end (measured off the drawing)
    parts.append(blk(7.2, 57.8, 50.0, 55.0, 0, 8.5))                # GPIO header
    sd, sd_out = pi["sd"]
    parts.append(blk(-sd_out, 12.0, sd - 6.0, sd + 6.0, -PI_T - 1.5, -PI_T))   # microSD + card
    return union(parts)


def make_fan():
    """30 mm fan standing on its shelf against the back wall (frame and hub only)."""
    frame = RectangleRounded(FAN_SIZE, FAN_SIZE, 2.5) - Circle(FAN_SIZE / 2 - 1.0)
    fan = extrude(frame, FAN_T) + Pos(0, 0, 0.5) * Cylinder(8.0, FAN_T - 1.0, align=(C, C, MIN))
    return Pos(FAN_X, FAN_Y1, FAN_Z0 + FAN_SIZE / 2) * Rot(90, 0, 0) * fan


def make_button():
    """Generic 12 mm momentary push button: 15 mm bezel outside, M12 body,
    14 mm hex nut inside, ~27 mm behind the outer wall face incl. terminals."""
    yo = PAGE_Y
    head = cyl_y(SWITCH_X, SWITCH_Z, 7.5, yo, yo + 2.5)
    body = cyl_y(SWITCH_X, SWITCH_Z, 5.9, yo - 21.0, yo)
    nut = cyl_y(SWITCH_X, SWITCH_Z, 8.1, yo - WALL - 3.0, yo - WALL)   # across corners
    pins = cyl_y(SWITCH_X, SWITCH_Z, 4.0, yo - 27.0, yo - 21.0)
    return union([head, body, nut, pins])


def make_hardware():
    """Feet and the heads of the three lid screws (preview only)."""
    feet = [Pos(fx, fy, -3.5) * Cylinder(6.0, 3.5 + FOOT_RECESS, align=(C, C, MIN)) for fx, fy in FEET]
    heads = [Pos(x, y, CBORE - 2.2) * Cylinder(2.8, 2.2, align=(C, C, MIN)) for x, y in LID_SCREWS]
    return union(feet), union(heads)


# ============================================================================
# BUILD + EXPORT
# ============================================================================
INLAY_KINDS = ["star_big", "star_small", "moon_full", "moon_half", "moon_crescent"]


def build(model):
    """Every part of the case for one board (4 or 5)."""
    pi = PI_BOARDS[model]
    parts = {"base": make_base(pi), "lid": make_lid(), "pages": make_pages(pi),
             "clasp": make_clasp(), "band": make_band()}
    for kind in INLAY_KINDS:
        parts[kind] = make_inlay(kind)
    return parts


def to_print_orientation(parts):
    """Lay each part on the bed the way it should be printed."""
    turned = {
        "base": parts["base"],                              # as it stands
        "lid": Rot(180, 0, 0) * parts["lid"],               # face down
        "pages": Rot(180, 0, 0) * parts["pages"],           # upside-down
        "clasp": Rot(0, -90, 0) * parts["clasp"],           # on its side
        "band": Rot(90, 0, 0) * parts["band"],              # on its side
    }
    for kind in INLAY_KINDS:
        turned[kind] = parts[kind]                          # flat
    out = {}
    for name, shape in turned.items():
        bb = shape.bounding_box()
        out[name] = Pos(-(bb.min.X + bb.max.X) / 2, -(bb.min.Y + bb.max.Y) / 2, -bb.min.Z) * shape
    return out


NAVY, CREAM, GOLD, BLUE = (0.10, 0.13, 0.36), (0.93, 0.86, 0.68), (0.80, 0.62, 0.22), (0.66, 0.80, 0.88)
COLORS = {"base": NAVY, "lid": NAVY, "pages": CREAM, "clasp": GOLD, "band": GOLD,
          "star_big": GOLD, "star_small": GOLD, "moon_full": BLUE, "moon_half": BLUE,
          "moon_crescent": BLUE}

PER_BOARD = ("base", "pages")       # cut for one board; every other part fits both

# what goes on each plate: (part, copies).  One plate per filament colour.  A plate
# holding a part cut for one board is written once for each board (plate_1_navy_pi4)
PLATES = {
    "plate_1_navy": [("base", 1), ("lid", 1)],
    "plate_2_cream": [("pages", 1)],
    "plate_3_gold": [("clasp", 1), ("band", 3), ("star_big", 4), ("star_small", 2)],
    "plate_4_pale_blue": [("moon_full", 1), ("moon_half", 2), ("moon_crescent", 2)],
}

BED = 256.0              # Bambu Lab P2S build plate


def plate_layout(printable, items, gap=8.0, max_w=240.0):
    """Lay the parts out in rows, centred on the bed: [(label, part, x, y)] of centres."""
    rows, row, x = [], [], 0.0
    for name, copies in items:
        for i in range(copies):
            sz = printable[name].bounding_box().size
            if row and x + sz.X > max_w:
                rows.append(row)
                row, x = [], 0.0
            row.append((name if copies == 1 else f"{name}_{i + 1}", name, sz.X, sz.Y))
            x += sz.X + gap
    rows.append(row)
    depth = sum(max(r[3] for r in rw) for rw in rows) + gap * (len(rows) - 1)
    placed, y = [], BED / 2 + depth / 2
    for rw in rows:
        width = sum(r[2] for r in rw) + gap * (len(rw) - 1)
        row_d = max(r[3] for r in rw)
        x = BED / 2 - width / 2
        for label, name, sx, sy in rw:
            placed.append((label, name, x + sx / 2, y - row_d / 2))
            x += sx + gap
        y -= row_d + gap
    return placed


def write_plate(path, printable, items):
    """One 3MF holding the parts of one plate, laid out and in print orientation."""
    mesher = Mesher()
    for label, name, x, y in plate_layout(printable, items):
        placed = Pos(x, y, 0) * printable[name]
        placed.label = label
        placed.color = Color(*COLORS[name])
        mesher.add_shape(placed, linear_deflection=0.01, angular_deflection=0.1, part_number=label)
    mesher.write(str(path))


def reference_parts(model):
    refs = [(f"ref_raspberry_pi_{model}", make_pi(PI_BOARDS[model]), (0.1, 0.5, 0.2)),
            ("ref_fan", make_fan(), (0.2, 0.2, 0.22))]
    if SWITCH_HOLE_D > 0:
        refs.append(("ref_power_button", make_button(), (0.75, 0.75, 0.78)))
    return refs


def assembly(parts):
    """Every printed part in its assembled position: [(name, shape, colour key)]."""
    out = [(n, parts[n], n) for n in ("base", "lid", "pages", "clasp")]
    out += [(f"band_{i + 1}", make_band(y), "band") for i, y in enumerate(BAND_Y)]
    for label, kind, x, y, flipped in inlays():
        out.append((label, Pos(x, y, H - POCKET) * make_inlay(kind, flipped), kind))
    return out


def main():
    out = Path(__file__).resolve().parent
    for sub in ("stl", "step", "3mf"):
        (out / sub).mkdir(exist_ok=True)

    for n, model in enumerate(PI_BOARDS):
        tag = f"pi{model}"
        parts = build(model)
        printable = to_print_orientation(parts)

        # the base and the pages once for each board, the other parts once
        for name, shape in printable.items():
            if name not in PER_BOARD and n > 0:
                continue
            fname = f"{name}_{tag}" if name in PER_BOARD else name
            export_stl(shape, str(out / "stl" / f"{fname}.stl"), tolerance=0.01, angular_tolerance=0.1)
            bb = shape.bounding_box()
            print(f"{fname:14s} {bb.size.X:6.1f} x {bb.size.Y:6.1f} x {bb.size.Z:5.1f} mm  "
                  f"zmin={bb.min.Z:+.3f}  vol={shape.volume / 1000:6.2f} cm3  valid={shape.is_valid}")

        for plate, items in PLATES.items():
            if any(name in PER_BOARD for name, _ in items):
                write_plate(out / "3mf" / f"{plate}_{tag}.3mf", printable, items)
            elif n == 0:
                write_plate(out / "3mf" / f"{plate}.3mf", printable, items)

        # assembled STEP (for Fusion / FreeCAD / Onshape) + reference parts
        kids = []
        for name, shape, key in assembly(parts):
            shape.label = name
            shape.color = Color(*COLORS[key])
            kids.append(shape)
        for name, shape, col in reference_parts(model):
            shape.label = name
            shape.color = Color(*col)
            kids.append(shape)
        export_step(Compound(children=kids, label=f"grimoire_{tag}"),
                    str(out / "step" / f"grimoire_assembly_{tag}.step"))
    print("written to", out)


def board_arg(args):
    """The board after --board in args (4 when there is none)."""
    if "--board" in args:
        model = int(args[args.index("--board") + 1])
        if model not in PI_BOARDS:
            raise SystemExit(f"--board must be one of {list(PI_BOARDS)}")
        return model
    return 4


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--assembled":
        # assembled-position STLs for rendering and the website:
        #   uv run grimoire_case.py --assembled DIR [--board 4|5]
        dst = Path(sys.argv[2])
        model = board_arg(sys.argv[3:])
        dst.mkdir(parents=True, exist_ok=True)
        shapes = {name: shape for name, shape, _ in assembly(build(model))}
        for name, shape, _ in reference_parts(model):
            shapes[name] = shape
        shapes["ref_feet"], shapes["ref_screws"] = make_hardware()
        for name, shape in shapes.items():
            export_stl(shape, str(dst / f"{name}.stl"), tolerance=0.02, angular_tolerance=0.15)
        print("assembled STLs written to", dst)
    else:
        main()
