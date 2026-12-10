# Arcade Wedge Zero — Raspberry Pi Zero case

80 W × 50 D × 34 H mm (plus feet). Every part prints without supports. For a
Raspberry Pi Zero, Zero W or Zero 2 W, with or without its header soldered on: the
boards are the same size, with the same holes and sockets. No camera, fan or power
button.

| Front | Back |
|---|---|
| ![the case from the front](preview/assembled.png) | ![the case from behind](preview/rear.png) |

The [Arcade Wedge](../README.md) made small: a black wedge on a straight base, with
a red ring round a teal louvred panel in its front. The microSD card goes in and
comes out through a window in the right side, with the case closed:
[The microSD card](#the-microsd-card).

**Not printed, and no Pi Zero has been in it.**
[What has been checked](#what-has-been-checked) has what was checked without either,
and [Check before printing](#check-before-printing) what to measure and try first.

## Files

| File | What it is |
|---|---|
| `3mf/plate_1_black.3mf` | base and shell, in print orientation |
| `3mf/plate_2_red.3mf` | the bezel, face down |
| `3mf/plate_3_teal.3mf` | the front panel, face down |
| `stl/` | the same parts one by one: `base.stl`, `shell.stl`, `bezel.stl`, `front_panel.stl` |
| `step/wedge_zero_assembly.step` | the assembled CAD model with a reference Pi Zero and card, for Fusion / FreeCAD / Onshape |
| `wedge_zero_case.py` | parametric source. `uv run wedge_zero_case.py` regenerates everything above |
| `preview/` | renders: front, back, the microSD window, exploded, inside, the bezel and panel from behind, print plates |

## Printing

One plate per filament colour, so nothing changes colour mid-print.

| Plate | Colour | Parts | Time | Filament |
|---|---|---|---|---|
| 1 | black | base, shell | 53 min | 26 g |
| 2 | red | bezel | 5 min | 2.5 g |
| 3 | teal | front panel | 6 min | 2.4 g |

Times and weights are Bambu Studio 2.9's own estimates for the P2S, 0.4 mm nozzle,
"0.20mm Standard" with 3 walls, Bambu PLA Basic. The printer's own start-up comes on
top of each.

In Bambu Studio, for each plate:

1. **File → Import → Import 3MF/STL/STEP…** and pick the plate file. It will say the
   file was not made by Bambu Studio and only the geometry is loaded: that is expected.
   If it asks whether to load it as one object with multiple parts, answer **no**.
2. Process "0.20mm Standard". Under **Strength** set **Wall loops** to 3. Leave
   supports off.
3. Choose the filament, **Slice plate**, **Print plate**.

The parts are already turned the right way up. Don't auto-orient them:

| Part | How it lies on the bed |
|---|---|
| base | floor down |
| shell | **upside-down**, top on the bed |
| bezel | **face down**, rails up |
| front panel | **face down** |

![the parts as they print](preview/print_plates.png)

The shell's top, the bezel's face and the panel's face print against the plate, so
the surfaces you look at get the plate's finish. Upside-down, the shell's walls lean
outward as they rise, 20° at the sides, and every opening that reaches its lower edge
is a notch open at the top.

PETG is the safer choice next to a Pi. PLA works if the case is not in the sun.

## Hardware

| Qty | Screw | Where |
|---|---|---|
| 4 | M2.5 × 6 pan head | Pi → base posts |
| 3 | M2.5 × 6 pan head | base → shell (2 front, 1 back) |
| 4 | 8 mm stick-on rubber feet | recesses under the base |

All screws thread straight into the plastic (pilot holes are sized for that). They are
the screws that hold the Pi in the Arcade Wedge and the 16-Bit Mini. Use 6 mm ones for
the Pi and no longer: a post and the floor under it are 6 mm together, and a 6 mm
screw ends 1.5 mm above the underside. The three case screws sit in recesses 5.4 mm
across: a pan head up to 5 mm across fits.

No screw holds the front. The panel is held by the bezel, the bezel by the shell, and
both are kept there by the base: [Assembly](#assembly).

## Assembly

![exploded](preview/exploded.png)

1. Stick the feet into the four recesses under the base.
2. Set the Pi on the four posts, its three sockets toward the back of the base (the
   thin wall with one screw hole) and its microSD socket at the right as you face the
   front. Fit the 4 Pi screws. The card can go in now or later.
3. Lay the bezel on its face, rails up. Lay the panel on its face too and slide it,
   narrow edge first, in at the bezel's open end and up under the rails until it stops.

   ![the bezel and the panel from behind](preview/front.png)

4. Hold the shell with its open front toward you. Offer the bezel to it about 3 mm
   lower than its place, push it flat against the shell's front edges, then slide it
   up the slope until its top is level with the shell's top. The lips on its rails run
   into the grooves inside the shell's two sides and its top.
5. Keep a thumb on the bezel and lower the shell onto the base. The shell's three tabs
   go inside the base, and the bezel and the panel come to stand on the base's front
   wall, which stops them from sliding back down.
6. Fit the 3 case screws: two in the front of the base and one in the back.

To open it, take out the three case screws and lift the shell off. The bezel then
slides 3 mm down and comes away, and the panel slides out of it.

![inside](preview/inside.png)

## The microSD card

![the microSD window](preview/microsd.png)

The card goes in and comes out through the window low in the right side, with the
case closed. The board's end is 0.3 mm from the inside of that wall, so the end of a
card in its socket is level with the outside of the case, to within 0.2 mm.

The window is 15 mm wide and 7.5 mm tall: 2 mm of room each side of the card, and
3.3 mm above and below it. It is that large because a Pi Zero holds its card by
friction alone, with no spring to push it out: the card has to be gripped to come
out. The window crosses the seam: its lower 2.5 mm is a notch in the base and the
rest a notch in the shell, so neither part has to bridge it.

- **In:** label up, contacts down, contacts first. Slide the card in over the board
  until it stops.
- **Out:** pinch the card's end, a nail above and a nail below, and draw it out.

## The sockets

The back wall is upright. It is sunk 1.2 mm around the three sockets, in a bay 59 mm
wide and 12.7 mm tall, and each socket has a notch of its own through what is left of
the wall. A plug's moulding goes into the bay, so the plug reaches as far into its
socket as it does with no case, less 0.9 mm for the mini-HDMI and 0.2 mm for the two
micro-USB.

From the back, left to right: mini-HDMI, micro-USB (data), micro-USB (power).

The bay has 6.3 mm below the middle of the mini-HDMI socket and as much above it. A
plug or an adapter whose moulding is taller than about 12.5 mm stops on the wall,
1.2 mm short. The middle of the sockets is 9 mm above the underside of the case, and
the feet add 1.4 mm to that.

There is no opening for the header or for the camera's ribbon. A soldered header
fits, with 4 mm between it and the shell, but nothing can be plugged onto it with the
shell on.

## Check before printing

- **How far your card stands out past the board's end.** The case takes it as 2.4 mm
  (`PI_SD_OUT`), the figure the Pi 4's cases use, with no board to measure. Put a card
  in your Pi and measure. If it stands out further, it stands that much proud of the
  case; if less, it is that much inside the window.
- **The bezel's slide.** Print plates 2 and 3 first (eleven minutes), and slide the
  panel into the bezel. Then print plate 1 and try the bezel in the shell before
  anything else goes together. Its rails are drawn 0.2 mm from the shell's walls. If
  it will not slide, take a little off the rails' lips with a file. If it is loose, a
  drop of superglue on a rail holds it, and the case then opens without it coming
  off.

## What differs from the concept picture

- The picture shows no way to the microSD card. The window in the right side was
  asked for, and its place and size are this drawing's.
- The leans are read off the picture: the front leans back 15° and each side leans in
  20°. The top is 60 × 43 mm.
- The picture's case looks lower than the 34 mm it gives as its target. This one is
  drawn to the target.
- The red ring is 4.6 mm wide, and the picture's is nearer 3. The rails that hold it
  are inside the shell's walls, and the panel has to fit between the rails.
- The ring's and the shell's top edges are bevelled, 1.5 mm, where the picture's are
  round. They print on the bed, where a round edge prints badly.
- The picture shows two screws, in the front of the base. There is a third in the
  back.
- Both sides have the four slanted vents. The picture shows the right side only.
- The picture does not show the back. The bay around the sockets is this drawing's.
- Slots in the floor, under the processor, let air in. The picture does not show the
  underside.
- Not a mirror image.

## What has been checked

**Nothing has been printed, and no Pi Zero has been in the case.** Checked without
either:

- In CAD, no printed part overlaps another, and none overlaps a Pi Zero drawn from
  Raspberry Pi's mechanical drawing, its card, or a soldered header.
- The assembly moves, stepped through with nothing touching: the panel slid 22 mm up
  into the bezel; the bezel, with the panel in it, brought square onto the shell's
  front 3 mm low and slid up; the shell, with both, lowered onto the base with the
  Pi, a card and a header in place; and the Pi lowered onto its posts.
- The bezel pulled straight off the front, without sliding down first, is stopped by
  its lips within 0.3 mm. Going on 3 mm low, each side lip clears the wall by 0.45 mm.
- A card drawn straight out through the window, 16 mm, touches nothing.
- `case/print_check.py` marks nothing: every part starts on the bed as one piece, and
  nothing leans for long while it stands alone. The pieces of the shell it lists are
  the six strips of wall between the slanted vents, 2.4 × 5.1 mm and 11.6 mm tall,
  which lean 34°.
- No face hangs past 45° but the tops of the round holes and the ends of the slanted
  vents, and the lowest millimetre of the bezel's two front corners, which are round
  (2 mm) where they meet the bed. The printed Arcade Wedge's bezel has the same
  corners, at 3 mm. The lip of the bezel's top rail, the steepest of the three, is
  drawn at 44°.
- Bambu Studio 2.9 slices all three plates with no warning.

Not checked:

- **The bezel's slide.** Nothing like it has been printed here. The rails are 0.2 mm
  from the walls, their lips 0.2 mm from the bottoms of the grooves and 0.15 mm from
  the grooves' front edges. The lowest 11.5 mm of each of the bezel's legs has no
  rail, the shell's front tabs being there, and is held by the leg's own stiffness.
- The wall left behind the grooves: 1.6 mm, and 1.1 mm at the two top corners, where
  a groove's corner comes nearest the bevel.
- The other fits between printed parts: the 0.25 mm of play round the panel and
  beside the tabs (`FIT`). The shell is placed on the base by its three tabs alone,
  as the printed Arcade Wedge's is.
- The screws' hold in the plastic. A case screw has 4 mm of thread in its tab, and a
  Pi screw 4.5 mm in its post.
- The figures the drawing does not give. The places of the card and the processor,
  and how far the sockets stand out past the board's edge, were measured off the
  drawing. How far a card stands out past the board, how high it lies above it, the
  board's thickness (1.5 mm) and the sockets' heights are usual figures.
- A real plug in each socket.
- How warm a Pi Zero 2 W runs in it. There are nine slots in the top, four in each
  side, three in the panel and five in the floor, and no fan.
- The console's software on a Pi Zero. Every measurement in this repo is from a Pi 4
  or a Pi 5.

## Parameters

Everything is a named value at the top of `wedge_zero_case.py`. The ones most likely
to need a change after a first print:

| Parameter | Now | What it does |
|---|---|---|
| `RAIL_GAP` | 0.2 | play between the bezel's rails and the shell's walls. Raise it if the bezel will not slide |
| `LIP`, `GROOVE_D` | 0.6, 0.8 | how far a rail's lip goes into the wall, and how deep its groove is |
| `GROOVE_PLAY` | 0.15 | how far the bezel can come forward before a lip meets its groove's edge |
| `FIT` | 0.25 | play round the panel in the bezel, and beside the tabs |
| `KEEP`, `KEEP_N` | 1.2, 0.15 | how far the rails turn in behind the panel's edge, and how far behind it |
| `A_FRONT`, `A_SIDE` | 15, 20 | the leans of the front and of each side, in degrees |
| `RING_W` | 4.6 | width of the red ring. `POCKET_U` (3.8) is where the panel's edge sits, and has to leave the rails 1.2 mm |
| `PI_SD_OUT` | 2.4 | how far a card stands out past the board's end (reference model only: it moves the card in the pictures and the checks, not the case) |
| `PI_GAP` | 0.3 | board's edge to the inner wall, at the back and at the card's end. It sets how far in the card's end is |
| `SD_W`, `SD_BELOW`, `SD_ABOVE` | 15, 3, 4.5 | the microSD window's width, its sill below the top of the board and its top above it. `SD_W = 0` leaves it out |
| `POST_H` | 4 | height of the Pi's posts. With the floor (2 mm), what a Pi screw has to thread into |
| `BAY_D`, `BAY_Z0`, `BAY_ABOVE` | 1.2, 2.8, 8 | depth of the bay round the sockets, its sill, and its top above the board |
| `HDMI_HALF`, `USB_HALF` | 6.4, 4.8 | half-widths of the sockets' notches |
| `LOUVRE_V`, `LOUVRE_END` | 3 slots, 4.5 | the panel's slots: how far up the slope each is, and how far each stops from the window's edge |

## Redrawing the previews

```sh
uv run wedge_zero_case.py --assembled /tmp/wedge_zero_assembled
/Applications/Blender.app/Contents/MacOS/Blender -b -P render_previews.py -- \
    /tmp/wedge_zero_assembled stl preview
```

Name views after `preview` to render only those (`assembled`, `rear`, `microsd`,
`exploded`, `inside`, `front`, `print_plates`), and add `--draft` for small, fast
pictures.

## Where the dimensions come from

Raspberry Pi's
[mechanical drawing of the Zero 2 W](https://datasheets.raspberrypi.com/rpizero2/raspberry-pi-zero-2-w-mechanical-drawing.pdf):
a board 65 × 30 mm, four holes 3.5 mm in from its corners (58 × 23 mm apart), and the
middles of the three sockets 12.4, 41.4 and 54.0 mm along the edge from the card's
end. The Zero and the Zero W have the same outline, holes and sockets.

The drawing shows the card's socket, the processor and how far the sockets stand out
past the edge, with no figure for any of them. They were measured off the drawing:
the card's middle 16.9 mm from the edge with the sockets, the mini-HDMI 0.6 mm and
the micro-USB 1.3 mm past the edge.

The shape, the bezel cut from the front of the wedge, the tabs and the screws are
the [Arcade Wedge](../README.md)'s, which has been printed. Its bezel is held by
four screws from behind. This one is too small for them, and slides on instead.
