# The console on an Orange Pi 4 Pro

An Orange Pi 4 Pro runs the console's menu: one board has, since 13 Dec 2026, made
into a console over SSH from Orange Pi's own Debian. **There is no image file for
this board yet**, and phones cannot be its gamepads until its kernel has two drivers
it was built without: [What does not work](#what-does-not-work).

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

## What it runs on

Orange Pi's own image, `Orangepi4pro_1.1.0_debian_trixie_desktop_xfce_linux6.6.98`:
Debian 13 with Allwinner's kernel 6.6.98, from the board's page on orangepi.org,
which sends a browser to Google Drive for it. Nothing else is known to start this
board: Armbian has no image for it, and the mainline kernel does not know the chip.
The desktop image is the one to take: the graphics driver comes with its X server
(the package is `xserver-xorg-img-bxm`), and the server image has neither.

It is the maker's system and not a plain Debian: its packages come from mirrors at
Huawei Cloud and Aliyun, the accounts `root` and `orangepi` have a password that is
printed in the manual, and SSH is on with it. `install.sh` changes none of that.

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

## Make a console of one

1. Write Orange Pi's image to a card, and start the board from it with a network
   cable in. It names itself `orangepi4pro`.
2. On the Mac, `os-image/build.sh --parts` fetches Godot and Box64, if they are not
   in `os-image/parts/` already.
3. `os-image/orangepi4pro/install.sh orangepi@ADDRESS` copies the console to the
   board and runs `make-console.sh` there as root: the packages, butler and Get
   Games' runtimes, `setup-pi.sh` with the X11 display, the desktop turned off at
   start-up, the sound server masked so that games play through ALSA's own devices,
   and the system's dnsmasq and hostapd turned off, which would hold the port the
   console's own Wi-Fi network needs.
4. Restart the board. It starts on the console.

`sh ~/console/setup-pi.sh undo`, `sudo systemctl enable lightdm` and
`sudo systemctl set-default graphical.target` give the desktop back.

## What the console's software tells apart on it

- The boot settings are in `/boot/orangepiEnv.txt`: Orange Pi's system is made from
  Armbian, and its boot script reads the same lines Armbian's does. `setup-pi.sh`
  and the Wi-Fi country's helper write there where there is no `armbianEnv.txt`.
- The sound cards: HDMI is `allwinnerhdmi`, and the headphone socket's codec, an
  ES8389, is `sndi2s4` (`CARDS` in `session.py`).

## What does not work

- **Phones as gamepads, and everything else the console presses for a player.**
  Orange Pi's kernel is built without `uinput` (`CONFIG_INPUT_MISC` is off), which
  is how the console makes its virtual controllers and keyboards: the gamepad a
  phone is given in a game with no page of its own, the touchpad, remapped buttons,
  the keys of the TV's remote in a game. A game with a page of its own for phones
  does not need it, and nor does the menu's remote.
- **Xbox controllers on USB.** The kernel has no `xpad` driver either, nor the
  drivers for PlayStation's and Nintendo's pads.
- Both are small drivers of Linux's own, and the image carries its kernel's headers
  (`/opt/linux-headers-current-sun60iw2_1.1.0_arm64.deb`), so they can be built for
  it as modules. That has not been done.

## What has and has not been checked

On the one board, on 13 Dec 2026, over SSH with nobody at its screen:

- The menu drew 145 times a second, the most its low-processor mode allows, in a
  window on the desktop and as the only program of an X server at 1080p. Its screen
  was a 4K monitor, which the session put at 1080p.
- After `install.sh` and a restart the board came up on the console by itself: the
  menu was loaded 6.4 s after it was started, 40 s after the kernel, on the guide's
  first page. The phone page answered on port 8080, the receiver for games from a
  computer announced itself, and the look for an update found none.
- Box64 and butler each ran and said their versions.
- The menu's tests pass on the Mac, with 12 more for this board's boot settings,
  display and start-up (`pi/dev/test_boot_settings.sh`) and 8 for its screen's size
  and sound cards (`pi/dev/test_display.py`).

Not checked, which is most of it:

- No person has looked at the screen: whether it tears, with no compositor between
  the menu and the screen, is not known.
- No phone has opened the page, no game has been started, and no sound has been
  heard: the session chose the HDMI card, and nothing was played.
- Wi-Fi, the console's own Wi-Fi network, Bluetooth, the TV's remote over HDMI-CEC
  (the board has `/dev/cec0`; its monitor did not answer), a camera, an update taken,
  Get Games, the streaming row, the ROM player and the stream player's settings for
  an X server.
- `install.sh` itself: the board was set up by hand with the same steps, before the
  script was written from them.
