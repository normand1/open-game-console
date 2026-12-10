# /// script
# requires-python = ">=3.10"
# dependencies = ["build123d"]
# ///
"""
ARCADE WEDGE ZERO - Raspberry Pi Zero case (parametric CAD source).

For a Raspberry Pi Zero, Zero W, Zero 2 W or one with its header soldered on (WH): the
four boards are the same size, with the same holes and sockets.

Regenerate every output file with:

    uv run wedge_zero_case.py

Four printed parts (all print without supports):
    base         black  tray with the Pi's four posts, socket and microSD notches, 3 screw points
    shell        black  wedge body, open at the front, printed upside-down (top on the bed)
    bezel        red    the front ring, with rails on its back, printed face-down
    front_panel  teal   louvred panel behind the ring, printed face-down

No screw holds the front.  The panel slides up into the back of the bezel, and the
bezel slides 3 mm up the shell's front: its rails run into grooves in the shell's side
walls and top.  The base then stops both from sliding back down.

Coordinate frame of the assembled case (mm):
    X  left -> right as you look at the front      (case is centred, +/-40)
    Y  front (-25) -> back (+25)
    Z  up, 0 = underside of the base
"""
import sys
from math import cos, radians, sin, tan
from pathlib import Path

from build123d import *

C, MIN, MAX = Align.CENTER, Align.MIN, Align.MAX

# ============================================================================
# PARAMETERS
# ============================================================================

# ---- envelope (concept render: target 80 W x 50 D x 34 H) ------------------
W, D, H = 80.0, 50.0, 34.0
BASE_H = 7.0             # height of the straight-walled base band
R_FRONT, R_BACK = 2.0, 3.0   # vertical corner radii: smaller in front, where the bezel
                             # prints with that corner on the bed
WALL = 2.4               # side / back / top thickness
FLOOR = 2.0
A_FRONT = 15.0           # deg the front face leans back
A_SIDE = 20.0            # deg each side leans in (the back wall is upright: sockets)
TOP_CH = 1.5             # bevel around the top
BASE_CH = 0.8            # bevel around the underside
FIT = 0.25               # generic sliding clearance between printed parts

# ---- front: depths measured inward, square to the front face ---------------
BEZEL_D = 3.0            # thickness of the red bezel
RIM = 1.3                # the bezel in front of the panel: how far back the teal sits
PANEL_T = 1.6
RING_W = 4.6             # visible width of the red ring
POCKET_U = 3.8           # edge of the pocket in the bezel's back that the panel sits in
# The rails on the bezel's back, and the grooves they run in.  A rail hugs the inside of
# a side wall or the top, 0.2 mm off it; its last 1.2 mm turns out by LIP into a groove.
RAIL_GAP = 0.2
RAIL_N1 = 6.6            # how far back the rails reach
LIP = 0.6                # how far a rail's lip goes into the wall
LIP_N1 = 5.4             # where the lip is full; its ramp is worked out below, to print at 44 deg
KEEP = 1.2               # the rails also turn in by this, behind the panel's edge
KEEP_N = 0.15            # and that far behind the bezel's back, 0.2 mm behind the panel
V_RAIL0 = 11.5           # the side rails start this far up the slope: above the front tabs,
                         # with 3 mm to spare for the bezel going on low
GROOVE_D = LIP + 0.2
GROOVE_PLAY = 0.15       # how far the bezel can come forward before a lip meets its groove's edge
GROOVE_N1 = 6.9
V_GROOVE0 = 8.5
LOUVRE_V = [5.6, 10.2, 14.8]     # the three slots, up the slope
LOUVRE_W = 2.0
LOUVRE_END = 4.5         # from the end of a slot to the edge of the window: they follow its taper

# ---- Raspberry Pi Zero (official mechanical drawing) -----------------------
# Board coordinates, mm: x from the microSD end along the edge with the sockets,
# y from that edge.
PI_L, PI_W, PI_T = 65.0, 30.0, 1.5
PI_HOLES = [(3.5, 3.5), (61.5, 3.5), (3.5, 26.5), (61.5, 26.5)]   # 58 x 23
PI_HDMI, PI_USB, PI_PWR = 12.4, 41.4, 54.0   # socket centres along the edge
# The drawing shows these but gives no figure: measured off it.
PI_HDMI_OUT, PI_USB_OUT = 0.6, 1.3       # how far the sockets stand out past the edge
PI_SD_Y = 16.9                           # middle of the card
PI_SD_SOCKET = (1.6, 13.0)               # the card's socket, along x
PI_SOC = (27.3, 14.1)                    # middle of the processor (Zero 2 W)
# Not on the drawing at all: the usual figures.
PI_SD_OUT = 2.4          # a card in its socket stands out this far past the board's end
PI_SD_UP = 0.75          # middle of the card's thickness, above the board
PI_HDMI_H, PI_USB_H = 3.3, 3.0           # socket heights above the board
PI_HEADER_H = 8.5        # a soldered header's pins, above the board

POST_H = 4.0             # standoff height under the board: with the floor, 6 mm for a 6 mm screw
POST_D = 6.0
PI_SCREW_PILOT = 2.15    # M2.5 screws self-tap into the posts
PI_GAP = 0.3             # board edge -> inner wall, at the back and at the card's end
PORT_EDGE_INSET = WALL + PI_GAP   # board's socket edge -> back outer surface

# ---- sockets: a recessed bay in the back, a notch for each socket ----------
BAY_D = 1.2              # how deep the bay is sunk into the back wall
BAY_X = (2.4, 61.5)      # its ends, in board x
BAY_Z0 = 2.8             # its sill
BAY_ABOVE = 8.0          # its top, above the board
HDMI_HALF, USB_HALF = 6.4, 4.8           # half-widths of the notches
HDMI_ABOVE, USB_ABOVE = 4.1, 3.7         # their tops, above the board
PORT_BELOW = 0.6         # and their sills, below its top

# ---- microSD card: a window in the right side ------------------------------
# The card's end is level with the outside of the wall.  The window shows its last
# 2.4 mm with room above and below for a nail each side: the Zero holds a card by
# friction alone, so it has to be gripped to come out.  It crosses the seam, so the
# base's half is open at the top and the shell's at the bottom.
SD_W = 15.0              # width of the window (0 = none)
SD_BELOW, SD_ABOVE = 3.0, 4.5    # its sill and its top, from the top of the board
SD_R = 1.5               # radius of its top corners

# ---- fasteners: M2.5 throughout --------------------------------------------
M25_CLEAR = 2.9
M25_PILOT = 2.2          # M2.5 screws self-tap into printed plastic
M25_HEAD_D = 5.4         # counterbore for pan heads
CBORE = 1.4
SCREW_Z = 3.6
PAD_T = 0.65             # the back wall is this much thicker where its screw goes through:
                         # as thick there as the front wall, so one length of screw does both
TAB_T, TAB_W = 5.0, 5.0  # shell tabs the screws thread into
FRONT_TAB_X = (32.5, 37.35)      # the two front tabs, in the front corners
BACK_SCREW_X = -33.5     # 1 at the back, in the bay past the board's far end
FOOT_D, FOOT_RECESS = 8.4, 0.6       # stick-on 8 mm rubber feet
FOOT_X = 32.0
FOOT_Y = (-17.0, 13.0)   # front and back: the back pair is clear of the Pi's back posts, whose
                         # screw holes go 1 mm into the floor

# ---- vents -----------------------------------------------------------------
VENT_N, VENT_PITCH, VENT_W, VENT_L, VENT_Y = 9, 4.4, 2.0, 18.0, 6.0   # top
SIDE_VENT_Y = [-2.0, 4.0, 10.0, 16.0]
SIDE_VENT_Z, SIDE_VENT_L, SIDE_VENT_W = 21.0, 13.0, 2.4
FLOOR_VENT_N, FLOOR_VENT_PITCH, FLOOR_VENT_W, FLOOR_VENT_L = 5, 5.0, 2.4, 14.0

# ============================================================================
# DERIVED GEOMETRY
# ============================================================================
af, a_s = radians(A_FRONT), radians(A_SIDE)
SLOPE_L = (H - BASE_H) / cos(af)            # length of the front face
K = cos(af) * tan(a_s)                      # half-width lost per mm up the slope
SKEW = sin(af) * tan(a_s)                   # half-width gained per mm of depth, at one height up the slope
FRONT_WALL = BEZEL_D / cos(af)              # the base's front wall: the bezel stands on it
# A rail's lip: the ramp long enough that the top rail's, the steepest, prints at 44 deg
# with the bezel face-down.
LIP_RAMP = ((LIP + RAIL_GAP) / cos(af)) / (tan(radians(44.0)) - tan(af))
LIP_N0 = LIP_N1 - LIP_RAMP
# The grooves start a little in front of where the ramps pass the walls' inner faces.
GROOVE_N0 = LIP_N0 + LIP_RAMP * RAIL_GAP / (LIP + RAIL_GAP) - GROOVE_PLAY

# front-face plane: local x = X, local y = "v" up the slope, local z = outward
FP = Plane(origin=(0, -D / 2, BASE_H), x_dir=(1, 0, 0), z_dir=(0, -cos(af), sin(af)))
FPL = FP.location

PI_Z = FLOOR + POST_H            # underside of the board
PI_TOP = PI_Z + PI_T             # top of the board (socket heights are from here)
# Pi placement: sockets at the back, card at the right.  case = (PI_X0 - x, PI_Y0 - y)
# The top of the board is just above the base, where the side wall has begun to lean in:
# the board is that much further from it, to keep its gap.
PI_X0 = W / 2 - WALL - PI_GAP - max(0.0, PI_TOP - BASE_H) * tan(a_s)
PI_Y0 = D / 2 - PORT_EDGE_INSET
SD_Y = PI_Y0 - PI_SD_Y           # middle of the card, in case Y
SD_Z = PI_TOP + PI_SD_UP         # and in Z
TAB_Y0 = -D / 2 + FRONT_WALL + FIT   # front face of the two front tabs


def pi_xy(x, y):
    return (PI_X0 - x, PI_Y0 - y)


# ============================================================================
# HELPERS
# ============================================================================
def fp_prism(sketch, d0, d1):
    """Extrude a front-plane sketch from depth d0 to depth d1 (inward = +)."""
    return extrude(FP.offset(-d0) * sketch, amount=-(d1 - d0))


def slab(d0, d1):
    return fp_prism(Rectangle(600, 600), d0, d1)


def trap(inset, n, v0, v1=None):
    """The wedge's outline `inset` mm inside its sides and top, cut `n` mm behind the
    front face and square to it: a face, from v0 up the slope to the top (or to v1)."""
    if v1 is None:
        v1 = (H - inset - BASE_H + n * sin(af)) / cos(af)

    def half(v):
        return W / 2 - inset - K * v + SKEW * n
    sk = Polygon((-half(v0), v0), (half(v0), v0), (half(v1), v1), (-half(v1), v1), align=None)
    return FP.offset(-n) * sk


def taper(steps, v0, v1=None):
    """A solid through a run of (inset, depth) outlines, one after another."""
    return union([loft([trap(i0, n0, v0, v1), trap(i1, n1, v0, v1)])
                  for (i0, n0), (i1, n1) in zip(steps, steps[1:])])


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


def arch(hw, z0, z1, r):
    """A window on a wall: square at the bottom, round at the two top corners."""
    sk = Polygon((-hw, z0), (hw, z0), (hw, z1), (-hw, z1), align=None)
    return fillet(sk.vertices().sort_by(Axis.Y)[-2:], r)


def footprint():
    """The base's outline: small corners in front, larger ones behind."""
    sk = Rectangle(W, D)
    sk = fillet(sk.vertices().group_by(Axis.Y)[0], R_FRONT)
    return fillet(sk.vertices().group_by(Axis.Y)[-1], R_BACK)


# the three screws: (wall, position along it)
SCREWS = [("front", -(FRONT_TAB_X[0] + FRONT_TAB_X[1]) / 2), ("front", (FRONT_TAB_X[0] + FRONT_TAB_X[1]) / 2),
          ("back", BACK_SCREW_X)]


def screw_cyl(wall, pos, r, u0, u1):
    """Cylinder along a case screw, from depth u0 to u1 (measured in from the outside)."""
    if wall == "front":
        return cyl_y(pos, SCREW_Z, r, -D / 2 + u0, -D / 2 + u1)
    return cyl_y(pos, SCREW_Z, r, D / 2 - u1, D / 2 - u0)


# ============================================================================
# SHARED CUTTERS (applied to both base and shell: the seam splits each opening)
# ============================================================================
def port_cutters():
    """PORT BAY.  The back wall is sunk 1.2 mm around the three sockets, and each socket
    has a notch through what is left.  A plug's moulding goes into the bay, so its tip
    reaches as far as it does with no case: the mini-HDMI socket's face is 0.9 mm behind
    the bay's floor, the two micro-USB's 0.2 mm."""
    cuts = []
    x1, _ = pi_xy(BAY_X[0], 0)
    x0, _ = pi_xy(BAY_X[1], 0)
    cuts.append(box_between(x0, x1, D / 2 - BAY_D, D / 2 + 1.0, BAY_Z0, PI_TOP + BAY_ABOVE))
    yb0, yb1 = D / 2 - WALL - 1.0, D / 2 + 1.0
    for centre, half, above in ((PI_HDMI, HDMI_HALF, HDMI_ABOVE), (PI_USB, USB_HALF, USB_ABOVE),
                                (PI_PWR, USB_HALF, USB_ABOVE)):
        x, _ = pi_xy(centre, 0)
        cuts.append(box_between(x - half, x + half, yb0, yb1, PI_TOP - PORT_BELOW, PI_TOP + above))
    return cuts


def sd_cutter():
    """The microSD window through the right wall, which leans above the seam."""
    sk = Pos(SD_Y, 0) * arch(SD_W / 2, PI_TOP - SD_BELOW, PI_TOP + SD_ABOVE, SD_R)
    return extrude(Plane.YZ.offset(W / 2 - WALL - 3.0) * sk, amount=WALL + 4.0)


# ============================================================================
# PART: BASE
# ============================================================================
def make_base():
    base = extrude(footprint(), BASE_H)
    base = chamfer(base.edges().group_by(Axis.Z)[0], BASE_CH)

    xi, yi = W / 2 - WALL, D / 2 - WALL
    y_front = -D / 2 + FRONT_WALL
    cav = box_between(-xi, xi, y_front, yi, FLOOR, BASE_H + 5)
    cav = fillet(cav.edges().filter_by(Axis.Z), 0.6)
    base -= cav

    # the Pi's four posts
    for hx, hy in PI_HOLES:
        x, y = pi_xy(hx, hy)
        base += Pos(x, y, FLOOR - 0.01) * Cylinder(POST_D / 2, POST_H + 0.01, align=(C, C, MIN))
        base -= Pos(x, y, PI_Z - 5.0) * Cylinder(PI_SCREW_PILOT / 2, 5.1, align=(C, C, MIN))
    # thickened back wall where its screw goes
    base += box_between(BACK_SCREW_X - 3.5, BACK_SCREW_X + 3.5, yi + 0.01, yi - PAD_T, FLOOR - 0.01, BASE_H)

    for c in port_cutters():
        base -= c
    if SD_W > 0:
        base -= sd_cutter()

    # screws: clearance hole + recess for the pan head
    for wall, pos in SCREWS:
        through = FRONT_WALL if wall == "front" else WALL + PAD_T
        base -= screw_cyl(wall, pos, M25_CLEAR / 2, -1.0, through + 1.0)
        base -= screw_cyl(wall, pos, M25_HEAD_D / 2, -1.0, CBORE)

    # recesses for stick-on feet
    for fx in (-FOOT_X, FOOT_X):
        for fy in FOOT_Y:
            base -= Pos(fx, fy, -0.01) * Cylinder(FOOT_D / 2, FOOT_RECESS + 0.01, align=(C, C, MIN))

    # intake slots under the processor
    cx, cy = pi_xy(*PI_SOC)
    half = (FLOOR_VENT_N - 1) / 2
    for i in range(FLOOR_VENT_N):
        base -= Pos(cx + (i - half) * FLOOR_VENT_PITCH, cy, -1) * extrude(
            SlotOverall(FLOOR_VENT_L, FLOOR_VENT_W, rotation=90), FLOOR + 2)
    return base


# ============================================================================
# PART: SHELL
# ============================================================================
def wedge(inset, z0, z1, r_front, r_back):
    """Wedge body cut from true planes (clean STEP faces, robust chamfers)."""
    body = box_between(-W, W, -D, D / 2 - inset, z0, z1)
    body -= Pos(W / 2 - inset, 0, BASE_H) * Rot(0, -A_SIDE, 0) * Box(300, 600, 600, align=(MIN, C, C))
    body -= Pos(-W / 2 + inset, 0, BASE_H) * Rot(0, A_SIDE, 0) * Box(300, 600, 600, align=(MAX, C, C))
    body -= Pos(0, -D / 2 + inset, BASE_H) * Rot(-A_FRONT, 0, 0) * Box(600, 300, 600, align=(C, MAX, C))
    uprights = [e for e in body.edges() if abs(e.vertices()[0].Z - e.vertices()[-1].Z) > 1.0]
    front = [e for e in uprights if e.center().Y < 0]
    back = [e for e in uprights if e.center().Y >= 0]
    body = fillet(front, r_front)
    uprights = [e for e in body.edges() if abs(e.vertices()[0].Z - e.vertices()[-1].Z) > 1.0]
    back = [e for e in uprights if e.center().Y > D / 4 and e.geom_type == GeomType.LINE]
    return fillet(back, r_back)


def outer_wedge():
    f = wedge(0.0, BASE_H, H, R_FRONT, R_BACK)
    return chamfer(f.edges().group_by(Axis.Z)[-1], TOP_CH)


def inner_wedge():
    return wedge(WALL, BASE_H - 2, H - WALL, 0.6, 0.6)


def front_tab(s):
    """A tab that hangs down inside a front corner of the base and takes a front screw.
    It grows out of the side wall at 45 deg, so it prints with the shell upside-down."""
    x0, x1 = FRONT_TAB_X
    xw = W / 2 - 1.6                                     # buried in the side wall
    z_top = BASE_H + 6.5
    pts = [(x0, FLOOR + 0.4), (x1, FLOOR + 0.4), (x1, BASE_H), (xw, BASE_H),
           (xw - (z_top - BASE_H) * tan(a_s), z_top), (x0, z_top - (xw - (z_top - BASE_H) * tan(a_s) - x0))]
    prof = Polygon(*pts, align=None)
    tab = extrude(Plane.XZ.offset(-TAB_Y0) * prof, amount=-TAB_T)
    # the left one is the right one in a mirror: a mirrored outline is wound the other
    # way round, and would be extruded forwards, into the base's front wall
    return tab if s > 0 else mirror(tab, about=Plane.YZ)


def back_tab():
    """The tab that hangs down inside the back of the base and takes the back screw."""
    u0 = WALL + PAD_T + FIT              # face toward the base wall (u = distance in from outside)
    u1 = u0 + TAB_T
    ub = 1.0                             # buried in the shell's wall
    pts = [(u0, FLOOR + 0.4), (u1, FLOOR + 0.4), (u1, BASE_H + 3.0),
           (ub, BASE_H + 3.0 + (u1 - ub)), (ub, BASE_H), (u0, BASE_H)]
    prof = Polygon(*[(D / 2 - u, z) for u, z in pts], align=None)
    return extrude(Plane.YZ.offset(BACK_SCREW_X) * prof, amount=TAB_W / 2, both=True)


def make_shell(F):
    shell = F & slab(BEZEL_D, 400)
    shell -= inner_wedge()                               # open at the front: the bezel closes it

    # the grooves the bezel's rails run in: along both side walls and across the top
    shell -= taper([(WALL - GROOVE_D, GROOVE_N0), (WALL - GROOVE_D, GROOVE_N1)], V_GROOVE0)

    # the three tabs.  The front two also back the panel's lower corners.
    below = box_between(-W, W, -D, D, 0, BASE_H)
    for s in (-1, 1):
        shell += front_tab(s) & (F + below) & slab(BEZEL_D + 0.05, 400)
    shell += back_tab() & (F + below)
    for wall, pos in SCREWS:
        u = (FRONT_WALL if wall == "front" else WALL + PAD_T) + FIT
        shell -= screw_cyl(wall, pos, M25_PILOT / 2, u - 1.0, u + TAB_T + 1.0)

    for c in port_cutters():
        shell -= c
    if SD_W > 0:
        shell -= sd_cutter()

    # top vents
    half = (VENT_N - 1) / 2
    for i in range(VENT_N):
        shell -= Pos((i - half) * VENT_PITCH, VENT_Y, H - WALL - 1) * extrude(
            SlotOverall(VENT_L, VENT_W, rotation=90), WALL + 2)
    # slanted side vents (both sides)
    for y in SIDE_VENT_Y:
        sk = Pos(y, SIDE_VENT_Z) * SlotOverall(SIDE_VENT_L, SIDE_VENT_W, rotation=60)
        shell -= extrude(Plane.YZ * sk, amount=W, both=True)
    return shell


# ============================================================================
# PART: BEZEL
# ============================================================================
def make_bezel(F):
    bez = F & slab(0, BEZEL_D)
    bez -= taper([(RING_W, -1.0), (RING_W, RIM + 0.01)], -5.0)              # the window
    bez -= taper([(POCKET_U, RIM), (POCKET_U, BEZEL_D + 0.01)], -5.0)       # the panel's pocket
    # the rails: out into the grooves at their far end, in behind the panel's edge
    n0, n1 = LIP_N0, LIP_N1
    outside = taper([(WALL + RAIL_GAP, BEZEL_D - 0.01), (WALL + RAIL_GAP, n0), (WALL - LIP, n1),
                     (WALL - LIP, RAIL_N1)], V_RAIL0)
    k0, kn = POCKET_U + FIT, BEZEL_D + KEEP_N
    inside = taper([(POCKET_U, BEZEL_D - 0.02), (POCKET_U, kn - 0.01), (k0, kn),
                    (k0 + KEEP, kn + KEEP), (k0 + KEEP, RAIL_N1 + 0.01)], V_RAIL0 - 1.0)
    return bez + (outside - inside)


# ============================================================================
# PART: FRONT PANEL
# ============================================================================
def make_panel():
    """A flat plate with three slots.  It slides up into the pocket in the bezel's back,
    behind the rails, and stands on the base's front wall."""
    d0 = RIM + 0.05
    pan = taper([(POCKET_U + FIT, d0), (POCKET_U + FIT, d0 + PANEL_T)], -3.0)
    # its foot is level, not square to its face: it stands on the base's flat top
    pan &= box_between(-W, W, -D, D, BASE_H + 0.1, H)
    for v in LOUVRE_V:
        length = 2 * (W / 2 - RING_W - K * v - LOUVRE_END)
        pan -= fp_prism(Pos(0, v) * SlotOverall(length, LOUVRE_W), d0 - 1.0, d0 + PANEL_T + 1.0)
    return pan


# ============================================================================
# REFERENCE MODELS (fit checking and the preview only - not printed)
# ============================================================================
def pi_block(x0, x1, y0, y1, z0, z1):
    """A box given in board coordinates, heights from the top of the board."""
    (cx0, cy0), (cx1, cy1) = pi_xy(x0, y0), pi_xy(x1, y1)
    return box_between(cx0, cx1, cy0, cy1, PI_TOP + z0, PI_TOP + z1)


def make_pi():
    cx, cy = pi_xy(PI_L / 2, PI_W / 2)
    pcb = Pos(cx, cy, PI_Z) * extrude(RectangleRounded(PI_L, PI_W, 3.0), PI_T)
    for hx, hy in PI_HOLES:
        x, y = pi_xy(hx, hy)
        pcb -= Pos(x, y, PI_Z - 1) * Cylinder(2.75 / 2, PI_T + 2, align=(C, C, MIN))
    parts = [pcb]
    parts.append(pi_block(PI_HDMI - 5.6, PI_HDMI + 5.6, -PI_HDMI_OUT, 7.0, 0, PI_HDMI_H))   # mini-HDMI
    for xp in (PI_USB, PI_PWR):                                      # 2x micro-USB
        parts.append(pi_block(xp - 3.9, xp + 3.9, -PI_USB_OUT, 4.6, 0, PI_USB_H))
    parts.append(pi_block(PI_SD_SOCKET[0], PI_SD_SOCKET[1], PI_SD_Y - 6.0, PI_SD_Y + 6.0, 0, 1.5))   # card socket
    parts.append(pi_block(61.5, 64.8, 6.9, 23.2, 0, 1.3))            # camera socket
    parts.append(pi_block(PI_SOC[0] - 7.5, PI_SOC[0] + 7.5, PI_SOC[1] - 7.5, PI_SOC[1] + 7.5, 0, 1.2))   # processor
    return union(parts)


def make_card():
    """A microSD card in its socket: 11 x 15 mm, its end past the board's end."""
    return pi_block(-PI_SD_OUT, 15.0 - PI_SD_OUT, PI_SD_Y - 5.5, PI_SD_Y + 5.5, PI_SD_UP - 0.5, PI_SD_UP + 0.5)


def make_header():
    """A soldered 40-pin header: its pins above the board and its tails below."""
    return pi_block(7.1, 57.9, 24.0, 29.0, 0, PI_HEADER_H) + pi_block(7.1, 57.9, 24.0, 29.0, -PI_T - 2.0, -PI_T)


def make_hardware():
    """Feet and the heads of the three case screws (preview only)."""
    feet = [Pos(fx, fy, -2.0) * Cylinder(4.0, 2.0 + FOOT_RECESS, align=(C, C, MIN))
            for fx in (-FOOT_X, FOOT_X) for fy in FOOT_Y]
    heads = [screw_cyl(wall, pos, 2.25, CBORE - 1.6, CBORE) for wall, pos in SCREWS]
    return union(feet), union(heads)


# ============================================================================
# BUILD + EXPORT
# ============================================================================
def build():
    """Every part of the case, where it sits in the assembled case."""
    F = outer_wedge()
    return {"base": make_base(), "shell": make_shell(F), "bezel": make_bezel(F),
            "front_panel": make_panel()}


def to_print_orientation(parts):
    """Lay each part on the bed the way it should be printed."""
    inv = FPL.inverse()
    turned = {
        "base": parts["base"],                                          # floor down
        "shell": Rot(180, 0, 0) * parts["shell"],                       # top down
        "bezel": Rot(180, 0, 0) * (inv * parts["bezel"]),               # face down, rails up
        "front_panel": Rot(180, 0, 0) * (inv * parts["front_panel"]),   # face down
    }
    out = {}
    for name, shape in turned.items():
        bb = shape.bounding_box()
        out[name] = Pos(-(bb.min.X + bb.max.X) / 2, -(bb.min.Y + bb.max.Y) / 2, -bb.min.Z) * shape
    return out


COLORS = {"base": (0.09, 0.09, 0.10), "shell": (0.09, 0.09, 0.10),
          "bezel": (0.86, 0.29, 0.26), "front_panel": (0.05, 0.62, 0.57)}

# what goes on each plate: (part, copies).  One plate per filament colour.
PLATES = {
    "plate_1_black": [("base", 1), ("shell", 1)],
    "plate_2_red": [("bezel", 1)],
    "plate_3_teal": [("front_panel", 1)],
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


def reference_parts():
    return [("ref_raspberry_pi_zero", make_pi(), (0.1, 0.5, 0.2)),
            ("ref_microsd_card", make_card(), (0.15, 0.15, 0.17))]


def main():
    out = Path(__file__).resolve().parent
    for sub in ("stl", "step", "3mf"):
        (out / sub).mkdir(exist_ok=True)

    parts = build()
    printable = to_print_orientation(parts)
    for name, shape in printable.items():
        export_stl(shape, str(out / "stl" / f"{name}.stl"), tolerance=0.01, angular_tolerance=0.1)
        bb = shape.bounding_box()
        print(f"{name:14s} {bb.size.X:6.1f} x {bb.size.Y:6.1f} x {bb.size.Z:5.1f} mm  "
              f"zmin={bb.min.Z:+.3f}  vol={shape.volume / 1000:6.2f} cm3  valid={shape.is_valid}")
    for plate, items in PLATES.items():
        write_plate(out / "3mf" / f"{plate}.3mf", printable, items)

    # assembled STEP (for Fusion / FreeCAD / Onshape) + reference parts
    kids = []
    for name, shape in parts.items():
        shape.label = name
        shape.color = Color(*COLORS[name])
        kids.append(shape)
    for name, shape, col in reference_parts():
        shape.label = name
        shape.color = Color(*col)
        kids.append(shape)
    export_step(Compound(children=kids, label="wedge_zero"), str(out / "step" / "wedge_zero_assembly.step"))
    print("written to", out)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--assembled":
        # assembled-position STLs for rendering and the website:
        #     uv run wedge_zero_case.py --assembled DIR
        dst = Path(sys.argv[2])
        dst.mkdir(parents=True, exist_ok=True)
        shapes = build()
        for name, shape, _ in reference_parts():
            shapes[name] = shape
        shapes["ref_gpio_header"] = make_header()
        shapes["ref_feet"], shapes["ref_screws"] = make_hardware()
        for name, shape in shapes.items():
            export_stl(shape, str(dst / f"{name}.stl"), tolerance=0.02, angular_tolerance=0.15)
        print("assembled STLs written to", dst)
    else:
        main()
