# /// script
# requires-python = ">=3.10"
# dependencies = ["build123d"]
# ///
"""
16-BIT MINI - Raspberry Pi 4 Model B or Raspberry Pi 5 case, with or without an
M12 camera (parametric CAD source).

Regenerate every output file with:

    uv run mini16_case.py

The two boards have their sockets in different places, so the base and the body are
written once for each (base_pi4, body_pi4, base_pi5, body_pi5).  Every other part fits
both.

Two versions share every part except the front panel:

    with camera     front_panel_camera   lens hole + snap-in camera mount
    without camera  front_panel_blank    plain panel

Printed parts (all print without supports):
    base           cream     tray with Pi standoffs, back ports, 4 screw points, microSD chute
    body           cream     lower shell, printed upside-down (deck on the bed)
    top            cream     raised rear section with vents + fan mount, printed upside-down
    front_panel_*  purple    slides into rails behind the front window, printed face-down
    inlay_ring     lavender  outline on the front deck, pressed into a groove
    accent (x2)    lavender  the two shoulder blocks, pressed into pockets

Coordinate frame of the assembled case (mm):
    X  left -> right as you look at the front      (case is centred, +/-57.5)
    Y  front (-50) -> back (+50)
    Z  up, 0 = underside of the base
"""
import sys
from math import atan2, cos, degrees, radians, sin, tan
from pathlib import Path

from build123d import *

C, MIN, MAX = Align.CENTER, Align.MIN, Align.MAX

# ============================================================================
# PARAMETERS
# ============================================================================

# ---- envelope (concept render: approx 115 W x 100 D x 60 H) ----------------
# The camera board is 39 mm square and needs room under it for its ribbon, so the
# front deck has to be 52 mm high; the concept's 60 mm total became 66.
W, D = 115.0, 100.0
H_BASE = 20.0            # seam between base and body
H_DECK = 52.0            # top of the body = the low front deck
H_TOP = 66.0             # top of the raised rear section
R = 6.0                  # vertical corner radius
WALL = 2.4
FLOOR = 2.4
TOP_T = 2.4
DECK_CH = 4.0            # bevel around the top of the body
BASE_CH = 1.2            # bevel around the underside
SEAM_CH = 0.5            # the two bevels that make the groove at the seam
FIT = 0.25               # generic sliding clearance between printed parts
LAP_T, LAP_H, LAP_GAP = 1.1, 2.0, 0.2   # lip on the base that the body drops over

# ---- raised rear section ("top") -------------------------------------------
SHOULDER = 6.0           # how far the top sits in from the sides and back
HUMP_Y0 = -8.0           # front foot of the ramp
HUMP_R = 4.0             # vertical corner radius
HUMP_CH = 2.5            # bevel around its top
RAMP_RISER = 2.0         # short vertical step before the ramp starts
RAMP_RUN = 11.0          # depth of the ramp
RIM_IN, RIM_T, RIM_H = 0.4, 1.6, 1.0    # rim under the top that sits in a groove in the deck
BOSS_D = 7.0
HUMP_SCREWS = [(-46.0, 4.0), (46.0, 4.0), (-46.0, 30.0), (46.0, 30.0)]   # posts overlap the side walls
DECK_OPENING = (-40.0, 40.0, -2.0, 40.5)   # x0, x1, y0, y1: hole in the deck under the top

# ---- front window + panel --------------------------------------------------
WIN_W, WIN_H, WIN_R = 65.0, 24.0, 4.5
LENS_Z = 27.5            # height of the lens = centre of the window
WIN_CH = 0.8             # bevel around the outside of the window
PANEL_T = 2.6
PANEL_HW = 38.0          # half-width of the panel
PANEL_Z0, PANEL_Z1 = 5.9, 48.7
PANEL_TOP_CH = 1.9       # clears the bevel inside the top front edge of the body
RAIL_T = 1.6

# ---- deck trim -------------------------------------------------------------
RING_W, RING_D, RING_R = 78.0, 24.0, 5.0   # outline on the front deck
RING_Y = -27.0
RING_LINE, RING_T = 2.4, 1.4               # width of the line / how deep it sits
TRIM_FIT = 0.1                             # press fit for the ring and the accents
AC_X, AC_Z = 9.0, 6.0                      # accent block: how far in from the side / down from the deck
AC_Y0, AC_Y1 = -30.0, -16.0
AC_PROUD = 0.8                             # how far it stands out of the body
AC_WALL = 1.6

# ---- Raspberry Pi 4 Model B and Raspberry Pi 5 (official mechanical drawings)
# Both boards are 85 x 56 mm with the same four holes.  Board coordinates, mm: x from
# the microSD end along the USB-C / HDMI edge, y from that edge.
PI_L, PI_W, PI_T = 85.0, 56.0, 1.5
PI_HOLES = [(3.5, 3.5), (61.5, 3.5), (3.5, 52.5), (61.5, 52.5)]   # 58 x 49
# Where the two differ: socket centres, the height of a micro-HDMI socket, the middle
# of the processor, and the microSD card under the board (the middle of the card in y,
# and how far its end stands out past the board's edge).  The Arcade Wedge's figures.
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

# ---- microSD card: an opening in the right side and a chute to the card ----
# USB and Ethernet sit at the left wall, so the card's end is 23.6 mm inside the
# right side (24.3 on a Pi 5): too deep for a slot and a scoop.  An opening in the right side, split
# by the seam like the front window, leads into a chute in the base: a floor level
# with the bottom of the card's socket and a wall each side, stopping just short of
# the card's end.
SD_SLOT_W = 20.0         # width of the opening and of the chute (0 = no opening)
SD_SLOT_TOP = 25.0       # top of the opening (the seam is at H_BASE)
SD_SLOT_R = 2.5          # corner radius of the opening
SD_SLOT_CH = 0.8         # bevel around its outside
SD_LEDGE_DROP = 1.5      # chute floor: this far below the PCB's underside.  1.5 is level with
                         # the bottom of the card's socket as drawn: a card on it meets the
                         # socket's mouth, and a lower floor leaves it under the mouth
SD_LEDGE_LEAD = 0.8      # 45 deg lead-in on the floor's inner edge, for a card coming out
SD_REACH_GAP = 1.0       # the chute stops this far short of the card's end
SD_CHUTE_T = 1.6         # its side walls

# ---- camera: InnoMaker CAM-OV5647 (M12 lens) -------------------------------
CAM_BOARD = 39.0         # square PCB (InnoMaker manual: 39 x 39 mm, 4x 2.2 mm holes)
CAM_HOLE_PITCH = 34.0    # hole centre spacing, square pattern (measured from the
                         # maker's board photo - check yours with calipers)
CAM_PCB_T = 1.6          # PCB thickness the snap arms are set for (holds 1.0 - 1.9 mm)
CAM_SCREW_PILOT = 1.7    # M2 screws self-tap into the standoffs (optional backup)
CAM_STANDOFF_H = 13.0    # PCB front face -> back of the panel
CAM_STANDOFF_D = 5.5
LENS_HOLE_D = 17.5

# snap-in camera mount (same design as the Arcade Wedge panel)
CAM_ARM_T, CAM_ARM_W = 1.6, 14.0   # spring arm thickness / width
CAM_ARM_GAP = 0.15       # arm face -> PCB edge
CAM_HOOK = 0.55          # how far each hook reaches in from the arm face
CAM_HOOK_ANGLE = 45.0    # catch face, deg from the PCB
CAM_ARM_FILLET = 2.0     # radius where each arm meets the panel
CAM_STOP_GAP = 0.7       # a rigid rib behind each arm stops it being bent further than this
CAM_GUIDE_FIT = 0.3      # corner guides -> PCB edge

# ---- fasteners -------------------------------------------------------------
M3_CLEAR = 3.4
M3_PILOT = 2.8           # M3 screws self-tap into printed plastic
M3_HEAD_D = 6.6          # counterbore for pan heads
BASE_SCREW_Z = 7.5
PAD_T = 5.4              # wall thickness where a base screw goes through
BASE_CBORE = 3.0         # pan heads sit recessed
TAB_T, TAB_W = 5.0, 10.0  # body tabs that the base screws thread into
# (wall, position along it): 2 in front as on the concept, 1 at the back, 1 on the left
BASE_SCREWS = [("front", -46.0), ("front", 46.0), ("back", 45.0), ("left", -26.0)]
FOOT_D, FOOT_RECESS = 12.4, 0.8      # stick-on 12 mm rubber feet

# ---- power button: 12 mm momentary push button in the back wall ------------
SWITCH_HOLE_D = 12.4     # hole for an M12-thread panel button (0 = no hole)
SWITCH_X = 30.0          # right-hand side as seen from the front
SWITCH_Z = 37.0

# ---- vents -----------------------------------------------------------------
VENT_N, VENT_PITCH, VENT_W, VENT_L, VENT_Y = 11, 8.0, 3.5, 26.0, 22.0   # top
SIDE_VENT_Y = [8.0, 15.0, 22.0, 29.0, 36.0]
SIDE_VENT_W, SIDE_VENT_Z0, SIDE_VENT_Z1 = 3.2, 29.0, 45.0

# ---- fan: CanaKit Raspberry Pi Fan (RSP-FAN, 30 x 30 mm) -------------------
# snaps onto a collar under the top vents and blows down onto the SoC
FAN_SIZE = 30.0          # square frame
FAN_T = 7.0              # frame thickness of the reference model
FAN_T_MIN, FAN_T_MAX = 7.0, 7.6   # range of fan thickness the arms hold firmly
FAN_HOLE_PITCH = 24.0    # optional screw holes (standard 30 mm fan spacing; 0 = no fan mount)
FAN_GAP = 8.0            # collar height = air gap between the vents and the fan
FAN_PILOT_EXTRA = 0.9    # pilot holes continue this far into the top (leaves 1.5 mm skin)
FAN_FIT = 0.2            # side clearance around the fan frame
FAN_ARM_T, FAN_ARM_W = 1.6, 14.0  # spring arm thickness / width
FAN_ARM_FILLET = 2.0     # radius where each arm meets the top
FAN_CATCH_ANGLE = 60.0   # catch face, deg from the fan face
FAN_STOP_GAP = 0.5       # rigid rib behind each arm
FAN_LIP_T = 1.6
FAN_X, FAN_Y = 0.0, VENT_Y   # fan centre; FAN_X must be a multiple of VENT_PITCH so
                             # the four screw holes land between the vent slots

# ============================================================================
# DERIVED GEOMETRY
# ============================================================================
HUMP_HW = W / 2 - SHOULDER
HUMP_Y1 = D / 2 - SHOULDER
RAMP_Z0 = H_DECK + RAMP_RISER
RAMP_A = atan2(H_TOP - RAMP_Z0, RAMP_RUN)        # ramp angle above horizontal
PANEL_BACK = PANEL_T                             # depth of the panel's back face
Y_WALL_IN = -D / 2 + WALL                        # inner face of the front wall
BODY_Z0 = H_BASE + LAP_H + LAP_GAP + 0.1         # where the body's inside features start

# plane of the panel's front face: local x = X, local y = Z, local z = outward (-Y)
FP = Plane(origin=(0, Y_WALL_IN, 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0))
FPL = FP.location

# Pi placement: rotated 180 deg so USB/Ethernet exit the LEFT side and
# USB-C / HDMI (and a Pi 4's audio) exit the BACK.  case = (PI_X0 - x_pi, PI_Y0 - y_pi)
PI_X0 = (-W / 2 + USB_FACE_INSET + PI_USB_OVERHANG) + PI_L
PI_Y0 = D / 2 - PORT_EDGE_INSET
PI_Z = FLOOR + POST_H            # underside of the PCB
PI_TOP = PI_Z + PI_T             # top of the PCB (port heights are from here)
SD_LEDGE_Z = PI_Z - SD_LEDGE_DROP   # top of the chute's floor = bottom of the opening


def pi_xy(x, y):
    return (PI_X0 - x, PI_Y0 - y)


def sd_y(pi):
    """Middle of the microSD card, in case Y."""
    return PI_Y0 - pi["sd"][0]


def sd_end_x(pi):
    """The card's end, in case X: it stands out past the board's edge."""
    return PI_X0 + pi["sd"][1]


def left_openings(pi):
    """The three openings in the left wall as (centre, half-width, socket height), in
    board y: from the back of the case to the front."""
    return sorted([(y, USB_HALF, 16.0) for y in pi["usb"]] + [(pi["eth"], ETH_HALF, 13.5)])


# Along the USB / Ethernet sockets the left wall belongs to the body, not the base:
# the base wall stops just under the sockets there, so the Pi can be laid flat on its
# posts and slid back into the HDMI / USB-C / audio openings without tilting.
PORT_SILL = PI_TOP - 0.5                              # top of the low base wall


def port_span(pi):
    """(front end, back end, dividers) of the low stretch of the left wall, in case Y.
    It starts 6 mm in front of the front opening and ends at the back edge of the back
    one; each divider is the strip of wall between two openings, (y0, y1)."""
    ops = left_openings(pi)
    y_front, half_front, _ = ops[-1]
    y_back, half_back, _ = ops[0]
    dividers = tuple((PI_Y0 - yf + hf, PI_Y0 - yb - hb)
                     for (yb, hb, _), (yf, hf, _) in zip(ops, ops[1:]))
    return PI_Y0 - y_front - half_front - 6.0, PI_Y0 - y_back + half_back, dividers


# ============================================================================
# HELPERS
# ============================================================================
def outline(inset=0.0):
    """Footprint of the case, `inset` mm inside the outer wall."""
    return RectangleRounded(W - 2 * inset, D - 2 * inset, R - inset)


def hump_fp(inset=0.0):
    """Footprint of the raised rear section."""
    return Pos(0, (HUMP_Y0 + HUMP_Y1) / 2) * RectangleRounded(
        2 * HUMP_HW - 2 * inset, HUMP_Y1 - HUMP_Y0 - 2 * inset, HUMP_R - inset)


def ring_sketch(grow=0.0):
    """The outline on the front deck (grow > 0 gives the groove it sits in)."""
    outer = RectangleRounded(RING_W + 2 * grow, RING_D + 2 * grow, RING_R + grow)
    inner = RectangleRounded(RING_W - 2 * RING_LINE - 2 * grow, RING_D - 2 * RING_LINE - 2 * grow,
                             RING_R - RING_LINE - grow)
    return Pos(0, RING_Y) * (outer - inner)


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


def cyl_x(y, z, r, x0, x1):
    """Cylinder with its axis along X."""
    return Pos((x0 + x1) / 2, y, z) * Rot(0, 90, 0) * Cylinder(r, abs(x1 - x0))


def union(shapes):
    out = shapes[0]
    for s in shapes[1:]:
        out = out + s
    return out


def fillet_arc(cx, f, a0, a1, n=8):
    """Points of a root fillet of radius f, as (u, h) with h measured from the root."""
    return [(cx + f * cos(radians(a0 + (a1 - a0) * i / n)),
             f + f * sin(radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


# ============================================================================
# SHARED CUTTERS (applied to both base and body: the seam splits them)
# ============================================================================
def port_cutters(pi):
    cuts = []
    yb0, yb1 = D / 2 - WALL - 1.0, D / 2 + 1.0          # through the back wall
    # USB-C power (centre 11.2 from the SD end, 3.2 tall)
    x, _ = pi_xy(pi["usbc"], 0)
    cuts.append(box_between(x - 6.5, x + 6.5, yb0, yb1, PI_TOP + 1.6 - 3.6, PI_TOP + 1.6 + 3.6))
    # 2x micro-HDMI: 2.5 mm of room above and below the socket, 3.0 tall on a Pi 4,
    # 3.4 on a Pi 5
    zh = PI_TOP + pi["hdmi_h"] / 2
    hh = 4.0 + (pi["hdmi_h"] - 3.0) / 2
    for xp in pi["hdmi"]:
        x, _ = pi_xy(xp, 0)
        cuts.append(box_between(x - 5.8, x + 5.8, yb0, yb1, zh - hh, zh + hh))
    # 3.5 mm AV jack (barrel centre 3.0 above the PCB): a Pi 4 has one
    if pi["av"] is not None:
        x, _ = pi_xy(pi["av"], 0)
        cuts.append(cyl_y(x, PI_TOP + 3.0, 4.5, yb0, yb1))

    xl0, xl1 = -W / 2 - 1.0, -W / 2 + WALL + 1.0        # through the left wall
    zlo = PI_TOP - 0.5
    # 2x dual USB-A (16 tall) and Ethernet (13.5 tall)
    for yp, half, h in left_openings(pi):
        _, y = pi_xy(0, yp)
        cuts.append(box_between(xl0, xl1, y - half, y + half, zlo, PI_TOP + h + 0.6))
    return cuts


def window_cutter():
    """The front window, bevelled on the outside.  Its bottom corners are in the base
    and the rest is in the body, so neither part has to bridge across it."""
    sk = Pos(0, LENS_Z) * RectangleRounded(WIN_W, WIN_H, WIN_R)
    cut = fp_prism(sk, -(WALL + 1.0), 0.5)
    big = Pos(0, LENS_Z) * RectangleRounded(WIN_W + 2 * WIN_CH, WIN_H + 2 * WIN_CH, WIN_R + WIN_CH)
    cut += loft([FP.offset(WALL + 0.01) * big, FP.offset(WALL - WIN_CH) * sk])
    return cut


def sd_cutter(pi):
    """The microSD opening in the right side, bevelled on the outside.  Its top is in
    the body and the rest in the base, so each half is a notch open at the seam."""
    h = SD_SLOT_TOP - SD_LEDGE_Z
    at = Pos(sd_y(pi), SD_LEDGE_Z + h / 2)
    sk = at * RectangleRounded(SD_SLOT_W, h, SD_SLOT_R)
    cut = extrude(Plane.YZ.offset(W / 2 - WALL - 1.0) * sk, amount=WALL + 2.0)
    big = at * RectangleRounded(SD_SLOT_W + 2 * SD_SLOT_CH, h + 2 * SD_SLOT_CH, SD_SLOT_R + SD_SLOT_CH)
    cut += loft([Plane.YZ.offset(W / 2 + 0.01) * big, Plane.YZ.offset(W / 2 - SD_SLOT_CH) * sk])
    return cut


def sd_chute(pi):
    """The chute in the base from the opening to the card: a floor for the card to slide
    in on, and a wall each side so it cannot slip off into the case."""
    y = sd_y(pi)
    x0, x1 = sd_end_x(pi) + SD_REACH_GAP, W / 2 - WALL + 0.5
    hw = SD_SLOT_W / 2
    lead = SD_LEDGE_LEAD
    prof = Polygon((x0, FLOOR - 0.01), (x1, FLOOR - 0.01), (x1, SD_LEDGE_Z), (x0 + lead, SD_LEDGE_Z),
                   (x0, SD_LEDGE_Z - lead), align=None)
    chute = extrude(Plane.XZ.offset(-y) * prof, amount=hw + SD_CHUTE_T, both=True)
    for s in (-1, 1):
        chute += box_between(x0, x1, y + s * hw, y + s * (hw + SD_CHUTE_T), FLOOR - 0.01, H_BASE)
    return chute


def tab_solid(wall, pos):
    """A body tab that hangs down inside the base and takes one base screw.  It grows
    out of the body wall at 45 deg, so it prints with the body upside-down."""
    u0 = PAD_T + FIT                     # face toward the base wall (u = distance in from outside)
    u1 = u0 + TAB_T
    ub = 1.0                             # buried in the body wall
    pts = [(u0, FLOOR + 0.4), (u1, FLOOR + 0.4), (u1, H_BASE + 3.0),
           (ub, H_BASE + 3.0 + (u1 - ub)), (ub, BODY_Z0), (u0, BODY_Z0)]
    if wall == "front":
        prof = Polygon(*[(-D / 2 + u, z) for u, z in pts], align=None)
        return extrude(Plane.YZ.offset(pos) * prof, amount=TAB_W / 2, both=True)
    if wall == "back":
        prof = Polygon(*[(D / 2 - u, z) for u, z in pts], align=None)
        return extrude(Plane.YZ.offset(pos) * prof, amount=TAB_W / 2, both=True)
    prof = Polygon(*[(-W / 2 + u, z) for u, z in pts], align=None)       # left
    return extrude(Plane.XZ.offset(-pos) * prof, amount=TAB_W / 2, both=True)


def screw_cyl(wall, pos, r, u0, u1):
    """Cylinder along a base screw, from depth u0 to u1 (measured in from the outside)."""
    if wall == "front":
        return cyl_y(pos, BASE_SCREW_Z, r, -D / 2 + u0, -D / 2 + u1)
    if wall == "back":
        return cyl_y(pos, BASE_SCREW_Z, r, D / 2 - u1, D / 2 - u0)
    return cyl_x(pos, BASE_SCREW_Z, r, -W / 2 + u0, -W / 2 + u1)


# ============================================================================
# PART: BASE
# ============================================================================
def make_base(pi):
    base = extrude(outline(), H_BASE)
    base = chamfer(base.edges().group_by(Axis.Z)[0], BASE_CH)
    base = chamfer(base.edges().group_by(Axis.Z)[-1], SEAM_CH)
    base -= Pos(0, 0, FLOOR) * extrude(outline(WALL), H_BASE)

    # lip the body drops over (inner half of the wall, with a lead-in)
    lip = Pos(0, 0, H_BASE - 0.01) * extrude(outline(WALL - LAP_T), LAP_H + 0.01)
    lip = chamfer(lip.edges().group_by(Axis.Z)[-1], 0.4)
    base += lip - Pos(0, 0, H_BASE - 1) * extrude(outline(WALL), LAP_H + 2)

    # Pi standoffs
    for hx, hy in PI_HOLES:
        x, y = pi_xy(hx, hy)
        base += Pos(x, y, FLOOR - 0.01) * Cylinder(POST_D / 2, POST_H + 0.01, align=(C, C, MIN))
        base -= Pos(x, y, PI_Z - 5.5) * Cylinder(PI_SCREW_PILOT / 2, 5.6, align=(C, C, MIN))

    # thickened wall pads where the four base screws go
    for wall, pos in BASE_SCREWS:
        a, b = pos - TAB_W / 2 - 1.0, pos + TAB_W / 2 + 1.0
        if wall == "front":
            base += box_between(a, b, -D / 2 + WALL - 0.01, -D / 2 + PAD_T, FLOOR - 0.01, H_BASE)
        elif wall == "back":
            base += box_between(a, b, D / 2 - WALL + 0.01, D / 2 - PAD_T, FLOOR - 0.01, H_BASE)
        else:
            base += box_between(-W / 2 + WALL - 0.01, -W / 2 + PAD_T, a, b, FLOOR - 0.01, H_BASE)

    # two rests that carry the bottom edge of the front panel and keep it upright
    for s in (-1, 1):
        x = s * 30.0
        yb = Y_WALL_IN + PANEL_T
        base += box_between(x - 3, x + 3, Y_WALL_IN - 0.01, yb + 2.4, FLOOR - 0.01, PANEL_Z0 - 0.1)
        base += box_between(x - 3, x + 3, yb + 0.3, yb + 2.4, FLOOR - 0.01, PANEL_Z0 + 3.0)

    base -= window_cutter()
    for c in port_cutters(pi):
        base -= c
    # low wall along the USB / Ethernet sockets (the body's wall comes down to it)
    port_y0, port_y1, _ = port_span(pi)
    base -= box_between(-W / 2 - 1.0, -W / 2 + WALL + 1.0, port_y0, port_y1, PORT_SILL, H_BASE + LAP_H + 1)
    # microSD card: opening in the right side, and the chute behind it
    if SD_SLOT_W > 0:
        base -= sd_cutter(pi)
        base += sd_chute(pi)

    # screws: clearance hole + recess for the pan head
    for wall, pos in BASE_SCREWS:
        base -= screw_cyl(wall, pos, M3_CLEAR / 2, -1.0, PAD_T + 1.0)
        base -= screw_cyl(wall, pos, M3_HEAD_D / 2, -1.0, BASE_CBORE)

    # recesses for stick-on feet
    for fx in (-W / 2 + 14, W / 2 - 14):
        for fy in (-D / 2 + 14, D / 2 - 14):
            base -= Pos(fx, fy, -0.01) * Cylinder(FOOT_D / 2, FOOT_RECESS + 0.01, align=(C, C, MIN))

    # intake slots under the SoC
    cx, cy = pi_xy(*pi["soc"])
    for i in range(-2, 3):
        base -= Pos(cx + i * 7.0, cy + 1.5, -1) * extrude(SlotOverall(28, 3.0, rotation=90), FLOOR + 2)
    return base


# ============================================================================
# PART: BODY
# ============================================================================
def body_outer():
    s = Pos(0, 0, H_BASE) * extrude(outline(), H_DECK - H_BASE)
    s = chamfer(s.edges().group_by(Axis.Z)[-1], DECK_CH)
    return chamfer(s.edges().group_by(Axis.Z)[0], SEAM_CH)


def body_inner():
    s = Pos(0, 0, H_BASE - 1) * extrude(outline(WALL), H_DECK - TOP_T - H_BASE + 1)
    # bevel that keeps the wall the same thickness behind the outer bevel
    return chamfer(s.edges().group_by(Axis.Z)[-1], DECK_CH - 0.586 * WALL)


def accent_boxes(s):
    """(housing, pocket) for the accent block on side s (-1 left, +1 right)."""
    g = TRIM_FIT
    xi = W / 2 - AC_X - g                # inner face of the pocket
    zf = H_DECK - AC_Z - g               # floor of the pocket
    housing = box_between(s * (xi - AC_WALL), s * (W / 2 - 0.5), AC_Y0 - g - AC_WALL,
                          AC_Y1 + g + AC_WALL, zf - AC_WALL, H_DECK - 0.5)
    pocket = box_between(s * xi, s * (W / 2 + 5), AC_Y0 - g, AC_Y1 + g, zf, H_DECK + 5)
    return housing, pocket


def make_body(pi):
    outer = body_outer()
    body = outer - body_inner()
    # the outer half of the wall drops over the lip on the base
    body -= Pos(0, 0, H_BASE - 0.01) * extrude(outline(WALL - LAP_T - LAP_GAP), LAP_H + LAP_GAP + 0.01)

    # rails the front panel slides up into (vertical, so they print cleanly upside-down)
    yb = Y_WALL_IN + PANEL_T + FIT                   # back of the panel slot
    for s in (-1, 1):
        xo = s * (PANEL_HW + FIT + 2.0)
        rail = box_between(s * (PANEL_HW + FIT), xo, Y_WALL_IN - 0.5, yb + RAIL_T, BODY_Z0, H_DECK - 1.0)
        rail += box_between(s * (PANEL_HW - 2.0), xo, yb, yb + RAIL_T, BODY_Z0, H_DECK - 1.0)
        body += rail & outer

    # housings behind the two accent pockets
    for s in (-1, 1):
        body += accent_boxes(s)[0] & outer

    # left wall along the USB / Ethernet sockets: hangs down to the low base wall
    port_y0, port_y1, dividers = port_span(pi)
    footprint = extrude(outline(), H_DECK)
    body += box_between(-W / 2, -W / 2 + WALL, port_y0 + FIT, port_y1 - FIT,
                        PORT_SILL + 0.3, BODY_Z0 + 0.5) & footprint
    # the dividers between the openings, thickened so they are not flimsy; they ramp
    # back into the wall at 45 deg (print-friendly)
    x_out, x_wall, x_in = -W / 2 + 1.0, -W / 2 + WALL - 0.5, -W / 2 + WALL + 3.0
    z_bot, z_top = PI_TOP + 0.6, PI_TOP + 16.6
    prof = Polygon((x_out, z_bot), (x_in, z_bot), (x_in, z_top),
                   (x_wall, z_top + (x_in - x_wall)), (x_out, z_top + (x_in - x_wall)), align=None)
    for ya, yb in dividers:
        body += extrude(Plane.XZ.offset(-(ya + yb) / 2) * prof, amount=(yb - ya) / 2, both=True)

    # tabs for the base screws
    for wall, pos in BASE_SCREWS:
        body += tab_solid(wall, pos)
        body -= screw_cyl(wall, pos, M3_PILOT / 2, PAD_T + FIT - 1.0, PAD_T + FIT + TAB_T + 1.0)

    body -= window_cutter()
    for c in port_cutters(pi):
        body -= c
    if SD_SLOT_W > 0:
        body -= sd_cutter(pi)

    # deck: opening under the top, groove for its rim, holes for its four screws
    x0, x1, y0, y1 = DECK_OPENING
    body -= box_between(x0, x1, y0, y1, H_DECK - TOP_T - 1, H_DECK + 1)
    groove = hump_fp(RIM_IN - 0.15) - hump_fp(RIM_IN + RIM_T + 0.15)
    body -= Pos(0, 0, H_DECK - RIM_H - 0.15) * extrude(groove, RIM_H + 1)
    for x, y in HUMP_SCREWS:
        body -= Pos(x, y, H_DECK - TOP_T - 1) * Cylinder(M3_CLEAR / 2, TOP_T + 2, align=(C, C, MIN))

    # deck trim: groove for the outline, pockets for the accent blocks
    body -= Pos(0, 0, H_DECK - RING_T) * extrude(ring_sketch(TRIM_FIT), RING_T + 1)
    for s in (-1, 1):
        body -= accent_boxes(s)[1]

    # side vents (both sides)
    for y in SIDE_VENT_Y:
        sk = Pos(y, (SIDE_VENT_Z0 + SIDE_VENT_Z1) / 2) * SlotOverall(
            SIDE_VENT_Z1 - SIDE_VENT_Z0, SIDE_VENT_W, rotation=90)
        for s in (-1, 1):
            body -= extrude(Plane.YZ.offset(s * (W / 2 - WALL / 2)) * sk, amount=WALL, both=True)

    # power button hole through the back wall
    if SWITCH_HOLE_D > 0:
        body -= cyl_y(SWITCH_X, SWITCH_Z, SWITCH_HOLE_D / 2, D / 2 - WALL - 1.0, D / 2 + 1.0)
    return body


# ============================================================================
# PART: TOP (raised rear section, vents, fan mount)
# ============================================================================
def ramp_cutter(shift=0.0):
    """Half-space in front of / above the ramp, moved `shift` mm into the part."""
    return (Pos(0, HUMP_Y0 + shift * sin(RAMP_A), RAMP_Z0 - shift * cos(RAMP_A))
            * Rot(degrees(RAMP_A), 0, 0) * Box(600, 600, 300, align=(C, C, MIN)))


def hump_outer():
    s = Pos(0, 0, H_DECK) * extrude(hump_fp(), H_TOP - H_DECK)
    s = chamfer(s.edges().group_by(Axis.Z)[-1], HUMP_CH)
    return s - ramp_cutter()


def hump_inner():
    s = Pos(0, 0, H_DECK - 2) * extrude(hump_fp(WALL), H_TOP - TOP_T - H_DECK + 2)
    return s - ramp_cutter(WALL)


def fan_arm_profile():
    """Cross-section of one fan spring arm as (u, h) points: u = distance from the fan
    centre, h = distance below the inner face of the top."""
    half, f, t = FAN_SIZE / 2, FAN_ARM_FILLET, FAN_ARM_T
    ui = half + FAN_FIT                              # inner face
    uo = ui + t                                      # outer face
    tc = tan(radians(FAN_CATCH_ANGLE))
    # the catch presses a FAN_T_MIN fan lightly against the rim and sits a little
    # further out for anything up to FAN_T_MAX
    h_a = FAN_GAP + FAN_T_MIN - (ui - (half - 0.1)) * tc
    h_b = FAN_GAP + FAN_T_MAX + 0.2                  # hook tip
    du = (h_b - h_a) / tc                            # how far the hook reaches in
    h_flat = h_b + 0.3
    du1 = du + 0.45                                  # steep lead-in (30 deg off the push axis)
    du2 = max(t - 0.45 - 0.4, 0.0)                   # then 45 deg out to a 0.4 mm flat end
    h1 = h_flat + du1 * tan(radians(60.0))
    h_end = h1 + du2
    pts = [(ui - f, -0.01)] + fillet_arc(ui - f, f, -90, 0)
    pts += [(ui, h_a), (ui - du, h_b), (ui - du, h_flat), (ui + 0.45, h1),
            (ui + 0.45 + du2, h_end), (uo, h_end)]
    pts += fillet_arc(uo + f, f, 180, 270) + [(uo + f, -0.01)]
    return pts, {"ui": ui, "uo": uo, "du": du, "h_b": h_b, "h_end": h_end}


def fan_mount(outer):
    """Snap-in fan mount under the top vents.

    A square collar seals the gap between the vents and the fan (so the fan pulls
    outside air, not case air).  The fan is pushed against the collar's rim and held
    by two spring arms (front and back); two lips (left and right) locate it.
    Everything grows straight out of the top, so it prints upside-down without supports.

    The arms follow what the broken clip on the Arcade Wedge taught: rounded roots,
    1.6 mm thick, a longer arm that bends less, and a rigid rib behind each one."""
    zc = H_TOP - TOP_T                               # inner face of the top
    zs = zc - FAN_GAP                                # rim the fan sits against
    half = FAN_SIZE / 2
    o = half + 0.5                                   # collar outer half-size
    ui = half + FAN_FIT                              # inner face of arms and lips
    uo = ui + FAN_LIP_T                              # outer face of the lips
    x_slot = 2 * VENT_PITCH - VENT_W / 2             # near edge of the vent slot beside the fan
    y_wall = ui - 0.8                                # collar face behind each arm (0.8 gap)

    bore = Circle(half - 1.0) & Rectangle(2 * (x_slot - 1.25), 2 * (y_wall - 1.2))
    ring = RectangleRounded(2 * o, 2 * o, 2.0) + Rectangle(2 * uo, 12.0) - bore
    for s in (-1, 1):                                # room for the arms to flex
        ring -= Pos(0, s * (y_wall + 5.0)) * Rectangle(FAN_ARM_W + 1.6, 10.0)
    mount = Pos(FAN_X, FAN_Y, zs) * extrude(ring, FAN_GAP + 0.01)

    # left / right lips that locate the fan sideways (chamfered lead-in)
    lip_h = 3.0
    for s in (-1, 1):
        prof = Polygon((FAN_X + s * ui, zs + 0.01), (FAN_X + s * uo, zs + 0.01),
                       (FAN_X + s * uo, zs - lip_h), (FAN_X + s * (ui + 0.8), zs - lip_h),
                       (FAN_X + s * ui, zs - lip_h + 0.8), align=None)
        mount += extrude(Plane.XZ.offset(-FAN_Y) * prof, amount=6.0, both=True)

    # the left / right walls sit beside a vent slot: start them on solid material and
    # flare out at 45 deg so nothing hangs over the slot when printing upside-down
    for s in (-1, 1):
        tri = Polygon((FAN_X + s * x_slot, zc + 0.02), (FAN_X + s * (uo + 1.0), zc + 0.02),
                      (FAN_X + s * (uo + 1.0), zc + 0.02 - (uo + 1.0 - x_slot)), align=None)
        mount -= extrude(Plane.XZ.offset(-FAN_Y) * tri, amount=o + 1, both=True)

    # front / back spring arms, rooted in the top so their whole length can flex,
    # each with a rigid rib behind it that stops it being bent too far
    pts, d = fan_arm_profile()
    us = d["uo"] + FAN_STOP_GAP
    for s in (-1, 1):
        prof = Polygon(*[(FAN_Y + s * u, zc - h) for u, h in pts], align=None)
        mount += extrude(Plane.YZ.offset(FAN_X) * prof, amount=FAN_ARM_W / 2, both=True)
        rib = box_between(FAN_X - 2.0, FAN_X + 2.0, FAN_Y + s * us, FAN_Y + s * (us + 5.0),
                          H_DECK + 0.3, zc + 0.5)
        mount += rib & outer
    return mount


def make_top():
    outer = hump_outer()
    top = outer - hump_inner()

    # top vents
    half_n = (VENT_N - 1) // 2
    for i in range(-half_n, half_n + 1):
        top -= Pos(i * VENT_PITCH, VENT_Y, H_TOP - TOP_T - 1) * extrude(
            SlotOverall(VENT_L, VENT_W, rotation=90), TOP_T + 2)

    # rim that sits in the groove in the deck
    rim = hump_fp(RIM_IN) - hump_fp(RIM_IN + RIM_T)
    top += Pos(0, 0, H_DECK - RIM_H) * extrude(rim, RIM_H + 0.01)

    # four posts the body screws into from underneath
    for x, y in HUMP_SCREWS:
        post = Pos(x, y, H_DECK) * Cylinder(BOSS_D / 2, H_TOP - H_DECK, align=(C, C, MIN))
        top += post & outer
    for x, y in HUMP_SCREWS:
        top -= Pos(x, y, H_DECK - 0.01) * Cylinder(M3_PILOT / 2, 7.0, align=(C, C, MIN))

    # fan mount (added after the vents are cut, so it bridges across the slots)
    if FAN_HOLE_PITCH > 0:
        top += fan_mount(outer)
        h = FAN_HOLE_PITCH / 2
        zs = H_TOP - TOP_T - FAN_GAP
        for sx in (-1, 1):
            for sy in (-1, 1):
                top -= Pos(FAN_X + sx * h, FAN_Y + sy * h, zs - 0.01) * Cylinder(
                    M3_PILOT / 2, FAN_GAP + FAN_PILOT_EXTRA + 0.01, align=(C, C, MIN))
    return top


# ============================================================================
# PART: FRONT PANEL (with or without the camera)
# ============================================================================
def cam_hole_points():
    h = CAM_HOLE_PITCH / 2
    return [(sx * h, LENS_Z + sv * h) for sx in (-1, 1) for sv in (-1, 1)]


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
    pts = [(ui - f, -0.01)] + fillet_arc(ui - f, f, -90, 0)        # root fillet, PCB side
    pts += [(ui, h_c), (ui - CAM_HOOK, h_tip), (ui - CAM_HOOK, h_flat),
            (ui + 0.45, h1), (ui + 0.45 + du2, h_top), (uo, h_top)]
    pts += fillet_arc(uo + f, f, 180, 270) + [(uo + f, -0.01)]     # root fillet, outer side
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
        return Pos((x0 + x1) / 2, LENS_Z + (v0 + v1) / 2) * Rectangle(abs(x1 - x0), abs(v1 - v0))

    def up(sketch, h):                               # extrude from the panel back to height h
        return fp_prism(sketch, PANEL_BACK - 0.01, PANEL_BACK + h)

    # --- corner guides -----------------------------------------------------
    h_cham = back - 0.3                              # guides are vertical up to here ...
    wall = 1.6
    h_guide = h_cham + wall                          # ... then funnel outwards at 45 deg
    mount = None
    for sx in (-1, 1):
        for sv in (-1, 1):
            wv = 1.2 if sv > 0 else wall             # top legs are thinner: the deck is close
            ox, ov = half + g + wall, half + g + wv  # outer faces
            leg = 6.0 if sv > 0 else 5.5             # bottom legs stop short of the ribbon connector
            block = up(rect(sx * (half - inset), sx * ox, sv * (half - inset), sv * ov), seat)
            side = up(rect(sx * (half + g), sx * ox, sv * (half - 6.0), sv * ov), h_guide)
            end = up(rect(sx * (half - leg), sx * ox, sv * (half + g), sv * ov), h_guide)
            for s in (block, side, end):
                mount = s if mount is None else mount + s
    # 45 deg lead-in on the inside of the guides
    a, b = half + g, half + g + wall + 0.02
    funnel = loft([FP.offset(-(PANEL_BACK + h_cham)) * Pos(0, LENS_Z) * Rectangle(2 * a, 2 * a),
                   FP.offset(-(PANEL_BACK + h_guide + 0.02)) * Pos(0, LENS_Z) * Rectangle(2 * b, 2 * b)])
    mount -= funnel

    # --- spring arms + stop ribs ---------------------------------------------
    # sketch plane: local x = case X, local y = height above the panel back
    arm_plane = Plane(origin=FP.from_local_coords((0, LENS_Z, -PANEL_BACK)),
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


def make_panel(camera):
    sk = Pos(0, (PANEL_Z0 + PANEL_Z1) / 2) * Rectangle(2 * PANEL_HW, PANEL_Z1 - PANEL_Z0)
    pan = fp_prism(sk, 0, PANEL_BACK)
    # bevel the top front edge so the panel tucks under the bevel inside the body
    top_front = pan.edges().filter_by(Axis.X).group_by(Axis.Z)[-1].sort_by(Axis.Y)[0]
    pan = chamfer(top_front, PANEL_TOP_CH)
    if not camera:
        return pan

    # lens hole, chamfered on the outside
    pan -= fp_prism(Pos(0, LENS_Z) * Circle(LENS_HOLE_D / 2), -1, PANEL_BACK + 1)
    pan -= FPL * Pos(0, LENS_Z, -0.8) * Cone(
        LENS_HOLE_D / 2, LENS_HOLE_D / 2 + 0.8, 0.81, align=(C, C, MIN))

    # camera standoffs on the back
    for x, v in cam_hole_points():
        pan += fp_prism(Pos(x, v) * Circle(CAM_STANDOFF_D / 2 + 1.2), PANEL_BACK - 0.01, PANEL_BACK + 1.5)
        pan += fp_prism(Pos(x, v) * Circle(CAM_STANDOFF_D / 2), PANEL_BACK - 0.01, PANEL_BACK + CAM_STANDOFF_H)
    pan += camera_snap_mount()
    # pilot holes stay, so the camera can still be screwed down if an arm ever breaks
    for x, v in cam_hole_points():
        pan -= fp_prism(Pos(x, v) * Circle(CAM_SCREW_PILOT / 2),
                        PANEL_BACK + CAM_STANDOFF_H - 6.0, PANEL_BACK + CAM_STANDOFF_H + 1)
    return pan


# ============================================================================
# PARTS: DECK TRIM
# ============================================================================
def make_ring():
    return Pos(0, 0, H_DECK - RING_T) * extrude(ring_sketch(), RING_T)


def make_accent(s=1):
    """Shoulder block on side s.  The left one is the right one turned half a turn,
    so one file printed twice does both."""
    p = AC_PROUD
    x_in, x_w = W / 2 - AC_X, W / 2
    z_f, z_t = H_DECK - AC_Z, H_DECK
    k = p * (2 ** 0.5 - 1)                           # where the raised bevel meets the raised faces
    pts = [(x_in, z_f), (x_w + p, z_f), (x_w + p, z_t - DECK_CH + k),
           (x_w - DECK_CH + k, z_t + p), (x_in, z_t + p)]
    prof = Polygon(*[(s * x, z) for x, z in pts], align=None)
    return extrude(Plane.XZ.offset(-(AC_Y0 + AC_Y1) / 2) * prof, amount=(AC_Y1 - AC_Y0) / 2, both=True)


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
        parts.append(cyl_y(jx, PI_TOP + 3.0, 3.0, jy, jy + 2.7))    # ... and its barrel
    else:                                                            # a Pi 5's two camera sockets
        for xp in (48.7, 54.9):
            parts.append(blk(xp - 1.6, xp + 1.6, 0.7, 16.2, 0, 4.1))
        parts.append(blk(0.4, 3.0, 16.1, 20.8, 0, 4.1))             # and its power button, on the
        parts.append(blk(-0.45, 0.4, 17.4, 19.5, 0.6, 2.7))         # microSD end (measured off the drawing)
    parts.append(blk(7.2, 57.8, 50.0, 55.0, 0, 8.5))                # GPIO header
    card_y, card_out = pi["sd"]
    parts.append(blk(-card_out, 12.0, card_y - 6.0, card_y + 6.0, -PI_T - 1.5, -PI_T))   # microSD + card
    return union(parts)


def make_camera():
    """InnoMaker CAM-OV5647: 39 mm PCB, 20 mm holder with 22 mm-pitch ears,
    ~15 mm thread tower ending ~13.5 mm above the PCB, 14 mm lens ending ~22.5 mm."""
    d_pcb = PANEL_BACK + CAM_STANDOFF_H            # depth of the PCB's front face
    at = Pos(0, LENS_Z)
    pcb = fp_prism(at * Rectangle(CAM_BOARD, CAM_BOARD), d_pcb, d_pcb + CAM_PCB_T)
    base = fp_prism(at * Rectangle(20, 20), d_pcb - 6, d_pcb)
    ears = fp_prism(at * Rectangle(27, 5), d_pcb - 6, d_pcb)
    tower = fp_prism(at * Circle(7.5), d_pcb - 13.5, d_pcb - 6)
    lens = fp_prism(at * Circle(7.0), d_pcb - 22.5, d_pcb - 13.5)
    conn = fp_prism(Pos(0, LENS_Z - 14.5) * Rectangle(21.5, 7.5), d_pcb + CAM_PCB_T, d_pcb + CAM_PCB_T + 3.0)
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
    z1 = H_TOP - TOP_T - FAN_GAP                   # face against the collar
    z0 = z1 - FAN_T
    frame = RectangleRounded(FAN_SIZE, FAN_SIZE, 2.5) - Circle(FAN_SIZE / 2 - 1.0)
    return union([Pos(FAN_X, FAN_Y, z0) * extrude(frame, FAN_T),
                  Pos(FAN_X, FAN_Y, z0 + 0.5) * Cylinder(8.0, FAN_T - 1.0, align=(C, C, MIN))])


def make_hardware():
    """Feet and the heads of the four base screws (preview only)."""
    feet = [Pos(fx, fy, -3.5) * Cylinder(6.0, 3.5 + FOOT_RECESS, align=(C, C, MIN))
            for fx in (-W / 2 + 14, W / 2 - 14) for fy in (-D / 2 + 14, D / 2 - 14)]
    heads = [screw_cyl(wall, pos, 2.8, BASE_CBORE - 2.2, BASE_CBORE) for wall, pos in BASE_SCREWS]
    return union(feet), union(heads)


# ============================================================================
# BUILD + EXPORT
# ============================================================================
PER_BOARD = ("base", "body")       # cut for one board's sockets; every other part fits both


def build_shared():
    """The parts that fit both boards, where they sit in the assembled case."""
    return {
        "top": make_top(),
        "front_panel_camera": make_panel(True),
        "front_panel_blank": make_panel(False),
        "inlay_ring": make_ring(),
        "accent": make_accent(1),
    }


def build(model, shared=None):
    """Every part of the case for one board (4 or 5), where it sits in the assembled case."""
    pi = PI_BOARDS[model]
    parts = {"base": make_base(pi), "body": make_body(pi)}
    parts.update(shared if shared is not None else build_shared())
    return parts


def to_print_orientation(parts):
    """Lay each part on the bed the way it should be printed."""
    inv = FPL.inverse()
    turned = {
        "base": parts["base"],                                          # floor down
        "body": Rot(180, 0, 0) * parts["body"],                         # deck down
        "top": Rot(180, 0, 0) * parts["top"],                           # top face down
        "front_panel_camera": Rot(180, 0, 0) * (inv * parts["front_panel_camera"]),   # face down
        "front_panel_blank": Rot(180, 0, 0) * (inv * parts["front_panel_blank"]),
        "inlay_ring": Rot(180, 0, 0) * parts["inlay_ring"],             # visible face down
        "accent": Rot(-90, 0, 0) * parts["accent"],                     # standing on one end
    }
    out = {}
    for name, shape in turned.items():
        bb = shape.bounding_box()
        out[name] = Pos(-(bb.min.X + bb.max.X) / 2, -(bb.min.Y + bb.max.Y) / 2, -bb.min.Z) * shape
    return out


COLORS = {"base": (0.87, 0.82, 0.69), "body": (0.87, 0.82, 0.69), "top": (0.87, 0.82, 0.69),
          "front_panel_camera": (0.25, 0.15, 0.33), "front_panel_blank": (0.25, 0.15, 0.33),
          "inlay_ring": (0.66, 0.54, 0.84), "accent": (0.66, 0.54, 0.84)}

# what goes on each plate: (part, copies).  One plate per filament colour.
PLATES = {
    "plate_1_cream": [("base", 1), ("body", 1), ("top", 1)],
    "plate_2_lavender": [("inlay_ring", 1), ("accent", 2)],
    "plate_3_purple_with_camera": [("front_panel_camera", 1)],
    "plate_3_purple_no_camera": [("front_panel_blank", 1)],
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


def reference_parts(camera, model):
    refs = [(f"ref_raspberry_pi_{model}", make_pi(PI_BOARDS[model]), (0.1, 0.5, 0.2))]
    if camera:
        refs.append(("ref_camera", make_camera(), (0.05, 0.05, 0.06)))
    if SWITCH_HOLE_D > 0:
        refs.append(("ref_power_button", make_button(), (0.75, 0.75, 0.78)))
    if FAN_HOLE_PITCH > 0:
        refs.append(("ref_fan", make_fan(), (0.2, 0.2, 0.22)))
    return refs


def assembly(parts, camera):
    """Every printed part in its assembled position: [(name, shape)]."""
    panel = "front_panel_camera" if camera else "front_panel_blank"
    out = [(n, parts[n]) for n in ("base", "body", "top", panel, "inlay_ring")]
    out.append(("accent_right", parts["accent"]))
    out.append(("accent_left", make_accent(-1)))
    return out


def main():
    out = Path(__file__).resolve().parent
    for sub in ("stl", "step", "3mf"):
        (out / sub).mkdir(exist_ok=True)

    shared = build_shared()
    for n, model in enumerate(PI_BOARDS):
        tag = f"pi{model}"
        parts = build(model, shared)
        printable = to_print_orientation(parts)

        # the base and the body once for each board, the other parts once
        for name, shape in printable.items():
            if name not in PER_BOARD and n > 0:
                continue
            fname = f"{name}_{tag}" if name in PER_BOARD else name
            export_stl(shape, str(out / "stl" / f"{fname}.stl"), tolerance=0.01, angular_tolerance=0.1)
            bb = shape.bounding_box()
            print(f"{fname:20s} {bb.size.X:6.1f} x {bb.size.Y:6.1f} x {bb.size.Z:5.1f} mm  "
                  f"zmin={bb.min.Z:+.3f}  vol={shape.volume / 1000:6.1f} cm3  valid={shape.is_valid}")

        # a plate with the base or the body on it once for each board, the others once
        for plate, items in PLATES.items():
            if any(name in PER_BOARD for name, _ in items):
                write_plate(out / "3mf" / f"{plate}_{tag}.3mf", printable, items)
            elif n == 0:
                write_plate(out / "3mf" / f"{plate}.3mf", printable, items)

        # assembled STEP of each version and board (for Fusion / FreeCAD / Onshape) + reference parts
        for camera, fname in ((True, "mini16_with_camera"), (False, "mini16_no_camera")):
            kids = []
            for name, shape in assembly(parts, camera):
                shape.label = name
                shape.color = Color(*COLORS[name.replace("_left", "").replace("_right", "")])
                kids.append(shape)
            for name, shape, col in reference_parts(camera, model):
                shape.label = name
                shape.color = Color(*col)
                kids.append(shape)
            export_step(Compound(children=kids, label=f"{fname}_{tag}"), str(out / "step" / f"{fname}_{tag}.step"))
    print("written to", out)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--assembled":
        # assembled-position STLs for rendering and the website:
        #     uv run mini16_case.py --assembled DIR [--board 4|5]
        dst = Path(sys.argv[2])
        model = int(sys.argv[sys.argv.index("--board") + 1]) if "--board" in sys.argv else 4
        dst.mkdir(parents=True, exist_ok=True)
        built = build(model)
        shapes = dict(assembly(built, True))
        shapes["front_panel_blank"] = built["front_panel_blank"]
        for name, shape, _ in reference_parts(True, model):
            shapes[name] = shape
        shapes["ref_feet"], shapes["ref_screws"] = make_hardware()
        for name, shape in shapes.items():
            export_stl(shape, str(dst / f"{name}.stl"), tolerance=0.02, angular_tolerance=0.15)
        print("assembled STLs written to", dst)
    else:
        main()
