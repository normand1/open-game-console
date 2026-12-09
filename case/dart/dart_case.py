# /// script
# requires-python = ">=3.10"
# dependencies = ["build123d"]
# ///
"""
STAR DART - Raspberry Pi 4 Model B or Raspberry Pi 5 case: a purple dart with two cream stripes down its
back, a gold flash on one side, a black louvre each side of its nose and a blue button
in an eye-shaped hollow (parametric CAD source).

Regenerate every output file with:

    uv run dart_case.py

Printed parts (all print without supports):
    base      purple  floor, Pi posts, the fan's cradle, a groove for each louvre
    block     purple  the tall part over the Pi, with every socket opening and the
                      microSD card's.  Printed upside-down, standing on its flat top
    nose      purple  the sloped part in front of it, with the button's hollow.  Printed
                      upside-down and tipped, so that its sloped top lies flat on the bed
    plate     purple  the bridge under the nose's top that the real push button sits in
    stripe_a..d cream two on the block, two on the nose.  Printed face down
    swoosh    gold    the flash and its three bars, one piece.  Printed face down
    louvre_r, louvre_l  black  one each side of the nose.  Printed lying flat
    cap       blue    the button you press.  Printed top down

Every part starts on the bed as one piece, and nothing leans for long while it stands
alone (../print_check.py makes both checks on the STL files).

The two boards have their sockets in different places, so the base and the block are
written once for each (base_pi4, block_pi4, base_pi5, block_pi5).  Every other part fits
both.

Coordinate frame of the assembled case (mm):
    X  across: USB / Ethernet at +X, the microSD card at -X
    Y  along: the tip of the nose at +Y, USB-C / HDMI / audio at -Y (the tail)
    Z  up, 0 = underside of the base
"""
import sys
from math import atan, cos, degrees, sin, sqrt
from pathlib import Path

from build123d import *

C, MIN, MAX = Align.CENTER, Align.MIN, Align.MAX

# ============================================================================
# PARAMETERS
# ============================================================================

# ---- the block over the Pi -----------------------------------------------------
HL = 50.2                # half-width of the block (along X)
WS = 34.5                # its tail face is this far behind the origin
H_B = 50.0               # its top
WALL = 2.4
ROOF_T = 2.6             # the top of block and nose: what each stands on while it prints
FAC_B = 10.0             # the 45 deg facet along each side of the block's top
FAC_TAIL = 6.0           # ... and along its tail
CORNER = 3.0             # the block's two tail corners are cut off this much
COLLAR = 1.2             # chamfer round the block's front edge, where it stands proud of the nose

# ---- the nose ------------------------------------------------------------------
Y_K = 36.0               # where the nose begins: its rear wall, just inside the block
OVER = 3.0               # the block's front edge reaches this far over the nose
SEAM = 0.3               # gap between the block's front edge and the nose under it
Y_T = 160.0              # the tip
W_T = 9.0                # half-width of the nose at the tip
H_T = 17.0               # height of its top there
P_T = 4.5                # half-width of the flat top panel at the tip
F_T = 4.5                # the facet across the tip, seen from above
BULK_T = 2.4             # the nose's rear wall, between the fan and the Pi

# ---- the base ------------------------------------------------------------------
FLOOR = 2.4
Z_RIM = 6.0              # top of the base = lower edge of block and nose
Z_DIP = 4.2              # the base dips to here under the back sockets, so a plug's moulding clears it
BASE_IN = 0.6            # the base stands this far inside the faces above it
BASE_WALL = 3.0
LIP_H = 1.6              # lips on the base, inside the walls, find the place of block and nose
FIT = 0.25               # generic clearance between printed parts
SLOTS_Y = (60.0, 70.0, 80.0, 90.0)   # air slots through the floor under the nose
SLOT_W = 3.0

# ---- Raspberry Pi 4 Model B and Raspberry Pi 5 (official mechanical drawings) ----
# Both boards are 85 x 56 mm with the same four holes.  Board coordinates, mm: x from
# the microSD end along the USB-C / HDMI edge, y from that edge.
PI_L, PI_W, PI_T = 85.0, 56.0, 1.5
PI_HOLES = [(3.5, 3.5), (61.5, 3.5), (3.5, 52.5), (61.5, 52.5)]   # 58 x 49
# Where the two differ (the Arcade Wedge's figures): socket centres, the height of a
# micro-HDMI socket, the middle of the processor, and the microSD card under the board
# (the middle of the card in y, and how far its end stands out past the board's edge).
PI_BOARDS = {
    4: {"name": "Raspberry Pi 4 Model B",
        "usb": (9.0, 27.0), "eth": 45.75,                  # the +X wall (y)
        "usbc": 11.2, "hdmi": (26.0, 39.5), "hdmi_h": 3.0, "av": 54.0,   # the tail (x)
        "soc": (29.25, 32.5), "sd": (28.0, 2.4)},
    5: {"name": "Raspberry Pi 5",
        "usb": (29.1, 47.0), "eth": 10.2,                  # Ethernet and USB change places
        "usbc": 11.2, "hdmi": (25.8, 39.2), "hdmi_h": 3.4, "av": None,   # no audio socket
        "soc": (33.1, 22.9), "sd": (27.7, 1.7)},           # both measured off the drawing:
                                                           # it gives no figure for either
}
PI_USB_OVERHANG = 3.0    # USB / Ethernet shells past the PCB edge
PI_LIFT = 1.0            # underside of the PCB above the top of the base
POST_D = 6.4
USB_FACE_INSET = 1.0     # USB faces sit this far inside the side wall's outer face
PORT_GAP = 0.4           # PCB port edge -> inner face of the tail wall
USB_HALF, ETH_HALF = 7.5, 8.4
USBC_HALF, HDMI_HALF, AV_HALF = 6.5, 5.8, 4.5    # half-widths of the openings in the tail
HDMI_ROOM = 2.5          # an HDMI opening's top is this far above its socket
BAY_MARGIN = 2.0         # the dip in the base reaches this far past the first and last tail opening
VENT_X, VENT_W, VENT_Z = (-30.0, -20.0, -10.0, 0.0, 10.0, 20.0, 30.0), 3.0, (28.0, 41.0)   # slots in the tail
# the microSD card's end is 9 mm inside the -X face (9.7 on a Pi 5): an opening there for
# a fingertip, through the block's wall and the base's, centred on the card and down to
# the floor
SD_W = 20.0              # its width (0 = no opening)
SD_TOP = 20.0            # its top, above the underside of the base
SD_R = 4.0               # its two upper corners are rounded this much

# ---- fasteners -----------------------------------------------------------------
M3_CLEAR = 3.4
M3_PILOT = 2.8           # M3 screws self-tap into printed plastic
M3_HEAD_D = 6.6
M25_CLEAR = 2.9
M25_PILOT = 2.15         # M2.5 screws self-tap too
BASE_GRIP = 2.6          # base left under the head of each base screw
BLOCK_SCREWS = [(-44.0, -28.7, "tail"), (-44.0, 30.0, "left"), (44.0, 30.0, "right")]   # base -> block
NOSE_SCREW_X = 34.0      # base -> nose: one each side, against the nose's rear wall ...
TIP_SCREW_Y = 147.0      # ... and one near the tip
BOSS_L, BOSS_D, BOSS_H = 7.6, 6.8, 7.0           # blocks inside the walls the screws thread into
NOSE_WEDGE = 1.7         # how steep the top of the nose's two blocks is (the nose prints tipped)
FOOT_D, FOOT_RECESS = 12.4, 0.8                  # stick-on 12 mm rubber feet
FEET = [(-38.0, -22.0), (38.0, -22.0), (-14.0, 110.0), (14.0, 110.0)]

# ---- fan: CanaKit Raspberry Pi Fan (RSP-FAN, 30 x 30 mm), upright behind the nose's rear wall
FAN_SIZE = 30.0
FAN_T = 7.0              # frame thickness of the reference model
FAN_T_MAX = 7.6          # thickest fan the cradle takes
FAN_SLOT = FAN_T_MAX + 0.2
FAN_FIT = 0.2            # side clearance
FAN_GRIP = 0.25          # two ridges that pinch the fan so it cannot rattle
FAN_X = -8.0             # its middle: in line with the processor, 1.6 mm off a Pi 4's, 2.3 off a Pi 5's
FAN_HOLE = 28.0          # the opening in the rear wall behind it
CRADLE_H, CRADLE_T = 12.0, 2.0
WIRE_X, WIRE_W, WIRE_Z = 14.0, 6.0, 14.0         # notch in the rear wall for the leads of fan and button

# ---- power button: 12 mm momentary push button under a printed cap --------------
SWITCH_HOLE_D = 12.4     # hole for an M12-thread panel button (0 = no button: the cap is a dummy)
BTN_X, BTN_Y = 20.5, 59.0                        # middle of the button, seen from above
BTN_SEAT = 7.4           # the button's rim sits this far under the nose's top face
BTN_HEAD = 2.6           # top of the button's plunger above the face its rim sits on.  MEASURE YOURS
CAP_D = 17.2             # the cap
CAP_UP = 1.6             # how far it stands out of the nose
CAP_RISE = 1.0           # how far it can lift before the nose stops it (so a taller plunger is not held down)
HOLE_LIP, FLARE, FLANGE_T = 0.8, 1.2, 0.8        # the 45 deg shoulder that keeps the cap in
PUSH_D = 8.0             # the stub under the cap that presses the plunger
TUBE_T = 2.0             # wall of the tube the cap moves in
PLATE_T = 3.4            # the bridge the button is fixed in
PLATE_SCREW = 13.5       # its two M3 screws, this far each side of the button
BTN_RELIEF = (9.0, 1.4)  # a hollow in the floor under the button's leads: radius, depth
EYE_L, EYE_W, EYE_DEPTH = 17.0, 9.6, 1.4         # the eye-shaped hollow: half-length, half-width, depth
BEZEL = 1.2              # ring of the nose left round the cap

# ---- the stripes, the flash and the louvres --------------------------------------
STRIPE_W, STRIPE_GAP = 9.0, 6.0
STRIPE_TAIL_X, STRIPE_TIP_X = -22.0, 0.0         # middle of the outer stripe at the tail, and at the tip
STRIPE_EDGE = 1.0        # purple left between a stripe and the edge of the top
POCKET = 1.2             # depth of the beds the stripes and the flash lie in, and their thickness
INLAY_FIT = 0.15         # gap all round each
STEM_D, STEM_L = 4.4, 3.0                        # pegs on their backs that the M2.5 screws go into
PAD_D, WEB = 8.3, 2.0    # the thicker place round each peg, and what is left under the screw's head
BLOCK_STEMS_Y = (-18.0, 28.0)
NOSE_STEMS_Y = ((60.0, 100.0, 138.0), (66.0, 104.0))   # outer stripe, inner stripe
# the flash, drawn on the nose's +X wall: (mm along the wall from its rear end, height)
GOLD_SWOOSH = [(64.0, 11.0), (28.8, 11.93), (2.9, 28.43), (2.9, 35.9), (29.9, 18.7), (58.0, 17.96)]
GOLD_SPINE = [(0.6, 9.6), (2.9, 9.6)]           # the strip that joins them, hidden under the block's front edge: (its two edges)
GOLD_BARS = [(9.6, 12.2), (14.1, 16.7), (18.6, 21.2)]                  # the three bars: (bottom, top)
GOLD_BAR_GAP = 2.6       # purple between each bar's end and the flash
GOLD_STEMS = [(46.0, 15.56), (13.0, 26.5)]
GOLD_SHEAR = 1.25        # the lower edges of the flash's bed climb this many mm for each mm of depth
LV_S0, LV_S1 = 68.0, 118.0                       # each louvre's opening, mm along the wall
WIN_DROP = 3.4           # wall left between the opening and the edge of the facet above it
LV_T, LV_GAP, LV_LAP = 2.4, 0.2, 2.5             # louvre: thickness, gap to the wall, how far it reaches past the opening
LV_TOP = 1.6             # its top edge is this far under the facet's edge
GROOVE_Z = 2.6           # floor of the groove in the base that its foot stands in
BLADE, BLADE_PITCH = 1.3, 2.8

# ============================================================================
# DERIVED GEOMETRY
# ============================================================================
Q = 1.0 / sqrt(2.0)
Z_BOX0 = Z_RIM + 0.05                            # underside of block and nose
Y_F = Y_K + OVER                                 # the block's front edge
W_K = HL - WALL - SEAM                           # half-width of the nose at its rear end
H_K = H_B - ROOF_T - SEAM                        # height of its top there
TAN_A = (H_K - H_T) / (Y_T - Y_K)                # slope of the nose's top
A_DEG = degrees(atan(TAN_A))
COS_A, SIN_A = cos(atan(TAN_A)), sin(atan(TAN_A))
TAN_B = (W_K - W_T) / (Y_T - Y_K)                # how fast the nose narrows, each side
COS_B, SIN_B = cos(atan(TAN_B)), sin(atan(TAN_B))
P_K = HL + H_B - FAC_B - (WALL + SEAM) / Q - H_K   # half-width of the nose's top panel at its rear end
N_T = (0.0, SIN_A, COS_A)                        # which way the nose's top faces
STRIPE_SLOPE = (STRIPE_TIP_X - STRIPE_TAIL_X) / (Y_T + WS)

# Pi placement, not turned: microSD toward -X, USB / Ethernet out of the +X wall
PI_X0 = HL - USB_FACE_INSET - PI_USB_OVERHANG - PI_L
PI_Y0 = -(WS - WALL) + PORT_GAP
PI_Z = Z_RIM + PI_LIFT                           # underside of the PCB
PI_TOP = PI_Z + PI_T                             # top of the PCB (port heights are from here)

FAN_HW = FAN_SIZE / 2 + FAN_FIT
FAN_Y0 = Y_K + BULK_T + 0.2                      # back of the fan
FAN_Z0 = FLOOR                                   # it stands on the floor
NOSE_BOSS_Y = Y_K + BULK_T                       # the nose's two screw blocks start at its rear wall

HOLE_R = CAP_D / 2 + 0.3                         # the hole the cap shows through
TUBE_RI = HOLE_R + FLARE                         # bore of the tube under it
TUBE_R = TUBE_RI + TUBE_T
BEZ_R = HOLE_R + BEZEL
EYE_TURN = degrees(atan((P_K - P_T) * COS_A / (Y_T - F_T - Y_K)))   # the eye lies along the top's +X edge
SOCK_R = STEM_D / 2 + 0.25                       # the hole each peg goes in
SOCK_CONE = SOCK_R - M25_CLEAR / 2
PAD_END = POCKET + STEM_L + 0.3 + SOCK_CONE + WEB   # how far under the outer face each screw's head sits

# the frames things are drawn in
PANEL = Plane(origin=(0, Y_K, H_K), x_dir=(1, 0, 0), z_dir=N_T).location           # the nose's top: x across, y down the slope, z out
WALL_R = Plane(origin=(W_K, Y_K, 0), x_dir=(-SIN_B, COS_B, 0), z_dir=(COS_B, SIN_B, 0)).location   # its +X wall: x along, y up, z out
TOP_B = Pos(0, 0, H_B)                           # the block's top
GOLD_UP = (SIN_A * COS_B / sqrt((SIN_A * COS_B) ** 2 + COS_A ** 2), COS_A / sqrt((SIN_A * COS_B) ** 2 + COS_A ** 2))
EYE = PANEL * Pos(BTN_X, (BTN_Y - Y_K) / COS_A, 0) * Rot(0, 0, EYE_TURN)           # the button: x across the eye, y along it


def pi_xy(x, y):
    return (PI_X0 + x, PI_Y0 + y)


def back_openings(pi):
    """The openings in the tail as (centre in board x, half-width)."""
    ops = [(pi["usbc"], USBC_HALF)] + [(xp, HDMI_HALF) for xp in pi["hdmi"]]
    if pi["av"] is not None:
        ops.append((pi["av"], AV_HALF))
    return ops


def bay(pi):
    """Where the base dips under the tail's openings, (x0, x1): from the first opening to
    the last, and a little past each."""
    ops = back_openings(pi)
    return (min(PI_X0 + x - (h + BAY_MARGIN) for x, h in ops), max(PI_X0 + x + (h + BAY_MARGIN) for x, h in ops))


def usb_win(pi):
    """The one opening for both USB stacks and Ethernet, (y0, y1): from the first
    socket's opening to the last's."""
    ops = [(y, USB_HALF) for y in pi["usb"]] + [(pi["eth"], ETH_HALF)]
    return (min(PI_Y0 + y - h for y, h in ops), max(PI_Y0 + y + h for y, h in ops))


def sd_y(pi):
    """Middle of the microSD card, along Y."""
    return PI_Y0 + pi["sd"][0]


def top_z(y):
    """Height of the nose's top at y."""
    return H_K - (y - Y_K) * TAN_A


def panel_xy(x, y):
    """A point seen from above -> where it is on the nose's top, in that frame."""
    return (x, (y - Y_K) / COS_A)


def stripe_x(k, y):
    """Middle of stripe k (0 = outer, 1 = inner) at y."""
    return STRIPE_TAIL_X + k * (STRIPE_W + STRIPE_GAP) + STRIPE_SLOPE * (y + WS)


# ============================================================================
# HELPERS
# ============================================================================
def unit(v):
    n = sqrt(sum(c * c for c in v))
    return tuple(c / n for c in v)


def along(p, n, d):
    """Point p moved d mm along n."""
    return tuple(a + d * b for a, b in zip(p, n))


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def box_between(x0, x1, y0, y1, z0, z1):
    x0, x1 = sorted((x0, x1))
    y0, y1 = sorted((y0, y1))
    z0, z1 = sorted((z0, z1))
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def cyl_z(x, y, r, z0, z1):
    return Pos(x, y, min(z0, z1)) * Cylinder(r, abs(z1 - z0), align=(C, C, MIN))


def cyl_y(x, z, r, y0, y1):
    """Cylinder with its axis along Y."""
    return Pos(x, (y0 + y1) / 2, z) * Rot(90, 0, 0) * Cylinder(r, abs(y1 - y0))


def union(shapes):
    out = shapes[0]
    for s in shapes[1:]:
        out = out + s
    return out


def poly(pts):
    return Polygon(*pts, align=None)


def prism(pts, z0, z1):
    """Extrude a polygon drawn in the X-Y plane from z0 to z1."""
    return Pos(0, 0, min(z0, z1)) * extrude(poly(pts), abs(z1 - z0))


def xz_solid(sketch, y0, y1):
    """Extrude a sketch drawn in the X-Z plane from y0 to y1."""
    return extrude(Plane.XZ.offset(-(y0 + y1) / 2) * sketch, amount=abs(y1 - y0) / 2, both=True)


def xz_prism(pts, y0, y1):
    """Extrude a polygon drawn in the X-Z plane from y0 to y1."""
    return xz_solid(poly(pts), y0, y1)


def yz_prism(pts, x0, x1):
    """Extrude a polygon drawn in the Y-Z plane from x0 to x1."""
    return extrude(Plane.YZ.offset((x0 + x1) / 2) * poly(pts), amount=abs(x1 - x0) / 2, both=True)


def both_sides(shape):
    """The shape and its mirror image in the plane x = 0."""
    return shape + mirror(shape, about=Plane.YZ)


# ---- solids bounded by flat faces: the block and the nose -------------------------
BIG = 700.0


def behind(point, normal):
    """Everything behind a plane: a big block with one face on it."""
    return Plane(origin=point, z_dir=normal).location * (Pos(0, 0, -BIG / 2) * Box(BIG, BIG, BIG))


def faceted(planes):
    """The solid inside a list of (point, outward normal) faces."""
    out = None
    for p, n in planes:
        out = behind(p, n) if out is None else out & behind(p, n)
    return out


def nose_edge(s):
    """The edge of the nose's top panel on side s (+1 or -1): its two ends."""
    return (s * P_K, Y_K, H_K), (s * P_T, Y_T - F_T, top_z(Y_T - F_T))


def facet_normal(s):
    """The nose's facet on side s: it leaves the top panel's edge at 45 deg to the panel,
    which is 45 deg to the bed while the nose prints."""
    e0, e1 = nose_edge(s)
    out = unit(cross(unit(tuple(b - a for a, b in zip(e0, e1))), N_T))
    if out[0] * s < 0:
        out = tuple(-c for c in out)
    return unit(tuple(a + b for a, b in zip(N_T, out)))


def nose_planes(off=0.0, top_off=None, rear=Y_K, bottom=Z_BOX0):
    """Faces of the nose, moved `off` mm outward (the top by `top_off`).  The rear and
    the underside are put where asked."""
    t = off if top_off is None else top_off
    front = unit((0.0, SIN_A + COS_A, COS_A - SIN_A))                # the facet across the tip
    planes = [(along((0, Y_K, H_K), N_T, t), N_T),
              ((0, Y_T + off, 0), (0, 1, 0)),
              ((0, rear, 0), (0, -1, 0)),
              ((0, 0, bottom), (0, 0, -1)),
              (along((0, Y_T - F_T, top_z(Y_T - F_T)), front, off), front)]
    for s in (-1, 1):
        n = (s * COS_B, SIN_B, 0.0)
        planes.append((along((s * W_K, Y_K, 0), n, off), n))
        n = facet_normal(s)
        planes.append((along(nose_edge(s)[0], n, off), n))
    return planes


def block_planes(off=0.0, top_off=None, front=Y_F, bottom=Z_BOX0):
    """Faces of the block, moved `off` mm outward (the top by `top_off`)."""
    t = off if top_off is None else top_off
    planes = [((0, 0, H_B + t), (0, 0, 1)),
              ((0, -WS - off, 0), (0, -1, 0)),
              ((0, front, 0), (0, 1, 0)),
              ((0, 0, bottom), (0, 0, -1)),
              (along((0, -WS + FAC_TAIL, H_B), (0, -Q, Q), off), (0, -Q, Q))]
    for s in (-1, 1):
        planes.append(((s * (HL + off), 0, 0), (s, 0, 0)))
        planes.append((along((s * (HL - FAC_B), 0, H_B), (s * Q, 0, Q), off), (s * Q, 0, Q)))
        planes.append((along((s * (HL - CORNER), -WS, 0), (s * Q, -Q, 0), off), (s * Q, -Q, 0)))
    return planes


def collar_planes():
    """The chamfer round the block's front edge."""
    c = Y_F - COLLAR
    planes = [((0, c, H_B), (0, Q, Q))]
    for s in (-1, 1):
        planes.append(((s * HL, c, 0), (s * Q, Q, 0)))
        planes.append(((s * (HL - FAC_B), c, H_B), unit((s * Q, 1.0, Q))))
    return planes


def crease(s):
    """Height of the edge between the nose's side wall and the facet above it, s mm
    along the wall from its rear end."""
    n, e0 = facet_normal(1), nose_edge(1)[0]
    x, y = W_K - s * SIN_B, Y_K + s * COS_B
    return e0[2] - ((x - e0[0]) * n[0] + (y - e0[1]) * n[1]) / n[2]


def screw_block(x, y, side, z0, z1, grow=0.0):
    """Block against the tail wall or a side wall that one base screw threads into."""
    if side == "tail":
        yi = WS - WALL
        return box_between(x - BOSS_L / 2 - grow, x + BOSS_L / 2 + grow, -(yi - BOSS_D - grow), -(yi + 0.01), z0, z1)
    s, xi = (1 if side == "right" else -1), HL - WALL
    return box_between(s * (xi - BOSS_D - grow), s * (xi + 0.01), y - BOSS_L / 2 - grow, y + BOSS_L / 2 + grow, z0, z1)


def nose_block(s, z0, z1, grow=0.0):
    """Block against the nose's rear wall that one base screw threads into."""
    x, y = s * NOSE_SCREW_X, NOSE_BOSS_Y
    return box_between(x - BOSS_L / 2 - grow, x + BOSS_L / 2 + grow, y - 0.01, y + BOSS_D + grow, z0, z1)


def base_screws():
    """(x, y) of every screw from the base up into the block and the nose."""
    return ([(x, y) for x, y, _ in BLOCK_SCREWS]
            + [(s * NOSE_SCREW_X, NOSE_BOSS_Y + BOSS_D / 2) for s in (-1, 1)] + [(0.0, TIP_SCREW_Y)])


# ============================================================================
# SHARED: socket openings, and the beds of the stripes and the flash
# ============================================================================
def port_cutters(pi):
    """Every socket opening.  They run down to the block's lower edge: the block is
    lowered over a Pi that is already screwed down, and the base closes them.  Printed
    upside-down they are open at the top, so nothing bridges over them."""
    cuts = []
    zb = Z_BOX0 - 1.0
    y0, y1 = -WS - 2.0, -(WS - WALL) + 1.0              # through the tail wall
    x, _ = pi_xy(pi["usbc"], 0)                         # USB-C power
    cuts.append(box_between(x - USBC_HALF, x + USBC_HALF, y0, y1, zb, PI_TOP + 1.6 + 3.6))
    for xp in pi["hdmi"]:                               # 2x micro-HDMI
        x, _ = pi_xy(xp, 0)
        cuts.append(box_between(x - HDMI_HALF, x + HDMI_HALF, y0, y1, zb, PI_TOP + pi["hdmi_h"] + HDMI_ROOM))
    if pi["av"] is not None:                            # 3.5 mm AV jack: a Pi 4 has one
        x, _ = pi_xy(pi["av"], 0)
        cuts.append(box_between(x - AV_HALF, x + AV_HALF, y0, y1, zb, PI_TOP + 3.0))
        cuts.append(cyl_y(x, PI_TOP + 3.0, AV_HALF, y0, y1))
    # one opening for both USB stacks and Ethernet, through the +X wall
    w0, w1 = usb_win(pi)
    cuts.append(box_between(HL - WALL - 1.0, HL + 2.0, w0, w1, zb, PI_TOP + 16.6))
    return cuts


def sd_opening(pi, x0, x1, z0):
    """The opening for the microSD card through the -X side, from x0 to x1 and from z0 up
    to SD_TOP, its upper corners rounded.  In the block it is open at the lower edge,
    which is up while the block prints, and in the base at the top: nothing bridges."""
    yc = sd_y(pi)
    h, r = SD_W / 2, min(SD_R, SD_W / 2, SD_TOP - z0)
    out = box_between(x0, x1, yc - h, yc + h, z0, SD_TOP - r)
    if r > 0:
        out += box_between(x0, x1, yc - h + r, yc + h - r, z0, SD_TOP)
        for s in (-1, 1):
            out += Pos((x0 + x1) / 2, yc + s * (h - r), SD_TOP - r) * Rot(0, 90, 0) * Cylinder(r, x1 - x0)
    return out


def panel_sketch(inset=0.0):
    """The nose's flat top, in its own frame."""
    lp = (Y_T - F_T - Y_K) / COS_A
    sk = poly([(-P_K, 0), (P_K, 0), (P_T, lp), (-P_T, lp)])
    return offset(sk, amount=-inset, kind=Kind.INTERSECTION) if inset else sk


STRIPES = {"stripe_a": ("block", 0), "stripe_b": ("block", 1), "stripe_c": ("nose", 0), "stripe_d": ("nose", 1)}


def stripe_frame(where):
    return TOP_B if where == "block" else PANEL


def stripe_sketch(where, k, shrink=0.0):
    """Outline of stripe k on the block or on the nose, in that top's frame.  Seen from
    above the two lengths of a stripe are one straight band."""
    to = (lambda x, y: (x, y)) if where == "block" else panel_xy
    y0, y1 = (-WS + FAC_TAIL + STRIPE_EDGE, Y_F - COLLAR - STRIPE_EDGE) if where == "block" else (Y_F + 0.5, Y_T + 5.0)
    h = STRIPE_W / 2
    sk = poly([to(stripe_x(k, y0) - h, y0), to(stripe_x(k, y0) + h, y0), to(stripe_x(k, y1) + h, y1), to(stripe_x(k, y1) - h, y1)])
    if where == "nose":
        sk = sk & panel_sketch(STRIPE_EDGE)             # the nose's top narrows: its edges cut the stripes short
    return offset(sk, amount=-shrink, kind=Kind.INTERSECTION) if shrink else sk


def stripe_stems(where, k):
    """Where the pegs on the back of a stripe are, in its frame."""
    if where == "block":
        return [(stripe_x(k, y), y) for y in BLOCK_STEMS_Y]
    return [panel_xy(stripe_x(k, y), y) for y in NOSE_STEMS_Y[k]]


# The next five are drawn in the frame of the face they belong to: x and y on the face,
# z out of it, the face itself at z = 0.
def socket(x, y):
    """The hole a peg goes in, and the M2.5 screw's hole beyond it.  The cone between
    them prints where a flat step would not."""
    d0 = POCKET + STEM_L + 0.3
    return (Pos(x, y, -d0) * Cylinder(SOCK_R, d0 + 0.5, align=(C, C, MIN))
            + Pos(x, y, -d0 - SOCK_CONE) * Cone(M25_CLEAR / 2, SOCK_R, SOCK_CONE, align=(C, C, MIN))
            + Pos(x, y, -PAD_END - 1.0) * Cylinder(M25_CLEAR / 2, PAD_END - d0 + 1.0, align=(C, C, MIN)))


def round_pad(x, y):
    """The thicker place round a peg, under a top."""
    return Pos(x, y, -PAD_END) * Cylinder(PAD_D / 2, PAD_END - ROOF_T + 0.01, align=(C, C, MIN))


def wedge_pad(x, y):
    """The same on the inside of an upright wall: square, with a sloped top so it prints."""
    h = PAD_D / 2
    return (box_between(x - h, x + h, y - h, y + h, -PAD_END, -WALL + 0.01)
            + yz_prism([(y + h, -WALL + 0.01), (y + h, -PAD_END), (y + h + PAD_END - WALL, -WALL + 0.01)], x - h, x + h))


def stem(x, y):
    """A peg on the back of a stripe or the flash, with the hole an M2.5 screw cuts its thread in."""
    peg = Pos(x, y, -POCKET - STEM_L) * Cylinder(STEM_D / 2, STEM_L + 0.01, align=(C, C, MIN))
    return peg - Pos(x, y, -POCKET - STEM_L - 0.01) * Cylinder(M25_PILOT / 2, STEM_L - 0.1, align=(C, C, MIN))


def sheared(sketch, depth, lift):
    """A shape drawn on the nose's wall, from `depth` mm inside the wall's face to `lift`
    mm outside it.  Going in, its lower edges climb a little steeper than 45 deg: in
    the wall they are the edges of a bed that face the plate while the nose prints, and
    on the flash they match."""
    ux, uy = GOLD_UP[0] * GOLD_SHEAR, GOLD_UP[1] * GOLD_SHEAR
    straight = Pos(0, 0, -depth) * extrude(sketch, depth + lift)
    slant = extrude(Pos(-ux * lift, -uy * lift, lift) * sketch, amount=(depth + lift) * sqrt(1.0 + GOLD_SHEAR ** 2),
                    dir=(ux, uy, -1.0))
    return straight & slant


def inset(pts, d):
    """A polygon given anticlockwise, every side moved d mm inward."""
    lines = []
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        n = sqrt((x1 - x0) ** 2 + (y1 - y0) ** 2)
        nx, ny = -(y1 - y0) / n, (x1 - x0) / n
        lines.append((x0 + d * nx, y0 + d * ny, x1 - x0, y1 - y0))
    out = []
    for (ax, ay, adx, ady), (bx, by, bdx, bdy) in zip(lines[-1:] + lines[:-1], lines):
        t = ((bx - ax) * bdy - (by - ay) * bdx) / (adx * bdy - ady * bdx)
        out.append((ax + t * adx, ay + t * ady))
    return out


def gold_sketch(shrink=0.0):
    """The flash, its three bars and the strip that joins them, on the nose's +X wall:
    one outline, anticlockwise from the foot of the strip."""
    (s2, z2), (s3, z3), (s4, z4) = GOLD_SWOOSH[2], GOLD_SWOOSH[3], GOLD_SWOOSH[4]
    climb = (z3 - z4) / (s4 - s3)
    sa, sb = GOLD_SPINE[0][0], GOLD_SPINE[1][0]
    end = lambda z: s2 + (z2 - z) / climb - GOLD_BAR_GAP    # each bar ends on a slant, like the flash above it
    pts = [(sa, GOLD_BARS[0][0])]
    for z0, z1 in GOLD_BARS:
        pts += [(sb, z0), (end(z0), z0), (end(z1), z1), (sb, z1)]
    del pts[1]                                              # the first bar's foot is the strip's foot
    pts += [(sb, z2 - (sb - s2) * climb), GOLD_SWOOSH[1], GOLD_SWOOSH[0], GOLD_SWOOSH[5], GOLD_SWOOSH[4],
            (s3, z3), (sa, z3)]
    return poly(inset(pts, shrink) if shrink else pts)


def louvre_window():
    """The opening in the nose's +X wall, in the wall's frame.  It runs down to the
    wall's lower edge."""
    pts = [(LV_S0, 0.0), (LV_S1, 0.0), (LV_S1, crease(LV_S1) - WIN_DROP), (LV_S0, crease(LV_S0) - WIN_DROP)]
    return prism(pts, -WALL - 1.5, 1.0)


# ============================================================================
# PART: BASE
# ============================================================================
def plan_block(i):
    """Outline of the block seen from above, moved i mm inward."""
    k, c = i * (sqrt(2.0) - 1.0), CORNER
    return [(-HL + c + k, -WS + i), (HL - c - k, -WS + i), (HL - i, -WS + c + k), (HL - i, Y_F - i),
            (-HL + i, Y_F - i), (-HL + i, -WS + c + k)]


def plan_nose(i):
    """Outline of the nose seen from above, moved i mm inward."""
    y0, y1 = Y_K - 2.0, Y_T - i
    xs = lambda y: W_K - i / COS_B - TAN_B * (y - Y_K)
    return [(-xs(y0), y0), (xs(y0), y0), (xs(y1), y1), (-xs(y1), y1)]


def plan(i):
    return poly(plan_block(i)) + poly(plan_nose(i))


def make_base(pi):
    g = BASE_IN + BASE_WALL
    base = extrude(plan(BASE_IN), Z_RIM)
    base = chamfer(base.edges().group_by(Axis.Z)[0], 1.0)
    base -= Pos(0, 0, FLOOR) * extrude(plan(g), Z_RIM)

    add = []
    # solid under every block a base screw threads into
    for x, y, side in BLOCK_SCREWS:
        add.append(screw_block(x, y, side, FLOOR - 0.01, Z_RIM, grow=0.6))
    for s in (-1, 1):
        add.append(nose_block(s, FLOOR - 0.01, Z_RIM, grow=0.6))
    add.append(cyl_z(0, TIP_SCREW_Y, 5.0, FLOOR - 0.01, Z_RIM))

    # a low wall under the nose's rear wall, so the air goes through the fan and not
    # under it.  The fan stands in the gap
    ya = NOSE_BOSS_Y
    add.append(box_between(-HL, HL, Y_K, ya, FLOOR - 0.01, Z_RIM)
               - box_between(FAN_X - FAN_HOLE / 2, FAN_X + FAN_HOLE / 2, Y_K - 1, ya + 1, FLOOR, Z_RIM + 1))

    # the fan's cradle: an end wall and a short return each side.  Two ridges pinch it
    x0, x1, yf, z1 = FAN_X - FAN_HW, FAN_X + FAN_HW, FAN_Y0 + FAN_SLOT, FLOOR + CRADLE_H
    for s, x in ((-1, x0), (1, x1)):
        add.append(box_between(x, x + s * CRADLE_T, ya - 0.01, yf + CRADLE_T, FLOOR - 0.01, Z_RIM))
        add.append(box_between(x, x + s * CRADLE_T, ya + FIT, yf + CRADLE_T, Z_RIM - 0.01, z1))      # clear of the nose's rear wall
        add.append(box_between(x - s * 6.0, x + s * CRADLE_T, yf, yf + CRADLE_T, FLOOR - 0.01, z1))
        g2 = FAN_GRIP
        add.append(xz_prism([(x + s * 0.01, z1 - 0.2), (x - s * g2, z1 - 1.2), (x - s * g2, FLOOR + 3.0), (x + s * 0.01, FLOOR + 3.0 - g2)],
                            FAN_Y0 + 3.0, FAN_Y0 + 4.2))

    # a lip inside the block's -X wall, and one inside each wall of the nose
    add.append(box_between(-HL + WALL + FIT, -HL + g + 0.01, -24.5, 25.4, Z_RIM - 0.01, Z_RIM + LIP_H))
    add.append(both_sides(WALL_R * box_between(8.0, 36.0, Z_RIM - 0.01, Z_RIM + LIP_H, -g - 0.01, -WALL - FIT)))

    # each louvre stands in a groove just inside the nose's wall: thicken the rim for it
    o0 = -(WALL + LV_GAP + LV_T + 0.2)
    add.append(both_sides(WALL_R * box_between(LV_S0 - LV_LAP - 2.2, LV_S1 + LV_LAP + 2.2, FLOOR - 0.01, Z_RIM, o0 - 2.0, -BASE_IN - 0.01)))

    # a sill under the USB and Ethernet sockets: it fills the foot of the block's opening
    w0, w1 = usb_win(pi)
    add.append(box_between(HL - WALL + 0.1, HL, w0 + FIT, w1 - FIT, Z_RIM - 0.01, PI_TOP - 0.5))

    # Pi standoffs
    for hx, hy in PI_HOLES:
        x, y = pi_xy(hx, hy)
        add.append(cyl_z(x, y, POST_D / 2, FLOOR - 0.01, PI_Z))

    base += union(add) & extrude(plan(BASE_IN), PI_Z + CRADLE_H + 5.0)

    base -= both_sides(WALL_R * box_between(LV_S0 - LV_LAP - 0.2, LV_S1 + LV_LAP + 0.2, GROOVE_Z, Z_RIM + 2.0, o0, -(WALL + LV_GAP) + 0.2))
    if SD_W > 0:                                         # the microSD card's opening: wall and lip, down to the floor
        base -= sd_opening(pi, -HL - 1.0, -(HL - g) + 0.5, FLOOR)
    for hx, hy in PI_HOLES:
        x, y = pi_xy(hx, hy)
        base -= cyl_z(x, y, M25_PILOT / 2, PI_Z - 5.0, PI_Z + 0.1)

    # under the back sockets the moulding of a plug wants to be: dip the base there,
    # with a slope at each end
    (x0, x1), rise = bay(pi), Z_RIM + 1 - Z_DIP
    base -= xz_prism([(x0, Z_DIP), (x1, Z_DIP), (x1 + rise, Z_RIM + 1), (x0 - rise, Z_RIM + 1)],
                     -WS - 1, -(WS - g) + 0.5)

    # screws up into block and nose: clearance hole, and a deep recess for the pan head
    for x, y in base_screws():
        base -= cyl_z(x, y, M3_CLEAR / 2, -1, Z_RIM + 1)
        base -= cyl_z(x, y, M3_HEAD_D / 2, -0.01, Z_RIM - BASE_GRIP)

    # air slots through the floor under the nose, a rib left down the middle
    for y in SLOTS_Y:
        hl = W_K - TAN_B * (y - Y_K) - 12.0
        base -= both_sides(box_between(3.0, hl, y - SLOT_W / 2, y + SLOT_W / 2, -1, FLOOR + 1))

    # room for the button's leads to turn: a shallow hollow in the floor where its axis meets it
    t = (top_z(BTN_Y) - FLOOR) / COS_A
    base -= cyl_z(BTN_X, BTN_Y - t * SIN_A, BTN_RELIEF[0], FLOOR - BTN_RELIEF[1], FLOOR + 1)

    for fx, fy in FEET:
        base -= cyl_z(fx, fy, FOOT_D / 2, -0.01, FOOT_RECESS)
    return base


# ============================================================================
# PART: BLOCK
# ============================================================================
def make_block(pi):
    outer = faceted(block_planes() + collar_planes())
    block = outer - faceted(block_planes(-WALL, -ROOF_T, front=Y_K + 0.01, bottom=-5.0))
    # its front edge closes down onto the nose, all the way round
    block -= faceted(nose_planes(SEAM, rear=Y_K, bottom=-5.0))

    # The block prints upside-down.  Whatever stands out inside it is sloped at 45 deg
    # on the side that faces up in use, which is the side that faces the bed in print.
    add = []
    z1 = Z_BOX0 + BOSS_H
    yi, xi, h = WS - WALL, HL - WALL, BOSS_L / 2
    for x, y, side in BLOCK_SCREWS:                      # blocks the base screws thread into
        add.append(screw_block(x, y, side, Z_BOX0, z1))
        if side == "tail":
            add.append(yz_prism([(-(yi + 0.01), z1 - 0.5), (-(yi - BOSS_D), z1 - 0.5), (-(yi - BOSS_D), z1),
                                 (-(yi + 0.01), z1 + BOSS_D + 0.01)], x - h, x + h))
        else:
            s = 1 if side == "right" else -1
            add.append(xz_prism([(s * (xi + 0.01), z1 - 0.5), (s * (xi - BOSS_D), z1 - 0.5), (s * (xi - BOSS_D), z1),
                                 (s * (xi + 0.01), z1 + BOSS_D + 0.01)], y - h, y + h))
    for k in (0, 1):                                     # thicker round each stripe's pegs
        add += [TOP_B * round_pad(x, y) for x, y in stripe_stems("block", k)]
    block += union(add) & outer

    for x, y, _ in BLOCK_SCREWS:
        block -= cyl_z(x, y, M3_PILOT / 2, Z_BOX0 - 0.01, z1 - 0.6)
    for k in (0, 1):                                     # the stripes' beds, in the face the block prints on
        block -= TOP_B * (Pos(0, 0, -POCKET) * extrude(stripe_sketch("block", k), POCKET + 0.5))
        for x, y in stripe_stems("block", k):
            block -= TOP_B * socket(x, y)
    for c in port_cutters(pi):
        block -= c
    if SD_W > 0:                                         # the microSD card's opening, open at the lower edge
        block -= sd_opening(pi, -HL - 1.0, -(HL - WALL) + 1.0, Z_BOX0 - 1.0)
    for x in VENT_X:                                     # upright slots in the tail, for the air to leave by
        block -= box_between(x - VENT_W / 2, x + VENT_W / 2, -WS - 1, -WS + WALL + 1, VENT_Z[0], VENT_Z[1])
    return block


# ============================================================================
# PART: NOSE
# ============================================================================
def eye_pockets():
    """The two corners of the eye, either side of the ring round the cap, in the
    button's frame.  Every side slopes at 45 deg, so their floors print as short
    bridges.  The ring is wider than the eye, so it joins the nose's top at both sides
    and the nose still starts on the bed as one piece."""
    r, d = (EYE_L ** 2 + EYE_W ** 2) / (2 * EYE_W), EYE_DEPTH
    lens = None
    for s in (-1, 1):
        c = Pos(s * (r - EYE_W), 0, -d) * Cone(r - d, r + 1.0, d + 1.0, align=(C, C, MIN))
        lens = c if lens is None else lens & c
    return lens - Pos(0, 0, -d - 0.01) * Cone(BEZ_R + d + 0.01, BEZ_R - 1.0, d + 1.01, align=(C, C, MIN))


def cap_hole():
    """The hole the cap shows through, the 45 deg shoulder under it, and the tube's bore."""
    return (Pos(0, 0, -HOLE_LIP) * Cylinder(HOLE_R, HOLE_LIP + 1.0, align=(C, C, MIN))
            + Pos(0, 0, -HOLE_LIP - FLARE) * Cone(TUBE_RI, HOLE_R, FLARE, align=(C, C, MIN))
            + Pos(0, 0, -BTN_SEAT - 0.5) * Cylinder(TUBE_RI, BTN_SEAT + 0.5 - HOLE_LIP - FLARE + 0.01, align=(C, C, MIN)))


def make_nose():
    outer = faceted(nose_planes())
    # the rear wall is what is left between Y_K and where the hollow starts
    nose = outer - faceted(nose_planes(-WALL, -ROOF_T, rear=Y_K + BULK_T, bottom=-5.0))

    # The nose prints upside-down and tipped, its top flat on the bed.  What hangs from
    # the top is drawn square to it, so it prints upright.
    add = []
    add.append(EYE * (Pos(0, 0, -BTN_SEAT) * Cylinder(TUBE_R, BTN_SEAT - ROOF_T + 0.01, align=(C, C, MIN))))
    for s in (-1, 1):                                    # two posts the button's plate screws to
        add.append(EYE * (Pos(0, s * PLATE_SCREW, -BTN_SEAT) * Cylinder(3.5, BTN_SEAT - ROOF_T + 0.01, align=(C, C, MIN))))
    for k in (0, 1):
        add += [PANEL * round_pad(x, y) for x, y in stripe_stems("nose", k)]
    add += [WALL_R * wedge_pad(s, z) for s, z in GOLD_STEMS]

    # a fin over the fan, so it cannot climb out of its cradle
    ym = FAN_Y0 + FAN_T_MAX / 2
    add.append(box_between(FAN_X - 5.0, FAN_X + 5.0, ym - 1.2, ym + 1.2, FAN_Z0 + FAN_SIZE + 0.5, H_B))

    # blocks the base screws thread into: two against the rear wall, a post near the tip
    z1 = Z_BOX0 + BOSS_H
    yb = NOSE_BOSS_Y
    for s in (-1, 1):
        x = s * NOSE_SCREW_X
        add.append(nose_block(s, Z_BOX0, z1))
        add.append(yz_prism([(yb - 0.01, z1 - 0.5), (yb + BOSS_D, z1 - 0.5), (yb + BOSS_D, z1),
                             (yb - 0.01, z1 + BOSS_D * NOSE_WEDGE)], x - BOSS_L / 2, x + BOSS_L / 2))
    add.append(cyl_z(0, TIP_SCREW_Y, 3.8, Z_BOX0, H_B))
    nose += union(add) & outer

    for x, y in base_screws()[len(BLOCK_SCREWS):]:
        nose -= cyl_z(x, y, M3_PILOT / 2, Z_BOX0 - 0.01, z1 - 0.6)

    # the button: its hollow, the hole for the cap, the plate's two screws
    nose -= EYE * eye_pockets()
    nose -= EYE * cap_hole()
    for s in (-1, 1):
        nose -= EYE * (Pos(0, s * PLATE_SCREW, -BTN_SEAT - 0.01) * Cylinder(M3_PILOT / 2, 5.0, align=(C, C, MIN)))

    # the stripes' beds, in the face the nose prints on
    for k in (0, 1):
        nose -= PANEL * (Pos(0, 0, -POCKET) * extrude(stripe_sketch("nose", k), POCKET + 0.5))
        for x, y in stripe_stems("nose", k):
            nose -= PANEL * socket(x, y)

    # the flash's bed in the +X wall
    nose -= WALL_R * sheared(gold_sketch(), POCKET, 0.5)
    for s, z in GOLD_STEMS:
        nose -= WALL_R * socket(s, z)

    # a louvre's opening each side
    nose -= both_sides(WALL_R * louvre_window())

    # the rear wall: the fan's opening, and a notch for the leads.  Both run down to the
    # lower edge, which is up while the nose prints
    top = FAN_Z0 + FAN_SIZE / 2 + FAN_HOLE / 2
    nose -= xz_solid(Pos(FAN_X, top - 30.0) * RectangleRounded(FAN_HOLE, 60.0, 8.0), Y_K - 1, NOSE_BOSS_Y + 1)
    nose -= box_between(WIRE_X - WIRE_W / 2, WIRE_X + WIRE_W / 2, Y_K - 1, NOSE_BOSS_Y + 1, 0, WIRE_Z)
    return nose


# ============================================================================
# PARTS: the button's plate and cap, the stripes, the flash, the louvres
# ============================================================================
def make_plate():
    """The bridge the real button is fixed in, under the cap."""
    plate = Pos(0, 0, -BTN_SEAT - PLATE_T) * extrude(Circle(TUBE_R) + SlotCenterToCenter(2 * PLATE_SCREW, 7.6, rotation=90), PLATE_T)
    for s in (-1, 1):
        plate -= Pos(0, s * PLATE_SCREW, -BTN_SEAT - PLATE_T - 1) * Cylinder(M3_CLEAR / 2, PLATE_T + 2, align=(C, C, MIN))
    if SWITCH_HOLE_D > 0:
        plate -= Pos(0, 0, -BTN_SEAT - PLATE_T - 1) * Cylinder(SWITCH_HOLE_D / 2, PLATE_T + 2, align=(C, C, MIN))
    else:                                                # no button: a stub for the cap to rest on
        plate += Pos(0, 0, -BTN_SEAT - 0.01) * Cylinder(PUSH_D / 2, BTN_HEAD, align=(C, C, MIN))
    return EYE * plate


def make_cap():
    """The blue cap.  It rests on the button's plunger; the shoulder only keeps it in."""
    z0 = -(HOLE_LIP + CAP_RISE) + (HOLE_R - CAP_D / 2)   # where its shoulder starts
    zf = z0 - FLARE - FLANGE_T                           # underside of its flange
    zp = -(BTN_SEAT - BTN_HEAD)                          # top of the plunger
    assert zp < zf - 0.5, "BTN_HEAD is too tall for BTN_SEAT: the cap has no stub left"
    cap = Pos(0, 0, z0) * Cylinder(CAP_D / 2, CAP_UP - z0, align=(C, C, MIN))
    cap = chamfer(cap.edges().group_by(Axis.Z)[-1], 0.8)
    cap += Pos(0, 0, z0 - FLARE) * Cone(CAP_D / 2 + FLARE, CAP_D / 2, FLARE, align=(C, C, MIN))
    cap += Pos(0, 0, zf) * Cylinder(CAP_D / 2 + FLARE, FLANGE_T, align=(C, C, MIN))
    cap += Pos(0, 0, zp) * Cylinder(PUSH_D / 2, zf - zp + 0.01, align=(C, C, MIN))
    return EYE * cap


def make_stripe(name):
    where, k = STRIPES[name]
    body = Pos(0, 0, -POCKET) * extrude(stripe_sketch(where, k, INLAY_FIT), POCKET)
    return stripe_frame(where) * union([body] + [stem(x, y) for x, y in stripe_stems(where, k)])


def make_swoosh():
    """The gold flash with its three bars.  The strip that joins them lies under the
    block's front edge, where it does not show."""
    body = sheared(gold_sketch(INLAY_FIT), POCKET, 0.0)
    return WALL_R * union([body] + [stem(s, z) for s, z in GOLD_STEMS])


def make_louvre(side=1):
    """A louvre: a flat plate of slanted blades that stands in the base's groove, just
    inside the nose's wall.  The nose is lowered over it."""
    s0, s1 = LV_S0 - LV_LAP, LV_S1 + LV_LAP
    o0, o1 = -(WALL + LV_GAP + LV_T), -(WALL + LV_GAP)
    z0 = GROOVE_Z + 0.2
    plate = prism([(s0, z0), (s1, z0), (s1, crease(s1) - LV_TOP), (s0, crease(s0) - LV_TOP)], o0, o1)
    # the part with blades is a little bigger than the wall's opening, so no frame shows
    sa, sb, za = LV_S0 - 0.8, LV_S1 + 0.8, Z_RIM + 0.4
    grille = prism([(sa, za), (sb, za), (sb, crease(sb) - WIN_DROP + 0.4), (sa, crease(sa) - WIN_DROP + 0.4)], o0 - 1, o1 + 1)
    blades, z = [], za - LV_T
    while z < crease(sa):
        blades.append(yz_prism([(z, o1), (z + BLADE, o1), (z + BLADE + LV_T, o0), (z + LV_T, o0)], sa - 1, sb + 1))
        z += BLADE_PITCH
    sm = (sa + sb) / 2                                   # a bar across the middle of the blades
    blades.append(box_between(sm - 0.8, sm + 0.8, za - 1, crease(sa), o0, o1))
    louvre = WALL_R * ((plate - grille) + (union(blades) & grille & plate))
    return louvre if side > 0 else mirror(louvre, about=Plane.YZ)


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
    parts.append(blk(PI_L - 18.2, PI_L + 3.0, eth - 8.0, eth + 8.0, 0, 13.5))   # Ethernet
    parts.append(blk(usbc - 4.5, usbc + 4.5, -1.6, 6.0, 0, 3.2))    # USB-C
    for xp in pi["hdmi"]:
        parts.append(blk(xp - 3.3, xp + 3.3, -1.6, 6.0, 0, pi["hdmi_h"]))   # micro-HDMI
    if av is not None:
        parts.append(blk(av - 3.0, av + 3.0, 0.0, 12.0, 0, 6.0))    # AV jack body
        jx, jy = pi_xy(av, 0)
        parts.append(cyl_y(jx, PI_TOP + 3.0, 3.0, jy - 2.7, jy))    # ... and its barrel
    parts.append(blk(7.2, 57.8, 50.0, 55.0, 0, 8.5))                # GPIO header
    if av is not None:                                               # a Pi 4's display and camera connectors
        parts.append(blk(2.0, 5.0, 17.0, 39.0, 0, 5.5))
        parts.append(blk(43.5, 46.5, 0.5, 22.5, 0, 5.5))
    else:                                                            # a Pi 5's two camera sockets
        for xp in (48.7, 54.9):
            parts.append(blk(xp - 1.6, xp + 1.6, 0.7, 16.2, 0, 4.1))
        parts.append(blk(0.4, 3.0, 16.1, 20.8, 0, 4.1))             # and its power button, on the
        parts.append(blk(-0.45, 0.4, 17.4, 19.5, 0.6, 2.7))         # microSD end (measured off the drawing)
    sd_c, sd_out = pi["sd"]
    parts.append(blk(-sd_out, 12.0, sd_c - 6.0, sd_c + 6.0, -PI_T - 1.5, -PI_T))   # microSD + card
    return union(parts)


def make_fan(thick=FAN_T):
    """30 mm fan standing in its cradle (frame and hub only)."""
    zc = FAN_Z0 + FAN_SIZE / 2
    frame = RectangleRounded(FAN_SIZE, FAN_SIZE, 2.5) - Circle(FAN_SIZE / 2 - 1.0)
    return (xz_solid(Pos(FAN_X, zc) * frame, FAN_Y0, FAN_Y0 + thick)
            + cyl_y(FAN_X, zc, 8.0, FAN_Y0 + 0.5, FAN_Y0 + thick - 0.5))


def make_switch():
    """Generic 12 mm momentary push button in its plate: 15 mm rim, M12 body, 14 mm hex
    nut, about 27 mm deep behind the rim incl. terminals.  The plunger is drawn BTN_HEAD
    above the face the rim sits on."""
    s, m = BTN_SEAT, (C, C, MIN)
    parts = [Pos(0, 0, -s) * Cylinder(7.5, 2.0, align=m), Pos(0, 0, -s - 21.0) * Cylinder(5.9, 21.0, align=m),
             Pos(0, 0, -s - PLATE_T - 3.0) * Cylinder(8.1, 3.0, align=m),            # nut, across corners
             Pos(0, 0, -s - 27.0) * Cylinder(4.0, 6.0, align=m)]
    if BTN_HEAD > 2.0:
        parts.append(Pos(0, 0, -s + 2.0) * Cylinder(4.5, BTN_HEAD - 2.0, align=m))
    return EYE * union(parts)


def make_hardware():
    """Feet and screw heads (preview and fit checking only)."""
    m = (C, C, MIN)
    feet = [cyl_z(fx, fy, 6.0, -3.5, FOOT_RECESS) for fx, fy in FEET]
    zh = Z_RIM - BASE_GRIP
    heads = [cyl_z(x, y, 2.8, zh - 2.2, zh) for x, y in base_screws()]
    heads += [cyl_z(*pi_xy(hx, hy), 2.3, PI_TOP, PI_TOP + 1.8) for hx, hy in PI_HOLES]
    heads += [EYE * (Pos(0, s * PLATE_SCREW, -BTN_SEAT - PLATE_T - 2.2) * Cylinder(2.8, 2.2, align=m)) for s in (-1, 1)]
    small = lambda x, y: Pos(x, y, -PAD_END - 1.8) * Cylinder(2.3, 1.8, align=m)
    for where, k in STRIPES.values():
        heads += [stripe_frame(where) * small(x, y) for x, y in stripe_stems(where, k)]
    heads += [WALL_R * small(s, z) for s, z in GOLD_STEMS]
    return union(feet), union(heads)


# ============================================================================
# BUILD + EXPORT
# ============================================================================
PER_BOARD = ("base", "block")       # cut for one board; every other part fits both
_SHARED = {}


def build(model=4):
    """The printed parts for one board (4 or 5), in place."""
    if not _SHARED:                     # the parts that fit both boards are made once
        _SHARED.update({"nose": make_nose(), "plate": make_plate()})
        for name in STRIPES:
            _SHARED[name] = make_stripe(name)
        _SHARED["swoosh"] = make_swoosh()
        _SHARED["louvre_r"], _SHARED["louvre_l"] = make_louvre(1), make_louvre(-1)
        _SHARED["cap"] = make_cap()
    pi = PI_BOARDS[model]
    parts = {"base": make_base(pi), "block": make_block(pi)}
    parts.update(_SHARED)
    return parts


def to_print_orientation(parts):
    """Lay each part on the bed the way it should be printed."""
    flip = Rot(180, 0, 0)
    turned = {
        "base": Rot(0, 0, 90) * parts["base"],                                  # as it stands
        "block": flip * parts["block"],                                         # on its top
        "nose": Rot(0, 0, 90) * flip * (PANEL.inverse() * parts["nose"]),       # on its sloped top
        "plate": Rot(0, 0, 90) * (EYE.inverse() * parts["plate"]),
        "cap": flip * (EYE.inverse() * parts["cap"]),                           # top down
        "swoosh": flip * (WALL_R.inverse() * parts["swoosh"]),                  # face down
        "louvre_r": flip * (WALL_R.inverse() * parts["louvre_r"]),              # outer face down
    }
    turned["louvre_l"] = mirror(turned["louvre_r"], about=Plane.YZ)
    for name, (where, _) in STRIPES.items():                                    # face down
        turned[name] = flip * (stripe_frame(where).inverse() * parts[name])
    out = {}
    for name in parts:
        bb = turned[name].bounding_box()
        out[name] = Pos(-(bb.min.X + bb.max.X) / 2, -(bb.min.Y + bb.max.Y) / 2, -bb.min.Z) * turned[name]
    return out


PURPLE, CREAM, GOLD = (0.42, 0.20, 0.62), (0.93, 0.89, 0.78), (0.83, 0.65, 0.16)
BLACK, BLUE = (0.07, 0.07, 0.08), (0.05, 0.55, 0.85)
COLORS = {"base": PURPLE, "block": PURPLE, "nose": PURPLE, "plate": PURPLE, "stripe": CREAM, "swoosh": GOLD,
          "louvre": BLACK, "cap": BLUE}


def color_of(name):
    return COLORS[name.split("_")[0]]


# what goes on each plate: (part, copies).  One plate per filament colour.
PLATES = {
    "plate_1_purple": [("base", 1), ("nose", 1), ("block", 1), ("plate", 1)],
    "plate_2_cream": [("stripe_c", 1), ("stripe_d", 1), ("stripe_a", 1), ("stripe_b", 1)],
    "plate_3_gold": [("swoosh", 1)],
    "plate_4_black": [("louvre_r", 1), ("louvre_l", 1)],
    "plate_5_blue": [("cap", 1)],
}

BED = 256.0              # Bambu Lab P2S build plate


def plate_layout(sizes, items, gap=8.0, max_w=240.0):
    """Lay the parts out in rows, centred on the bed: [(label, part, x, y)] of centres.
    `sizes` is name -> (x size, y size)."""
    rows, row, x = [], [], 0.0
    for name, copies in items:
        for i in range(copies):
            sx, sy = sizes[name]
            if row and x + sx > max_w:
                rows.append(row)
                row, x = [], 0.0
            row.append((name if copies == 1 else f"{name}_{i + 1}", name, sx, sy))
            x += sx + gap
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
    sizes = {name: (shape.bounding_box().size.X, shape.bounding_box().size.Y) for name, shape in printable.items()}
    mesher = Mesher()
    for label, name, x, y in plate_layout(sizes, items):
        placed = Pos(x, y, 0) * printable[name]
        placed.label = label
        placed.color = Color(*color_of(name))
        mesher.add_shape(placed, linear_deflection=0.01, angular_deflection=0.1, part_number=label)
    mesher.write(str(path))


def reference_parts(model=4):
    refs = [(f"ref_raspberry_pi_{model}", make_pi(PI_BOARDS[model]), (0.1, 0.5, 0.2)), ("ref_fan", make_fan(), (0.2, 0.2, 0.22))]
    if SWITCH_HOLE_D > 0:
        refs.append(("ref_power_button", make_switch(), (0.75, 0.75, 0.78)))
    return refs


def main():
    out = Path(__file__).resolve().parent
    for sub in ("stl", "step", "3mf"):
        (out / sub).mkdir(exist_ok=True)

    for n, model in enumerate(PI_BOARDS):
        tag = f"pi{model}"
        parts = build(model)
        printable = to_print_orientation(parts)
        # the base and the block once for each board, the other parts once
        for name, shape in printable.items():
            if name not in PER_BOARD and n > 0:
                continue
            fname = f"{name}_{tag}" if name in PER_BOARD else name
            export_stl(shape, str(out / "stl" / f"{fname}.stl"), tolerance=0.01, angular_tolerance=0.1)
            bb = shape.bounding_box()
            print(f"{fname:9s} {bb.size.X:6.1f} x {bb.size.Y:6.1f} x {bb.size.Z:5.1f} mm  "
                  f"zmin={bb.min.Z:+.3f}  vol={shape.volume / 1000:6.2f} cm3  valid={shape.is_valid}")

        # a plate with the base or the block on it once for each board, the others once
        for plate, items in PLATES.items():
            if any(name in PER_BOARD for name, _ in items):
                write_plate(out / "3mf" / f"{plate}_{tag}.3mf", printable, items)
            elif n == 0:
                write_plate(out / "3mf" / f"{plate}.3mf", printable, items)

        # assembled STEP (for Fusion / FreeCAD / Onshape) + reference parts
        kids = []
        for name, shape in parts.items():
            shape.label = name
            shape.color = Color(*color_of(name))
            kids.append(shape)
        for name, shape, col in reference_parts(model):
            shape.label = name
            shape.color = Color(*col)
            kids.append(shape)
        export_step(Compound(children=kids, label=f"dart_{tag}"), str(out / "step" / f"dart_assembly_{tag}.step"))
    print("written to", out)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--assembled":
        # assembled-position STLs for rendering: uv run dart_case.py --assembled DIR [--board 4|5]
        dst = Path(sys.argv[2])
        model = int(sys.argv[sys.argv.index("--board") + 1]) if "--board" in sys.argv else 4
        dst.mkdir(parents=True, exist_ok=True)
        shapes = build(model)
        for name, shape, _ in reference_parts(model):
            shapes[name] = shape
        shapes["ref_feet"], shapes["ref_screws"] = make_hardware()
        for name, shape in shapes.items():
            export_stl(shape, str(dst / f"{name}.stl"), tolerance=0.02, angular_tolerance=0.15)
        print("assembled STLs written to", dst)
    else:
        main()
