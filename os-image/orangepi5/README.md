# The SD card image for an Orange Pi 5

`build.sh` makes the console's SD card image for an
[Orange Pi 5](http://www.orangepi.org/html/hardWare/computerAndMicrocontrollers/details/Orange-Pi-5.html).
Raspberry Pi OS does not start on that board, so this image is
[Armbian](https://www.armbian.com/orangepi-5/)'s (Debian 13, the mainline kernel)
with the console put on it as [the Raspberry Pi's image](../README.md) has it: the
menu, Godot, Get Games with butler and its runtimes, and the menu's boot setup. It
carries nothing of one console and no way in over the network.

**No Orange Pi has been started from it.** It builds, passes its checks, and its menu
starts from the image's own files in a container. Whether the board boots it, shows a
picture, draws with its graphics chip or plays sound is not known:
[What has and has not been checked](#what-has-and-has-not-been-checked).

## The board, beside a Raspberry Pi

| | |
|---|---|
| Processor | Rockchip RK3588S: four Cortex-A76 cores and four Cortex-A55 |
| Graphics | Mali-G610, drawn through Mesa's Panthor driver (OpenGL ES 3.1), and PanVK for Vulkan |
| Memory | 4, 8 or 16 GB |
| Screen | One full-size HDMI socket |
| Network | Gigabit Ethernet. **No Wi-Fi and no Bluetooth on the board** |
| USB | One USB 3.0, two USB 2.0, and a USB-C socket beside the one for power |
| Sound | HDMI, and a 3.5 mm socket |
| Storage | A microSD card. Its M.2 socket and its SPI flash are not used by this image |

So a console on this board needs a network cable to the router: phones reach it
through the home network. The guide a new console starts with says so, and shows the
code to scan once the cable is in.

## Build it

```sh
os-image/orangepi5/build.sh          # deploy/<date>-open-game-console-orangepi5.img
os-image/orangepi5/build.sh --dev    # deploy/<date>-open-game-console-orangepi5-dev.img
```

- It needs Docker Desktop running on an Apple Silicon Mac, or Docker on Linux on
  arm64: the container is then arm64 like the board, so nothing is emulated. The
  script stops on any other machine.
- It needs the internet: for Debian's packages, for butler, and the first time for
  the parts.
- It puts three parts on the image from `os-image/parts/`, which git ignores. A part
  that is not there is fetched, and all are checked before the build starts.
  `build.sh --parts` does that alone, with no Docker.
  - `Armbian_26.11.3_Orangepi5_trixie_current_6.18.65_minimal.img.xz`, 362 MB, from
    [Armbian's archive for the board](https://dl.armbian.com/orangepi5/archive/). Its
    sha256 is in `build.sh`, and is the one Armbian publishes beside the file.
    Armbian's signature is beside it there too (`.asc`); the build does not check it.
  - Godot and Box64, the same two files as the Raspberry Pi's image, with the same
    sums ([Build it](../README.md#build-it)).
- It copies the menu and the store from this repo's working folder as they are,
  committed or not, and says when they have changes not committed.
- It took 1 min 20 s on this Mac with the parts already fetched: 10 s unpacking and
  growing Armbian's image, 50 s installing packages, 10 s for the console and 10 s
  closing the image. `check.sh` takes half a minute more.
- The image is 3.8 GB, one partition, which grows to fill the card on the first boot.
  2.1 GB of it is used. It takes 2.5 GB of the Mac's disk, as the empty parts of the
  file are not stored.
- `--country=GB` sets the Wi-Fi country the image carries (US unless said), which
  matters only once a Wi-Fi adapter is plugged in.
- Only the steps show on the terminal. `deploy/build-output.log` has everything, and
  the `.info` file beside the image every package on it. `MAKE_IMAGE_TRACE=1` before
  the command prints each line run inside the image, to find a step that fails.

`build.sh --dev` makes the same image with this Mac's SSH key on it (the first line of
`~/.ssh/id_ed25519.pub`, or `DEV_KEY=~/.ssh/other.pub`), SSH on and taking keys only,
and `grim` for screenshots. Keep it off cards that leave the house.

## Write it to a card

With [Raspberry Pi Imager](https://www.raspberrypi.com/software/): choose "Use custom"
for the operating system, then the `.img` file, then the card. Leave Imager's own
settings off: they are for Raspberry Pi OS. balenaEtcher writes it as well.

A card of 8 GB is enough to start it. Each game needs room beyond that.

## The first start

1. Put the card in the board's microSD slot, plug in the TV and a network cable from
   the router, and then the power. The board has two USB-C sockets, and one of them
   is for power alone.
2. The first start grows the partition to the card's size, makes the SSH server's
   keys and names the console `open-game-console`. Then the menu opens on its guide.
3. With the cable in, the guide shows a code. A phone on the home Wi-Fi scans it and
   is the controller.

**If nothing shows on the TV**, nothing on the card can be read from a Mac, which
cannot read its partition. Two things tell more:

- A dev image has SSH: `ssh pi@open-game-console.local` from the Mac whose key it
  carries, then `tail ~/console/console.log` for what the menu said and
  `journalctl -b` for the system.
- Armbian's own image, the part in `os-image/parts/`, written to the card as it is,
  shows whether the board starts from a card at all. It asks for a password on its
  first start, with a keyboard.

A board that has had another system put on its SPI flash or an NVMe drive may start
from those before the card: the image puts nothing there, and does not change them.

## What is on it

Everything in [What is on it](../README.md#what-is-on-it) for the Raspberry Pi, with
these differences:

- **The system is Armbian's** minimal image for the board, version 26.11.3: Debian 13
  (trixie), its kernel 6.18.65 and its boot loader, both left exactly as Armbian
  made them. No package of Armbian's is upgraded or replaced by the build.
- **One partition.** `/boot` is a folder on it, and the boot loader is in the first
  16 MB of the card, before the partition.
- **The `pi` user** is made by the build, with a random password nobody is told, and
  may run anything as root with no password, as on the Raspberry Pi's image. Armbian's
  own first start, which logs root in on the TV and asks for a password and a user,
  is taken out, and root has no password and cannot sign in.
- **The network is NetworkManager's**, as the console's Wi-Fi screen needs, in place
  of Armbian's systemd-networkd. Avahi announces `open-game-console.local`.
- **SSH is off**, and no host keys are on the image: the SSH server makes them the
  first time it starts, on a dev image or once turned on in Menu, then SSH.
- **A quiet boot**, set in `/boot/armbianEnv.txt` by `setup-pi.sh`: Armbian's own
  switch for a boot logo, which the console's logo then is, the kernel's words kept to
  the serial port, and `quiet` among the kernel's arguments. The file as Armbian wrote
  it is kept as `armbianEnv.txt.before-console`.
- **Mesa is Debian's**, 25.0.7, and is not held. The Raspberry Pi's image holds Mesa
  at a version from Raspberry Pi's archive, which this system does not use.

### Why this Armbian

Armbian offers the board two kernels. This image takes "current", which is the
mainline kernel with Armbian's patches, and not "vendor", which is Rockchip's own
6.1:

- The mainline kernel has the graphics chip's driver (Panthor) itself, and Debian's
  Mesa draws through it with no package from outside Debian. That is the pair the
  menu needs: it draws with OpenGL ES.
- It is the kernel the rest of Linux is tested against, as the Raspberry Pi's is close
  to.

What the vendor kernel has that this one may lack is in
[What does not work, or is not known to](#what-does-not-work-or-is-not-known-to):
the TV's remote, and hardware video decoding. Changing kernel is one line in
`build.sh` (`BASE_FILE`, with its sum), and both were the choice of the session that
made this, not the owner's.

### Packages

The build installs two lists, without the packages each recommends:

- [../stage-console/00-packages/00-packages-nr](../stage-console/00-packages/00-packages-nr),
  the list the Raspberry Pi's image installs. Every package on it is in Debian.
- [packages](packages): what Raspberry Pi OS Lite carries and Armbian's minimal image
  does not, each with what uses it. It was made by comparing the two systems' lists
  for what the console's scripts call: NetworkManager and what its own Wi-Fi network
  needs, polkit, Avahi, udisks, the archive tools, `v4l-utils`, `python3-venv`,
  unattended upgrades and ALSA's settings for sound cards.

43 packages in all, and what they need. Not on it, being Raspberry Pi OS's own:
`rpicam-apps` (ribbon cameras), `raspi-config`, and `rpi-chromium-mods`.

## What the console's software does differently on it

The same files run on both boards. What they now tell apart:

- **Sound.** The HDMI sound card is `vc4hdmi0` on a Raspberry Pi and `HDMI0` on this
  board, and the 3.5 mm socket `Headphones` and `rockchipes8388`. `session.py` takes
  the first of an output's names that the system has, and the menu's Sound screen
  names them the same.
- **The boot settings.** `setup-pi.sh` writes the quiet boot into `armbianEnv.txt`
  where there is one, and into `cmdline.txt` and `config.txt` on Raspberry Pi OS.
- **The Wi-Fi country.** `wifi-country.sh` keeps it through `raspi-config` on
  Raspberry Pi OS, and in `armbianEnv.txt` here. `wifi.py` reads it from whichever
  file the system has.
- **Cameras.** The board's video decoders and scaler show as video devices, as a
  Raspberry Pi's do under other names. The menu and Get Games leave both out when
  they look for a camera.
- **The guide.** With no Wi-Fi radio at all, it says the console has no Wi-Fi of its
  own and asks for a cable, where it used to say the console's Wi-Fi could not start.
- **YouTube's browser.** `setup-browser.sh` asks for Raspberry Pi's settings for
  Chromium only on Raspberry Pi OS.

`menu/pi/dev/test_boot_settings.sh` tests the boot settings and the country on copies
of both systems' files.

## What does not work, or is not known to

Read from the image and the code, with no board to try:

- **Wi-Fi and Bluetooth**: the board has neither. The kernel has drivers for USB
  Wi-Fi adapters and Armbian's firmware for them, so one plugged in may give the
  console its Wi-Fi screen and its own network for a phone: untried. Wireless
  controllers need a USB Bluetooth adapter: untried.
- **The TV's remote, and the TV turned on and off from a phone**: these go over
  HDMI-CEC, and this kernel's HDMI driver for the board has no CEC. The menu looks
  for it and goes on without.
- **The volume on the phones' pages** changes nothing here. On a Raspberry Pi the
  console's own volume is a software one that Raspberry Pi OS's sound settings give
  each HDMI card. This board's card has none.
- **Ribbon cameras** are read with Raspberry Pi's `rpicam-vid`, which is not here. A
  USB webcam is read with `v4l2-ctl` as on a Pi, so the games played with the hands
  may run with one: untried, as is installing their tracker.
- **A power button on the header pins** is made by a Raspberry Pi overlay, and is not
  set up. The board has an on/off key of its own, which the console's software does
  not read: what a press does is the kernel's and the system's, and untried.
- **Get Games does not know the board.** A tested game shows as Unknown, "This
  console is not a board the list knows", and installs all the same. Adding the
  board to [tested-games](../../tested-games/README.md) waits for a game tested on
  one.
- **Vulkan.** The menu, 3D games and Get Games' Godot games draw with OpenGL ES. A
  game on Godot's Vulkan renderer would use Mesa's PanVK, which is on the image and
  untried.
- **Box64** is the build made for a Raspberry Pi 4. This board's processor is newer
  and should run it: untried.
- **The streaming row.** YouTube would fetch Debian's Chromium. Steam Link is Valve's
  build for Raspberry Pi OS. Spawn's picture is HEVC, which this kernel may have to
  decode with the processor. None is tried.
- **A 4K TV.** The session sets 1080p as it starts, as on a Pi, through the same
  tools. Untried.
- **Other boards.** The image names the Orange Pi 5's device tree. It is not made
  for the 5B, 5 Plus, 5 Pro or 5 Max.

## Check an image

```sh
os-image/check.sh --board=orangepi5 os-image/orangepi5/deploy/<date>-open-game-console-orangepi5.img
os-image/check.sh --board=orangepi5 --dev os-image/orangepi5/deploy/<date>-open-game-console-orangepi5-dev.img
```

[check.sh](../check.sh) is the Raspberry Pi image's, told the board. `build.sh` runs
it at the end. For this board it checks the same things where they are the same
(nothing of one console, no way in, the console's files, services, helpers and
packages), and in place of the Raspberry Pi's boot files:

- no first-login questions: Armbian's mark for them gone, root logged in on no
  terminal and with no password, the `pi` user with one;
- the SSH server's own step that makes its host keys, and none on the image;
- an empty machine id, which the first start fills;
- the kernel, the boot script and the board's device tree in `/boot`;
- the quiet boot and the Wi-Fi country in `armbianEnv.txt`, and the root partition
  named there and in the copy kept for undo;
- NetworkManager and Avahi enabled, and systemd-networkd not.

It refuses an image of the other board, either way round.
[list.sh](../list.sh) lists and prints paths on this image as on the other.

### Start the menu with no board

```sh
os-image/try-menu.sh os-image/orangepi5/deploy/<date>-open-game-console-orangepi5-dev.img
```

[try-menu.sh](../try-menu.sh) starts the console's session from a copy of the image
in a container, through `start-console.sh` as `console.service` does, on a screen
that exists only in memory and is drawn by the processor. It passes when the page for
phones answers on port 8080 and the session is still up after 45 seconds, and leaves
`console.log`, the page, and on a dev image a picture of the screen every ten
seconds. It works on a Raspberry Pi image too.

It shows that the image's system has what the menu needs to start: Godot's libraries,
cage, Python, the fonts. It shows nothing of the board: not its kernel, its graphics
chip, its sound or how it boots.

## What has and has not been checked

Checked, on a Mac, on 12 Dec 2026:

- **Both images build and pass `check.sh`**, 31 checks each.
- **The menu starts from each** (`try-menu.sh`): Godot 4.7.2 on Debian's Mesa 25.0.7,
  drawn by the processor (llvmpipe, OpenGL ES 3.2). It loaded in 1.1 s, drew the
  guide's first page asking for a network cable, and the page for phones answered
  after 2 s. Sound had no card to open, and the menu went on without.
- **The system starts under systemd**, once, by hand, from the dev image's files in a
  container: NetworkManager, Avahi, the SSH server, `console.service` and
  `console-standby.service` came up, the SSH server made its three host keys,
  Armbian's two first-start services ran and turned themselves off, `pi` could use
  `sudo`, and root had no password. `wifi.py` there said the country is US and that
  there is no Wi-Fi device. cage found no screen to open, as a container has none.
- **The boot loader is Armbian's, untouched**: the card's first 16 MB after the
  partition table is the same, byte for byte, as in Armbian's image, as is
  `/boot/boot.scr`. The partition table is valid (`sgdisk -v`), and the root
  partition keeps the id `armbianEnv.txt` names.
- **The boot logo is in the initramfs**, with Plymouth's script plug-in and the
  kernel's drivers for the board's screen and graphics chip.
- **The Raspberry Pi's image is checked as before**: on the published 0.3.8 image the
  changed `check.sh` says, line for line, what the one before it said, and
  `try-menu.sh` starts its menu too.
- The menu's and the store's tests pass with the changes, with new ones for the sound
  cards' names, the boot settings on both systems, the country, a console with no
  radio, and the board's video devices.

Not checked, which is everything on the board:

- That it boots: the boot loader finding the card, the kernel starting, the first
  start growing the partition.
- The picture: the HDMI output, cage opening it, Godot drawing through Panthor, and
  the menu's frame rate. The boot logo.
- Sound over HDMI, by the name `HDMI0`, which is read from the device tree and not
  heard.
- A phone reaching the menu's page through the router, and playing anything.
- Any game: Get Games installing one, Box64, a Godot game, a 3D game.
- Controllers: a wired pad should be the kernel's to read, as on a Pi.
- Updates: a release taken on this system. The updater runs `setup-pi.sh` as root,
  whose Armbian part is tested on copies of the files only.
- How warm it runs. The About screen reads the temperature from the kernel, as on a
  Pi, and leaves out the power warnings only Raspberry Pi's own tool gives.

## How it works

`build.sh` runs on the Mac. It checks the parts, builds a small Debian container with
the tools for partitions, and runs `make-image.sh` in it, privileged, with the repo
mounted read-only.

`make-image.sh`, in the container:

1. Unpacks Armbian's image, makes the file 3.8 GB, moves the partition table's spare
   copy to the new end, and grows the partition and its filesystem to fill it.
2. Mounts it, and installs the two lists of packages inside it with `apt-get`, with
   services kept from starting. Nothing is upgraded, so the kernel, the boot loader
   and the initramfs tools stay Armbian's.
3. Makes the `pi` user, takes out Armbian's first-login questions, locks root, names
   the console, hands the network to NetworkManager, has the SSH server make its own
   host keys, and adds the Wi-Fi country to `armbianEnv.txt`.
4. Runs the Raspberry Pi image's own stage scripts, unchanged:
   [01-console](../stage-console/01-console/00-run.sh) (the menu, Godot, Get Games,
   butler, the runtimes, `setup-pi.sh`), [02-dev](../stage-console/02-dev/00-run.sh)
   and [03-leave-out](../stage-console/03-leave-out/00-run.sh). They are written for
   pi-gen, so the script gives them pi-gen's names (`ROOTFS_DIR`, `on_chroot`). The
   stage that holds Mesa is left out.
5. Empties the machine id, the package lists and the logs, trims and checks the
   filesystem, and writes the image to `deploy/`.

`setup-pi.sh` regenerates the initramfs for the boot logo, which Armbian's own hook
turns into the `uInitrd` the boot loader reads.
