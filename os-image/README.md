# The SD card image

`build.sh` makes the console's SD card image on this Mac. It runs pi-gen, Raspberry
Pi's own image builder, in Docker: the Mac cannot write ext4, a Linux container can.

The image is Raspberry Pi OS Lite with the console on it: the menu, Godot, Get Games
with butler and its runtimes, and the menu's boot setup. It carries nothing of one
console and no way in over the network. `build.sh --dev` makes the same image with
this Mac's SSH key and SSH on. `check.sh` checks an image, and `build.sh` runs it at
the end of each build.

An Orange Pi 5 has an image of its own, made from Armbian by `orangepi5/build.sh`:
[orangepi5/README.md](orangepi5/README.md). No Orange Pi has been started from it.
The [Orange Pi 4 Pro images](orangepi4pro/README.md#download-a-card) use
Orange Pi's Debian and an X server. The [0.3.10 release](https://github.com/normand1/open-game-console/releases/tag/orangepi4pro-image-0.3.10)
includes a standard card and one for an OV5647 on CAM1.
The rest of this file is the Raspberry Pi's image.

## Build it

```sh
os-image/build.sh          # deploy/<date>-open-game-console.img
os-image/build.sh --dev    # deploy/<date>-open-game-console-dev.img
```

- It needs Docker Desktop running on an Apple Silicon Mac. pi-gen's container is then
  arm64 like the Pi, so nothing is emulated. The script stops on any other machine.
- It needs the internet: pi-gen fetches every package, `get-butler.sh` fetches butler
  from itch.io, and the first build fetches the parts below.
- It puts three parts on the image from `os-image/parts/`, which git ignores. A part
  that is not there is fetched, and all are checked before the build starts: one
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
  - `mesa-held/`, six packages of Mesa 26.2.7 from the pool of
    [Raspberry Pi's archive](https://archive.raspberrypi.com/debian/pool/main/m/mesa/),
    each with its sha256 in `build.sh`
    ([Mesa is held at 26.2.7](#mesa-is-held-at-2627) has why).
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
| `python3-dbus` | the receiver for games sent from a computer ([store/README.md](../store/README.md#from-a-computer)) tells the network a console is here through Avahi, over D-Bus. Without it the receiver says so in its log and a computer finds the console by its name or its address. Added 2026-12-05; no image has been built with it yet. A dev image built before it was added had it all the same (1.4.0, on a Pi 5 that day), brought by `unattended-upgrades`, so the line only makes sure of it |

#### Mesa is held at 26.2.7

pi-gen takes each package as Raspberry Pi's archive has it on the day, so two builds
of the same commit can differ. The image published on 3 Dec 2026 has Mesa (the
graphics drivers: `libgl1-mesa-dri`, `mesa-vulkan-drivers` and four more)
at `26.2.7-1~bpo13+0~rpt1`. One built two days later took `26.2.8`, and on a Pi 5 its
menu closed as soon as it started, over and over: the boot logo, two lines of text
for two seconds, and round again. The same build with 26.2.7 put back started, on
the same Pi and card. Nothing else differed between the two.

So `stage-console/02-mesa-held` installs 26.2.7's six packages over the archive's and
holds them (`apt-mark hold`), so that a later `apt upgrade` on a console leaves them.
`build.sh` fetches them from the archive's pool, which keeps the older files though
its index lists only the newest, and checks each against the sha256 it holds;
`check.sh` fails an image whose Mesa is another version, or not held.

Not known: what the menu said as it closed (that card had no network to ask it
over, and `start-console.sh` did not yet hold the log's end on the TV, as it does
now), which part of Mesa is at fault (26.2.8's notes list changes to the Pi's shader
compiler and to V3D's samplers), and whether a Pi 4 is caught too.

To let go of the hold: build with a newer Mesa (take `02-mesa-held` out for the
try), start a Pi 4 and a Pi 5 from it, and see the menu draw. If it does, take out
the stage, `MESA_*` in `build.sh` and the check in `check.sh`. A console already
made keeps its hold until `sudo apt-mark unhold` names the six packages. If the
archive ever drops 26.2.7's files, `build.sh --parts` stops and says which it could
not fetch.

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
- **Punch Quarry** and the other camera games. [Get Games](../store/README.md#motion-tracking)
  fetches them and the tracker they need when a player asks. The tracker takes
  155 MB in `~/console-motion/venv`. Its system packages (`python3-venv`,
  `rpicam-apps-lite`, `v4l-utils`) are already on the image. Get Games carries
  **Motion Tracking Test** inside its own folder and adds it to the menu with a
  camera game.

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
- No game played with the camera (`~/store/motion`, and the `motion-` entries in
  `~/games`), and no hand tracker (`~/console-motion`): Get Games' Motion Tracking
  source fetches both when a player asks.
- No game sent from a computer (`~/store/sent`, and the `rom-` and `sent-` entries in
  `~/games`), no computer trusted to send one (`~/.config/console/computers.json`), and
  no RetroArch: a console fetches that the first time a ROM arrives. The receiver
  itself is on the image, in `~/games/get-games/portal`, and `check.sh` looks for it.
- No SSH host keys, and the machine id says `uninitialized`. The first boot makes
  both (`regenerate_ssh_host_keys.service`, and systemd), so no two cards share them.
- No `total_mem=1024` in `config.txt`: wizardbox's way of acting as a 1 GB board.
- Nothing set in the boot partition's `user-data` and `network-config`.

Nor is there a web browser, which Raspberry Pi OS Lite does not carry. The menu's
streaming services are on the image with the menu (`~/console/streaming`), and the
first one a player starts asks to fetch Chromium
([Streaming services](../menu/README.md#streaming-services)). `check.sh` does not
look for either, and no image has been built since they were added.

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

`--board=orangepi5` checks an Orange Pi 5's image, which has Armbian's boot files in
place of these: [Check an image](orangepi5/README.md#check-an-image) there. An image
of one board is refused when checked as the other's.

`try-menu.sh IMAGE` starts the menu from an image with no board: in a container, on
a screen in memory drawn by the processor. It passes when the menu's page for phones
answers and the session stays up, and keeps the session's log. It tells whether an
image's system has what the menu needs to start, and nothing of the board
([Start the menu with no board](orangepi5/README.md#start-the-menu-with-no-board)).
On the published 0.3.8 image the menu loaded in 1.4 s.

## Look inside an image

`list.sh` mounts an image's partitions read-only in a privileged Docker container and
lists paths on it, as they will be on the Pi:

```sh
os-image/list.sh /home/pi                                    # the newest in deploy/
os-image/list.sh -c /etc/hostname /boot/firmware/issue.txt   # print files
os-image/list.sh os-image/open-game-console-lite.img /home   # another image
```

The root partition is `/` and the boot partition `/boot/firmware`. An image with one
partition, as an Orange Pi 5's, is that partition as `/`. It ends non-zero
when a path is not there, so a check can be built on it. It lists from inside the
image (`chroot`), so files show the image's own owners, such as `pi`.

## The published image

For **Orange Pi 4 Pro**, see [the board's downloads](orangepi4pro/README.md#download-a-card).
Both 0.3.10 variants were built from the tagged source with SSH disabled.
Each passed its build checks and a read-only comparison of all 344 console
files against the signed update archive. See the
[board's release notes](https://github.com/normand1/open-game-console/releases/tag/orangepi4pro-image-0.3.10)
for checksums, package lists and the limits of the tests.

For **Raspberry Pi 4 and 5**, the published image is
`open-game-console-0.3.8.img.xz`, in the release
[`image-0.3.8`](https://github.com/normand1/open-game-console/releases/tag/image-0.3.8)
of this repo. It is the fourth: `image-0.3.4`, `image-0.3.5` and `image-0.3.7` came
before it, and are still there. [opengameconsole.org/install](https://opengameconsole.org/install) is the
page that offers it, and `https://opengameconsole.org/download` sends a browser to the
file.

- It is the console's image, not the dev one, built by `build.sh` in a fresh clone of
  this repo. A working copy can hold what git ignores and the build would still copy;
  a fresh clone holds only what is public.
- Packed with `xz` it is 0.84 GB (838,424,084 bytes), from 3.93 GB. GitHub takes
  a file of up to 2 GiB in a release, and Raspberry Pi Imager writes the packed file
  as it is.
- The release also has the file's `.sha256`, and `open-game-console-0.3.8.packages.txt`:
  the list pi-gen writes of every package on the image, with its version.
- An image's release is never the repo's latest release (`--latest=false`). A console
  looks for an update at the latest release, which has to be a version's (`v0.3.8`),
  with its manifest ([Updates](../menu/README.md#updates)).
- The website cannot hold the file: its host caps a file at 25 MiB.

To publish another, when a version is worth a new card: release the version (the
Release action), then run the Image action, `.github/workflows/image.yml`:

```sh
gh workflow run image.yml --repo normand1/open-game-console          # builds and publishes
gh workflow run image.yml --repo normand1/open-game-console -f publish=false   # builds and checks only
```

It runs `build.sh` on one of GitHub's arm64 machines (`ubuntu-24.04-arm`, free for a
public repo), so the build costs this Mac nothing. In order, it:

- stops unless `menu/pi/VERSION` is released and the console's files on main are that
  release's, or when `image-VERSION` is published already;
- runs `build.sh`, which ends with `check.sh` (a build takes about 14 GB at its
  height; the machine had 106 GB free, and the job clears unused toolchains should it
  ever have under 25);
- packs the image with `xz -T0 -6`, tests the packed file, and checks it unpacks to
  the image;
- checks with `same-as-release.sh` that `~/console` and `~/games/get-games` on the
  image are the release's archive, file for file;
- writes the notes with `image-notes.sh`: what the image is, how to write it, what is
  new (each commit since the last image that changed what goes on a card, but for the
  parts `build.sh` fetches, which are added by hand), what is on it, its sha256, and
  where to report a problem;
- publishes `image-VERSION` with `--latest=false`, fetches the file back from its
  address to check its sha256, and checks the latest release is still a version's;
- gives, in its summary, the lines for the website's `public/install/image.js`.

Then two places name the image by hand: the root
[README](../README.md#install-it-on-an-sd-card) and this section. The website's repo
takes the summary's lines in `public/install/image.js`, and the version, file name,
size and sum on the page beside it, and is deployed after. The notes can be changed
once published: `gh release edit image-VERSION --notes-file FILE`.

The same can be done on a Mac with Apple Silicon (Docker Desktop running), as every
image up to 0.3.8 was:

```sh
git clone https://github.com/normand1/open-game-console.git fresh   # tags too, for the notes
fresh/os-image/build.sh                  # ends with check.sh: go on only if it passes
cd fresh/os-image/deploy
V=$(cat ../../menu/pi/VERSION)
xz -T0 -6 -k -c *-open-game-console.img > open-game-console-$V.img.xz    # 4 to 6 minutes
shasum -a 256 open-game-console-$V.img.xz > open-game-console-$V.img.xz.sha256
cp *-open-game-console.info open-game-console-$V.packages.txt
gh release download v$V --repo normand1/open-game-console --pattern 'console-*.tar.gz'
../same-as-release.sh *-open-game-console.img console-$V.tar.gz
../image-notes.sh $V open-game-console-$V.img.xz open-game-console-$V.packages.txt > NOTES.md
gh release create image-$V --repo normand1/open-game-console --latest=false \
    --title "SD card image, $V" --notes-file NOTES.md \
    open-game-console-$V.img.xz open-game-console-$V.img.xz.sha256 \
    open-game-console-$V.packages.txt
gh release view --repo normand1/open-game-console    # still the newest version
```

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

On this Mac, later on 2026-12-03, for [the published image](#the-published-image):

- `build.sh` ran to the end in a fresh clone of the public repo, at `0c6624b` with the
  menu's 0.3.4: the first whole build since it fetches its parts, and the first made
  outside this project's working copy. It fetched Godot, the Box64 archive and pi-gen,
  pi-gen ran 12 min 49 s, and `check.sh` passed.
- On the image, beyond `check.sh`: `~/console/update-url` holds the latest release's
  address, `release-signers` is in `~/console` and in `/etc/console`, and `LICENCES.md`
  and its thirteen licence texts are in `~/console/launcher/licences`.
- `xz -T0 -6` packed it to 840,676,840 bytes. `xz -t` passed, and unpacked it has the
  image's sha256 again.
- The file downloaded from `https://opengameconsole.org/download` has the sha256 the
  release gives, and GitHub's latest release is still `v0.3.4`.

On a Pi, reported 2026-12-05:

- A Pi has been started from the published image (`image-0.3.4`), by the console's
  owner, with no cable and no keyboard to begin with. The card
  was written from the published file with Raspberry Pi Imager 2.0.12's command line,
  which checked it after writing. The Pi reached the menu and its guide, raised its
  own Wi-Fi, took a phone on it as the remote, and opened Get Games. Four things were
  wrong, all changed since (the next list has how each went on a Pi):
  - the guide asked for a network cable for its first 20 seconds, before the
    console's own Wi-Fi was up;
  - nothing said that the second code was a new one to scan;
  - the home network's password was typed on the phone, the join failed, and the
    console's own Wi-Fi did not come back: nothing but a keyboard could reach it
    (why the join failed is not known);
  - Get Games listed itch.io and PortMaster only, since the other two sources were
    turned on by scripts run over SSH, which this image has not got.

  [Wi-Fi](../menu/README.md#wi-fi) has the first three, and
  [A source that is off](../store/README.md#a-source-that-is-off) the last.

On the same Pi, a Pi 5 with 4 GB, later on 2026-12-05, from dev images built from
the working copy with those four changes (SSH on, so its logs could be read):

- The first, built that day, never showed its menu: Mesa 26.2.8
  ([Mesa is held at 26.2.7](#mesa-is-held-at-2627)). `check.sh` had passed it, and
  now fails it, at "Mesa held at".
- The second, the same with Mesa held, started. Its owner walked the guide's four
  steps with an iPhone: the console's own Wi-Fi was up before anything asked for a
  cable, a join that failed brought it back, and a second join worked
  ([menu/README.md](../menu/README.md#known-limits) has the times). From the phone,
  the Internet Archive was turned on in 10 s and GOG in 5 min 46 s, and a game from
  each was installed and played ([store/README.md](../store/README.md#a-source-that-is-off)).
- `build.sh --parts` fetched a Mesa package that had been taken away, and checked
  all six.

On this Mac, that night, for the second published image (`image-0.3.5`):

- `build.sh` ran to the end in a fresh clone of the public repo, at `2376a25` with the
  menu's 0.3.5: the first whole build since it fetches Mesa itself. It fetched Godot,
  the Box64 archive, the six Mesa packages and pi-gen, pi-gen ran 11 min 38 s, and
  `check.sh` passed, "Mesa held at" among its lines.
- Its list of packages is the 0.3.4 image's, each at the same version: the only
  change is that the six Mesa packages are marked as held. Against the dev image that
  started on the Pi 5 it lacks one package, `grim`, which only a dev image has.
- `~/console` and `~/games/get-games` on it are release 0.3.5's, file for file: 258
  files with the same sha256 as that release's archive unpacked.
- `xz -T0 -6` packed it to 837,574,616 bytes in under four minutes. `xz -t` passed,
  and unpacked it has the image's sha256 again.
- The file downloaded from the release's own address, and from
  `https://opengameconsole.org/download` once the website offered it, has the sha256
  the release gives. GitHub's latest release is still `v0.3.5`.

On this Mac, on 6 Dec 2026, for the third published image (`image-0.3.7`):

- `build.sh` ran to the end in a fresh clone of the public repo, at `cd44326` with the
  menu's 0.3.7, its parts copied in from this working copy and checked by their
  sums. `check.sh` passed, the Bluetooth settings and "Mesa held at" among its
  lines. pi-gen ran 31 min 26 s, where it took under 13 before: stage0 to stage2
  took 8 min, the console's stage 10 min 43 s and making the image 12 min 49 s. Why
  those two were so much slower was not looked into.
- Its list of packages is the 0.3.5 image's, all 772 at the same version, the six
  Mesa packages held. No web browser is among them: the streaming row fetches one
  when it is first asked for ([Streaming services](../menu/README.md#streaming-services)).
- `~/console` and `~/games/get-games` on it are release 0.3.7's, file for file: 285
  files with the same sha256 as that release's archive unpacked, `~/console/streaming`
  among them.
- `xz -T0 -6` packed it to 838,054,664 bytes in six minutes. `xz -t` passed, and
  unpacked it has the image's sha256 again.
- The file downloaded from the release's own address, and from
  `https://opengameconsole.org/download` once the website offered it, has the sha256
  the release gives. GitHub's latest release is still `v0.3.7`.

On this Mac, that night, for the fourth published image (`image-0.3.8`):

- `build.sh` ran to the end in a fresh clone of the public repo, at `a568708` with the
  menu's 0.3.8, which has Get Games' Motion Tracking source. It fetched its parts and
  checked them. `check.sh` passed, "no game from Motion Tracking, nor the hand
  tracker" among its lines. pi-gen ran 26 min 58 s: stage0 to stage2 took 6 min, the
  console's stage 13 min 24 s and making the image 7 min 30 s.
- Its list of packages is the 0.3.7 image's, all 772 at the same version.
- `same-as-release.sh` found `~/console` and `~/games/get-games` on it to be release
  0.3.8's archive, file for file: 288 files. Against 0.3.7's archive it named the
  files that differ, and failed.
- `xz -T0 -6` packed it to 838,424,084 bytes in four and a half minutes. `xz -t`
  passed, and unpacked it has the image's sha256 again. `image-notes.sh` wrote its
  notes, with their line about Motion Tracking written out by hand.
- The file downloaded from `https://opengameconsole.org/download` has the sha256 the
  release gives. GitHub's latest release is still `v0.3.8`.

On GitHub, the same night, the Image action's first run, with publishing off, at
`4c9bde4` (0.3.8, the action and its scripts added since):

- The whole run took 11 minutes. pi-gen ran 3 min 51 s, where it took 27 minutes on
  this Mac: stage0 to stage2 2 min 35 s, the console's stage 24 s and making the
  image 43 s. Packing took 4 min 29 s on its four cores.
- `check.sh` passed, with the same 29 packages of the console's stage. `xz` packed it
  to 824,023,952 bytes (0.82 GB). `same-as-release.sh` found it to be release
  0.3.8's, file for file, 288 files, and `image-notes.sh` wrote its notes.
- Nothing was published: `image-0.3.8` came from this Mac. No image built by the
  action has been published or started on a Pi yet.

Not checked:

- On that Pi, nobody looked at what the notes below ask of a first boot: the image
  has no SSH to ask over (TASK-14.4).
- A first boot in a container turned on about thirty services the image has off,
  SSH and `userconfig` among them (TASK-14.1). That is systemd setting up services on
  a first boot, which it can do only when the root partition can be written as it
  starts. In the container it could. On a Pi the root partition starts read-only (no
  `rw` in `cmdline.txt`), and wizardbox, first booted from the same release, has none
  of those services on. So the Pi should not do it, but only a Pi shows it: after the
  first boot, `systemctl is-enabled ssh userconfig` must say `disabled` for both
  (TASK-14.4 has the card). Anything that adds `rw` to `cmdline.txt` would turn SSH on
  at the first boot.
- The menu had not run from this image anywhere before that Pi, not even off-screen
  in a container, and nothing was measured there. Its files are those
  `menu/deploy.sh` copies, and `setup-pi.sh image` was written to match a live run.
- A Pi started from the second published image (`image-0.3.5`), the third
  (`image-0.3.7`), whose streaming row has run on no Pi at all, or the fourth
  (`image-0.3.8`), whose Motion Tracking has installed games on a Pi 5 with no
  screen, and from no menu. The dev image that
  started on the Pi 5 has the same system but for `grim` and SSH, with the menu as it
  was that afternoon: the page that says the console is connected, the progress while
  a source is turned on and itch.io's sign-in before its games came after it, and have
  run on the Mac only.
- Any image on a Pi 4: the one Pi started from an image so far is a Pi 5.
- No game was installed from itch.io through Get Games on an image's console.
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
