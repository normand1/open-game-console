# /// script
# requires-python = ">=3.10"
# dependencies = ["build123d"]
# ///
"""
8-BIT CLASSIC ZERO - Raspberry Pi Zero case (parametric CAD source).

For a Raspberry Pi Zero, Zero W, Zero 2 W or one with its header soldered on (WH): the
four boards are the same size, with the same holes and sockets.

Regenerate every output file with:

    uv run classic_zero_case.py

Printed parts (all print without supports):
    base         black  tray with the Pi's four posts, 3 screw points, feet recesses
    stripe       red    thin ring between the base and the shell
    shell        grey   everything above the stripe, printed upside-down (top on the bed)
    front_panel  black  ribbed panel, slides up behind the front window, printed face-down

The board stands on tall posts, above the stripe.  That puts its three sockets and its
microSD card in the shell's walls, so the red ring is never cut: every opening is a
notch up from the shell's lower edge.

Coordinate frame of the assembled case (mm):
    X  left -> right as you look at the front      (case is centred, +/-39)
    Y  front (-22) -> back (+22)
    Z  up, 0 = underside of the base
"""
import sys
from pathlib import Path

from build123d import *

C, MIN, MAX = Align.CENTER, Align.MIN, Align.MAX

# ============================================================================
# PARAMETERS
# ============================================================================

# ---- envelope (concept render: target 78 W x 44 D x 26 H) ------------------
W, D, H = 78.0, 44.0, 26.0
R = 5.0                  # vertical corner radius
WALL = 2.4
FLOOR = 2.0
TOP_T = 2.4
H_BASE = 7.0             # top of the black base
STRIPE_H = 1.5           # the red ring
H_SEAM = H_BASE + STRIPE_H   # underside of the shell
TOP_CH = 2.0             # bevel around the top
BASE_CH = 1.0            # bevel around the underside
SEAM_CH = 0.4            # the bevels that make a fine groove each side of the stripe
FIT = 0.25               # generic sliding clearance between printed parts
# lip on the base, the inner part of its wall: the stripe and the shell drop over it
LAP_T, LAP_H, LAP_GAP = 1.0, 2.0, 0.2
STRIPE_W = WALL - LAP_T - LAP_GAP   # the ring's width, and the shell's wall over the lip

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

POST_D = 6.0
PI_SCREW_PILOT = 2.15    # M2.5 screws self-tap into the posts
PI_GAP = 0.3             # board edge -> inner wall, at the back and at the card's end
PORT_EDGE_INSET = WALL + PI_GAP   # board's socket edge -> back outer surface
PI_Z = 10.4              # underside of the board: 5 mm from the stripe to the middle of
                         # the sockets, for a plug's moulding (see PORT BAY)

# ---- sockets: a recessed bay in the back, a notch for each socket ----------
BAY_D = 1.2              # how deep the bay is sunk into the back wall
BAY_X = (2.4, 61.5)      # its ends, in board x
BAY_ABOVE = 7.1          # its top, above the board
HDMI_HALF, USB_HALF = 6.4, 4.8           # half-widths of the notches
HDMI_ABOVE, USB_ABOVE = 4.1, 3.7         # their tops, above the board

# ---- microSD card: a window in the right side ------------------------------
# The card's end is level with the outside of the wall.  The window shows its last
# 2.4 mm with room above and below for a nail each side: the Zero holds a card by
# friction alone, so it has to be gripped to come out.
SD_W = 15.0              # width of the window (0 = none)
SD_ABOVE = 4.5           # its top, above the board; its sill is the stripe
SD_R = 1.5               # radius of its top corners
SD_CH = 0.8              # bevel around its outside

# ---- front window + panel --------------------------------------------------
WIN_HW = 33.0            # half-width of the window
WIN_TOP = 22.0
WIN_R = 2.5              # radius of its top corners
WIN_CH = 0.8             # bevel around its outside
PANEL_T = 2.0
PANEL_HW = 35.2
PANEL_EDGE_CH = 1.4      # bevel down its two front upright edges: the shell is round inside its corners
PANEL_Z1 = 23.2
PANEL_TOP_CH = 0.6       # clears the bevel inside the shell's top front edge
GROOVE_W, GROOVE_D, GROOVE_L = 1.2, 0.6, 58.0
GROOVE_Z = [13.25, 16.25, 19.25]
REST_HW = 2.0            # a rib from the top that backs the middle of the panel

# ---- fasteners: M2.5 throughout --------------------------------------------
M25_CLEAR = 2.9
M25_PILOT = 2.2          # M2.5 screws self-tap into printed plastic
M25_HEAD_D = 5.4         # counterbore for pan heads
CBORE = 2.6              # deep enough that a 6 mm screw has 3.7 mm of thread in its tab
SCREW_Z = 3.6
PAD_T = 2.25             # the base wall is this much thicker where a screw goes through
TAB_T, TAB_W = 5.0, 5.0  # shell tabs the screws thread into
FRONT_SCREW_X = 32.5     # 2 in front, as on the concept
BLOCK_X0 = 28.5          # inner edge of the two front blocks (screw tab + panel rail)
BACK_SCREW_X = -33.4     # 1 at the back, in the bay past the board's far end
FOOT_D, FOOT_RECESS = 8.4, 0.6       # stick-on 8 mm rubber feet
FOOT_XY = (31.0, 14.0)

# ---- vents -----------------------------------------------------------------
VENT_N, VENT_PITCH, VENT_W, VENT_L = 7, 4.4, 2.0, 16.0   # top
VENT_Y = 4.0
FLOOR_VENT_N, FLOOR_VENT_PITCH, FLOOR_VENT_W, FLOOR_VENT_L = 5, 5.0, 2.4, 14.0

# ============================================================================
# DERIVED GEOMETRY
# ============================================================================
PI_TOP = PI_Z + PI_T                 # top of the board (socket heights are from here)
LIP_TOP = H_SEAM + LAP_H             # top of the base's lip
SHELL_Z0 = LIP_TOP + LAP_GAP         # where the shell's inside features start
Y_IN = -D / 2 + WALL                 # inner face of the front wall
PANEL_Y0 = Y_IN + FIT                # front face of the panel
BLOCK_Y0 = Y_IN + PANEL_T + 2 * FIT  # front face of the two front blocks
PANEL_Z0 = H_BASE + 0.1              # the panel stands on the base's two front pads
SD_TOP = PI_TOP + SD_ABOVE

# Pi placement: sockets at the back, card at the right.  case = (PI_X0 - x, PI_Y0 - y)
PI_X0 = W / 2 - WALL - PI_GAP
PI_Y0 = D / 2 - PORT_EDGE_INSET
SD_Y = PI_Y0 - PI_SD_Y               # middle of the card, in case Y
SD_Z = PI_TOP + PI_SD_UP             # and in Z

# plane of the front wall's inner face: local x = X, local y = Z, local z = outward (-Y)
FP = Plane(origin=(0, Y_IN, 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0))
FPL = FP.location


def pi_xy(x, y):
    return (PI_X0 - x, PI_Y0 - y)


# ============================================================================
# HELPERS
# ============================================================================
def outline(inset=0.0):
    """Footprint of the case, `inset` mm inside the outer wall."""
    return RectangleRounded(W - 2 * inset, D - 2 * inset, R - inset)


def fp_prism(sketch, d0, d1):
    """Extrude a front-plane sketch from depth d0 to depth d1 (inward = +)."""
    return extrude(FP.offset(-d0) * sketch, amount=-(d1 - d0))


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


# the three screws: (wall, position along it)
SCREWS = [("front", -FRONT_SCREW_X), ("front", FRONT_SCREW_X), ("back", BACK_SCREW_X)]


def screw_cyl(wall, pos, r, u0, u1):
    """Cylinder along a case screw, from depth u0 to u1 (measured in from the outside)."""
    if wall == "front":
        return cyl_y(pos, SCREW_Z, r, -D / 2 + u0, -D / 2 + u1)
    return cyl_y(pos, SCREW_Z, r, D / 2 - u1, D / 2 - u0)


# ============================================================================
# OPENINGS IN THE SHELL
# ============================================================================
def window_cutter():
    """The front window, bevelled on the outside.  It is open at the shell's lower
    edge, so nothing has to bridge it: the stripe is its sill."""
    sk = arch(WIN_HW, H_SEAM - 1.0, WIN_TOP, WIN_R)
    cut = fp_prism(sk, -(WALL + 1.0), 0.5)
    big = arch(WIN_HW + WIN_CH, H_SEAM - 1.0, WIN_TOP + WIN_CH, WIN_R + WIN_CH)
    cut += loft([FP.offset(WALL + 0.01) * big, FP.offset(WALL - WIN_CH) * sk])
    return cut


def port_cutters():
    """PORT BAY.  The back wall is sunk 1.2 mm around the three sockets, and each socket
    has a notch up from the shell's lower edge.  A plug's moulding goes into the bay, so
    its tip reaches as far as it does with no case: the mini-HDMI socket's face is
    0.9 mm behind the bay's floor, the two micro-USB's 0.2 mm."""
    cuts = []
    x1, _ = pi_xy(BAY_X[0], 0)
    x0, _ = pi_xy(BAY_X[1], 0)
    cuts.append(box_between(x0, x1, D / 2 - BAY_D, D / 2 + 1.0, H_SEAM - 1.0, PI_TOP + BAY_ABOVE))
    yb0, yb1 = D / 2 - WALL - 1.0, D / 2 + 1.0
    for centre, half, above in ((PI_HDMI, HDMI_HALF, HDMI_ABOVE), (PI_USB, USB_HALF, USB_ABOVE),
                                (PI_PWR, USB_HALF, USB_ABOVE)):
        x, _ = pi_xy(centre, 0)
        cuts.append(box_between(x - half, x + half, yb0, yb1, H_SEAM - 1.0, PI_TOP + above))
    return cuts


def sd_cutter():
    """The microSD window in the right side, bevelled on the outside.  Open at the
    shell's lower edge like the front window."""
    at = Pos(SD_Y, 0)
    sk = at * arch(SD_W / 2, H_SEAM - 1.0, SD_TOP, SD_R)
    cut = extrude(Plane.YZ.offset(W / 2 - WALL - 1.0) * sk, amount=WALL + 2.0)
    big = at * arch(SD_W / 2 + SD_CH, H_SEAM - 1.0, SD_TOP + SD_CH, SD_R + SD_CH)
    cut += loft([Plane.YZ.offset(W / 2 + 0.01) * big, Plane.YZ.offset(W / 2 - SD_CH) * sk])
    return cut


# ============================================================================
# PART: BASE
# ============================================================================
def make_base():
    base = extrude(outline(), H_BASE)
    base = chamfer(base.edges().group_by(Axis.Z)[0], BASE_CH)
    base = chamfer(base.edges().group_by(Axis.Z)[-1], SEAM_CH)
    base -= Pos(0, 0, FLOOR) * extrude(outline(WALL), H_BASE)

    # lip: the inner part of the wall goes on up through the stripe into the shell
    lip = Pos(0, 0, H_BASE - 0.01) * extrude(outline(WALL - LAP_T), LIP_TOP - H_BASE + 0.01)
    lip = chamfer(lip.edges().group_by(Axis.Z)[-1], 0.4)
    base += lip - Pos(0, 0, H_BASE - 1) * extrude(outline(WALL), LIP_TOP - H_BASE + 2)

    # the Pi's four posts, tied in pairs by a rib, the back pair tied to the back wall
    xi, yi = W / 2 - WALL, D / 2 - WALL
    inside = []
    for hx in (PI_HOLES[0][0], PI_HOLES[1][0]):
        x, y_back = pi_xy(hx, PI_HOLES[0][1])
        _, y_front = pi_xy(hx, PI_HOLES[2][1])
        inside.append(box_between(x - 1.0, x + 1.0, y_front, y_back, FLOOR - 0.01, PI_Z - 2.0))
        inside.append(box_between(x - POST_D / 2, x + POST_D / 2, y_back, yi + 0.5, FLOOR - 0.01, PI_Z))
    x, y = pi_xy(*PI_HOLES[0])                       # the corner by the card
    inside.append(box_between(x, xi + 0.5, y - POST_D / 2, yi + 0.5, FLOOR - 0.01, PI_Z))
    for hx, hy in PI_HOLES:
        x, y = pi_xy(hx, hy)
        inside.append(Pos(x, y, FLOOR - 0.01) * Cylinder(POST_D / 2, PI_Z - FLOOR + 0.01, align=(C, C, MIN)))
    # thickened wall where the three screws go.  The front two also carry the panel.
    for s in (-1, 1):
        inside.append(box_between(s * BLOCK_X0, s * (xi + 0.5), Y_IN - 0.5, Y_IN + PAD_T, FLOOR - 0.01, H_BASE))
    inside.append(box_between(BACK_SCREW_X - 3.5, BACK_SCREW_X + 3.5, yi + 0.5, yi - PAD_T, FLOOR - 0.01, H_BASE))
    # all of it kept inside the walls: a square corner would poke through a round one
    base += union(inside) & extrude(outline(WALL - 0.02), LIP_TOP)
    for hx, hy in PI_HOLES:
        x, y = pi_xy(hx, hy)
        base -= Pos(x, y, PI_Z - 7.0) * Cylinder(PI_SCREW_PILOT / 2, 7.1, align=(C, C, MIN))

    # the microSD window: the lip is cut away there, above the stripe
    if SD_W > 0:
        base -= box_between(xi - 1.0, W / 2, SD_Y - SD_W / 2 - FIT, SD_Y + SD_W / 2 + FIT,
                            H_SEAM, LIP_TOP + 1)

    # screws: clearance hole + recess for the pan head
    for wall, pos in SCREWS:
        base -= screw_cyl(wall, pos, M25_CLEAR / 2, -1.0, WALL + PAD_T + 1.0)
        base -= screw_cyl(wall, pos, M25_HEAD_D / 2, -1.0, CBORE)

    # recesses for stick-on feet
    for fx in (-FOOT_XY[0], FOOT_XY[0]):
        for fy in (-FOOT_XY[1], FOOT_XY[1]):
            base -= Pos(fx, fy, -0.01) * Cylinder(FOOT_D / 2, FOOT_RECESS + 0.01, align=(C, C, MIN))

    # intake slots under the processor
    cx, cy = pi_xy(*PI_SOC)
    half = (FLOOR_VENT_N - 1) / 2
    for i in range(FLOOR_VENT_N):
        base -= Pos(cx + (i - half) * FLOOR_VENT_PITCH, cy, -1) * extrude(
            SlotOverall(FLOOR_VENT_L, FLOOR_VENT_W, rotation=90), FLOOR + 2)
    return base


# ============================================================================
# PART: STRIPE
# ============================================================================
def make_stripe():
    return Pos(0, 0, H_BASE) * extrude(outline() - outline(STRIPE_W), STRIPE_H)


# ============================================================================
# PART: SHELL
# ============================================================================
def shell_outer():
    s = Pos(0, 0, H_SEAM) * extrude(outline(), H - H_SEAM)
    s = chamfer(s.edges().group_by(Axis.Z)[-1], TOP_CH)
    return chamfer(s.edges().group_by(Axis.Z)[0], SEAM_CH)


def shell_inner():
    s = Pos(0, 0, H_SEAM - 1) * extrude(outline(WALL), H - TOP_T - H_SEAM + 1)
    # bevel that keeps the wall the same thickness behind the outer bevel
    return chamfer(s.edges().group_by(Axis.Z)[-1], TOP_CH - 0.586 * WALL)


def back_tab():
    """The tab that hangs down inside the back of the base and takes the back screw.
    It grows out of the shell's wall at 45 deg, so it prints with the shell upside-down."""
    u0 = WALL + PAD_T + FIT              # face toward the base wall (u = distance in from outside)
    u1 = u0 + TAB_T
    ub = 1.0                             # buried in the shell's wall
    pts = [(u0, FLOOR + 0.4), (u1, FLOOR + 0.4), (u1, SHELL_Z0 + 3.0),
           (ub, SHELL_Z0 + 3.0 + (u1 - ub)), (ub, SHELL_Z0), (u0, SHELL_Z0)]
    prof = Polygon(*[(D / 2 - u, z) for u, z in pts], align=None)
    return extrude(Plane.YZ.offset(BACK_SCREW_X) * prof, amount=TAB_W / 2, both=True)


def make_shell():
    outer = shell_outer()
    shell = outer - shell_inner()
    # the outer part of the wall drops over the lip on the base
    shell -= Pos(0, 0, H_SEAM - 0.01) * extrude(outline(STRIPE_W), SHELL_Z0 - H_SEAM + 0.01)

    # Two front blocks, from the top down into the base: each backs an end of the panel
    # and takes a front screw at its foot.  Straight columns, so they print upside-down.
    xi = W / 2 - WALL
    zc = H - TOP_T
    for s in (-1, 1):
        block = box_between(s * BLOCK_X0, s * (xi + 1.0), BLOCK_Y0, BLOCK_Y0 + TAB_T, SHELL_Z0, zc + 1.0)
        block += box_between(s * BLOCK_X0, s * (xi - FIT), BLOCK_Y0, BLOCK_Y0 + TAB_T, FLOOR + 0.4, SHELL_Z0)
        shell += block & (outer + box_between(-W, W, -D, D, 0, H_SEAM))
    # a rib that backs the middle of the panel
    shell += box_between(-REST_HW, REST_HW, BLOCK_Y0, BLOCK_Y0 + 2.0, SHELL_Z0 + 1.5, zc + 1.0) & outer
    shell += back_tab() & (outer + box_between(-W, W, -D, D, 0, H_SEAM))
    for wall, pos in SCREWS:
        u = WALL + PAD_T + FIT
        shell -= screw_cyl(wall, pos, M25_PILOT / 2, u - 1.0, u + TAB_T + 1.0)

    shell -= window_cutter()
    for c in port_cutters():
        shell -= c
    if SD_W > 0:
        shell -= sd_cutter()

    # top vents
    half = (VENT_N - 1) / 2
    for i in range(VENT_N):
        shell -= Pos((i - half) * VENT_PITCH, VENT_Y, H - TOP_T - 1) * extrude(
            SlotOverall(VENT_L, VENT_W, rotation=90), TOP_T + 2)
    return shell


# ============================================================================
# PART: FRONT PANEL
# ============================================================================
def make_panel():
    """A flat plate behind the front window.  It slides up between the front wall and
    the two front blocks before the shell goes on, and stands on the base's front pads."""
    d0 = FIT                                         # depth of its face behind the wall's inner face
    sk = Polygon((-PANEL_HW, PANEL_Z0), (PANEL_HW, PANEL_Z0), (PANEL_HW, PANEL_Z1),
                 (-PANEL_HW, PANEL_Z1), align=None)
    pan = fp_prism(sk, d0, d0 + PANEL_T)
    # bevel along the top of the face, under the bevel inside the shell
    c = PANEL_TOP_CH
    wedge = Polygon((PANEL_Y0 - 0.01, PANEL_Z1 - c), (PANEL_Y0 + c, PANEL_Z1 + 0.01),
                    (PANEL_Y0 - 0.01, PANEL_Z1 + 0.01), align=None)
    pan -= extrude(Plane.YZ * wedge, amount=PANEL_HW + 1, both=True)
    # bevels down its two front upright edges, for the round corners inside the shell
    for s in (-1, 1):
        tri = Polygon((s * (PANEL_HW + 0.01), PANEL_Y0 - 0.01), (s * (PANEL_HW - PANEL_EDGE_CH), PANEL_Y0 - 0.01),
                      (s * (PANEL_HW + 0.01), PANEL_Y0 + PANEL_EDGE_CH), align=None)
        pan -= extrude(tri, amount=H, both=True)
    # the ribs: grooves across the face
    for z in GROOVE_Z:
        pan -= fp_prism(Pos(0, z) * SlotOverall(GROOVE_L, GROOVE_W), d0 - 1.0, d0 + GROOVE_D)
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
            for fx in (-FOOT_XY[0], FOOT_XY[0]) for fy in (-FOOT_XY[1], FOOT_XY[1])]
    heads = [screw_cyl(wall, pos, 2.25, CBORE - 1.6, CBORE) for wall, pos in SCREWS]
    return union(feet), union(heads)


# ============================================================================
# BUILD + EXPORT
# ============================================================================
def build():
    """Every part of the case, where it sits in the assembled case."""
    return {"base": make_base(), "stripe": make_stripe(), "shell": make_shell(),
            "front_panel": make_panel()}


def to_print_orientation(parts):
    """Lay each part on the bed the way it should be printed."""
    inv = FPL.inverse()
    turned = {
        "base": parts["base"],                                          # floor down
        "stripe": parts["stripe"],                                      # flat
        "shell": Rot(180, 0, 0) * parts["shell"],                       # top down
        "front_panel": Rot(180, 0, 0) * (inv * parts["front_panel"]),   # face down
    }
    out = {}
    for name, shape in turned.items():
        bb = shape.bounding_box()
        out[name] = Pos(-(bb.min.X + bb.max.X) / 2, -(bb.min.Y + bb.max.Y) / 2, -bb.min.Z) * shape
    return out


COLORS = {"base": (0.09, 0.09, 0.10), "front_panel": (0.09, 0.09, 0.10),
          "stripe": (0.76, 0.15, 0.15), "shell": (0.73, 0.72, 0.70)}

# what goes on each plate: (part, copies).  One plate per filament colour.
PLATES = {
    "plate_1_black": [("base", 1), ("front_panel", 1)],
    "plate_2_grey": [("shell", 1)],
    "plate_3_red": [("stripe", 1)],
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
    export_step(Compound(children=kids, label="classic_zero"), str(out / "step" / "classic_zero_assembly.step"))
    print("written to", out)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--assembled":
        # assembled-position STLs for rendering and the website:
        #     uv run classic_zero_case.py --assembled DIR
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
