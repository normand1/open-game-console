# The SD card image

`build.sh` makes the console's SD card image on this Mac. It runs pi-gen, Raspberry
Pi's own image builder, in Docker: the Mac cannot write ext4, a Linux container can.

The image is Raspberry Pi OS Lite with the console on it: the menu, Godot, Get Games
with butler and its runtimes, and the menu's boot setup. It carries nothing of one
console and no way in over the network. `build.sh --dev` makes the same image with
this Mac's SSH key and SSH on. `check.sh` checks an image, and `build.sh` runs it at
the end of each build.

## Build it

```sh
os-image/build.sh          # deploy/<date>-open-game-console.img
os-image/build.sh --dev    # deploy/<date>-open-game-console-dev.img
```

- It needs Docker Desktop running on an Apple Silicon Mac. pi-gen's container is then
  arm64 like the Pi, so nothing is emulated. The script stops on any other machine.
- It needs the internet: pi-gen fetches every package, `get-butler.sh` fetches butler
  from itch.io, and the first build fetches the two parts below.
- It puts two parts on the image from `os-image/parts/`, which git ignores. A part
  that is not there is fetched, and both are checked before the build starts: one
  whose sha256 is not the one the repo holds is refused. `os-image/build.sh --parts`
  does that alone, with no Docker.
  - `Godot_v4.7.2-stable_linux.arm64`, Godot's official Linux arm64 build, from
    `Godot_v4.7.2-stable_linux.arm64.zip` on Godot's
    [4.7.2 release](https://github.com/godotengine/godot-builds/releases/tag/4.7.2-stable).
    Its sha256 is in `build.sh`:
    `3fcb80f4fe794e3859360eb641d8c41d8ffe2c2e54ba1981e55a76851d5ed1f4`.
  - `box64-0.4.4-rpi4.tar.xz`, Get Games' Box64 ([store/README.md](../store/README.md#runtimes)
    has how it is made), from
    [a release of this repo](https://github.com/normand1/open-game-console/releases/tag/box64-0.4.4-rpi4),
    where the licences of what it holds are beside it. Its sha256 is the one in
    `store/pi/setup-runtimes.sh`, which checks it again as it unpacks it. That release
    is a part, not a version of the console: it is not marked the latest, so the
    address consoles look for updates at does not lead to it.
- It fetches pi-gen at a pinned commit into `os-image/pi-gen/`, which git ignores,
  builds pi-gen's container, and runs pi-gen's Lite stages, stage0 to stage2, then
  `stage-console`.
- It copies the menu and the store from this repo's working folder as they are, as
  `deploy.sh` would, committed or not. It prints the menu's version and the commit, and
  says when `menu/pi` or `store` has changes not committed.
- Write the image to a card with Raspberry Pi Imager, "Use custom". Imager's "Edit
  settings" writes a user, a key or a network onto the card's boot partition, for that
  one console: leave them off a card that leaves the house.
- It took 10 minutes on this Mac, with Docker given 8 CPUs and 17.5 GB, pi-gen's
  container already built: 9 min of pi-gen and 20 s of `check.sh`. Of pi-gen's time,
  5 min is stage0 to stage2, 1 min 20 s the console's stage (40 s of it copying
  stage2's system), and 2 min 40 s making the image. Most of it is downloading and
  installing packages, so it varies with the archives: the `--dev` build took 13 min.
  Building pi-gen's container the first time adds about a minute.
- The image is 3.7 GB: a 512 MB boot partition and a 3.1 GB root partition, which
  grows to fill the card on the first boot. It takes 3.2 GB of the Mac's disk, as the
  empty parts of the file are not stored. Godot is 138 MB of it.
- Only pi-gen's steps show on the terminal. `deploy/build-output.log` has everything
  it said, `deploy/build.log` its steps with times, and the `.info` file beside the
  image every package on it.

### Room

A build takes about 14 GB of the Mac's disk at its peak, and `build.sh` will not start
with less than 20 GB free.

- pi-gen keeps a full copy of the system for each stage, in a Docker volume
  (`open-game-console-pi-gen-work`). It reached 11 GB, and the Mac's free room fell by
  14 GB at the peak, the image included. Docker's disk is a file on the Mac's, so
  that comes out of the Mac's room.
- `build.sh` removes that volume at the end, and Docker gives the room back within
  half a minute. `KEEP_WORK=1 os-image/build.sh` keeps it, to look at a stage's files:
  `docker run --rm -it -v open-game-console-pi-gen-work:/work debian:trixie bash`.
- What stays: the image in `deploy/`, and pi-gen's container image (889 MB,
  `open-game-console-pi-gen`). A build on the same day replaces that day's image of
  the same kind, and one on another day adds another. Delete the old ones by hand.

## What is on it

Raspberry Pi OS Lite, 64-bit, on Debian 13 (trixie), from pi-gen's tag
`2026-10-06-raspios-trixie-arm64` (`b2cd98a9ee08a31ef7d0110ed09f2492bbd972ec`), the
newest trixie one. wizardbox runs the release that commit made. The packages are
whatever Raspberry Pi's and Debian's archives hold on the day of the build.

What is set, in `pi-gen-config`:

- The Pi is named `open-game-console`, in `/etc/hostname` and `/etc/hosts`.
- The user is `pi`, with sudo that asks no password, as on wizardbox. pi-gen would
  otherwise have the first boot stop and ask for a new user name, which a console
  cannot answer.
- Keeping the name needs a password. `build.sh` makes a random one each build and
  keeps it nowhere, so nobody can log in as `pi` with a password.
- Language `en_GB.UTF-8`, keyboard `gb`, time zone Europe/London: pi-gen's own
  choices, as on a Raspberry Pi OS card. The first phone to reach the menu sets the
  time zone (`timezone.sh`).
- cloud-init is on, as in Raspberry Pi OS. As built, the boot partition's `user-data`
  and `network-config` are pi-gen's examples, all comments.

### The console

`stage-console/` puts on what `menu/deploy.sh` and `store/deploy.sh` put on a Pi, and
what wizardbox was given by hand:

| Where | What | From |
|---|---|---|
| `~/console` | the menu | `menu/pi/`, without `.godot`, `__pycache__` and `console.log`, as `menu/deploy.sh` copies it. Its `dev/` folder comes too |
| `~/godot/godot` | Godot 4.7.2 | `parts/Godot_v4.7.2-stable_linux.arm64` |
| `~/games/get-games` | Get Games, with its index in `index/` | `store/pi/` and `store/index/`, as `store/deploy.sh` copies them |
| `~/store/butler` | butler 15.32.0, itch.io's installer | fetched by `get-butler.sh`, which checks its sha256 |
| `~/store/runtimes` | `x11` and `box64-0.4.4` | `setup-runtimes.sh`, from `parts/box64-0.4.4-rpi4.tar.xz` |

Then `setup-pi.sh image pi` writes the rest, as `setup-pi.sh` does on a live Pi: the
boot logo as Plymouth's default theme, the quiet boot in `cmdline.txt` and
`config.txt`, `console.service` and `console-preload.service` enabled, the Wi-Fi
polkit rule, the root helpers in `/usr/local/sbin` with their sudoers files, the
uinput rule and the lines in `~/.profile`. The top of `menu/pi/setup-pi.sh` lists them.

### Packages

`stage-console/00-packages/00-packages-nr` is the list, installed without what each
package recommends:

| Packages | For |
|---|---|
| `cage`, `wlr-randr` | the menu's screen, set to 1080p |
| `libegl1`, `libgles2`, `libgl1-mesa-dri`, `libvulkan1`, `mesa-vulkan-drivers`, `libwayland-client0`, `libwayland-cursor0`, `libwayland-egl1`, `libxkbcommon0` | what Godot draws through. Godot's binary links only to the C library and opens the rest itself, so apt cannot know it needs them. `cage` brings most of them; `mesa-vulkan-drivers` (V3DV, for the games' Vulkan) it does not |
| `plymouth`, `plymouth-themes` | the boot logo |
| `xwayland`, `libglu1-mesa`, `libopenal1` | Get Games' runtimes: `x11`, and the two libraries Box64 hands to the Pi's own |
| `libxfixes3`, `libxcursor1`, `libxi6`, `libxinerama1`, `libxcomposite1`, `libxdamage1`, `libxtst6`, `libxkbcommon-x11-0` | X11 libraries a game may open through Xwayland. wizardbox, where games are tested, has them because GTK 3 came with its graphics tools. Spelunky's ARM64 build will not start without `libXfixes` |
| `libsdl2-2.0-0`, `libsdl2-mixer-2.0-0`, `libsdl2-net-2.0-0`, `libfluidsynth3` | SDL2, which many native Linux games link, PortMaster's ARM64 ports among them: Sonic Robo Blast 2, Crispy Doom, GZDoom, and GameMaker games through its `gmloader` ([third-party-games](../third-party-games/README.md#three-ready-to-run-ports-tried-2026-11-23)). Its mixer and net libraries came with them, and FluidSynth, which Crispy Doom links for its music. With what they depend on, that is 28 packages and 28.5 MB, added 2026-11-23, among them `libpulse0`, `libpipewire-0.3-0t64` (client libraries only, no sound server) and a 6 MB General MIDI soundfont |

Everything else the console uses is in Raspberry Pi OS Lite already: `python3` (the
menu, Wi-Fi screen, gamepad and store use only its standard library), NetworkManager,
`raspi-config` and `rfkill` (the Wi-Fi country), `openssh-client` (`ssh-keygen`
checks a release), `curl`, `sudo`, polkit, and `v4l-utils` (`cec-ctl`, which joins the
TV's HDMI-CEC bus for its remote: pi-gen's stage 2 installs it).

How it was chosen, on 2026-11-21: wizardbox's `dpkg -l` and `apt-mark showmanual`, and
its apt history, read over SSH, against this image's `.info` file. Raspberry Pi OS Lite
has 633 packages, wizardbox 776, and this image 739. What wizardbox was given by hand
(`apt-mark showmanual`, less what Lite has): `cage`, `wlr-randr`, `plymouth`,
`plymouth-themes`, `xwayland`, `libglu1-mesa`, `libopenal1`, `mesa-utils`,
`vulkan-tools`, `grim`, `box64` and `libxkbregistry0`. The first seven are in the list.
Then the libraries were checked by name in the built image (`ldconfig -p` in its
`chroot`): every one Godot opens that wizardbox has, and every one Spelunky's ARM64
build and Sonic's Linux build need (`ldd` and `readelf` on wizardbox's copies). Only
`libXfixes` was missing, which brought the X11 line into the list. Godot also looks
for `libpulse` and `libspeechd`. Neither was on wizardbox or the image, so it used
ALSA and no text-to-speech. Since SDL2 came in (2026-11-23), `libpulse` is there with
no PulseAudio server to answer it, and Godot and SDL go on to ALSA.

On wizardbox, left off this image:

- `mesa-utils` and `vulkan-tools`: graphics checks (`glxinfo`, `vulkaninfo`), installed
  by hand on 2026-11-17 with what they recommend. That brought GTK 3, its icon themes
  and fonts (through libdecor's GTK plugin). Nothing of the console uses GTK. libdecor
  stays (Xwayland needs it), without the plugin, and `cage -d` asks programs to draw
  no title bar, so it should not be missed: not seen on a TV. The X11 libraries GTK
  brought stay, in the list above.
- `grim`: screenshots over SSH, for the `dev/` scripts. It is on the `--dev` image only.
- `box64` (Debian's 0.3.4) and `libxkbregistry0`: for the Wine tests in
  [third-party-games](../third-party-games/README.md). They brought the x86-64 cross
  libraries (`libc6-amd64-cross`, `libstdc++6-amd64-cross`, `libgcc-s1-amd64-cross`).
  Get Games uses its own Box64 0.4.4, whose `x64lib` and `x86lib` hold the libraries a
  game wants. Its `runtime.json` also names `/usr/x86_64-linux-gnu/lib`, which those
  cross libraries fill and this image leaves empty: a 64-bit x86 game from the store
  may miss a library there. No game in the index is one (Spelunky's is ARM64, Sonic's
  32-bit).
- The kernel and libcamera are newer on the image (6.18.60, not 6.18.50; libcamera
  0.8, not 0.7), from the day's archive.

### Games

Only Get Games is on the image. It is part of the console: the way to get games.

Left off, and an open question:

- **Wizard Siege.** Its pack is 230 MB, only on wizardbox
  (`~/games/wizard-siege-phones/`), and it is the owner's own game, not the console's.
  It would also need its `game.json` and `override.cfg`. The image would grow by about
  a quarter.
- **Punch Quarry** and **Motion Tracking Test.** Both need a camera, which the console
  does not ship with, and the motion library's tracker with its Python packages: a
  virtual environment of 155 MB on wizardbox (`~/console-motion/venv`), made by `pip`,
  not apt.

What is in `menu/games/`, which `menu/deploy.sh` copies to a Pi, is left off too: those
are menu entries for games that are not in this repo.

### What is not on it

A console that leaves the house must carry nothing that belongs to one console and no
way in. `stage-console/03-leave-out` removes any of these a step put there (none
does), and `check.sh` checks each:

- No `authorized_keys`, for `pi` or for root. SSH is off: `ssh.service` and
  `ssh.socket` are not enabled. Raspberry Pi's own switch still works (a file named
  `ssh` on the boot partition turns it on at the next boot), as does the SSH row of
  the menu's system menu, shown while a keyboard is plugged in.
- No `~/.config/console`: no `guide-seen`, so the console opens on its controller
  guide, and no `timezone-set` or `played.json`.
- No saved Wi-Fi network. The Wi-Fi country is US (`build.sh --country=XX` for
  another), so the radio is on from the first boot; the Wi-Fi screen's Country row
  changes it.
- No `~/store/butler.db` (an itch.io sign-in), and no game installed through it.
- No game from PortMaster, nor PortMaster's list, nor `~/.local/share/PortMaster`: a
  player's console downloads them when asked, and a game may have its own licence.
  Get Games' stand-in for PortMaster's control folder ships in its code, and holds no
  game.
- No SSH host keys, and the machine id says `uninitialized`. The first boot makes
  both (`regenerate_ssh_host_keys.service`, and systemd), so no two cards share them.
- No `total_mem=1024` in `config.txt`: wizardbox's way of acting as a 1 GB board.
- Nothing set in the boot partition's `user-data` and `network-config`.

wizardbox also has `video=HDMI-A-1:1920x1080@60` in `cmdline.txt`, added by hand before
`setup-pi.sh` first ran and not in this repo. The image does not have it, so on a 4K TV
the boot logo is drawn at 4K, until the menu sets 1080p. Not seen on a TV.

## The dev image

`build.sh --dev` adds pi-gen's own settings to the build: `ENABLE_SSH=1`,
`PUBKEY_SSH_FIRST_USER` (the first line of `~/.ssh/id_ed25519.pub`, the key wizardbox
takes) and `PUBKEY_ONLY_SSH=1`. So SSH is on, takes that key, and refuses passwords.
`DEV_KEY=~/.ssh/other.pub` names another key. It adds `grim` too. Everything else is
the console's image: no guide-seen, no network, no sign-in.

Keep it off cards that leave the house. `check.sh --dev` checks it, requiring the key
and SSH rather than refusing them.

## Check an image

```sh
os-image/check.sh os-image/deploy/<date>-open-game-console.img
os-image/check.sh --dev os-image/deploy/<date>-open-game-console-dev.img
```

It checks, each with `list.sh`, and stops at the first that fails:

- Nothing of one console and no way in: each line of [What is not on it](#what-is-not-on-it),
  and `userconfig.service` (the first boot's question for a user name) not enabled.
- The console on it: `~/console`, `~/godot/godot` (runnable, `pi`'s), Get Games and no
  other game, butler and both runtimes, all of them `pi`'s; `console.service` and
  `console-preload.service` enabled; the boot logo as Plymouth's default theme; the
  quiet boot; the Wi-Fi polkit rule, the country helper and its sudoers line; the
  other helpers and the uinput rule; each package in the list installed.
- That `cmdline.txt` and `cmdline.txt.before-console` name the root partition (see
  [How it works](#how-it-works)).

It takes about 20 seconds, each check starting a container.

## Look inside an image

`list.sh` mounts an image's partitions read-only in a privileged Docker container and
lists paths on it, as they will be on the Pi:

```sh
os-image/list.sh /home/pi                                    # the newest in deploy/
os-image/list.sh -c /etc/hostname /boot/firmware/issue.txt   # print files
os-image/list.sh os-image/open-game-console-lite.img /home   # another image
```

The root partition is `/` and the boot partition `/boot/firmware`. It ends non-zero
when a path is not there, so a check can be built on it. It lists from inside the
image (`chroot`), so files show the image's own owners, such as `pi`.

## What has and has not been checked

On this Mac, on 2026-11-21:

- `build.sh` ran to the end three times: twice for the console's image (the second
  after the X11 libraries were added) and once with `--dev`. `check.sh` passed each,
  the dev one with `--dev`. (pi-gen ran 6 min 13 s without the console's stage, in
  TASK-14.1.)
- `check.sh` fails where it should: TASK-14.1's plain image at "the menu at
  ~/console", the older image below at its `ssh` file, the console's image with
  `--dev` at "a dev image has a key", and the dev image without `--dev` at
  "no ~/.ssh/authorized_keys".
- The dev image's `authorized_keys` holds the key wizardbox takes
  (`SHA256:c/DaP3Wx…`, `~/.ssh/id_ed25519.pub`), and `grim` is on it and not on the
  console's image.
- During the build: butler 15.32.0's download matched `get-butler.sh`'s sha256,
  `setup-runtimes.sh` took the Box64 archive and said "x11: yes" and "box64-0.4.4:
  yes", and `setup-pi.sh` ended "Console set up on the image, for pi". `03-leave-out`
  found nothing to remove.
- Godot: the release zip's sha512 matched Godot's `SHA512-SUMS.txt`, and the file in
  it is byte for byte wizardbox's `~/godot/godot` (`4.7.2.stable.official.ed1daf0bf`).
- In the image, beyond `check.sh`: the boot logo's theme is inside the initramfs
  (`lsinitramfs` in the image's `chroot`), so the logo shows before the root
  partition is up; `cmdline.txt` and its `.before-console` copy name the same
  partition; `/etc/hostname` says `open-game-console`; `~/.profile` has the console's
  lines.
- The libraries, by name, in the image's `ldconfig -p`: each one Godot opens that
  wizardbox has, and each one Spelunky's ARM64 build and Sonic's Linux build need.

On this Mac, on 2026-12-03, after `build.sh` learned to fetch its parts (until then
the Box64 archive was on this Mac alone, and no one else could build the image):

- `build.sh --parts` in a copy of the repo with no parts, in a folder with a space in
  its name, fetched both and checked them. With both there it fetched nothing. With
  one byte added to the Box64 archive it stopped, naming both sums.
- With stand-ins for `docker` and `df`, a whole build went through the parts and on to
  building pi-gen's container, where the stand-in stopped it.
- Not run: a whole build since the change. This Mac had 16 GB free, and a build asks
  for 20.

Not checked:

- The image has not been on a Pi. A card written from it, booted, is TASK-14.4: the
  logo, the menu, the guide, phones, Wi-Fi, Get Games.
- A first boot in a container turned on about thirty services the image has off,
  SSH and `userconfig` among them (TASK-14.1). That is systemd setting up services on
  a first boot, which it can do only when the root partition can be written as it
  starts. In the container it could. On a Pi the root partition starts read-only (no
  `rw` in `cmdline.txt`), and wizardbox, first booted from the same release, has none
  of those services on. So the Pi should not do it, but only a Pi shows it: after the
  first boot, `systemctl is-enabled ssh userconfig` must say `disabled` for both
  (TASK-14.4 has the card). Anything that adds `rw` to `cmdline.txt` would turn SSH on
  at the first boot.
- The menu has not run from this image anywhere, not even off-screen in a container.
  Its files are those `menu/deploy.sh` copies, and `setup-pi.sh image` was written to
  match a live run.
- No game was installed through Get Games (nobody has with a real account yet).
- The boot logo on a 4K TV without wizardbox's `video=` line.

## How it works

`build.sh` uses pi-gen's own Dockerfile and `build.sh`, but runs the container itself
rather than through pi-gen's `build-docker.sh`. That script breaks on a path with a
space in it, as this repo's has, and cannot add stages from outside pi-gen's folder.

- pi-gen's settings are in two files. `pi-gen-config` holds the fixed ones. A second,
  made by `build.sh` in a temporary folder and gone when it ends, holds the date, the
  list of stages, the password and, for `--dev`, the SSH settings. pi-gen reads it last.
- The work volume is a Docker volume, not a folder on the Mac: pi-gen needs a Linux
  file system for device files and owners. `deploy/` is the Mac's folder, shared into
  the container, so the image is written straight to it.
- Each `os-image/stage-*` folder is shared into the container and added after stage2,
  in name order. Only the last stage is made into an image, and it needs pi-gen's
  `EXPORT_IMAGE` file, which names the image (`-dev` for `--dev`).
- `menu/pi`, `store` and `parts` are shared into the container read-only, at
  `/console-src`, for `stage-console` to copy from. `CONSOLE_DEV` and `GODOT_FILE` are
  handed to pi-gen in its environment.
- The image is named with the Mac's date. The container's clock is in UTC.

`stage-console`'s steps, in order:

| Step | Does |
|---|---|
| `prerun.sh` | starts from a copy of stage2's system |
| `00-packages` | installs the list above |
| `01-console` | copies the menu, Godot and Get Games, runs `get-butler.sh` and `setup-runtimes.sh` as `pi`, checks both runtimes came, then runs `setup-pi.sh image pi` |
| `02-dev` | `--dev` only: installs `grim` |
| `03-leave-out` | removes anything of one console a step put there, and, unless `--dev`, the SSH keys and SSH |

`setup-pi.sh` keeps `cmdline.txt` as it found it, in `cmdline.txt.before-console`, for
its `undo`. In the image that copy is made before pi-gen gives `cmdline.txt` the root
partition's id, so it says `root=ROOTDEV`, pi-gen's placeholder, and an undo would
leave a Pi that cannot find its root partition. After pi-gen, `build.sh` writes the
id into the copy too: the boot partition is FAT, which the container can write.

To build on a newer Raspberry Pi OS: change `PI_GEN_COMMIT` in `build.sh` to a newer
`*-raspios-trixie-arm64` tag (`git ls-remote https://github.com/RPi-Distro/pi-gen`).
The next build fetches it. To move to another Godot: change `GODOT_FILE` and
`GODOT_SHA256` in `build.sh`.

## The older image

`os-image/open-game-console-lite.img` (2.9 GB, 19 Nov) was not made by `build.sh`. It
is Raspberry Pi's own Lite image of 2026-10-06, written with Raspberry Pi Imager's
settings: its boot partition's `user-data` names the Pi, adds `pi` and an SSH key, and
turns off SSH passwords. `list.sh` shows its root partition holds nothing of the
console: `/home/pi` has only `.bash_logout`, `.bashrc` and `.profile`, and there is no
`console.service`. Its `/etc/hostname` says `raspberrypi`: cloud-init renames it on
the first boot. `check.sh` refuses it: it has a file named `ssh` on its boot
partition.
