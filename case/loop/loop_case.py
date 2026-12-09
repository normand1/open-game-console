# /// script
# requires-python = ">=3.10"
# dependencies = ["build123d"]
# ///
"""
OPEN LOOP - Raspberry Pi 4 Model B or Raspberry Pi 5 case with no walls: two hoops of
tube on a tray, a pegboard hung between the back hoop's legs by four orange straps, and
the Pi standing upright on the pegboard in the open (parametric CAD source).

Regenerate every output file with:

    uv run loop_case.py

Nothing here is cut for a socket, so the printed parts are the same for both boards.
Only the assembled STEP file, which carries a reference board, is written once for each
(loop_assembly_pi4.step, loop_assembly_pi5.step).

Printed parts (all print without supports):
    hoop_front  cream     the hoop in front of the Pi.  Printed lying on the flat along its back
    hoop_back   cream     the hoop the pegboard hangs in, with the two struts that reach
                          forward to the front hoop.  Printed lying on its flat, struts up
    tray        cream     the rail round the foot, the floor, a boot under each leg and a
                          tab behind each leg.  Printed as it stands
    board       cream     the pegboard, with the Pi's four posts.  Printed face up
    strap  x4   orange    pegboard to back hoop, behind both.  Two square pips on each fill
                          two of the pegboard's holes.  Printed pips up
    card        charcoal  holds the fan in front of the processor.  Printed front down
    pod         charcoal  the box on the tray with the power button in its top and a
                          heart of small holes in its front.  Printed top down
    backer      orange    the sheet behind the heart.  Printed flat

Every part starts on the bed as one piece, and nothing leans for long while it stands
alone (../print_check.py makes both checks on the STL files).

Coordinate frame of the assembled case (mm):
    X  across, as you face it: USB / Ethernet at +X (your right), the microSD card at -X
    Y  front to back: you stand at -Y; the pegboard and the back hoop are at +Y
    Z  up, 0 = underside of the tray.  USB-C / HDMI / audio point down
"""
import sys
from math import cos, pi, sin, sqrt
from pathlib import Path

from build123d import *

C, MIN, MAX = Align.CENTER, Align.MIN, Align.MAX

# ============================================================================
# PARAMETERS
# ============================================================================

# ---- the two hoops -------------------------------------------------------------
TUBE_D = 13.0
TUBE_FLAT = 4.4          # the flat along the back of each hoop is this far from the tube's axis
HOOP_X = 56.5            # the legs' axes are this far each side of the middle
HOOP_Y = 22.0            # the front hoop's axis is this far in front of the middle, the back hoop's as far behind
HOOP_TOP = 142.0         # axis of the top bars
HOOP_R = 18.0            # the corners, on the tube's axis
SEAM = 22.0              # where the legs stand on the tray's boots
STRUT_X = 32.0           # the two struts between the top bars: on the back hoop, reaching forward
STRUT_D = 11.5
BORE_D = 6.8             # the hole down each strut for its screw and the screwdriver
BORE_GRIP = 3.0          # strut left under the head of that screw
ACCESS_D = 6.5           # the hole through each back leg that the screwdriver reaches a front tab through

# ---- the tray ------------------------------------------------------------------
FLOOR = 2.4
RAIL_R = 8.0             # the rail round the tray: a circle of this radius ...
RAIL_Z = 3.1             # ... with its middle this high, cut off flat underneath
TRAY_R = 16.0            # the tray's corners, on the rail's middle line
BEND_R = 15.0            # each boot turns from upright to level on this radius
BOOT_Z = 4.4             # height of a boot's axis where it runs into the rail
WEB = 5.0                # half the thickness of the web that fills under each boot
TAB_W, TAB_T = 9.0, 3.0  # the tab that stands behind each leg
TAB_TOP = {-1: 41.0, 1: 32.0}        # how high it stands: front legs (-1), back legs (1)
TAB_SCREW = {-1: 36.0, 1: 27.0}      # height of the screw through it
GRID_W, GRID_DEPTH = 0.8, 0.4        # lines scored in the floor, on the pegboard's pitch (GRID_DEPTH 0 = none)
FOOT_D, FOOT_RECESS = 12.4, 0.8      # stick-on 12 mm rubber feet
FEET = [(-40.0, -36.0), (40.0, -36.0), (-40.0, 36.0), (40.0, 36.0)]

# ---- the pegboard --------------------------------------------------------------
BOARD_HW = 46.0          # its half-width
BOARD_Z = (28.0, 128.0)  # its lower and upper edge
BOARD_T = 3.0
PITCH, HOLE = 8.0, 4.0   # square holes
COLS, ROWS = 11, 12
ROW_0 = 34.0             # height of the lowest row
STRAP_ROWS = (50.0, 122.0)           # the rows the straps are on
PIP_X = (32.0, 40.0)     # the two holes each strap's pips fill (and the same on the other side)
STUD_X = 24.0            # the stud on the pegboard each strap is screwed to
STUD_D, STUD_H = 7.0, 4.5
FIT = 0.25               # generic clearance between printed parts

# ---- the straps ----------------------------------------------------------------
STRAP_T, STRAP_H = 3.0, 8.0
STRAP_X = (20.0, 60.5)   # from here to here, on the +X side
PIP, PIP_H = 3.7, 2.6    # each pip: its side, and how far it reaches into the hole (0.4 short of the face)

# ---- Raspberry Pi 4 Model B and Raspberry Pi 5 (official mechanical drawings) ----
# Both boards are 85 x 56 mm with the same four holes.  Board coordinates, mm: x from
# the microSD end along the USB-C / HDMI edge, y from that edge.
PI_L, PI_W, PI_T = 85.0, 56.0, 1.5
PI_HOLES = [(3.5, 3.5), (61.5, 3.5), (3.5, 52.5), (61.5, 52.5)]   # 58 x 49
# Where the two differ (the Arcade Wedge's figures): socket centres, the height of a
# micro-HDMI socket, the middle of the processor, and the microSD card under the board
# (the middle of the card in y, and how far its end stands out past the board's edge).
# In this case they move only the reference board: nothing printed follows them.
PI_BOARDS = {
    4: {"name": "Raspberry Pi 4 Model B",
        "usb": (9.0, 27.0), "eth": 45.75,
        "usbc": 11.2, "hdmi": (26.0, 39.5), "hdmi_h": 3.0, "av": 54.0,
        "soc": (29.25, 32.5), "sd": (28.0, 2.4)},
    5: {"name": "Raspberry Pi 5",
        "usb": (29.1, 47.0), "eth": 10.2,                  # Ethernet and USB change places
        "usbc": 11.2, "hdmi": (25.8, 39.2), "hdmi_h": 3.4, "av": None,   # no audio socket
        "soc": (33.1, 22.9), "sd": (27.7, 1.7)},           # both measured off the drawing
}
PI_USB_OVERHANG = 3.0    # USB / Ethernet shells past the PCB edge
PI_X0 = -44.0            # the board's microSD end
PI_Z0 = 56.0             # the board's lower edge: the one with USB-C, HDMI and audio
PI_LIFT = 11.0           # back of the board above the pegboard's face: the microSD card comes out over the back hoop's leg
POST_D, POST_FOOT = 6.4, 8.8

# ---- fasteners -----------------------------------------------------------------
M3_CLEAR = 3.4
M3_PILOT = 2.8           # M3 screws self-tap into printed plastic
M3_HEAD_D = 6.6
M25_PILOT = 2.15         # M2.5 screws self-tap too
THREAD = 7.0             # depth of the pilot holes
LAYER = 0.2              # layer height the parts are meant to be printed at

# ---- fan: CanaKit Raspberry Pi Fan (RSP-FAN, 30 x 30 mm), in the card ------------
FAN_SIZE = 30.0
FAN_T = 7.0              # frame thickness of the reference model
FAN_T_MAX = 7.6          # thickest fan the card takes
FAN_SLOT = FAN_T_MAX + 0.2
FAN_FIT = 0.2            # side clearance
FAN_GRIP = 0.25          # two ridges that pinch the fan so it cannot rattle
CPU = (29.5, 32.5)       # a Pi 4's processor's middle, on the board: the fan is placed by it.
                         # It stays there for a Pi 5, whose processor is 8.4 mm from the fan's middle
FAN_DROP = 2.0           # the fan's middle is this far below it, clear of the header's plugs
CARD_D = 23.5            # back of the card above the pegboard's face: 2.5 mm over the pins of the Pi's header
CARD_WALL = 2.0
LIP, LIP_FLAT = 1.5, 0.8                         # lips behind the fan: how far they reach over it, and their square edge
ARM_W = 13.3             # the arm up the card's +X side
FOOT_X = (0.7, 20.0)     # the foot that stands on the pegboard, above the Pi
FOOT_Z = (113.5, 127.5)
CARD_SCREWS = ((8.0, 122.0), (16.0, 122.0))      # two pegboard holes: its screws come through them from behind
VENT, VENT_PITCH = 4.0, 5.4                      # the square holes in front of the fan

# ---- the pod, the power button and the heart ---------------------------------------
SWITCH_HOLE_D = 12.4     # hole for an M12-thread panel button (0 = no button)
POD_X, POD_Y = (11.0, 43.0), (-42.0, -12.0)
POD_H = 36.0
POD_WALL, POD_TOP = 2.0, 2.4
POD_BOSS = 7.0           # the two square posts inside its back corners that the tray's screws thread into
HEART = (".XX.XX.",
         "XXXXXXX",
         "XXXXXXX",
         ".XXXXX.",
         "..XXX..",
         "...X...")
DOT, DOT_PITCH = 1.8, 2.6
HEART_Z = 19.0           # the heart's middle above the tray's floor
BACKER_T = 1.2
RIB = (1.8, 1.2)         # the two ribs that keep the backer against the front wall
WIRE_NOTCH = (6.0, 4.0)  # where the button's leads leave, at the foot of the back wall

# ============================================================================
# DERIVED GEOMETRY
# ============================================================================
Q = 1.0 / sqrt(2.0)
BIG = 700.0
TUBE_R = TUBE_D / 2
TRAY_Y = HOOP_Y + BEND_R + TRAY_R                # the rail's middle line, front and back
Y_BACK = HOOP_Y + TUBE_FLAT                      # the plane of the back hoop's flat: the pegboard's back, the straps' front
Y_FACE = Y_BACK - BOARD_T                        # the pegboard's face
Y_FRONT = -HOOP_Y + TUBE_FLAT                    # the plane of the front hoop's flat: the struts end here
COL_X = [(i - (COLS - 1) / 2) * PITCH for i in range(COLS)]
ROW_Z = [ROW_0 + j * PITCH for j in range(ROWS)]
STRAPS = {"strap_1": (1, STRAP_ROWS[0]), "strap_2": (-1, STRAP_ROWS[0]),
          "strap_3": (1, STRAP_ROWS[1]), "strap_4": (-1, STRAP_ROWS[1])}

PI_D = PI_LIFT + PI_T                            # top of the Pi's board above the pegboard's face
FAN_X, FAN_Z = PI_X0 + CPU[0], PI_Z0 + CPU[1] - FAN_DROP
FAN_HW = FAN_SIZE / 2 + FAN_FIT
POCKET_D = CARD_D + LIP + LIP_FLAT               # back of the fan
WALL_D = POCKET_D + FAN_SLOT                     # front of the fan = back of the card's front wall
CARD_FRONT = WALL_D + CARD_WALL
ARM_X = (FAN_X + FAN_HW, FAN_X + FAN_HW + ARM_W)
CARD_Z0 = FAN_Z - FAN_HW - CARD_WALL             # the card's lower edge
CARD_Z1 = FAN_Z + FAN_HW                         # top of the walls each side of the fan

POD_Z = (FLOOR, FLOOR + POD_H)
POD_CX, POD_CY = (POD_X[0] + POD_X[1]) / 2, (POD_Y[0] + POD_Y[1]) / 2
POD_SCREWS = [(POD_X[0] + POD_WALL + POD_BOSS / 2, POD_Y[1] - POD_WALL - POD_BOSS / 2),
              (POD_X[1] - POD_WALL - POD_BOSS / 2, POD_Y[1] - POD_WALL - POD_BOSS / 2)]


def pi_xz(x, y):
    """A point on the Pi's board -> where it is as you face the case."""
    return (PI_X0 + x, PI_Z0 + y)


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


def poly(pts):
    return Polygon(*pts, align=None)


def xz_solid(sketch, y0, y1):
    """Extrude a sketch drawn as you face the case (x across, z up) from y0 to y1."""
    return extrude(Plane.XZ.offset(-(y0 + y1) / 2) * sketch, amount=abs(y1 - y0) / 2, both=True)


def yz_prism(pts, x0, x1):
    """Extrude a polygon drawn in the Y-Z plane from x0 to x1."""
    return extrude(Plane.YZ.offset((x0 + x1) / 2) * poly(pts), amount=abs(x1 - x0) / 2, both=True)


def xy_prism(pts, z0, z1):
    """Extrude a polygon drawn in the X-Y plane from z0 to z1."""
    return Pos(0, 0, (z0 + z1) / 2) * extrude(poly(pts), amount=abs(z1 - z0) / 2, both=True)


def both_sides(shape):
    """The shape and its mirror image in the plane x = 0."""
    return shape + mirror(shape, about=Plane.YZ)


# Things on the pegboard are drawn by where they are as you face it (x, z) and how far
# they stand out of its face toward you (d).
def face_box(x0, x1, z0, z1, d0, d1):
    return box_between(x0, x1, Y_FACE - d0, Y_FACE - d1, z0, z1)


def face_cyl(x, z, r, d0, d1):
    return cyl_y(x, z, r, Y_FACE - d0, Y_FACE - d1)


def face_cone(x, z, r0, r1, d0, d1):
    """Radius r0 at d0, r1 at d1."""
    return Pos(x, Y_FACE - d0, z) * Rot(90, 0, 0) * Cone(r0, r1, d1 - d0, align=(C, C, MIN))


def face_solid(sketch, d0, d1):
    return xz_solid(sketch, Y_FACE - d0, Y_FACE - d1)


def wire_of(*curves):
    return Wire([e for c in curves for e in c.edges()])


# ============================================================================
# PARTS: THE TWO HOOPS
# ============================================================================
def hoop_tube(yc):
    """The tube: up one leg, across the top, down the other.  Its section is a circle
    with a flat along the back (+Y), which is what it lies on while it prints."""
    x, zt, r, k = HOOP_X, HOOP_TOP, HOOP_R, HOOP_R * (1 - Q)
    path = wire_of(Line((x, yc, SEAM), (x, yc, zt - r)),
                   ThreePointArc((x, yc, zt - r), (x - k, yc, zt - k), (x - r, yc, zt)),
                   Line((x - r, yc, zt), (-x + r, yc, zt)),
                   ThreePointArc((-x + r, yc, zt), (-x + k, yc, zt - k), (-x, yc, zt - r)),
                   Line((-x, yc, zt - r), (-x, yc, SEAM)))
    section = Circle(TUBE_R) & (Pos(0, TUBE_FLAT - BIG / 2) * Rectangle(BIG, BIG))
    return sweep(Pos(x, yc, SEAM) * section, path=path)


def make_hoop_front():
    hoop = hoop_tube(-HOOP_Y)
    for s in (-1, 1):
        # the struts' screws, and the screws through the tray's front tabs, thread into its flat
        hoop -= cyl_y(s * STRUT_X, HOOP_TOP, M3_PILOT / 2, Y_FRONT + 0.01, Y_FRONT - THREAD)
        hoop -= cyl_y(s * HOOP_X, TAB_SCREW[-1], M3_PILOT / 2, Y_FRONT + 0.01, Y_FRONT - THREAD)
    return hoop


def make_hoop_back():
    hoop = hoop_tube(HOOP_Y)
    # two struts reach forward from the top bar to the front hoop's flat
    hoop += union([cyl_y(s * STRUT_X, HOOP_TOP, STRUT_D / 2, Y_FRONT, HOOP_Y) for s in (-1, 1)])
    for s in (-1, 1):
        # down each strut: room for a screw's head and the screwdriver, from the back
        bore = cyl_y(s * STRUT_X, HOOP_TOP, BORE_D / 2, Y_BACK + 1, Y_FRONT + BORE_GRIP)
        hoop -= bore
        hoop -= cyl_y(s * STRUT_X, HOOP_TOP, M3_CLEAR / 2, Y_BACK, Y_FRONT - 1)
        # the bore's end is a ceiling with a hole in it while the hoop prints.  Its first
        # layer is left open in a slot right across, the second in a square, so every
        # strand of both is a bridge and the screw's head has a flat seat
        c, ys = M3_CLEAR / 2, Y_FRONT + BORE_GRIP
        hoop -= Pos(0, -LAYER, 0) * bore & box_between(s * STRUT_X - c, s * STRUT_X + c, ys + 1, ys - LAYER,
                                                      HOOP_TOP - BORE_D, HOOP_TOP + BORE_D)
        hoop -= box_between(s * STRUT_X - c, s * STRUT_X + c, ys + 0.01, ys - 2 * LAYER, HOOP_TOP - c, HOOP_TOP + c)
        x = s * HOOP_X
        for z in STRAP_ROWS:                             # the straps' screws
            hoop -= cyl_y(x, z, M3_PILOT / 2, Y_BACK + 0.01, Y_BACK - THREAD)
        hoop -= cyl_y(x, TAB_SCREW[1], M3_PILOT / 2, Y_BACK + 0.01, Y_BACK - THREAD)     # the tray's back tabs
        hoop -= cyl_y(x, TAB_SCREW[-1], ACCESS_D / 2, Y_BACK + 1, HOOP_Y - TUBE_R - 1)   # the way to its front tabs
    return hoop


# ============================================================================
# PART: TRAY
# ============================================================================
def tray_plan(inset=0.0):
    """The tray seen from above: the rail's middle line, moved `inset` mm inward."""
    return RectangleRounded(2 * (HOOP_X - inset), 2 * (TRAY_Y - inset), TRAY_R - inset)


def make_rail():
    """The rail round the tray: a round moulding, flat underneath."""
    path = tray_plan().wire()
    p0, t0 = path @ 0, path % 0
    start = Plane(origin=p0, x_dir=Vector(0, 0, 1).cross(t0), z_dir=t0)
    section = (Pos(0, RAIL_Z) * Circle(RAIL_R)) & (Pos(0, BIG / 2) * Rectangle(BIG, BIG))
    return sweep(start * section, path=path)


def boot_height(u):
    """Height of a boot's axis, u mm out from the leg's axis toward the rail."""
    if u <= 0:
        return BOOT_Z + BEND_R
    if u >= BEND_R:
        return BOOT_Z
    return BOOT_Z + BEND_R - sqrt(BEND_R ** 2 - (BEND_R - u) ** 2)


def make_boot(sx, sy):
    """What one leg stands on: a tube that turns from upright to level and runs into the
    rail, front legs forward and back legs backward.  A web fills under the turn, so
    nothing hangs over while the tray prints.  A tab stands behind the leg, against the
    flat on its back, and one screw through the tab holds the leg."""
    x, y0, k = sx * HOOP_X, sy * HOOP_Y, BEND_R * (1 - Q)
    zc = BOOT_Z + BEND_R
    path = wire_of(Line((x, y0, SEAM), (x, y0, zc)),
                   ThreePointArc((x, y0, zc), (x, y0 + sy * k, BOOT_Z + k), (x, y0 + sy * BEND_R, BOOT_Z)),
                   Line((x, y0 + sy * BEND_R, BOOT_Z), (x, y0 + sy * (BEND_R + 3.0), BOOT_Z)))
    boot = sweep(Pos(x, y0, SEAM) * Circle(TUBE_R), path=path)

    us = [-2.0, -2.0, 0.0] + [BEND_R * i / 12 for i in range(1, 13)] + [BEND_R + 3.0, BEND_R + 3.0]
    zs = [0.0, zc] + [boot_height(u) for u in us[2:-1]] + [0.0]
    boot += yz_prism([(y0 + sy * u, z) for u, z in zip(us, zs)], x - WEB, x + WEB)

    yt = y0 + TUBE_FLAT                                  # the leg's flat
    h = TAB_W / 2
    boot += xz_solid(Pos(x, TAB_TOP[sy] / 2 - 5.0) * RectangleRounded(TAB_W, TAB_TOP[sy] + 10.0, 2.5), yt, yt + TAB_T)
    if sy < 0:                                           # between a front leg's web and its tab
        boot += box_between(x - h, x + h, y0 + 1.9, yt + 0.01, 0, SEAM)
    boot -= box_between(x - h - 1, x + h + 1, yt - 2 * TUBE_R, yt, SEAM, TAB_TOP[sy] + 1)   # the leg's own place
    boot -= cyl_y(x, TAB_SCREW[sy], M3_CLEAR / 2, yt - 1, yt + TAB_T + 1)
    return boot


def make_tray():
    tray = extrude(tray_plan(), FLOOR) + make_rail()
    for sx in (-1, 1):
        for sy in (-1, 1):
            tray += make_boot(sx, sy)

    if GRID_DEPTH > 0:                                   # lines scored in the floor, on the pegboard's pitch
        lines = [Pos(x, 0) * Rectangle(GRID_W, 2 * TRAY_Y) for x in COL_X]
        lines += [Pos(0, (j - 5) * PITCH) * Rectangle(2 * HOOP_X, GRID_W) for j in range(11)]
        score = Pos(0, 0, FLOOR - GRID_DEPTH) * extrude(union(lines) & tray_plan(RAIL_R + 1.5), GRID_DEPTH + 1)
        for x, y in POD_SCREWS:                          # not under the pod's screws
            score -= cyl_z(x, y, 4.5, 0, FLOOR + 2)
        tray -= score

    tray -= box_between(-BIG / 2, BIG / 2, -BIG / 2, BIG / 2, -50, 0)     # the boots' tubes reach below the underside
    for x, y in POD_SCREWS:
        tray -= cyl_z(x, y, M3_CLEAR / 2, -1, FLOOR + 1)
    for fx, fy in FEET:
        tray -= cyl_z(fx, fy, FOOT_D / 2, -0.01, FOOT_RECESS)
    return tray


# ============================================================================
# PARTS: PEGBOARD AND STRAPS
# ============================================================================
def pi_posts():
    return [pi_xz(hx, hy) for hx, hy in PI_HOLES]


def studs():
    return [(s * STUD_X, z) for z in STRAP_ROWS for s in (-1, 1)]


def board_holes():
    """(x, z) of every square hole.  A hole under a post or a stud is left out, and the
    two the card's screws come through are round."""
    out = []
    for x in COL_X:
        for z in ROW_Z:
            if any(max(abs(x - px), abs(z - pz)) < HOLE / 2 + POST_FOOT / 2 for px, pz in pi_posts()):
                continue
            if any(abs(x - sx) < 1 and abs(z - sz) < 1 for sx, sz in studs() + list(CARD_SCREWS)):
                continue
            out.append((x, z))
    return out


def make_board():
    zm, h = (BOARD_Z[0] + BOARD_Z[1]) / 2, BOARD_Z[1] - BOARD_Z[0]
    sheet = Pos(0, zm) * RectangleRounded(2 * BOARD_HW, h, 3.0)
    sheet -= union([Pos(x, z) * Rectangle(HOLE, HOLE) for x, z in board_holes()])
    sheet -= union([Pos(x, z) * Circle(M3_CLEAR / 2) for x, z in CARD_SCREWS])
    board = face_solid(sheet, -BOARD_T, 0)

    add = []
    for x, z in pi_posts():                              # the Pi's posts, wider at the foot
        add.append(face_cyl(x, z, POST_D / 2, -0.01, PI_LIFT))
        add.append(face_cone(x, z, POST_FOOT / 2, POST_D / 2, -0.01, (POST_FOOT - POST_D) / 2))
    for x, z in studs():                                 # a stud for each strap's screw
        add.append(face_cyl(x, z, STUD_D / 2, -0.01, STUD_H))
    board += union(add)

    for x, z in pi_posts():
        board -= face_cyl(x, z, M25_PILOT / 2, PI_LIFT - 8.0, PI_LIFT + 0.1)
    for x, z in studs():                                 # from behind, stopping short of the stud's face
        board -= face_cyl(x, z, M3_PILOT / 2, -BOARD_T - 0.1, STUD_H - 1.0)
    return board


def make_strap(side=1, z=STRAP_ROWS[0]):
    """A strap lies behind the pegboard and the back hoop's leg and is screwed to both
    from behind.  Its two pips fill two of the pegboard's holes."""
    xm, w = (STRAP_X[0] + STRAP_X[1]) / 2, STRAP_X[1] - STRAP_X[0]
    plate = xz_solid(Pos(xm, z) * RectangleRounded(w, STRAP_H, 2.0), Y_BACK, Y_BACK + STRAP_T)
    strap = plate + union([box_between(x - PIP / 2, x + PIP / 2, Y_BACK + 0.01, Y_BACK - PIP_H, z - PIP / 2, z + PIP / 2)
                           for x in PIP_X])
    for x in (STUD_X, HOOP_X):
        strap -= cyl_y(x, z, M3_CLEAR / 2, Y_BACK - 1, Y_BACK + STRAP_T + 1)
    return strap if side > 0 else mirror(strap, about=Plane.YZ)


# ============================================================================
# PART: CARD
# ============================================================================
def vents():
    """Middles of the square holes in front of the fan: five by five less the corners."""
    return [(FAN_X + i * VENT_PITCH, FAN_Z + j * VENT_PITCH) for i in range(-2, 3) for j in range(-2, 3)
            if abs(i) + abs(j) < 4]


def make_card():
    """The card holds the fan in front of the Pi's processor.  It stands on the pegboard
    above the Pi and reaches down over it.  The fan drops in from above, between a front
    wall with holes in it and three lips behind.  Printed front down."""
    x0, x1 = FAN_X - FAN_HW, FAN_X + FAN_HW             # the fan's pocket, side to side
    zb = FAN_Z - FAN_HW                                 # its floor
    outline = (Pos((x0 - CARD_WALL + ARM_X[1]) / 2, (CARD_Z0 + CARD_Z1) / 2)
               * RectangleRounded(ARM_X[1] - x0 + CARD_WALL, CARD_Z1 - CARD_Z0, 1.5))
    outline += Pos((ARM_X[0] + ARM_X[1]) / 2, (CARD_Z0 + FOOT_Z[1]) / 2) * RectangleRounded(ARM_W, FOOT_Z[1] - CARD_Z0, 1.5)
    outline += (Pos((FOOT_X[0] + FOOT_X[1]) / 2, (FOOT_Z[0] + FOOT_Z[1]) / 2)
                * RectangleRounded(FOOT_X[1] - FOOT_X[0], FOOT_Z[1] - FOOT_Z[0], 1.5))
    card = face_solid(outline, CARD_D, CARD_FRONT)
    card -= face_box(x0, x1, zb, CARD_Z1 + 1, CARD_D - 1, WALL_D)                      # the fan's place, open above and behind

    add = []
    # a lip up each side and one along the floor: square at the back, then sloped at
    # 45 deg toward the fan, so they print.  D is measured out of the pegboard's face
    for xa, s in ((x0, 1), (x1, -1)):
        pts = [(xa, CARD_D), (xa + s * LIP, CARD_D), (xa + s * LIP, CARD_D + LIP_FLAT), (xa, POCKET_D)]
        add.append(xy_prism([(x, Y_FACE - d) for x, d in pts], zb, CARD_Z1))
    add.append(yz_prism([(Y_FACE - CARD_D, zb), (Y_FACE - CARD_D, zb + LIP), (Y_FACE - CARD_D - LIP_FLAT, zb + LIP),
                         (Y_FACE - POCKET_D, zb)], x0, x1))
    # a ridge on each side pinches the fan.  Each is sloped at the top, to let it in
    for xa, s in ((x0, 1), (x1, -1)):
        g = FAN_GRIP
        add.append(face_solid(poly([(xa - s * 0.01, zb + 3.0 - g), (xa + s * g, zb + 3.0), (xa + s * g, zb + 20.0),
                                    (xa - s * 0.01, zb + 23.0)]), POCKET_D + 0.4, WALL_D + 0.01))
    # the foot: from the card back to the pegboard
    add.append(face_solid(Pos((FOOT_X[0] + FOOT_X[1]) / 2, (FOOT_Z[0] + FOOT_Z[1]) / 2)
                          * RectangleRounded(FOOT_X[1] - FOOT_X[0], FOOT_Z[1] - FOOT_Z[0], 1.5), 0, CARD_D + 0.01))
    card += union(add)

    card -= face_solid(union([Pos(x, z) * Rectangle(VENT, VENT) for x, z in vents()]), WALL_D - 1, CARD_FRONT + 1)
    for x, z in CARD_SCREWS:
        card -= face_cyl(x, z, M3_PILOT / 2, -0.01, THREAD)
    return card


# ============================================================================
# PARTS: POD AND BACKER
# ============================================================================
def heart_dots():
    """(x, z) of every hole of the heart, on the pod's front wall."""
    rows, cols = len(HEART), len(HEART[0])
    return [(POD_CX + (c - (cols - 1) / 2) * DOT_PITCH, FLOOR + HEART_Z + ((rows - 1) / 2 - r) * DOT_PITCH)
            for r, row in enumerate(HEART) for c, ch in enumerate(row) if ch == "X"]


def make_pod():
    """A box on the tray with the power button in its top, pressed straight down, and a
    heart of small holes in its front that the orange backer shows through.  Printed
    top down, so the walls stand on the top and nothing bridges."""
    (x0, x1), (y0, y1), (z0, z1), w = POD_X, POD_Y, POD_Z, POD_WALL
    pod = Pos(POD_CX, POD_CY, z0) * extrude(RectangleRounded(x1 - x0, y1 - y0, 2.0), POD_H)
    pod = chamfer(pod.edges().group_by(Axis.Z)[-1], 0.8)
    pod -= box_between(x0 + w, x1 - w, y0 + w, y1 - w, z0 - 1, z1 - POD_TOP)

    add = []
    for x, y in POD_SCREWS:                              # a post in each back corner for the tray's screws
        h = POD_BOSS / 2
        add.append(box_between(x - h - 0.01, x + h, y - h, y + h + 0.01, z0, z1 - POD_TOP + 0.01) if x < POD_CX else
                   box_between(x - h, x + h + 0.01, y - h, y + h + 0.01, z0, z1 - POD_TOP + 0.01))
    yr = y0 + w + BACKER_T + 0.2                         # two ribs: the backer slides in between them and the front wall
    for xa, s in ((x0 + w, 1), (x1 - w, -1)):
        add.append(box_between(xa - s * 0.01, xa + s * RIB[0], yr, yr + RIB[1], z0, z1 - POD_TOP + 0.01))
    pod += union(add)

    for x, y in POD_SCREWS:
        pod -= cyl_z(x, y, M3_PILOT / 2, z0 - 0.01, z0 + THREAD)
    pod -= union([box_between(x - DOT / 2, x + DOT / 2, y0 - 1, y0 + w + 1, z - DOT / 2, z + DOT / 2) for x, z in heart_dots()])
    pod -= box_between(POD_CX - WIRE_NOTCH[0] / 2, POD_CX + WIRE_NOTCH[0] / 2, y1 - w - 1, y1 + 1, z0 - 1, z0 + WIRE_NOTCH[1])
    if SWITCH_HOLE_D > 0:
        pod -= cyl_z(POD_CX, POD_CY, SWITCH_HOLE_D / 2, z1 - POD_TOP - 1, z1 + 1)
    return pod


def make_backer():
    """The orange sheet behind the heart.  It slides up inside the pod's front wall
    before the pod goes on the tray, and the tray's floor keeps it there."""
    (x0, x1), y0, (z0, z1), w = POD_X, POD_Y[0], POD_Z, POD_WALL
    return box_between(x0 + w + 0.15, x1 - w - 0.15, y0 + w + 0.05, y0 + w + 0.05 + BACKER_T, z0 + 0.2, z1 - POD_TOP - 0.3)


# ============================================================================
# REFERENCE MODELS (fit checking and the preview only - not printed)
# ============================================================================
def make_pi(pi=PI_BOARDS[4]):
    def blk(x0, x1, y0, y1, z0, z1):          # box given in Pi board coordinates
        (cx0, cz0), (cx1, cz1) = pi_xz(x0, y0), pi_xz(x1, y1)
        return face_box(cx0, cx1, cz0, cz1, PI_D + z0, PI_D + z1)
    cx, cz = pi_xz(PI_L / 2, PI_W / 2)
    parts = [face_solid(Pos(cx, cz) * RectangleRounded(PI_L, PI_W, 3.0), PI_LIFT, PI_D)]   # PCB
    for yp in pi["usb"]:                                             # USB-A stacks
        parts.append(blk(PI_L - 14.4, PI_L + 3.0, yp - 6.6, yp + 6.6, 0, 16.0))
    eth, usbc, av = pi["eth"], pi["usbc"], pi["av"]
    parts.append(blk(PI_L - 18.2, PI_L + 3.0, eth - 8.0, eth + 8.0, 0, 13.5))   # Ethernet
    parts.append(blk(usbc - 4.5, usbc + 4.5, -1.6, 6.0, 0, 3.2))    # USB-C
    for xp in pi["hdmi"]:
        parts.append(blk(xp - 3.3, xp + 3.3, -1.6, 6.0, 0, pi["hdmi_h"]))   # micro-HDMI
    if av is not None:
        parts.append(blk(av - 3.0, av + 3.0, 0.0, 12.0, 0, 6.0))    # AV jack body
        jx, jz = pi_xz(av, 0)
        parts.append(Pos(jx, Y_FACE - PI_D - 3.0, jz - 2.7) * Cylinder(3.0, 2.7, align=(C, C, MIN)))   # ... and its barrel
    parts.append(blk(7.2, 57.8, 50.0, 55.0, 0, 8.5))                # GPIO header
    if av is not None:                                               # a Pi 4's display and camera connectors
        parts.append(blk(2.0, 5.0, 17.0, 39.0, 0, 5.5))
        parts.append(blk(43.5, 46.5, 0.5, 22.5, 0, 5.5))
    else:                                                            # a Pi 5's two camera sockets
        for xp in (48.7, 54.9):
            parts.append(blk(xp - 1.6, xp + 1.6, 0.7, 16.2, 0, 4.1))
        parts.append(blk(0.4, 3.0, 16.1, 20.8, 0, 4.1))             # and its power button, on the
        parts.append(blk(-0.45, 0.4, 17.4, 19.5, 0.6, 2.7))         # microSD end (measured off the drawing)
    sd_y, sd_out = pi["sd"]
    parts.append(blk(-sd_out, 12.0, sd_y - 6.0, sd_y + 6.0, -PI_T - 2.0, -PI_T))   # microSD + card
    return union(parts)


def make_fan(thick=FAN_T):
    """30 mm fan in the card, against its front wall (frame and hub only)."""
    frame = Pos(FAN_X, FAN_Z) * (RectangleRounded(FAN_SIZE, FAN_SIZE, 2.5) - Circle(FAN_SIZE / 2 - 1.0))
    return face_solid(frame, WALL_D - thick, WALL_D) + face_cyl(FAN_X, FAN_Z, 8.0, WALL_D - thick + 0.5, WALL_D - 0.5)


def make_switch():
    """Generic 12 mm momentary push button in the pod's top: 15 mm rim, M12 body, 14 mm
    hex nut, about 27 mm deep under the rim incl. terminals."""
    z1 = POD_Z[1]
    parts = [cyl_z(POD_CX, POD_CY, 7.5, z1, z1 + 2.0), cyl_z(POD_CX, POD_CY, 4.5, z1 + 2.0, z1 + 2.6),
             cyl_z(POD_CX, POD_CY, 5.9, z1 - 21.0, z1), cyl_z(POD_CX, POD_CY, 8.1, z1 - POD_TOP - 3.0, z1 - POD_TOP),
             cyl_z(POD_CX, POD_CY, 4.0, z1 - 27.0, z1 - 21.0)]
    return union(parts)


def make_hardware():
    """Feet and screw heads (preview and fit checking only)."""
    feet = [cyl_z(fx, fy, 6.0, -2.7, FOOT_RECESS) for fx, fy in FEET]
    heads = [face_cyl(x, z, 2.3, PI_D, PI_D + 1.8) for x, z in pi_posts()]                    # Pi -> posts
    back = lambda x, z, y: cyl_y(x, z, 2.8, y, y + 2.2)                                      # a pan head seen from behind
    for side, z in STRAPS.values():                                                          # straps
        heads += [back(side * STUD_X, z, Y_BACK + STRAP_T), back(side * HOOP_X, z, Y_BACK + STRAP_T)]
    heads += [back(x, z, Y_BACK) for x, z in CARD_SCREWS]                                    # card, through the pegboard
    for s in (-1, 1):
        heads.append(back(s * HOOP_X, TAB_SCREW[1], Y_BACK + TAB_T))                         # back tabs
        heads.append(back(s * HOOP_X, TAB_SCREW[-1], Y_FRONT + TAB_T))                       # front tabs
        heads.append(back(s * STRUT_X, HOOP_TOP, Y_FRONT + BORE_GRIP))                       # down the struts
    heads += [cyl_z(x, y, 2.8, -2.2, 0) for x, y in POD_SCREWS]                              # tray -> pod
    return union(feet), union(heads)


# ============================================================================
# BUILD + EXPORT
# ============================================================================
def build():
    """The printed parts, in place."""
    parts = {"hoop_front": make_hoop_front(), "hoop_back": make_hoop_back(), "tray": make_tray(), "board": make_board()}
    for name, (side, z) in STRAPS.items():
        parts[name] = make_strap(side, z)
    parts["card"], parts["pod"], parts["backer"] = make_card(), make_pod(), make_backer()
    return parts


def to_print_orientation(parts):
    """Lay each part on the bed the way it should be printed.  The four straps are one
    part printed four times."""
    back_down, front_down = Rot(-90, 0, 0), Rot(90, 0, 0)
    turned = {
        "hoop_front": back_down * parts["hoop_front"],      # on the flat along its back
        "hoop_back": back_down * parts["hoop_back"],        # the same, struts up
        "tray": parts["tray"],                              # as it stands
        "board": back_down * parts["board"],                # face up
        "strap": back_down * parts["strap_1"],              # pips up
        "card": front_down * parts["card"],                 # front down
        "pod": Rot(180, 0, 0) * parts["pod"],               # top down
        "backer": front_down * parts["backer"],             # flat
    }
    out = {}
    for name, shape in turned.items():
        bb = shape.bounding_box()
        out[name] = Pos(-(bb.min.X + bb.max.X) / 2, -(bb.min.Y + bb.max.Y) / 2, -bb.min.Z) * shape
    return out


CREAM, ORANGE, CHARCOAL = (0.91, 0.87, 0.78), (0.93, 0.42, 0.13), (0.16, 0.16, 0.18)
COLORS = {"hoop": CREAM, "tray": CREAM, "board": CREAM, "strap": ORANGE, "backer": ORANGE, "card": CHARCOAL, "pod": CHARCOAL}


def color_of(name):
    return COLORS[name.split("_")[0]]


BED = 256.0              # Bambu Lab P2S build plate


def rows_layout(sizes, items, gap=8.0, max_w=240.0):
    """Lay the parts out in rows, centred on the bed: [(label, part, x, y, turn)] of
    centres.  `sizes` is name -> (x size, y size)."""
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
            placed.append((label, name, x + sx / 2, y - row_d / 2, 0))
            x += sx + gap
        y -= row_d + gap
    return placed


def hoops_layout(sizes, items=None):
    """The two hoops on one plate: one the right way up and one turned round, a leg of
    each in the other's opening."""
    w, h = sizes["hoop_front"]
    step, drop = w / 2, TUBE_D + 5.0                     # the second hoop: this far along, this far down
    x0, y0 = BED / 2 - (w + step) / 2 + w / 2, BED / 2 + drop / 2
    return [("hoop_back", "hoop_back", x0, y0, 0), ("hoop_front", "hoop_front", x0 + step, y0 - drop, 180)]


# what goes on each plate: (how it is laid out, [(part, copies)]).  One plate per filament
# colour, two for the cream.
PLATES = {
    "plate_1_cream": (hoops_layout, [("hoop_back", 1), ("hoop_front", 1)]),
    "plate_2_cream": (rows_layout, [("tray", 1), ("board", 1)]),
    "plate_3_orange": (rows_layout, [("strap", 4), ("backer", 1)]),
    "plate_4_charcoal": (rows_layout, [("card", 1), ("pod", 1)]),
}


def write_plate(path, printable, layout, items):
    """One 3MF holding the parts of one plate, laid out and in print orientation."""
    sizes = {name: (shape.bounding_box().size.X, shape.bounding_box().size.Y) for name, shape in printable.items()}
    mesher = Mesher()
    for label, name, x, y, turn in layout(sizes, items):
        placed = Pos(x, y, 0) * Rot(0, 0, turn) * printable[name]
        placed.label = label
        placed.color = Color(*color_of(name))
        mesher.add_shape(placed, linear_deflection=0.01, angular_deflection=0.1, part_number=label)
    mesher.write(str(path))


def reference_parts(model=4):
    refs = [(f"ref_raspberry_pi_{model}", make_pi(PI_BOARDS[model]), (0.1, 0.5, 0.2)),
            ("ref_fan", make_fan(), (0.2, 0.2, 0.22))]
    if SWITCH_HOLE_D > 0:
        refs.append(("ref_power_button", make_switch(), (0.75, 0.75, 0.78)))
    return refs


def main():
    out = Path(__file__).resolve().parent
    for sub in ("stl", "step", "3mf"):
        (out / sub).mkdir(exist_ok=True)

    parts = build()
    printable = to_print_orientation(parts)
    for name, shape in printable.items():
        export_stl(shape, str(out / "stl" / f"{name}.stl"), tolerance=0.01, angular_tolerance=0.1)
        bb = shape.bounding_box()
        print(f"{name:10s} {bb.size.X:6.1f} x {bb.size.Y:6.1f} x {bb.size.Z:5.1f} mm  "
              f"zmin={bb.min.Z:+.3f}  vol={shape.volume / 1000:6.2f} cm3  valid={shape.is_valid}")

    for plate, (layout, items) in PLATES.items():
        write_plate(out / "3mf" / f"{plate}.3mf", printable, layout, items)

    # assembled STEP (for Fusion / FreeCAD / Onshape) + reference parts, once for each
    # board: the printed parts are the same in both, the reference board is not
    for model in PI_BOARDS:
        kids = []
        for name, shape in parts.items():
            shape.label = name
            shape.color = Color(*color_of(name))
            kids.append(shape)
        for name, shape, col in reference_parts(model):
            shape.label = name
            shape.color = Color(*col)
            kids.append(shape)
        export_step(Compound(children=kids, label=f"loop_pi{model}"), str(out / "step" / f"loop_assembly_pi{model}.step"))
    print("written to", out)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--assembled":
        # assembled-position STLs for rendering: uv run loop_case.py --assembled DIR [--board 4|5]
        dst = Path(sys.argv[2])
        model = int(sys.argv[sys.argv.index("--board") + 1]) if "--board" in sys.argv else 4
        if model not in PI_BOARDS:
            sys.exit(f"no board {model}: choose from {list(PI_BOARDS)}")
        dst.mkdir(parents=True, exist_ok=True)
        shapes = build()
        for name, shape, _ in reference_parts(model):
            shapes[name] = shape
        shapes["ref_feet"], shapes["ref_screws"] = make_hardware()
        for name, shape in shapes.items():
            export_stl(shape, str(dst / f"{name}.stl"), tolerance=0.02, angular_tolerance=0.15)
        print("assembled STLs written to", dst)
    else:
        main()
