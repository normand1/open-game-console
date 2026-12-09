# 16-Bit Mini — Raspberry Pi 4 or 5 case, with or without the camera

115 W × 100 D × 66 H mm (plus feet). Every part prints without supports. The base and
the body are drawn once for a Raspberry Pi 4 Model B and once for a Raspberry Pi 5;
every other part fits both.

| With camera | Without camera |
|---|---|
| ![with camera](preview/with_camera.png) | ![without camera](preview/no_camera.png) |

The two versions are the same case with a different front panel. Print the cream and
lavender plates once, then the purple panel you want. The panel slides out, so a case
printed without the camera can get one later by printing the other panel.

## Pi 4 or Pi 5

| Pi 4 | Pi 5 |
|---|---|
| ![the Pi 4 case from behind](preview/rear_pi4.png) | ![the Pi 5 case from behind](preview/rear_pi5.png) |

The two boards are the same size and have the same four holes, so what holds the
board is the same. Their sockets are in different places, and so, by 0.3 mm, is the
microSD card. The two bases and the two bodies differ by that alone: plate 1 is
printed for your board, and plates 2 and 3 fit both. The Pi 5's figures are the ones
the Arcade Wedge's Pi 5 version was drawn with
([Pi 4 or Pi 5](../README.md#pi-4-or-pi-5)).

| | Pi 4 | Pi 5 |
|---|---|---|
| Left side, from the back | USB, USB, Ethernet | Ethernet, USB, USB |
| Back | USB-C, two micro-HDMI, audio | USB-C, two micro-HDMI (0.2 and 0.3 mm nearer the USB-C, their openings 0.4 mm taller, as the sockets are). No audio socket, so no hole |
| Slots in the floor | under the processor | under the processor, which is 10 mm nearer the back and 4 mm further left |
| Power button | header pins 5 and 6, and a line in `config.txt` | soldered to the board's J2 pads, with no setting: [Power button](#power-button) |
| Camera's ribbon | the camera's own, 15 pins at both ends | a Standard-Mini cable, 15 pins to 22: [Hardware](#hardware) |
| Fan's wires | pins 4 and 9 | pins 4 and 6: [Fan](#fan) |
| microSD card | its end 23.6 mm in from the right side | 24.3 mm in, as it stands out 1.7 mm past the board, not 2.4: [The microSD card](#the-microsd-card) |
| Files | `base_pi4`, `body_pi4`, `plate_1_cream_pi4` | `base_pi5`, `body_pi5`, `plate_1_cream_pi5` |

### What has been checked for the Pi 5

**The Pi 5's base and body have not been printed, and no Pi 5 has been in the case.**
Checked without either:

- The Pi 4's parts did not change when the Pi 5's were added: every STL has every
  point where it was.
- In CAD, a Pi 5 drawn from Raspberry Pi's mechanical drawing, with its card, its own
  power button and its two camera sockets, touches no printed part. The Pi still lies
  down a few millimetres forward and slides back onto its posts, and the body still
  lowers onto the base, with nothing touching.
- Each socket has the room in its opening that the Pi 4's has: 0.9 mm each side of a
  USB stack, 0.4 mm each side of the Ethernet socket, 0.6 mm above both, 2.5 mm all
  round a micro-HDMI socket. The walls left between the openings on the left side are
  2.9 and 3.0 mm (2.85 and 3.0 on the Pi 4's), and on the back 1.8 and 2.3 mm (1.9
  and 2.5).
- `case/print_check.py` marks nothing on either part. The narrowest piece it finds in
  the Pi 5's base is the wall between the two HDMI openings, 1.8 × 2.4 mm and 8.4 mm
  tall (1.9 × 2.4 and 8.0 on the Pi 4's).
- No new overhangs: the faces of the Pi 5's body that hang have the same area as the
  Pi 4's, and its base has 17 mm² less (no audio hole).
- Bambu Studio 2.9 slices the Pi 5's plate 1 with no warning: 3 h 26 min and 125 g,
  as the Pi 4's.
- Finger-shaped rods 16 × 14, 18 × 15 and 19 × 16 mm still reach the card's end,
  touching neither the case nor the Pi.

Not checked:

- Whether the sockets of a real Pi 5 meet their openings. Raspberry Pi calls its
  drawing's figures approximate.
- The processor's place, which the drawing shows but gives no figure for. It was
  measured off the picture, and only the slots in the floor follow it.
- The places of the microSD card and the board's own power button, which the drawing
  also shows without figures. They were measured off the picture too, and only the
  chute follows them.
- A plug on a header at J2, 0.4 mm from the back wall: [Power button](#power-button).
- How warm a Pi 5 runs in this case: [Fan](#fan).
- The run of the Standard-Mini cable. In a straight line the camera's socket is 70 mm
  from the nearer of the Pi 5's two.

## Files

| File | What it is |
|---|---|
| `3mf/plate_1_cream_pi4.3mf`, `plate_1_cream_pi5.3mf` | base, body and top, in print orientation (both versions), for each board |
| `3mf/plate_2_lavender.3mf` | deck outline and the two shoulder blocks (both versions) |
| `3mf/plate_3_purple_with_camera.3mf` | front panel with the lens hole and snap-in camera mount |
| `3mf/plate_3_purple_no_camera.3mf` | plain front panel |
| `stl/` | the same parts one by one: `base_pi4.stl`, `body_pi4.stl`, `base_pi5.stl` and `body_pi5.stl` for each board, the rest for both. `accent.stl` is printed twice |
| `step/mini16_with_camera_pi4.step`, `mini16_no_camera_pi4.step`, and the same with `_pi5` | assembled CAD models incl. a reference Pi, camera, fan and button, for Fusion / FreeCAD / Onshape, for each board |
| `mini16_case.py` | parametric source. `uv run mini16_case.py` regenerates everything above |
| `preview/` | renders: both versions, rear (for each board), exploded, inside, the microSD opening, print plates. All but the rear show the Pi 4's parts |

## Printing

One plate per filament colour, so nothing changes colour mid-print.

| Plate | Colour | Parts | Time | Filament |
|---|---|---|---|---|
| 1 | cream | base, body, top | 3 h 26 min | 125 g |
| 2 | lavender | deck outline, 2 shoulder blocks | 7 min | 2 g |
| 3, with camera | dark purple | front panel + camera mount | 27 min | 12 g |
| 3, without camera | dark purple | plain front panel | 10 min | 8 g |

Times and weights are Bambu Studio 2.9's own estimates for the P2S, 0.4 mm nozzle,
"0.20mm Standard" with 3 walls, Bambu PLA Basic. PETG HF came out within ten minutes
of these. Plate 1 comes to the same time and weight for either board.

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
| body | **upside-down**, deck on the bed |
| top | **upside-down**, vent face on the bed |
| front panel | **face down** (camera mount pointing up) |
| deck outline | visible face down |
| shoulder block | standing on one end |

The deck, the top, the panel face and the outline all print against the plate, so the
surfaces you look at get the plate's finish. On the textured plate that is an even
matte grain.

PETG is the safer choice next to a Pi, and more so a Pi 5, which has more heat to
lose; it is tougher for the snap arms too. PLA works if the case is not in the sun.

## Hardware

| Qty | Screw | Where |
|---|---|---|
| 4 | M3 × 8 pan head | base → body (2 front, 1 back, 1 left side) |
| 4 | M3 × 8 pan head | body → top, from inside the body (never seen) |
| 4 | M2.5 × 6 | Pi → base posts |
| 4 | M2 × 6 (optional) | camera → panel posts; the camera snaps in, so these are only a backup |
| 4 | 12 mm stick-on rubber feet | recesses under the base |
| 1 | 12 mm momentary push button, panel mount (M12 thread) | power button, back of the body |
| 1 | CanaKit Raspberry Pi Fan (RSP-FAN, 30 × 30 mm) | under the top vents |
| 1 | **Pi 5 only:** Raspberry Pi Camera Cable, Standard-Mini, 200 mm | with the camera: camera → Pi. A Pi 5's camera sockets are the small 22-pin kind. A Pi 4's ribbon, with 15 pins at both ends, does not fit them |
| 1 | **Pi 5 only:** 2-pin header | soldered to the board's J2 pads, for the power button's plug |

All screws thread straight into the plastic (pilot holes are sized for that). The
button, fan, feet and camera are the same ones the Arcade Wedge case uses; its
[README](../README.md) has the button and fan wiring. A Pi 5 wants Raspberry Pi's
27 W supply ([Hardware](../README.md#hardware)).

## Assembly

![exploded](preview/exploded.png)

1. Press the lavender outline into the groove on the deck, and a shoulder block into
   the pocket on each side (the same block fits both: turn it so its slope follows the
   body's). They are a press fit. If one is loose, a drop of superglue holds it.
2. Turn the top over. Push the fan onto the square collar, label side facing you,
   until both arms click over it (see "Fan" below).
3. Set the top on the body, its rim in the groove around the opening, and fix it with
   4 screws from inside the body, up through the deck.
4. Push the power button through the hole in the back of the body from outside and
   tighten its nut inside.
5. **With camera:** snap the camera onto the back of the panel, ribbon connector
   toward the panel's square edge, lens through the hole. Plug the ribbon into the
   camera. The panel's bevelled edge is its top.
6. Turn the body over. Slide the panel into the two rails behind the front window,
   bevelled edge first, smooth face toward the window, until it stops.
7. A Pi 5 gets its J2 header soldered on first ([Power button](#power-button)). Lay
   the Pi flat on the four posts in the base, a few mm forward of the holes, with
   USB and Ethernet over the low part of the left wall and the microSD card's end
   toward the chute on the right. Slide it back until USB-C and HDMI (and a Pi 4's
   audio jack) sit in their openings, then fit the 4 Pi screws. The card can go in
   now or later.
8. Plug in the ribbon, the button and the fan:

   | | Pi 4 | Pi 5 |
   |---|---|---|
   | Camera's ribbon | the CAMERA socket | either camera socket, CAM/DISP 0 or 1, by the Standard-Mini cable |
   | Button's plug | header pins 5 and 6 | the J2 header |
   | Fan's wires | red on pin 4, black on pin 9 | red on pin 4, black on pin 6 |

   Keep the ribbon's slack away from the fan, and every wire out of the chute.
9. Lower the body onto the base. The panel's bottom edge drops behind the base's front
   wall, and the body's left wall comes down around the USB and Ethernet sockets. Fit
   the 4 base screws.
10. Stick on the feet. With the camera, focus by turning the lens from outside.

## The microSD card

![microSD opening](preview/microsd.png)

The card goes in and comes out through the opening low in the right side, with the
case closed. Its end is 23.6 mm in from that side (24.3 mm on a Pi 5): the board is
85 mm long in a case 115 mm wide, and its USB and Ethernet sockets have to be at the
left wall. Behind the
opening a chute in the base runs in to the card: a floor level with the bottom of the
card's socket, and a wall each side, 20 mm apart. It stops 1 mm short of the card.

- **In:** label down, contacts up, contacts first. Lay the card on the chute's floor
  and push it in with a fingertip until it stops. In CAD a finger up to 19 mm wide and
  16 mm thick reaches the card's end; if yours does not, use the little finger.
- **Out:** the Pi holds the card by friction only. Its end sticks out 2.4 mm past
  the board (1.7 mm on a Pi 5), with room above and below it, but too far in to
  pinch with fingers. Grip that end with tweezers and draw the card out. A fingernail on its top face,
  with the hand palm up, may do instead (not tried). Once it is out of the socket it
  lies on the chute's floor, and a fingertip slides it the rest of the way.

On a Pi 5, the board's own power button is just inside the opening as well: on top
of the board's end, above the card and toward the back of the case, 25.6 mm in from
the right side. In CAD the finger-shaped rods that reach the card pass it 1.6 mm or
more away, but a fingertip pressed in toward the back of the opening can reach it,
and a press starts a Pi 5 that is plugged in. Unplug it first.

## Power button

The button in the back of the body is wired as on the Arcade Wedge, and its
[Power button](../README.md#power-button) section has the whole of it.

- **Pi 4:** to header pins 5 (GPIO3) and 6 (ground), with `dtoverlay=gpio-shutdown`
  in `config.txt` ([Pi 4](../README.md#pi-4)).
- **Pi 5:** to the board's J2 pads, with no setting ([Pi 5](../README.md#pi-5)): a
  2-pin header soldered to the pads, and the button's plug on it. A Pi 5 is not
  started again from pins 5 and 6. The pads are at the back edge of the board,
  between the USB-C socket and the HDMI socket beside it, and the back wall's inner
  face is 0.4 mm from that edge, as on the Arcade Wedge. Whether a plug on the header
  clears the wall is not checked: if it does not, bend the header's pins toward the
  front of the case before soldering, or solder the button's wires to the pads.

## Fan

![inside](preview/inside.png)

The fan snaps onto a collar under the top vents, above the Pi's processor: two spring
arms (front and back) hold it and two lips (left and right) keep it centred. It pulls
air in through the top and the air leaves through the side vents.

The arms are not the ones that broke on the Arcade Wedge. They are 1.6 mm thick
instead of 1.2 and have a rounded root. They bend about 0.6 mm to click instead of
0.85, because they hold a narrower range of fan thickness, and a rigid rib behind each
one stops it at about 0.9 mm. They are still printed upright, the weak direction, so
bend them only as far as needed. If one ever breaks, the collar has four screw holes
24 mm apart: four M3 × 12 screws hold a fan with corner holes.

Both of the Arcade Wedge's clips have since snapped, and its arms were redrawn by
working out the strain in them
([Why the arms look the way they do](../README.md#why-the-arms-look-the-way-they-do)).
By the same sum these arms are strained 0.63 to 0.86 % as the fan goes in: the clips
that snapped were at 0.85 to 1.05 %, and the Arcade Wedge's arms now are at 0.26 to
0.35 %. These have not been redrawn, so have the screws ready.

The fan's red wire goes to pin 4 (5 V) on either board. Its black wire goes to
pin 9 on a Pi 4, where pin 6 is the power button's, and to pin 6 on a Pi 5, whose
button is on J2 ([Wiring](../README.md#wiring)).

The fan is over the processor of either board: its middle is 7.6 mm from a Pi 4's
and 2.8 mm from a Pi 5's. A Pi 5 has about a third more heat to lose, and **no Pi 5's
temperature has been measured in this case** ([A Pi 5 and heat](../README.md#a-pi-5-and-heat)).
If this fan is not enough, Raspberry Pi's Active Cooler (63.5 × 42.5 mm, 13.7 mm
tall) fits under everything here, with the case's fan or without: in CAD a block
13.7 mm tall over the whole board, up to the USB and Ethernet sockets, touches no
part of the case. The nearest things to it are the walls, 0.4 mm off the board's
edges as they are for the board itself, the power button, 6.3 mm, the camera,
18.6 mm, and the fan, 26 mm. Plug the camera's cable into the Pi before the cooler
goes on.

## Check before printing the top

The arms hold a fan **30 × 30 mm square and 7.0 to 7.6 mm thick**. CanaKit publishes
30 × 30 mm but not the thickness; 7 mm is the figure usually quoted. Measure yours. If
it is outside that range, set `FAN_T_MIN` and `FAN_T_MAX` to your measurement and 0.6
above it, and re-run the script. Only `top` changes.

## Check before printing the camera panel

The snap-in mount is the Arcade Wedge's, made for a board **39 × 39 mm square and
about 1.6 mm thick** (InnoMaker CAM-OV5647). Anything from 1.0 to 1.9 mm thick is
held. The backup screw holes assume **34.0 × 34.0 mm** spacing (`CAM_HOLE_PITCH`).

## What differs from the concept picture

- **66 mm tall, not 60.** The camera board is 39 mm square and its ribbon leaves from
  the bottom edge, so the front has to be 52 mm high. The raised top adds 14 mm.
- **The window dips 4.5 mm into the base.** Split at its bottom corners, neither half
  has to print a 65 mm bridge across it.
- **The raised top is its own part**, screwed on from inside. As one piece with the
  body, one of the two decks would need supports whichever way up it printed.
- **11 top vents, not 13.** Their 8 mm spacing leaves room for the fan's screw holes
  between the slots.
- **Along the USB and Ethernet sockets the left wall belongs to the body.** That lets
  the Pi lie flat and slide in, instead of being tilted in past its own sockets.
- **An opening low in the right side, for the microSD card.** The picture has none.
  It is about 20 mm square and crosses the seam, like the front window, so neither the base
  nor the body has to bridge it.

## What has been checked

- In CAD: no printed part overlaps another, or the reference Pi, camera, fan or
  button. The three assembly moves (Pi laid down and slid back, panel slid into the
  body, body lowered onto the base) were stepped through with nothing touching.
- In the slicer: all four plates slice in Bambu Studio 2.9 with the P2S profile, no
  supports, no warnings. Nothing prints in mid-air: the longest bridge is 14 mm
  (the floor of each shoulder-block pocket).
- **Not printed yet**, for either board ([What has been checked for the Pi 5](#what-has-been-checked-for-the-pi-5)).
  The fits that depend on the printer are the press fit of the
  outline and shoulder blocks (`TRIM_FIT`), the panel in its rails (`FIT`), and the
  fan and camera snap arms.
- The microSD opening, in CAD: it takes away only the right side's wall (3.2 mm of it
  is left under the nearest side vent), and the chute touches nothing else. A card
  slid along the chute's floor touches nothing on its way to the socket, and
  finger-shaped rods with rounded ends, 16 × 14, 18 × 15 and 19 × 16 mm, reach the
  card's end touching neither the case nor the Pi. The Pi still lies down and slides
  back, and the body still lowers onto the base, with nothing touching.
  `case/print_check.py` reports the same for the base and the body as it did before
  the opening, and the opening adds no overhang. Plate 1 still slices with no
  warnings, 2 minutes and under a gram more than without it.
- **Nothing with the microSD opening has been printed, nor a card tried through it.**
  The reference Pi has nothing on top of the board at the card's end, so whether a
  fingernail gets onto the card past the real board's parts is not known: tweezers
  are the sure way to take it out. The card and its socket are drawn hanging 1.5 mm
  under the board, and the chute's floor is level with that (`SD_LEDGE_DROP`). That
  height is not measured. If a card stubs on the socket's lower edge instead of
  sliding in, the floor is too low: make `SD_LEDGE_DROP` smaller. If it rides into
  the socket's upper edge, make it larger. Then print the base again.

## Parameters worth knowing (top of `mini16_case.py`)

| Name | Default | Effect |
|---|---|---|
| `H_BASE`, `H_DECK`, `H_TOP` | 20 / 52 / 66 | height of the seam, the front deck, the raised top |
| `LENS_Z` | 27.5 | height of the lens and the middle of the window |
| `WIN_W`, `WIN_H` | 65 / 24 | size of the front window |
| `FIT` | 0.25 | clearance between printed parts; raise it if your printer runs tight |
| `TRIM_FIT` | 0.1 | press fit of the outline and shoulder blocks; raise it if they won't go in |
| `FAN_T_MIN`, `FAN_T_MAX` | 7.0 / 7.6 | range of fan thickness the arms hold |
| `FAN_HOLE_PITCH` | 24.0 | spacing of the fan screw holes (0 removes the whole fan mount) |
| `CAM_PCB_T`, `CAM_HOLE_PITCH` | 1.6 / 34.0 | camera board thickness / hole spacing |
| `CAM_STANDOFF_H` | 13.0 | how far the camera sits behind the panel (lens sticks out ~4.5 mm past the case) |
| `SWITCH_HOLE_D` | 12.4 | power button hole (16.4 for a 16 mm button, 0 for no hole) |
| `SWITCH_X`, `SWITCH_Z` | 30 / 37 | position of the button on the back wall |
| `SD_SLOT_W`, `SD_SLOT_TOP` | 20 / 25 | width of the microSD opening and its chute (0 for neither), height of the opening's top |
| `SD_LEDGE_DROP` | 1.5 | how far under the Pi's board the chute's floor is (see "What has been checked") |
| `SD_REACH_GAP` | 1.0 | how far short of the card's end the chute stops |
| `PI_BOARDS` | Pi 4 and Pi 5 | where each board's sockets, processor and microSD card are. The script writes a base and a body for every board listed |
| `M3_PILOT`, `PI_SCREW_PILOT`, `CAM_SCREW_PILOT` | 2.8 / 2.15 / 1.7 | self-tapping hole sizes |

## Redrawing the previews

    uv run mini16_case.py --assembled /tmp/mini16_assembled
    /Applications/Blender.app/Contents/MacOS/Blender -b -P render_previews.py -- \
        /tmp/mini16_assembled stl preview

That renders every picture, with the Pi 4's parts. The view from behind of the Pi 5's:

    uv run mini16_case.py --assembled /tmp/mini16_assembled_pi5 --board 5
    /Applications/Blender.app/Contents/MacOS/Blender -b -P render_previews.py -- \
        /tmp/mini16_assembled_pi5 stl preview --board 5

## Where the dimensions come from

- Raspberry Pi 4 Model B: official mechanical drawing
  (<https://datasheets.raspberrypi.com/rpi4/raspberry-pi-4-mechanical-drawing.pdf>).
- Raspberry Pi 5: official mechanical drawing
  (<https://datasheets.raspberrypi.com/rpi5/raspberry-pi-5-mechanical-drawing.pdf>) —
  the same board and holes, USB-C at 11.2 mm, micro-HDMI at 25.8 and 39.2, Ethernet at
  10.2, USB at 29.1 and 47. The processor, the microSD card and the board's own power
  button were measured off the drawing, which gives no figure for them. The Active
  Cooler's size is from its product brief
  (<https://datasheets.raspberrypi.com/cooling/raspberry-pi-active-cooler-product-brief.pdf>).
- Camera: InnoMaker CAM-OV5647 manual and repo (<https://github.com/INNO-MAKER/CAM-OV5647>):
  39 × 39 mm board, 4 × Ø2.2 mm holes, M12 lens.
- Fan: CanaKit Raspberry Pi Fan product page (<https://www.canakit.com/raspberry-pi-fan.html>):
  30 × 30 mm. The thickness and the 24 mm screw spacing are the usual values for
  30 mm fans, not CanaKit figures.
