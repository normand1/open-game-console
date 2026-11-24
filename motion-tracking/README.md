# Motion tracking test

A game for the console's menu that shows the camera's picture on the TV and draws a box
on every hand it finds, to see how well the Pi can follow hands. Nothing is pressed:
holding a hand on the EXIT square for two seconds goes back to the menu, and on the
STRINGS square for a second and a half changes to its second mode,
[strings to stretch between your hands and play](#strings).

![the screen](docs/screen.png)

This is from a Mac, through the real tracker. The hand is a photo played to it in place
of the camera (`dev/make_clip.py`), over a plain background. The rates on the panel are
the Mac's: the Pi's are below.

## Put it on the Pi

```sh
./deploy.sh                       # to pi@wizardbox.local
PI=pi@otherbox.local ./deploy.sh  # to a different Pi
```

It copies `pi/` to `~/games/motion-tracking` and runs `setup.sh` there, which makes a
Python environment (`venv/`, 150 MB, downloaded the first time). The Pi needs a camera:
a USB webcam, or the Pi's own on its ribbon connector. The one chosen in the console's
menu (Menu, then Camera) is used, which the console hands the game in `CONSOLE_CAMERA`;
with none chosen, or that one not plugged in, a webcam if one is plugged in
(`tracker/camera_choice.py`, tested by `tracker/test_camera_choice.py`). The log says
which camera was opened and why. It also needs `rpicam-vid` and `v4l2-ctl` (both part of Raspberry Pi OS)
and `python3-venv`. No other system packages are installed.

The menu lists it the next time it opens: after a game, a restart, or
`sudo systemctl restart console`.

## On the screen

- The picture is mirrored, so your right hand is on the right.
- A box goes on each hand, up to two.
- **Looks a second** is how many camera frames a second were searched and shown. Every
  frame on the screen has been searched, so a box sits on the hand in its own frame,
  never on where the hand was a moment ago.
- **Time per look** is how long finding the hands in one frame took.
- To leave, hold a hand on EXIT until the square fills. Esc on a keyboard also leaves.
- The square in the other corner changes the mode the same way: STRINGS, and from
  there BOXES to come back. The hand must leave the square before it counts again.
- If the camera cannot start, or is found but sends no picture (a ribbon cable not
  pressed home does this), the screen says why and goes back to the menu after eight
  seconds.

## Options

Add these to `command` in `pi/game.json`, after ` -- `:

| | |
|---|---|
| `--follow=arms` | Find the player's body and put a fist at the end of each arm, where the default finds each hand by its fingers. No fingers, but it holds through a punch (see "Hands or arms") |
| `--hands=1` | Follow one hand only. Quicker: nothing is spent looking for a second |
| `--rotate=180` | For a camera mounted upside down |
| `--no-mirror` | Show the picture as the camera sees it |
| `--print-rates` | Write the panel's numbers to `~/console/console.log` twice a second |
| `--shutter=4` | A webcam's exposure in milliseconds. It is kept at 8.3 so a fast arm stays sharp, with the gain turned up to suit; `0` leaves it to the webcam |
| `--camera=ribbon` | Use the Pi's own camera even with a USB webcam plugged in, or chosen in the menu (`usb` insists on a webcam: the chosen one if it is a webcam, else the first) |
| `--source=FILE` | Play a clip in place of the camera (see "Without a hand" below) |
| `--mode=strings` | Start in the strings mode |
| `--puppet` | Hands from a script in place of the tracker's, to work the strings with nobody there (see "Without a hand"). `--puppet=alone` starts no tracker at all, so there is no picture either |

## How it works

Three programs, each feeding the next through a pipe:

1. **`rpicam-vid`** reads the ribbon camera and writes raw frames, 704 x 528, thirty a
   second. For a USB webcam **`v4l2-ctl`** does the same at 640 x 480.
2. **`pi/tracker/tracker.py`** finds the hands in each frame (`hands.py`) and writes the
   frame on, with its hands in front of it.
3. **`pi/app/`**, a Godot project, starts the tracker, shows each frame and draws the boxes.

Two of MediaPipe's models do the finding. The palm model searches a picture for hands
and takes 50 to 100 ms on the Pi. The hand model takes 25 ms, but must be told where to
look. So a hand found by the first is then followed by the second alone, each frame's
result saying where to look in the next, and the palm model runs on its own thread at
low priority only while there is room for another hand. The comments at the top of
`hands.py` and `tracker.py` have the detail.

### Hands or arms

Following a hand from where it last was breaks when the hand is thrown: between two
looks it has left its square. `hands.py` now moves the square on by the hand's speed,
tries a wider one if that misses, and keeps looking for a moment before giving a hand
up. In made-up punches (`dev/punch_test.py`) that took it from holding the hand in 10
of 65 looks to 55 at 3 metres a second. At 6 it still loses most of them.

So there is a second way, `body.py`, for games where the hands move fast. MoveNet finds
the whole body, and a fist is placed just beyond each wrist, along the forearm. It needs
nothing from the frame before, so a fast arm is simply found where it now is, and one
25 ms look finds both arms. On the Pi it gave both fists 27 times a second in a clip of
a person; following two hands by their fingers gave 18. It reports nothing unless it is
sure a player is there: in a dark or empty room the model offers a faint figure, and
that is turned away.

The palm model sees its picture at 192 pixels, where a hand across the room is too
small to find. So every other search takes one of six overlapping squares of the
picture at twice the size, going round the six in turn.

## Strings

![the strings](docs/strings.png)

From a Mac, with no camera and no tracker: the hand is the script's
(`--puppet=alone`).

- **Make one.** Pinch thumb and first finger together on both hands, and a string
  runs between the two pinches. Pull your hands apart and let go.
- **Play it.** Flick a finger across it. The string catches on the finger and is
  pulled aside with it, then slips off and rings. A slow finger shows that; a fast
  one is through it by the next look, and it rings at once.
- **Tune it.** Pinch an end and move it. A string sounds lower the longer it is, as
  a real one does: one as long as the picture is wide sounds A2 (110 Hz), half that
  an octave higher. Its colour and the note's name beside it follow. One that is
  still ringing is heard to change as it is stretched.
- **Remove it.** Pinch an end and carry it to the other. A string let go shorter
  than 44 pixels is taken away. There are eight at most: a ninth takes the oldest
  one's place.
- A string sounds softly when its last end is let go, to hear what it was tuned to.
- Holding one end and flicking with the other hand works too.

`pi/app/strings.gd` works all of it out from each hand's 21 points:

- **A pinch** is the tips of the thumb and first finger less than 0.30 of the palm's
  length apart, and it lasts until they are more than 0.45 apart. Run through the
  tracker's own model (`dev/pinch_check.py`), two photos and a drawing of pinching
  hands came out at 0.07 to 0.15, and three photos of open hands at 0.77 to 1.32. Two
  relaxed hands with the thumb lying beside the finger gave 0.40 and 0.46. A fist
  gave 0.24: it counts as a pinch, so a string can be taken in a fist too.
- **A flick** is any fingertip of an open hand going from one side of a string to
  the other between two looks. A hand sounds a string once each time it goes
  through: its other fingers following the first do not sound it again.
- A hand that is pinching, or carrying an end, flicks nothing and presses neither
  square.
- The tracker keeps a hand's number through a moment out of sight (0.45 s), and so
  the hand keeps its end. Found again later under a new number, still pinching, it
  takes the end back.

The notes are five WAV files, one an octave, made by `dev/make_sounds.py` from how a
plucked string moves: its pitch and every whole multiple of it, the higher ones
quieter and dying sooner. The nearest is played faster or slower to reach the string's
pitch. Each string is one rectangle with a shader (`pi/app/string.gdshader`), which
draws the string's swing much slowed down: the corner the finger made splits in two,
and the two run along the string and turn over at its ends.

Measured on the Pi 4 (4 GB), started from the menu on the TV with the script's hands
over a clip of two hands, so that the tracker was following two as it would be:

| | |
|---|---|
| Frames drawn a second | 60 while a string rings; otherwise one for each look |
| Looks a second, two hands | 14 (12 to 21). The boxes on the same clip, off-screen: 15 |
| Graphics driver | 110 to 122 buffers, 105 MB, at six readings over a minute |
| Memory | 197 MB for the screen |
| Sound | The TV's output running; not heard by anyone |

With the live camera and nobody in front of it, also from the menu on the TV, it kept
the camera's 30 looks a second and left with exit code 0.

A clip of photos of real hands (`dev/make_pinch_clip.py`) went the whole way through
the real tracker off-screen: two pinching hands made a string, opening them left it
there and sounded it, and an open hand passed down and up through it sounded it
once each way. Over three rounds that was three strings and 15 notes, each where the
clip should have made it.

## Measured on the Pi 4 (1 GB)

Run off-screen beside the menu, with clips of hand photos in place of the camera.

| | Looks a second |
|---|---|
| No hand in view (live camera) | 30 |
| One hand | 25 (23 to 26) |
| One hand, with `--hands=1` | 27 |
| Two hands | 19 (14 to 24) |

- The screen is ready 1.6 s after the game starts, and the first picture is up at 2.4 s.
- Memory: 165 MB for the screen, 80 MB for the tracker.
- The graphics driver holds 180 buffers and 120 MB with the menu still open beside it,
  of which 100 buffers and 80 MB are the menu's.
- Over 200 seconds with a hand in view none of those numbers moved. The Pi, on a desk
  with no case, went from 60 to 68 °C and was still warming: the tracker keeps three
  cores busy. A Pi 4 slows itself down at 80 °C.

In clips, a hand was found from nothing down to 30 to 50 pixels tall, which is 2.5 to
4 m from this camera, and followed once found down to 15 pixels. A real room will do
worse than a clean photo: expect less in dim light and with fast movement.

## Use the tracker in a game

`tracker.py` knows nothing about this screen. A game starts it, reads its messages
(described at the top of `tracker.py`) and gets for each hand a box and 21 points:
wrist, knuckles and fingertips. `--no-picture` sends the hands without the picture,
and `--picture=240x180` sends it shrunk to that size. Punch Quarry, a game
kept in a repo of its own, is built this way.
`_start_tracker`, `_read_messages` and `_show` in `pi/app/main.gd` are the Godot side.

Two things learned here that a game with a camera should keep:

- **Show the camera's picture with the OpenGL renderer.** The picture is a texture
  replaced thirty times a second. On the Pi's Vulkan driver that took three quarters
  of a processor core and 1,900 buffers; on OpenGL (`--rendering-driver opengl3_es`,
  as the menu runs) a quarter of a core and under 200.
- **Draw only when there is something new.** The tracker wants three of the four
  cores. With `run/low_processor_mode` on, and a redraw only when a frame arrives, the
  screen's share of a core fell from 30% to 23%.

## Without a hand

```sh
# A clip of a hand photo moving about, to play in place of the camera:
python3 dev/make_clip.py hand.jpg clip.yuv --background room.png

# The tracker alone, a line a second (on the Pi: ~/games/motion-tracking/venv/bin/python):
python3 dev/watch.py --seconds 10 --source=clip.yuv
python3 dev/watch.py --seconds 10 --save frame.png        # the live camera

# The whole game on the Pi with no TV: rates, memory, a screenshot.
sh ~/games/motion-tracking/dev/offscreen.sh 30 --source=$HOME/clip.yuv

# The screen on a Mac, with screenshots:
PLAN=wait:4,shot:/tmp/a.png godot --path pi/app -s "$PWD/dev/shots.gd" --windowed \
    --resolution 960x540 -- --python=/path/to/python --source=/path/to/clip.yuv

# The strings, worked by the script's hands. On a Mac, with no tracker or camera:
PLAN=wait:9.5,shot:/tmp/a.png godot --path pi/app -s "$PWD/dev/shots.gd" --windowed \
    --resolution 960x540 --audio-driver Dummy -- --mode=strings --puppet=alone --print-rates
# On the Pi with no TV, the tracker busy with a clip as it would be with hands:
sh ~/games/motion-tracking/dev/offscreen.sh 60 --mode=strings --puppet --source=$HOME/two.yuv
# From the menu on the TV. It restarts the menu, and the strings sound:
sh ~/games/motion-tracking/dev/ontv.sh 66 '--mode=strings --puppet --source=/home/pi/two.yuv'

# The strings worked by photos of real hands, through the real tracker:
python3 dev/make_pinch_clip.py pinching.jpg open.png pinch.yuv --background room.png
sh ~/games/motion-tracking/dev/offscreen.sh 45 --mode=strings --source=$HOME/pinch.yuv

# Would the strings take the hands in these photos for pinching?
python3 dev/pinch_check.py pinching.jpg open.png fist.jpg --save /tmp/points
```

`make_clip.py --still 0.9,0.14` holds the hand on EXIT, to test leaving, and
`--still 0.1,0.13` on the square that changes the mode. On a Mac the Python needs
`pip install -r pi/requirements.txt`.

The script's hands (`pi/app/puppet.gd`) make a string, flick it both ways, make a
second, run a finger down through both, move an end of the first, pull it slowly
aside until it slips, flick the second while its end is held and moved, and take both
away: eight or nine notes in 24.5 seconds, then round again. `--print-rates` adds the
frames drawn a second, the strings and the notes sounded so far to each line, and
`offscreen.sh` and `ontv.sh` report them. `offscreen.sh` runs the game silent;
`ontv.sh` does not.

## What is where

```
deploy.sh                 copy to the Pi and run the setup
pi/game.json, cover.png   the menu entry
pi/setup.sh               makes venv/ on the Pi from requirements.txt
pi/app/                   the screen: main.gd, picture.gdshader (YUV to RGB)
pi/app/strings.gd         the strings mode: pinches, flicks, notes
pi/app/string.gdshader    draws one string, at rest, pulled aside or ringing
pi/app/puppet.gd          the script's hands, for --puppet
pi/app/sounds/            the five notes, made by dev/make_sounds.py
pi/tracker/tracker.py     camera in, messages out
pi/tracker/hands.py       finding and following hands, by their fingers
pi/tracker/body.py        finding fists, from the pose of the arms
pi/tracker/models/        MediaPipe's palm and hand models
dev/                      make_clip.py, watch.py, offscreen.sh, shots.gd, make_cover.py,
                          punch_test.py (does it hold a fast hand?), camera_watch.sh,
                          ontv.sh (the game from the menu on the TV), make_sounds.py,
                          make_pinch_clip.py, pinch_check.py
```

## On the TV

Started from the menu on the Pi's own screen, once, with a real hand held close to the
camera: the box sat on the hand at 22 looks a second. With the menu gone the graphics
driver held 108 buffers and 113 MB, steady over the half minute watched. The screen
was ready at 1.7 s and the first picture up at 2.9 s.

## Not checked yet

- **Distance and speed.** The one real hand was a hand's length from the camera. How
  far away a real hand is found, and how well a fast one is followed, are still to
  see: the figures above for those come from photos.
- **The rest of the console's checklist** (the top-level `CLAUDE.md`) on the TV: the
  rates for two hands, leaving by holding a hand on EXIT, and memory over a few minutes.
  All three were seen off-screen only.
- **The camera in the case.** If the picture is upside down there, add `--rotate=180`.
- **The strings with real hands.** Nobody has played them. The script's hands and
  photos of hands have: a real pinch across the room, two hands brought close
  together to start a string, how fast a real flick is and whether the tracker holds
  the hand through it, and how the notes sound are all still to find out. The two
  numbers for a pinch and the rest are at the top of `pi/app/strings.gd`.
- **The mode square under a real hand**, on the TV. A photo held on it off-screen
  changed the mode once and left it there.

## Licences

The palm and hand models are from [MediaPipe](https://github.com/google-ai-edge/mediapipe)
and the body model is Google's MoveNet (Lightning, 8-bit), all Apache License 2.0. The font is Jersey 10, SIL Open Font License (`pi/app/fonts/OFL.txt`).
