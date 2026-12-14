# Motion tracking test

A game for the console's menu that shows the camera's picture on the TV and draws a box
on every hand it finds, to see how well the Pi can follow hands. Nothing is pressed:
holding a hand on the STRINGS square for a second and a half changes to its second mode,
[strings to stretch between your hands and play](#strings). Nothing on the screen
leaves: Home held on a gamepad goes back to the menu, the phone's or a real one.

![the screen](docs/screen.png)

This is from a Mac, through the real tracker. The hand is a photo played to it in place
of the camera, over a plain background. The rates on the panel are the Mac's: the Pi's
are below. It was taken before the EXIT square was taken out, and still shows it.

The tracker itself is not here. It is the Open Game Console Motion library's, a repo of
its own, with the Godot addon this app reads it through: a copy of that addon is in
`pi/app/addons/console_motion/`. A game played with the hands is made with that
library, and this app is one worked example of it. Its README has how hands are found,
the tracker's options, the tools for working with no camera, and what it measured.

## Put it on the Pi

Install a camera game in **Get Games** and open **Apps** in the menu. Choose
**Motion Tracking Test** to check the camera. Games
installed from a USB stick or sent from a computer also add the test if they list
`hands` in `game.json`. If the hand tracker is missing, opening the test offers to
download it. Removing a game leaves the test in Apps.

Get Games carries the app in `store/pi/motion-tracking`, linked here as `pi/`.
To try a development copy on a Pi, run these commands from this folder.

```sh
/path/to/open-game-console-motion/deploy.sh   # the console's tracker, once
./deploy.sh                       # this app, to pi@wizardbox.local
PI=pi@otherbox.local ./deploy.sh  # to a different Pi
```

The first puts the tracker in `~/console-motion` on the Pi, with a Python environment
of its own (155 MB, downloaded the first time). The second copies `pi/` to
`~/games/motion-tracking`. The Pi needs a camera: a USB webcam, or the Pi's own on its
ribbon connector. The one chosen in the console's menu (Menu, then Camera) is used,
which the console hands the game in `CONSOLE_CAMERA`; with none chosen, or that one not
plugged in, a webcam if one is plugged in. The log says which camera was opened and
why.

The menu lists it the next time it opens: after a game, a restart, or
`sudo systemctl restart console`.

## On the screen

- The picture is mirrored, so your right hand is on the right.
- A box goes on each hand, up to two.
- **Looks a second** is how many camera frames a second were searched and shown. Every
  frame on the screen has been searched, so a box sits on the hand in its own frame,
  never on where the hand was a moment ago.
- **Time per look** is how long finding the hands in one frame took.
- To leave, hold Home on a gamepad for a second: the console's gamepad on a phone (a
  phone on the menu's remote opens it as the test starts), or a controller plugged in.
  Esc on a keyboard also leaves. There is no EXIT square to hold on the screen any
  more: it was too easy to hold by accident.
- The square in the corner changes the mode: hold a hand on it until it fills.
  STRINGS, and from there BOXES to come back. The hand must leave the square before it
  counts again.
- If the camera cannot start, or is found but sends no picture (a ribbon cable not
  pressed home does this), the screen says why and goes back to the menu after eight
  seconds.

## Options

Add these to `command` in `pi/game.json`, after ` -- `:

| | |
|---|---|
| `--print-rates` | Write the panel's numbers to `~/console/console.log` twice a second |
| `--mode=strings` | Start in the strings mode |
| `--puppet` | Hands from a script in place of the tracker's, to work the strings with nobody there (see "Without a hand"). `--puppet=alone` starts no tracker at all, so there is no picture either |
| `--tracker=COMMAND` | The tracker to start, where it is not the console's own: on a Mac, the `console-motion` of an environment the library was installed into |

Anything else goes to the tracker: `--hands=1`, `--rotate=180`, `--no-mirror`,
`--camera=ribbon`, `--shutter=4`, `--source=FILE`, and `--follow=arms`, which puts a
box on each fist found from the arms. The library's README has what each does.

## How it works

Three programs, each feeding the next through a pipe:

1. **`rpicam-vid`** reads the ribbon camera and writes raw frames, 704 x 528, thirty a
   second. For a USB webcam **`v4l2-ctl`** does the same at 640 x 480.
2. **`console-motion`**, the library's tracker, finds the hands in each frame and
   writes the frame on, with its hands in front of it.
3. **`pi/app/`**, a Godot project, starts the tracker, shows each frame and draws the
   boxes. The addon does the starting and the reading (`tracker.gd`), keeps the picture
   for the shader (`picture.gd`), and fills the two squares (`hold.gd`).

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
  length apart, and it lasts until they are more than 0.45 apart. The addon reads it
  (`fingers.gd`, which has the two numbers and the photos they were set by). A fist
  counts as a pinch, so a string can be taken in a fist too.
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

## Since the tracker became a library

On 23 November 2026 the tracker moved out of this app into the library, and the app
onto the library's addon. Measured off-screen on the Pi 4 (4 GB) just before and just
after, with the same clips:

| | Before | After |
|---|---|---|
| Boxes, a clip of two hands: looks a second | 14 (13 to 18) | 15 (13 to 19) |
| The same: time a look | 69 ms | 68 ms |
| Strings, the script's hands over that clip: looks a second | 13 (11 to 18) | 14 (12 to 18) |
| The same: frames drawn a second | 60 | 60 |
| The same: notes sounded in a minute | 22 | 22 |
| Memory, the screen and the tracker | 195 MB and 82 MB | 195 MB and 81 MB |

## Use the tracker in a game

A game does not copy anything from here. It takes the tracker and the addon from the
Open Game Console Motion library, whose README starts with the least a game does.
Punch Quarry, a game kept in a repo of its own, is built that way, and so is this app:
`_ready`, `_process` and `_show` in `pi/app/main.gd` are the whole of its use of the
tracker.

Two things learned here that a game with a camera should keep:

- **Show the camera's picture with the OpenGL renderer.** The picture is a texture
  replaced thirty times a second. On the Pi's Vulkan driver that took three quarters
  of a processor core and 1,900 buffers; on OpenGL (`--rendering-driver opengl3_es`,
  as the menu runs) a quarter of a core and under 200.
- **Draw only when there is something new.** The tracker wants three of the four
  cores. With `run/low_processor_mode` on, and a redraw only when a frame arrives, the
  screen's share of a core fell from 30% to 23%.

## Without a hand

The library's tools make clips to play in place of the camera (`make_clip.py`), run the
tracker alone (`watch.py`), and check a pinch on photos (`pinch_check.py`). On the Pi
they are in `~/console-motion/tools/`, and its Python is
`~/console-motion/venv/bin/python`.

```sh
# The whole game on the Pi with no TV: rates, memory, a screenshot.
sh ~/games/motion-tracking/dev/offscreen.sh 30 --source=$HOME/clip.yuv

# The screen on a Mac, with screenshots, through a tracker installed there:
PLAN=wait:4,shot:/tmp/a.png godot --path pi/app -s "$PWD/dev/shots.gd" --windowed \
    --resolution 960x540 -- --tracker=/path/to/console-motion --source=/path/to/clip.yuv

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
```

The library's `make_clip.py --still 0.1,0.13` holds the hand on the square that
changes the mode.

The script's hands (`pi/app/puppet.gd`, moved by the addon's `puppet.gd`) make a
string, flick it both ways, make a second, run a finger down through both, move an end
of the first, pull it slowly aside until it slips, flick the second while its end is
held and moved, and take both away: eight or nine notes in 24.5 seconds, then round
again. `--print-rates` adds the frames drawn a second, the strings and the notes
sounded so far to each line, and `offscreen.sh` and `ontv.sh` report them.
`offscreen.sh` runs the game silent; `ontv.sh` does not.

## What is where

```
deploy.sh                 copy to the Pi
pi/game.json, cover.png   the menu entry
pi/app/                   the screen: main.gd
pi/app/strings.gd         the strings mode: pinches, flicks, notes
pi/app/string.gdshader    draws one string, at rest, pulled aside or ringing
pi/app/puppet.gd          the script the made-up hands follow, for --puppet
pi/app/sounds/            the five notes, made by dev/make_sounds.py
pi/app/addons/console_motion/   the motion library's Godot addon, a copy: bring it up
                          to date with that library's tools/add_to_game.sh pi/app
dev/                      offscreen.sh, ontv.sh (the game from the menu on the TV),
                          shots.gd, make_cover.py, make_sounds.py, make_pinch_clip.py
```

## On the TV

Started from the menu on the Pi's own screen, once, with a real hand held close to the
camera: the box sat on the hand at 22 looks a second. With the menu gone the graphics
driver held 108 buffers and 113 MB, steady over the half minute watched. The screen
was ready at 1.7 s and the first picture up at 2.9 s.

## Not checked yet

- **The TV and a camera, since the tracker became a library.** That day's runs were
  off-screen, with clips: no camera was plugged into the Pi. What is under "On the TV"
  and "Strings" was seen before.
- **Distance and speed.** The one real hand was a hand's length from the camera. How
  far away a real hand is found, and how well a fast one is followed, are still to
  see: the figures above for those come from photos.
- **The rest of the console's checklist** (the top-level `CLAUDE.md`) on the TV: the
  rates for two hands, leaving by Home on the phone's gamepad, and memory over a few
  minutes. The rates and memory were seen off-screen only, and leaving by Home not at
  all in this test.
- **The camera in the case.** If the picture is upside down there, add `--rotate=180`.
- **The strings with real hands.** Nobody has played them. The script's hands and
  photos of hands have: a real pinch across the room, two hands brought close
  together to start a string, how fast a real flick is and whether the tracker holds
  the hand through it, and how the notes sound are all still to find out. The numbers
  for a pinch are in the addon's `fingers.gd`, and the rest at the top of
  `pi/app/strings.gd`.
- **The mode square under a real hand**, on the TV. A photo held on it off-screen
  changed the mode once and left it there.

## Licences

The font is Jersey 10, SIL Open Font License (`pi/app/fonts/OFL.txt`). The addon in
`pi/app/addons/console_motion/` is the Open Game Console Motion library's, MIT licence
(its `LICENSE` is beside it). The tracker and its models are not in this repo: a
console has them from that library, the palm and hand models from
[MediaPipe](https://github.com/google-ai-edge/mediapipe) and the body model Google's
MoveNet, all Apache License 2.0.
