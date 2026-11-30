# /// script
# requires-python = ">=3.10"
# dependencies = ["build123d"]
# ///
"""
ARCADE WEDGE - Raspberry Pi 4 Model B or Raspberry Pi 5 + M12 camera case
(parametric CAD source).

Regenerate every output file with:

    uv run arcade_wedge_case.py

Four printed parts (all print without supports):
    base         black  - tray with Pi standoffs, port and microSD notches, 4 screw points
    shell        black  - wedge body, printed upside-down (top face on the bed)
    bezel        red    - front trim ring, printed back-face-down
    front_panel  teal   - camera panel, printed face-down

The two boards have their sockets in different places, so the base and the shell are
written once for each (base_pi4, shell_pi4, base_pi5, shell_pi5).  The bezel and the
front panel are the same for both.

It also writes fan_mount_test: the fan mount alone, cut out of the shell's top, to try
the fan in before printing the whole shell.

Coordinate frame of the assembled case (mm):
    X  left -> right as you look at the front      (case is centred, +/-55)
    Y  front (-50) -> back (+50)
    Z  up, 0 = underside of the base
"""
from math import cos, radians, sin, tan
from pathlib import Path

from build123d import *

C, MIN, MAX = Align.CENTER, Align.MIN, Align.MAX

# ============================================================================
# PARAMETERS
# ============================================================================

# ---- envelope (concept render: approx 110 W x 100 D x 75 H) ----------------
W, D, H = 110.0, 100.0, 75.0
BASE_H = 10.0            # height of the straight-walled base band
R = 3.0                  # vertical corner radius
WALL = 2.4               # side / back wall thickness
FLOOR = 2.4
TOP_T = 2.4
A_FRONT = 12.0           # deg the front face leans back
A_SIDE = 7.0             # deg each side leans in (back wall is vertical: ports)
TOP_CHAMFER = 1.5
FIT = 0.25               # generic sliding clearance between printed parts

# ---- front stack: depths measured inward, perpendicular to the front face --
BEZEL_D = 6.4            # thickness of the red bezel
PANEL_RECESS = 1.2       # teal panel face sits this far behind the bezel face
PANEL_T = 2.6
FLANGE_T = 5.0           # black frame of the shell that the bezel screws into
RING_W = 6.0             # visible width of the red ring
STEP_W = 8.0             # ledge behind the panel (left / right)
STEP_W_TOP = 3.0         # ledge behind the panel (top)
PANEL_R = 3.5            # top corner radius of the teal panel
TAB_W, TAB_H, TAB_X = 10.0, 2.4, 22.0   # panel top tabs -> bezel pockets

# ---- Raspberry Pi 4 Model B and Raspberry Pi 5 (official mechanical drawings)
# Both boards are 85 x 56 mm with the same four holes.  Board coordinates, mm: x from
# the microSD end along the USB-C / HDMI edge, y from that edge.
PI_L, PI_W, PI_T = 85.0, 56.0, 1.5
PI_HOLES = [(3.5, 3.5), (61.5, 3.5), (3.5, 52.5), (61.5, 52.5)]   # 58 x 49
# Where the two differ: socket centres, the height of a micro-HDMI socket, the middle
# of the processor, and the microSD card under the board (the middle of the card in y,
# and how far its end stands out past the board's edge).
PI_BOARDS = {
    4: {"name": "Raspberry Pi 4 Model B",
        "usb": (9.0, 27.0), "eth": 45.75,                  # left wall (y)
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
USB_FACE_INSET = 1.0     # USB faces sit this far inside the left outer wall
PORT_EDGE_INSET = WALL + 0.4   # PCB port edge -> back outer surface
USB_HALF, ETH_HALF = 7.5, 8.4  # half-widths of the USB-A / Ethernet openings

# ---- camera: InnoMaker CAM-OV5647 (M12 lens) -------------------------------
CAM_BOARD = 39.0         # square PCB (InnoMaker manual: 39 x 39 mm, 4x 2.2 mm holes)
CAM_HOLE_PITCH = 34.0    # hole centre spacing, square pattern (measured from the
                         # maker's board photo - check yours with calipers)
CAM_PCB_T = 1.6          # PCB thickness the snap arms are set for (holds 1.0 - 1.9 mm)
CAM_SCREW_PILOT = 1.7    # M2 screws self-tap into the standoffs (optional backup)
CAM_STANDOFF_H = 13.0    # PCB front face -> back of the teal panel
CAM_STANDOFF_D = 5.5
LENS_HOLE_D = 17.5
LENS_V = 36.0            # lens centre height up the panel (along the slope)

# snap-in camera mount: the board drops between four corner guides onto the standoffs
# and two spring arms (left / right) click over its back.  No screws needed.
CAM_SNAP = True          # False = plain standoffs, camera held by the 4 screws only
CAM_ARM_T, CAM_ARM_W = 1.6, 14.0   # spring arm thickness / width
CAM_ARM_GAP = 0.15       # arm face -> PCB edge
CAM_HOOK = 0.55          # how far each hook reaches in from the arm face
CAM_HOOK_ANGLE = 45.0    # catch face, deg from the PCB (prints clean; a firm pull releases it)
CAM_ARM_FILLET = 2.0     # radius where each arm meets the panel (upright arms snap at a sharp root)
CAM_STOP_GAP = 0.7       # a rigid rib behind each arm stops it being bent further than this
CAM_GUIDE_FIT = 0.3      # corner guides -> PCB edge

# ---- fasteners -------------------------------------------------------------
M3_CLEAR = 3.4
M3_PILOT = 2.8           # M3 screws self-tap into printed plastic
M3_HEAD_D = 6.6          # counterbore for pan heads
BASE_SCREW_Z = 5.5
BASE_CBORE = 3.4         # pan heads sit recessed in the base band
TAB_T = 5.0              # shell tabs that the base screws thread into
FOOT_D, FOOT_RECESS = 12.4, 0.8      # stick-on 12 mm rubber feet

# ---- power button: 12 mm momentary push button in the back wall ------------
# wired to header pins 5 and 6 on a Pi 4, to the J2 pads on a Pi 5; see README
SWITCH_HOLE_D = 12.4     # hole for an M12-thread panel button (0 = no hole)
SWITCH_X = 32.0          # centre: right-hand side as seen from the front
SWITCH_Z = 55.0          # centre height above the underside of the base

# ---- microSD card: an opening low in the right wall ------------------------
# The card is under the board, its end 18.6 mm inside the right face (19.3 on a Pi 5),
# so the opening is made for a fingertip: it crosses the base / shell seam, from the
# floor up into the shell.  See README, "microSD card".
SD_HOLE_W = 20.0         # width, centred on the card (0 = no opening)
SD_HOLE_TOP = 24.0       # top edge, above the underside of the base; the floor is its bottom

# ---- top vents -------------------------------------------------------------
VENT_PITCH, VENT_W, VENT_L, VENT_Y = 8.0, 3.5, 36.0, 14.0

# ---- fan: CanaKit Raspberry Pi Fan (RSP-FAN, 30 x 30 mm) -------------------
# snaps onto a collar under the top vents and blows down onto the SoC
FAN_SIZE = 30.0          # square frame
FAN_T = 7.0              # frame thickness of the reference model
FAN_T_MIN, FAN_T_MAX = 7.0, 8.0   # range of fan thickness the arms hold
FAN_HOLE_PITCH = 24.0    # optional screw holes (standard 30 mm fan spacing; 0 = no fan mount)
FAN_GAP = 14.0           # collar height = air gap between the vents and the fan.  The arms
                         # are rooted in the top, so this is also most of their length:
                         # a longer arm is strained less by the same bend
FAN_PILOT_EXTRA = 0.9    # pilot holes continue this far into the top (leaves 1.5 mm skin)
FAN_FIT = 0.2            # side clearance around the fan frame
# The two spring arms (front and back).  The first ones were 1.2 mm thick and 14 mm long
# with a sharp root, bent 0.85 to 1.05 mm, and both snapped as the fan went in.
FAN_ARM_W = 12.5         # width: the solid strip of the top between two vent slots
FAN_ARM_T = 2.0          # thickness at the root ...
FAN_ARM_TIP_T = 1.0      # ... tapering to this at the catch, so the bend is shared along the arm
FAN_ARM_FILLET = 2.0     # radius where each arm meets the top
FAN_CATCH_ANGLE = 70.0   # catch face, deg from the fan face (steeper = less bend to get
                         # the fan past it, and one arm holds the whole thickness range)
FAN_CATCH_OVER = 0.4     # the catch runs on this far past the thickest fan
FAN_STOP_GAP = 0.3       # a rigid rib behind each arm stops it this far past its working bend
FAN_GUIDE_X0, FAN_GUIDE_W = 10.0, 3.5   # rigid guides either side of each arm: where they
                                        # start (from the fan's middle) and how wide they are
FAN_GUIDE_PAST = 3.0     # the guides reach this far past the arms' tips: their lead-in and
                         # 0.5 mm of straight face, so the fan is centred and square before
                         # it touches an arm
FAN_LIP_T, FAN_LIP_H = 1.6, 4.0   # left / right lips: thickness, and how far they reach down the fan
FAN_X, FAN_Y = 0.0, VENT_Y   # fan centre; FAN_X must be a multiple of VENT_PITCH so
                             # the four screw holes land between the vent slots

# ============================================================================
# DERIVED GEOMETRY
# ============================================================================
af, a_s = radians(A_FRONT), radians(A_SIDE)
SLOPE_L = (H - BASE_H) / cos(af)            # length of the front face
K = cos(af) * tan(a_s)                      # half-width lost per mm up the slope
STEP_T = BEZEL_D - PANEL_RECESS - PANEL_T   # bezel ledge thickness
PANEL_BACK = PANEL_RECESS + PANEL_T         # depth of the panel's back face
V_TOP = SLOPE_L - RING_W                    # top edge of the teal panel
V_WIN_TOP = V_TOP - STEP_W_TOP              # top edge of the window behind it
FRONT_WALL = BEZEL_D / cos(af) - FIT        # base front wall thickness

# front-face plane: local x = X, local y = "v" up the slope, local z = outward
FP = Plane(origin=(0, -D / 2, BASE_H), x_dir=(1, 0, 0), z_dir=(0, -cos(af), sin(af)))
FPL = FP.location


def hw(z):
    """Outer half-width of the wedge at height z."""
    return W / 2 - (z - BASE_H) * tan(a_s)


def yf(z):
    """Y of the outer front face at height z."""
    return -D / 2 + (z - BASE_H) * tan(af)


# Pi placement: rotated 180 deg so USB/Ethernet exit the LEFT side and
# USB-C / HDMI (and a Pi 4's audio) exit the BACK.  case = (PI_X0 - x_pi, PI_Y0 - y_pi)
PI_X0 = (-W / 2 + USB_FACE_INSET + PI_USB_OVERHANG) + PI_L
PI_Y0 = D / 2 - PORT_EDGE_INSET
PI_Z = FLOOR + POST_H            # underside of the PCB
PI_TOP = PI_Z + PI_T             # top of the PCB (port heights are from here)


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


def trap(inset, v0, v1, r=0.0, inset_top=None):
    """Trapezoid following the wedge taper, `inset` mm inside the silhouette."""
    def half(v):
        return W / 2 - K * v - inset
    pts = [(-half(v0), v0), (half(v0), v0), (half(v1), v1), (-half(v1), v1)]
    sk = Polygon(*pts, align=None)
    if r > 0:
        sk = fillet(sk.vertices().sort_by(Axis.Y)[-2:], r)
    return sk


def box_between(x0, x1, y0, y1, z0, z1):
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def cyl_y(x, z, r, y0, y1):
    """Cylinder with its axis along Y."""
    return Pos(x, (y0 + y1) / 2, z) * Rot(90, 0, 0) * Cylinder(r, y1 - y0)


def cyl_x(y, z, r, x0, x1):
    """Cylinder with its axis along X."""
    return Pos((x0 + x1) / 2, y, z) * Rot(0, 90, 0) * Cylinder(r, x1 - x0)


def union(shapes):
    out = shapes[0]
    for s in shapes[1:]:
        out = out + s
    return out


# ============================================================================
# SHARED CUTTERS (applied to both base and shell: the seam splits each port)
# ============================================================================
def left_openings(pi):
    """The three openings in the left wall as (centre, half-width, socket height), in
    board y: from the back of the case to the front."""
    return sorted([(y, USB_HALF, 16.0) for y in pi["usb"]] + [(pi["eth"], ETH_HALF, 13.5)])


def port_cutters(pi):
    cuts = []
    yb0, yb1 = D / 2 - WALL - 1.0, D / 2 + 1.0          # through the back wall
    # USB-C power (3.2 tall)
    x, _ = pi_xy(pi["usbc"], 0)
    cuts.append(box_between(x - 6.5, x + 6.5, yb0, yb1, PI_TOP + 1.6 - 3.6, PI_TOP + 1.6 + 3.6))
    # 2x micro-HDMI
    zh = PI_TOP + pi["hdmi_h"] / 2
    for xp in pi["hdmi"]:
        x, _ = pi_xy(xp, 0)
        cuts.append(box_between(x - 5.8, x + 5.8, yb0, yb1, zh - 4.0, zh + 4.0))
    # 3.5 mm AV jack (barrel centre 3.0 above the PCB): a Pi 4 has one
    if pi["av"] is not None:
        x, _ = pi_xy(pi["av"], 0)
        cuts.append(cyl_y(x, PI_TOP + 3.0, 4.5, yb0, yb1))

    xl0, xl1 = -W / 2 - 1.0, -W / 2 + WALL + 4.0        # through the (leaning) left wall
    zlo = PI_TOP - 0.5
    # 2x dual USB-A (16 tall) and Ethernet (13.5 tall)
    for yp, half, h in left_openings(pi):
        _, y = pi_xy(0, yp)
        cuts.append(box_between(xl0, xl1, y - half, y + half, zlo, PI_TOP + h + 0.6))

    # the microSD opening through the right wall, from the floor up past the seam: open at
    # the top of the base and the bottom of the shell, so neither part bridges it
    if SD_HOLE_W > 0:
        _, y = pi_xy(0, pi["sd"][0])
        cuts.append(box_between(W / 2 - WALL - 4.0, W / 2 + 1.0, y - SD_HOLE_W / 2, y + SD_HOLE_W / 2,
                                FLOOR, SD_HOLE_TOP))
    return cuts


# base screw points: (axis, x, y) of the outer end of each screw
FRONT_TAB_X = W / 2 - WALL - FIT - 5.0                  # centre of the front tabs
SIDE_TABS = [(+1, 38.0), (-1, -28.0)]                   # (side, y): right-rear, left-front
PAD_T = FRONT_WALL - WALL                               # local wall thickening


# ============================================================================
# PART: BASE
# ============================================================================
def make_base(pi):
    base = extrude(RectangleRounded(W, D, R), BASE_H)
    base = chamfer(base.edges().group_by(Axis.Z)[0], 0.8)

    y0, y1 = -D / 2 + FRONT_WALL, D / 2 - WALL
    cav = box_between(-W / 2 + WALL, W / 2 - WALL, y0, y1, FLOOR, BASE_H + 5)
    cav = fillet(cav.edges().filter_by(Axis.Z), 0.6)
    base -= cav

    # Pi standoffs
    for hx, hy in PI_HOLES:
        x, y = pi_xy(hx, hy)
        base += Pos(x, y, FLOOR - 0.01) * Cylinder(POST_D / 2, POST_H + 0.01, align=(C, C, MIN))
        base -= Pos(x, y, PI_Z - 5.5) * Cylinder(PI_SCREW_PILOT / 2, 5.6, align=(C, C, MIN))

    # thickened wall pads where the two side screws go
    for side, y in SIDE_TABS:
        xw = side * (W / 2 - WALL)
        base += box_between(min(xw, xw - side * PAD_T), max(xw, xw - side * PAD_T),
                            y - 6, y + 6, FLOOR - 0.01, BASE_H)

    # lip that keeps the bottom edge of the teal panel from coming forward
    lip_hw = W / 2 - RING_W - 0.5
    base += box_between(-lip_hw, lip_hw, -D / 2, -D / 2 + 1.0, BASE_H - 0.01, BASE_H + 1.5)

    for c in port_cutters(pi):
        base -= c

    # screws: 2 through the front, 1 through each side
    for sx in (-FRONT_TAB_X, FRONT_TAB_X):
        base -= cyl_y(sx, BASE_SCREW_Z, M3_CLEAR / 2, -D / 2 - 1, -D / 2 + FRONT_WALL + 1)
        base -= cyl_y(sx, BASE_SCREW_Z, M3_HEAD_D / 2, -D / 2 - 1, -D / 2 + BASE_CBORE)
    for side, y in SIDE_TABS:
        xo = side * W / 2
        xs = sorted([xo + side, xo - side * (FRONT_WALL + 1)])
        base -= cyl_x(y, BASE_SCREW_Z, M3_CLEAR / 2, *xs)
        xs = sorted([xo + side, xo - side * BASE_CBORE])
        base -= cyl_x(y, BASE_SCREW_Z, M3_HEAD_D / 2, *xs)

    # recesses for stick-on feet
    for fx in (-W / 2 + 13, W / 2 - 13):
        for fy in (-D / 2 + 14, D / 2 - 13):
            base -= Pos(fx, fy, -0.01) * Cylinder(FOOT_D / 2, FOOT_RECESS + 0.01, align=(C, C, MIN))

    # intake slots under the SoC
    cx, cy = pi_xy(*pi["soc"])
    for i in range(-2, 3):
        base -= Pos(cx + i * 7.0, cy + 1.5, -1) * extrude(SlotOverall(28, 3.0, rotation=90), FLOOR + 2)
    return base


# ============================================================================
# PART: SHELL
# ============================================================================
def wedge(inset, z0, z1, r):
    """Wedge body cut from true planes (clean STEP faces, robust chamfers)."""
    body = box_between(-W, W, -D, D / 2 - inset, z0, z1)
    body -= Pos(W / 2 - inset, 0, BASE_H) * Rot(0, -A_SIDE, 0) * Box(300, 600, 600, align=(MIN, C, C))
    body -= Pos(-W / 2 + inset, 0, BASE_H) * Rot(0, A_SIDE, 0) * Box(300, 600, 600, align=(MAX, C, C))
    body -= Pos(0, -D / 2 + inset, BASE_H) * Rot(-A_FRONT, 0, 0) * Box(600, 300, 600, align=(C, MAX, C))
    uprights = [e for e in body.edges() if abs(e.vertices()[0].Z - e.vertices()[-1].Z) > 1.0]
    return fillet(uprights, r)


def outer_wedge():
    f = wedge(0.0, BASE_H, H, R)
    return chamfer(f.edges().group_by(Axis.Z)[-1], TOP_CHAMFER)


def inner_wedge():
    return wedge(WALL, BASE_H - 2, H - TOP_T, 0.6)


def window_sketch():
    return trap(RING_W + STEP_W, -12, V_WIN_TOP, r=3.0)


def bezel_screw_points():
    pts = []
    for v in (14.0, 50.0):
        x = W / 2 - K * v - RING_W - STEP_W / 2
        pts += [(-x, v), (x, v)]
    return pts


def fan_hole_points():
    h = FAN_HOLE_PITCH / 2
    return [(FAN_X + sx * h, FAN_Y + sy * h) for sx in (-1, 1) for sy in (-1, 1)]


def fillet_arc(cx, f, a0, a1, n=8):
    """Points of a root fillet of radius f, as (u, h) with h measured from the root."""
    return [(cx + f * cos(radians(a0 + (a1 - a0) * i / n)),
             f + f * sin(radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def fan_arm_profile():
    """Cross-section of one fan spring arm as (u, h) points: u = distance from the fan's
    middle, h = distance below the inner face of the top.  Also the sizes that follow."""
    half, f = FAN_SIZE / 2, FAN_ARM_FILLET
    ui = half + FAN_FIT                              # inner face
    uo0, uo1 = ui + FAN_ARM_T, ui + FAN_ARM_TIP_T    # outer face at the root / at the catch
    tc = tan(radians(FAN_CATCH_ANGLE))
    # the catch presses a FAN_T_MIN fan lightly against the rim; a thicker fan rests
    # further down the same face and holds the arm a little open
    h_a = FAN_GAP + FAN_T_MIN - (ui - (half - 0.1)) * tc
    h_b = FAN_GAP + FAN_T_MAX + FAN_CATCH_OVER       # hook tip
    du = (h_b - h_a) / tc                            # how far the hook reaches in = the bend
    h_flat = h_b + 0.3
    lead = du + 0.5                                  # lead-in: 30 deg off the way the fan is pushed,
    h_end = h_flat + lead * tan(radians(60.0))       # out to 0.5 mm past the inner face
    pts = [(ui - f, -0.01)] + fillet_arc(ui - f, f, -90, 0)
    pts += [(ui, h_a), (ui - du, h_b), (ui - du, h_flat), (ui + 0.5, h_end), (uo1, h_end), (uo1, h_a)]
    pts += fillet_arc(uo0 + f, f, 180, 270) + [(uo0 + f, -0.01)]
    return pts, {"ui": ui, "uo0": uo0, "uo1": uo1, "du": du, "h_a": h_a, "h_b": h_b,
                 "h_flat": h_flat, "h_end": h_end}


def fan_collar():
    """Snap-in fan mount under the top vents.

    A square collar seals the gap between the vents and the fan (so the fan pulls
    outside air, not case air).  The fan is pushed against the collar's rim and held
    by two spring arms (front and back); two lips (left and right) locate it.
    Everything grows straight out of the top, so it prints without supports with
    the shell upside-down.

    The arms are printed upright, so they bend across the layers, the weak way.  What
    keeps them whole is a small strain, not a thick arm: they are long (rooted in the
    top, FAN_GAP above the fan), tapered, round at the root, and bend only as far as
    the steep catch needs.  A rib behind each one stops it there, and two guides beside
    it centre the fan before it reaches the arm's tip."""
    zc = H - TOP_T                                   # inner face of the top
    zs = zc - FAN_GAP                                # rim the fan sits against
    half = FAN_SIZE / 2
    o = half + 0.5                                   # collar outer half-size
    ui = half + FAN_FIT                              # inner face of arms, guides and lips
    uo = ui + FAN_LIP_T                              # outer face of the lips
    x_slot = 2 * VENT_PITCH - VENT_W / 2             # near edge of the vent slot beside the fan
    y_wall = ui - 0.8                                # collar face behind each arm (0.8 gap)

    bore = Circle(half - 1.0) & Rectangle(2 * (x_slot - 1.25), 2 * (y_wall - 1.2))
    ring = RectangleRounded(2 * o, 2 * o, 2.0) + Rectangle(2 * uo, 12.0) - bore
    for s in (-1, 1):                                # room for the arms to flex
        ring -= Pos(0, s * (y_wall + 5.0)) * Rectangle(FAN_ARM_W + 1.6, 10.0)
    collar = Pos(FAN_X, FAN_Y, zs) * extrude(ring, FAN_GAP + 0.01)

    # left / right lips that locate the fan sideways (chamfered lead-in)
    ch = 1.2
    for s in (-1, 1):
        prof = Polygon((FAN_X + s * ui, zs + 0.01), (FAN_X + s * uo, zs + 0.01),
                       (FAN_X + s * uo, zs - FAN_LIP_H), (FAN_X + s * (ui + ch), zs - FAN_LIP_H),
                       (FAN_X + s * ui, zs - FAN_LIP_H + ch), align=None)
        collar += extrude(Plane.XZ.offset(-FAN_Y) * prof, amount=6.0, both=True)

    # the left / right walls sit beside a vent slot: start them on solid material and
    # flare out at 45 deg so nothing hangs over the slot when printing upside-down
    for s in (-1, 1):
        tri = Polygon((FAN_X + s * x_slot, zc + 0.02), (FAN_X + s * (uo + 1.0), zc + 0.02),
                      (FAN_X + s * (uo + 1.0), zc + 0.02 - (uo + 1.0 - x_slot)), align=None)
        collar -= extrude(Plane.XZ.offset(-FAN_Y) * tri, amount=o + 1, both=True)

    def side(pts, s, x, w):
        """A (u, h) outline on the front (s = -1) or back (s = +1) of the fan, w wide at x."""
        prof = Polygon(*[(FAN_Y + s * u, zc - h) for u, h in pts], align=None)
        return extrude(Plane.YZ.offset(FAN_X + x) * prof, amount=w / 2, both=True)

    pts, d = fan_arm_profile()
    f = FAN_ARM_FILLET
    # the stop: its face follows the arm's back, a working bend and FAN_STOP_GAP away
    g = d["du"] + FAN_STOP_GAP
    stop = [(d["uo0"] + g, -0.01), (d["uo0"] + g, f), (d["uo1"] + g, d["h_a"]),
            (d["uo1"] + g, d["h_flat"]), (d["uo1"] + g + 4.0, d["h_flat"]), (d["uo0"] + g + 9.0, -0.01)]
    # a guide: straight down the fan's edge to past the arm's tip, then a 45 deg lead-in
    h_g, c = d["h_end"] + FAN_GUIDE_PAST, FAN_GUIDE_PAST - 0.5
    guide = [(ui, -0.01), (ui, h_g - c), (ui + c, h_g), (ui + c + 1.5, h_g), (ui + 8.5, -0.01)]
    for s in (-1, 1):
        collar += side(pts, s, 0.0, FAN_ARM_W)
        collar += side(stop, s, 0.0, 4.0)
        for sx in (-1, 1):
            collar += side(guide, s, sx * (FAN_GUIDE_X0 + FAN_GUIDE_W / 2), FAN_GUIDE_W)
    return collar


def make_shell(F, pi):
    shell = F & slab(BEZEL_D, 400)
    shell -= inner_wedge() & slab(BEZEL_D + FLANGE_T, 400)
    shell -= fp_prism(window_sketch(), BEZEL_D - 1, BEZEL_D + FLANGE_T + 1)

    # pilot holes for the bezel screws
    for x, v in bezel_screw_points():
        shell -= fp_prism(Pos(x, v) * Circle(M3_PILOT / 2), BEZEL_D - 1, BEZEL_D + FLANGE_T + 1)

    # front tabs: straight continuation of the flange legs down into the base
    yt0 = -D / 2 + BEZEL_D / cos(af) + 0.05
    yt1 = -D / 2 + (BEZEL_D + FLANGE_T) / cos(af) - 0.05
    for s in (-1, 1):
        xs = sorted([s * (FRONT_TAB_X - 5.0), s * (FRONT_TAB_X + 5.0)])
        shell += box_between(xs[0], xs[1], yt0, yt1, FLOOR + 0.3, BASE_H + 0.6) & slab(BEZEL_D, 400)
        shell -= cyl_y(s * FRONT_TAB_X, BASE_SCREW_Z, M3_PILOT / 2, yt0 - 1, yt1 + 1)

    # side tabs: ribs that grow out of the wall at 45 deg (print-friendly)
    for side, y in SIDE_TABS:
        x_in = W / 2 - FRONT_WALL - FIT - TAB_T          # inner face of the tab
        x_out = W / 2 - 1.5                              # buried in the wall
        prof = Polygon((x_in, FLOOR + 0.3), (x_in + TAB_T, FLOOR + 0.3),
                       (x_in + TAB_T, BASE_H), (x_out, BASE_H),
                       (x_out, BASE_H + 3 + (x_out - x_in)), (x_in, BASE_H + 3), align=None)
        rib = extrude(Plane.XZ.offset(-(y - 5)) * prof, amount=-10)
        if side < 0:
            rib = mirror(rib, Plane.YZ)
        shell += rib & (F + box_between(-W, W, -D, D, 0, BASE_H))
        xs = sorted([side * (x_in - 1), side * (x_in + TAB_T + 1)])
        shell -= cyl_x(y, BASE_SCREW_Z, M3_PILOT / 2, *xs)

    # dividers between the USB / Ethernet openings, thickened so they are not
    # flimsy; they ramp back into the wall at 45 deg (print-friendly)
    x_in = -W / 2 + WALL + 4.0
    z_top = PI_TOP + 16.6
    x_wall = -hw(z_top + 2) + 1.0
    prof = Polygon((-W / 2 + 1.0, BASE_H), (x_in, BASE_H), (x_in, z_top),
                   (x_wall, z_top + (x_in - x_wall)), (-W / 2 + 1.0, z_top + (x_in - x_wall)), align=None)
    ops = left_openings(pi)
    for (y_back, half_back, _), (y_front, half_front, _) in zip(ops, ops[1:]):
        ya, yb = PI_Y0 - (y_front - half_front), PI_Y0 - (y_back + half_back)
        rib = extrude(Plane.XZ.offset(-(ya - 0.4)) * prof, amount=-(yb - ya + 0.8))
        shell += rib & F

    for c in port_cutters(pi):
        shell -= c

    # top vents
    for i in range(-4, 5):
        shell -= Pos(i * VENT_PITCH, VENT_Y, H - TOP_T - 1) * extrude(
            SlotOverall(VENT_L, VENT_W, rotation=90), TOP_T + 2)

    # slanted side vents (both sides)
    for i in range(5):
        sk = Pos(-4.0 + i * 9.0, 44.0) * SlotOverall(33, 3.5, rotation=60)
        shell -= extrude(Plane.YZ * sk, amount=W, both=True)

    # power button hole through the back wall
    if SWITCH_HOLE_D > 0:
        shell -= cyl_y(SWITCH_X, SWITCH_Z, SWITCH_HOLE_D / 2, D / 2 - WALL - 1.0, D / 2 + 1.0)

    # fan collar (added after the vents are cut, so it bridges across the slots)
    if FAN_HOLE_PITCH > 0:
        shell += fan_collar()
        for x, y in fan_hole_points():
            shell -= Pos(x, y, H - TOP_T - FAN_GAP - 0.01) * Cylinder(
                M3_PILOT / 2, FAN_GAP + FAN_PILOT_EXTRA + 0.01, align=(C, C, MIN))
    return shell


def make_fan_test(shell):
    """The patch of the shell's top that carries the fan mount, as a part of its own:
    a short print to try the fan in before printing the whole shell."""
    return shell & box_between(FAN_X - 21.0, FAN_X + 21.0, FAN_Y - 30.0, FAN_Y + 30.0,
                               H - TOP_T - 40.0, H + 1.0)


# ============================================================================
# PART: BEZEL
# ============================================================================
def panel_sketch():
    return trap(RING_W, -8, V_TOP, r=PANEL_R)


def make_bezel(F):
    bez = F & slab(0, BEZEL_D)
    bez -= fp_prism(offset(panel_sketch(), FIT), -3, PANEL_BACK)       # panel recess
    bez -= fp_prism(window_sketch(), -3, BEZEL_D + 1)                  # window
    # pockets the panel's top tabs slide up into (leave a lip in front)
    for s in (-1, 1):
        pocket = Pos(s * TAB_X, V_TOP + (TAB_H + 0.4) / 2 - 0.5) * Rectangle(TAB_W + 0.6, TAB_H + 0.4 + 1.0)
        bez -= fp_prism(pocket, PANEL_RECESS - 0.15, PANEL_BACK)
    # countersunk screws through the ledge into the shell flange
    for x, v in bezel_screw_points():
        bez -= fp_prism(Pos(x, v) * Circle(M3_CLEAR / 2), PANEL_BACK - 1, BEZEL_D + 1)
        cone = Cone(M3_CLEAR / 2, 3.4, 1.8, align=(C, C, MIN))
        bez -= FPL * Pos(x, v, -(PANEL_BACK + 1.8)) * cone
    return bez


# ============================================================================
# PART: FRONT PANEL (camera)
# ============================================================================
def cam_hole_points():
    h = CAM_HOLE_PITCH / 2
    return [(sx * h, LENS_V + sv * h) for sx in (-1, 1) for sv in (-1, 1)]


def cam_arm_profile():
    """Cross-section of the right-hand spring arm as (u, h) points: u = distance from
    the lens axis, h = height above the panel's back face."""
    half, f, t = CAM_BOARD / 2, CAM_ARM_FILLET, CAM_ARM_T
    ui = half + CAM_ARM_GAP                          # inner face
    uo = ui + t                                      # outer face
    tan_c = tan(radians(CAM_HOOK_ANGLE))
    back = CAM_STANDOFF_H + CAM_PCB_T                # back face of the PCB
    h_c = back + 0.1 - CAM_ARM_GAP * tan_c           # catch starts here (0.1 mm free play)
    h_tip = h_c + CAM_HOOK * tan_c                   # hook tip
    h_flat = h_tip + 0.3
    du1 = CAM_HOOK + 0.45                            # steep lead-in (30 deg off the push axis)
    du2 = max(t - 0.45 - 0.4, 0.0)                   # then 45 deg out to a 0.4 mm flat top
    h1 = h_flat + du1 * tan(radians(60.0))
    h_top = h1 + du2

    def arc(cx, a0, a1, n=8):
        return [(cx + f * cos(radians(a0 + (a1 - a0) * i / n)),
                 f + f * sin(radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]

    pts = [(ui - f, -0.01)] + arc(ui - f, -90, 0)            # root fillet, PCB side
    pts += [(ui, h_c), (ui - CAM_HOOK, h_tip), (ui - CAM_HOOK, h_flat),
            (ui + 0.45, h1), (ui + 0.45 + du2, h_top), (uo, h_top)]
    pts += arc(uo + f, 180, 270) + [(uo + f, -0.01)]         # root fillet, outer side
    return pts, {"ui": ui, "uo": uo, "h_c": h_c, "h_tip": h_tip, "h_flat": h_flat, "h_top": h_top}


def camera_snap_mount():
    """Screwless camera mount on the back of the panel.

    Four corner guides centre the board over the standoffs; two spring arms (left and
    right) click over its back face; a rigid rib behind each arm limits how far it can
    be bent.  Everything grows straight up from the panel's back face, so it prints
    without supports with the panel face-down."""
    half = CAM_BOARD / 2
    g = CAM_GUIDE_FIT
    seat = CAM_STANDOFF_H                            # front face of the PCB
    back = seat + CAM_PCB_T
    inset = (CAM_BOARD - CAM_HOLE_PITCH) / 2         # hole centre -> PCB edge

    def rect(x0, x1, v0, v1):                        # sketch, coordinates relative to the lens
        return Pos((x0 + x1) / 2, LENS_V + (v0 + v1) / 2) * Rectangle(abs(x1 - x0), abs(v1 - v0))

    def up(sketch, h):                               # extrude from the panel back to height h
        return fp_prism(sketch, PANEL_BACK - 0.01, PANEL_BACK + h)

    # --- corner guides -----------------------------------------------------
    h_cham = back - 0.3                              # guides are vertical up to here ...
    wall = 1.6
    h_guide = h_cham + wall                          # ... then funnel outwards at 45 deg
    mount = None
    for sx in (-1, 1):
        for sv in (-1, 1):
            wv = 1.2 if sv > 0 else wall             # top legs are thinner: bezel window is close
            ox, ov = half + g + wall, half + g + wv  # outer faces
            leg = 6.0 if sv > 0 else 5.5             # bottom legs stop short of the ribbon connector
            block = up(rect(sx * (half - inset), sx * ox, sv * (half - inset), sv * ov), seat)
            side = up(rect(sx * (half + g), sx * ox, sv * (half - 6.0), sv * ov), h_guide)
            end = up(rect(sx * (half - leg), sx * ox, sv * (half + g), sv * ov), h_guide)
            for s in (block, side, end):
                mount = s if mount is None else mount + s
    # 45 deg lead-in on the inside of the guides
    a, b = half + g, half + g + wall + 0.02
    funnel = loft([FP.offset(-(PANEL_BACK + h_cham)) * Pos(0, LENS_V) * Rectangle(2 * a, 2 * a),
                   FP.offset(-(PANEL_BACK + h_guide + 0.02)) * Pos(0, LENS_V) * Rectangle(2 * b, 2 * b)])
    mount -= funnel

    # --- spring arms + stop ribs ---------------------------------------------
    # sketch plane: local x = case X, local y = height above the panel back
    arm_plane = Plane(origin=FP.from_local_coords((0, LENS_V, -PANEL_BACK)),
                      x_dir=FP.x_dir, z_dir=FP.y_dir)
    pts, d = cam_arm_profile()
    us = d["uo"] + CAM_STOP_GAP                      # face of the stop rib
    rib = [(us, -0.01), (us, d["h_flat"]), (us + 1.6, d["h_flat"]), (us + 7.0, -0.01)]
    for s in (-1, 1):
        prof = Polygon(*[(s * u, h) for u, h in pts], align=None)
        mount += extrude(arm_plane * prof, amount=CAM_ARM_W / 2, both=True)
        prof = Polygon(*[(s * u, h) for u, h in rib], align=None)
        mount += extrude(arm_plane * prof, amount=2.0, both=True)
    return mount


def make_panel():
    pan = fp_prism(panel_sketch(), PANEL_RECESS, PANEL_BACK)
    for s in (-1, 1):
        tab = Pos(s * TAB_X, V_TOP + TAB_H / 2 - 0.5) * Rectangle(TAB_W, TAB_H + 1.0)
        pan += fp_prism(tab, PANEL_RECESS, PANEL_BACK)
    pan = pan & (Pos(0, 0, BASE_H) * Box(600, 600, 600, align=(C, C, MIN)))

    # lens hole, chamfered on the outside
    pan -= fp_prism(Pos(0, LENS_V) * Circle(LENS_HOLE_D / 2), PANEL_RECESS - 1, PANEL_BACK + 1)
    pan -= FPL * Pos(0, LENS_V, -PANEL_RECESS - 0.8) * Cone(
        LENS_HOLE_D / 2, LENS_HOLE_D / 2 + 0.8, 0.81, align=(C, C, MIN))

    # vent slots: 2 columns x 3 rows
    for row in range(3):
        for s in (-1, 1):
            slot = Pos(s * 20.0, 4.6 + row * 4.3) * SlotOverall(31, 2.6)
            pan -= fp_prism(slot, PANEL_RECESS - 1, PANEL_BACK + 1)

    # camera standoffs on the back
    for x, v in cam_hole_points():
        pan += fp_prism(Pos(x, v) * Circle(CAM_STANDOFF_D / 2 + 1.2), PANEL_BACK - 0.01, PANEL_BACK + 1.5)
        pan += fp_prism(Pos(x, v) * Circle(CAM_STANDOFF_D / 2), PANEL_BACK - 0.01, PANEL_BACK + CAM_STANDOFF_H)
    if CAM_SNAP:
        pan += camera_snap_mount()
    # pilot holes stay, so the camera can still be screwed down if an arm ever breaks
    for x, v in cam_hole_points():
        pan -= fp_prism(Pos(x, v) * Circle(CAM_SCREW_PILOT / 2),
                        PANEL_BACK + CAM_STANDOFF_H - 6.0, PANEL_BACK + CAM_STANDOFF_H + 1)
    return pan


# ============================================================================
# REFERENCE MODELS (fit checking and the preview only - not printed)
# ============================================================================
def make_pi(pi):
    def blk(x0, x1, y0, y1, z0, z1):          # box given in Pi board coordinates
        (cx0, cy0), (cx1, cy1) = pi_xy(x0, y0), pi_xy(x1, y1)
        return box_between(min(cx0, cx1), max(cx0, cx1), min(cy0, cy1), max(cy0, cy1),
                           PI_TOP + z0, PI_TOP + z1)
    parts = [blk(0, PI_L, 0, PI_W, -PI_T, 0)]                        # PCB
    for yp in pi["usb"]:                                             # USB-A stacks
        parts.append(blk(PI_L - 14.4, PI_L + 3.0, yp - 6.6, yp + 6.6, 0, 16.0))
    eth, usbc, av = pi["eth"], pi["usbc"], pi["av"]
    parts.append(blk(PI_L - 18.2, PI_L + 3.0, eth - 8.0, eth + 8.0, 0, 13.5))       # Ethernet
    parts.append(blk(usbc - 4.5, usbc + 4.5, -1.6, 6.0, 0, 3.2))    # USB-C
    for xp in pi["hdmi"]:
        parts.append(blk(xp - 3.3, xp + 3.3, -1.6, 6.0, 0, pi["hdmi_h"]))   # micro-HDMI
    if av is not None:
        parts.append(blk(av - 3.0, av + 3.0, -2.7, 12.0, 0, 6.0))   # AV jack
    else:                                                            # a Pi 5's two camera sockets
        for xp in (48.7, 54.9):
            parts.append(blk(xp - 1.6, xp + 1.6, 0.7, 16.2, 0, 4.1))
        parts.append(blk(0.4, 3.0, 16.1, 20.8, 0, 4.1))             # and its power button, on the
        parts.append(blk(-0.45, 0.4, 17.4, 19.5, 0.6, 2.7))         # microSD end (measured off the drawing)
    parts.append(blk(7.2, 57.8, 50.0, 55.0, 0, 8.5))                # GPIO header
    sd_y, sd_out = pi["sd"]
    parts.append(blk(-sd_out, 12.0, sd_y - 6.0, sd_y + 6.0, -PI_T - 1.5, -PI_T))   # microSD + card
    return union(parts)


def make_camera():
    """InnoMaker CAM-OV5647: 39 mm PCB, 20 mm holder with 22 mm-pitch ears,
    ~15 mm thread tower ending ~13.5 mm above the PCB, 14 mm lens ending ~22.5 mm."""
    d_pcb = PANEL_BACK + CAM_STANDOFF_H            # depth of the PCB's front face
    at = Pos(0, LENS_V)
    pcb = fp_prism(at * Rectangle(CAM_BOARD, CAM_BOARD), d_pcb, d_pcb + CAM_PCB_T)
    base = fp_prism(at * Rectangle(20, 20), d_pcb - 6, d_pcb)
    ears = fp_prism(at * Rectangle(27, 5), d_pcb - 6, d_pcb)
    tower = fp_prism(at * Circle(7.5), d_pcb - 13.5, d_pcb - 6)
    lens = fp_prism(at * Circle(7.0), d_pcb - 22.5, d_pcb - 13.5)
    conn = fp_prism(Pos(0, LENS_V - 14.5) * Rectangle(21.5, 7.5), d_pcb + CAM_PCB_T, d_pcb + CAM_PCB_T + 3.0)
    return union([pcb, base, ears, tower, lens, conn])


def make_button():
    """Generic 12 mm momentary push button: 15 mm bezel outside, M12 body,
    14 mm hex nut inside, ~27 mm behind the outer wall face incl. terminals."""
    yo = D / 2
    head = cyl_y(SWITCH_X, SWITCH_Z, 7.5, yo, yo + 2.5)
    body = cyl_y(SWITCH_X, SWITCH_Z, 5.9, yo - 21.0, yo)
    nut = cyl_y(SWITCH_X, SWITCH_Z, 8.1, yo - WALL - 3.0, yo - WALL)   # across corners
    pins = cyl_y(SWITCH_X, SWITCH_Z, 4.0, yo - 27.0, yo - 21.0)
    return union([head, body, nut, pins])


def make_fan():
    """30 mm fan snapped against the collar (frame and hub only)."""
    z1 = H - TOP_T - FAN_GAP                       # face against the collar
    z0 = z1 - FAN_T
    frame = RectangleRounded(FAN_SIZE, FAN_SIZE, 2.5) - Circle(FAN_SIZE / 2 - 1.0)
    return union([Pos(FAN_X, FAN_Y, z0) * extrude(frame, FAN_T),
                  Pos(FAN_X, FAN_Y, z0 + 0.5) * Cylinder(8.0, FAN_T - 1.0, align=(C, C, MIN))])


# ============================================================================
# BUILD + EXPORT
# ============================================================================
def to_print_orientation(parts):
    """Lay each part on the bed the way it should be printed."""
    inv = FPL.inverse()
    shell = Pos(0, 0, H) * Rot(180, 0, 0) * parts["shell"]                 # top face down
    bezel = Pos(0, 0, BEZEL_D) * (inv * parts["bezel"])                    # back face down
    panel = Pos(0, 0, -PANEL_RECESS) * Rot(180, 0, 0) * (inv * parts["front_panel"])  # face down
    return {"base": parts["base"], "shell": shell, "bezel": bezel, "front_panel": panel}


def build(model):
    """Every part of the case for one board (4 or 5), where it sits in the assembled case."""
    pi = PI_BOARDS[model]
    F = outer_wedge()
    return {
        "base": make_base(pi),
        "shell": make_shell(F, pi),
        "bezel": make_bezel(F),
        "front_panel": make_panel(),
    }


COLORS = {"base": (0.13, 0.13, 0.14), "shell": (0.13, 0.13, 0.14),
          "bezel": (0.85, 0.27, 0.22), "front_panel": (0.0, 0.55, 0.52)}
PER_BOARD = ("base", "shell")       # cut for one board; every other part fits both


def report(name, shape):
    bb = shape.bounding_box()
    print(f"{name:14s} {bb.size.X:6.1f} x {bb.size.Y:6.1f} x {bb.size.Z:5.1f} mm  "
          f"zmin={bb.min.Z:+.3f}  vol={shape.volume / 1000:6.1f} cm3  valid={shape.is_valid}")


def main():
    out = Path(__file__).resolve().parent
    (out / "stl").mkdir(exist_ok=True)
    (out / "step").mkdir(exist_ok=True)

    for n, model in enumerate(PI_BOARDS):
        tag = f"pi{model}"
        parts = build(model)
        printable = to_print_orientation(parts)

        # the base and the shell once for each board, the other parts once
        for name, shape in printable.items():
            if name not in PER_BOARD and n > 0:
                continue
            fname = f"{name}_{tag}" if name in PER_BOARD else name
            export_stl(shape, str(out / "stl" / f"{fname}.stl"), tolerance=0.01, angular_tolerance=0.1)
            report(fname, shape)

        # the fan mount alone, the same way up as the shell (the same for both boards)
        if FAN_HOLE_PITCH > 0 and n == 0:
            test = Pos(-FAN_X, FAN_Y, H) * Rot(180, 0, 0) * make_fan_test(parts["shell"])
            export_stl(test, str(out / "stl" / "fan_mount_test.stl"), tolerance=0.01, angular_tolerance=0.1)
            report("fan_mount_test", test)
            test.label = "fan_mount_test"
            test.color = Color(*COLORS["shell"])
            mesher = Mesher()
            mesher.add_shape(test, linear_deflection=0.01, angular_deflection=0.1, part_number="fan_mount_test")
            mesher.write(str(out / "fan_mount_test.3mf"))

        # one 3MF for each board, with all four parts laid out on a plate
        layout = {"base": (-60, 55), "shell": (60, 55), "bezel": (-60, -55), "front_panel": (60, -50)}
        mesher = Mesher()
        for name, shape in printable.items():
            bb = shape.bounding_box()
            cx, cy = (bb.min.X + bb.max.X) / 2, (bb.min.Y + bb.max.Y) / 2
            placed = Pos(layout[name][0] - cx, layout[name][1] - cy, 0) * shape
            placed.label = name
            placed.color = Color(*COLORS[name])
            mesher.add_shape(placed, linear_deflection=0.01, angular_deflection=0.1, part_number=name)
        mesher.write(str(out / f"arcade_wedge_case_{tag}_plate.3mf"))

        # assembled STEP (for editing in Fusion / FreeCAD / Onshape) + reference Pi
        kids = []
        for name, shape in parts.items():
            s = shape
            s.label = name
            s.color = Color(*COLORS[name])
            kids.append(s)
        refs = [(f"ref_raspberry_pi_{model}", make_pi(PI_BOARDS[model]), (0.1, 0.5, 0.2)),
                ("ref_camera", make_camera(), (0.1, 0.4, 0.2))]
        if SWITCH_HOLE_D > 0:
            refs.append(("ref_power_button", make_button(), (0.75, 0.75, 0.78)))
        if FAN_HOLE_PITCH > 0:
            refs.append(("ref_fan", make_fan(), (0.2, 0.2, 0.22)))
        for name, shape, col in refs:
            shape.label = name
            shape.color = Color(*col)
            kids.append(shape)
        export_step(Compound(children=kids, label=f"arcade_wedge_case_{tag}"),
                    str(out / "step" / f"arcade_wedge_case_{tag}_assembly.step"))
    print("written to", out)


if __name__ == "__main__":
    main()
