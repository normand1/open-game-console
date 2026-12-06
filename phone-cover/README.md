# Pad Cover

A printed front for an iPhone 17 Pro that turns the console's Super Nintendo gamepad
(`menu/pi/gamepads/rom-snes.json`) into a pad with real buttons: a D-pad, A, B, X, Y,
Select, Start, and L and R on the top edge. One part, no screws, 22 g, 42 minutes to
print. Each printed button carries a strip of conductive tape from the finger to a pad
underneath, and pressing it lays that pad on the glass over the same button on the page.

Nothing here has been printed, and no phone was at hand when it was drawn:
[What has been checked](#what-has-been-checked) has what that leaves unknown. Start
with [Check before printing](#check-before-printing).

![The cover on the phone, the gamepad page showing under it](preview/on_phone.png)

The middle of the screen stays open, and so does the page's strip at the foot:
Gamepads, Remap, TV, Keyboard and Home are pressed with a finger as before.

## How it works

A phone feels a finger by its electricity, so a plastic button does nothing by itself.
Each button here has a strip of metal tape wrapped from its top, where the finger
rests, to its underside. At rest the underside is 0.8 mm off the glass, too far to be
felt. Pressed, it lies on the glass, and the phone feels the finger through the tape.

| Button | What it is | What pressing it does |
|---|---|---|
| D-pad | A disc, 28 mm across, on four arms, with a cone 2 degrees shallow underneath | It rocks on its middle, and the side pressed lies down on the glass. The page reads the direction from where it is touched, so every direction and diagonal is one disc |
| A, B, X, Y, Select, Start | A cap each, on two arms that run half way round it | It goes straight down. The arms let it tilt, so it settles flat on the glass |
| L and R | A hood over the phone's top edge, hung from a thin web at the back of that edge | Pressed down from above, as a shoulder button is, it turns 4.5 degrees and its front swings onto the glass |

The cover snaps on from the front: a lip along the top edge hooks behind the phone, and
a smaller one along the foot snaps past it. Walls step out round the phone's own
buttons, so none is pressed by the cover or by a finger on it. The Side button and
Camera Control are beside L and R, and are covered on purpose. The charging socket has a
window. The speakers are covered: a game's sound is the TV's.

![The top edge, with the two hoods standing off it](preview/shoulder.png)

Seen from above the pad's top edge: each hood stands 3 mm off the wall, on the web
behind it, and its front lies in the cover's face.

![Where each pad lands on the page](preview/over_the_page.png)

The yellow lines are where each pad meets the glass, the white crosses the middles of
the page's buttons. A touch counts for the button its middle is over, so a pad can be a
few millimetres off and still press the right one: 3 mm up or down for L, R, Select and
Start, 5 mm for the rest.

## Check before printing

The cover fits one way of showing the page, on one phone. Three things decide where the
page's buttons are, and each has to match:

1. **The page opened from the Home Screen.** Scan the TV's code, then Share, then Add
   to Home Screen, and open the console from that icon. Safari's own bars would
   otherwise take part of the screen and move every button.
2. **Portrait Orientation Lock on** (Control Centre). The page then turns itself, the
   same way every time: the phone's top end is at the left, and its right side, with
   the Side button, is the pad's top edge. With the lock off the phone turns the page
   instead, and lays it out up to 4 mm differently.
3. **A bare phone.** A case does not fit inside the cover. A screen protector should
   do no harm, since the cover rests on it and rises with it, but none was tried.

Then, with a Super Nintendo game running and the gamepad showing, take a screenshot
(Side button and volume up) and compare it with [preview/page.png](preview/page.png).
Both are 1206 by 2622. The buttons should be in the same places: flip between the two
pictures in any viewer. If they are not, do not print: the page was measured with the
room an iPhone keeps clear at its two ends taken as 62 and 34 points, which was not
read off a real phone (`INSET_TOP` and `INSET_BOTTOM` in `measure.py`).

## Printing

Printed on a Bambu Lab P2S. Sliced there with Bambu Studio's "0.20mm Standard" and
PETG HF: 42 minutes, 22 g, no warnings.

| Plate | Part | How it lies | Filament | Supports |
|---|---|---|---|---|
| 1 | `pad_cover` (153.8 x 80.9 x 13.0 mm) | Face down, as the file has it | PETG, any colour | None |

- **0.2 mm layers.** The caps' arms are three layers thick and the D-pad's four. Another
  layer height changes how hard every button is to press.
- **Do not turn on supports.** The lips have a 45 degree face, the wall behind each
  hood is a 21 mm bridge, and each hood's web is a 3 mm one.
- **Leave elephant foot compensation on** (0.15 mm is the profile's own). Every gap
  round a button is 0.7 mm at the bed, and a squashed first layer closes it.
- **A textured plate** for PETG. The face that touches the bed is the face the thumbs
  touch.
- PLA should work too: its buttons come out two thirds stiffer. PETG is the choice
  because the arms and webs bend every time a button is pressed, and it tires less.

The hoods start on the bed as pieces of their own (296 mm² each) and join the rest at
the last two layers, by their webs. `uv run case/print_check.py phone-cover/stl/pad_cover.stl`
marks nothing.

## Hardware

| Item | Qty | Notes |
|---|---|---|
| Conductive tape, 6 mm (1/4 inch) wide | 15 cm | Copper foil tape, as sold for guitar shielding. Aluminium foil tape cut to width does the same |
| Conductive tape, 12 mm (1/2 inch) wide | 20 cm | Two 6 mm strips side by side do as well |

## Assembly

![Where the tape goes](preview/tape.png)

![The cover as it comes off the bed](preview/inside.png)

Free each button first: press every cap, the disc's four sides and both hoods a few
times, gently, until each moves and springs back. A hood hangs from two webs 0.4 mm
thick: push it, never pull it.

Then the tape, with the cover face down:

1. **Each of the six caps:** a 25 mm strip of the 6 mm tape. Stick its middle across
   the cap's underside, pass each end up through the gap at a flat side of the cap,
   and fold both onto the top, one over the other.
2. **The D-pad:** two 65 mm strips of the 12 mm tape, each right round the disc through
   the gaps at two opposite flat sides, one across the other. Press the first into the
   cone underneath before the second goes on.
3. **L and R:** a 35 mm strip of the 12 mm tape each. Start on the pad under the hood's
   front, go round the front edge, up the front, and over the top corner onto the top,
   where the finger rests.

Rub every strip down flat where it meets the glass. Tape on the top of one button
touching tape on another does no harm: only a pad that is down is felt.

To put it on, hook the top edge (the one with the hoods) over the phone's right side,
then press the foot down until it snaps. To take it off, push the phone out through the
open middle, from the foot.

![From behind: the two lips, and the webs the hoods hang from](preview/back.png)

The top lip starts past the camera plateau and runs between the hoods. Nothing holds
the phone's two ends but the walls.

## If something is off

Every number is at the top of `pad_cover.py`. Change one, `uv run pad_cover.py`, print.

| What happens | Change |
|---|---|
| A button presses with nobody touching it, or when only rested on | Raise `GAP` (0.8). For one kind only, thicken its arms: `CAP_T`, `DISC_T`, `WEB_T` |
| A button has to be pressed hard, or is not felt | See that its tape reaches from the finger to the pad and lies flat. Then lower `GAP`, or thin the arms |
| The D-pad gives nothing on a diagonal | More tape underneath, between the two strips |
| The D-pad presses a direction when only rested on | Raise `DISC_APEX` (0.4), the cone's point to the glass |
| L or R lands on the wrong place | `HOOD_LAND`, where its pad meets the glass |
| The phone will not go in | Lower `LIP_FOOT` (0.7), then `LIP_TOP` (1.0), or raise `CL` (0.3) |
| The cover falls off | Raise `LIP_FOOT` |
| A button is stuck to the plate after printing | Raise `SLOT` (0.7) |
| The page's buttons have moved (a new layout, a changed page) | [Drawing it again](#drawing-it-again) |

## Drawing it again

The cover is drawn from the page, not from numbers typed in:

```sh
python3 phone-cover/measure.py          # the page's buttons, in mm on the glass: targets.json
cd phone-cover
uv run pad_cover.py                     # stl/, 3mf/, step/ and pads.json
uv run over_the_page.py                 # preview/over_the_page.png and tape.png
uv run pad_cover.py --assembled /tmp/pad_cover_assembled
/Applications/Blender.app/Contents/MacOS/Blender -b -P render_previews.py -- /tmp/pad_cover_assembled preview
```

`measure.py` opens the real page in WebKit at the phone's size (it needs Playwright),
and `measure.py --check` says whether anything has moved since the cover was drawn. The
menu's tests fail when the Super Nintendo layout's controls differ from the ones in
`targets.json` (`menu/pi/dev/test_custom_gamepads.py`), so the layout cannot move
without somebody hearing of the cover. A change to how the page sizes its controls
moves them too, and only `measure.py --check` sees that.

For another phone: its lengths at the top of `pad_cover.py` and `measure.py`, from its
maker's drawing.

## Parameters

| Name | Now | What it is |
|---|---|---|
| `CL` | 0.30 | Between the phone and the walls, all round |
| `H` | 3.0 | The cover's height over the glass |
| `STRIP` | 3.6 | How far the frame comes in over the front. The display starts 2.64 in |
| `LIP_TOP`, `LIP_FOOT` | 1.0, 0.7 | How far the two lips reach in behind the phone |
| `GAP` | 0.8 | A pad to the glass, at rest. The tape takes 0.1 of it |
| `SLOT` | 0.7 | Every gap that goes through the plate |
| `CAP_R`, `CAP_FLAT` | 4.6, 3.0 | A cap: its radius, and half its width across the flats the tape passes |
| `CAP_T`, `DISC_T` | 0.6, 0.8 | How thick the caps' arms and the disc's are |
| `DISC_APEX` | 0.4 | The point of the cone under the D-pad, to the glass |
| `HOOD_LAND` | 5.0 to 9.4 | Where a hood's pad meets the glass, from the phone's edge |
| `WEB_LEN`, `WEB_T` | 3.0, 0.4 | The web a hood hangs from |

What the script works out from those, as straight beams (a curved arm gives a little
more than the sum says):

| | Push to reach the glass | Strain |
|---|---|---|
| A cap, PETG (PLA) | 0.27 N (0.45) | 0.56 % |
| The D-pad, on an arrow | 0.75 N (1.24) | 0.52 % |
| A hood, at the middle of its top | 0.62 N (1.02) | 0.52 % in its web |

The arms lie flat on the bed and the webs are bridges, so each bends along its threads
of plastic. The fan clips that snapped on the Arcade Wedge
([case/README.md](../case/README.md#fan)) bent across their layers, at 0.85 to 1.05 %.

## What has been checked

In CAD and in the slicer only.

- **The phone** is Apple's dimensional drawing for accessory makers (iPhone 17 Pro,
  dated 2025-09-09): its length, width and thickness, its corners, the profile of its
  edge, where its buttons are and how far they stand out, the camera plateau, and the
  display's place on the front. The cover's sections were laid over that edge profile.
  No phone was measured or fitted.
- **Where the buttons are** was read from the page itself, in WebKit at 402 by 874
  points, upright, with the phone's safe areas put in by hand. `preview/page.png` is
  that page.
- **The part** is one valid solid. Each hood shares 2.24 mm³ with the rest: the ends of
  its two webs and nothing else. A hood's front edge is at 8.89 mm at rest and 9.90
  pressed, and the frame is clear to 10.30.
- **Sliced** for the P2S with no warnings, and the G-code read back: no plastic is laid
  along any gap round a button in the first six layers, and the arms are there for
  three layers and four.
- `print_check.py` marks nothing.

Not checked, since nothing is printed:

- **Whether the phone feels the tape**, through a strip this size, on a pad this
  shape, and whether it stays blind to a pad 0.7 mm away. Everything else rests on
  this.
- **The cone under the D-pad** prints as steps 0.2 mm high and 5.6 mm apart. Whether
  the tape over them makes a touch good enough to read a direction from is unknown.
- **The fit**: how hard the snap is, whether the lips hold, whether 0.3 mm all round
  is too loose. It is drawn on the loose side, which a strip of tape inside mends and
  a tight one would not be.
- **How the buttons feel.** The pushes above are sums. None has a click.
- **The wall bridged behind each hood**, 1.0 mm above the hood's front as it prints: a
  bridge that sags that far would join them.
- **The room an iPhone 17 Pro keeps clear** at its ends (62 and 34 points). An
  iPhone 16 Pro's, taken to be the same. The screenshot in
  [Check before printing](#check-before-printing) settles it.
- **A hand.** Whether a thumb reaches the foot's buttons past the cover, and whether
  the hoods sit where index fingers rest, with the camera plateau behind the left one.

## Files

| | |
|---|---|
| `pad_cover.py` | The part, drawn with build123d |
| `measure.py`, `targets.json` | The page's buttons, measured, and where they were |
| `pads.json` | Where each pad meets the glass, written by `pad_cover.py` |
| `over_the_page.py`, `render_previews.py` | The pictures in `preview/` |
| `stl/pad_cover.stl`, `3mf/pad_cover.3mf` | The part as it prints, face down |
| `step/pad_cover_on_phone.step` | The part as worn, with a plain model of the phone |
