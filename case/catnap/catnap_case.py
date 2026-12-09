# /// script
# requires-python = ">=3.10"
# dependencies = ["build123d", "numpy", "scikit-image", "fast-simplification"]
# ///
"""
CAT NAP - Raspberry Pi 4 Model B or Raspberry Pi 5 case: a white cat asleep on a purple
quilted cushion (parametric CAD source).

Regenerate every output file with:

    uv run catnap_case.py

Printed parts (all print without supports):
    base     purple  floor, the piping round the bottom, Pi posts, the fan's spring
    shell    purple  the cushion: quilted walls with every socket opening, fan rails.
                     Printed upside-down, standing on its flat top
    cat      white   the cat, in one piece.  Printed as it lies
    star     gold    the star beside the cat.  Printed as it lies

The cat and the star are not drawn from boxes and cylinders like the rest.  Each is a
field of distances (ellipsoids, a tube, flat triangles, blended where they meet) turned
into a mesh, so they are in the STL and 3MF files but not in the STEP file.

The two boards have their sockets in different places, so the base and the shell are
written once for each (base_pi4, shell_pi4, base_pi5, shell_pi5).  The cat and the star
are the same for both.

Every part starts on the bed as one piece, and nothing leans for long while it stands
alone (../print_check.py makes both checks on the STL files).  The shell's socket openings
run down to its lower edge, so it prints with that edge up.

Coordinate frame of the assembled case (mm):
    X  along the body: the cat's head at -X, USB / Ethernet at +X
    Y  across: USB-C / HDMI / audio at -Y (the cat's back), the cat's face toward +Y
    Z  up, 0 = underside of the base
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

# ---- purple cushion ------------------------------------------------------------
HL = 52.1                # half-length of the flat faces the cushion swells out from
WS = 34.5                # ... and their half-width
R0 = 6.0                 # corner radius of those faces, seen from above
WALL = 2.4               # wall thickness where the cushion does not swell
ROOF_T = 2.6             # the flat top under the cat
FLOOR = 2.4
Z_LEDGE = 5.0            # step in the base the shell stands on (the screws go through it)
Z_RIM = 6.4              # top of the base's rim = lower edge of the HDMI openings
RIM_T = 2.2              # the rim is the piping round the bottom of the cushion
RIM_ROUND = 1.6          # ... rounded over on top
BASE_CH = 2.0            # ... and cut back at 45 deg underneath
Z_DIP = 4.6              # the piping dips to here under the back sockets, so a plug's moulding clears it
Z_TUCK = 6.8             # the cushion starts to swell here, just above the piping
Z_W = 17.5               # ... is widest here
BULGE = 4.2              # ... by this much
FIT = 0.25               # generic clearance between printed parts
LAYER = 0.2

# ---- quilting --------------------------------------------------------------------
QUILT_N = 2              # diamonds across the difference between length and width (keeps the corners matched)
GROOVES = [(2.0, 0.5), (1.0, 1.0)]     # each seam is cut in two steps: (width, depth)
SEAM_WEB = 0.6                         # the seams stop this far either side of each corner's diagonal
SLIT_L, SLIT_W = 6.0, 2.2              # the vents: one slit in the middle of each seam
SLIT_W_FAN = 3.0                       # ... wider on the end the fan blows out of

# ---- Raspberry Pi 4 Model B and Raspberry Pi 5 (official mechanical drawings)
# Both boards are 85 x 56 mm with the same four holes.  Board coordinates, mm: x from
# the microSD end along the USB-C / HDMI edge, y from that edge.
PI_L, PI_W, PI_T = 85.0, 56.0, 1.5
PI_HOLES = [(3.5, 3.5), (61.5, 3.5), (3.5, 52.5), (61.5, 52.5)]   # 58 x 49
# Where the two differ: socket centres, the height of a micro-HDMI socket, the middle
# of the processor, and the microSD card under the board (the middle of the card in y,
# and how far its end stands out past the board's edge).  The Arcade Wedge's figures
# (../arcade_wedge/arcade_wedge_case.py).
PI_BOARDS = {
    4: {"name": "Raspberry Pi 4 Model B",
        "usb": (9.0, 27.0), "eth": 45.75,                  # +X end wall (y)
        "usbc": 11.2, "hdmi": (26.0, 39.5), "hdmi_h": 3.0, "av": 54.0,   # back wall (x)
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
USB_FACE_INSET = 1.0     # USB faces sit this far inside the end wall's outer face
PORT_GAP = 0.4           # PCB port edge -> inner face of the -Y wall
USB_HALF, ETH_HALF = 7.5, 8.4

# ---- fasteners -----------------------------------------------------------------
M3_CLEAR = 3.4
M3_PILOT = 2.8           # M3 screws self-tap into printed plastic
M3_HEAD_D = 6.6
M25_CLEAR = 2.9
CBORE = 2.6              # pan heads sit recessed in the underside
BASE_SCREWS = [(-44.1, -28.7), (-44.1, 28.7), (0.0, 28.7), (44.1, 28.7)]   # base -> shell
BOSS_L, BOSS_D, BOSS_Z1 = 8.8, 6.8, 15.0         # blocks inside the shell they thread into
CAT_SCREWS = [(-19.0, -6.0), (8.0, -12.0), (0.0, 12.0)]   # shell top -> cat, from inside
CAT_PILOT_DEPTH = 7.0
STAR_XY = (37.6, 20.0)   # one M2.5 screw, shell top -> star, from inside
STAR_PILOT_DEPTH = 3.8
FOOT_D, FOOT_RECESS = 12.4, 0.8                  # stick-on 12 mm rubber feet
FEET = [(-43.0, -18.5), (-43.0, 18.5), (36.0, -22.0), (36.0, 22.0)]

# ---- fan: CanaKit Raspberry Pi Fan (RSP-FAN, 30 x 30 mm) ---------------------
# stands upright inside the end wall under the cat's head
FAN_SIZE = 30.0
FAN_T = 7.0              # frame thickness of the reference model
FAN_T_MAX = 7.6          # thickest fan the rails take
FAN_SLOT = FAN_T_MAX + 0.2
FAN_FIT = 0.2            # side clearance
FAN_OFF = 2.2            # the fan stands this far off the wall: the top of the cushion curves in there
FAN_RAIL_T, FAN_LIP = 1.6, 2.5
FAN_GRIP = 0.25          # two ridges that pinch the fan so it stays put while you close the case
SPRING_T, SPRING_SPAN, SPRING_PRESS = 0.6, 21.0, 0.5   # bar in the base that pushes it up
SPRING_GAP = 1.4         # depth of the hollow under that bar

# ---- the cat (mm from the middle of the cushion's top; see cat_field) ------------
BODY_C, BODY_R = (-1.5, -6.5, 5.0), (25.0, 22.5, 31.0)       # middle and radii of the body
HAUNCH_C, HAUNCH_R = (9.0, 3.0, 3.0), (13.5, 13.0, 19.0)
HEAD_C, HEAD_R, HEAD_YAW = (-26.5, 10.0, 8.5), (20.5, 16.5, 16.0), 8.0   # radii: across the face, front to back, up
EAR_U, EAR_TIP_U, EAR_V0, EAR_V1 = 11.5, 14.0, 9.5, 24.0    # from the head's middle: foot and tip of an ear
EAR_B, EAR_TIP, EAR_FLAT, EAR_W = 9.0, 1.4, 0.5, -1.0   # half-width at the foot / tip, how flat, how far back
EAR_DISH = 0.9           # how deep the front of each ear is hollowed
TAIL = [(13.0, -21.0, 5.0, 8.5), (21.0, -10.0, 4.8, 8.0), (22.0, 2.0, 4.6, 7.8), (17.5, 13.0, 4.5, 7.5),
        (8.0, 20.0, 4.4, 7.2), (-1.0, 22.3, 4.1, 6.7), (-8.0, 21.8, 3.8, 6.0)]      # x, y, z, radius
EYE_U, EYE_V, EYE_R, EYE_TILT, EYE_W, EYE_DEPTH = 8.5, 3.0, 4.8, 12.0, 1.8, 1.1
NOSE_V, NOSE_W, NOSE_H, NOSE_DEPTH = -2.5, 3.8, 2.6, 0.9
CAT_STEP, CAT_FACES = 0.3, 70000       # grid the cat is sampled on (mm), triangles kept

# ---- the star ----------------------------------------------------------------------
STAR_R, STAR_R_IN, STAR_H, STAR_TURN = 10.5, 5.0, 6.4, 12.0   # tips, notches, height, degrees turned
STAR_STEP, STAR_FACES = 0.15, 12000

# ============================================================================
# DERIVED GEOMETRY
# ============================================================================
FAN_Z0 = FLOOR + SPRING_T                        # underside of the fan
FAN_Z1 = FAN_Z0 + FAN_SIZE
Z_CEIL = FAN_Z1 + 0.1                            # the ceiling is what stops the fan
ZT = Z_CEIL + ROOF_T                             # top of the cushion, where the cat lies
X_WALL = -HL + WALL                              # inside face of the wall the fan stands at
X_FAN = X_WALL + FAN_OFF                         # the fan's face toward that wall
Z_SHELL0 = Z_LEDGE + 0.05                        # underside of the shell
R_LOW = (BULGE ** 2 + (Z_W - Z_TUCK) ** 2) / (2 * BULGE)   # the swell below the widest line ...
A_LOW = asin((Z_W - Z_TUCK) / R_LOW)             # ... leaves the piping at this angle from upright
R_UP = (ZT - Z_W) * SQ2                          # above it: an arc that reaches the top at 45 deg
TOP_IN = R_UP * (1 - 1 / SQ2) - BULGE            # the flat top ends this far inside the flat faces
QUILT = 2 * (HL - WS) / QUILT_N                  # pitch of the seams

# Pi placement, not turned: microSD toward the fan, USB / Ethernet out of the +X end
PI_X0 = HL - USB_FACE_INSET - PI_USB_OVERHANG - PI_L
PI_Y0 = -(WS - WALL) + PORT_GAP
PI_Z = FLOOR + POST_H                            # underside of the PCB
PI_TOP = PI_Z + PI_T                             # top of the PCB (port heights are from here)


def end_openings(pi):
    """The three openings in the +X end wall as (centre, half-width, top above the
    board), in board y, in order along the wall."""
    return sorted([(y, USB_HALF, 16.6) for y in pi["usb"]] + [(pi["eth"], ETH_HALF, 14.1)])


def bay_r(pi):
    """The bay at the back, where the cushion is cut back to its flat face so plugs reach
    the sockets: x0, x1, top.  It ends 2 mm past the last opening: the audio socket's on
    a Pi 4, the second HDMI socket's on a Pi 5."""
    x1 = PI_X0 + pi["av"] + 6.5 if pi["av"] is not None else PI_X0 + max(pi["hdmi"]) + 5.8 + 2.0
    return (PI_X0 + pi["usbc"] - 8.5, x1, PI_TOP + 9.1)


def bay_u(pi):
    """The bay at the USB end: y0, y1, top.  1.5 mm past the openings at either end."""
    ops = end_openings(pi)
    return (PI_Y0 + ops[0][0] - ops[0][1] - 1.5, PI_Y0 + ops[-1][0] + ops[-1][1] + 1.5, PI_TOP + 18.2)


def pi_xy(x, y):
    return (PI_X0 + x, PI_Y0 + y)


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


def xy_prism(pts, z0, z1):
    """Extrude a polygon drawn in the X-Y plane from z0 to z1."""
    return Pos(0, 0, (z0 + z1) / 2) * extrude(Polygon(*pts, align=None), amount=abs(z1 - z0) / 2, both=True)


# ============================================================================
# THE CUSHION'S SHAPE
# ============================================================================
def side_profile(off=0.0, z_bot=None, z_top=None, n=8):
    """The cushion's side from the bottom up, as (how far outside the flat face, height),
    moved `off` mm (0 or inward).  Upright inside the piping, then an arc out to the
    widest line, then an arc in that reaches the top at 45 deg.  Nothing in it leans
    more than 45 deg, so it prints either way up without supports."""
    z_bot = Z_SHELL0 if z_bot is None else z_bot
    z_top = ZT if z_top is None else z_top
    pts = [(off, z_bot), (off, Z_TUCK)]
    for i in range(n + 1):
        a = -A_LOW * (1 - i / n)
        pts.append((BULGE - R_LOW + (R_LOW + off) * cos(a), Z_W + (R_LOW + off) * sin(a)))
    a_end = asin(min((z_top - Z_W) / (R_UP + off), 1.0))
    for i in range(1, n + 1):
        a = a_end * i / n
        pts.append((BULGE - R_UP + (R_UP + off) * cos(a), Z_W + (R_UP + off) * sin(a)))
    out = [pts[0]]
    for p in pts[1:]:
        if p[1] > out[-1][1] + 1e-6:
            out.append(p)
    return out


def cushion(off=0.0, z_bot=None, z_top=None):
    """The cushion as a solid, its sides moved `off` mm: a rounded rectangle at every
    height of side_profile, joined by straight strips."""
    sections = [Pos(0, 0, z) * RectangleRounded(2 * (HL + d), 2 * (WS + d), max(R0 + d, 0.3))
                for d, z in side_profile(off, z_bot, z_top)]
    return loft(sections, ruled=True)


def swell(z):
    """How far the cushion stands outside its flat faces at height z."""
    if z <= Z_TUCK:
        return 0.0
    r = R_LOW if z < Z_W else R_UP
    return BULGE - r + sqrt(r ** 2 - (z - Z_W) ** 2)


# ============================================================================
# SHARED: socket openings, the two bays, screw blocks
# ============================================================================
def port_cutters(pi):
    """Every socket opening.  They run down to the shell's lower edge: the shell is
    lowered over a Pi that is already screwed down, and the base's rim closes them.
    Printed upside-down they are open at the top, so nothing bridges over them."""
    cuts = []
    zb = Z_SHELL0 - 1.0
    y0, y1 = -WS - BULGE - 2.0, -(WS - WALL) + 1.0      # through the -Y wall
    x, _ = pi_xy(pi["usbc"], 0)                         # USB-C power
    cuts.append(box_between(x - 6.5, x + 6.5, y0, y1, zb, PI_TOP + 1.6 + 3.6))
    for xp in pi["hdmi"]:                               # 2x micro-HDMI: 2.5 mm over each
        x, _ = pi_xy(xp, 0)
        cuts.append(box_between(x - 5.8, x + 5.8, y0, y1, zb, PI_TOP + 1.5 + 4.0 + (pi["hdmi_h"] - 3.0)))
    if pi["av"] is not None:                            # 3.5 mm AV jack: a Pi 4 has one
        x, _ = pi_xy(pi["av"], 0)
        cuts.append(box_between(x - 4.5, x + 4.5, y0, y1, zb, PI_TOP + 3.0))
        cuts.append(cyl_y(x, PI_TOP + 3.0, 4.5, y0, y1))

    x0, x1 = HL - WALL - 1.0, HL + BULGE + 2.0          # through the +X end wall:
    for yp, half, top in end_openings(pi):              # 2x dual USB-A and Ethernet
        _, y = pi_xy(0, yp)
        cuts.append(box_between(x0, x1, y - half, y + half, zb, PI_TOP + top))
    return cuts


def bay_cutters(pi, deep=0.0):
    """The cushion swells out past the sockets, and a plug has to reach them.  So round
    the sockets it is cut back to its flat face: one bay at the back, one at the USB
    end.  `deep` makes the cutters reach that far into the wall, to keep seams out of
    the bays."""
    ch, zb, far = 3.0, Z_SHELL0 - 1.0, BULGE + 2.0
    x0, x1, zt = bay_r(pi)
    back = xz_prism([(x0, zb), (x1, zb), (x1, zt - ch), (x1 - ch, zt), (x0 + ch, zt), (x0, zt - ch)],
                    -WS - far, -WS + deep)
    y0, y1, zt = bay_u(pi)
    end = yz_prism([(y0, zb), (y1, zb), (y1, zt - ch), (y1 - ch, zt), (y0 + ch, zt), (y0, zt - ch)],
                   HL - deep, HL + far)
    return [back, end]


def usb_dividers(pi):
    """(y0, y1) of the two strips of wall left between the end sockets."""
    y = PI_Y0
    ops = end_openings(pi)
    return tuple((y + a + ha, y + b - hb) for (a, ha, _), (b, hb, _) in zip(ops, ops[1:]))


def boss_box(x, y, z0, z1, grow=0.0):
    """Block against the side wall that one base screw threads into."""
    s = 1 if y > 0 else -1
    yi = WS - WALL
    return box_between(x - BOSS_L / 2 - grow, x + BOSS_L / 2 + grow, s * (yi - BOSS_D - grow), s * (yi + 0.01), z0, z1)


# ============================================================================
# PART: BASE
# ============================================================================
def rounded_plate(inset, z0, z1):
    """The cushion's flat-faced outline, moved `inset` mm inward, from z0 to z1."""
    return Pos(0, 0, z0) * extrude(RectangleRounded(2 * (HL - inset), 2 * (WS - inset), R0 - inset), z1 - z0)


def spring_x():
    """(x0, x1) of the bar under the fan."""
    return X_FAN + 1.3, X_FAN + 6.3


def make_base(pi):
    out = FIT + RIM_T
    base = rounded_plate(-out, 0, Z_RIM)
    base = chamfer(base.edges().group_by(Axis.Z)[0], BASE_CH)
    base = fillet(base.edges().group_by(Axis.Z)[-1], RIM_ROUND)      # the piping

    # the pocket the shell stands in, then the lower floor inside it
    base -= rounded_plate(-FIT, Z_LEDGE, Z_RIM + 1)
    # under the back sockets the rim would stand out just below the HDMI openings, where
    # the moulding of a plug wants to be: dip it there, with a slope at each end
    x0, x1, _ = bay_r(pi)
    rise = Z_RIM + 1 - Z_DIP
    base -= xz_prism([(x0, Z_DIP), (x1, Z_DIP), (x1 + rise, Z_RIM + 1), (x0 - rise, Z_RIM + 1)],
                     -(WS + out + 1), -(WS + FIT))
    g = WALL + 0.6
    floor_cut = rounded_plate(g, FLOOR, Z_LEDGE + 1)
    for x, y in BASE_SCREWS:                             # ... but not under the screw blocks
        floor_cut -= boss_box(x, y, FLOOR - 1, Z_LEDGE + 2, grow=0.6)
    base -= floor_cut

    # Pi standoffs
    for hx, hy in PI_HOLES:
        x, y = pi_xy(hx, hy)
        base += cyl_z(x, y, POST_D / 2, FLOOR - 0.01, PI_Z)
        base -= cyl_z(x, y, PI_SCREW_PILOT / 2, PI_Z - 5.0, PI_Z + 0.1)

    # screws up into the shell: clearance hole + recess for the pan head
    for x, y in BASE_SCREWS:
        base -= cyl_z(x, y, M3_CLEAR / 2, -1, Z_LEDGE + 1)
        base -= cyl_z(x, y, M3_HEAD_D / 2, -0.01, CBORE)

    # a thin bar across a hollow in the floor: it pushes the fan up against the shell's
    # ceiling.  It prints flat, as a bridge, so it bends along its layers
    x0, x1 = spring_x()
    h = SPRING_SPAN / 2
    base -= box_between(x0 - 0.3, x1 + 0.3, -h, h, FLOOR - SPRING_GAP, FLOOR + 0.01)
    base += box_between(x0, x1, -h - 3.5, h + 3.5, FLOOR - 0.01, FLOOR + SPRING_T)
    base += box_between(x0, x1, -1.5, 1.5, FLOOR + SPRING_T - 0.01, FAN_Z0 + 0.1 + SPRING_PRESS)

    for fx, fy in FEET:
        base -= cyl_z(fx, fy, FOOT_D / 2, -0.01, FOOT_RECESS)
    return base


# ============================================================================
# PART: SHELL
# ============================================================================
def seam_lines(half, end=False):
    """Where the seams of one wall cross the widest line: a row `half` mm either way.
    The end walls' row is half a pitch off the side walls' when QUILT_N is odd."""
    n = int((half + 45.0) / QUILT) + 1
    shift = QUILT / 2 if end and QUILT_N % 2 else 0.0
    return [k * QUILT + shift for k in range(-n, n + 1)]


def quilt_cutters(outer, pi):
    """The seams: grooves that run at 45 deg both ways over the walls and the shoulder.
    Each wall's seams are flat slabs through the cushion, kept only where they pass
    through its skin.  The side walls' slabs lean along X and the end walls' along Y;
    they change over on the diagonal of each corner, where the two sets meet because
    QUILT divides the difference between the cushion's length and width.  Each set stops
    SEAM_WEB short of that diagonal.  Run right up to it, two seams that meet there cut
    under the sliver of skin between them, and upside-down that sliver starts in mid-air."""
    far = 80.0
    d = HL - WS - SEAM_WEB * SQ2
    sides = union([xy_prism([(-d, 0), (d, 0), (d + far, s * far), (-d - far, s * far)], 0, ZT + 2) for s in (-1, 1)])
    d = HL - WS + SEAM_WEB * SQ2
    ends = union([xy_prism([(s * d, 0), (s * (d + far), far), (s * (d + far), -far)], 0, ZT + 2) for s in (-1, 1)])
    keep_out = union(bay_cutters(pi, deep=2.5))
    za, zb = Z_SHELL0 - 2.0, ZT + 2.0
    cuts = []
    for width, depth in GROOVES:
        skin = outer - cushion(-depth, Z_SHELL0 - 1, ZT + 0.3) - keep_out
        hw = width / SQ2
        for region, lines, prism in ((sides, seam_lines(HL), xz_prism), (ends, seam_lines(WS, end=True), yz_prism)):
            part = skin & region
            for s in (-1, 1):
                slabs = [prism([(c + s * (za - Z_W) - hw, za), (c + s * (za - Z_W) + hw, za),
                                (c + s * (zb - Z_W) + hw, zb), (c + s * (zb - Z_W) - hw, zb)], -far, far)
                         for c in lines]
                cuts.append(part & union(slabs))
    return cuts


def slit_cutters(pi):
    """The vents: a slit through the wall in the middle of each stretch of seam, three
    rows of them.  Cut at 45 deg like the seams, so no slit has a flat top either way up.
    None where the bays are, none on the corners."""
    depth = WALL + BULGE + 1.0
    mid = WS - WALL + depth / 2 - 0.01                  # from the inside face of the wall outward
    mid_x = HL - WALL + depth / 2 - 0.01
    BAY_R, BAY_U = bay_r(pi), bay_u(pi)
    cuts = []
    for m in (-1, 0, 1):
        zc = Z_W + (m + 0.5) * QUILT / 2
        for s in (-1, 1):
            for c in seam_lines(HL):
                p = c + s * (m + 0.5) * QUILT / 2       # along the wall
                if abs(p) <= HL - R0 - 3.0:
                    for side in (-1, 1):                # the two side walls
                        in_bay = side < 0 and zc - 3.5 < BAY_R[2] and BAY_R[0] - 3.5 < p < BAY_R[1] + 3.5
                        if not in_bay:
                            cuts.append(Pos(p, side * mid, zc) * Rot(0, -s * 45, 0) * Box(SLIT_L, depth, SLIT_W))
            for c in seam_lines(WS, end=True):
                p = c + s * (m + 0.5) * QUILT / 2
                if abs(p) <= WS - R0 - 3.0:
                    cuts.append(Pos(-mid_x, p, zc) * Rot(s * 45, 0, 0) * Box(depth, SLIT_L, SLIT_W_FAN))   # fan end
                    if not BAY_U[0] - 3.5 < p < BAY_U[1] + 3.5:
                        cuts.append(Pos(mid_x, p, zc) * Rot(s * 45, 0, 0) * Box(depth, SLIT_L, SLIT_W))    # USB end
    return cuts


def make_shell(pi):
    outer = cushion()
    hollow = box_between(X_WALL, HL - WALL, -(WS - WALL), WS - WALL, Z_SHELL0 - 1, Z_CEIL)
    hollow &= cushion(-WALL, Z_SHELL0 - 2, Z_CEIL + 0.5)     # ... and never nearer the outside than WALL
    shell = outer - hollow

    for c in quilt_cutters(outer, pi):
        shell -= c
    for c in bay_cutters(pi):
        shell -= c
    shell -= union(slit_cutters(pi))

    # blocks the four base screws thread into.  The shell prints upside-down, so the
    # end of each block that then faces the bed slopes back to the wall at 45 deg
    yi = WS - WALL
    for x, y in BASE_SCREWS:
        s = 1 if y > 0 else -1
        shell += boss_box(x, y, Z_SHELL0, BOSS_Z1)
        shell += yz_prism([(s * (yi + 0.01), BOSS_Z1 - 0.5), (s * (yi - BOSS_D), BOSS_Z1 - 0.5),
                           (s * (yi - BOSS_D), BOSS_Z1), (s * (yi + 0.01), BOSS_Z1 + BOSS_D + 0.01)],
                          x - BOSS_L / 2, x + BOSS_L / 2)
    for x, y in BASE_SCREWS:
        shell -= cyl_z(x, y, M3_PILOT / 2, Z_SHELL0 - 0.01, Z_SHELL0 + 9.0)

    # fan: a channel each side, from the ceiling down.  The fan slides up between them
    # from underneath until it meets the ceiling; a ridge in each channel pinches it
    # lightly.  The channels also close the sides of the gap between fan and wall, so
    # what the fan blows goes out through the slits
    hw = FAN_SIZE / 2 + FAN_FIT
    x_lip = X_FAN + FAN_SLOT
    for s in (-1, 1):
        ya, yb, yc = s * (hw - FAN_LIP), s * hw, s * (hw + FAN_RAIL_T)
        rail = box_between(X_WALL - 0.01, x_lip + FAN_RAIL_T, yb, yc, Z_SHELL0, Z_CEIL + 0.01)   # beside the fan
        rail += box_between(x_lip, x_lip + FAN_RAIL_T, ya, yc, Z_SHELL0, Z_CEIL + 0.01)         # behind it
        rail += box_between(X_WALL - 0.01, X_FAN, ya, yc, Z_SHELL0, Z_CEIL + 0.01)               # in front of it
        shell += rail & outer
        g, za, zb = FAN_GRIP, Z_SHELL0 + 1.0, FAN_Z1 - 0.5
        shell += yz_prism([(yb, za - g), (s * (hw - g), za), (s * (hw - g), zb - g), (yb, zb)],
                          X_FAN + 3.0, X_FAN + 4.2)

    # the strips between the USB / Ethernet sockets, thickened above the Pi's board.
    # They end the print as two posts 20 mm tall, so they need the stiffness
    xi = HL - WALL
    z0, z1 = PI_TOP + 0.6, PI_TOP + 16.6
    prof = [(xi + 0.3, z0), (xi - 3.0, z0), (xi - 3.0, z1), (xi + 0.3, z1 + 3.3)]
    for ya, yb in usb_dividers(pi):
        shell += xz_prism(prof, ya, yb)

    for c in port_cutters(pi):
        shell -= c

    # top: three screws up into the cat and one into the star.  This flat face is what
    # the shell stands on while it prints
    for x, y in CAT_SCREWS:
        shell -= cyl_z(x, y, M3_CLEAR / 2, Z_CEIL - 1, ZT + 1)
    shell -= cyl_z(*STAR_XY, M25_CLEAR / 2, Z_CEIL - 1, ZT + 1)
    return shell


# ============================================================================
# PARTS: CAT and STAR (fields of distances: negative inside, positive outside)
# ============================================================================
def smin(a, b, k):
    """The nearer of two shapes, blended over about k mm where they meet."""
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.minimum(a, b) - h * h * k * 0.25


def smax(a, b, k):
    return -smin(-a, -b, k)


def ellipsoid(x, y, z, r):
    k0 = np.sqrt((x / r[0]) ** 2 + (y / r[1]) ** 2 + (z / r[2]) ** 2)
    k1 = np.sqrt((x / r[0] ** 2) ** 2 + (y / r[1] ** 2) ** 2 + (z / r[2] ** 2) ** 2)
    return np.where(k1 < 1e-9, -min(r), k0 * (k0 - 1.0) / np.maximum(k1, 1e-9))


def cone(pu, pw, pt, length, r0, r1, flat):
    """Cone along t with a ball of radius r0 at 0 and one of r1 at `length`, its sides
    touching both, then squashed along w."""
    q = np.sqrt(pu ** 2 + (pw / flat) ** 2)
    b = (r0 - r1) / length
    a = sqrt(1.0 - b * b)
    k = pt * a - q * b
    return np.where(k < 0.0, np.sqrt(q ** 2 + pt ** 2) - r0,
                    np.where(k > a * length, np.sqrt(q ** 2 + (pt - length) ** 2) - r1, q * a + pt * b - r0))


def triangle(pu, pt, half, height):
    """In a plane: a triangle with its base from -half to +half on pt = 0, point at pt = height."""
    return np.maximum(-pt, (np.abs(pu) * height + (pt - height) * half) / sqrt(height ** 2 + half ** 2))


def tube(x, y, z, pts, sub=8):
    """Round tube through pts = [(x, y, z, radius)], smoothed with a Catmull-Rom curve."""
    p = np.array(pts, dtype=float)
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    fine = []
    for i in range(1, len(q) - 2):
        for j in range(sub):
            t = j / sub
            fine.append(0.5 * ((2 * q[i]) + (-q[i - 1] + q[i + 1]) * t
                               + (2 * q[i - 1] - 5 * q[i] + 4 * q[i + 1] - q[i + 2]) * t * t
                               + (-q[i - 1] + 3 * q[i] - 3 * q[i + 1] + q[i + 2]) * t ** 3))
    fine.append(p[-1])
    d = np.full(x.shape, 1e9, dtype=x.dtype)
    for a, b in zip(fine, fine[1:]):
        ab = b[:3] - a[:3]
        h = np.clip(((x - a[0]) * ab[0] + (y - a[1]) * ab[1] + (z - a[2]) * ab[2]) / (ab @ ab), 0.0, 1.0)
        dist = np.sqrt((x - a[0] - h * ab[0]) ** 2 + (y - a[1] - h * ab[1]) ** 2 + (z - a[2] - h * ab[2]) ** 2)
        d = np.minimum(d, dist - (a[3] + (b[3] - a[3]) * h))
    return d


def arc2d(u, v, r, a0, a1):
    """In a plane: distance to an arc of radius r about the origin, from angle a0 to a1 (degrees)."""
    mid, half = radians((a0 + a1) / 2), radians((a1 - a0) / 2)
    lu, lv = u * cos(mid) + v * sin(mid), np.abs(-u * sin(mid) + v * cos(mid))
    end = np.sqrt((lu - r * cos(half)) ** 2 + (lv - r * sin(half)) ** 2)
    return np.where(np.arctan2(lv, lu) <= half, np.abs(np.sqrt(lu ** 2 + lv ** 2) - r), end)


def hole(x, y, z, cx, cy, r, depth):
    """A round hole up from z = 0, `depth` deep at its wall and pointed above that, so
    its top prints without a flat ceiling."""
    q = np.sqrt((x - cx) ** 2 + (y - cy) ** 2)
    return np.maximum(q - r, z - depth - (r - q))


def cat_field(x, y, z, holes=True):
    """The cat, with z = 0 at its flat underside and x, y as in the assembled case.
    Body, haunch, tail and head are blended where they meet.  Every one of them is cut
    by the underside below its widest line by little enough that no surface leans out
    more than 45 deg, so the cat prints as it lies."""
    d = ellipsoid(x - BODY_C[0], y - BODY_C[1], z - BODY_C[2], BODY_R)
    d = smin(d, ellipsoid(x - HAUNCH_C[0], y - HAUNCH_C[1], z - HAUNCH_C[2], HAUNCH_R), 7.0)
    d = smin(d, tube(x, y, z, TAIL), 3.0)

    # the head, in its own frame: u across the face, w out of the face, v up
    c, s = cos(radians(HEAD_YAW)), sin(radians(HEAD_YAW))
    dx, dy, v = x - HEAD_C[0], y - HEAD_C[1], z - HEAD_C[2]
    u, w = dx * c + dy * s, -dx * s + dy * c
    head = ellipsoid(u, w, v, HEAD_R)
    length = sqrt((EAR_TIP_U - EAR_U) ** 2 + (EAR_V1 - EAR_V0) ** 2)
    lean = atan2(EAR_TIP_U - EAR_U, EAR_V1 - EAR_V0)
    for side in (-1, 1):                # ears: flattened cones, hollowed a little in front
        eu, ev = side * u - EAR_U, v - EAR_V0
        pt, pu = eu * sin(lean) + ev * cos(lean), eu * cos(lean) - ev * sin(lean)
        ear = cone(pu, w - EAR_W, pt, length, EAR_B, EAR_TIP, EAR_FLAT)
        dish = np.maximum(np.maximum(triangle(pu, pt - 2.5, 0.55 * EAR_B, 0.6 * length) - 0.8,
                                     -(ear * EAR_FLAT + EAR_DISH)), EAR_W - w)
        head = smin(head, np.maximum(ear, -dish), 2.5)
    d = smin(d, head, 3.0)

    # eyes and nose: sunk into the face wherever its surface is.  Each groove is deepest
    # along its lower edge and runs out to nothing at its upper edge, so it has no ceiling
    marks = np.full(x.shape, 1e9, dtype=x.dtype)
    for side in (-1, 1):
        t = radians(side * EYE_TILT)
        eu, ev = u - side * EYE_U, v - EYE_V - EYE_R
        ru, rv = eu * cos(t) + ev * sin(t), -eu * sin(t) + ev * cos(t)
        deep = np.clip(np.sqrt(ru ** 2 + rv ** 2) - (EYE_R - EYE_W / 2), 0.0, EYE_DEPTH)
        marks = np.minimum(marks, np.maximum(arc2d(ru, rv, EYE_R, 205, 335) - EYE_W / 2, -(d + deep)))
    nose = triangle(u, NOSE_V - v, NOSE_W / 2, NOSE_H)                # point down
    deep = np.clip(NOSE_V + 0.3 - v, 0.0, NOSE_DEPTH)
    marks = np.minimum(marks, np.maximum(nose - 0.3, -(d + deep)))
    d = np.maximum(d, -np.maximum(marks, 4.0 - w))                    # ... on the face only

    if holes:
        for cx, cy in CAT_SCREWS:
            d = np.maximum(d, -hole(x, y, z, cx, cy, M3_PILOT / 2, CAT_PILOT_DEPTH))
    return np.maximum(d, -z)


def star_outline(px, py):
    """In a plane: distance to a five-pointed star with rounded tips and notches."""
    rnd = 0.8
    turn = radians(STAR_TURN)
    radii = (STAR_R - rnd, STAR_R_IN - 0.4 * rnd)                       # tips, notches, before rounding
    verts = [(radii[i % 2] * cos(turn + pi / 2 + i * pi / 5), radii[i % 2] * sin(turn + pi / 2 + i * pi / 5))
             for i in range(10)]
    d2 = np.full(px.shape, 1e18, dtype=np.float64)
    inside = np.zeros(px.shape, dtype=bool)
    for (ax, ay), (bx, by) in zip(verts, verts[1:] + verts[:1]):
        ex, ey, wx, wy = bx - ax, by - ay, px - ax, py - ay
        t = np.clip((wx * ex + wy * ey) / (ex * ex + ey * ey), 0.0, 1.0)
        d2 = np.minimum(d2, (wx - ex * t) ** 2 + (wy - ey * t) ** 2)
        c1, c2, c3 = py >= ay, py < by, ex * wy > ey * wx
        inside ^= (c1 & c2 & c3) | (~c1 & ~c2 & ~c3)
    return np.where(inside, -1.0, 1.0) * np.sqrt(d2) - rnd


def star_field(x, y, z, holes=True):
    """A puffed-up star: upright at its edge, rounding over to a flat middle."""
    d2 = star_outline(x, y)
    deep = 0.75 * STAR_R_IN                                           # how far inside the edge the top is reached
    t = np.clip(-d2 / deep, 0.0, 1.0)
    d = np.maximum(d2, z - STAR_H * np.sqrt(np.maximum(1.0 - (1.0 - t) ** 2, 0.0)))
    if holes:
        d = np.maximum(d, -hole(x, y, z, 0.0, 0.0, PI_SCREW_PILOT / 2, STAR_PILOT_DEPTH))
    return np.maximum(d, -z)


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


def make_cat():
    """(vertices, triangles), standing on the cushion's top."""
    s = CAT_STEP
    v, f = field_mesh(cat_field, (-51.0, -34.0, -s), (33.0, 34.0, 46.0), s, CAT_FACES)
    return v + [0.0, 0.0, ZT], f


def make_star():
    s = STAR_STEP
    v, f = field_mesh(star_field, (-STAR_R - 1, -STAR_R - 1, -s), (STAR_R + 1, STAR_R + 1, STAR_H + 1), s, STAR_FACES)
    return v + [STAR_XY[0], STAR_XY[1], ZT], f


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
    sd_y, sd_out = pi["sd"]
    parts.append(blk(-sd_out, 12.0, sd_y - 6.0, sd_y + 6.0, -PI_T - 1.5, -PI_T))   # microSD + card
    return union(parts)


def make_fan(thick=FAN_T):
    """30 mm fan in its channels, pushed up to the ceiling (frame and hub only)."""
    frame = RectangleRounded(FAN_SIZE, FAN_SIZE, 2.5) - Circle(FAN_SIZE / 2 - 1.0)
    fan = extrude(frame, thick) + Pos(0, 0, 0.5) * Cylinder(8.0, thick - 1.0, align=(C, C, MIN))
    return Pos(X_FAN, 0, FAN_Z0 + 0.1 + FAN_SIZE / 2) * Rot(0, 90, 0) * fan


def make_hardware():
    """Feet and screw heads (preview only)."""
    feet = [cyl_z(fx, fy, 6.0, -3.5, FOOT_RECESS) for fx, fy in FEET]
    heads = [cyl_z(x, y, 2.8, CBORE - 2.2, CBORE) for x, y in BASE_SCREWS]
    heads += [cyl_z(x, y, 2.8, Z_CEIL - 2.2, Z_CEIL) for x, y in CAT_SCREWS]
    heads.append(cyl_z(*STAR_XY, 2.3, Z_CEIL - 1.8, Z_CEIL))
    return union(feet), union(heads)


# ============================================================================
# BUILD + EXPORT
# ============================================================================
def build(model):
    """The two parts drawn as solids, for one board (4 or 5)."""
    pi = PI_BOARDS[model]
    return {"base": make_base(pi), "shell": make_shell(pi)}


def build_meshes():
    """The two parts drawn as meshes: name -> (vertices, triangles), in place on the case."""
    return {"cat": make_cat(), "star": make_star()}


def to_print_orientation(parts):
    """Lay each solid on the bed the way it should be printed."""
    turned = dict(parts)                                    # base: as it stands
    turned["shell"] = Rot(180, 0, 0) * parts["shell"]       # on its flat top
    out = {}
    for name, shape in turned.items():
        bb = shape.bounding_box()
        out[name] = Pos(-(bb.min.X + bb.max.X) / 2, -(bb.min.Y + bb.max.Y) / 2, -bb.min.Z) * shape
    return out


def mesh_to_bed(v):
    """The cat and the star print as they lie: move them to the middle, underside on z = 0."""
    lo, hi = v.min(axis=0), v.max(axis=0)
    return v - [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]]


PURPLE, WHITE, GOLD = (0.46, 0.17, 0.72), (0.95, 0.94, 0.92), (0.83, 0.65, 0.16)
COLORS = {"base": PURPLE, "shell": PURPLE, "cat": WHITE, "star": GOLD}

PER_BOARD = ("base", "shell")       # cut for one board; the cat and the star fit both

# what goes on each plate: (part, copies).  One plate per filament colour.  A plate with
# a part cut for one board is written once for each board, its name ending _pi4 / _pi5
PLATES = {
    "plate_1_purple": [("base", 1), ("shell", 1)],
    "plate_2_white": [("cat", 1)],
    "plate_3_gold": [("star", 1)],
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
        out.write(b"catnap_case.py".ljust(80, b" ") + struct.pack("<I", len(f)))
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
    return [(f"ref_raspberry_pi_{model}", make_pi(PI_BOARDS[model]), (0.1, 0.5, 0.2)),
            ("ref_fan", make_fan(), (0.2, 0.2, 0.22))]


def main():
    out = Path(__file__).resolve().parent
    for sub in ("stl", "step", "3mf"):
        (out / sub).mkdir(exist_ok=True)

    meshes = {name: (mesh_to_bed(v), f) for name, (v, f) in build_meshes().items()}
    for name, (v, f) in meshes.items():
        write_stl(out / "stl" / f"{name}.stl", v, f)
        size = np.ptp(v, axis=0)
        print(f"{name:12s} {size[0]:6.1f} x {size[1]:6.1f} x {size[2]:5.1f} mm  zmin={v[:, 2].min():+.3f}  "
              f"vol={mesh_volume(v, f) / 1000:6.2f} cm3  triangles={len(f)}  open edges={mesh_open_edges(f)}")
    for plate, items in PLATES.items():
        if items[0][0] in meshes:
            write_mesh_plate(out / "3mf" / f"{plate}.3mf", meshes, items)

    for model in PI_BOARDS:
        tag = f"pi{model}"
        parts = build(model)
        printable = to_print_orientation(parts)
        for name, shape in printable.items():
            export_stl(shape, str(out / "stl" / f"{name}_{tag}.stl"), tolerance=0.01, angular_tolerance=0.1)
            bb = shape.bounding_box()
            print(f"{name + '_' + tag:12s} {bb.size.X:6.1f} x {bb.size.Y:6.1f} x {bb.size.Z:5.1f} mm  "
                  f"zmin={bb.min.Z:+.3f}  vol={shape.volume / 1000:6.2f} cm3  valid={shape.is_valid}")

        for plate, items in PLATES.items():
            if items[0][0] not in meshes:
                write_plate(out / "3mf" / f"{plate}_{tag}.3mf", printable, items)

        # assembled STEP (for Fusion / FreeCAD / Onshape) + reference parts.  The cat and
        # the star are meshes, so they are not in it
        kids = []
        for name, shape in parts.items():
            shape.label = name
            shape.color = Color(*COLORS[name])
            kids.append(shape)
        for name, shape, col in reference_parts(model):
            shape.label = name
            shape.color = Color(*col)
            kids.append(shape)
        export_step(Compound(children=kids, label=f"catnap_{tag}"), str(out / "step" / f"catnap_assembly_{tag}.step"))
    print("written to", out)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--assembled":
        # assembled-position STLs for rendering: uv run catnap_case.py --assembled DIR [--board 5]
        dst = Path(sys.argv[2])
        model = int(sys.argv[sys.argv.index("--board") + 1]) if "--board" in sys.argv else 4
        dst.mkdir(parents=True, exist_ok=True)
        shapes = build(model)
        for name, shape, _ in reference_parts(model):
            shapes[name] = shape
        shapes["ref_feet"], shapes["ref_screws"] = make_hardware()
        for name, shape in shapes.items():
            export_stl(shape, str(dst / f"{name}.stl"), tolerance=0.02, angular_tolerance=0.15)
        for name, (v, f) in build_meshes().items():
            write_stl(dst / f"{name}.stl", v, f)
        print("assembled STLs written to", dst)
    else:
        main()
