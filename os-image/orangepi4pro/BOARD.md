# The Orange Pi 4 Pro: what is known of the board

What was found out about the board while the console was made to run on it and games
were measured there, from 12 to 14 Dec 2026, by subject. One board has been looked at:
its owner's, version 1.3.2 with 4 GB of memory, started from
[this folder's dev image](README.md). Nobody was at its screen while anything here
was read or measured.

Each fact says how it is known:

- **read**: what the board said of itself over SSH, the last time on 14 Dec 2026;
- **measured**: counted while something ran there;
- **page**: from Orange Pi's page for the board, and seen by nobody here;
- **not tried**: nobody has done it.

The image is in [README.md](README.md): how it is built, what the build changes, and
what was checked. The games are in
[the other games' write-up](../../third-party-games/README.md#the-same-ports-and-three-dos-games-on-an-orange-pi-4-pro-2026-12-14).
This file is the board under both.

## Which board it is

Orange Pi's boards are different computers under names that differ by a digit. An
Orange Pi 5 has a Rockchip chip with a Mali for graphics; this board has an Allwinner
with a PowerVR. The console's first image for "the Orange Pi" was made for the wrong
one, and a day went on it.

- **The name and the version are printed on the board.** Read them there before
  anything else.
- **A card made for another board does nothing here.** With two images for an Orange
  Pi 5, [this repo's](../orangepi5/README.md) and Orange Pi's own, the board showed
  its red light and nothing more: no picture, and no lights at its network socket.
  After the first of them the card's partition had not grown, which a first start
  does. The red light comes on with the power, whatever is in the card's socket.
- **A running board names itself in two places** (read).
  `/proc/device-tree/compatible` begins `xunlong,orangepi-4-pro`, and `fdtfile` in
  `/boot/orangepiEnv.txt` is `allwinner/sun60i-a733-orangepi-4-pro.dtb`.
  `/proc/device-tree/model` says only `sun60iw2`, the chip family's name.
- **Every console is named `open-game-console`.** With two on one network,
  `open-game-console.local` may answer from the other: reach the board by its
  address, and read `compatible`.
- Once Linux runs it blinks a second light, `status_led`, as a heartbeat (read:
  nobody has said what the lights did on a start that worked).

## The board

| | |
|---|---|
| Chip | Allwinner A733, `sun60iw2` to its kernel |
| Cores | Six Cortex-A55, `cpu0` to `cpu5`, up to 1.794 GHz, and two Cortex-A76, up to 2.002 GHz. The two fast ones are numbered last: `cpu6` and `cpu7`. The kernel sets the slow ones' speed by `ondemand` and the fast ones' by `schedutil` (read) |
| Graphics | Imagination BXM-4-64, a PowerVR B-Series. Its clock goes as the work asks: 400, 600, 800 or 1008 MHz (read) |
| Graphics memory | No pool is set aside for it, as a Raspberry Pi's is: the driver takes the board's own memory as it needs it. 106 MB with the menu on the screen, and 239 MB at the most over a day of games (read) |
| Memory | 4 GB on this board; sold with up to 16 GB (page). Between 3.0 and 3.3 GB was free while a game ran (measured). Orange Pi's system adds 1.9 GB of compressed swap, kept in memory |
| Storage | A microSD card, which is what it starts from. A socket for an eMMC or a UFS module (page): the kernel found nothing in it on this board |
| Boot flash | 16 MB, and **empty**: every byte of it reads `0xFF` (read, 14 Dec 2026). Nothing can start from it, so the board starts from its card alone |
| Screen | One HDMI 2.0 socket. Read through a 4K monitor, which the session puts at 1080p |
| Sound | HDMI is the card `allwinnerhdmi`. The 3.5 mm socket's codec, an ES8389, is `sndi2s4`, and it is the first card: ALSA's own default is the socket and not the TV, and the session names the card it chose to each game. Connectors for a speaker and a microphone (page). Nobody has heard either |
| Network | Gigabit Ethernet, `end0`: the only one used. Wi-Fi 6 and Bluetooth 5.4 from an AIC8800: `wlan0` and `hci0` are there (read), and neither is tried |
| USB | One USB 3.0 socket and three USB 2.0 (page) |
| Power | One USB-C socket, 5 V 3 A. It ran from a 20 W phone charger. Power through the network socket (page) is not tried |
| Buttons | BOOT, Reset and Power (page). None was pressed, and what Power does under the console is not known |
| Pins | A 40-pin header (page). The image has WiringPi's `gpio`. The console's power button on the pins is not tried |
| Clock | A clock chip, an HYM8563, is `rtc0`, and `timedatectl` reads no time from it. One start read 31 July until the network set the clock |
| TV's remote | `/dev/cec0` is there. The monitor did not answer on it |
| Cameras | No video device with nothing plugged in. The kernel has the driver for USB webcams as a module. Raspberry Pi's programs for a ribbon camera do not exist here. Not tried |
| Video decoder | Allwinner's own (`/dev/cedar_dev`), with Allwinner's libraries. Debian's mpv is on the image; whether it decodes through the chip is not tried |
| NPU | 3 TOPS (page). Its driver is loaded, and nothing of the console uses it |

## What starts it

- **Orange Pi's own images, and nothing else known.** Armbian has no image for the
  board, and the mainline kernel does not know the chip. The one the console's image
  is made from is `Orangepi4pro_1.1.0_debian_trixie_desktop_xfce_linux6.6.98`: Debian
  13 with a desktop, which is the one that carries the graphics driver.
- **It is downloaded in a browser**, from
  [the board's page](http://www.orangepi.org/html/hardWare/computerAndMicrocontrollers/service-and-support/Orange-Pi-4-Pro.html),
  which sends the browser to Google Drive. orangepi.org answers plain `http` and
  refuses `https`. `build.sh` names the sums the archive and the image inside it
  must have.
- **How its card is laid out** (read). One ext4 partition, from sector 65536, in an
  MBR table. Before it, where no partition is: Allwinner's first loader 8 KiB into
  the card (its mark is `eGON.BT0`), then ARM Trusted Firmware and U-Boot. U-Boot
  runs `/boot/boot.scr`, which reads `/boot/orangepiEnv.txt` and loads `uImage`,
  `uInitrd` and the device tree that file names.
- **Orange Pi's system is Armbian's, renamed.** The boot script reads the lines
  Armbian's does, from `orangepiEnv.txt` where Armbian has `armbianEnv.txt`, and
  Armbian's helpers are in `/usr/lib/orangepi/`: the first start, growing the card,
  the swap in memory, the logs in memory.
- **The system's logs are kept in memory.** `/var/log` is 50 MB of it, copied to the
  card (`/var/log.hdd`) once a day, so a pulled plug loses the last of them. The
  console's own log, `~/console/console.log`, is on the card.

## What Orange Pi's image comes with

Read from the image on a Mac, and on the board started from it.
[What the build changes](README.md#what-the-build-changes) has what the console's
image does about each.

- `root` and `orangepi` with the password Orange Pi's manual prints, and an SSH
  server that is on and lets root sign in.
- Debian's packages from a mirror at Huawei Cloud, and Docker from one at Aliyun.
  Chrome's source is Google's own.
- Four services a console has no use for, started as the board starts: a VPN server
  that listens on the network (strongSwan, UDP ports 500 and 4500), OpenVPN, the
  print server and a braille display's service.
- A first-start script that makes new SSH host keys and then restarts the SSH
  server, which starts one that had been turned off.
- A script at root's first sign-in that asks two websites for the board's public
  address and country, to offer a time zone.
- Of its 1,590 packages, 17 are in no package source Debian or Google has: the
  kernel and its device tree, the boot loader, the firmware, the graphics driver,
  Allwinner's video and camera libraries, WiringPi, and Orange Pi's own settings,
  tools and desktop. The rest are at versions Debian or Google has. Their files
  were not compared with Debian's.
- ClamAV read its 134,722 files and marked none. That is a look for malware
  somebody already knows, and tells nothing of any other.

What can come from Orange Pi alone, whatever the image changes: the loaders before
the kernel, the kernel, the graphics driver and its firmware, the Wi-Fi's firmware,
and Allwinner's video libraries.

## The kernel

`6.6.98-sun60iw2`: Allwinner's, as Orange Pi built it. Its settings are in
`/boot/config-6.6.98-sun60iw2` and `/proc/config.gz`, and all of this is read from
them.

What it has not got:

- **`uinput`** (`CONFIG_INPUT_MISC` is off): how the console makes a phone a gamepad,
  a keyboard and a mouse.
- **Any joystick driver** (`CONFIG_INPUT_JOYSTICK` is off), `xpad` for Xbox pads
  among them.
- **The makers' controller drivers**: none for PlayStation's pads, Nintendo's,
  Microsoft's or Logitech's. The kernel's plain driver for such devices is all there
  is.
- **`hidraw`**: SDL's own drivers for controllers read a pad through it. It is part
  of the kernel's own code for such devices, and cannot be added as a module.
- **`uhid`**: the Bluetooth service makes a Bluetooth LE controller's device through
  it. For the older Bluetooth the kernel has `hidp`, as a module.
- **Tracing**: no ftrace, no kprobes, and no `/sys/kernel/tracing`. A tool that
  counts the kernel's page flips
  ([`frames.py`](../../third-party-games/pi/frames.py)) cannot run here.
  [`xframes.py`](../../third-party-games/pi/xframes.py) counts at the X server in
  its place.

What makes up for some of it:

- **A module built elsewhere loads.** The kernel checks neither a module's signature
  nor its symbols' versions, so one built from kernel.org's source at the same
  version, against the kernel's headers, is taken. The image builds `uinput` and
  `xpad` so ([`kmod/`](kmod), and
  [What the build changes](README.md#what-the-build-changes)). The headers are a
  package Orange Pi's image carries in `/opt`. `uhid` and a maker's controller driver
  could be built the same way: not tried.
- `joydev`, for games that read a joystick device, is a module and loads.

One thing to watch: the kernel's driver for the card, which is the Wi-Fi's link's
too, writes `wait dma hold bit clear timeout` to its log now and then, for either:
about twenty times in eight hours of installs and games, with no read or write
error after. The first card on this board, set up by hand, did give read errors
during one large install, and the cause was never found: the card, the power
supply or this driver.

## Graphics

Outside the kernel, all of it is one package of Orange Pi's, `xserver-xorg-img-bxm`
(read):

- Imagination's closed driver, version 24.2. The kernel's half is the module
  `pvrsrvkm`. The package has its firmware, in `/lib/firmware`, and the rest of it,
  in `/usr/lib` (`libGLESv2_PVR_MESA.so`, `libVK_IMG.so` and others).
- A Mesa 24.0.1 built to draw through that driver, in `/usr/local/lib`: `libEGL`,
  `libGLESv2`, `libgbm`, and `dri/pvr_dri.so`.
- `/etc/ld.so.conf.d/00-pvr-priority.conf`, which puts `/usr/local/lib` ahead of the
  system's folders. That one file is why a program finds the driver at all, and a
  program that names its own folders first goes round it.
- The X server's own driver for the screen, and its settings
  (`/etc/X11/xorg.conf.d/20-modesetting.conf`).

Debian's Mesa 25.0.7 is installed beside it, and answers whatever the driver does
not, with the processor:

| A program asks for | What answers |
|---|---|
| OpenGL ES through EGL, on an X server | The chip: OpenGL ES 3.2, "PowerVR B-Series BXM-4-64" |
| EGL on a Wayland display | Nothing: the program crashes inside the driver, which has no Wayland platform ([why the menu runs on an X server](README.md#the-graphics-driver-draws-for-x11-programs-alone)) |
| Desktop OpenGL, or anything through GLX | Debian's Mesa: OpenGL 4.5 from llvmpipe, drawn by the processor |
| Vulkan | The chip: Vulkan 1.3, with surfaces for X11 alone. `vulkaninfo` names it. No game has drawn with it here |
| OpenGL over Vulkan (Zink) | Nothing: Mesa refuses this driver |

The driver's EGL also has the GBM, surfaceless and device platforms, so a program
could draw straight to the screen with no X server. Not tried.

**Tell where a program is drawn** before measuring it. It still runs when the
processor draws it, only slowly:

```sh
DISPLAY=:0 es2_info | grep RENDERER    # PowerVR B-Series BXM-4-64: the chip
DISPLAY=:0 glxinfo -B | grep renderer  # llvmpipe: the processor
```

- A game's own log often names its renderer: "Imagination Technologies" or
  "PowerVR" is the chip, "Mesa" or "llvmpipe" the processor.
- A port the processor draws keeps several cores busy, three and a half to seven
  of them in the ones measured. One the chip draws keeps under one.

**Games do not reach the chip by themselves.** As Get Games installed them, seven
ports and a DOS game were all drawn by the processor. The image steers them with
three files, and
[Games are steered to the graphics driver](README.md#games-are-steered-to-the-graphics-driver)
has those. The five ways a game misses the chip, each seen in a game, are in
[the write-up](../../third-party-games/README.md#the-same-ports-and-three-dos-games-on-an-orange-pi-4-pro-2026-12-14).

**Godot** draws with `--display-driver x11 --rendering-driver opengl3_es`, as the
menu does there. Its Vulkan renderers, which a game made for the console's Raspberry
Pi may ask for, are not tried.

## The screen

- An X server with no desktop: Debian's X.Org 21.1.16, with Orange Pi's driver for
  the screen drawing through the chip (read from its log,
  `~/.local/share/xorg/Xorg.0.log`).
- It is started as
  `xinit ~/console/x11-session.sh -- :0 vt1 -keeptty -quiet -nocursor -nolisten tcp -s 0 -dpms`
  (read), and comes up at the screen's own size, 3840×2160 on the monitor used. The
  session then sets 1920×1080 at 60.
- Nothing stands between a program and the screen, where cage does on the other
  boards. Whether a picture tears is not known: nobody has looked.
- A program that does not wait for the screen draws faster than it: an empty Godot
  scene drew 161 pictures a second, GZDoom 105 and Abuse 206 (measured).

## Speed and heat

- **The menu** drew 60 pictures a second, resting and moving along its row, with a
  third of a core (measured at the X server, 14 Dec 2026).
- **Games, steered to the chip.** Of the nine games a Raspberry Pi 5 has run too,
  eight drew what it drew or more, and the ninth, 8-BIT BUCCANEER, the same at its
  title and half on one screen. The ports took a fifth to four fifths of one core,
  and DOSBox a whole one:
  [the table](../../third-party-games/README.md#the-same-ports-and-three-dos-games-on-an-orange-pi-4-pro-2026-12-14).
  Drawn by the processor, the same games made 5.6 to 35 pictures a second, the
  ports with three and a half to seven cores busy.
- **Heat.** The board has sensors for the fast cores, the slow cores, the graphics,
  the memory and the NPU. With the menu resting they read 43 to 54 °C. The kernel
  begins to slow the cores at 70 °C and the graphics at 60, and turns the board off
  at 110 (read). Games drawn by the processor ran at 76 to 90 °C, which is past the
  first of those, and steered to the chip at 55 to 68 °C (measured). How the board
  is cooled was not looked at.

## Working on it over SSH

- A dev image lets in the key of the Mac that built it: `ssh pi@ADDRESS`. `pi` runs
  anything as root with no password, as on the other images.
- The screen is the X server's display `:0`, and `pi` needs nothing else to reach
  it: `DISPLAY=:0 xrandr` for its size, and
  `DISPLAY=:0 xfce4-screenshooter -f -s FILE` for a picture of it (Xfce's tool is
  still on the image, from Orange Pi's desktop).
- Keys and the menu's order are the console's own, as on a Raspberry Pi:
  `~/console/dev/press.py` and `~/console/dev/order.py --presses ID`.
- Frames, the busiest programs, heat and a screenshot in one:
  [`xlook.sh`](../../third-party-games/pi/xlook.sh), beside `xframes.py`. Both need
  `python3-xlib`, which the image has not got: `sudo apt-get install python3-xlib`.
- By hand: `cat /sys/class/thermal/thermal_zone*/temp` for the sensors, with each
  one's name in `type` beside it; `sudo cat /sys/kernel/debug/pvr/driver_stats` for
  the graphics driver's memory; `/sys/class/devfreq/1800000.gpu/cur_freq` for the
  graphics clock.
- A Mac cannot read the card, which is ext4. [`../list.sh`](../list.sh) reads a path
  from an image file.
- A terminal on a Mac may be refused the card itself (`dd` said "Operation not
  permitted", as root too). Raspberry Pi Imager 2.0.12 writes and checks an image
  from a command, and asks for the password in its own window:
  `open -W -n -a "/Applications/Raspberry Pi Imager.app" --args --cli --sha256 SUM IMAGE /dev/diskN`.
  `SUM` is the unpacked image's. Look at which disk the card is first
  (`diskutil list`).

## Not known

What nobody has tried on the board, beyond
[the image's own list](README.md#what-has-and-has-not-been-checked):

- **Seen and heard.** Whether the picture tears, and whether sound comes out of the
  TV or the socket. Every number here was taken with nobody in the room.
- **Wi-Fi and Bluetooth.** Both radios show up, and neither has joined or paired
  with anything.
- **A real controller.** `xpad` loads, and no pad has been plugged in. With the
  kernel as it is, PlayStation's and Nintendo's pads have only its plain driver, and
  a Bluetooth LE pad, which a current Xbox pad is, has no `uhid` to be made through.
- **Vulkan in a game**, Godot's Vulkan renderers among them, and a game through
  Box64.
- **4K.** The session sets 1080p. With no pool of graphics memory to run out of, as
  a Raspberry Pi 4 has, 4K may be within reach.
- **A camera**, and so the hand tracker and every game played with it.
- **The buttons, the pins, the clock chip, power through the network socket, and
  an eMMC or UFS module.**
- **Long play.** The longest run of one game was a few minutes. What the heat does
  to the frame rate over an hour is not known.
- **Why 8-BIT BUCCANEER** draws 15 pictures a second at its pirate maker, where a
  Raspberry Pi 5 drew 30.
- **What gave the first card its read errors.**
