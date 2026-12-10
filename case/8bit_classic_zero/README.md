# 8-Bit Classic Zero — Raspberry Pi Zero case

78 W × 44 D × 26 H mm (plus feet). Every part prints without supports. For a
Raspberry Pi Zero, Zero W or Zero 2 W, with or without its header soldered on: the
boards are the same size, with the same holes and sockets. No camera, fan or power
button.

| Front | Back |
|---|---|
| ![the case from the front](preview/assembled.png) | ![the case from behind](preview/rear.png) |

A light grey shell over a black base, with a red stripe between them and a black
ribbed panel in the front. The microSD card goes in and comes out through a window in
the right side, with the case closed: [The microSD card](#the-microsd-card).

**Not printed, and no Pi Zero has been in it.**
[What has been checked](#what-has-been-checked) has what was checked without either,
and [Check before printing](#check-before-printing) the two things to measure first.

## Files

| File | What it is |
|---|---|
| `3mf/plate_1_black.3mf` | base and front panel, in print orientation |
| `3mf/plate_2_grey.3mf` | shell, upside-down |
| `3mf/plate_3_red.3mf` | the stripe |
| `stl/` | the same parts one by one: `base.stl`, `front_panel.stl`, `shell.stl`, `stripe.stl` |
| `step/classic_zero_assembly.step` | the assembled CAD model with a reference Pi Zero and card, for Fusion / FreeCAD / Onshape |
| `classic_zero_case.py` | parametric source. `uv run classic_zero_case.py` regenerates everything above |
| `preview/` | renders: front, back, the microSD window, exploded, inside, print plates |

## Printing

One plate per filament colour, so nothing changes colour mid-print.

| Plate | Colour | Parts | Time | Filament |
|---|---|---|---|---|
| 1 | black | base, front panel | 28 min | 15 g |
| 2 | light grey | shell | 28 min | 14 g |
| 3 | red | stripe | 1 min | 0.5 g |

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
| front panel | **face down**, ribs on the bed |
| shell | **upside-down**, top on the bed |
| stripe | flat |

![the parts as they print](preview/print_plates.png)

The shell's top and the panel's ribbed face print against the plate, so the surfaces
you look at get the plate's finish. Upside-down, every opening in the shell is a
notch open at the top, so nothing has to bridge: the front window, the microSD
window and the three sockets' notches all start at the shell's lower edge.

The stripe is a ring 1.2 mm wide and 1.5 mm tall. Lift it off the plate with care:
it bends easily until it is on the base.

PETG is the safer choice next to a Pi. PLA works if the case is not in the sun.

## Hardware

| Qty | Screw | Where |
|---|---|---|
| 4 | M2.5 × 6 pan head | Pi → base posts |
| 3 | M2.5 × 6 pan head | base → shell (2 front, 1 back) |
| 4 | 8 mm stick-on rubber feet | recesses under the base |

All screws thread straight into the plastic (pilot holes are sized for that). They are
the screws that hold the Pi in the Arcade Wedge and the 16-Bit Mini. The three case
screws sit in recesses 5.4 mm across and 2.6 mm deep: a pan head up to 5 mm across
fits.

## Assembly

![exploded](preview/exploded.png)

1. Stick the feet into the four recesses under the base.
2. Set the Pi on the four posts, its three sockets toward the back of the base (the
   side with one screw hole) and its microSD socket at the right as you face the
   front. Fit the 4 Pi screws. The card can go in now or later.
3. Turn the shell upside-down. Drop the front panel into the gap behind the front
   window, ribs toward the window, its long bevelled edge down (that edge is its
   top): it goes in between the front wall and the two blocks.
4. Lay the red stripe on the shell's edge.
5. Turn the base over and lower it into the shell. Its lip goes through the stripe and
   inside the shell's wall, and the shell's two front blocks and its back tab go
   inside the base. The Pi's sockets and its card come down into their notches.
6. Hold the two together, turn the case over, and fit the 3 case screws: two in the
   front of the base and one in the back.

To open it, take out the three case screws and lift the shell off. The stripe and the
panel come loose with it.

![inside](preview/inside.png)

## The microSD card

![the microSD window](preview/microsd.png)

The card goes in and comes out through the window in the right side, with the case
closed. The board's end is 0.3 mm from the inside of that wall, so the end of a card
in its socket is level with the outside of the case (0.3 mm inside it).

The window is 15 mm wide and 7.9 mm tall, the red stripe its sill: 2 mm of room each
side of the card, 3.3 mm above it and 3.7 mm below it. It is that large because a Pi
Zero holds its card by friction alone, with no spring to push it out: the card has to
be gripped to come out.

- **In:** label up, contacts down, contacts first. Slide the card in over the board
  until it stops.
- **Out:** pinch the card's end, a nail above and a nail below, and draw it out.

## The sockets

The back wall is sunk 1.2 mm around the three sockets, in a bay 59 mm wide and
10.5 mm tall, and each socket has a notch of its own through what is left of the
wall. A plug's moulding goes into the bay, so the plug reaches as far into its socket
as it does with no case, less 0.9 mm for the mini-HDMI and 0.2 mm for the two
micro-USB.

From the back, left to right: mini-HDMI, micro-USB (data), micro-USB (power).

The bay has 5.0 mm below the middle of the mini-HDMI socket and 5.4 mm above it. A
plug or an adapter whose moulding is taller than about 10 mm stops on the wall, 1.2 mm
short: [Check before printing](#check-before-printing).

There is no opening for the header or for the camera's ribbon. A soldered header fits
under the top, with 3.2 mm above its pins, but nothing can be plugged onto it with the
shell on.

## Check before printing

Two things were drawn from usual figures, with no board to measure:

- **How far your card stands out past the board's end.** The case takes it as 2.4 mm
  (`PI_SD_OUT`), the figure the Pi 4's cases use. Put a card in your Pi and measure.
  If it stands out further, it stands that much proud of the case; if less, it is
  that much inside the window.
- **Your HDMI plug's moulding.** If it is taller than 10 mm, or more than 5 mm of it
  is below the middle of the plug, raise `BAY_ABOVE` or the board (`PI_Z`).

## What differs from the concept picture

- The picture's card is in a narrow slot. Here it is in a window 15 × 7.9 mm, for the
  fingers that have to grip it.
- The stripe is a part of its own, a red ring between the base and the shell, so that
  no plate changes colour.
- The picture shows two screws, in the front of the base. There is a third in the
  back.
- The picture does not show the back. The bay around the sockets is this drawing's.
- Slots in the floor, under the processor, let air in. The picture does not show the
  underside.
- Not a mirror image: the card is in the right side, as pictured.

## What has been checked

**Nothing has been printed, and no Pi Zero has been in the case.** Checked without
either:

- In CAD, no printed part overlaps another, and none overlaps a Pi Zero drawn from
  Raspberry Pi's mechanical drawing, its card, or a soldered header.
- The assembly moves, stepped through with nothing touching: the panel slid into the
  shell, the shell lowered onto the base with the stripe, the Pi, a card and a header
  in place, and the Pi lowered onto its posts.
- A card drawn straight out through the window, 16 mm, touches nothing.
- `case/print_check.py` marks nothing: every part starts on the bed as one piece, and
  nothing leans for long while it stands alone. The two pieces of the shell it lists
  are upright: the rib behind the middle of the panel, 2.0 × 4.0 mm and 11.4 mm
  tall, and the strip of wall between the two micro-USB notches, 1.2 × 3.0 mm and
  5.0 mm tall.
- No face hangs past 45° but the tops of the screw holes. The bevel round the
  shell's top, which starts on the bed, is at 45°. The flat ceilings are the feet's
  recesses (8.4 mm across, 0.6 mm up) and the panel's grooves (1.2 mm wide).
- Bambu Studio 2.9 slices all three plates with no warning.

Not checked:

- Every fit between printed parts: the 0.25 mm of play round the panel and the tabs
  (`FIT`), and the 0.2 mm between the base's lip and the shell (`LAP_GAP`).
- The screws' hold in the plastic. A case screw has 3.7 mm of thread in its tab.
- The figures the drawing does not give. The places of the card and the processor,
  and how far the sockets stand out past the board's edge, were measured off the
  drawing. How far a card stands out past the board, how high it lies above it, the
  board's thickness (1.5 mm) and the sockets' heights are usual figures.
- A real plug in each socket.
- How warm a Pi Zero 2 W runs in it. There are seven slots in the top and five in the
  floor, and no fan.
- The console's software on a Pi Zero. Every measurement in this repo is from a Pi 4
  or a Pi 5.

## Parameters

Everything is a named value at the top of `classic_zero_case.py`. The ones most
likely to need a change after a first print:

| Parameter | Now | What it does |
|---|---|---|
| `FIT` | 0.25 | play round the panel and beside the tabs. Raise it if the panel will not slide in |
| `LAP_GAP` | 0.2 | play between the base's lip and the shell's wall |
| `PI_SD_OUT` | 2.4 | how far a card stands out past the board's end (reference model only: it moves the card in the pictures and the checks, not the case) |
| `PI_GAP` | 0.3 | board's edge to the inner wall, at the back and at the card's end. It sets how far in the card's end is |
| `SD_W`, `SD_ABOVE` | 15, 4.5 | the microSD window's width, and its top above the board. `SD_W = 0` leaves it out |
| `PI_Z` | 10.4 | height of the board's underside. It lifts the sockets and the card above the stripe |
| `BAY_D`, `BAY_ABOVE` | 1.2, 7.1 | depth of the bay round the sockets, and its top above the board |
| `HDMI_HALF`, `USB_HALF` | 6.4, 4.8 | half-widths of the sockets' notches |
| `CBORE` | 2.6 | depth of the case screws' recesses. With `M25_PILOT` (2.2) and `PI_SCREW_PILOT` (2.15), what to change for other screws |
| `WIN_HW`, `WIN_TOP` | 33, 22 | the front window |
| `GROOVE_Z`, `GROOVE_L` | 3 grooves, 58 | the panel's ribs |

## Redrawing the previews

```sh
uv run classic_zero_case.py --assembled /tmp/classic_zero_assembled
/Applications/Blender.app/Contents/MacOS/Blender -b -P render_previews.py -- \
    /tmp/classic_zero_assembled stl preview
```

Name views after `preview` to render only those (`assembled`, `rear`, `microsd`,
`exploded`, `inside`, `print_plates`), and add `--draft` for small, fast pictures.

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
