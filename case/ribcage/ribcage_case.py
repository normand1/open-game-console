# /// script
# requires-python = ">=3.10"
# dependencies = ["build123d"]
# ///
"""
FOSSIL RIB CAGE - Raspberry Pi 4 Model B or Raspberry Pi 5 case: a purple body inside
a skeleton (parametric CAD source).

Regenerate every output file with:

    uv run ribcage_case.py

Printed parts (all print without supports):
    base     purple  floor, rim, Pi posts, the chin under the skull (with the slot the
                     microSD card goes in by), the fan's spring
    shell    purple  the body: walls with every socket opening, sloped roof, fan rails.
                     Printed upside-down, standing on the flat strip of its roof
    cage     bone    skull, spine, six ribs, the two rails and a bar along each side that
                     ties the ribs together, in one piece
    button   orange  cap over the power button.  Printed face-down

The two boards have their sockets in different places, so the shell is written once for
each (shell_pi4, shell_pi5).  The base, the cage and the button fit both.

Every part starts on the bed as one piece.  The shell's socket openings run down to its
lower edge, so printed as it stands its wall would start as seven separate pieces, some
2 mm wide, with the first bridges laid across them.  That print fails.

No piece stands alone for long while it leans, either.  Each rib is two legs that lean in
over the body until they meet at the roof.  Left free from rail to roof they were 37 mm
tall and 22 mm out of plumb at the top, and that print failed too: hence the bars.

Coordinate frame of the assembled case (mm):
    X  along the body: skull at -X, USB / Ethernet at +X.  The shell runs -50.7 .. +50.7
    Y  across: USB-C / HDMI / audio at -Y
    Z  up, 0 = underside of the base
"""
import sys
from functools import cache
from math import cos, radians, sin, sqrt
from pathlib import Path

from build123d import *

C, MIN, MAX = Align.CENTER, Align.MIN, Align.MAX
SQ2 = sqrt(2.0)

# ============================================================================
# PARAMETERS
# ============================================================================

# ---- purple body ---------------------------------------------------------------
XS0, XS1 = -50.7, 50.7   # the shell's two flat ends (skull end / socket end)
WS = 34.5                # half-width of the shell
WALL = 2.4
ROOF_T = 3.0             # flat strip of roof under the spine
FLOOR = 2.4
Z_LEDGE = 5.0            # step in the base the shell stands on (the screws go through it)
Z_RIM = 6.4              # top of the base's rim = lower edge of the HDMI openings
RIM_T = 2.4
Z_SH = 27.0              # the walls are upright to here ...
R_SH = 20.0              # ... then round over to 45 deg ...
TS = 9.0                 # ... and run straight up to a flat top this wide (half-width)
FIT = 0.25               # generic clearance between printed parts
BASE_CH = 1.0
LAYER = 0.2              # layer height the bridged holes are drawn for

# ---- bone cage -------------------------------------------------------------------
ZC0 = 18.0               # underside of the cage: rails, rib feet, teeth
ZR1 = 24.0               # top of the rails
RAIL_T = 4.0             # how far the rails and ribs stand out from the body at the rail
SPINE_H = 6.5            # top of the ribs above the roof
RIB_W, RIB_CH = 8.4, 1.5
RIB_PROUD = 1.25         # the ribs stand this far out past the rails: thicker where they start
TIE_Z0, TIE_Z1 = 38.0, 43.5   # a bar along each side that ties the ribs together (see make_cage)
RIB_X = [47.2, 31.6, 16.0, 0.4, -15.2, -30.8]   # rib centres, socket end first
CRANIUM = 8.0            # how far the skull laps back over the shell
NECK_W, NECK_H = 11.0, 6.0                       # spine between the vertebrae
KNOB_L, KNOB_W, KNOB_H = 11.0, 20.0, 8.0         # one vertebra on each rib
ARCH = 2.5               # under the spine, each gap between ribs is arched this high
SKULL_A = 22.0           # how far the skull sticks out in front of the shell
SKULL_WALL = 3.0
SKULL_GROW = 1.5         # the skull is this much wider and taller than the ribs behind it
EYE_Y, EYE_Z, EYE_RY, EYE_RZ, EYE_TILT = 13.5, 40.0, 9.0, 8.0, 12.0
NOSE_Z = 30.0
TOOTH_PITCH, TOOTH_H, TOOTH_N = 5.4, 6.5, 8
TOOTH_GAP0, TOOTH_GAP1 = 2.4, 0.9   # gap between teeth at their tips / at their roots
TOOTH_CUT = 1.8          # depth of the grooves between the teeth (less than SKULL_WALL: see make_skull)

# ---- Raspberry Pi 4 Model B and Raspberry Pi 5 (official mechanical drawings) ---
# Both boards are 85 x 56 mm with the same four holes.  Board coordinates, mm: x from
# the microSD end along the USB-C / HDMI edge, y from that edge.  The figures are the
# Arcade Wedge's (../arcade_wedge/arcade_wedge_case.py).
PI_L, PI_W, PI_T = 85.0, 56.0, 1.5
PI_HOLES = [(3.5, 3.5), (61.5, 3.5), (3.5, 52.5), (61.5, 52.5)]   # 58 x 49
# Where the two differ: socket centres, the height of a micro-HDMI socket, the middle
# of the processor, the microSD card under the board (the middle of the card in y, and
# how far its end stands out past the board's edge), and a Pi 5's own power button
PI_BOARDS = {
    4: {"name": "Raspberry Pi 4 Model B",
        "usb": (9.0, 27.0), "eth": 45.75,                  # the +X end (y)
        "usbc": 11.2, "hdmi": (26.0, 39.5), "hdmi_h": 3.0, "av": 54.0,   # the -Y side (x)
        "soc": (29.25, 32.5), "sd": (28.0, 2.4), "button": None},
    5: {"name": "Raspberry Pi 5",
        "usb": (29.1, 47.0), "eth": 10.2,                  # Ethernet and USB change places
        "usbc": 11.2, "hdmi": (25.8, 39.2), "hdmi_h": 3.4, "av": None,   # no audio socket
        "soc": (33.1, 22.9), "sd": (27.7, 1.7),            # these three measured off the
        "button": (-0.45, 3.0, 16.1, 20.8, 4.1)},          # drawing, which gives no figure:
}                                                          # x0, x1, y0, y1, height of the button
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
CBORE = 2.6              # pan heads sit recessed in the underside
BASE_SCREWS = [(-43.9, -28.7), (-43.9, 28.7), (0.0, 28.7), (43.9, 28.7)]   # base -> shell
BOSS_L, BOSS_D, BOSS_Z1 = 8.8, 6.8, 15.0         # blocks inside the shell they thread into
CAGE_SCREWS = [RIB_X[5], RIB_X[1]]               # shell roof -> vertebra, from inside
FOOT_D, FOOT_RECESS = 12.4, 0.8                  # stick-on 12 mm rubber feet
FEET = [(-55.0, -17.0), (-55.0, 17.0), (35.0, -20.0), (35.0, 20.0)]

# ---- fan: CanaKit Raspberry Pi Fan (RSP-FAN, 30 x 30 mm) ---------------------
# stands upright against the shell's front wall, behind the skull's eyes
FAN_SIZE = 30.0
FAN_T = 7.0              # frame thickness of the reference model
FAN_T_MAX = 7.6          # thickest fan the rails take
FAN_SLOT = FAN_T_MAX + 0.2
FAN_FIT = 0.2            # side clearance
FAN_Z0 = 20.5            # underside of the fan
FAN_RAIL_T, FAN_LIP = 1.6, 2.5
FAN_GRIP = 0.25          # two ridges that pinch the fan so it stays put while you close the case
SPRING_T, SPRING_SPAN, SPRING_PRESS = 0.6, 21.0, 0.5   # bar in the base that pushes it up
VENT_W, VENT_PITCH = 2.6, 4.4                    # slots in the front wall
VENT_TIE, VENT_TIE_Z = 1.6, 4.6                  # two cross-ties: their height / distance from the middle
ROOF_VENT_W, ROOF_VENT_Z0, ROOF_VENT_Z1 = 3.2, 44.0, 55.0   # one slot between each pair of ribs

# ---- microSD card: a slot through the chin -----------------------------------------
# The card's end is 30 mm in from the front of the chin, too deep for a finger, so the
# slot is sized for a card pushed in with a flat stick and pulled out with tweezers.
# SD_SLOT_W = 0 leaves it out
SD_SLOT_W, SD_SLOT_H = 14.0, 8.0   # the slot through the chin and the shell's front wall
SD_SLOT_CH = 2.0         # 45 deg corners along the top of the slot, which shorten the bridge over it
SD_FLOOR = 1.5           # the slot's floor is this far below the Pi's board: the underside of its socket as drawn
SD_SHELF_GAP = 3.0       # the floor that carries the card stops this far short of its end

# ---- power button: 12 mm momentary push button under an orange cap -------------
BTN_X = RIB_X[3]
SWITCH_HOLE_D = 12.4
BTN_HEAD_H = 2.5         # how far the button's rim stands above the roof
CAP_AF = 18.0            # the cap, across its flats
CAP_PIN, CAP_PIN_D = 3.0, 6.0   # peg under the cap that rests on the button
CAP_H = 7.5
CAP_FLARE = 1.6          # the cap widens at its foot so it cannot come out of the top
CAP_PLAY = 1.5           # how far it can rise before the socket stops it
SOCKET_WALL, SOCKET_H = 2.6, 10.5

# ============================================================================
# DERIVED GEOMETRY
# ============================================================================
_ARC_DY, _ARC_DZ = R_SH * (1 - cos(radians(45))), R_SH * sin(radians(45))
ZT = Z_SH + _ARC_DZ + (WS - _ARC_DY - TS)        # top of the roof
WC = WS + RAIL_T                                 # half-width of the cage
ZE_TOP = ZT + SPINE_H                            # top of the ribs
EB = ZE_TOP - ZR1                                # height of the ribs' ellipse
X_WALL = XS0 + WALL                              # inside face of the front wall
Z_SHELL0 = Z_LEDGE + 0.05                        # underside of the shell
BASE_HW = WS + FIT + RIM_T                       # half-width of the base
BASE_X1 = XS1 + FIT + RIM_T
CHIN_A = SKULL_A - 1.5                           # the chin sits a little inside the teeth
Z_CHIN = ZC0 - 0.4
FAN_Z1 = FAN_Z0 + FAN_SIZE

# Pi placement, not turned: microSD toward the skull, USB / Ethernet out of the +X end
PI_X0 = XS1 - USB_FACE_INSET - PI_USB_OVERHANG - PI_L
PI_Y0 = -(WS - WALL) + PORT_GAP
PI_Z = FLOOR + POST_H                            # underside of the PCB
PI_TOP = PI_Z + PI_T                             # top of the PCB (port heights are from here)

# microSD card, in its socket under the board.  The slot and the floor that carries the
# card are drawn for a Pi 4's, so that one base fits both boards: a Pi 5's card stands
# out 1.7 mm, not 2.4, so the floor stops 3.7 mm short of its end, and the slot is the
# same for it (its -Y side is held at the spring's tower for either card)
SD_CARD_Y, SD_PROUD = PI_BOARDS[4]["sd"]
SD_X = PI_X0 - SD_PROUD                          # the card's end
SD_Z0 = PI_Z - SD_FLOOR                          # floor of the slot
SD_Y0 = max(PI_Y0 + SD_CARD_Y - SD_SLOT_W / 2,   # the slot is centred on the card, but its -Y side
            -SPRING_SPAN / 2)                    # is no further out than the fan spring's tower
SD_Y1 = SD_Y0 + SD_SLOT_W
SD_Z1 = SD_Z0 + SD_SLOT_H                        # top of the slot

# power button stack-up, from the roof
Z_CAP0 = ZT + BTN_HEAD_H + CAP_PIN               # underside of the cap's body, button released
Z_SEAT1 = Z_CAP0 + CAP_PLAY + CAP_FLARE          # top of the socket's taper
CAP_AP = CAP_AF / 2                              # apothem of the cap
BORE_AP = CAP_AP + 0.2                           # ... of the socket's bore
WELL_AP = CAP_AP + CAP_FLARE + 0.4               # ... of the wider well underneath
SOCKET_AP = WELL_AP + SOCKET_WALL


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


def cyl_x(y, z, r, x0, x1):
    """Cylinder with its axis along X."""
    return Pos((x0 + x1) / 2, y, z) * Rot(0, 90, 0) * Cylinder(r, abs(x1 - x0))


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


def hexagon(apothem):
    """Flats facing +/-X, corners on the Y axis: across the body it is widest over its
    own rib, and along the body it stops short of the ribs either side."""
    return RegularPolygon(apothem, 6, major_radius=False, rotation=30)


def bridge_hole(x, y, d, z, span):
    """Extra cut under a hole that opens in a bridged ceiling at height z, so the bridge
    still prints: on the first layer a slot right across the bridge (every strand beside
    it still reaches both sides), on the second a square, then the round hole."""
    return (box_between(x - d / 2, x + d / 2, y - span / 2, y + span / 2, z - 0.01, z + LAYER)
            + box_between(x - d / 2, x + d / 2, y - d / 2, y + d / 2, z, z + 2 * LAYER))


def hex_prism(apothem, z0, z1):
    return Pos(0, 0, z0) * extrude(hexagon(apothem), z1 - z0)


def hex_taper(ap0, z0, ap1, z1):
    return loft([Pos(0, 0, z0) * hexagon(ap0), Pos(0, 0, z1) * hexagon(ap1)])


# ============================================================================
# CROSS-SECTIONS (drawn in Y-Z, looking along the body)
# ============================================================================
def tent_half(off, z_top, z_bot, n=10):
    """Right-hand half of the body's cross-section, moved `off` mm outward, from z_bot
    up to a flat top at z_top: upright wall, a rounded shoulder, then a 45 deg slope.
    Nothing in it leans past 45 deg, so a shell with this section prints either way up."""
    pts = [(WS + off, z_bot)]
    for i in range(n + 1):
        a = radians(45.0 * i / n)
        pts.append((WS - R_SH + (R_SH + off) * cos(a), Z_SH + (R_SH + off) * sin(a)))
    pts.append((TS + ZT + off * SQ2 - z_top, z_top))
    return pts


def tent_pts(off=0.0, z_top=None, z_bot=0.0):
    right = tent_half(off, ZT + off if z_top is None else z_top, z_bot)
    return right + [(-y, z) for y, z in reversed(right)]


def tent_inner_pts(z_bot=0.0):
    """The hollow inside the shell: walls WALL thick, the flat roof ROOF_T."""
    return tent_pts(-WALL, ZT - ROOF_T, z_bot)


def envelope_face(shrink=0.0, grow=0.0):
    """Outline of the cage seen along the body: upright at the rails, a half ellipse above.
    `grow` widens it without raising its top."""
    a, b = WC + grow - shrink, EB - shrink
    arc = EllipticalCenterArc((0, ZR1), a, b, 0, arc_size=180)
    return make_face([arc, Polyline((-a, ZR1), (-a, ZC0), (a, ZC0), (a, ZR1))])


def envelope_slab(x0, x1, ch0=RIB_CH, ch1=RIB_CH, grow=0.0):
    """A slice of that outline from x0 to x1, its outer edges bevelled."""
    full = envelope_face(grow=grow)
    parts = [extrude(Plane.YZ.offset(x0 + ch0) * full, amount=x1 - ch1 - x0 - ch0)]
    if ch0 > 0:
        parts.append(loft([Plane.YZ.offset(x0) * envelope_face(ch0, grow), Plane.YZ.offset(x0 + ch0) * full]))
    if ch1 > 0:
        parts.append(loft([Plane.YZ.offset(x1 - ch1) * full, Plane.YZ.offset(x1) * envelope_face(ch1, grow)]))
    return union(parts)


def body_prism(off, x0, x1, z_bot=0.0):
    """The body's cross-section, moved `off` outward, from x0 to x1."""
    return yz_prism(tent_pts(off, z_bot=z_bot), x0, x1)


# ============================================================================
# SHARED: socket openings, screw blocks
# ============================================================================
def end_openings(pi):
    """The three openings in the +X end as (centre, half-width, socket height), in board
    y, from the -Y side: USB, USB, Ethernet on a Pi 4, Ethernet, USB, USB on a Pi 5."""
    return sorted([(y, USB_HALF, 16.0) for y in pi["usb"]] + [(pi["eth"], ETH_HALF, 13.5)])


def port_cutters(pi):
    """Every socket opening.  They run down to the shell's lower edge: the shell is
    lowered over a Pi that is already screwed down, and the base's rim closes them.
    Printed upside-down they are open at the top, so nothing bridges over them."""
    cuts = []
    zb = Z_SHELL0 - 1.0
    y0, y1 = -WS - 1.0, -(WS - WALL) + 1.0              # through the -Y wall
    x, _ = pi_xy(pi["usbc"], 0)                         # USB-C power
    cuts.append(box_between(x - 6.5, x + 6.5, y0, y1, zb, PI_TOP + 1.6 + 3.6))
    for xp in pi["hdmi"]:                               # 2x micro-HDMI, 4 mm above their middle
        x, _ = pi_xy(xp, 0)
        cuts.append(box_between(x - 5.8, x + 5.8, y0, y1, zb, PI_TOP + pi["hdmi_h"] / 2 + 4.0))
    if pi["av"] is not None:                            # 3.5 mm AV jack: a Pi 4 has one
        x, _ = pi_xy(pi["av"], 0)
        cuts.append(box_between(x - 4.5, x + 4.5, y0, y1, zb, PI_TOP + 3.0))
        cuts.append(cyl_y(x, PI_TOP + 3.0, 4.5, y0, y1))

    x0, x1 = XS1 - WALL - 1.0, XS1 + 1.0                # through the +X end wall
    for yp, half, h in end_openings(pi):                # 2x dual USB-A (16 tall), Ethernet (13.5)
        _, y = pi_xy(0, yp)
        cuts.append(box_between(x0, x1, y - half, y + half, zb, PI_TOP + (h + 0.6)))
    return cuts


def usb_dividers(pi):
    """(y0, y1) of the two strips of wall left between the end sockets."""
    y = PI_Y0
    ops = end_openings(pi)
    return tuple((y + ya + ha, y + yb - hb) for (ya, ha, _), (yb, hb, _) in zip(ops, ops[1:]))


def sd_slot(x0, x1, z0, grow=0.0):
    """The microSD card's slot from x0 to x1, from z0 up, `grow` bigger at the sides and
    top.  Its top corners are cut at 45 deg, so the bridge over it is shorter."""
    ya, yb, zt, ch = SD_Y0 - grow, SD_Y1 + grow, SD_Z1 + grow, SD_SLOT_CH
    return yz_prism([(ya, z0), (yb, z0), (yb, zt - ch), (yb - ch, zt), (ya + ch, zt), (ya, zt - ch)], x0, x1)


def boss_box(x, y, z0, z1, grow=0.0):
    """Block against the side wall that one base screw threads into."""
    s = 1 if y > 0 else -1
    yi = WS - WALL
    return box_between(x - BOSS_L / 2 - grow, x + BOSS_L / 2 + grow, s * (yi - BOSS_D - grow), s * (yi + 0.01), z0, z1)


# ============================================================================
# PART: BASE
# ============================================================================
def chin_sketch():
    """The rounded nose of the base, under the skull."""
    return Pos(XS0 - FIT, 0) * (Ellipse(CHIN_A, BASE_HW) & Pos(-50, 0) * Rectangle(100, 200))


def base_outline():
    x0 = XS0 - FIT
    rect = Pos((x0 + BASE_X1) / 2, 0) * RectangleRounded(BASE_X1 - x0, 2 * BASE_HW, 3.0)
    rect += Pos(x0 + 5, 0) * Rectangle(10, 2 * BASE_HW)
    return rect + chin_sketch()


def spring_z():
    """(top of the two towers, top of the bar, top of its bump)."""
    z_bump = FAN_Z0 + 0.1 + SPRING_PRESS
    return z_bump - 0.6 - SPRING_T, z_bump - 0.6, z_bump


@cache   # the same for both boards
def make_base():
    base = extrude(base_outline(), Z_RIM)
    chin = extrude(chin_sketch(), Z_CHIN)
    chin = chamfer(chin.edges().group_by(Axis.Z)[-1].filter_by(lambda e: e.center().X < XS0 - 1.5), BASE_CH)
    base += chin
    base = chamfer(base.edges().group_by(Axis.Z)[0], BASE_CH)

    # the pocket the shell stands in, then the lower floor inside it
    base -= box_between(XS0 - FIT, XS1 + FIT, -(WS + FIT), WS + FIT, Z_LEDGE, Z_CHIN + 1)
    g = WALL + 0.6
    floor_cut = box_between(XS0 + g, XS1 - g, -(WS - g), WS - g, FLOOR, Z_LEDGE + 1)
    for x, y in BASE_SCREWS:                             # ... but not under the screw blocks
        floor_cut -= boss_box(x, y, FLOOR - 1, Z_LEDGE + 2, grow=0.6)
    base -= floor_cut

    # microSD card: a slot through the chin, then a floor level with the underside of the
    # socket that carries the card on to it.  The floor stops short of the card's end and
    # slopes down at 45 deg, which leaves room under the end for the tips of tweezers
    if SD_SLOT_W > 0:
        base -= sd_slot(XS0 - FIT - CHIN_A - 1, X_WALL + 0.5, SD_Z0)   # and the ledge, if the floor is set below it
        xa, xb, drop = XS0 - FIT - 0.01, SD_X - SD_SHELF_GAP, SD_Z0 - FLOOR
        base += xz_prism([(xa, FLOOR - 0.01), (xb + drop, FLOOR - 0.01), (xb, SD_Z0), (xa, SD_Z0)], SD_Y0, SD_Y1)

    # Pi standoffs
    for hx, hy in PI_HOLES:
        x, y = pi_xy(hx, hy)
        base += cyl_z(x, y, POST_D / 2, FLOOR - 0.01, PI_Z)
        base -= cyl_z(x, y, PI_SCREW_PILOT / 2, PI_Z - 5.5, PI_Z + 0.1)

    # screws up into the shell: clearance hole + recess for the pan head
    for x, y in BASE_SCREWS:
        base -= cyl_z(x, y, M3_CLEAR / 2, -1, Z_LEDGE + 1)
        base -= cyl_z(x, y, M3_HEAD_D / 2, -0.01, CBORE)

    # two towers and a thin bar between them: the bar pushes the fan up against its
    # stops in the shell.  It prints flat, as a bridge, so it bends along its layers
    z_tower, z_bar, z_bump = spring_z()
    h = SPRING_SPAN / 2
    for s in (-1, 1):
        base += box_between(X_WALL + 1.0, X_WALL + 6.6, s * h, s * (h + 3.5), FLOOR - 0.01, z_tower)
    base += box_between(X_WALL + 1.3, X_WALL + 6.3, -h - 3.5, h + 3.5, z_tower - 0.01, z_bar)
    base += box_between(X_WALL + 1.3, X_WALL + 6.3, -1.5, 1.5, z_bar - 0.01, z_bump)

    for fx, fy in FEET:
        base -= cyl_z(fx, fy, FOOT_D / 2, -0.01, FOOT_RECESS)
    return base


# ============================================================================
# PART: SHELL
# ============================================================================
def roof_vent_x():
    """Centres of the gaps between ribs that get a slot (not the one over the fan)."""
    return [(RIB_X[i] + RIB_X[i + 1]) / 2 for i in range(len(RIB_X) - 1)]


def make_shell(pi):
    outer = body_prism(0, XS0, XS1, Z_SHELL0)
    shell = outer - yz_prism(tent_inner_pts(Z_SHELL0 - 1), X_WALL, XS1 - WALL)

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

    # fan: two L-shaped rails on the front wall.  The fan slides up between them from
    # underneath until it meets two stops; a ridge on each rail pinches it lightly
    hw = FAN_SIZE / 2 + FAN_FIT
    x_lip = X_WALL + FAN_SLOT
    z_top = FAN_Z1 + 6.0
    for s in (-1, 1):
        rail = box_between(X_WALL - 0.01, x_lip + FAN_RAIL_T, s * hw, s * (hw + FAN_RAIL_T), Z_SHELL0, z_top)
        rail += box_between(x_lip, x_lip + FAN_RAIL_T, s * (hw - FAN_LIP), s * (hw + FAN_RAIL_T), Z_SHELL0, z_top)
        if s < 0 and pi["button"] is not None:
            # a Pi 5's own power button stands past the board's edge 0.15 mm from this
            # rail's lip, by the drawing.  Below the fan the lip only guides it in, so
            # there it stops short of the button, 1 mm above it
            rail -= box_between(x_lip - 0.01, x_lip + FAN_RAIL_T + 0.01, -hw, -(hw - FAN_LIP) + 0.01,
                                Z_SHELL0 - 1.0, PI_TOP + pi["button"][4] + 1.0)
        shell += rail & outer
        g = FAN_GRIP
        shell += yz_prism([(s * hw, FAN_Z0 + 1.0 - g), (s * (hw - g), FAN_Z0 + 1.0), (s * (hw - g), FAN_Z1 - g),
                           (s * hw, FAN_Z1)], X_WALL + 3.0, X_WALL + 4.2)
        y = s * 7.0                                      # stop: flat toward the fan, 45 deg behind
        shell += xz_prism([(X_WALL - 0.01, FAN_Z1 + 0.1), (X_WALL + 3.0, FAN_Z1 + 0.1),
                           (X_WALL + 3.0, FAN_Z1 + 1.0), (X_WALL - 0.01, FAN_Z1 + 4.0)], y - 1.5, y + 1.5)

    # the strips between the USB / Ethernet sockets, thickened above the Pi's board.
    # They end the print as two posts 20 mm tall, so they need the stiffness
    xi = XS1 - WALL
    z0, z1 = PI_TOP + 0.6, PI_TOP + 16.6
    prof = [(xi + 0.3, z0), (xi - 3.0, z0), (xi - 3.0, z1), (xi + 0.3, z1 + 3.3)]
    for ya, yb in usb_dividers(pi):
        shell += xz_prism(prof, ya, yb)

    for c in port_cutters(pi):
        shell -= c

    # the microSD card's way in, open at the lower edge like the socket openings, a little
    # bigger than the slot in the chin in front of it
    if SD_SLOT_W > 0:
        shell -= sd_slot(XS0 - 1, X_WALL + 1, Z_SHELL0 - 1, grow=FIT)

    # slots in the front wall, in front of the fan's blades
    zc = FAN_Z0 + FAN_SIZE / 2
    for i in range(6):
        y = (i - 2.5) * VENT_PITCH
        h = sqrt(13.5 ** 2 - y ** 2)
        shell -= box_between(XS0 - 1, X_WALL + 1, y - VENT_W / 2, y + VENT_W / 2, zc - h, zc + h)
    # ... tied across twice: the bars between the slots are 1.8 mm wide, and left 27 mm
    # tall they would sway under the nozzle.  Tied, none stands more than 8 mm alone
    hy = 2.5 * VENT_PITCH + VENT_W / 2 + 0.5
    for d in (-VENT_TIE_Z, VENT_TIE_Z):
        shell += box_between(XS0, X_WALL, -hy, hy, zc + d - VENT_TIE / 2, zc + d + VENT_TIE / 2)

    # one slot up each slope between every pair of ribs
    def slope_y(z):
        return TS + ZT - z
    za, zb = ROOF_VENT_Z0, ROOF_VENT_Z1
    for x in roof_vent_x():
        for s in (-1, 1):
            pts = [(s * (slope_y(za) + 3), za), (s * (slope_y(zb) + 3), zb),
                   (s * (slope_y(zb) - 6), zb), (s * (slope_y(za) - 6), za)]
            shell -= yz_prism(pts, x - ROOF_VENT_W / 2, x + ROOF_VENT_W / 2)

    # roof: the power button, and the two screws that hold the cage.  This flat strip
    # is what the shell stands on while it prints
    zc = ZT - ROOF_T
    shell -= cyl_z(BTN_X, 0, SWITCH_HOLE_D / 2, zc - 1, ZT + 1)
    for x in CAGE_SCREWS:
        shell -= cyl_z(x, 0, M3_CLEAR / 2, zc - 1, ZT + 1)
    return shell


# ============================================================================
# PART: CAGE (skull + spine + ribs + rails)
# ============================================================================
def make_skull():
    """Everything in front of the shell: half an egg on a short upright band, hollow.
    The hollow's roof slopes at 45 deg every way, so the skull prints as it stands."""
    at = Pos(XS0, 0, ZR1)
    sw, sb = WC + SKULL_GROW, EB + SKULL_GROW
    upper = box_between(XS0 - 80, XS0 + 80, -80, 80, ZR1, ZR1 + 100)
    front = box_between(XS0 - 80, XS0 + 0.5, -80, 80, ZC0, ZR1 + 100)   # laps 0.5 mm into the cage
    outer = (at * scale(Sphere(1), by=(SKULL_A, sw, sb))) & upper
    outer += Pos(XS0, 0, ZC0) * extrude(Ellipse(SKULL_A, sw), ZR1 - ZC0)
    outer &= front

    w = SKULL_WALL
    hollow = (at * scale(Sphere(1), by=(SKULL_A - w, sw - w, sb - w))) & upper
    hollow += Pos(XS0, 0, ZC0 - 1) * extrude(Ellipse(SKULL_A - w, sw - w), ZR1 - ZC0 + 1)
    hollow &= body_prism(FIT, XS0 - 80, XS0 + 1, ZC0 - 2)
    zh = ZT + FIT
    hollow &= xz_prism([(XS0 + 1, ZC0 - 2), (XS0 + 1, zh + 1), (XS0 - 80, zh - 80), (XS0 - 80, ZC0 - 2)], -80, 80)
    skull = outer - hollow

    # eye sockets and nose, straight through to the hollow
    face = Plane.YZ.offset(XS0 - 40)
    for s in (-1, 1):
        eye = Pos(s * EYE_Y, EYE_Z) * Rot(0, 0, -s * EYE_TILT) * Ellipse(EYE_RY, EYE_RZ)
        skull -= extrude(face * eye, amount=41)
    nose = Polygon((0, NOSE_Z + 4.5), (-4.3, NOSE_Z - 3.0), (0, NOSE_Z - 1.2), (4.3, NOSE_Z - 3.0), align=None)
    skull -= extrude(face * nose, amount=41)

    # teeth: grooves up the lower band, wider at the bottom, so each tooth tapers.  They
    # stop short of the hollow: cut right through, every tooth would start on the bed
    # as a piece of its own, 3 mm square
    g0, g1 = TOOTH_GAP0 / 2, TOOTH_GAP1 / 2
    keep = Pos(XS0, 0, ZC0 - 1) * extrude(Ellipse(SKULL_A - TOOTH_CUT, sw - TOOTH_CUT), TOOTH_H + 3)
    for k in range(TOOTH_N + 1):
        y = (k - TOOTH_N / 2) * TOOTH_PITCH
        notch = yz_prism([(y - g0, ZC0 - 0.01), (y + g0, ZC0 - 0.01), (y + g1, ZC0 + TOOTH_H),
                          (y - g1, ZC0 + TOOTH_H)], XS0 - SKULL_A - 2, XS0 - 9)
        skull -= notch - keep
    return skull


def stations():
    """(x0, x1) of each solid slice of the cage along the body, skull end first."""
    out = [(XS0, XS0 + CRANIUM)]
    out += [(x - RIB_W / 2, x + RIB_W / 2) for x in sorted(RIB_X)]
    return out


@cache   # the same for both boards
def make_cage():
    parts = [envelope_slab(XS0, XS0 + CRANIUM, ch0=0)]               # back of the skull
    parts += [envelope_slab(x - RIB_W / 2, x + RIB_W / 2, grow=RIB_PROUD) for x in RIB_X]

    # rails along both sides
    f = WS + FIT
    for s in (-1, 1):
        parts.append(yz_prism([(s * f, ZC0), (s * WC, ZC0), (s * WC, ZR1 - 1.2), (s * (WC - 1.2), ZR1),
                               (s * f, ZR1)], XS0, XS1))

    # a bar along each side, half-way up, from the skull to the last rib.  Without it
    # every rib is two legs that stand alone for 37 mm and lean in 22 mm before they
    # meet, and the print came apart on the way up.  The bar's underside is arched
    # between the ribs like the spine's, and the same 45 deg corners sit on top of it
    # and on the rails
    st = stations()
    gaps = [(xa, xb) for (_, xa), (xb, _) in zip(st, st[1:])]
    x0, x1, hw = XS0 + CRANIUM - 1, RIB_X[0], WC + 1

    def corners(z):
        out = []
        for xa, xb in gaps:
            out.append(xz_prism([(xa - 0.5, z - 0.01), (xa + ARCH, z - 0.01), (xa - 0.5, z + ARCH + 0.5)], -hw, hw))
            out.append(xz_prism([(xb + 0.5, z - 0.01), (xb - ARCH, z - 0.01), (xb + 0.5, z + ARCH + 0.5)], -hw, hw))
        return union(out)

    bar = box_between(x0, x1, -hw, hw, TIE_Z0, TIE_Z1) + corners(TIE_Z1)
    for i, (xa, xb) in enumerate(gaps):
        xa -= 0.7 if i == 0 else 0.0          # the bar leaves the skull's bevel this far in
        bar -= xz_prism([(xa - 0.01, TIE_Z0 - 0.01), (xa + ARCH, TIE_Z0 + ARCH), (xb - ARCH, TIE_Z0 + ARCH),
                         (xb + 0.01, TIE_Z0 - 0.01)], -hw, hw)
    parts.append(bar & extrude(Plane.YZ.offset(x0) * envelope_face(0.8), amount=x1 - x0))   # inside the ribs' bevels
    parts.append(corners(ZR1) & extrude(Plane.YZ.offset(x0) * envelope_face(1.2), amount=x1 - x0))   # inside the rail's bevel

    # spine: a neck the whole length, a vertebra on each rib, a socket for the button
    hn, zn = NECK_W / 2, ZT + NECK_H
    parts.append(yz_prism([(-hn, ZT), (hn, ZT), (hn, zn - 1.5), (hn - 1.5, zn), (-hn + 1.5, zn), (-hn, zn - 1.5)],
                          XS0, XS1))
    for x in RIB_X:
        if x == BTN_X:
            block = Pos(x, 0, 0) * hex_prism(SOCKET_AP, ZT - 10, ZT + SOCKET_H)
            block = chamfer(block.edges().group_by(Axis.Z)[-1], 1.5)
        else:
            block = box_between(x - KNOB_L / 2, x + KNOB_L / 2, -KNOB_W / 2, KNOB_W / 2, ZT - 10, ZT + KNOB_H)
            block = chamfer(block.edges().group_by(Axis.Z)[-1], 2.5)
        parts.append(block)
    cage = union(parts)

    # make room for the body
    cage -= body_prism(FIT, XS0, XS1 + 1, ZC0 - 1)

    # between ribs nothing holds the spine up while it prints, so its underside is
    # arched there: 45 deg up from each rib, a short flat bridge in the middle
    zr = ZT + FIT
    for xa, xb in gaps:
        cage -= xz_prism([(xa, ZT - 30), (xa, zr), (xa + ARCH, zr + ARCH), (xb - ARCH, zr + ARCH), (xb, zr),
                          (xb, ZT - 30)], -20, 20)

    # the button's socket: a well for the button's rim and the cap's foot, a taper
    # that stops the cap coming out, then a bore the cap slides in
    z_seat0 = Z_SEAT1 - (WELL_AP - BORE_AP)
    well = hex_prism(WELL_AP, ZT - 12, z_seat0 + 0.01) + hex_taper(WELL_AP, z_seat0, BORE_AP, Z_SEAT1)
    well += hex_prism(BORE_AP, Z_SEAT1 - 0.01, ZT + SOCKET_H + 1)
    cage -= Pos(BTN_X, 0, 0) * well

    # pilot holes for the two screws that come up through the shell's roof
    for x in CAGE_SCREWS:
        cage -= cyl_z(x, 0, M3_PILOT / 2, ZT, ZT + 6.5)
        cage -= bridge_hole(x, 0, M3_PILOT, zr, 2 * TS + 1.0)

    cage &= box_between(XS0 - 1, XS1, -100, 100, 0, 200)     # nothing hangs past the socket end
    return cage + make_skull()


# ============================================================================
# PART: BUTTON CAP
# ============================================================================
@cache   # the same for both boards
def make_button_cap():
    """Six-sided cap that rests on the push button by a peg.  Its foot is wider than
    the socket's bore, so it goes in from underneath and cannot come out of the top."""
    z0 = Z_CAP0
    body = hex_prism(CAP_AP, z0, z0 + CAP_H)
    body = chamfer(body.edges().group_by(Axis.Z)[-1], 1.2)
    cap = body + hex_taper(CAP_AP + CAP_FLARE, z0, CAP_AP, z0 + CAP_FLARE)
    cap += cyl_z(0, 0, CAP_PIN_D / 2, z0 - CAP_PIN, z0 + 0.01)
    # power symbol, sunk into the top
    mark = Circle(5.6) - Circle(4.3) - Pos(0, 5) * Rectangle(3.4, 6) + Pos(0, 3.4) * Rectangle(1.4, 5.6)
    cap -= Pos(0, 0, z0 + CAP_H - 0.6) * extrude(Rot(0, 0, -90) * mark, 1)
    return Pos(BTN_X, 0, 0) * cap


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
    parts.append(blk(PI_L - 18.2, PI_L + 3.0, eth - 8.0, eth + 8.0, 0, 13.5))     # Ethernet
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
    if pi["button"] is not None:                                     # and its power button, on the
        bx0, bx1, by0, by1, bh = pi["button"]                        # microSD end (measured off the drawing)
        parts.append(blk(0.4, bx1, by0, by1, 0, bh))
        parts.append(blk(bx0, 0.4, 17.4, 19.5, 0.6, 2.7))
    parts.append(blk(7.2, 57.8, 50.0, 55.0, 0, 8.5))                # GPIO header
    sd_y, sd_out = pi["sd"]
    parts.append(blk(-sd_out, 12.0, sd_y - 6.0, sd_y + 6.0, -PI_T - 1.5, -PI_T))   # microSD + card
    return union(parts)


def make_fan():
    """30 mm fan against the front wall, pushed up to its stops (frame and hub only)."""
    frame = RectangleRounded(FAN_SIZE, FAN_SIZE, 2.5) - Circle(FAN_SIZE / 2 - 1.0)
    fan = extrude(frame, FAN_T) + Pos(0, 0, 0.5) * Cylinder(8.0, FAN_T - 1.0, align=(C, C, MIN))
    return Pos(X_WALL, 0, FAN_Z0 + 0.1 + FAN_SIZE / 2) * Rot(0, 90, 0) * fan


def make_switch():
    """Generic 12 mm momentary push button through the roof: 15 mm rim outside, M12
    body, 14 mm hex nut inside, ~27 mm below the roof incl. terminals."""
    head = cyl_z(BTN_X, 0, 7.5, ZT, ZT + BTN_HEAD_H)
    body = cyl_z(BTN_X, 0, 5.9, ZT - 21.0, ZT)
    nut = cyl_z(BTN_X, 0, 8.1, ZT - ROOF_T - 3.0, ZT - ROOF_T)       # across corners
    pins = cyl_z(BTN_X, 0, 4.0, ZT - 27.0, ZT - 21.0)
    return union([head, body, nut, pins])


def make_hardware():
    """Feet and screw heads (preview only)."""
    feet = [cyl_z(fx, fy, 6.0, -3.5, FOOT_RECESS) for fx, fy in FEET]
    heads = [cyl_z(x, y, 2.8, CBORE - 2.2, CBORE) for x, y in BASE_SCREWS]
    heads += [cyl_z(x, 0, 2.8, ZT - ROOF_T - 2.2, ZT - ROOF_T) for x in CAGE_SCREWS]
    return union(feet), union(heads)


# ============================================================================
# BUILD + EXPORT
# ============================================================================
def build(model=4):
    """Every part of the case for one board (4 or 5), where it sits in the assembled case."""
    return {"base": make_base(), "shell": make_shell(PI_BOARDS[model]), "cage": make_cage(),
            "button": make_button_cap()}


def to_print_orientation(parts):
    """Lay each part on the bed the way it should be printed."""
    turned = dict(parts)                                    # base, cage: as they stand
    turned["shell"] = Rot(180, 0, 0) * parts["shell"]       # on the flat strip of its roof
    turned["button"] = Rot(180, 0, 0) * parts["button"]     # face down
    out = {}
    for name, shape in turned.items():
        bb = shape.bounding_box()
        out[name] = Pos(-(bb.min.X + bb.max.X) / 2, -(bb.min.Y + bb.max.Y) / 2, -bb.min.Z) * shape
    return out


PURPLE, BONE, ORANGE = (0.29, 0.14, 0.28), (0.91, 0.86, 0.74), (0.90, 0.50, 0.18)
COLORS = {"base": PURPLE, "shell": PURPLE, "cage": BONE, "button": ORANGE}

PER_BOARD = ("shell",)   # cut for one board; every other part fits both

# what goes on each plate: (part, copies).  One plate per filament colour.  A plate that
# holds a part cut for one board is written once for each, with _pi4 / _pi5 at the end
PLATES = {
    "plate_1_purple": [("base", 1), ("shell", 1)],
    "plate_2_bone": [("cage", 1)],
    "plate_3_orange": [("button", 1)],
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


def reference_parts(model=4):
    return [(f"ref_raspberry_pi_{model}", make_pi(PI_BOARDS[model]), (0.1, 0.5, 0.2)),
            ("ref_fan", make_fan(), (0.2, 0.2, 0.22)),
            ("ref_power_button", make_switch(), (0.75, 0.75, 0.78))]


def main():
    out = Path(__file__).resolve().parent
    for sub in ("stl", "step", "3mf"):
        (out / sub).mkdir(exist_ok=True)

    for n, model in enumerate(PI_BOARDS):
        tag = f"pi{model}"
        parts = build(model)
        printable = to_print_orientation(parts)

        # the shell once for each board, the other parts once
        for name, shape in printable.items():
            if name not in PER_BOARD and n > 0:
                continue
            fname = f"{name}_{tag}" if name in PER_BOARD else name
            export_stl(shape, str(out / "stl" / f"{fname}.stl"), tolerance=0.01, angular_tolerance=0.1)
            bb = shape.bounding_box()
            print(f"{fname:9s} {bb.size.X:6.1f} x {bb.size.Y:6.1f} x {bb.size.Z:5.1f} mm  "
                  f"zmin={bb.min.Z:+.3f}  vol={shape.volume / 1000:6.2f} cm3  valid={shape.is_valid}")

        for plate, items in PLATES.items():
            if any(name in PER_BOARD for name, _ in items):
                write_plate(out / "3mf" / f"{plate}_{tag}.3mf", printable, items)
            elif n == 0:
                write_plate(out / "3mf" / f"{plate}.3mf", printable, items)

        # assembled STEP (for Fusion / FreeCAD / Onshape) + reference parts
        kids = []
        for name, shape in parts.items():
            shape.label = name
            shape.color = Color(*COLORS[name])
            kids.append(shape)
        for name, shape, col in reference_parts(model):
            shape.label = name
            shape.color = Color(*col)
            kids.append(shape)
        export_step(Compound(children=kids, label=f"ribcage_{tag}"), str(out / "step" / f"ribcage_assembly_{tag}.step"))
    print("written to", out)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--assembled":
        # assembled-position STLs for rendering and the website:
        #   uv run ribcage_case.py --assembled DIR [--board 4|5]
        dst = Path(sys.argv[2])
        board = int(sys.argv[sys.argv.index("--board") + 1]) if "--board" in sys.argv else 4
        dst.mkdir(parents=True, exist_ok=True)
        shapes = build(board)
        for name, shape, _ in reference_parts(board):
            shapes[name] = shape
        shapes["ref_feet"], shapes["ref_screws"] = make_hardware()
        for name, shape in shapes.items():
            export_stl(shape, str(dst / f"{name}.stl"), tolerance=0.02, angular_tolerance=0.15)
        print("assembled STLs written to", dst)
    else:
        main()
