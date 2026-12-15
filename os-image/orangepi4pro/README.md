# The SD card image for an Orange Pi 4 Pro

`build.sh` makes the console's image for an Orange Pi 4 Pro out of Orange Pi's own
Debian image for the board, in Docker, in a few minutes. The menu runs there
on an X server, since the board's graphics driver draws for nothing else, and the
image carries two drivers Orange Pi's kernel lacks, so that phones can be gamepads.
One board has been started from it (13 Dec 2026), and its owner set it up from a
phone: [What has and has not been checked](#what-has-and-has-not-been-checked).

## Download a card

Choose one of the [0.3.10 images](https://github.com/normand1/open-game-console/releases/tag/orangepi4pro-image-0.3.10)
for the **Orange Pi 4 Pro (A733)**. Raspberry Pi and Orange Pi 5 cards use
different boot files.

| Hardware | SD card image |
|---|---|
| Most boards, including those with USB webcams | [Standard image](https://github.com/normand1/open-game-console/releases/download/orangepi4pro-image-0.3.10/open-game-console-0.3.10-orangepi4pro.img.xz) |
| One [OV5647 ribbon camera on CAM1](camera/README.md) | [OV5647 image](https://github.com/normand1/open-game-console/releases/download/orangepi4pro-image-0.3.10/open-game-console-0.3.10-orangepi4pro-ov5647.img.xz) |

Download the matching `.sha256` file to the same folder. On a Mac, run
`shasum -a 256 -c open-game-console-0.3.10-orangepi4pro.img.xz.sha256`
for the standard file. On Linux use `sha256sum -c` with the same filename.
For the camera file, add `-ov5647` before `.img`. Look for `OK`.

Choose **Use custom** in [Raspberry Pi Imager](https://www.raspberrypi.com/software/)
and select the packed `.img.xz`. Choose a spare microSD card of at least
16 GB. **Writing the card erases it.** Skip OS customization and let Imager
verify the write. Connect HDMI and, if available, Ethernet before first power-on.
The system grows to fill the card and shows the setup guide on the TV.

Already running Open Game Console? Choose **Update** in the system menu to
keep your games and saves. The software update covers the menu and store.
For the optional camera driver on an existing card, see
[the installation instructions](camera/README.md#on-a-card-already-running-the-console).

## Board details

| | |
|---|---|
| Chip | Allwinner A733: two Cortex-A76 and six Cortex-A55 |
| Graphics | Imagination BXM-4-64 (PowerVR), with the chip maker's own closed driver |
| Memory | 4 GB on the board tried |
| Screen | One HDMI 2.0 socket |
| Network | Ethernet, and Wi-Fi 6 with Bluetooth (an AIC8800) |
| Power | One USB-C socket, 5 V 3 A |

It is not an Orange Pi 5, whose chip is another maker's: no image for that board
starts this one, [os-image/orangepi5](../orangepi5/README.md)'s among them.

[BOARD.md](BOARD.md) has the board itself, by subject, with how each fact is known:
how to tell it from another Orange Pi, its hardware as read on it, what Orange Pi's
image comes with, what its kernel lacks, which graphics calls its driver answers,
how to work on it over SSH, and what nobody has tried.

## What it runs on

Orange Pi's own image, `Orangepi4pro_1.1.0_debian_trixie_desktop_xfce_linux6.6.98`:
Debian 13 with Allwinner's kernel 6.6.98, from the board's page on orangepi.org,
which sends a browser to Google Drive for it. Nothing else is known to start this
board: Armbian has no image for it, and the mainline kernel does not know the chip.
The desktop image is the one to take: the graphics driver comes with its X server
(the package is `xserver-xorg-img-bxm`), and the server image has neither.

It is the maker's system and not a plain Debian, and the image changes what it
can of that ([What the build changes](#what-the-build-changes)). What it cannot:
the boot loader, the kernel and the graphics driver exist from Orange Pi alone.

## The graphics driver draws for X11 programs alone

The console's menu is started under cage, a Wayland compositor, on every other
board. Here that cannot be:

- The driver's EGL has the X11, GBM, surfaceless and device platforms and no Wayland
  one, and its Vulkan has surfaces for X11 only.
- Under cage a program that draws with it crashes as it starts. `es2gears_wayland`
  and Godot both did, inside the driver's `dri2_initialize_x11`: handed a Wayland
  display, it takes it for an X11 one.
- Xwayland under cage fares no better: cage refuses its buffers, and then dies.

On an X server the same driver gives Godot OpenGL ES 3.2. So on this board the
session has an X server in the compositor's place:

- `/etc/console/display` holds `x11`, written by `CONSOLE_DISPLAY=x11 setup-pi.sh`
  and kept by every later set-up, an update's too.
- `menu/pi/start-console.sh` reads it, and starts `xinit` where it would start cage:
  an X server with no desktop, on the service's own terminal, with no cursor and no
  screen blanking.
- `menu/pi/x11-session.sh` is what that server runs: `matchbox-window-manager`, which
  gives each window the whole screen with no title bar, as cage does, then the
  session.
- `session.py` tells the two apart by `WAYLAND_DISPLAY`: it names `x11` to Godot,
  and sets the screen's size with `xrandr` where it would with `wlr-randr`. Get
  Games' screen, the ROM player's settings and the stream player do the same.
- A game whose command names `--display-driver wayland` still starts: Godot says the
  Wayland display failed, and goes on with X11.

The other way would be to build the open half of the driver again with its Wayland
platform (Mesa 24.0.1 with Imagination's patches). Not tried.

## Games are steered to the graphics driver

The driver supports Vulkan on X11 and OpenGL ES through EGL. Desktop OpenGL
and GLX go through Mesa's software renderer. Seven ports and a DOS game, as Get
Games installed them, drew 5.6 to 35 pictures a second at 1080p with four to seven of
the eight cores busy and the board at up to 90 °C
([the measurements](../../third-party-games/README.md#the-same-ports-and-three-dos-games-on-an-orange-pi-4-pro-2026-12-14)).
So the image has three files that steer a game to the driver:

- `/etc/console/game-env` ([`game-env`](game-env)): what every game needs in its
  environment, a `NAME=VALUE` a line. The session reads it each time it starts a game
  (`board_env()` in `menu/pi/session.py`), and a console with no such file, which is
  every Raspberry Pi, gives a game nothing more. It tells SDL to make an OpenGL ES
  context through EGL and to do its own 2D drawing with OpenGL ES, and names three
  things to the store's start scripts: the folder the driver's libraries are in, to
  keep first where a game names its own; the library below; and the file below.
- `/usr/local/lib/console/sdl-es-first.so` ([`sdl-es-first.c`](sdl-es-first.c), built
  by the build): loaded before a program that makes its window before it asks for
  OpenGL ES, it asks first. GameMaker's loader, which several PortMaster ports are
  played through, is such a program, and Get Games starts it so.
- `/etc/console/dosbox.conf` ([`dosbox.conf`](dosbox.conf)): DOSBox's settings on this
  board, read after the console's own for a game. The console asks DOSBox for OpenGL,
  which here is the processor's; this file has it hand each picture to SDL.

With them the same games drew 30 to 105 pictures a second with a fifth to four fifths
of one core. A game that needs desktop OpenGL has no way to the driver, and is still
drawn by the processor. Mesa's OpenGL over Vulkan (Zink) refuses this driver.

The two SDL settings go to every game the console starts, and one program was found
that they stop: DOSBox with its OpenGL output, which is why its file is read with
them. Another program that draws with SDL's own drawing first and desktop OpenGL after
may stop the same way. None is known.

## A Short Hike

Install the Linux x86-64 version from your own itch.io library in Get Games.
Open it from the menu and allow about 30 seconds for the title. Press **A** on
a controller or **Z** on a keyboard. Use **Start → Save and Quit** to save
before returning to the console with Home. The game is sold separately.

Starting with console 0.3.10, [the launcher](../../menu/pi/short_hike.py)
recognizes the 4 Pro, itch.io game 424895, `AShortHike.x86_64` and the store's
Box64 0.4.4 launcher. It requests Vulkan, one Unity worker and a 720p picture.
The initial graphics options favor speed. Changes made in the game persist.
Saves remain in `~/.config/unity3d/adamgryu/A Short Hike`. The game's private
temporary directory discards Unity's Vulkan pipeline cache since reading it on
the next launch caused crashes. Other games keep their own settings.

On a single HDMI-1 screen at 1080p60 that also offers 720p60, the launcher
switches to 720p for the game and restores 1080p on exit. To keep 1080p,
create `~/.local/share/itch-a-short-hike/keep-display`. The card includes
Pillow and Python Xlib for the loading message. Older cards without those
packages still get the game settings when updated.

On 14 Dec 2026, the tested settings averaged 53.7 full-screen updates per
second during movement, up from 33.0 with the first working Vulkan settings.
These were X11 DAMAGE measurements along the same 24-second route from the
cabin, with two runs before tuning and four after. Six consecutive starts
reached the island, and four Save and Quit / Continue cycles restored the test
save. Those checks used the existing card, Unity 2021.3.45f2 and a 60 Hz
monitor. The route and display affect the result.

## Build it

1. Download `Orangepi4pro_1.1.0_debian_trixie_desktop_xfce_linux6.6.98.7z` in a
   browser, from the board's page on orangepi.org (Debian Image). No script fetches
   it: the page sends a browser to Google Drive.
2. `os-image/orangepi4pro/build.sh --base=FILE`, or with `--dev` for an image with
   this Mac's SSH key and SSH on. It checks the archive and the image inside it
   against the sums it names, fetches the other parts into `os-image/parts/`
   (Godot and Box64, which are the Raspberry Pi image's, and three files of Linux
   6.6.98 from kernel.org, each checked against a sum too), and makes
   `deploy/DATE-open-game-console-orangepi4pro.img`, 7,400 MiB.
3. For a single **OV5647 ribbon camera on CAM1**, add `--ov5647`. This builds
   `…-orangepi4pro-ov5647.img` (or `…-ov5647-dev.img`). Other sensors use
   different driver settings. See [camera support](camera/README.md) for
   installation on an existing card and checks on the board.

It needs Docker on an arm64 machine, since the image's own programs run as it is
made, and 16 GB free. `../check.sh` does not know this board: `make-image.sh` looks
at what the image must have before it closes it.
To compare the console files on the card with a downloaded software release,
run `os-image/same-as-release.sh --board=orangepi4pro IMAGE.img console-VERSION.tar.gz`
from the root of the repository.

## What the build changes

- **Where packages come from.** Orange Pi's image takes Debian's packages from a
  mirror at Huawei Cloud and Docker from one at Aliyun. The image names Debian's own
  servers (`deb.debian.org`, `security.debian.org`): the packages are the same, and
  signed by the same keys. Docker is taken off, since nothing of the console uses
  it, and so is any setting that names a mirror for Python's packages. Chrome's
  source stays: it is Google's own. The owner asked for this (13 Dec 2026). What was
  on Orange Pi's image already is as Orange Pi built it.
- **Gamepad drivers.** Orange Pi's kernel is built without `uinput`
  (`CONFIG_INPUT_MISC` is off), which is how the console makes a phone a gamepad,
  and without `xpad`, for Xbox pads on USB. Both are Linux's own. They are built as
  modules from kernel.org's source at the kernel's version, against the kernel's
  headers, which the image carries as a package in `/opt`, and `uinput` is loaded as
  the board starts. The drivers for PlayStation's and Nintendo's pads are not built.
- **Accounts.** `root` and `orangepi` have no password after the build, where each
  had the one Orange Pi's manual prints, and root may not sign in over SSH. The
  console's user is `pi`, as on the other images, with a random password kept
  nowhere. An image has no SSH host keys and SSH off; a dev image has SSH on, for the
  one key.
- **The console.** The steps a Raspberry Pi image runs (`../stage-console`), with
  `CONSOLE_DISPLAY=x11`. The desktop is off at start-up, the sound server is masked
  so that games play through ALSA's own devices, and the system's dnsmasq and
  hostapd are off, which would hold the port the console's own Wi-Fi network needs.
- **What Orange Pi's desktop starts and a console does not use** is off: a VPN
  server that listens on the network (strongSwan, UDP ports 500 and 4500), OpenVPN,
  the print server and the braille display's service. Their packages stay: they are
  Debian's.
- **Orange Pi's first-start script** (`orangepi-firstrun`) is off. It makes new SSH
  host keys and then restarts the SSH server, which starts one that was off. The
  rest of it sets up a desktop and times the card by writing to it. The card still
  grows to fill itself on the first start: another service does that.
- **What steers a game to the graphics driver**: `/etc/console/game-env`,
  `/etc/console/dosbox.conf` and a small library built from `sdl-es-first.c`
  ([above](#games-are-steered-to-the-graphics-driver)).
- **The name** is `open-game-console`, as every console's.

## What the console's software tells apart on it

- The boot settings are in `/boot/orangepiEnv.txt`: Orange Pi's system is made from
  Armbian, and its boot script reads the same lines Armbian's does. `setup-pi.sh`
  and the Wi-Fi country's helper write there where there is no `armbianEnv.txt`.
- The sound cards: HDMI is `allwinnerhdmi`, and the headphone socket's codec, an
  ES8389, is `sndi2s4` (`CARDS` in `session.py`).

## What does not work, or is not known to

- PlayStation's and Nintendo's controllers have no driver in this kernel. Plugged
  in, they are whatever the kernel's plain driver for such devices makes of them.
- Nothing draws under cage here, so nothing made for Wayland alone runs.
- A game that needs desktop OpenGL is drawn by the processor
  ([above](#games-are-steered-to-the-graphics-driver)).
- Get Games does not know the board: a game tested on a Raspberry Pi shows "Unknown"
  here, and nothing is listed as tested on it.
- The first console set up on this board, by hand on its card, stopped with the
  card giving read errors while a large package was installed on it. Whether the
  card, the power supply or the kernel's driver for the card was at fault is not
  known.

## What has and has not been checked

On the one board, on 13 Dec 2026, with nobody at its screen. First by hand, on a
card started from Orange Pi's image, with the console's files copied over SSH:

- The menu drew 145 times a second, the most its low-processor mode allows, in a
  window on the desktop and as the only program of an X server at 1080p. Its screen
  was a 4K monitor, which the session put at 1080p.
- Set up and restarted, the board came up on the console by itself: the menu was
  loaded 6.4 s after it was started, 40 s after the kernel, on the guide's first
  page. The phone page answered on port 8080, the receiver for games from a computer
  announced itself, and the look for an update found none.

Then the image, on the Mac:

- It builds, and what `make-image.sh` looks at holds: the X server's programs, the
  display file, the service, the boot settings, and that what the build turns off
  is off. Read back from the image: a start-up archive U-Boot will take, both
  drivers built for the kernel's own version and named in its list of modules,
  Debian's servers and Google's as the only package sources, and no account with a
  password anybody knows.
- The menu's tests pass, with 12 for this board's boot settings, display and
  start-up (`pi/dev/test_boot_settings.sh`) and 8 for its screen's size and sound
  cards (`pi/dev/test_display.py`).

Then the board, started from a dev image on the same card, written again:

- It came up on the console by itself, with the card grown to fill itself and no
  error from the card in the kernel's log.
- `uinput` was loaded as it started. The console's virtual Xbox 360 controller,
  keyboard and mouse (`menu/pi/vpad.py`) were made over SSH, and a button pressed
  through the controller was read back from the kernel's device for it, which had a
  joystick device beside it that `pi` can read. `xpad` loaded when asked. No real
  Xbox pad was plugged in.
- Its owner set it up and played on it from a phone, as the console's log has it:
  the phone scanned the TV's code and was trusted, set the time zone, answered the
  question about children, and opened Get Games. There the Internet Archive source
  was turned on from the phone (1 min 52 s, DOSBox from Debian's own servers), and
  Prince of Persia was installed and started. The console served the phone its
  gamepad, with the touchpad a key away, and 50 s later Home held on the phone
  ended the game. The menu was back 2.4 s after it was started.
- Read on the board: of its 1,590 packages, 17 are in no package source the image
  names, which is what Orange Pi alone supplied: the kernel and its device tree, the
  boot loader, the firmware, the graphics driver's X server, Allwinner's video and
  camera libraries, `wiringpi`, and Orange Pi's own settings, tools and desktop
  packages. The others are at versions Debian's archive or Google's has. Their
  files were not compared with Debian's.
- No program for reaching the board from outside but the SSH server a
  dev image has, and nothing that reports where it is. A script of Orange Pi's asks
  two websites for the board's public address and country to offer a time zone, at
  root's first sign-in, which this image has not got: root has no password, and the
  mark that starts the script is taken away.
- That first start is where the first-start script changed the SSH host keys, and
  where the VPN server, the print server and the braille service were found
  running. The build turns all four off since, and no board has been started from an
  image made after that.

Then games, on 14 Dec 2026, on the same card, with nobody at its screen:

- Seven PortMaster ports and three DOS games were installed through Get Games,
  started as the console starts them and played with a virtual gamepad and keyboard:
  as installed, and again once the console steered them to the graphics driver. The
  table and what it showed are in
  [the other games' write-up](../../third-party-games/README.md#the-same-ports-and-three-dos-games-on-an-orange-pi-4-pro-2026-12-14).
  The menu drew 60 pictures a second, resting and moving, with a third of a core.
- That card had the three files copied to it by hand, with the session's and the
  store's changed files, and its games installed again. An image was then built with
  them, and read back: the three files are on it. No board has been started from it.
- Prince of Persia, installed the day before, had its start script changed by hand to
  what the store writes now: with the SDL settings and its old script it stopped as it
  started.
- With [the OV5647 camera files](camera/README.md) installed on the running
  card, the menu found the camera on CAM1. After a reboot, Punch Quarry
  received a live picture through the normal launcher. A fresh `--ov5647`
  image also built successfully. The running board kept its existing card.

On 15 Dec 2026 both [0.3.10 cards](#download-a-card) were built from the
same clean checkout of the [software tag](https://github.com/normand1/open-game-console/tree/v0.3.10).
Each card passed these checks before publication.

- A read-only filesystem check, the Allwinner boot header, the 4 Pro device
  tree, the root partition UUID and the header and payload checksums of
  `boot.scr`, `uImage` and `uInitrd`.
- All 344 console files matched the signed update. Each package list matched
  the 1,585 installed packages. SSH was disabled and the machine ID empty.
  No host keys, saved networks, store database or installed games were found.
  Only the OV5647 image contained the camera driver and service.
- In an offline ARM container with a temporary home and X11 software rendering,
  the setup guide, game menu and Get Games appeared at 1080p. The phone remote
  still answered after 45 seconds and the store served its own page. A test
  program ran twice through the store's Box64 launcher with the A Short Hike
  arguments. The loading message appeared and cleared. The standard card also
  ran at 720p.

These tests used the cards' programs. Physical boot and the PowerVR driver
on the new cards remain unverified.

Not checked, which is still most of it:

- What its owner saw and heard is not written down here: whether the screen tears,
  with no compositor between a program and the screen, how the game ran, whether
  its sound came out of the TV (the session chose the HDMI card), and how the
  phone's buttons felt in it.
- A real controller, on USB or Bluetooth.
- Wi-Fi, the console's own Wi-Fi network, Bluetooth, the TV's remote over HDMI-CEC
  (the board has `/dev/cec0`; its monitor did not answer), other camera models, an update taken,
  the streaming row, the ROM player and the stream player's settings for an X server.
- Other itch.io games beyond [A Short Hike](#a-short-hike), GOG's games
  (including ScummVM), and a phone as the gamepad of the ports that were measured.
- Whether a game that does not wait for the screen tears on it: GZDoom drew 105
  pictures a second and Abuse 206.
- An image with no way in: it builds and its checks pass, and no board has been
  started from one.
