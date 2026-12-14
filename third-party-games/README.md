# Other people's games

Which downloadable games run on the console, how to tell from a game's page whether one
will, and how to test it. Three itch.io games were tried on the dev Pi (`wizardbox`, a
Pi 4 held to 1 GB) on 2026-11-20, in seven combinations of build and route. Two of the
games are playable.

The short version:

- A game with a **Linux build that draws with OpenGL** runs at full speed: natively if
  the build is ARM64, through Box64 if it is x86.
- A **Windows build through Wine** does not. Both that were tried were too slow or too
  unreliable to play.

"Playable" here means with a keyboard plugged in. None of these games takes a phone as
its controller, which the console's own games must ([CLAUDE.md](../CLAUDE.md)).

## What ran, and how well

All at 1080p on the TV, started through `kiosk.service`.

| Game | Build | Route | Result |
|---|---|---|---|
| Spelunky Classic HD 1.2.2 (GameMaker Studio 2) | Linux ARM64 | native, no Box64 | Full speed, 30 fps (the game's own rate). Frames 3 s after launch, 14% of one core, 153 MB. One run |
| | Linux x86-64 (AppImage) | Box64 0.4.4 | Full speed: 30.0 fps average, lowest 28.9. 8 of 8 starts, frames after 4 s, 41% of one core, 231 MB |
| Sonic Time Twisted 1.1.2 (GameMaker Studio 1.4) | Linux x86, 32-bit | Box64 0.4.4 in its 32-bit mode | Full speed: 58.8 fps average of 60, lowest 37, game clock in real time. 10 of 10 starts, frames after 6 s, two cores busy |
| | same | Box64 0.3.4 | Crashes while loading |
| | Windows, 32-bit, Direct3D 9 | Wine on either Box64 | A quarter speed: 15 to 17 fps of 60. 21 to 24 s to start |
| All Hell Unleashed (a NES emulator with the ROM inside; .NET, Direct3D 11) | Windows, 64-bit | Wine on Box64 0.3.4 | 44 to 55 fps of 60. 3 of 6 starts came up, and quitting mostly hung |
| | same | Wine on Box64 0.4.4 | Never playable in 12 starts: killed for memory, or up with a dead interface |

Earlier the same day a browser game was tried: it needed WebGPU, which the Pi 4's GPU
does not give a browser, and an empty browser page already cost about 200 MB.

## PortMaster's list

No list says which itch.io games run on a Raspberry Pi as they download. The nearest is
[PortMaster](https://portmaster.games/)'s: games made to run on ARM Linux handhelds,
published as one file,
[`ports.json`](https://github.com/PortsMaster/PortMaster-New/releases/latest/download/ports.json)
(MIT). On 2026-11-23 it held 1,515 games, 266 of them from itch.io: 62 Godot, 15
GameMaker, 11 .NET, 3 Ren'Py, and many native ports. Each entry has the store's page,
free or paid, its genres, and the runtime PortMaster runs it with.

Read it as "ran on a small ARM screen", not "runs here":

- **Its screens are small.** Many of those handhelds are 640×480, a seventh of the
  pixels of a 1080p TV, and a game's drawing costs by the pixel on this Pi.
- **Its ports are often rewrapped.** A Godot game's data runs on PortMaster's own ARM
  build of Godot, a GameMaker game through its Android build. The itch.io download may
  be an x86 build only.
- **It hosts some games** with their makers' leave (its "ready to run" ones). That leave
  is PortMaster's, so the console still downloads through the player's own account.
- Some need analog sticks (`reqs` has `analog_1` or `analog_2`), which the phone
  gamepad does not have.

### VertSky, tried 2026-11-23

A vertical shooter for one or two players, made with Godot 4.7 (with AI, its page
says), free on [itch.io](https://foxlinked.itch.io/vertsky), and "ready to run" on
PortMaster. Its itch.io page has a Linux ARM64 build.

- **Install.** `store/dev/try_untested.py` installed it as Get Games installs an untested
  game: the store chose the ARM64 file itself, and it was in the menu 12 s later, run
  natively (no Box64).
- **Controls.** Its own buttons are the phone gamepad's: D-pad, A, B, X, Y, Start and
  Select. A scripted phone on the console's gamepad page went through the title, the
  hangar, a run of the first level, the pause menu, Quit to Title and Quit. The game
  closed itself, and the menu came back.
- **Cost.** 655 to 710 of the driver's buffers, 2.9 GB of memory left free, 10 to 30% of
  one core.
- **Too slow at the TV's size.** Its title screen, on a screen that exists only in
  memory (the TV was off), drawn with OpenGL ES on the Pi's GPU:

  | Screen | Frames a second |
  |---|---|
  | 1920×1080 | 6 (a run of the first level: 5 to 9) |
  | 1280×720 | 13 to 20 |
  | 960×540 | 32 |
  | 1920×1080 scaled 2× by the compositor (the game sees 960×540) | 32 |
  | 640×480 | 55 to 59 |

  Its X11 and Wayland drivers made the same frames. It sets itself to its lowest
  detail, and draws at its window's size (`canvas_items`, designed at 1280×720), so
  scaling the screen 2× halves both sides with its layout intact. Even so, 32 frames a
  second is half a shooter's rate.
- **Not checked:** sound, and the real TV. With the TV off, both HDMI ports read
  disconnected: the game drew one frame a second, and Godot could not open the HDMI
  sound and played none. Through the headphone socket instead (`ALSA_CARD=Headphones`)
  it played, with three underruns (gaps) in seven minutes at 6 to 8 frames a second;
  nothing was listened to.

It is installed on wizardbox (`~/games/itch-vertsky`, Get Games lists it under
Purchased, where it can be removed). Not in `tested-games/`: it fails "the frame rate
sits at the game's own rate".

### Six lighter ones, tried 2026-11-23

Chosen from the free itch.io games on the list that have a Linux file on itch.io, for
drawing little: pixel art, puzzles, few full-screen effects. Each was installed with
`store/dev/try_untested.py` (under a minute each), run from its own `run.sh` at 1080p on
a screen in memory (the TV was off), and played with a scripted phone on the console's
gamepad page.

| Game | File the store chose | Renderer | Frames a second at 1080p | Phone gamepad | Result |
|---|---|---|---|---|---|
| Kobold Kastilla (Godot 4.2, platformer) | Linux ARM64, native | OpenGL ES | 60, title and play | Start, A and the D-pad all worked | **Plays** |
| Unwin (Godot 3.5, puzzle) | Linux x86-64, Box64 | OpenGL ES 2 | 61 to 63, in play | A and the D-pad worked | **Plays** |
| Forsworn (Godot 4.5, platformer) | Linux ARM64, native | Vulkan (Forward+) | 62 title, 43 to 46 in play, 7,985 buffers | A and the D-pad worked | **Plays on OpenGL ES** (below) |
| Voidbeat (Godot 4.2, platformer) | Linux x86-64, Box64 | Vulkan (Mobile) | 31, its title's full-screen smoke | Nothing answered | Keyboard only |
| Rise of the Penguins GB | Linux x86-64, Box64 | — | — | — | A Game Boy emulator with the game inside: its emulator library (a GDExtension) would not load under Box64, so only its splash showed |
| Super Pentagon (Godot 3.2, arcade) | Linux x86, 32-bit, Box64 | — | — | — | Did not start: it links `libpulse.so.0`, which Box64's 32-bit mode cannot hand to the Pi's own library, and a 32-bit x86 copy is not on the Pi |

Three of six play at the TV's size with phones and no work for the game. What else they
showed:

- **Godot 4's Vulkan renderers cost more here than its OpenGL ES one.** Started with
  `--rendering-method gl_compatibility --rendering-driver opengl3_es`, as PortMaster
  starts every Godot 4 game, Forsworn played at 53 to 57 frames a second with 936
  buffers, against 43 to 46 and 7,985. It looked the same but for its lamps' glow, a
  little wider and brighter. Voidbeat's title stayed at 31 either way, with 297 buffers
  against 2,250. Get Games now starts any untested Godot 4.2 or later game this way
  ([store/README.md](../store/README.md), "Two things borrowed from PortMaster").
- **A game the gamepad cannot move needs keys.** Godot's built-in menu actions answer a
  pad, so a game's menus may work where its play does not. PortMaster's `.gptk` file for
  each game maps a pad's buttons to the keys the game reads (`a = z`, `up = up`): the
  same thing an entry's `run.keys` does here. Get Games now uses them, for the 128
  itch.io games whose map covers the D-pad and A (`store/index/portmaster-keys.json`).
- **Unwin needs no `libpulse`.** Godot 3.5 loads PulseAudio only if it is there; 3.2
  links it, as Super Pentagon showed. `libpulse0` was installed to try, did not help in
  32-bit mode, and was taken off again.
- **An emulator with the game inside** is a wrapper, as "Judge a game from its page"
  says: the itch.io page lists the ROMs (here, dozens of 1.4 to 5.1 MB files).

Kobold Kastilla, Unwin and Forsworn are installed on wizardbox for a check on the TV,
with sound, which none has had. The three that failed were removed with the store's own
remove.

### The itch.io games again, on a Pi 5, 2026-12-10

The nine itch.io games tried on the Pi 4 (all but All Hell Unleashed, a Windows build) were
installed on the owner's Pi 5 (4 GB, the console's image at 0.3.9) by Get Games' own code:
`store/dev/try_untested.py`, and Spelunky Classic HD from the tested list with its new
file. Each was started from the menu on the TV at 1080p (the rest one after another with
[`pi/next.sh`](pi/next.sh), as Get Games' Play starts a game) and played with a virtual
gamepad (`press.py --pad`), as a phone plays it. The frames are those that reached the TV,
counted from the kernel's page flips ([`pi/frames.py`](pi/frames.py)), so 60 is the most.

| Game | File the store chose | Frames a second on the Pi 5 | On the Pi 4 |
|---|---|---|---|
| Spelunky Classic HD | Linux ARM64 (`.tar.gz`), native | 30, the game's own rate, in its opening and in play | 30 |
| Sonic Time Twisted | Linux x86, 32-bit, Box64 | 60 in its opening; 41 in play (27 to 48 each second), 47 standing. Its clock ran at 78% of real time | 59 |
| Kobold Kastilla | Linux ARM64, native | 60, title and play | 60 |
| Unwin | Linux x86-64, Box64 | 60 in play | 61 to 63, off the screen |
| Forsworn | Linux ARM64, native | 60 in play, with its version 1.3 (below) | 53 to 57 |
| Voidbeat | Linux x86-64, Box64 | 60, its smoky title and play | 31, its title |
| VertSky | Linux ARM64, native | 30 at its title, 28 to 29 in the first level | 6, and 5 to 9 |
| Rise of the Penguins GB | Linux x86-64, Box64 | Its splash only: its emulator library (a GDExtension) does not load under Box64 | The same |
| Super Pentagon | Linux x86, 32-bit, Box64 | Does not start: Box64's 32-bit mode cannot load `libpulse.so.0` | The same |

What it showed:

- **Sonic Time Twisted runs slower on the Pi 5 than on the Pi 4.** Two of its threads take
  a whole core each, so the emulation is the limit, not the drawing, and the game slows
  down rather than dropping frames. Unwin and Voidbeat, 64-bit builds through the same
  Box64, hold 60 with a quarter of a core. Why is not known. Two differences to try: the
  Pi 5's kernel uses 16 KB memory pages (the Pi 4's, 4 KB), and the console's Box64 was
  built on a Pi 4 for a Pi 4 (`box64-0.4.4-rpi4`). Not in `tested-games/` for the Pi 5,
  which lists what works. Its picture is the 4x window its seeded settings ask for,
  1696×960, at the TV's lower left.
- **Forsworn's download holds two versions.** `Forsworn_1.3_arm64.zip` has 1.2's program
  and pack beside 1.3's, and the store starts 1.2's. That one closed with a segfault
  (exit 139, after "Parameter "data.tree" is null") as a game began, both times. 1.3's
  program, put in its `run.sh` by hand for one run, played; the store's `run.sh` was put
  back. Fixed the same day: `untested.py` keeps only the newest of programs whose names
  differ only in a version number (`newest`). With it on the Pi, Forsworn was removed
  and installed again, chose 1.3, and began a game from the menu. Consoles get it in the
  next release; one that installed Forsworn before keeps 1.2 until it is installed again.
- **Spelunky Classic HD's file was replaced on itch.io.** The tested list named
  `spelunky_classic_hd-linux-arm64.zip`, itch.io now has a `.tar.gz`, and Get Games refused
  it ("Its files on itch.io have changed since it was tested on this console").
  `tested-games/spelunky-classic-hd.toml` names the new file since this test; consoles have
  it from the next release.
- **Voidbeat plays from a gamepad now**, through PortMaster's keys for it, which Get Games
  has used since 2026-11-23. Its title, at 31 on the Pi 4, made 60.
- **VertSky is held by the graphics**: 12% of one core at 28 to 29 frames a second.

All nine are on the owner's Pi 5, in Get Games under Purchased, where they can be removed.

### Three ready-to-run ports, tried 2026-11-23

The owner asked for Castlevania 2, Sonic Robo Blast 2 and the Doom engines. None of the
three is an itch.io game. Each is one of PortMaster's "ready to run" zips with the game
inside, downloaded from its GitHub releases (the MD5s matched `ports.json`):
`simonsqrev.zip` (71 MB), `srb2.zip` (191 MB) and `doomengines.zip` (75 MB, Crispy
Doom 7.0 and GZDoom 4.14.2 with Freedoom and Doom's shareware WAD).

Every program in them is ARM64 and needs SDL2, which the console's image did not have.
For this test, Debian's packages (SDL2, its mixer and net libraries, FluidSynth and what
they pull in, 21 MB) were unpacked into a test folder and not installed. Each game got
a menu entry whose `run.sh` pointed `LD_LIBRARY_PATH` there. Each was then started from
the menu on the TV, at 1080p, and played for about a minute by a scripted phone on the
console's gamepad page.

Afterwards the owner had SDL2 added to the image
([os-image/README.md](../os-image/README.md), "Packages"). wizardbox got the same
packages from apt, and the entries now use them. The Doom engines' `run.sh` puts the
system's libraries ahead of the port's own `libs`: the port's `libsndfile` wants
`libFLAC.so.8`, which handhelds have and trixie does not, and Debian's `libsndfile`
does the same job.

| Game | Engine | Frames a second | Phone | Result |
|---|---|---|---|---|
| Sonic Robo Blast 2 2.2.9 | Its own, software renderer | 35 of the game's 35, drawn at 960×540 and scaled up. At 1920×1080: 12. At 1280×720: 20. Its OpenGL renderer at 1080p: 9 | A pad. D-pad moves, A jumps, B spins, X and Y turn the camera, Start opens the menu, Select pauses (its `autoexec.cfg`) | **Plays.** Skipped the intro, started Greenflower Zone, collected 7 rings |
| Freedoom: Phase 1, in Crispy Doom 7.0 | Crispy Doom, drawn at twice Doom's 320×200 and scaled up | 74 on Freedoom 2's demo at 1080p (`-timedemo`, off-screen) | Keys. D-pad arrows; A Ctrl fires, and chooses in menus; B Space uses, and backs out of menus; X Alt strafes; Y E changes weapon; Start Esc; Select Tab (map) | **Plays.** Menus, E1M1, picked up items, was killed, restarted |
| Freedoom: Phase 2, in GZDoom 4.14.2 | GZDoom, OpenGL ES at 1080p | 31 to 46 in MAP01, 35 on its menu | Keys, as Crispy Doom's, but A is Enter (bound to fire) | **Plays.** Menus, MAP01, changed weapon, was killed, restarted |
| Castlevania II: Simon's Quest Revamped | GameMaker, its Android build run by PortMaster's `gmloader` | No counter | Keys. D-pad arrows; A `a` jumps; B `s` whips; Y `d` sub-weapon; X `m` inventory; Select Space (map); Start Enter | **Plays.** Through its opening to New Game, then walked, whipped and jumped in the first town; X opened the inventory |

Sound streamed to the TV's HDMI output in all four, and the driver's buffers stayed low
(SRB2 47, Crispy Doom 64, Simon's Quest 59, GZDoom 83 rising to 333). About 3 GB of
memory was left free. Holding Esc ended each, and the menu came back. What they showed:

- **Not every engine sees a pad that arrives after it starts.** A phone's pad always
  arrives after the game starts. GZDoom opens only the pads present at its start, so
  phones press keys instead, as PortMaster has every Doom engine do. SRB2 does see a
  late pad, but gives player 1 the first pad there. With wizardbox's USB Xbox Series
  controller plugged in (it has been since 15:55), the phone became player 2 and did
  nothing in a one-player game. For the test only, the controller was hidden from SDL
  (`SDL_GAMECONTROLLER_IGNORE_DEVICES=0x045e/0x0b12`).
- **A software renderer costs by the pixel too.** SRB2 at the TV's full size made a
  third of its rate. Drawn at a quarter of the pixels and scaled up, it made all of it.
  GZDoom draws at the full 1080p; its `vid_scalefactor` would draw smaller (not tried).
- **Get Games offers them now.** They come only as PortMaster's zips, so Get Games
  has PortMaster as a source of its own beside itch.io
  ([store/README.md](../store/README.md#portmaster)), and the four are in
  `tested-games/` as tested.
- **Whose games these are.** Freedoom (BSD), Crispy Doom and GZDoom (GPL) are free to
  pass on. SRB2 is a fan game of Sega's Sonic. Simon's Quest Revamped is a fan remake of
  Konami's Castlevania II, and its opening screen says it has no affiliation with
  Konami. Its maker gave PortMaster leave to share it (`license/PERMISSION.txt` in the
  zip). Like Sonic Time Twisted, those two are the owner's call for a product list.
- **Not checked:** listening to the sound, real phones, memory over minutes, and
  Simon's Quest's frame rate.

The hand-made entries are gone from wizardbox: Get Games installed the four again
through its PortMaster source (17:33), and each started from the menu as tested.

### Six more, through Get Games, 2026-11-23

Untested ports installed by Get Games' PortMaster source, each started through its own
launch script with the console's stand-in for PortMaster's control folder, from the
menu on the TV, with a scripted phone:

| Port | Kind | Result |
|---|---|---|
| Abuse | native SDL2, reads the pad | **Runs** (once the store made its program runnable: the zip did not say) |
| Bar Hop | GameMaker, gmloader, keys from its map | **Runs**: a level on the TV |
| 8-BIT BUCCANEER | GameMaker, gmloader | Stopped at once: "Illegal instruction". Its loader seems built for the newer ARM cores of some handhelds |
| A7Xpg | native | Needs `libFLAC.so.8`; Debian 13 has `libFLAC.so.14` |
| Snowman Stack | LÖVE, bundled | Needs `libjpeg.so.8` (Ubuntu's name); Debian has `libjpeg.so.62` |
| 2048 | RetroArch core | Needs RetroArch, which the console does not have |

The last three are refused at install now, saying what they need. In the launch
scripts of the 490 ports, 69 need something the stand-in does not give (PortMaster's
runtimes, its patching tools, Weston): refused the same way. A port's own library that
the handhelds' Ubuntu-based systems fill in is the commonest gap seen.

### The PortMaster games again, on a Pi 5, 2026-12-10

The seven ports tried on the Pi 4 that started or stopped there (the four in
`tested-games/` and three untested ones) were installed on the owner's Pi 5 (4 GB, the
console's image at 0.3.9) by Get Games' own PortMaster source, started from the menu on the
TV at 1080p, one after another with [`pi/next.sh`](pi/next.sh), and played with a virtual
gamepad (`press.py --pad`). The frames are those that reached the TV, counted from the
kernel's page flips ([`pi/frames.py`](pi/frames.py)), so 60 is the most.

| Port | Frames a second on the Pi 5 | One core's share | On the Pi 4 |
|---|---|---|---|
| Castlevania II: Simon's Quest Revamped | 60 in its prologue and in the first town | 35% | Plays, no counter |
| Freedoom: Phase 1, in Crispy Doom | 60 in its demo and in play | 27% | 74 timing its demo, off the screen |
| Freedoom: Phase 2, in GZDoom | 60 in its demo and in MAP01, fighting | 21% | 31 to 46 in MAP01 |
| Sonic Robo Blast 2 | 35, the game's own rate, drawn at 960×540: its opening and Greenflower Zone | 27% | 35 |
| Abuse | 60 in play; 40 while its opening text scrolls | 100% | Runs |
| Bar Hop | 60, title and play | 33% | Runs |
| 8-BIT BUCCANEER | 30, steady, at its title, its pirate maker and at sea | 50% | Stopped at once: "Illegal instruction" |

About 3.2 to 3.5 GB of memory was left free in each. What it showed:

- **8-BIT BUCCANEER runs on a Pi 5.** The `gmloader` that stopped on the Pi 4's Cortex-A72
  with "Illegal instruction" plays on the Pi 5's Cortex-A76, which fits a loader built for
  newer ARM cores (not checked in its code). Nothing in Get Games keeps it from a Pi 4,
  where it cannot start.
- **Abuse saw no pad that came after it started.** It reads the pad itself (its PortMaster
  map passes the buttons through and gives only Start, Back, the shoulders and the right
  stick keys or the mouse), and Get Games says "phones are game controllers in it". It
  looks for one once, at its start ("Joystick : not detected" in its log): the virtual pad,
  made after the game had started, did nothing in its menus, and a keyboard played it. A
  phone's pad also arrives after the game starts, so a phone would likely do nothing in it
  either (not tried). It also aims with the mouse.
- **GZDoom holds 60 at 1080p on the Pi 5**, with a fifth of a core, where the Pi 4 made 31
  to 46. SRB2 stays at its own 35 at 960×540; its full 1080p was not tried here.
- **Simon's Quest has a frame rate now**: counting what reaches the TV needs nothing from
  the game, and it holds 60.

The seven are on the owner's Pi 5, in Get Games under PortMaster, where they can be removed.

### The same ports, and three DOS games, on an Orange Pi 4 Pro, 2026-12-14

The seven ports of the section above, and three MS-DOS games from the Internet Archive,
on the owner's Orange Pi 4 Pro (4 GB, two Cortex-A76 cores and six Cortex-A55, an
Imagination BXM-4-64 for graphics) started from
[its dev image](../os-image/orangepi4pro/README.md), on a monitor at 1080p. Each was
installed by Get Games, started as the console starts it, and played with a virtual
gamepad or keyboard. Nobody was at the screen.

**As installed, every one of them was drawn by the processor.** The board's graphics
driver has OpenGL ES through EGL and nothing else, and each game asked for something
else, which Mesa's software OpenGL (llvmpipe) answered. The console now steers a game
to the driver on this board (below), and the second column is the game started by the
console with nothing added by hand.

| Game | As installed, drawn by the processor | As the console starts it now | On the Pi 5 |
|---|---|---|---|
| Castlevania II: Simon's Quest Revamped | 31 in its prologue, 5.4 cores busy, 76 °C | 60 in its prologue and in the first town, 33 to 53% of a core, 55 °C | 60 |
| Freedoom: Phase 1, in Crispy Doom | 19 in its demo, 5.7 cores, 76 °C | 59 to 60 in its demo and in play, 75 to 85% | 60 |
| Freedoom: Phase 2, in GZDoom | 14.5, 7 cores, 90 °C | 105 in MAP01, walking and fighting (99 to 108 each second: it does not wait for the screen), 65%, 68 °C | 60 |
| Sonic Robo Blast 2 | 35, the game's own rate, 3.5 cores | 35 at its title, its opening and in its tutorial level, 22 to 32% | 35 |
| Abuse | 25 while its opening text scrolls, 3.5 cores | 40 on that text, as on the Pi 5; 206 in play (it does not wait for the screen), 68% | 60 in play, 40 on the text |
| Bar Hop | 20.5 at its title, 6 cores, 82 °C | 60 at its title and in play, 36 to 39% | 60 |
| 8-BIT BUCCANEER | 30 at its title, 4 cores | 30 at its title, 32%; 15 at its pirate maker, where the Pi 5 drew 30 (not looked into) | 30 |
| DOOM, in DOSBox | 5.6 in its demo, in slow motion | 35 in its demo, DOOM's own limit, with DOSBox on one whole core | 30 in E1M1 |
| Disney's Aladdin, in DOSBox | Not reached in play: about 10 a second at its title after a minute | 42 running in the first level (40 to 52 a second) | 38 |
| Prince of Persia, in DOSBox | Started, and stood at its title: not measured in play | 12 to 18 in the first level, which is how often the game changes its picture | Not tried |

Beside them: the console's menu drew 60 pictures a second resting and moving along its
row, with a third of a core, and an empty Godot scene 161 a second when it did not wait
for the screen. Between 3.0 and 3.3 GB of memory was free throughout.

**Why a game lands on the processor here**, each seen in one of these games:

1. SDL makes an OpenGL ES context through GLX unless it is told to use EGL
   (`SDL_OPENGL_ES_DRIVER=1`), and on this board GLX is Mesa's software OpenGL. Simon's
   Quest's log named its renderer: "Mesa", and with the setting "Imagination
   Technologies".
2. SDL's own 2D drawing, which scales a picture a game drew itself, picks desktop OpenGL
   unless it is told OpenGL ES (`SDL_RENDER_DRIVER=opengles2`). Crispy Doom, Sonic Robo
   Blast 2 in its software mode and Abuse draw so.
3. A game that names where its libraries are, with the system's folder among them
   (`LD_LIBRARY_PATH`, as the tested ports do for the libraries they carry), finds
   Debian's EGL before the driver's, which is in `/usr/local/lib` and comes first only
   in the linker's own order. Debian's cannot load the driver and draws with the
   processor. Both Freedooms stayed there with the two settings above until
   `/usr/local/lib` was named first.
4. A program that makes its window before it asks for OpenGL ES gets a window for
   desktop OpenGL. GameMaker's loader (`gmloadernext`: Simon's Quest, Bar Hop, 8-BIT
   BUCCANEER) does, and telling SDL to use EGL throughout (`SDL_VIDEO_X11_FORCE_EGL=1`)
   stopped it as it started. A library loaded before it that asks for OpenGL ES as the
   window is made
   ([`sdl-es-first.c`](../os-image/orangepi4pro/sdl-es-first.c)) is what worked.

DOSBox is a fifth case. The console asks it for OpenGL (`output=openglnb`), which is
desktop OpenGL, and DOSBox waits for each picture: DOOM ran in slow motion. With the two
SDL settings and that output, DOSBox stopped as it started (exit code 139), each setting
alone changing nothing. With `output=surface` it hands each picture to SDL, whose drawing
is then the driver's, and `fullresolution=original` has SDL make it the screen's size:
with `desktop` the picture stood in the middle of the screen at its own size.

**What the console does about it.** The board's image has a file of what every game
needs in its environment, `/etc/console/game-env`
([its source](../os-image/orangepi4pro/game-env)), which the session gives a game as it
starts it: the two SDL settings, and three names the store's start scripts read. A
script of Get Games' puts the driver's folder first where it names libraries, starts
GameMaker's loader with that library, and gives DOSBox the board's own settings after
the console's (`for_the_console()` and `BOARD_DOSBOX` in `store/pi/backend/entries.py`).
A Raspberry Pi has no such file, and its scripts do as before. A game installed before
the change keeps its old script until it is installed again.

What else it showed, and what it did not:

- **The frames are counted another way here.** Orange Pi's kernel has no tracing, so
  [`pi/frames.py`](pi/frames.py) cannot count page flips. [`pi/xframes.py`](pi/xframes.py)
  counts the X server's reports that the screen changed (the DAMAGE extension), which
  changes nothing in the game. Against Godot's own counter it read 59.8 for 59 to 60 and
  161.1 for 160 to 162. It counts each picture a program hands over, so one that does
  not wait for the screen reads above 60: GZDoom and Abuse do. Whether those two tear
  on the screen was not looked at.
- **Zink is no way round.** Mesa's OpenGL over Vulkan refuses this driver ("Imagination
  proprietary driver w/o geometryShader is unsupported").
- **A game that needs desktop OpenGL is still drawn by the processor**: nothing here
  gives it another way. None of these seven needs it. Games through Box64 were not
  tried.
- **Get Games does not know the board**: the tested ports show "Unknown", as tested
  only on another board, and nothing is certified for it.
- **The website has them**: the second column's numbers are on its tested games page
  (`https://opengameconsole.org/games/tested/`), in a column for this board beside the
  Pi 5's and the Pi 4's, since 14 Dec 2026. Nothing checks that column against this
  table: change both together.
- **Not tried**: the itch.io games (nobody is signed in to itch.io on this console), a
  phone as these games' gamepad, a real controller, and sound, which nobody heard.
  Abuse was played from a keyboard, as on the Pi 5.

The tools are in [`pi/`](pi/): `xframes.py`, `xlook.sh` (frames, the busiest programs,
memory, the hottest sensor and a screenshot), `xtry.sh` (a game started with more in its
environment for one start) and `get.py` (installs through Get Games as a phone does).

## Why the routes differ

Three limits decided every result.

- **Memory.** About 900 MB is usable. A Linux game through Box64 took 230 MB and left
  420 to 470 MB free. A Windows game brings Wine with it: the compressed swap sat 600 to
  900 MB full in every Wine run, the emulator's process alone took 500 to 670 MB, and on
  Box64 0.4.4 the kernel killed it.
- **Graphics.** The Pi's driver gives desktop OpenGL 3.1. A Linux game's OpenGL calls
  go straight to that driver, because Box64 hands them to the native library. A Windows
  game calls Direct3D, which Wine turns into OpenGL. On this driver that reaches
  Direct3D 9 level unaided, and every small draw became a round trip that flushed the
  GPU about 20 times a frame. No game or Wine setting changed that.
- **Processor.** Translating x86 cost little for game logic: the same game used 41% of
  a core through Box64 and 14% natively. It was too much for a cycle-accurate emulator,
  whose core thread sat at 96% of a core and still made only 48 fps.

## Judge a game from its page

Work down the list. You are done when you can say which row of the table above the game
should behave like, before downloading anything.

1. **Read the download list for a Linux file.**
   - `arm64` or `aarch64` in the name: it runs natively. This is the best case.
   - `x86_64`, `amd64`, `.AppImage`, or just `linux` or `Ubuntu`: it goes through Box64.
   - No Linux file: go to step 4.
2. **Read "Made with" under More information.**
   - GameMaker: both versions tried work. Studio 1.4 exports a 32-bit program, which
     needs Box64 0.4.4. Studio 2 exports 64-bit.
   - Any other engine is untested here. Hold it to the two limits above: OpenGL 3.1 at
     most (or OpenGL ES 3.1), and a few hundred megabytes of memory.
3. **Check it is a game and not a wrapper.** A ROM in the file list (`.nes`, `.gb`,
   `.sfc`) or an emulator's name means the download is an emulator plus a ROM. The ROM
   in a native ARM emulator is the route to try. That has not been tried yet.
4. **Windows only: expect a quarter speed, or crashes.** Pick another game.
5. **Note the controls.** Every game here wants a keyboard or gamepad.

## Check the download

```sh
file TheGame                          # which kind of program it is
readelf -d TheGame | grep NEEDED      # the libraries it wants
box64 TheGame.AppImage --appimage-extract    # an AppImage unpacks itself, under Box64 too
```

| `file` says | Route |
|---|---|
| `ARM aarch64` | native |
| `ELF 64-bit ... x86-64` | either Box64 |
| `ELF 32-bit ... Intel 80386` | Box64 0.4.4 only |
| `PE32` or `PE32+` | Windows: Wine |

A GameMaker game has `assets/game.unx` beside the program and prints `YoYo Games Linux
Runner` as it starts.

itch.io turns scripted downloads away in bursts (HTTP 429): wait 20 to 45 s and try
again. Its browse pages refuse scripts outright (403). A "name your own price" page has
a second step that did not work from a script, so the Spelunky file tested is the
same-named 1.2.2 build from the author's GitHub release, which the itch page links.

## Test it on the Pi

The scripts are in [`pi/`](pi/), copied from `~/box64-test` on the Pi, which also holds
the games, Wine and the built Box64. Each run takes the TV from the menu
(see "Checking a game on the Pi" in [CLAUDE.md](../CLAUDE.md)).

1. **Copy the game** to `~/box64-test/<name>/` and write a launcher from
   `pi/run-sch-x64.sh` (64-bit), `pi/run-stt-linux.sh` (32-bit) or
   `pi/run-sch-arm64.sh` (native).
2. **Probe it without a display**: `BOX64_LOG=1 box64 ./TheGame` over SSH. It will stop
   for want of a screen. Before that, every library line must say `Using
   native(wrapped)` or `Using emulated`. Fix each `Error loading needed lib` from the
   table below.
3. **Put it on the TV** with the frame-rate log on: `pi/sch-go.sh` is the pattern. Mesa
   writes two numbers a second to `hud/fps` when the launcher exports
   `GALLIUM_HUD=fps` and `GALLIUM_HUD_DUMP_DIR`. This works for any OpenGL program.
4. **Play for a minute** with `pi/press.py` (the menu's key presser with more keys)
   while `pi/sample2.sh` samples memory, heat and processor.
5. **Check the game's speed against a clock**, and not only the frame rate. A game that
   cannot keep up slows down rather than dropping frames: Sonic's Windows build showed
   17 seconds on its timer after 69 real ones. Check the other way too. Spelunky's
   level timer gains 55 s in a real minute through Box64, and does exactly the same in
   its native build, so that is the game and not the emulation.
6. **Start it six times** (`pi/sch-starts.sh`) and **quit through the game's own
   menu**.
7. **Put the menu back**: `sudo systemctl stop kiosk; sudo systemctl start console`.
8. **List it**, if it works: add a file to [`../tested-games/`](../tested-games/README.md),
   written from the launcher, with the hardware it ran on, and build the store's list
   from it (that README has the fields and the steps).

A game works when all of these hold:

- the frame rate sits at the game's own rate through a minute of play;
- its clock keeps real time, or matches a native run;
- every start comes up;
- its own menu closes it;
- a few hundred megabytes stay free.

## Fixes, by symptom

Linux builds:

| Symptom | Cause | Fix |
|---|---|---|
| `Error loading needed lib libGLU.so.1` (or `libopenal`) | Box64 passes these to the ARM64 library, and it is not installed | `apt install --no-install-recommends libglu1-mesa libopenal1` |
| `Error loading needed lib libstdc++.so.6`, `libgcc_s`, `libssl.so.1.0.0` | These must be x86 copies | Add the game's own `lib` folder, and Box64's `x64lib` or `x86lib`, to `BOX64_LD_LIBRARY_PATH` |
| The game starts and ends at once, no window | It is an X11 program and the console has no X | `apt install --no-install-recommends xwayland`; the kiosk compositor then starts it |
| A 32-bit game segfaults just after `g_context is set as current` | Box64 0.3.4's 32-bit mode returns `glob()` results in the 64-bit layout | Box64 0.4.4 |
| `free(): invalid pointer` under `pa_context_new`, during `Audio_Init` | The game's bundled x86 PulseAudio calls into Box64's native X wrapper | Give Box64 a native `libpulse` to pass calls to: `LD_LIBRARY_PATH=~/box64-test/native-libs/lib` (Debian's packages unpacked there, not installed) |
| `PulseAudio context failed to connect` | The console runs no PulseAudio | Nothing. Sound goes through OpenAL to ALSA |
| The picture is tiny, in the bottom left | GameMaker Studio 1.4's full screen does not scale under the kiosk compositor | The game's own window size option ("Window 4x" gives 1704×960). Studio 2 fills the screen unaided |
| Segfault in `XTextWidth` | The game raised an X11 dialog box | Seen once, in Sonic's save screen. The trigger was not found |

Windows builds through Wine:

| Symptom | Cause | Fix |
|---|---|---|
| `Invalid window handle` at the first window | Wine's Wayland driver wants `libxkbregistry` | `apt install libxkbregistry0` |
| The window is black, Direct3D 10 or 11 game | Wine reaches Direct3D 9 level on OpenGL 3.1 | `MESA_GL_VERSION_OVERRIDE=3.3 MESA_GLSL_VERSION_OVERRIDE=330` |
| The whole Pi freezes and the watchdog restarts it | The game's interface went through ANGLE to Direct3D 11 with that override on | `WINEDLLOVERRIDES=av_libglesv2=d` |
| Killed at start, or up but ignoring keys, on Box64 0.4.4 | It takes about 160 MB more than on 0.3.4 | Box64 0.3.4 for Wine |
| A fifth to a quarter of full speed | Direct3D through Wine on this driver | None found |

## Box64 on this Pi

Two versions are there, and each launcher picks one (`pi/env.sh`).

| | Where | Use it for |
|---|---|---|
| 0.3.4 | `/usr/bin/box64`, Debian's package | Wine |
| 0.4.4 | `~/box64-test/box64-0.4.4/build/box64`, built from the official source, not installed | Linux games, and the only one for 32-bit ones |

Debian's package also registers 0.3.4 with the kernel (`/proc/sys/fs/binfmt_misc/box64`),
so an x86-64 program started by its own name runs through 0.3.4 without being asked.
Start a game with `$BOX64BIN ./TheGame`, as the launchers do, to choose the version.
32-bit programs are not registered at all.

Building 0.4.4 on the Pi (`cmake .. -D RPI4ARM64=1 -D CMAKE_BUILD_TYPE=RelWithDebInfo
-D BOX32=ON -D NOGIT=ON`) took about 80 minutes and two tries:

- Run `make -j1` for the dynarec files and `-j2` for the rest. Each dynarec file takes
  about 320 MB to compile, and `-j3` ran the Pi out of memory until its watchdog
  restarted it.
- `src/tools/gtkclass.c` cannot be compiled in 1 GB. It was compiled on the Mac with
  `clang -target aarch64-unknown-linux-gnu --sysroot=<a copy of the Pi's /usr/include>`
  and the flags `make -n` prints, and the object file copied into
  `build/CMakeFiles/mainobj.dir/src/tools/`.

Xwayland is installed for the Linux games, and that changes one thing for every other
program: the kiosk compositor now sets `DISPLAY`. A Godot game started without
`--display-driver wayland` would pick X11. The menu and its games pass that flag.

## Not yet known

- **Gamepads.** A virtual Xbox pad did nothing in Spelunky at its default settings (it
  has a gamepad configuration menu, not explored). Sonic's Linux build has an input
  method option, not tried. A real pad has not been plugged in.
- **Phones.** A game that reads only a keyboard can be played from a phone when its
  index entry has `run.keys`: the console's gamepad page then presses those keys
  (`keys` in the menu entry; [menu/README.md](../menu/README.md#a-gamepad-for-games-with-no-page-of-their-own)).
  Spelunky's and Sonic's maps are in `store/index/games.json`, read from their controls;
  neither has been played that way yet (TASK-8). The pad probe, as a keyboard game,
  showed a phone's A, B and Start arriving as Z, X and Escape. A phone can leave any of
  them with Home.
- **Other engines**: Unity, Godot, LÖVE, Java, Electron.
- **Long sessions.** Each game was played for a minute or two.
- **Sound.** A stream was open to HDMI in every run; nobody has listened to it.
- **Menu entries.** None of these games is in the console's menu yet. The store
  ([../store](../store/README.md)) lists Spelunky's ARM64 build and Sonic's Linux build
  and writes their menu entries, but nobody has signed in to itch.io through it, so
  neither has been installed that way.

## What is installed, and how to remove it

On the Pi, `~/box64-test` is 1.8 GB and its `README.txt` lists every folder.
`tv-sch.sh` and `tv-stt.sh` there put the two playable games on the TV. From apt:
`box64`, `libxkbregistry0`, `xwayland`, `libglu1-mesa`, `libopenal1`.

```sh
rm -rf ~/box64-test ~/.cache/box64 ~/.config/SonicTimeTwisted ~/.config/SpelunkyClassicHD
sudo apt purge --autoremove box64 libxkbregistry0 xwayland libglu1-mesa libopenal1
```

PortMaster's ports need SDL2, which is part of the image and stays. They are removed
in Get Games, like any game it installed.
