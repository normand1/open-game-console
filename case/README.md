# Arcade Wedge — Raspberry Pi 4 + camera case

110 W × 100 D × 75 H mm (plus feet). Four printed parts, no supports needed.

More cases for the same parts: the 16-Bit Mini in [16bit_mini/](16bit_mini/README.md),
and two without the camera: the Midnight Grimoire, a spell book, in
[grimoire/](grimoire/README.md), and the Fossil Rib Cage in [ribcage/](ribcage/README.md).

![assembled](preview/assembled.png)

## Files

| File | What it is |
|---|---|
| `arcade_wedge_case_plate.3mf` | All four parts on one plate, already in print orientation |
| `stl/base.stl`, `shell.stl`, `bezel.stl`, `front_panel.stl` | The same parts individually (use these to print one colour at a time) |
| `step/arcade_wedge_case_assembly.step` | Assembled CAD model incl. a reference Pi and camera, for Fusion / FreeCAD / Onshape |
| `arcade_wedge_case.py` | Parametric source. `uv run arcade_wedge_case.py` regenerates everything |
| `preview/` | Renders: assembled, rear, exploded, print plate, fan mount, camera mount |

## Printing

| Part | Colour | Orientation (as exported) | Size on bed |
|---|---|---|---|
| base | black | floor down | 110 × 100 × 11.5 |
| shell | black | **upside-down**, top face on the bed | 110 × 94 × 72 |
| bezel | red | back face down (rounded front edge up) | 110 × 68 × 6.4 |
| front_panel | teal | **face down** (camera mount pointing up) | 98 × 63 × 20.5 |

0.4 mm nozzle, 0.2 mm layers, 3+ walls, 15–20 % infill. PETG is the safer choice
next to a Pi 4; PLA works if the case is not in the sun. About 150 g of filament in total.

The STLs are already rotated — don't let the slicer "auto-orient" them. If the 3MF
asks whether it is a multi-part object, answer no.

## Hardware

| Qty | Screw | Where |
|---|---|---|
| 4 | M3 × 8 pan head | base → shell (2 front, 1 each side) |
| 4 | M3 × 8 countersunk | bezel → shell (hidden behind the teal panel) |
| 4 | M2.5 × 6 | Pi → base standoffs |
| 4 | M2 × 6 (optional) | camera → front panel posts; the camera snaps in, so these are only a backup |
| 4 | 12 mm stick-on rubber feet | recesses under the base |
| 1 | 12 mm momentary push button, panel mount (M12 thread) | power button, back of the shell |
| 1 | CanaKit Raspberry Pi Fan (RSP-FAN, 30 × 30 mm) | under the top vents |

All screws thread straight into the plastic (pilot holes are sized for that).

For the button, the easy choice is a 12 mm "PC power button" that comes pre-wired
with a 2-pin motherboard plug: it pushes straight onto the Pi's header, no soldering.
A bare button with solder lugs needs two female jumper wires soldered on. It must be
**momentary** (springs back), not latching.

## Assembly

1. Screw the Pi to the base. USB/Ethernet point left, USB-C/HDMI/audio point back.
2. Screw the red bezel onto the front of the shell with the 4 countersunk screws.
3. Snap the camera onto the back of the teal panel, ribbon edge down, lens through
   the hole (see "Camera mount" below). Plug the ribbon into the camera.
4. Lay the panel into the bezel a few mm low, then slide it **up** so its two top
   tabs go into the pockets in the bezel.
5. With the shell upside-down, push the fan onto the square collar inside the top,
   label side facing you, until both clips click over it (see "Fan" below).
6. Push the power button through the hole in the back of the shell from the outside
   and tighten its nut on the inside.
7. Plug the ribbon into the Pi's CAMERA connector, the button's plug onto header
   pins 5 and 6, and the fan's two wires onto pins 4 and 9 (see below). Lower the
   shell onto the base (the base lip catches the bottom of the panel), and fit the
   4 base screws.
8. Focus by turning the lens from the outside.

The microSD card is inside: flash it before closing, or take out the 4 base screws.

## Power button

The button connects **pin 5 (GPIO3) to pin 6 (GND)** on the 40-pin header. With the
base in front of you, the header runs along the front edge of the Pi and pin 1 is at
its right-hand end (the microSD end). Pins 5 and 6 are the **third pair from the
right**, one behind the other. Polarity does not matter.

Count carefully: the first two pins of the front row (pins 2 and 4) carry 5 V.
Bridging 5 V to a GPIO pin can damage the Pi.

Add this line to `/boot/firmware/config.txt` (`/boot/config.txt` on older Raspberry Pi
OS releases) and reboot:

    dtoverlay=gpio-shutdown

Pressing the button then shuts the Pi down cleanly, and pressing it again starts it.
The Pi stays plugged in and draws a small standby current while off. GPIO3 is also the
I2C clock line, so this button cannot share the header with an I2C device on pins 3/5.

## Fan

![fan mount](preview/fan_mount.png)

The fan snaps onto a collar under the top vents, directly above the Pi's processor.
No screws: two spring clips (front and back) hold it and two lips (left and right)
keep it centred. Push it in square, with the label side facing away from the top
(toward the Pi): it then pulls air in through the vents and blows it down onto the
board. Flip it to exhaust instead.

To remove it, pull one clip back with a fingernail and tilt the fan out. Bend the
clips only as far as needed; they are printed upright, which is their weak direction.
If a clip ever breaks, the collar also has four screw holes 24 mm apart, so a fan with
corner holes can be fixed with four M3 × 12 screws instead.

Wiring, using the same pin layout as the power button (pin 1 at the right-hand end):

- **red → pin 4 (5 V)**: front row, second from the right
- **black → pin 9 (ground)**: back row, fifth from the right

Pin 6, the usual ground for this fan, is taken by the power button. Owners report the
fan runs slower and quieter with red on pin 1 (3.3 V) instead; CanaKit does not
document that.

The 5 V pin is live whenever the Pi is plugged in, so the fan keeps spinning after
you shut down with the power button. Unplug the supply to stop it.

If the fan's wires don't reach the header with the shell lifted, extend them with two
male-to-female jumper wires.

## Camera mount

![camera mount](preview/camera_mount.png)

The camera snaps onto the back of the teal panel, no screws. Four corner guides
centre the board over the standoffs, and two spring arms (left and right) click over
its back.

To fit it: hold the board square, connector edge toward the bottom of the panel
(the end with the vent slots), put the lens through the hole and press on the left
and right edges of the board until both arms click.

To remove it: push one arm outward with a fingernail and lift that side of the board.
A rib behind each arm stops it after 0.7 mm, so it cannot be bent far enough to break;
don't lever against the rib.

Why the arms look the way they do: the fan clips were 1.2 mm thick with a sharp
corner at the root, had to bend 0.85 mm, and one snapped. These arms are 1.6 mm thick
and 14 mm wide, have a rounded root, and only bend 0.4 mm. A thicker arm bent the
same distance is under more strain, not less, so the smaller bend matters as much as
the thickness. They are still printed upright, which is the weak direction for any
printed part: PETG is tougher than PLA here.

If an arm ever breaks, the standoffs still have their screw holes: four M2 × 6 screws
hold the camera exactly as before.

## Check before printing the shell

The fan clips are made for a fan **30 × 30 mm square and 7 to 8 mm thick**. CanaKit
publishes the 30 × 30 mm size but not the thickness; 7 mm is the figure usually quoted
for this fan. Measure yours. Anywhere from 7 to 8 mm needs no change. If it is thinner
or thicker, set `FAN_T_MIN` and `FAN_T_MAX` in the script to 0.5 mm either side of
your measurement and re-run it.

## Check before printing the front panel

The snap-in mount is made for a board **39 × 39 mm square and about 1.6 mm thick**.

- **Size:** 39 × 39 mm is InnoMaker's published figure. The guides allow up to 39.6 mm.
- **Thickness:** not published; 1.6 mm is the standard circuit-board thickness, about
  the same as a US penny. Anything from 1.0 to 1.9 mm is held, but a thin board has
  some play (0.5 mm for a 1.2 mm board). For a snug fit set `CAM_PCB_T` to your
  board's thickness and re-run the script.
- **Hole spacing:** the standoffs assume **34.0 × 34.0 mm**, measured from InnoMaker's
  board photos. It only matters if you use the backup screws; if yours differs,
  change `CAM_HOLE_PITCH`.

Only `front_panel` changes when you re-run the script with new camera values.

## Parameters worth knowing (top of `arcade_wedge_case.py`)

| Name | Default | Effect |
|---|---|---|
| `CAM_HOLE_PITCH` | 34.0 | camera mounting hole spacing |
| `CAM_SNAP` | True | snap-in camera mount (False = plain standoffs and screws) |
| `CAM_PCB_T` | 1.6 | camera board thickness the snap arms are set for |
| `CAM_ARM_T`, `CAM_ARM_W` | 1.6 / 14 | snap arm thickness / width |
| `CAM_HOOK` | 0.55 | how far each hook reaches in (more = firmer hold, more bending) |
| `CAM_STANDOFF_H` | 13.0 | how far the camera sits behind the panel (lens sticks out ~7 mm) |
| `LENS_HOLE_D` | 17.5 | lens opening |
| `A_FRONT` | 12 | lean of the front face = upward tilt of the camera, in degrees |
| `FIT` | 0.25 | clearance between printed parts; raise it if your printer runs tight |
| `SWITCH_HOLE_D` | 12.4 | power button hole in the back wall (16.4 for a 16 mm button, 0 for no hole) |
| `SWITCH_X`, `SWITCH_Z` | 32 / 55 | position of the button on the back wall |
| `FAN_T_MIN`, `FAN_T_MAX` | 7.0 / 8.0 | range of fan thickness the clips hold |
| `FAN_HOLE_PITCH` | 24.0 | spacing of the optional fan screw holes (0 removes the whole fan mount) |
| `FAN_GAP` | 6.0 | height of the fan collar = air gap between the vents and the fan |
| `M3_PILOT`, `PI_SCREW_PILOT`, `CAM_SCREW_PILOT` | 2.8 / 2.15 / 1.7 | self-tapping hole sizes |

## Where the dimensions come from

- Raspberry Pi 4 Model B: official mechanical drawing
  (<https://datasheets.raspberrypi.com/rpi4/raspberry-pi-4-mechanical-drawing.pdf>) —
  85 × 56 mm board, M2.5 holes on a 58 × 49 mm pattern, port centres and heights.
- Camera: InnoMaker CAM-OV5647 manual and repo (<https://github.com/INNO-MAKER/CAM-OV5647>) —
  39 × 39 mm board, 4 × Ø2.2 mm holes, M12 lens in a 22 mm-pitch holder.
- Fan: CanaKit Raspberry Pi Fan product page (<https://www.canakit.com/raspberry-pi-fan.html>) —
  30 × 30 mm, held without screws in CanaKit's own case. The 7–8 mm thickness and the
  24 mm screw spacing are the usual values for 30 mm fans, not CanaKit figures.
