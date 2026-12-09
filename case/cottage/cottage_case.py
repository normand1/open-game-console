# /// script
# requires-python = ">=3.10"
# dependencies = ["build123d", "numpy", "scikit-image", "fast-simplification"]
# ///
"""
MOONBELL COTTAGE - Raspberry Pi 4 Model B or Raspberry Pi 5 case: a white cottage with
a purple shingle roof, a blue door with a gold moon on it, and two shuttered windows
(parametric CAD source).

Regenerate every output file with:

    uv run cottage_case.py

Printed parts (all print without supports):
    base      black   floor, Pi posts, the slots along the front, the way in to the
                      microSD card at the -X end
    walls     white   the four walls and the ceiling, with every socket opening.
                      Printed upside-down, standing on the ceiling
    attic     white   the block under the roof: both gables and their vents, the fan's
                      pocket.  Printed as it stands
    roof      purple  the shingles, in one piece.  Printed standing on one gable end
    door      blue    printed lying on its back
    shutter   blue    two the same, printed lying on their backs
    moon      gold    printed lying on its back

The two boards have their sockets in different places, so the base and the walls are
written once for each (base_pi4, walls_pi4, base_pi5, walls_pi5).  The other parts fit
both.

The moon is not drawn from boxes and cylinders like the rest.  It is a field of
distances turned into a mesh, so it is in the STL and 3MF files but not in the STEP file.

Every part starts on the bed as one piece, and nothing leans for long while it stands
alone (../print_check.py makes both checks on the STL files).  The walls' socket openings
run down to their lower edge, so the walls print with that edge up.

Coordinate frame of the assembled case (mm):
    X  along the front: USB / Ethernet at +X, the microSD card and the power button at -X
    Y  front to back: the door at +Y, USB-C / HDMI / audio at -Y.  The ridge runs along Y
    Z  up, 0 = underside of the base
"""
import struct
import sys
import zipfile
from math import atan, cos, degrees, pi, radians, sin, sqrt
from pathlib import Path

import numpy as np
from build123d import *

C, MIN, MAX = Align.CENTER, Align.MIN, Align.MAX

# ============================================================================
# PARAMETERS
# ============================================================================

# ---- the house -----------------------------------------------------------------
HL = 50.2                # half-length of the walls (along X, the gable faces)
WS = 34.5                # ... and their half-depth (along Y)
R0 = 3.0                 # corner radius of the walls, seen from above
WALL = 2.4
CEIL_T = 2.6             # the ceiling: what the walls stand on while they print
FLOOR = 2.4
Z_RIM = 9.0              # top of the black base = lower edge of the white walls
Z_DIP = 7.2              # the base dips to here under the back sockets, so a plug's moulding clears it
Z_CEIL = 33.0            # underside of the ceiling
BASE_IN = 1.0            # the base stands this far inside the walls' faces
BASE_WALL = 3.0
LIP_H = 1.6              # a lip on the base, inside the front and -X walls, finds the walls' place
FIT = 0.25               # generic clearance between printed parts
SLOT_X, SLOT_L, SLOT_Z0, SLOT_Z1 = (-27.5, -9.0, 9.0, 27.5), 9.0, 4.4, 6.6   # air slots, front of the base

# ---- the roof ------------------------------------------------------------------
PITCH_T = 0.48           # rise of the roof per mm across (about 26 deg)
EAVE_UP = 1.6            # the attic block is this tall where it meets the side walls
EAVE_OUT = 5.3           # the roof reaches this far past the side walls ...
GABLE_OUT = 3.2          # ... and this far past the gables
JETTY = 0.8              # the gables stand this far proud of the walls below them
ROOF_T = 2.2             # the roof under its shingles
ROOF_CL = 0.25           # gap between roof and attic block
RIDGE_FLAT = 4.0         # the attic block is flat on top for this width
RIDGE_R = 3.6            # the roll along the ridge
COURSES, TABS = 5, 5     # rows of shingles on each side, shingles in a row
SH_TIP = 2.0             # how thick a shingle is at its round end
SH_EAVE, SH_RIDGE = 2.0, 3.5   # the rows stop this far from the eave, and from the ridge
GABLE_T = 2.4            # thickness of the gable walls
VENTS = [(4.0, 28.0), (9.0, 20.0), (14.0, 10.0)]   # slots in each gable: (height above the walls, width)
VENT_H = 2.6

# ---- Raspberry Pi 4 Model B and Raspberry Pi 5 (official mechanical drawings) ----
# Both boards are 85 x 56 mm with the same four holes.  Board coordinates, mm: x from
# the microSD end along the USB-C / HDMI edge, y from that edge.
PI_L, PI_W, PI_T = 85.0, 56.0, 1.5
PI_HOLES = [(3.5, 3.5), (61.5, 3.5), (3.5, 52.5), (61.5, 52.5)]   # 58 x 49
# Where the two differ: socket centres, the height of a micro-HDMI socket, the middle
# of the processor, and the microSD card under the board (the middle of the card in y,
# and how far its end stands out past the board's edge).  The same figures as the
# Arcade Wedge's (../arcade_wedge/arcade_wedge_case.py)
PI_BOARDS = {
    4: {"name": "Raspberry Pi 4 Model B",
        "usb": (9.0, 27.0), "eth": 45.75,                  # +X wall (y)
        "usbc": 11.2, "hdmi": (26.0, 39.5), "hdmi_h": 3.0, "av": 54.0,   # back wall (x)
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
USB_FACE_INSET = 1.0     # USB faces sit this far inside the end wall's outer face
PORT_GAP = 0.4           # PCB port edge -> inner face of the back wall
USB_HALF, ETH_HALF = 7.5, 8.4
SD_GAP = 9.0             # room between the microSD end of the board and the -X wall

# ---- fasteners -----------------------------------------------------------------
M3_CLEAR = 3.4
M3_PILOT = 2.8           # M3 screws self-tap into printed plastic
M3_HEAD_D = 6.6
M25_CLEAR = 2.9
BASE_GRIP = 2.6          # base left under the head of each base screw
BASE_SCREWS = [(-44.0, -28.7), (-44.0, 28.7), (18.0, 28.7), (44.0, 28.7)]   # base -> walls
BOSS_L, BOSS_D, BOSS_H = 7.6, 6.8, 7.0           # blocks inside the walls they thread into
CORE_SCREWS = [(-32.0, -14.0), (-32.0, 14.0), (32.0, -14.0), (32.0, 14.0)]   # ceiling -> attic block
CORE_PILOT = 6.4
RIDGE_SCREWS_Y = (-26.0, 26.0)                   # attic block -> roof, from inside the block
RIDGE_SEAT = 3.5         # attic block left under the head of each ridge screw
RIDGE_PILOT = 4.8
FOOT_D, FOOT_RECESS = 12.4, 0.8                  # stick-on 12 mm rubber feet
FEET = [(-34.0, -20.0), (-34.0, 20.0), (34.0, -20.0), (34.0, 20.0)]

# ---- fan: CanaKit Raspberry Pi Fan (RSP-FAN, 30 x 30 mm), lying on the ceiling ---
FAN_SIZE = 30.0
FAN_T = 7.0              # frame thickness of the reference model
FAN_T_MAX = 7.6          # thickest fan the pocket takes
FAN_SLOT = FAN_T_MAX + 0.2
FAN_FIT = 0.2            # side clearance
FAN_GRIP = 0.25          # two ridges that pinch the fan so it cannot rattle
FAN_HOLE_D = 28.0        # hole in the ceiling under it
SILL_H, SILL_T = 4.0, 2.0                        # what stops the fan sliding along the attic
WIRE_W, WIRE_L = 3.5, 12.0                       # room round one corner of the fan for its lead

# ---- power button: 12 mm momentary push button in the -X wall ------------------
SWITCH_HOLE_D = 12.4     # hole for an M12-thread panel button (0 = no hole)
BTN_Y, BTN_Z = 0.0, 24.0

# ---- the microSD card: an opening at the foot of the -X wall, under the button ----
# The card's end is 9 mm inside the wall's face (9.7 on a Pi 5), under the edge of the board.  The
# opening runs from the table up past the card, and the base's floor is cut away behind
# it, so a fingertip slides in along the table, under the board, to the card's face
SD_HOLE_W = 24.0         # width of the opening (0 = none)
SD_HOLE_OFF = 3.7        # its middle is this far toward the front from the card's middle: under the button on a Pi 4
SD_HOLE_TOP = 14.0       # its top.  The button's rim starts at 16.5
SD_HOLE_R = 4.0          # its rounded top corners
SD_FLOOR_PAST = 4.0      # the floor is cut away this far in past the card's end (which is 9 mm in from the wall's face, 9.7 on a Pi 5)

# ---- the front -----------------------------------------------------------------
DOOR_W, DOOR_STRAIGHT, DOOR_T = 24.0, 9.0, 2.0   # the door: width, height below its round top, thickness
FRAME_W, FRAME_H = 3.6, 2.6                      # the frame round it: width at the wall, how far it stands out
SHUT_X, SHUT_Z = 30.0, 22.6                      # middle of each window
SHUT_W, SHUT_H, SHUT_T, SHUT_SAG = 16.0, 17.6, 4.0, 2.2
SHUT_SCREWS = [(2.0, 6.6), (-2.0, -6.6)]   # two M2.5 screws per shutter, from the middle of the window: (across, up)
SHUT_PILOT = 3.3
PAD = 0.6                # the wall is this much thicker round each shutter screw
WIN_R, WIN_RI = 4.2, 1.8                         # the star in each shutter: tips, notches
SILL_W, SILL_Z0, SILL_OUT = 20.0, 10.4, 2.2      # the ledge under each window

# ---- the moon (sizes in mm; u = to the right seen from the front, v = up) --------
MOON_R, MOON_RI, MOON_OFF, MOON_TURN = 7.0, 5.2, 4.4, 20.0   # outer circle, the bite, how far over, which way (deg)
MOON_H = 6.4             # how far it stands up
MOON_PUFF = 3.0          # how full it is: 2 = round as a ball in section, more = steeper sides and a flatter top
MOON_SINK = 0.4          # it sits this deep in the door, so it cannot turn on its one screw
MOON_DZ = 11.5           # its middle, above the foot of the door
MOON_PILOT_DEPTH = 4.4
MOON_STEP, MOON_FACES = 0.15, 16000              # grid it is sampled on (mm), triangles kept

# ============================================================================
# DERIVED GEOMETRY
# ============================================================================
Z_BOX0 = Z_RIM + 0.05                            # underside of the walls
Z_BOX = Z_CEIL + CEIL_T                          # top of the walls, where the attic block sits
COS_P = 1.0 / sqrt(1.0 + PITCH_T ** 2)
PITCH_DEG = degrees(atan(PITCH_T))
ROOF_TV = ROOF_T / COS_P                         # the roof's thickness measured straight up
EX = HL + EAVE_OUT                               # where the eaves end
YG = WS + JETTY                                  # the gable faces
YR = YG + GABLE_OUT                              # where the roof ends, front and back
U_EAVE = EX / COS_P                              # ridge to eave, measured down the slope
SH_E = (U_EAVE - SH_EAVE - SH_RIDGE) / COURSES   # how much of each row shows
TAB_R = YR / TABS                                # radius of a shingle's round end
SH_O = TAB_R + 1.0                               # how far a row runs on under the row above
SH_G = SH_TIP / (SH_E + SH_O)                    # how fast a row thins toward the ridge

# Pi placement, not turned: microSD toward -X, USB / Ethernet out of the +X wall
PI_X0 = HL - USB_FACE_INSET - PI_USB_OVERHANG - PI_L
PI_Y0 = -(WS - WALL) + PORT_GAP
PI_Z = Z_RIM + PI_LIFT                           # underside of the PCB
PI_TOP = PI_Z + PI_T                             # top of the PCB (port heights are from here)
BAY_MARGIN = 2.0                                 # the dip under the back sockets reaches this far past their openings

# the attic: a passage under the ridge, 45 deg each side so it prints, with the fan in its middle
FAN_HW = FAN_SIZE / 2 + FAN_FIT
Z_TA = Z_BOX + FAN_SLOT + FAN_HW                 # where the passage's two sides would meet
Z_TT = Z_TA - 2.7                                # ... it is cut off flat here
YT = YG - GABLE_T                                # inside faces of the gables

DOOR_Z0 = Z_BOX0                                 # foot of the door
MOON_Z = DOOR_Z0 + MOON_DZ
MOON_A = radians(MOON_TURN)
MOON_BELLY = MOON_R + MOON_OFF - MOON_RI         # the moon's width at its fattest
MOON_SCREW = (-(MOON_R - MOON_BELLY / 2) * cos(MOON_A), -(MOON_R - MOON_BELLY / 2) * sin(MOON_A))   # (u, v)
Y_DOOR = WS + DOOR_T                             # face of the door
SHUT_RAD = (SHUT_W ** 2 / 4 + SHUT_SAG ** 2) / (2 * SHUT_SAG)   # the curve along the top of a shutter


def pi_xy(x, y):
    return (PI_X0 + x, PI_Y0 + y)


def roof_zin(x):
    """Underside of the roof at x."""
    return Z_BOX + EAVE_UP + ROOF_CL + (HL - abs(x)) * PITCH_T


Z_CF = roof_zin(RIDGE_FLAT / 2) - ROOF_CL        # the flat top of the attic block
Z_OA = roof_zin(0) + ROOF_TV                     # where the roof's two sides meet, under the shingles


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


def rounded_plate(inset, z0, z1):
    """The walls' outline, moved `inset` mm inward, from z0 to z1."""
    return Pos(0, 0, z0) * extrude(RectangleRounded(2 * (HL - inset), 2 * (WS - inset), max(R0 - inset, 0.3)), z1 - z0)


def boss_box(x, y, z0, z1, grow=0.0):
    """Block against the front or back wall that one base screw threads into."""
    s = 1 if y > 0 else -1
    yi = WS - WALL
    return box_between(x - BOSS_L / 2 - grow, x + BOSS_L / 2 + grow, s * (yi - BOSS_D - grow), s * (yi + 0.01), z0, z1)


def star_points(r_tip, r_in):
    """A five-pointed star, one point up."""
    return [((r_tip, r_in)[i % 2] * cos(pi / 2 + i * pi / 5), (r_tip, r_in)[i % 2] * sin(pi / 2 + i * pi / 5))
            for i in range(10)]


# ============================================================================
# SHARED: socket openings
# ============================================================================
def port_cutters(pi):
    """Every socket opening of board `pi`.  They run down to the walls' lower edge: the
    walls are lowered over a Pi that is already screwed down, and the base closes them.
    Printed upside-down they are open at the top, so nothing bridges over them."""
    cuts = []
    zb = Z_BOX0 - 1.0
    y0, y1 = -WS - 2.0, -(WS - WALL) + 1.0              # through the back wall
    x, _ = pi_xy(pi["usbc"], 0)                         # USB-C power
    cuts.append(box_between(x - 6.5, x + 6.5, y0, y1, zb, PI_TOP + 1.6 + 3.6))
    for xp in pi["hdmi"]:                               # 2x micro-HDMI: 2.5 mm over the socket
        x, _ = pi_xy(xp, 0)
        cuts.append(box_between(x - 5.8, x + 5.8, y0, y1, zb, PI_TOP + 1.5 + 4.0 + (pi["hdmi_h"] - 3.0)))
    if pi["av"] is not None:                            # 3.5 mm AV jack (a Pi 4's)
        x, _ = pi_xy(pi["av"], 0)
        cuts.append(box_between(x - 4.5, x + 4.5, y0, y1, zb, PI_TOP + 3.0))
        cuts.append(cyl_y(x, PI_TOP + 3.0, 4.5, y0, y1))

    x0, x1 = HL - WALL - 1.0, HL + 2.0                  # through the +X wall
    for yp in pi["usb"]:                                # 2x dual USB-A
        _, y = pi_xy(0, yp)
        cuts.append(box_between(x0, x1, y - USB_HALF, y + USB_HALF, zb, PI_TOP + 16.6))
    _, y = pi_xy(0, pi["eth"])                          # Ethernet
    cuts.append(box_between(x0, x1, y - ETH_HALF, y + ETH_HALF, zb, PI_TOP + 14.1))
    return cuts


def bay(pi):
    """(x0, x1): the back sockets' openings end to end, and BAY_MARGIN past each end.
    The base dips there."""
    x0 = pi_xy(pi["usbc"], 0)[0] - (6.5 + BAY_MARGIN)
    last, half = (pi["av"], 4.5) if pi["av"] is not None else (max(pi["hdmi"]), 5.8)
    return x0, pi_xy(last, 0)[0] + (half + BAY_MARGIN)


def sd_place(pi):
    """(y of the middle of the way in to the card, how far in from the wall's face the
    base's floor is cut away).  Both follow the card: on a Pi 5 it is 0.3 mm nearer the
    back and 0.7 mm further in than on a Pi 4."""
    sd_y, sd_out = pi["sd"]
    return PI_Y0 + sd_y + SD_HOLE_OFF, (PI_X0 - sd_out + HL) + SD_FLOOR_PAST


def sd_hole(pi, z0, x1):
    """The opening for the microSD card: from z0 up to SD_HOLE_TOP, its top corners
    rounded, from outside the -X wall in to x1."""
    w, r, z1, x0 = SD_HOLE_W / 2, SD_HOLE_R, SD_HOLE_TOP, -HL - 1.0
    y = sd_place(pi)[0]
    ya, yb = y - w, y + w
    return (box_between(x0, x1, ya, yb, z0, z1 - r) + box_between(x0, x1, ya + r, yb - r, z1 - r - 0.01, z1)
            + cyl_x(ya + r, z1 - r, r, x0, x1) + cyl_x(yb - r, z1 - r, r, x0, x1))


def sd_floor_cut(pi):
    """The floor taken away behind the opening, its inner corners rounded."""
    y, floor_in = sd_place(pi)
    w, r, x0, x1 = SD_HOLE_W / 2, SD_HOLE_R, -HL - 1.0, -HL + floor_in
    ya, yb = y - w, y + w
    return (box_between(x0, x1 - r, ya, yb, -1, FLOOR + 0.5) + box_between(x1 - r - 0.01, x1, ya + r, yb - r, -1, FLOOR + 0.5)
            + cyl_z(x1 - r, ya + r, r, -1, FLOOR + 0.5) + cyl_z(x1 - r, yb - r, r, -1, FLOOR + 0.5))


def usb_dividers(pi):
    """(y0, y1) of the two strips of wall left between the end sockets."""
    y = PI_Y0
    ops = sorted([(yp, USB_HALF) for yp in pi["usb"]] + [(pi["eth"], ETH_HALF)])
    return tuple((y + a + ha, y + b - hb) for (a, ha), (b, hb) in zip(ops, ops[1:]))


# ============================================================================
# PART: BASE
# ============================================================================
def make_base(pi):
    g = BASE_IN + BASE_WALL
    base = rounded_plate(BASE_IN, 0, Z_RIM)
    base = chamfer(base.edges().group_by(Axis.Z)[0], 1.0)

    floor_cut = rounded_plate(g, FLOOR, Z_RIM + 1)
    for x, y in BASE_SCREWS:                             # ... but not under the screw blocks
        floor_cut -= boss_box(x, y, FLOOR - 1, Z_RIM + 2, grow=0.6)
    base -= floor_cut

    # a lip inside the front wall and the -X wall, where there is room beside the Pi
    lip = rounded_plate(WALL + FIT, Z_RIM - 0.01, Z_RIM + LIP_H) - rounded_plate(g, Z_RIM - 1, Z_RIM + LIP_H + 1)
    lip &= box_between(-HL, -HL + g + 1.0, -WS, WS, 0, 99) + box_between(-HL, HL, WS - g - 1.0, WS, 0, 99)
    for x, y in BASE_SCREWS:
        lip -= boss_box(x, y, Z_RIM - 1, Z_RIM + LIP_H + 1, grow=0.5)
    base += lip

    # under the back sockets the moulding of a plug wants to be: dip the base there,
    # with a slope at each end
    (x0, x1), rise = bay(pi), Z_RIM + 1 - Z_DIP
    base -= xz_prism([(x0, Z_DIP), (x1, Z_DIP), (x1 + rise, Z_RIM + 1), (x0 - rise, Z_RIM + 1)],
                     -WS - 1, -(WS - g) + 0.5)

    # Pi standoffs
    for hx, hy in PI_HOLES:
        x, y = pi_xy(hx, hy)
        base += cyl_z(x, y, POST_D / 2, FLOOR - 0.01, PI_Z)
        base -= cyl_z(x, y, PI_SCREW_PILOT / 2, PI_Z - 6.0, PI_Z + 0.1)

    # screws up into the walls: clearance hole, and a deep recess for the pan head
    for x, y in BASE_SCREWS:
        base -= cyl_z(x, y, M3_CLEAR / 2, -1, Z_RIM + 1)
        base -= cyl_z(x, y, M3_HEAD_D / 2, -0.01, Z_RIM - BASE_GRIP)

    # air slots along the front, as on the picture
    zm, r = (SLOT_Z0 + SLOT_Z1) / 2, (SLOT_Z1 - SLOT_Z0) / 2
    ya, yb = WS - g - 1.0, WS + 1.0
    for x in SLOT_X:
        h = SLOT_L / 2 - r
        base -= box_between(x - h, x + h, ya, yb, SLOT_Z0, SLOT_Z1)
        base -= cyl_y(x - h, zm, r, ya, yb) + cyl_y(x + h, zm, r, ya, yb)

    # the way in to the microSD card: through the end wall and the lip, and the floor
    # behind them, so a fingertip on the table gets under the card
    if SD_HOLE_W > 0:
        base -= sd_hole(pi, -1.0, -HL + g + 0.5)
        if SD_FLOOR_PAST > 0:
            base -= sd_floor_cut(pi)

    for fx, fy in FEET:
        base -= cyl_z(fx, fy, FOOT_D / 2, -0.01, FOOT_RECESS)
    return base


# ============================================================================
# PART: WALLS
# ============================================================================
def arch(grow=0.0, drop=0.0):
    """The door's outline in (x, z), `grow` mm bigger all round and run on `drop` mm
    below its foot."""
    shape = (Pos(0, DOOR_Z0 + DOOR_STRAIGHT / 2 - drop / 2) * Rectangle(DOOR_W + 2 * grow, DOOR_STRAIGHT + drop)
             + Pos(0, DOOR_Z0 + DOOR_STRAIGHT) * Circle(DOOR_W / 2 + grow))
    return shape & Pos(0, DOOR_Z0 - drop + 50.0) * Rectangle(200.0, 100.0)      # nothing below the foot


def wire_slots(z0, z1):
    """The way down through the ceiling for the fan's lead: round one corner of the fan."""
    xa, xb = -FAN_HW - WIRE_W, -FAN_HW - 0.3
    ya, yb = FAN_HW - WIRE_L, FAN_HW + SILL_T + 0.3
    return (box_between(xa, xb, ya, yb + 2.9, z0, z1)
            + box_between(xa, -FAN_HW + WIRE_L, yb, yb + 2.9, z0, z1))


def make_walls(pi):
    outer = rounded_plate(0, Z_BOX0, Z_BOX)
    outer = chamfer(outer.edges().group_by(Axis.Z)[0], 0.6)
    walls = outer - rounded_plate(WALL, Z_BOX0 - 1, Z_CEIL)

    # The walls print upside-down.  Whatever stands out from them is sloped at 45 deg
    # on the side that faces up in use, which is the side that faces the bed in print.

    # the frame round the door: upright inside, sloped all round outside
    frame = loft([Plane.XZ.offset(-(WS - 0.01)) * arch(FRAME_W, 4.0),
                  Plane.XZ.offset(-(WS + FRAME_H)) * arch(FRAME_W - FRAME_H, 4.0)])
    frame -= xz_solid(arch(FIT, 6.0), WS, WS + FRAME_H + 1)
    walls += frame & box_between(-HL, HL, WS - 1, WS + 10, Z_BOX0, Z_BOX)

    yi = WS - WALL
    for s in (-1, 1):
        x = s * SHUT_X
        # the ledge under the window
        walls += yz_prism([(WS - 0.01, SILL_Z0), (WS + SILL_OUT, SILL_Z0), (WS + SILL_OUT, SILL_Z0 + 0.6),
                           (WS - 0.01, SILL_Z0 + 0.6 + SILL_OUT)], x - SILL_W / 2, x + SILL_W / 2)
        # the window: a star-shaped hole behind the star in the shutter.  Its lowest notch
        # is left out: upside-down that notch would be a point of wall starting in mid-air
        star = star_points(WIN_R + 0.3, WIN_RI + 0.2)
        walls -= xz_solid(Pos(x, SHUT_Z) * Polygon(*(star[:5] + star[6:]), align=None), yi - 2.0, WS + 0.1)
        # two screws into the shutter, through a wall made a little thicker round them
        for dx, dz in SHUT_SCREWS:
            walls += Pos(x + dx, yi + 0.01, SHUT_Z + dz) * Rot(90, 0, 0) * Cone(3.3 + PAD, 3.3, PAD + 0.01, align=(C, C, MIN))
            walls -= cyl_y(x + dx, SHUT_Z + dz, M25_CLEAR / 2, yi - PAD - 1.0, WS + 0.1)

    # one screw through the wall and the door into the moon
    walls -= cyl_y(-MOON_SCREW[0], MOON_Z + MOON_SCREW[1], M3_CLEAR / 2, yi - 1.0, WS + FRAME_H + 1)

    # blocks the four base screws thread into.  The end of each block that faces the
    # bed in print slopes back to the wall at 45 deg
    z1 = Z_BOX0 + BOSS_H
    for x, y in BASE_SCREWS:
        s = 1 if y > 0 else -1
        walls += boss_box(x, y, Z_BOX0, z1)
        walls += yz_prism([(s * (yi + 0.01), z1 - 0.5), (s * (yi - BOSS_D), z1 - 0.5),
                           (s * (yi - BOSS_D), z1), (s * (yi + 0.01), z1 + BOSS_D + 0.01)],
                          x - BOSS_L / 2, x + BOSS_L / 2)
    for x, y in BASE_SCREWS:
        walls -= cyl_z(x, y, M3_PILOT / 2, Z_BOX0 - 0.01, z1 - 0.6)

    # the strips between the USB / Ethernet sockets, thickened above the Pi's board.
    # They end the print as two posts 20 mm tall, so they need the stiffness
    xi = HL - WALL
    z0, z1 = PI_TOP + 0.6, PI_TOP + 16.6
    prof = [(xi + 0.3, z0), (xi - 3.0, z0), (xi - 3.0, z1), (xi + 0.3, z1 + 3.3)]
    for ya, yb in usb_dividers(pi):
        walls += xz_prism(prof, ya, yb)

    for c in port_cutters(pi):
        walls -= c

    if SWITCH_HOLE_D > 0:
        walls -= cyl_x(BTN_Y, BTN_Z, SWITCH_HOLE_D / 2, -HL - 1, -HL + WALL + 1)
    # the top of the way in to the microSD card: open at the walls' lower edge, so it
    # is open at the top as they print
    if SD_HOLE_W > 0:
        walls -= sd_hole(pi, Z_BOX0 - 1.0, -HL + WALL + 1.0)

    # ceiling: the fan's hole, the way down for its lead, four screws up into the attic
    # block.  This flat face is what the walls stand on while they print
    walls -= cyl_z(0, 0, FAN_HOLE_D / 2, Z_CEIL - 1, Z_BOX + 1)
    walls -= wire_slots(Z_CEIL - 1, Z_BOX + 1)
    for x, y in CORE_SCREWS:
        walls -= cyl_z(x, y, M3_CLEAR / 2, Z_CEIL - 1, Z_BOX + 1)
    return walls


# ============================================================================
# PART: ATTIC BLOCK
# ============================================================================
def passage(y0, y1):
    """The hollow under the ridge: 45 deg each side, cut off flat on top, open below."""
    z0 = Z_BOX - 1.0
    return xz_prism([(-(Z_TA - z0), z0), (-(Z_TA - Z_TT), Z_TT), (Z_TA - Z_TT, Z_TT), (Z_TA - z0, z0)], y0, y1)


def make_attic():
    zb, f = Z_BOX, RIDGE_FLAT / 2
    ze = roof_zin(HL) - ROOF_CL
    block = xz_prism([(-HL, zb), (-HL, ze), (-f, Z_CF), (f, Z_CF), (HL, ze), (HL, zb)], -YG, YG)
    block &= Pos(0, 0, zb - 1) * extrude(RectangleRounded(2 * HL, 2 * YG, R0 + JETTY), 60)
    for s in (-1, 1):                                    # the gables overhang the walls: ease the edge
        block -= yz_prism([(s * (YG + 0.01), zb - 0.01), (s * (YG - 0.5), zb - 0.01), (s * (YG + 0.01), zb + 0.5)],
                          -HL - 1, HL + 1)

    # the passage from gable to gable.  In its middle it is only as wide as the fan,
    # and a low wall each end of the fan stops it sliding along
    hollow = passage(-YT, YT)
    ys = FAN_HW + SILL_T
    for s in (-1, 1):
        hollow -= box_between(s * FAN_HW, s * 60, -ys, ys, zb - 2, Z_TT + 1)
        hollow -= box_between(-FAN_HW, FAN_HW, s * FAN_HW, s * ys, zb - 2, zb + SILL_H)
    # ... except round one corner, where the fan's lead comes out and goes down
    hollow += passage(FAN_HW - WIRE_L, ys) & box_between(-FAN_HW - WIRE_W, -FAN_HW + 0.01, -99, 99, 0, 99)
    hollow += box_between(-FAN_HW, -FAN_HW + WIRE_L, FAN_HW - 0.01, ys + 0.01, zb - 2, zb + SILL_H + 0.01)
    block -= hollow

    # two ridges pinch the fan
    g = FAN_GRIP
    for s, ya in ((1, -0.6), (-1, -9.6)):
        block += xz_prism([(s * (FAN_HW + 0.01), zb + 0.6), (s * (FAN_HW - g), zb + 1.6),
                           (s * (FAN_HW - g), zb + 6.0), (s * (FAN_HW + 0.01), zb + 6.0 + g)], ya, ya + 1.2)

    # the vents in both gables
    for s in (-1, 1):
        for dz, w in VENTS:
            block -= box_between(-w / 2, w / 2, s * (YT - 1), s * (YG + 1), zb + dz, zb + dz + VENT_H)

    # four screws come up through the ceiling into it
    for x, y in CORE_SCREWS:
        block -= cyl_z(x, y, M3_PILOT / 2, zb - 0.01, zb + CORE_PILOT)
        block -= Pos(x, y, zb + CORE_PILOT - 0.01) * Cone(M3_PILOT / 2, 0, M3_PILOT / 2, align=(C, C, MIN))
    # two go up through its top into the roof, from inside the passage
    for y in RIDGE_SCREWS_Y:
        block -= cyl_z(0, y, M3_HEAD_D / 2 + 0.1, Z_TT - 3.0, Z_CF - RIDGE_SEAT)
        block -= cyl_z(0, y, M3_CLEAR / 2, Z_CF - RIDGE_SEAT - 0.1, Z_CF + 1)
    return block


# ============================================================================
# PART: ROOF
# ============================================================================
def shingles():
    """The rows of shingles on one side of the roof, drawn flat: x = down the slope from
    the ridge, y = along the ridge, z = out of the roof.  Each row is a wedge, thickest at
    its round ends, that runs on under the row above.  The round ends slope at 45 deg, so
    the roof prints standing on a gable end."""
    rows = []
    for k in range(COURSES):
        u_tip = U_EAVE - SH_EAVE - k * SH_E
        ua, uc, ub = max(u_tip - SH_E - SH_O, 0.3), u_tip - TAB_R, u_tip + SH_TIP + 1.0
        row = box_between(ua, uc, -YR - 1, YR + 1, -0.6, SH_TIP + 0.5)
        count, first = (TABS, -YR + TAB_R) if k % 2 == 0 else (TABS + 1, -YR)
        for j in range(count):
            row += Pos(uc, first + 2 * TAB_R * j, -0.6) * Cone(TAB_R + SH_TIP + 0.6, TAB_R, SH_TIP + 0.6, align=(C, C, MIN))

        def top(u):
            return SH_TIP - (u_tip - u) * SH_G
        row &= xz_prism([(ua - 0.1, -0.7), (ub, -0.7), (ub, top(ub)), (ua - 0.1, top(ua - 0.1))], -YR - 2, YR + 2)
        rows.append(row)
    return union(rows)


def make_roof():
    f, zf, ze = RIDGE_FLAT / 2, Z_CF + ROOF_CL, roof_zin(EX)
    roof = xz_prism([(-EX, ze), (-f, zf), (f, zf), (EX, ze), (EX, ze + ROOF_TV), (0, Z_OA), (-EX, ze + ROOF_TV)], -YR, YR)
    side = Pos(0, 0, Z_OA) * Rot(0, PITCH_DEG, 0) * shingles()
    side &= box_between(0, EX, -YR, YR, 0, 200)
    roof += side
    roof += mirror(side, about=Plane.YZ)
    roof += cyl_y(0, Z_OA - 0.6, RIDGE_R, -YR, YR)                       # the roll along the ridge
    # nothing below the underside
    far = EX + 2.0
    roof -= xz_prism([(-far, roof_zin(far)), (-f, zf), (f, zf), (far, roof_zin(far)), (far, 0), (-far, 0)], -YR - 1, YR + 1)
    for y in RIDGE_SCREWS_Y:
        roof -= cyl_z(0, y, M3_PILOT / 2, zf - 0.01, zf + RIDGE_PILOT)
    return roof


# ============================================================================
# PARTS: DOOR and SHUTTER
# ============================================================================
def crescent(grow):
    """The moon's outline on the door in (x, z), seen from the front (x = -u)."""
    return (Pos(0, MOON_Z) * Circle(MOON_R + grow)
            - Pos(-MOON_OFF * cos(MOON_A), MOON_Z + MOON_OFF * sin(MOON_A)) * Circle(MOON_RI - grow))


def make_door():
    yf = Y_DOOR
    door = xz_solid(arch(), WS + 0.02, yf)
    # two leaves, each with a sunk panel below and a round-topped one above
    sunk = [box_between(-0.3, 0.3, yf - 0.5, yf + 1, DOOR_Z0 - 1, DOOR_Z0 + DOOR_STRAIGHT + DOOR_W)]
    half = DOOR_W / 2
    for s in (-1, 1):
        sunk.append(box_between(s * 2.0, s * (half - 1.6), yf - 0.5, yf + 1, DOOR_Z0 + 1.6, DOOR_Z0 + DOOR_STRAIGHT - 2.0))
        sunk.append(xz_solid(Pos(s * (half + 0.4) / 2, DOOR_Z0 + DOOR_STRAIGHT + 9.6) * Rectangle(half - 3.6, 20.0) & arch(-1.6),
                             yf - 0.5, yf + 1))
    # ... left plain in a round patch where the moon sits, in a shallow bed its own shape
    door -= union(sunk) - xz_solid(Pos(0, MOON_Z) * Circle(MOON_R + 1.2), yf - 1, yf + 2)
    door -= xz_solid(crescent(FIT), yf - MOON_SINK, yf + 1)
    door -= cyl_y(-MOON_SCREW[0], MOON_Z + MOON_SCREW[1], M3_CLEAR / 2, WS - 1, yf + 1)
    return door


def make_shutter(side=1):
    """One pair of shutters, closed, with a star cut through where the two meet."""
    x0, y0, yf = side * SHUT_X, WS + 0.02, WS + SHUT_T
    outline = Pos(x0, SHUT_Z) * Rectangle(SHUT_W, SHUT_H) & Pos(x0, SHUT_Z + SHUT_H / 2 - SHUT_RAD) * Circle(SHUT_RAD)
    sh = xz_solid(outline, y0, yf)
    for dx in (-SHUT_W / 4, 0.0, SHUT_W / 4):            # the gap between the two, and a board line on each
        sh -= box_between(x0 + dx - 0.25, x0 + dx + 0.25, yf - 0.5, yf + 1, SHUT_Z - SHUT_H, SHUT_Z + SHUT_H)
    for sx in (-1, 1):                                   # hinges
        for dz in (-SHUT_H / 4, SHUT_H / 4):
            sh += box_between(x0 + sx * (SHUT_W / 2 - 2.2), x0 + sx * (SHUT_W / 2 + 1.2), y0, yf + 0.5,
                              SHUT_Z + dz - 1.4, SHUT_Z + dz + 1.4)
    sh -= xz_solid(Pos(x0, SHUT_Z) * Polygon(*star_points(WIN_R, WIN_RI), align=None), y0 - 1, yf + 2)
    for dx, dz in SHUT_SCREWS:
        sh -= cyl_y(x0 + dx, SHUT_Z + dz, PI_SCREW_PILOT / 2, y0 - 0.1, WS + SHUT_PILOT)
    return sh


# ============================================================================
# PART: MOON (a field of distances: negative inside, positive outside)
# ============================================================================
def smin(a, b, k):
    """The nearer of two shapes, blended over about k mm where they meet."""
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.minimum(a, b) - h * h * k * 0.25


def smax(a, b, k):
    return -smin(-a, -b, k)


def hole(x, y, z, cx, cy, r, depth, point=0.6):
    """A round hole up from z = 0, `depth` deep at its wall and pointed above that, so
    its top prints without a flat ceiling."""
    q = np.sqrt((x - cx) ** 2 + (y - cy) ** 2)
    return np.maximum(q - r, z - depth - point * (r - q))


def moon_field(u, v, w, holes=True):
    """A puffed-up crescent lying on its back: u to the right seen from the front, v up,
    w out of the door.  Upright at its edge, rounding over to its middle; the two horns
    are rounded where the circles meet."""
    bite = np.sqrt((u - MOON_OFF * cos(MOON_A)) ** 2 + (v - MOON_OFF * sin(MOON_A)) ** 2)
    d2 = smax(np.sqrt(u ** 2 + v ** 2) - MOON_R, MOON_RI - bite, 1.0)
    t = np.clip(-d2 / (0.42 * MOON_BELLY), 0.0, 1.0)
    d = np.maximum(d2, w - MOON_H * np.maximum(1.0 - (1.0 - t) ** MOON_PUFF, 0.0) ** (1.0 / MOON_PUFF))
    if holes:
        d = np.maximum(d, -hole(u, v, w, MOON_SCREW[0], MOON_SCREW[1], M3_PILOT / 2, MOON_PILOT_DEPTH))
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


def moon_mesh():
    """(vertices, triangles) of the moon lying on its back, as it prints."""
    s, r = MOON_STEP, MOON_R + 1.0
    return field_mesh(moon_field, (-r, -r, -s), (r, r, MOON_H + 1.0), s, MOON_FACES)


def place_moon(v):
    """From lying on its back to its place on the door (a turn, not a mirror image)."""
    return np.column_stack([-v[:, 0], Y_DOOR - MOON_SINK + v[:, 2], MOON_Z + v[:, 1]])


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
    if av is not None:                                               # a Pi 4's
        parts.append(blk(2.0, 5.0, 17.0, 39.0, 0, 5.5))             # display connector
        parts.append(blk(43.5, 46.5, 0.5, 22.5, 0, 5.5))            # camera connector
    else:                                                            # a Pi 5's two camera sockets
        for xp in (48.7, 54.9):
            parts.append(blk(xp - 1.6, xp + 1.6, 0.7, 16.2, 0, 4.1))
        parts.append(blk(0.4, 3.0, 16.1, 20.8, 0, 4.1))             # and its power button, on the
        parts.append(blk(-0.45, 0.4, 17.4, 19.5, 0.6, 2.7))         # microSD end (measured off the drawing)
    sd_y, sd_out = pi["sd"]
    parts.append(blk(-sd_out, 12.0, sd_y - 6.0, sd_y + 6.0, -PI_T - 1.5, -PI_T))   # microSD + card
    return union(parts)


def make_fan(thick=FAN_T):
    """30 mm fan lying on the ceiling, in its pocket (frame and hub only)."""
    frame = RectangleRounded(FAN_SIZE, FAN_SIZE, 2.5) - Circle(FAN_SIZE / 2 - 1.0)
    fan = extrude(frame, thick) + Pos(0, 0, 0.5) * Cylinder(8.0, thick - 1.0, align=(C, C, MIN))
    return Pos(0, 0, Z_BOX + 0.02) * fan


def make_switch():
    """Generic 12 mm momentary push button through the -X wall: 15 mm rim outside, M12
    body, 14 mm hex nut inside, about 27 mm deep behind the wall's face incl. terminals."""
    xo = -HL
    return union([cyl_x(BTN_Y, BTN_Z, 7.5, xo - 2.5, xo), cyl_x(BTN_Y, BTN_Z, 5.9, xo, xo + 21.0),
                  cyl_x(BTN_Y, BTN_Z, 8.1, xo + WALL, xo + WALL + 3.0),       # nut, across corners
                  cyl_x(BTN_Y, BTN_Z, 4.0, xo + 21.0, xo + 27.0)])


def make_hardware():
    """Feet and screw heads (preview and fit checking only)."""
    yi = WS - WALL
    feet = [cyl_z(fx, fy, 6.0, -3.5, FOOT_RECESS) for fx, fy in FEET]
    zh = Z_RIM - BASE_GRIP
    heads = [cyl_z(x, y, 2.8, zh - 2.2, zh) for x, y in BASE_SCREWS]
    heads += [cyl_z(x, y, 2.8, Z_CEIL - 2.2, Z_CEIL) for x, y in CORE_SCREWS]
    zh = Z_CF - RIDGE_SEAT
    heads += [cyl_z(0, y, 2.8, zh - 2.2, zh) for y in RIDGE_SCREWS_Y]
    heads += [cyl_z(*pi_xy(hx, hy), 2.3, PI_TOP, PI_TOP + 1.8) for hx, hy in PI_HOLES]
    for s in (-1, 1):
        heads += [cyl_y(s * SHUT_X + dx, SHUT_Z + dz, 2.3, yi - PAD - 1.8, yi - PAD) for dx, dz in SHUT_SCREWS]
    heads.append(cyl_y(-MOON_SCREW[0], MOON_Z + MOON_SCREW[1], 2.8, yi - 2.2, yi))
    return union(feet), union(heads)


# ============================================================================
# BUILD + EXPORT
# ============================================================================
PER_BOARD = ("base", "walls")       # cut for one board; every other part fits both


def build_shared():
    """The printed parts that fit both boards, drawn as solids, in place.  `shutter` is
    the one at +X."""
    return {"attic": make_attic(), "roof": make_roof(), "door": make_door(), "shutter": make_shutter(1)}


def build(model, shared=None):
    """Every printed part for one board (4 or 5), drawn as solids, in place."""
    pi = PI_BOARDS[model]
    parts = {"base": make_base(pi), "walls": make_walls(pi)}
    parts.update(build_shared() if shared is None else shared)
    return parts


def to_print_orientation(parts):
    """Lay each solid on the bed the way it should be printed."""
    turned = dict(parts)                                    # base, attic: as they stand
    turned["walls"] = Rot(180, 0, 0) * parts["walls"]       # on the ceiling
    for name in ("roof", "door", "shutter"):                # roof: on a gable end.  Door, shutter: on their backs
        turned[name] = Rot(90, 0, 0) * parts[name]
    out = {}
    for name, shape in turned.items():
        bb = shape.bounding_box()
        out[name] = Pos(-(bb.min.X + bb.max.X) / 2, -(bb.min.Y + bb.max.Y) / 2, -bb.min.Z) * shape
    return out


def mesh_to_bed(v):
    """The moon prints as it lies: move it to the middle, underside on z = 0."""
    lo, hi = v.min(axis=0), v.max(axis=0)
    return v - [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]]


BLACK, WHITE, PURPLE = (0.07, 0.07, 0.08), (0.95, 0.94, 0.92), (0.46, 0.17, 0.72)
BLUE, GOLD = (0.08, 0.42, 0.85), (0.83, 0.65, 0.16)
COLORS = {"base": BLACK, "walls": WHITE, "attic": WHITE, "roof": PURPLE, "door": BLUE, "shutter": BLUE, "moon": GOLD}

# what goes on each plate: (part, copies).  One plate per filament colour.
PLATES = {
    "plate_1_black": [("base", 1)],
    "plate_2_white": [("walls", 1), ("attic", 1)],
    "plate_3_purple": [("roof", 1)],
    "plate_4_blue": [("door", 1), ("shutter", 2)],
    "plate_5_gold": [("moon", 1)],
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
        out.write(b"cottage_case.py".ljust(80, b" ") + struct.pack("<I", len(f)))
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
    print(f"{name:10s} {bb.size.X:6.1f} x {bb.size.Y:6.1f} x {bb.size.Z:5.1f} mm  "
          f"zmin={bb.min.Z:+.3f}  vol={shape.volume / 1000:6.2f} cm3  valid={shape.is_valid}")


def main():
    out = Path(__file__).resolve().parent
    for sub in ("stl", "step", "3mf"):
        (out / sub).mkdir(exist_ok=True)

    v, f = moon_mesh()
    meshes = {"moon": (mesh_to_bed(v), f)}
    for name, (v, f) in meshes.items():
        write_stl(out / "stl" / f"{name}.stl", v, f)
        size = np.ptp(v, axis=0)
        print(f"{name:10s} {size[0]:6.1f} x {size[1]:6.1f} x {size[2]:5.1f} mm  zmin={v[:, 2].min():+.3f}  "
              f"vol={mesh_volume(v, f) / 1000:6.2f} cm3  triangles={len(f)}  open edges={mesh_open_edges(f)}")

    shared = build_shared()
    for n, model in enumerate(PI_BOARDS):
        tag = f"pi{model}"
        parts = build(model, shared)
        printable = to_print_orientation(parts)

        # the base and the walls once for each board, the other parts once
        for name, shape in printable.items():
            if name not in PER_BOARD and n > 0:
                continue
            fname = f"{name}_{tag}" if name in PER_BOARD else name
            export_stl(shape, str(out / "stl" / f"{fname}.stl"), tolerance=0.01, angular_tolerance=0.1)
            report(fname, shape)

        # a plate with the base or the walls on it once for each board, the others once
        for plate, items in PLATES.items():
            per_board = any(name in PER_BOARD for name, _ in items)
            if not per_board and n > 0:
                continue
            path = out / "3mf" / (f"{plate}_{tag}.3mf" if per_board else f"{plate}.3mf")
            if items[0][0] in meshes:
                write_mesh_plate(path, meshes, items)
            else:
                write_plate(path, printable, items)

        # assembled STEP (for Fusion / FreeCAD / Onshape) + reference parts, for each
        # board.  The moon is a mesh, so it is not in it
        parts["shutter_2"] = make_shutter(-1)
        kids = []
        for name, shape in parts.items():
            shape.label = name
            shape.color = Color(*COLORS[name.split("_")[0]])
            kids.append(shape)
        for name, shape, col in reference_parts(model):
            shape.label = name
            shape.color = Color(*col)
            kids.append(shape)
        export_step(Compound(children=kids, label=f"cottage_{tag}"), str(out / "step" / f"cottage_assembly_{tag}.step"))
    print("written to", out)


if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] == "--assembled":
        # assembled-position STLs for rendering: uv run cottage_case.py --assembled DIR [--board 4|5]
        dst = Path(args[1])
        model = int(args[args.index("--board") + 1]) if "--board" in args else 4
        dst.mkdir(parents=True, exist_ok=True)
        shapes = build(model)
        shapes["shutter_2"] = make_shutter(-1)
        for name, shape, _ in reference_parts(model):
            shapes[name] = shape
        shapes["ref_feet"], shapes["ref_screws"] = make_hardware()
        for name, shape in shapes.items():
            export_stl(shape, str(dst / f"{name}.stl"), tolerance=0.02, angular_tolerance=0.15)
        v, f = moon_mesh()
        write_stl(dst / "moon.stl", place_moon(v), f)
        print(f"assembled STLs for the Pi {model} written to", dst)
    else:
        main()
