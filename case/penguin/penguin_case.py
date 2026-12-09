# /// script
# requires-python = ">=3.10"
# dependencies = ["build123d", "numpy", "scikit-image", "fast-simplification"]
# ///
"""
PENGUIN MUG - Raspberry Pi 4 Model B or Raspberry Pi 5 case: a round black mug with a
penguin's face, a blue handle, and a marshmallow on its lid (parametric CAD source).

Regenerate every output file with:

    uv run penguin_case.py

The two boards have their sockets in different places, so the base and the body are
written once for each (base_pi4, body_pi4, base_pi5, body_pi5), and so is the black
plate that holds them.  Every other part fits both.

Printed parts (all print without supports):
    base      black   floor, Pi posts, the decks under the two socket recesses
    body      black   the mug: its side, its lid, every socket opening, the fan's chamber.
                      Printed upside-down, standing on the lid
                      (a notch under the handle runs up through both, to the microSD card)
    plate     black   the round plate under the fan.  Printed flat
    eye       black   two the same, printed standing on their stems
    face      white   the penguin's face and belly: a curved shell that lies in a shallow
                      bed in the body.  Printed standing on its lower edge
    mallow    white   the marshmallow.  Printed as it stands
    handle    blue    printed lying on its flat side
    beak      gold    printed lying on its back

The beak is not drawn from boxes and cylinders like the rest.  It is a field of distances
turned into a mesh, so it is in the STL and 3MF files but not in the STEP file.

Every part starts on the bed as one piece, and nothing leans for long while it stands
alone (../print_check.py makes both checks on the STL files).  The body's socket openings
run down to its lower edge, so it prints with that edge up.

Coordinate frame of the assembled case (mm):
    X  USB / Ethernet at +X, the handle at -X
    Y  the penguin's face at +Y, USB-C / HDMI / audio at -Y
    Z  up, 0 = underside of the base
Angles round the mug are measured from +X toward +Y: the face is at 90, the handle at 180.
"""
import struct
import sys
import zipfile
from math import asin, atan2, cos, degrees, pi, radians, sin, sqrt
from pathlib import Path

import numpy as np
from build123d import *

C, MIN, MAX = Align.CENTER, Align.MIN, Align.MAX
SQ2 = sqrt(2.0)

# ============================================================================
# PARAMETERS
# ============================================================================

# ---- the mug ---------------------------------------------------------------------
RB = 54.0                # radius of the body at its lower edge
R_MAX = 58.0             # ... where it is widest
RL = 44.0                # radius of the lid
LID_H = 5.0              # the lid stands this tall above the shoulder
LID_LIP = 1.0            # ... and overhangs it by this much
LID_CH = 1.5             # the 45 deg edge round the top of the lid
ZT = 68.0                # top of the lid
WALL = 2.4
CEIL_T = 2.6             # the lid's thickness: what the body stands on while it prints
FLOOR = 2.4
Z_RIM = 9.0              # top of the base = lower edge of the body
Z_DIP = 7.2              # floor of the recess at the back, so a plug's moulding clears it
BASE_IN = 1.0            # the base stands this far inside the body's side
BASE_WALL = 3.0
LIP_H = 1.6              # a lip on the base, inside the body on the handle's side
LIP_AZ = 30.0            # ... running this many degrees either side of the handle, less the card's notch
FIT = 0.25               # generic clearance between printed parts
XU = 46.2                # the USB / Ethernet sockets look out of a flat wall: its outer face is at x = XU
YB = 30.8                # ... and the back sockets out of one whose outer face is at y = -YB
ZA = 28.0                # roof of the recess at the back

# ---- Raspberry Pi 4 Model B and Raspberry Pi 5 (official mechanical drawings) -----
# Both boards are 85 x 56 mm with the same four holes.  Board coordinates, mm: x from
# the microSD end along the USB-C / HDMI edge, y from that edge.
PI_L, PI_W, PI_T = 85.0, 56.0, 1.5
PI_HOLES = [(3.5, 3.5), (61.5, 3.5), (3.5, 52.5), (61.5, 52.5)]   # 58 x 49
# Where the two differ (the Arcade Wedge's figures): socket centres, the height of a
# micro-HDMI socket, the middle of the processor, and the microSD card under the board
# (the middle of the card in y, and how far its end stands out past the board's edge).
PI_BOARDS = {
    4: {"name": "Raspberry Pi 4 Model B",
        "usb": (9.0, 27.0), "eth": 45.75,                  # the USB wall (y)
        "usbc": 11.2, "hdmi": (26.0, 39.5), "hdmi_h": 3.0, "av": 54.0,   # the back wall (x)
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
PI_SCREW_PILOT = 2.15    # M2.5 screws self-tap into the posts
USB_FACE_INSET = 1.0     # USB faces sit this far inside the flat wall's outer face
PORT_GAP = 0.4           # PCB port edge -> inner face of the back wall
USB_HALF, ETH_HALF = 7.5, 8.4
RECESS_END = 2.0         # the recess at the back runs this far past its first and last openings,
RECESS_SIDE = 1.5        # ... and the one at the USB end this far past its first and last

# ---- microSD card: reached through a notch under the handle, up through the base and into the body ----
SD_NOTCH_W = 24.0        # width of the notch, centred on the card (0 = no notch)
SD_NOTCH_TOP = 13.0      # its top, above the base's underside.  The handle's lower arm comes down to 12
SD_NOTCH_IN = 4.0        # how far it reaches in under the card's end, through the base's floor
                         # (the card's end stands 2.4 mm past the board on a Pi 4, 1.7 on a Pi 5)
SD_NOTCH_R = 3.0         # radius of its corners

# ---- fasteners -----------------------------------------------------------------
M3_CLEAR = 3.4
M3_PILOT = 2.8           # M3 screws self-tap into printed plastic
M3_HEAD_D = 6.6
M25_CLEAR = 2.9
BASE_GRIP = 2.6          # base left under the head of each base screw
BASE_SCREW_AZ = (52.0, 128.0, 300.0)             # base -> body: where round the mug (degrees)
BOSS_L, BOSS_D, BOSS_H = 7.6, 6.8, 7.0           # blocks inside the body they thread into
FOOT_D, FOOT_RECESS = 12.4, 0.8                  # stick-on 12 mm rubber feet
FOOT_R = 36.0                                    # ... this far from the middle, at 45 deg

# ---- fan: CanaKit Raspberry Pi Fan (RSP-FAN, 30 x 30 mm), in a chamber under the lid ---
FAN_SIZE = 30.0
FAN_T = 7.0              # frame thickness of the reference model
FAN_T_MAX = 7.6          # thickest fan the chamber takes
FAN_SLOT = FAN_T_MAX + 0.2
FAN_HOLE_D = 28.0        # hole in the plate under it
CH_R, CH_WALL = 25.2, 1.6                        # the chamber: inside radius, wall.  Its plate has to pass the flat back wall
PLENUM = 3.0             # space between the fan and the lid, so its air reaches every slot
PLATE_T = 2.4
PLATE_SCREW_R, PLATE_SCREW_AZ = 29.6, (90.0, 205.0, 335.0)   # three screws hold the plate up
PLATE_PILOT = 6.0
STOP, STOP_XY = 3.0, 13.2                        # four small posts stop the fan rising
LEAD_AZ, LEAD_W, LEAD_H = 140.0, 6.0, 5.0        # notch in the chamber's wall for the fan's lead
RIPPLE_W = 2.6           # the ripples in the lid: slots the fan blows out of (radius, from, to in degrees)
RIPPLES = [(14.5, 15, 105), (14.5, 135, 225), (14.5, 255, 345),
           (22.4, -30, 50), (22.4, 75, 165), (22.4, 190, 245), (22.4, 270, 305)]
GROOVES = [(30.0, 5, 85), (30.0, 110, 200), (30.0, 225, 290), (30.0, 310, 340),      # ... and ones that are only grooves
           (37.0, 40, 130), (37.0, 160, 215), (37.0, 250, 330), (37.0, 350, 380)]
GROOVE_DEPTH = 0.8
STEAM_AZ = 43.0          # the steam: three wavy slits in the side, air in
WISPS = [(-7.5, 33.0, 45.0, 1.1), (0.0, 31.0, 51.0, 1.5), (7.5, 30.0, 57.0, 1.7)]   # (across, from z, to z, sway)
WISP_W = 2.6

# ---- power button: 12 mm momentary push button in the side, back right -----------
SWITCH_HOLE_D = 12.4     # hole for an M12-thread panel button (0 = no hole)
BTN_AZ, BTN_Z = 314.0, 40.0
BTN_SINK = 0.9           # a flat is sunk this deep into the side for the button's rim
BTN_PAD = 1.5            # ... and one built up this far inside for its nut

# ---- handle ------------------------------------------------------------------------
HANDLE_Z0, HANDLE_Z1 = 20.0, 54.0                # heights of its two arms
HANDLE_R = 8.0           # radius of the tube it is made of
HANDLE_XC = 65.0         # how far from the middle of the mug the bend's own middle is
HANDLE_FLAT = HANDLE_R / SQ2                     # the flat it prints on is this far behind its middle
TONGUE_T, TONGUE_Y1 = 3.4, 2.0                   # each arm ends in a tongue that goes through the side
TONGUE_IN, TONGUE_HOLE_IN = 11.0, 7.0            # how far in it reaches, and where its screw is
HANDLE_PILOT = 5.2

# ---- the face (x across, z up, seen from the front) ---------------------------------
FACE_W = 31.0            # half-width of the belly
FACE_Z1 = 26.0           # the belly's sides are upright up to here
LOBE_X, LOBE_Z, LOBE_R = 11.0, 41.0, 13.0        # the two round brows: middle and radius
POCKET = 1.2             # the face lies in a bed this deep
PROUD = 0.6              # ... and stands this far out of it
HOOK_W, FOOT_T, HOOK_H, HOOK_T = 22.0, 0.8, 1.8, 1.2   # the hook along its lower edge that goes under the body's
FOOT_GAP = 1.2           # the body's lower edge is raised this much to let the hook under
EYE_X, EYE_Z = 12.0, 42.0
EYE_D, EYE_STEM_D, EYE_DOME = 8.4, 5.6, 2.0      # each eye: across, its stem, how far it stands out
EYE_PAD, EYE_PILOT = 2.0, 3.0                    # the side is this much thicker behind each eye's screw
BEAK_Z = 33.5            # the beak's screw
BEAK_W, BEAK_H, BEAK_OUT = 16.0, 11.0, 8.0       # across, up and down, how far it stands out
BEAK_DROP = 1.0          # its point is this far below its middle
BEAK_PUFF = 2.5          # how full it is: more = rounder
BEAK_SINK = 0.7          # it sits in a flat bed this deep in the face
BEAK_PAD, BEAK_PILOT = 2.0, 4.1
BEAK_STEP, BEAK_FACES = 0.15, 16000              # grid the beak is sampled on (mm), triangles kept

# ---- the marshmallow ---------------------------------------------------------------
MALLOW = (18.0, 18.0, 12.0)
MALLOW_TURN, MALLOW_ROUND, MALLOW_PILOT = 18.0, 3.2, 5.8

# ============================================================================
# DERIVED GEOMETRY
# ============================================================================
Z_BOX0 = Z_RIM + 0.05                            # underside of the body
Z_CEIL = ZT - CEIL_T                             # underside of the lid
Z_SH = ZT - LID_H                                # where the shoulder meets the lid
R_UP = (R_MAX - (RL - LID_LIP)) / (1 - 1 / SQ2)  # above the widest line: an arc that reaches the lid at 45 deg
Z_W = Z_SH - R_UP / SQ2                          # the widest line
R_LOW = ((R_MAX - RB) ** 2 + (Z_W - Z_BOX0) ** 2) / (2 * (R_MAX - RB))   # below it: an arc down to the lower edge
A_LOW = asin((Z_W - Z_BOX0) / R_LOW)

# Pi placement, not turned: microSD toward the handle, USB / Ethernet out of the +X wall
PI_X0 = XU - USB_FACE_INSET - PI_USB_OVERHANG - PI_L
PI_Y0 = -YB + WALL + PORT_GAP
PI_Z = Z_RIM + PI_LIFT                           # underside of the PCB
PI_TOP = PI_Z + PI_T                             # top of the PCB (port heights are from here)
ZU = PI_TOP + 18.2                               # roof of the recess at the USB end

Z_PLATE = Z_CEIL - PLENUM - FAN_SLOT             # top of the plate = underside of the fan
TONGUE_YM = (TONGUE_Y1 - HANDLE_FLAT) / 2        # middle of the tongues, front to back


def pi_xy(x, y):
    return (PI_X0 + x, PI_Y0 + y)


def back_openings(pi):
    """The openings in the back wall as (centre, half-width), in board x."""
    out = [(pi["usbc"], 6.5)] + [(xp, 5.8) for xp in pi["hdmi"]]
    if pi["av"] is not None:
        out.append((pi["av"], 4.5))
    return out


def side_openings(pi):
    """The openings in the USB wall as (centre, half-width, socket height), in board y,
    in order along the wall."""
    return sorted([(y, USB_HALF, 16.0) for y in pi["usb"]] + [(pi["eth"], ETH_HALF, 13.5)])


def recesses(pi):
    """(ax0, ax1, uy0, uy1): the recess at the back from ax0 to ax1, and the one at the USB
    end from uy0 to uy1.  Each runs a little past its first and last openings."""
    back, side = back_openings(pi), side_openings(pi)
    return (PI_X0 + min(c - h for c, h in back) - RECESS_END, PI_X0 + max(c + h for c, h in back) + RECESS_END,
            PI_Y0 + min(c - h for c, h, _ in side) - RECESS_SIDE, PI_Y0 + max(c + h for c, h, _ in side) + RECESS_SIDE)


def profile(off=0.0, n=14):
    """The body's side from its lower edge up to the lid, as (radius, height), moved `off`
    mm along its own normal (negative = inward).  Two arcs: out to the widest line, then
    in until it leans 45 deg.  Nothing in it leans more, so it prints upside-down."""
    low = asin((Z_W - Z_BOX0) / (R_LOW + off))           # so that every such line ends at the lower edge
    pts = [(R_MAX - R_LOW + (R_LOW + off) * cos(a), Z_W + (R_LOW + off) * sin(a))
           for a in (-low * (1 - i / n) for i in range(n + 1))]
    pts += [(R_MAX - R_UP + (R_UP + off) * cos(a), Z_W + (R_UP + off) * sin(a))
            for a in ((pi / 4) * i / n for i in range(1, n + 1))]
    return pts


def radius_at(z, off=0.0):
    """Radius of the body's side at height z, between its lower edge and the lid."""
    r = R_LOW if z <= Z_W else R_UP
    return R_MAX - r + sqrt((r + off) ** 2 - (z - Z_W) ** 2)


def lean_at(z):
    """How far the side leans in at height z (degrees; negative below the widest line)."""
    return degrees(asin((z - Z_W) / (R_LOW if z <= Z_W else R_UP)))


R_IN0 = radius_at(Z_BOX0, -WALL)                 # inside radius of the body at its lower edge
BASE_SCREW_R = R_IN0 - BOSS_D / 2


# ============================================================================
# HELPERS
# ============================================================================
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


def cyl_x(y, z, r, x0, x1):
    """Cylinder with its axis along X."""
    return Pos((x0 + x1) / 2, y, z) * Rot(0, 90, 0) * Cylinder(r, abs(x1 - x0))


def union(shapes):
    out = shapes[0]
    for s in shapes[1:]:
        out = out + s
    return out


def xz_solid(sketch, y0, y1):
    """Extrude a sketch drawn in the X-Z plane from y0 to y1."""
    return extrude(Plane.XZ.offset(-(y0 + y1) / 2) * sketch, amount=abs(y1 - y0) / 2, both=True)


def xz_prism(pts, y0, y1):
    """Extrude a polygon drawn in the X-Z plane from y0 to y1."""
    return xz_solid(Polygon(*pts, align=None), y0, y1)


def yz_prism(pts, x0, x1):
    """Extrude a polygon drawn in the Y-Z plane from x0 to x1."""
    return extrude(Plane.YZ.offset((x0 + x1) / 2) * Polygon(*pts, align=None),
                   amount=abs(x1 - x0) / 2, both=True)


def side_ends(off=0.0):
    """Both ends of the body's side moved `off` mm: (radius, height) at its lower edge and
    where it meets the lid."""
    pts = profile(off, n=1)
    return pts[0], pts[-1]


def turned(before, off, after):
    """The solid made by turning a closed outline about Z.  The outline runs through the
    (radius, height) points `before`, up the body's side moved `off` mm (its two arcs,
    drawn as arcs), then through the points `after` and back to the start."""
    def at(r, a):
        return (R_MAX - r + (r + off) * cos(a), 0.0, Z_W + (r + off) * sin(a))
    low = asin((Z_W - Z_BOX0) / (R_LOW + off))
    start, end = at(R_LOW, -low), at(R_UP, pi / 4)
    lines = [Polyline(*[(r, 0.0, z) for r, z in before], start),
             ThreePointArc(start, at(R_LOW, -low / 2), at(R_LOW, 0.0)),
             ThreePointArc(at(R_UP, 0.0), at(R_UP, pi / 8), end),
             Polyline(end, *[(r, 0.0, z) for r, z in after], (before[0][0], 0.0, before[0][1]))]
    return revolve(Face(Wire([e for line in lines for e in line.edges()])), Axis.Z)


def inside(off=0.0):
    """Everything inside the body's side moved `off` mm, from z = 0 up to the lid."""
    (r0, _), (_, z1) = side_ends(off)
    return turned([(0.0, 0.0), (r0, 0.0)], off, [(0.0, z1)])


def at_angle(az, shape):
    """Turn something drawn at angle 0 (out along +X) to angle `az` round the mug."""
    return Rot(0, 0, az) * shape


def side_frame(az, z, off=0.0):
    """Where to stand something on the body's side: at angle `az` and height `z`, `off`
    mm out from the surface.  In that frame Z points out along the surface's normal, X
    points down the side and Y runs round the mug."""
    lam = radians(lean_at(z))
    return (Rot(0, 0, az) * Pos(radius_at(z) + off * cos(lam), 0, z + off * sin(lam))
            * Rot(0, 90 - degrees(lam), 0))


def side_matrix(az, z, off=0.0):
    """The same frame for a mesh: (3x3 turn, shift), so that world = turn @ local + shift."""
    lam, a = radians(lean_at(z)), radians(az)
    b = pi / 2 - lam
    ry = np.array([[cos(b), 0, sin(b)], [0, 1, 0], [-sin(b), 0, cos(b)]])
    rz = np.array([[cos(a), -sin(a), 0], [sin(a), cos(a), 0], [0, 0, 1]])
    return rz @ ry, rz @ np.array([radius_at(z) + off * cos(lam), 0.0, z + off * sin(lam)])


def arc_band(r, a0, a1, w, z0, z1, step=4.0):
    """A curved slot with round ends: `w` wide, on radius `r`, from angle a0 to a1."""
    n = max(int((a1 - a0) / step), 2)
    angs = [radians(a0 + (a1 - a0) * i / n) for i in range(n + 1)]
    pts = [((r + w / 2) * cos(a), (r + w / 2) * sin(a)) for a in angs]
    pts += [((r - w / 2) * cos(a), (r - w / 2) * sin(a)) for a in reversed(angs)]
    sk = Polygon(*pts, align=None)
    for a in (angs[0], angs[-1]):
        sk += Pos(r * cos(a), r * sin(a)) * Circle(w / 2)
    return Pos(0, 0, min(z0, z1)) * extrude(sk, abs(z1 - z0))


# ============================================================================
# SHARED: socket openings, screw blocks, the face's outline
# ============================================================================
def port_cutters(pi):
    """Every socket opening, through the two flat walls.  They run down to the body's
    lower edge: the body is lowered over a Pi that is already screwed down, and the base
    closes them.  Printed upside-down they are open at the top, so nothing bridges."""
    cuts = []
    zb = Z_BOX0 - 1.0
    y0, y1 = -YB - 1.0, -YB + WALL + 1.0                # through the back wall
    x, _ = pi_xy(pi["usbc"], 0)                         # USB-C power
    cuts.append(box_between(x - 6.5, x + 6.5, y0, y1, zb, PI_TOP + 1.6 + 3.6))
    for xp in pi["hdmi"]:                               # 2x micro-HDMI: 2.5 mm above the socket
        x, _ = pi_xy(xp, 0)
        cuts.append(box_between(x - 5.8, x + 5.8, y0, y1, zb, PI_TOP + pi["hdmi_h"] + 2.5))
    if pi["av"] is not None:                            # 3.5 mm AV jack (a Pi 4's only)
        x, _ = pi_xy(pi["av"], 0)
        cuts.append(box_between(x - 4.5, x + 4.5, y0, y1, zb, PI_TOP + 3.0))
        cuts.append(cyl_y(x, PI_TOP + 3.0, 4.5, y0, y1))

    x0, x1 = XU - WALL - 1.0, XU + 1.0                  # through the USB wall: 2x dual USB-A and Ethernet
    for yp, half, h in side_openings(pi):
        _, y = pi_xy(0, yp)
        cuts.append(box_between(x0, x1, y - half, y + half, zb, PI_TOP + h + 0.6))
    return cuts


def usb_dividers(pi):
    """(y0, y1) of the two strips of wall left between the end sockets."""
    side = side_openings(pi)
    return tuple((PI_Y0 + a + ha, PI_Y0 + b - hb) for (a, ha, _), (b, hb, _) in zip(side, side[1:]))


def sd_notch(pi):
    """The notch the microSD card is reached through, under the handle.  It runs up through
    the base from its underside and on into the body's lower edge, and in under the card's
    end, so a fingertip slid along the table under the handle meets the card.  Neither part
    has a roof over it as it prints: the base prints standing, the body upside-down."""
    sd_y, proud = pi["sd"]
    yc = round(pi_xy(0, sd_y)[1], 6)                     # centred on the card (y = 0 on a Pi 4)
    x0, x1 = -(R_MAX + 30.0), PI_X0 - proud + SD_NOTCH_IN
    w, r, z0, z1 = SD_NOTCH_W, SD_NOTCH_R, -5.0, SD_NOTCH_TOP
    # seen from the handle: upright sides and round top corners
    end = extrude(Plane.YZ.offset((x0 + x1) / 2) * Pos(0, (z0 + z1) / 2) * RectangleRounded(w, z1 - z0, r),
                  amount=(x1 - x0) / 2, both=True)
    # seen from above: round corners where it stops under the card
    plan = Pos((x0 + x1) / 2, 0, z0) * extrude(RectangleRounded(x1 - x0, w, r), z1 - z0)
    return Pos(0, yc, 0) * (end & plan) if yc else end & plan


def radial_block(az, z0, z1, grow=0.0):
    """Block against the inside of the body's side at angle `az`, that a base screw threads
    into.  It is drawn right through the side: cut it to the body's outside afterwards."""
    return at_angle(az, box_between(R_IN0 - BOSS_D - grow, R_MAX + 2.0, -BOSS_L / 2 - grow, BOSS_L / 2 + grow, z0, z1))


def base_screw_xy():
    return [(BASE_SCREW_R * cos(radians(a)), BASE_SCREW_R * sin(radians(a))) for a in BASE_SCREW_AZ]


def face_outline(grow=0.0):
    """(x, z) points round the white face, seen from the front: the belly's upright sides,
    easing in to two round brows with a notch between them.  It never gets wider going
    up, so the face slides up into its bed from below."""
    bw, lr = FACE_W + grow, LOBE_R + grow
    right = [(bw, Z_BOX0 - 2.0)]
    for i in range(17):                                  # belly side, easing in to the brow
        t = i / 16
        right.append((bw - (bw - LOBE_X - lr) * t * t * (3 - 2 * t), FACE_Z1 + (LOBE_Z - FACE_Z1) * t))
    notch = sqrt(lr ** 2 - LOBE_X ** 2)                  # how far above the brows' middles the notch is
    a_end = pi - atan2(notch, LOBE_X)
    for i in range(1, 25):
        a = a_end * i / 24
        right.append((LOBE_X + lr * cos(a), LOBE_Z + lr * sin(a)))
    return right + [(-x, z) for x, z in reversed(right[:-1])]


def face_prism(grow=0.0):
    """The face's outline pushed straight through the front of the mug."""
    return xz_solid(Polygon(*face_outline(grow), align=None), 0.0, 90.0)


def eye_angle(side):
    """Angle round the mug of the eye at +X (side = 1) or -X (side = -1)."""
    return 90.0 - side * degrees(asin(EYE_X / radius_at(EYE_Z)))


def handle_joints():
    """For each arm of the handle: (its height, the inside radius of the body there)."""
    return [(z, radius_at(z) - WALL / cos(radians(lean_at(z)))) for z in (HANDLE_Z0, HANDLE_Z1)]


# ============================================================================
# PART: BASE
# ============================================================================
def make_base(pi):
    AX0, AX1, _, _ = recesses(pi)
    g = BASE_IN + BASE_WALL
    base = cyl_z(0, 0, RB - BASE_IN, 0, Z_RIM)
    base = chamfer(base.edges().group_by(Axis.Z)[0], 1.5)

    # hollow under the Pi.  Solid where the body is recessed for the sockets, since there
    # the top of the base is the floor of the recess; solid under the screw blocks too
    pit = cyl_z(0, 0, RB - g, FLOOR, Z_RIM + 1)
    pit -= box_between(XU - g, 120, -120, 120, 0, 99)
    pit -= box_between(-120, AX1 + WALL + 1.6, -120, -YB + g, 0, 99)
    for az in BASE_SCREW_AZ:
        pit -= radial_block(az, FLOOR - 1, Z_RIM + 2, grow=0.6)
    base -= pit

    # a lip inside the body on the handle's side, where no screw is (the card's notch splits it in two)
    lip = cyl_z(0, 0, R_IN0 - FIT, Z_RIM - 0.01, Z_RIM + LIP_H) - cyl_z(0, 0, RB - g, Z_RIM - 1, Z_RIM + LIP_H + 1)
    c, s = 120 * cos(radians(180 - LIP_AZ)), 120 * sin(radians(180 - LIP_AZ))
    base += lip & extrude(Polygon((0, 0), (c, s), (-140, 0), (c, -s), align=None), 99)

    # the floor of the recess at the back is lower: the moulding of a plug wants to be there
    base -= box_between(AX0, AX1, -120, -YB + g + 0.5, Z_DIP, Z_RIM + 1)

    # Pi standoffs
    for hx, hy in PI_HOLES:
        x, y = pi_xy(hx, hy)
        base += cyl_z(x, y, POST_D / 2, FLOOR - 0.01, PI_Z)
        base -= cyl_z(x, y, PI_SCREW_PILOT / 2, PI_Z - 6.0, PI_Z + 0.1)

    # screws up into the body: clearance hole, and a deep recess for the pan head
    for x, y in base_screw_xy():
        base -= cyl_z(x, y, M3_CLEAR / 2, -1, Z_RIM + 1)
        base -= cyl_z(x, y, M3_HEAD_D / 2, -0.01, Z_RIM - BASE_GRIP)

    for k in range(4):
        a = radians(45 + 90 * k)
        base -= cyl_z(FOOT_R * cos(a), FOOT_R * sin(a), FOOT_D / 2, -0.01, FOOT_RECESS)
    if SD_NOTCH_W > 0:
        base -= sd_notch(pi)
    return base


# ============================================================================
# PART: BODY
# ============================================================================
def body_outer():
    """The body's outside: its side, then the lid, which overhangs the shoulder a little
    so that it reads as a lid."""
    return turned([(0.0, Z_BOX0)], 0.0, [(RL, Z_SH), (RL, ZT - LID_CH), (RL - LID_CH, ZT), (0.0, ZT)])


def body_cavity():
    """The hollow inside it: the side moved in by the wall, then 45 deg in to the ceiling."""
    (r0, _), (r1, z1) = side_ends(-WALL)
    return turned([(0.0, Z_BOX0 - 1.0), (r0, Z_BOX0 - 1.0)], -WALL, [(r1 - (Z_CEIL - z1), Z_CEIL), (0.0, Z_CEIL)])


def wisp(s0, z0, z1, sway, n=24):
    """One wisp of steam: a wavy slit that tapers to a point at both ends, drawn in
    (round the mug, up)."""
    left, right = [], []
    for i in range(n + 1):
        t = i / n
        mid = s0 + sway * sin(2 * pi * 1.25 * t)
        half = WISP_W / 2 * sqrt(sin(pi * t)) if 0 < i < n else 0.0
        left.append((mid - half, z0 + (z1 - z0) * t))
        right.append((mid + half, z0 + (z1 - z0) * t))
    return Polygon(*(left + right[-2:0:-1]), align=None)


def make_body(pi):
    AX0, AX1, UY0, UY1 = recesses(pi)
    outer = body_outer()
    hollow = body_cavity()
    # Where the sockets are the wall is flat, and the Pi sits against it.  Above each
    # flat wall the hollow goes back out to the round at 45 deg, so that upside-down
    # nothing hangs over
    yi, xi = -YB + WALL, XU - WALL
    hollow -= yz_prism([(yi, Z_BOX0 - 2), (yi, ZA), (yi - 80, ZA + 80), (-140, ZA + 80), (-140, Z_BOX0 - 2)],
                       AX0 - WALL, AX1 + WALL)
    hollow -= xz_prism([(xi, Z_BOX0 - 2), (xi, ZU), (xi + 80, ZU + 80), (140, ZU + 80), (140, Z_BOX0 - 2)],
                       UY0 - WALL, UY1 + WALL)
    body = outer - hollow

    # ---- things added inside (all grow from the lid, which is on the bed) ----------
    add = []
    # blocks the base screws thread into: the end that faces the bed slopes at 45 deg
    z1 = Z_BOX0 + BOSS_H
    ri = R_IN0 - BOSS_D
    for az in BASE_SCREW_AZ:
        add.append(radial_block(az, Z_BOX0, z1))
        add.append(at_angle(az, xz_prism([(R_MAX + 2, z1 - 0.5), (ri, z1 - 0.5), (ri, z1), (R_MAX + 2, z1 + R_MAX + 2 - ri)],
                                         -BOSS_L / 2, BOSS_L / 2)))
    # the handle: each of its tongues is screwed up into a block above it
    for z, rin in handle_joints():
        xe, zt, xo = -(rin - TONGUE_IN - 0.6), z + TONGUE_T / 2 + 0.3, -(R_MAX + 2)
        ya, yb = TONGUE_YM - 5.4, TONGUE_YM + 5.4
        if z == HANDLE_Z1:
            add.append(box_between(xo, xe, ya, yb, zt, Z_CEIL + 0.01))
        else:
            add.append(box_between(xo, xe, ya, yb, zt, zt + 7.0))
            add.append(xz_prism([(xo, zt + 6.5), (xe, zt + 6.5), (xe, zt + 7.0), (xo, zt + 7.0 + xe - xo)], ya, yb))
    # the wall is thicker behind each eye's screw, the beak's, and the button's nut
    for side in (1, -1):
        zi = -(WALL - POCKET + 0.05)
        add.append(side_frame(eye_angle(side), EYE_Z, -POCKET + 0.05)
                   * (Pos(0, 0, zi - EYE_PAD) * Cone(3.3, 3.3 + EYE_PAD, EYE_PAD, align=(C, C, MIN))
                      + Pos(0, 0, zi) * Cylinder(3.3 + EYE_PAD, 0.6, align=(C, C, MIN))))
    zi = -(WALL + PROUD - BEAK_SINK)
    add.append(side_frame(90, BEAK_Z, PROUD - BEAK_SINK)
               * (Pos(0, 0, zi - BEAK_PAD) * Cone(3.8, 3.8 + BEAK_PAD, BEAK_PAD, align=(C, C, MIN))
                  + Pos(0, 0, zi) * Cylinder(3.8 + BEAK_PAD, 0.6, align=(C, C, MIN))))
    if SWITCH_HOLE_D > 0:
        zi = -(WALL - BTN_SINK)
        add.append(side_frame(BTN_AZ, BTN_Z, -BTN_SINK)
                   * (Pos(0, 0, zi - BTN_PAD) * Cone(9.5, 9.5 + BTN_PAD, BTN_PAD, align=(C, C, MIN))
                      + Pos(0, 0, zi) * Cylinder(9.5 + BTN_PAD, 0.6, align=(C, C, MIN))))
    # the strips between the USB / Ethernet sockets, thickened above the Pi's board.  Their
    # sloped ends run into the slope above the flat wall, so nothing starts apart from it
    z0 = PI_TOP + 0.6
    for ya, yb in usb_dividers(pi):
        add.append(xz_prism([(xi + 0.3, z0), (xi - 3.0, z0), (xi - 3.0, ZU - 3.0), (xi + 0.3, ZU + 0.3)], ya, yb))
    body += union(add) & outer

    # the fan's chamber under the lid: a round wall, three bosses for the plate's screws,
    # four small posts that stop the fan rising
    chamber = cyl_z(0, 0, CH_R + CH_WALL, Z_PLATE, Z_CEIL + 0.01) - cyl_z(0, 0, CH_R, Z_PLATE - 1, Z_CEIL + 1)
    for az in PLATE_SCREW_AZ:
        chamber += at_angle(az, cyl_z(PLATE_SCREW_R, 0, 3.8, Z_PLATE, Z_CEIL + 0.01))
    chamber -= at_angle(LEAD_AZ, box_between(CH_R - 1, CH_R + CH_WALL + 1, -LEAD_W / 2, LEAD_W / 2,
                                             Z_PLATE - 0.01, Z_PLATE + LEAD_H))
    for sx in (-1, 1):
        for sy in (-1, 1):
            chamber += box_between(sx * STOP_XY - STOP / 2, sx * STOP_XY + STOP / 2, sy * STOP_XY - STOP / 2,
                                   sy * STOP_XY + STOP / 2, Z_CEIL - PLENUM, Z_CEIL + 0.01)
    body += chamber

    # ---- things cut ---------------------------------------------------------------
    # the two recesses the sockets look out of
    body -= box_between(AX0, AX1, -140, -YB, Z_BOX0 - 1, ZA)
    body -= box_between(XU, 140, UY0, UY1, Z_BOX0 - 1, ZU)
    for c in port_cutters(pi):
        body -= c
    if SD_NOTCH_W > 0:
        body -= sd_notch(pi)

    # the face's bed, and the body's lower edge raised a little so the face's hook goes under it
    body -= face_prism(FIT) - inside(-POCKET)
    body -= box_between(-HOOK_W - 0.5, HOOK_W + 0.5, 20, 90, Z_BOX0 - 1, Z_BOX0 + FOOT_GAP)
    for side in (1, -1):
        zi = -(WALL - POCKET + 0.05)
        body -= side_frame(eye_angle(side), EYE_Z, -POCKET + 0.05) * Pos(0, 0, zi - EYE_PAD - 1) * Cylinder(
            M25_CLEAR / 2, EYE_PAD + 2 - zi, align=(C, C, MIN))
    zi = -(WALL + PROUD - BEAK_SINK)
    body -= side_frame(90, BEAK_Z, PROUD - BEAK_SINK) * Pos(0, 0, zi - BEAK_PAD - 1) * Cylinder(
        M3_CLEAR / 2, BEAK_PAD + 2 - zi, align=(C, C, MIN))

    for x, y in base_screw_xy():
        body -= cyl_z(x, y, M3_PILOT / 2, Z_BOX0 - 0.01, Z_BOX0 + BOSS_H - 0.6)

    for z, rin in handle_joints():
        zt = z + TONGUE_T / 2 + 0.3
        body -= box_between(-(R_MAX + 3), -(rin - 3.0), -HANDLE_FLAT - FIT, TONGUE_Y1 + FIT, z - TONGUE_T / 2 - 0.3, zt)
        body -= cyl_z(-(rin - TONGUE_HOLE_IN), TONGUE_YM, M3_PILOT / 2, zt - 0.01, zt + HANDLE_PILOT)

    if SWITCH_HOLE_D > 0:
        frame = side_frame(BTN_AZ, BTN_Z, -BTN_SINK)
        body -= frame * Cylinder(8.75, 12.0, align=(C, C, MIN))                                   # the flat for its rim
        body -= frame * Pos(0, 0, -12) * Cylinder(SWITCH_HOLE_D / 2, 16.0, align=(C, C, MIN))

    # the steam: three wavy slits, cut straight in along the side's normal there
    a = radians(STEAM_AZ)
    steam = Plane(origin=(50 * cos(a), 50 * sin(a), 0), x_dir=(-sin(a), cos(a), 0), z_dir=(cos(a), sin(a), 0))
    for s0, z0, z1, sway in WISPS:
        body -= extrude(steam * wisp(s0, z0, z1, sway), amount=15, both=True)

    # the lid: ripples the fan blows out of, a few more that are only grooves, the screw
    # up into the marshmallow.  This flat face is what the body stands on while it prints
    for r, a0, a1 in RIPPLES:
        body -= arc_band(r, a0, a1, RIPPLE_W, Z_CEIL - 1, ZT + 1)
    for r, a0, a1 in GROOVES:
        body -= arc_band(r, a0, a1, RIPPLE_W, ZT - GROOVE_DEPTH, ZT + 1)
    body -= cyl_z(0, 0, M3_CLEAR / 2, Z_CEIL - 1, ZT + 1)
    for az in PLATE_SCREW_AZ:
        body -= at_angle(az, cyl_z(PLATE_SCREW_R, 0, M3_PILOT / 2, Z_PLATE - 0.01, Z_PLATE + PLATE_PILOT))
    return body


# ============================================================================
# PARTS: FACE, EYE
# ============================================================================
def eye_shape():
    """One eye as it prints: a stem that goes through the face, flaring at 45 deg to a
    domed head that sits on the face's surface.  z = 0 is the floor of the face's bed."""
    r0, r1 = EYE_STEM_D / 2, EYE_D / 2
    z1 = POCKET + PROUD - 0.05
    z0 = z1 - (r1 - r0)
    ball = (r1 ** 2 + EYE_DOME ** 2) / (2 * EYE_DOME)
    eye = Cylinder(r0, z0 + 0.01, align=(C, C, MIN)) + Pos(0, 0, z0) * Cone(r0, r1, r1 - r0, align=(C, C, MIN))
    eye += (Pos(0, 0, z1 + EYE_DOME - ball) * Sphere(ball)) & (Pos(0, 0, z1 - 0.01) * Cylinder(r1 + 1, EYE_DOME + 1, align=(C, C, MIN)))
    return eye - Pos(0, 0, -0.01) * Cylinder(PI_SCREW_PILOT / 2, EYE_PILOT, align=(C, C, MIN))


def eye_cutter():
    """The hole one eye sits in, with a little slack."""
    r0, r1, g = EYE_STEM_D / 2, EYE_D / 2, 0.15
    z1 = POCKET + PROUD - 0.05
    z0 = z1 - (r1 - r0)
    return (Pos(0, 0, -1) * Cylinder(r0 + g, z0 + 1.01, align=(C, C, MIN))
            + Pos(0, 0, z0) * Cone(r0 + g, r1 + g, r1 - r0, align=(C, C, MIN))
            + Pos(0, 0, z1 - 0.01) * Cylinder(r1 + g, 4.0, align=(C, C, MIN)))


def make_eye(side=1):
    return side_frame(eye_angle(side), EYE_Z, -POCKET + 0.05) * eye_shape()


def make_face():
    """The white face: a shell that lies in its bed in the body's side and stands a little
    out of it.  Along its lower edge it has a hook that goes under the body's edge and up
    behind it."""
    front = box_between(-70, 70, 0, 90, Z_BOX0, ZT)
    face = (inside(PROUD) - inside(-POCKET + 0.05)) & face_prism() & front
    back = WALL + 0.4                                    # a little slack behind the body's wall
    face += (inside(-back) - inside(-back - HOOK_T)) & box_between(-HOOK_W, HOOK_W, 20, 90, Z_BOX0, Z_BOX0 + HOOK_H)
    face += (inside(-POCKET + 0.1) - inside(-back - HOOK_T)) & box_between(-HOOK_W, HOOK_W, 20, 90, Z_BOX0, Z_BOX0 + FOOT_T)
    for side in (1, -1):
        face -= side_frame(eye_angle(side), EYE_Z, -POCKET + 0.05) * eye_cutter()
    # the beak sits in a flat bed, so it cannot turn on its one screw
    frame = side_frame(90, BEAK_Z, PROUD - BEAK_SINK)
    face -= frame * Pos(-BEAK_DROP, 0, 0) * extrude(Ellipse(BEAK_H / 2 + FIT, BEAK_W / 2 + FIT), 6.0)
    face -= frame * Pos(0, 0, -5) * Cylinder(M3_CLEAR / 2, 10.0, align=(C, C, MIN))
    return face


# ============================================================================
# PARTS: FAN PLATE, HANDLE, MARSHMALLOW
# ============================================================================
def make_plate():
    """The round plate that closes the fan's chamber from below.  The fan lies on it."""
    z0 = Z_PLATE - PLATE_T
    plate = cyl_z(0, 0, CH_R + CH_WALL, z0, Z_PLATE)
    for az in PLATE_SCREW_AZ:
        plate += at_angle(az, cyl_z(PLATE_SCREW_R, 0, 4.3, z0, Z_PLATE)
                          + box_between(CH_R - 2, PLATE_SCREW_R, -4.3, 4.3, z0, Z_PLATE))
    half = FAN_SIZE / 2 + 0.2
    for sx in (-1, 1):                                   # a corner piece at each corner of the fan
        for sy in (-1, 1):
            plate += box_between(sx * half, sx * (half + 1.6), sy * (half - 6), sy * (half + 1.6), Z_PLATE - 0.01, Z_PLATE + 1.2)
            plate += box_between(sx * (half - 6), sx * (half + 1.6), sy * half, sy * (half + 1.6), Z_PLATE - 0.01, Z_PLATE + 1.2)
    plate -= cyl_z(0, 0, FAN_HOLE_D / 2, z0 - 1, Z_PLATE + 1)
    for az in PLATE_SCREW_AZ:
        plate -= at_angle(az, cyl_z(PLATE_SCREW_R, 0, M3_CLEAR / 2, z0 - 1, Z_PLATE + 1))
    return plate


def make_handle():
    """A tube bent in a half circle, with an arm at each end to the body.  It is flat on the
    side that faces the back of the mug: that is the side it prints on.  Each arm ends in
    a tongue that goes through a slot in the body and is screwed from below."""
    zc, bend, xc = (HANDLE_Z0 + HANDLE_Z1) / 2, (HANDLE_Z1 - HANDLE_Z0) / 2, -HANDLE_XC
    path = (Line((-30, 0, HANDLE_Z1), (xc, 0, HANDLE_Z1))
            + ThreePointArc((xc, 0, HANDLE_Z1), (xc - bend, 0, zc), (xc, 0, HANDLE_Z0))
            + Line((xc, 0, HANDLE_Z0), (-30, 0, HANDLE_Z0)))
    # the tube's section: a circle with a flat where its side would lean more than 45 deg
    section = Circle(HANDLE_R) & Pos(50 - HANDLE_FLAT, 0) * Rectangle(100, 100)
    grip = sweep(Plane(origin=(-30, 0, HANDLE_Z1), x_dir=(0, 1, 0), z_dir=(-1, 0, 0)) * section, path)
    grip -= inside(0.15)                                 # cut to the body's side
    for z, rin in handle_joints():
        grip += box_between(-(radius_at(z) + 2.5), -(rin - TONGUE_IN), -HANDLE_FLAT, TONGUE_Y1, z - TONGUE_T / 2, z + TONGUE_T / 2)
        grip -= cyl_z(-(rin - TONGUE_HOLE_IN), TONGUE_YM, M3_CLEAR / 2, z - 5, z + 5)
    return grip


def make_mallow():
    sx, sy, sz = MALLOW
    m = Box(sx, sy, sz, align=(C, C, MIN))
    m = fillet(m.edges().filter_by(Axis.Z), MALLOW_ROUND)
    m = fillet(m.edges().group_by(Axis.Z)[-1], MALLOW_ROUND * 0.8)
    m = chamfer(m.edges().group_by(Axis.Z)[0], 0.6)
    m -= Pos(0, 0, -0.01) * Cylinder(M3_PILOT / 2, MALLOW_PILOT, align=(C, C, MIN))
    m -= Pos(0, 0, MALLOW_PILOT - 0.02) * Cone(M3_PILOT / 2, 0, M3_PILOT / 2, align=(C, C, MIN))
    return Pos(0, 0, ZT + 0.02) * Rot(0, 0, MALLOW_TURN) * m


# ============================================================================
# PART: BEAK (a field of distances: negative inside, positive outside)
# ============================================================================
def hole(x, y, z, cx, cy, r, depth, point=0.6):
    """A round hole up from z = 0, `depth` deep at its wall and pointed above that, so
    its top prints without a flat ceiling."""
    q = np.sqrt((x - cx) ** 2 + (y - cy) ** 2)
    return np.maximum(q - r, z - depth - point * (r - q))


def beak_field(u, v, w, holes=True):
    """The beak lying on its back: u to the right seen from the front, v up, w out of the
    face.  An oval foot, rising to a rounded point that is above the screw (u = v = 0),
    a little below the oval's middle."""
    a, b = BEAK_W / 2, BEAK_H / 2
    foot = (np.sqrt((u / a) ** 2 + ((v - BEAK_DROP) / b) ** 2) - 1.0) * min(a, b)
    # how far out from the point toward the foot's edge: 0 at the point, 1 on the edge
    qa = (u / a) ** 2 + (v / b) ** 2
    qb = -2.0 * v * BEAK_DROP / b ** 2
    qc = (BEAK_DROP / b) ** 2 - 1.0
    out = 2.0 * qa / (-qb + np.sqrt(np.maximum(qb ** 2 - 4.0 * qa * qc, 0.0)) + 1e-9)
    d = np.maximum(foot, w - BEAK_OUT * np.maximum(1.0 - np.minimum(out, 1.0) ** BEAK_PUFF, 0.0))
    if holes:
        d = np.maximum(d, -hole(u, v, w, 0.0, 0.0, M3_PILOT / 2, BEAK_PILOT))
    return np.maximum(d, -w)


def field_mesh(field, lo, hi, step, keep):
    """Triangles of the surface where `field` is zero, sampled every `step` mm and then
    thinned to about `keep` triangles.  The samples straddle z = 0, so the underside
    comes out flat."""
    import fast_simplification
    from skimage.measure import marching_cubes
    axes = [np.arange(a + step / 2, b, step, dtype=np.float32) for a, b in zip(lo, hi)]
    values = field(*np.meshgrid(*axes, indexing="ij")).astype(np.float32)
    v, f, _, _ = marching_cubes(values, 0.0, spacing=(step, step, step))
    v = v + np.array([a[0] for a in axes], dtype=np.float32)
    if len(f) > keep:
        # thinning now and then leaves an edge shared by four triangles: go gentler until it does not
        for agg in (7.0, 4.0, 2.0, 1.0):
            tv, tf = fast_simplification.simplify(v.astype(np.float32), f.astype(np.int32), target_count=keep, agg=agg)
            if mesh_open_edges(np.asarray(tf)) == 0:
                v, f = tv, tf
                break
    v, f = np.asarray(v, dtype=np.float64), np.asarray(f, dtype=np.int64)
    if mesh_open_edges(f):
        raise RuntimeError("the mesh is not a closed surface")
    v[np.abs(v[:, 2]) < 2e-3, 2] = 0.0
    if mesh_volume(v, f) < 0:
        f = f[:, ::-1].copy()
    return v, f


def mesh_volume(v, f):
    a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6.0)


def mesh_open_edges(f):
    """Edges that do not belong to exactly two triangles (0 for a closed surface)."""
    e = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), axis=1)
    _, counts = np.unique(e, axis=0, return_counts=True)
    return int((counts != 2).sum())


def beak_mesh():
    """(vertices, triangles) of the beak lying on its back, as it prints."""
    s, a, b = BEAK_STEP, BEAK_W / 2 + 1.0, BEAK_H / 2 + 1.0
    return field_mesh(beak_field, (-a, BEAK_DROP - b, -s), (a, BEAK_DROP + b, BEAK_OUT + 1.0), s, BEAK_FACES)


def place_beak(v):
    """From lying on its back to its place on the face (a turn, not a mirror image)."""
    turn, shift = side_matrix(90, BEAK_Z, PROUD - BEAK_SINK)
    return np.column_stack([-v[:, 1], v[:, 0], v[:, 2]]) @ turn.T + shift


# ============================================================================
# REFERENCE MODELS (fit checking and the preview only - not printed)
# ============================================================================
def make_pi(pi, card=True):
    def blk(x0, x1, y0, y1, z0, z1):          # box given in Pi board coordinates
        (cx0, cy0), (cx1, cy1) = pi_xy(x0, y0), pi_xy(x1, y1)
        return box_between(cx0, cx1, cy0, cy1, PI_TOP + z0, PI_TOP + z1)
    cx, cy = pi_xy(PI_L / 2, PI_W / 2)
    parts = [Pos(cx, cy, PI_Z) * extrude(RectangleRounded(PI_L, PI_W, 3.0), PI_T)]   # PCB
    for yp in pi["usb"]:                                             # USB-A stacks
        parts.append(blk(PI_L - 14.4, PI_L + 3.0, yp - 6.6, yp + 6.6, 0, 16.0))
    eth = pi["eth"]
    parts.append(blk(PI_L - 18.2, PI_L + 3.0, eth - 8.0, eth + 8.0, 0, 13.5))       # Ethernet
    parts.append(blk(pi["usbc"] - 4.5, pi["usbc"] + 4.5, -1.6, 6.0, 0, 3.2))        # USB-C
    for xp in pi["hdmi"]:
        parts.append(blk(xp - 3.3, xp + 3.3, -1.6, 6.0, 0, pi["hdmi_h"]))           # micro-HDMI
    if pi["av"] is not None:                                         # a Pi 4
        av = pi["av"]
        parts.append(blk(av - 3.0, av + 3.0, 0.0, 12.0, 0, 6.0))    # AV jack body
        jx, jy = pi_xy(av, 0)
        parts.append(cyl_y(jx, PI_TOP + 3.0, 3.0, jy - 2.7, jy))    # ... and its barrel
        parts.append(blk(2.0, 5.0, 17.0, 39.0, 0, 5.5))             # display connector
        parts.append(blk(43.5, 46.5, 0.5, 22.5, 0, 5.5))            # camera connector
    else:                                                            # a Pi 5's two camera sockets
        for xp in (48.7, 54.9):
            parts.append(blk(xp - 1.6, xp + 1.6, 0.7, 16.2, 0, 4.1))
        parts.append(blk(0.4, 3.0, 16.1, 20.8, 0, 4.1))             # and its power button, on the
        parts.append(blk(-0.45, 0.4, 17.4, 19.5, 0.6, 2.7))         # microSD end (measured off the drawing)
    parts.append(blk(7.2, 57.8, 50.0, 55.0, 0, 8.5))                # GPIO header
    if card:
        parts.append(make_sd_card(pi))
    return union(parts)


def make_sd_card(pi):
    """The microSD card and its socket, under the board's end toward the handle."""
    sd_y, proud = pi["sd"]
    (x0, y0), (x1, y1) = pi_xy(-proud, sd_y - 6.0), pi_xy(12.0, sd_y + 6.0)
    return box_between(x0, x1, y0, y1, PI_Z - 1.5, PI_Z)


def make_fan(thick=FAN_T):
    """30 mm fan lying on its plate, in the chamber (frame and hub only)."""
    frame = RectangleRounded(FAN_SIZE, FAN_SIZE, 2.5) - Circle(FAN_SIZE / 2 - 1.0)
    fan = extrude(frame, thick) + Pos(0, 0, 0.5) * Cylinder(8.0, thick - 1.0, align=(C, C, MIN))
    return Pos(0, 0, Z_PLATE + 0.02) * fan


def make_switch():
    """Generic 12 mm momentary push button through the side: 15 mm rim outside, M12 body,
    14 mm hex nut inside, about 27 mm deep behind its rim incl. terminals."""
    zi = -(WALL - BTN_SINK) - BTN_PAD
    button = (Cylinder(7.5, 2.5, align=(C, C, MIN)) + Pos(0, 0, -21) * Cylinder(5.9, 21.0, align=(C, C, MIN))
              + Pos(0, 0, zi - 3.0) * Cylinder(8.1, 3.0, align=(C, C, MIN))          # nut, across corners
              + Pos(0, 0, -27) * Cylinder(4.0, 6.0, align=(C, C, MIN)))
    return side_frame(BTN_AZ, BTN_Z, -BTN_SINK) * button


def screw_heads():
    """Every screw head, in groups: name -> solid (preview and fit checking only)."""
    zh = Z_RIM - BASE_GRIP
    heads = {"base": union([cyl_z(x, y, 2.8, zh - 2.2, zh) for x, y in base_screw_xy()]),
             "pi": union([cyl_z(*pi_xy(hx, hy), 2.3, PI_TOP, PI_TOP + 1.8) for hx, hy in PI_HOLES]),
             "plate": union([at_angle(az, cyl_z(PLATE_SCREW_R, 0, 2.8, Z_PLATE - PLATE_T - 2.2, Z_PLATE - PLATE_T))
                             for az in PLATE_SCREW_AZ]),
             "mallow": cyl_z(0, 0, 2.8, Z_CEIL - 2.2, Z_CEIL),
             "handle": union([cyl_z(-(rin - TONGUE_HOLE_IN), TONGUE_YM, 2.8, z - TONGUE_T / 2 - 2.2, z - TONGUE_T / 2)
                              for z, rin in handle_joints()])}
    zi = -(WALL - POCKET + 0.05) - EYE_PAD
    face = [side_frame(eye_angle(side), EYE_Z, -POCKET + 0.05) * Pos(0, 0, zi - 1.8) * Cylinder(2.3, 1.8, align=(C, C, MIN))
            for side in (1, -1)]
    zi = -(WALL + PROUD - BEAK_SINK) - BEAK_PAD
    face.append(side_frame(90, BEAK_Z, PROUD - BEAK_SINK) * Pos(0, 0, zi - 2.2) * Cylinder(2.8, 2.2, align=(C, C, MIN)))
    heads["face"] = union(face)
    return heads


def make_hardware():
    """Feet and screw heads (preview only)."""
    feet = [cyl_z(FOOT_R * cos(radians(45 + 90 * k)), FOOT_R * sin(radians(45 + 90 * k)), 6.0, -3.5, FOOT_RECESS)
            for k in range(4)]
    return union(feet), union(list(screw_heads().values()))


# ============================================================================
# BUILD + EXPORT
# ============================================================================
PER_BOARD = ("base", "body")       # cut for one board; every other part fits both


def build_board(pi):
    """The printed parts cut for one board, drawn as solids, in place."""
    return {"base": make_base(pi), "body": make_body(pi)}


def build_shared():
    """The printed parts that fit both boards.  `eye` is the one toward +X."""
    return {"plate": make_plate(), "eye": make_eye(1), "face": make_face(), "mallow": make_mallow(),
            "handle": make_handle()}


def build(pi):
    """Every printed part for one board, drawn as solids, in place."""
    return {**build_board(pi), **build_shared()}


def to_print_orientation(parts):
    """Lay each solid on the bed the way it should be printed."""
    turned_parts = dict(parts)                              # base, plate, face, mallow: as they stand
    if "body" in parts:
        turned_parts["body"] = Rot(180, 0, 0) * parts["body"]   # on the lid
    if "handle" in parts:
        turned_parts["handle"] = Rot(90, 0, 0) * parts["handle"]   # on its flat
    if "eye" in parts:
        turned_parts["eye"] = eye_shape()                   # on its stem
    out = {}
    for name, shape in turned_parts.items():
        bb = shape.bounding_box()
        out[name] = Pos(-(bb.min.X + bb.max.X) / 2, -(bb.min.Y + bb.max.Y) / 2, -bb.min.Z) * shape
    return out


def mesh_to_bed(v):
    """The beak prints as it lies: move it to the middle, underside on z = 0."""
    lo, hi = v.min(axis=0), v.max(axis=0)
    return v - [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]]


BLACK, WHITE, BLUE, GOLD = (0.07, 0.07, 0.08), (0.95, 0.94, 0.92), (0.08, 0.30, 0.85), (0.83, 0.65, 0.16)
COLORS = {"base": BLACK, "body": BLACK, "plate": BLACK, "eye": BLACK, "face": WHITE, "mallow": WHITE,
          "handle": BLUE, "beak": GOLD}

# what goes on each plate: (part, copies).  One plate per filament colour.  A plate that
# holds a part cut for one board is written once for each board, as plate_1_black_pi4 ...
PLATES = {
    "plate_1_black": [("body", 1), ("base", 1), ("plate", 1), ("eye", 2)],
    "plate_2_white": [("face", 1), ("mallow", 1)],
    "plate_3_blue": [("handle", 1)],
    "plate_4_gold": [("beak", 1)],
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
    """One 3MF holding the solids of one plate, laid out and in print orientation."""
    sizes = {name: (shape.bounding_box().size.X, shape.bounding_box().size.Y) for name, shape in printable.items()}
    mesher = Mesher()
    for label, name, x, y in plate_layout(sizes, items):
        placed = Pos(x, y, 0) * printable[name]
        placed.label = label
        placed.color = Color(*COLORS[name])
        mesher.add_shape(placed, linear_deflection=0.01, angular_deflection=0.1, part_number=label)
    mesher.write(str(path))


def write_stl(path, v, f):
    """Binary STL of a mesh."""
    tri = v[f].astype("<f4")
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    rec = np.zeros(len(f), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    rec["n"], rec["v"] = n, tri
    with open(path, "wb") as out:
        out.write(b"penguin_case.py".ljust(80, b" ") + struct.pack("<I", len(f)))
        out.write(rec.tobytes())


def write_mesh_plate(path, meshes, items):
    """One 3MF holding the meshes of one plate (the plain 3MF core format)."""
    sizes = {name: tuple(np.ptp(v, axis=0)[:2]) for name, (v, _) in meshes.items()}
    objects, build_items = [], []
    for i, (label, name, x, y) in enumerate(plate_layout(sizes, items), start=1):
        v, f = meshes[name]
        v = v + [x, y, 0.0]
        verts = "".join(f'<vertex x="{a:.4f}" y="{b:.4f}" z="{c:.4f}"/>' for a, b, c in v)
        tris = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in f)
        objects.append(f'<object id="{i}" name="{label}" partnumber="{label}" type="model"><mesh>'
                       f"<vertices>{verts}</vertices><triangles>{tris}</triangles></mesh></object>")
        build_items.append(f'<item objectid="{i}"/>')
    model = ('<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" '
             'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
             f'<resources>{"".join(objects)}</resources><build>{"".join(build_items)}</build></model>')
    types = ('<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
             '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
             '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>'
            "</Relationships>")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", types)
        z.writestr("_rels/.rels", rels)
        z.writestr("3D/3dmodel.model", model)


def reference_parts(model):
    refs = [(f"ref_raspberry_pi_{model}", make_pi(PI_BOARDS[model]), (0.1, 0.5, 0.2)),
            ("ref_fan", make_fan(), (0.2, 0.2, 0.22))]
    if SWITCH_HOLE_D > 0:
        refs.append(("ref_power_button", make_switch(), (0.75, 0.75, 0.78)))
    return refs


def report(name, shape):
    bb = shape.bounding_box()
    print(f"{name:9s} {bb.size.X:6.1f} x {bb.size.Y:6.1f} x {bb.size.Z:5.1f} mm  "
          f"zmin={bb.min.Z:+.3f}  vol={shape.volume / 1000:6.2f} cm3  valid={shape.is_valid}")


def main():
    out = Path(__file__).resolve().parent
    for sub in ("stl", "step", "3mf"):
        (out / sub).mkdir(exist_ok=True)

    shared = build_shared()
    shared_printable = to_print_orientation(shared)
    for name, shape in shared_printable.items():
        export_stl(shape, str(out / "stl" / f"{name}.stl"), tolerance=0.01, angular_tolerance=0.1)
        report(name, shape)

    v, f = beak_mesh()
    meshes = {"beak": (mesh_to_bed(v), f)}
    for name, (v, f) in meshes.items():
        write_stl(out / "stl" / f"{name}.stl", v, f)
        size = np.ptp(v, axis=0)
        print(f"{name:9s} {size[0]:6.1f} x {size[1]:6.1f} x {size[2]:5.1f} mm  zmin={v[:, 2].min():+.3f}  "
              f"vol={mesh_volume(v, f) / 1000:6.2f} cm3  triangles={len(f)}  open edges={mesh_open_edges(f)}")

    for n, model in enumerate(PI_BOARDS):
        tag = f"pi{model}"
        board = build_board(PI_BOARDS[model])
        printable = {**to_print_orientation(board), **shared_printable}
        for name in PER_BOARD:
            export_stl(printable[name], str(out / "stl" / f"{name}_{tag}.stl"), tolerance=0.01, angular_tolerance=0.1)
            report(f"{name}_{tag}", printable[name])

        # the base and the body once for each board, every other plate once
        for plate, items in PLATES.items():
            per_board = any(name in PER_BOARD for name, _ in items)
            if not per_board and n > 0:
                continue
            path = out / "3mf" / (f"{plate}_{tag}.3mf" if per_board else f"{plate}.3mf")
            if items[0][0] in meshes:
                write_mesh_plate(path, meshes, items)
            else:
                write_plate(path, printable, items)

        # assembled STEP for each board (for Fusion / FreeCAD / Onshape) + reference parts.
        # The beak is a mesh, so it is not in it
        parts = {**board, **shared, "eye_2": make_eye(-1)}
        kids = []
        for name, shape in parts.items():
            shape.label = name
            shape.color = Color(*COLORS[name.split("_")[0]])
            kids.append(shape)
        for name, shape, col in reference_parts(model):
            shape.label = name
            shape.color = Color(*col)
            kids.append(shape)
        export_step(Compound(children=kids, label=f"penguin_{tag}"), str(out / "step" / f"penguin_assembly_{tag}.step"))
    print("written to", out)


def assembled(dst, model):
    """Every part where it sits in the assembled case, for rendering and the website: the
    printed parts cut for `model`, its board, the card, the fan, the button, feet and screws."""
    dst.mkdir(parents=True, exist_ok=True)
    pi = PI_BOARDS[model]
    shapes = build(pi)
    shapes["eye_2"] = make_eye(-1)
    for name, shape, _ in reference_parts(model):
        shapes[name] = shape
    shapes[f"ref_raspberry_pi_{model}"], shapes["ref_sd_card"] = make_pi(pi, card=False), make_sd_card(pi)   # the card in a colour of its own
    shapes["ref_feet"], shapes["ref_screws"] = make_hardware()
    for name, shape in shapes.items():
        export_stl(shape, str(dst / f"{name}.stl"), tolerance=0.02, angular_tolerance=0.15)
    v, f = beak_mesh()
    write_stl(dst / "beak.stl", place_beak(v), f)
    print(f"assembled STLs for the Pi {model} written to", dst)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--assembled":
        # assembled-position STLs for rendering: uv run penguin_case.py --assembled DIR [--board 4|5]
        board = int(sys.argv[sys.argv.index("--board") + 1]) if "--board" in sys.argv else 4
        assembled(Path(sys.argv[2]), board)
    else:
        main()
