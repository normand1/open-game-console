# Open Game Console

Turn a Raspberry Pi 4, Raspberry Pi 5 or Orange Pi 4 Pro into a console that
starts straight into a menu of games on your TV. Each player's phone can be a
controller, with nothing to install. This repo has the console software, SD
card builders and printable cases.

| The menu, on the TV | The remote, on a phone | The Arcade Wedge case |
|---|---|---|
| ![the menu](menu/docs/menu.png) | ![the remote](menu/docs/remote.png) | ![the case](case/arcade_wedge/preview/assembled.png) |

[Where it stands](#where-it-stands) describes what has been tested on each board.

## What it does

- **Starts into a menu.** Power on, and the TV shows the games: each on a cartridge in
  a row, with favourites and a search by name. No login prompt and no desktop.
- **Phones are the controllers.** The TV shows a QR code. A phone that scans it gets a
  web page: a remote for the menu, and a gamepad or a touchpad for a game that reads a
  controller or a mouse. A game can serve a page of its own instead. A USB controller
  and a keyboard work too, and so does the TV's own remote, where the TV passes its
  buttons on.
- **Gets its games itself.** Get Games, an entry in the menu, downloads the games a
  player picks on their phone, from itch.io and from PortMaster. Two more sources, GOG
  and the Internet Archive's MS-DOS games, are listed there as off until a console's
  owner turns them on, from a phone: [store/README.md](store/README.md) has why, and
  what turning one on does. No game is in this repo or on the image.
- **Takes the games you already have.** A ROM, one of GOG's installers or a game made
  for the console, dropped on a page the console serves to a computer on the network,
  joins the menu. Nobody signs in to anything. There is an app for macOS and an
  installer for Omarchy ([desktop/README.md](desktop/README.md)).
- **Is set up from the sofa.** Wi-Fi, the screen's size and margin, the sound output,
  the colours, controllers and updates are screens of the menu, worked from a phone. A
  console with no network raises a Wi-Fi network of its own, so that a phone can put it
  on the home Wi-Fi with no cable and no keyboard.
- **Updates itself.** It looks for a newer release each time it starts, and asks before
  it fetches one. It takes only a release whose signature it knows, and goes back to
  the software it had if the new one will not start.
- **Can see hands.** With a camera and a hand tracker, a game is played with no
  controller at all. The tracker is the
  [Open Game Console Motion](https://github.com/normand1/open-game-console-motion)
  library, a repo of its own. It is not on the image: its README has how to put it on
  a Pi.

## What you need

- **A Raspberry Pi 4 or 5, or an Orange Pi 4 Pro.** Download the image for your
  board. The [Orange Pi 5](#an-orange-pi-5) has a separate experimental build.
- **A microSD card.** Allow 3.7 GiB for Raspberry Pi or 7,400 MiB for Orange Pi
  4 Pro, plus room for games. Get Games keeps at least 1 GB free.
- **A TV**, an HDMI cable (micro-HDMI at the Raspberry Pi, full-size HDMI at
  the Orange Pi 4 Pro), and the board's power supply.
- **A phone** with a camera and a web browser, for each player.
- **Your home network**: Wi-Fi, or a cable from the Pi to the router. Phones reach the
  console over it.
- **A computer to make the card on.**

A USB game controller, a keyboard, a camera for games played with the hands, and a
printed [case](case/README.md) are extras.

## Install it on an SD card

### Download the image

1. **Choose the file for your board** and leave it packed.

   | Board | Download |
   |---|---|
   | Orange Pi 4 Pro, standard | [open-game-console-0.3.10-orangepi4pro.img.xz](https://github.com/normand1/open-game-console/releases/download/orangepi4pro-image-0.3.10/open-game-console-0.3.10-orangepi4pro.img.xz) |
   | Orange Pi 4 Pro with a single [OV5647 on CAM1](os-image/orangepi4pro/camera/README.md) | [open-game-console-0.3.10-orangepi4pro-ov5647.img.xz](https://github.com/normand1/open-game-console/releases/download/orangepi4pro-image-0.3.10/open-game-console-0.3.10-orangepi4pro-ov5647.img.xz) |
   | Raspberry Pi 4 or 5 | [open-game-console-0.3.8.img.xz](https://opengameconsole.org/download) |

   The [Orange Pi 4 Pro release](https://github.com/normand1/open-game-console/releases/tag/orangepi4pro-image-0.3.10)
   includes checksums and package lists. Use a 16 GB or larger card for that
   board. **Writing the image erases the selected card.** To update the
   software on an existing console, choose **Update** in the system menu.
2. **Write it to the card** with
   [Raspberry Pi Imager](https://www.raspberrypi.com/software/): choose "Use custom"
   for the operating system, then the file, then the card. Leave Imager's own
   settings off (a user, a network, a key). The image has its user already, and the
   console joins Wi-Fi from its own screen. The image is a copy of a whole card, so it
   has to be written this way: copied onto the card as a file, it does nothing.
3. **Start it**: [The first start](#the-first-start).

The card is as a console would be handed to someone: no SSH, no key, no password
anyone knows. Everything is done from the menu.
The [Raspberry Pi installation page](https://opengameconsole.org/install) and
[Raspberry Pi release](https://github.com/normand1/open-game-console/releases/tag/image-0.3.8)
cover the Raspberry Pi card. The [Orange Pi 4 Pro guide](os-image/orangepi4pro/README.md)
covers its hardware, game settings and build steps.

### Make the card from this repo

Clone the repository with `git clone https://github.com/normand1/open-game-console.git`.
For an **Orange Pi 4 Pro**, follow the
[Orange Pi 4 Pro builder instructions](os-image/orangepi4pro/README.md#build-it).
For an **Orange Pi 5**, use the [Armbian build](#an-orange-pi-5).
For a **Raspberry Pi**, choose one of the two methods below.

| | [Build the console's image](#build-the-consoles-image) | [Start from Raspberry Pi OS](#start-from-raspberry-pi-os) |
|---|---|---|
| The card you get | As a console would be handed to someone: no SSH, no key, no password anyone knows. Everything is done from the menu | A Pi you can log in to over SSH, with the console on it. The way to work on the software |
| You need | An Apple Silicon Mac with Docker Desktop and 20 GB free | A computer with `ssh` and `rsync`, and the Pi on your network |
| Where it stands | The image builds and passes its own checks. No Pi has started from one yet | How the one console was made, a piece at a time. Not done in one go on a new card |

Both put the same two parts on the card, beside what is in this repo: Godot 4.7.2 for
Linux arm64, the engine the menu runs on, from Godot's own release, and Box64 0.4.4,
which Get Games runs x86 games through, from
[a release of this repo](https://github.com/normand1/open-game-console/releases/tag/box64-0.4.4-rpi4).
`os-image/build.sh` fetches both into `os-image/parts/`, which git ignores, and uses
neither unless its sha256 is the one the repo holds.

### Build the console's image

`os-image/build.sh` makes the image with pi-gen, Raspberry Pi's own image builder, in
Docker. It has only been run on an Apple Silicon Mac, where Docker's Linux is arm64
like the Pi's, and stops where it is not.

1. **Build it**, with Docker Desktop running:

   ```sh
   os-image/build.sh                # os-image/deploy/<date>-open-game-console.img
   os-image/build.sh --country=GB   # the same, with a Wi-Fi country other than US
   ```

   It fetches the two parts the first time, takes about ten minutes, most of it
   downloading and installing packages, and checks the image at the end. The country
   is the one the Wi-Fi radio keeps to, and the menu's Wi-Fi screen can change it
   later. [os-image/README.md](os-image/README.md) has what is on the image and what
   is left off.

2. **Write it to the card** with
   [Raspberry Pi Imager](https://www.raspberrypi.com/software/): choose "Use custom"
   for the operating system, then the `.img` file, then the card. Leave Imager's own
   settings off (a user, a network, a key). The image has its user already, and the
   console joins Wi-Fi from its own screen.

`os-image/build.sh --dev` makes the same image with your SSH key on it and SSH on, for
working on the software ([The dev image](os-image/README.md#the-dev-image)).

#### An Orange Pi 5

Raspberry Pi OS does not start on an Orange Pi 5, so that board has an image of its
own: Armbian (Debian 13, the mainline kernel) with the same console on it.

```sh
os-image/orangepi5/build.sh          # os-image/orangepi5/deploy/<date>-open-game-console-orangepi5.img
```

It takes under two minutes once its parts are fetched, and is written to a card the
same way. The board has no Wi-Fi, so it needs a network cable to the router. It
builds, passes its checks, and its menu starts from the image in a container: no
Orange Pi has been started from it, and
[os-image/orangepi5/README.md](os-image/orangepi5/README.md) has what is known not
to work there (the TV's remote, the volume from a phone, ribbon cameras) and what
nobody has tried, which is everything on the board.

### Start from Raspberry Pi OS

1. With Raspberry Pi Imager, write **Raspberry Pi OS Lite (64-bit)** to the card. In
   Imager's settings give it a name (`mybox` below), a user named `pi` (the only name
   tried), your SSH public key, and your Wi-Fi if the Pi has no cable. The dev console
   runs the release of 6 Oct 2026, on Debian 13.

2. Start the Pi from the card. Then, from the repo's folder on your computer:

   ```sh
   PI=pi@mybox.local

   # The packages the console needs beyond Raspberry Pi OS Lite
   ssh $PI sudo apt-get update
   grep -v '^#' os-image/stage-console/00-packages/00-packages-nr |
       xargs ssh $PI sudo apt-get install -y --no-install-recommends

   # The two parts: Godot where the menu and the games look for it, and the Box64
   # archive in the home folder, where store/deploy.sh finds it
   os-image/build.sh --parts
   ssh $PI mkdir -p godot games
   scp os-image/parts/Godot_v4.7.2-stable_linux.arm64 $PI:godot/godot
   ssh $PI chmod +x godot/godot
   scp os-image/parts/box64-0.4.4-rpi4.tar.xz $PI:

   # The menu, then Get Games
   PI=$PI menu/deploy.sh
   PI=$PI store/deploy.sh

   ssh $PI sudo reboot
   ```

   `menu/deploy.sh` copies the menu to `~/console` and runs its setup, which is safe to
   run again ([Put it on the Pi](menu/README.md#put-it-on-the-pi)). `store/deploy.sh`
   adds Get Games, fetches butler, itch.io's installer, and unpacks Box64
   ([Runtimes](store/README.md#runtimes)). `os-image/build.sh --parts` needs no Docker.

To go back to a plain text boot with a login prompt: `sh ~/console/setup-pi.sh undo` on
the Pi, then restart it.

### The first start

Put the card in the Pi, plug the Pi into the TV, and give it power. A card made from
the image grows its system to fill the card the first time it starts.

After a short opening, the TV shows a guide to connecting a phone, with a code for the
phone's camera:

- **With a network**, a cable to the router or a Wi-Fi network given in Imager, put the
  phone on your home Wi-Fi and scan the code. The phone's browser opens the remote.
- **With none**, the console makes a Wi-Fi network of its own within a few seconds,
  named `Console-` and four letters, and the guide counts four steps from there to
  your home Wi-Fi:
  1. Scan the code to join the console's network.
  2. Scan the new code that takes its place, which opens the remote.
  3. Press OK on the remote, choose your network from the list and type its password
     on the phone.
  4. The console leaves its own network for yours. Scan one last time, once the phone
     is back on your Wi-Fi.

  The TV then says **You are connected**: press OK to open the games.

  A wrong password, or a network that does not answer, brings the console's own
  network back, with the first code to start again from.
  [Wi-Fi](menu/README.md#wi-fi) has the rest.

The guide's other two pages are for a game controller, if you have one, and how to
choose a game. Once the console is on a network it looks for a newer release, and when
there is one it asks "Update to version ...?" after the guide: OK fetches it and
restarts the console.

A new console has one entry in its menu: Get Games.

## Once it is running

- **Get games.** Open Get Games, and pick where from, then a game, on the phone. The
  game downloads and joins the menu. itch.io's games come down under the player's own
  account. [store/README.md](store/README.md) has each source and what has been
  checked.
- **Check the camera.** Installing a game that uses your hands also adds
  [Motion Tracking Test](motion-tracking/README.md) to **Apps**. Open it to see
  which hands the camera picks up and to calibrate your reach.
- **Send a game from a computer.** Menu, then Send from a computer, shows an address.
  Open it in a browser on a computer, type the code the TV shows (once for each
  computer), and drop games on the page: ROMs for eight 8-bit, 16-bit and handheld
  systems, GOG's installers, or a game made for the console
  ([desktop/README.md](desktop/README.md)).
- **Add a game of your own.** A game is a folder with a `game.json` in it, sent from a
  computer as above, copied to `~/games` over SSH, or taken from a USB stick's
  `console-games` folder ([Add a game](menu/README.md#add-a-game)). No real stick has
  been tried yet.
- **Update.** The console asks as it starts when there is a newer
  [release](https://github.com/normand1/open-game-console/releases), and Menu, then
  Update, looks whenever it is opened ([Updates](menu/README.md#updates)).
- **Start over.** Menu, then Factory reset, erases the saved Wi-Fi networks, the
  sign-ins, the games that were installed with their saves, and the settings, and the
  console starts as from a new card ([Factory reset](menu/README.md#the-games-list)).
- **Everything else**: the controls, the controllers that work, the screens of the
  menu and what each was measured at are in [menu/README.md](menu/README.md).

## Make a game for it

- **With an AI coding agent.** [skills/open-game-console/SKILL.md](skills/open-game-console/SKILL.md)
  is a skill that takes an agent from an idea to a game installed on a console.
  [opengameconsole.org/make-a-game](https://opengameconsole.org/make-a-game/) serves
  it with what to tell the agent, and Menu, then Make a game, shows a code for that
  page.
- **The rules.** [CLAUDE.md](CLAUDE.md) is what a game must do to run well here: take
  every control from phones or leave phones to the console's gamepad, what is slow on
  this Pi's graphics driver, and how to check a game on the real screen. It is written
  for coding agents and reads as well for people.
- **Its place in the menu.** [Add a game](menu/README.md#add-a-game) has the
  `game.json` that names a game, says how it is played and starts it.
- **With the camera.** A game played with the hands is made with the
  [Open Game Console Motion](https://github.com/normand1/open-game-console-motion)
  library: the hand tracker, and a Godot addon a game copies in.
  [motion-tracking/](motion-tracking/README.md) is a worked example of it.

## Where it stands

- **The development console** is a Raspberry Pi 4 with 4 GB, called `wizardbox` in the
  READMEs. Its card also ran in a Raspberry Pi 5 for a few days at the end of November
  2026, and some of what the READMEs measure was measured there.
- **The SD card image** is published to download since 3 Dec 2026
  ([The published image](os-image/README.md#the-published-image)). It builds and passes
  its own checks. Its owner started a Pi from the first one, 0.3.4, which reached its
  menu and Get Games. What went wrong on that first start, and what was changed for
  it, is in
  [What has and has not been checked](os-image/README.md#what-has-and-has-not-been-checked).
  Those since, 0.3.5, 0.3.7 and the one offered now, 0.3.8, carry those changes: no Pi
  has been started from any of them yet. Each was built in a fresh copy of this repo,
  with its parts fetched or checked by the build. Nobody outside the project has built
  one yet. The Image action builds and publishes Raspberry Pi cards on GitHub.
- **Orange Pi 4 Pro** runs the menu on X11. The board has been tested with
  [A Short Hike on Vulkan](os-image/orangepi4pro/README.md#a-short-hike),
  PortMaster ports, DOS games and an OV5647 camera. The new 0.3.10 cards
  have been checked in a container and still need a physical first boot.
- **An Orange Pi 5** has an image since 12 Dec 2026, made from Armbian
  ([os-image/orangepi5](os-image/orangepi5/README.md)). It is not published, and no
  Orange Pi has been started from it.
- **Releases** are made from main by a GitHub action, the first on 2 Dec 2026. That
  console has taken them from its Update screen and from the question it asks as it
  starts ([Updates](menu/README.md#updates)).
- **Wi-Fi with no cable**: the console's owner put it on the home network from a phone,
  through the console's own Wi-Fi, on 3 Dec 2026.
- **Games from a computer** were built on 5 Dec 2026 and tried that day on a Pi 5:
  four Super Nintendo ROMs were sent from a Mac, and the two started from the menu ran
  at the speed they were made for, 60 frames a second and 50, worked by scripted
  presses. Its owner started one from a phone and left it with Home. No other system's
  ROM has been sent, and nothing of it has run on a Pi 4
  ([From a computer](store/README.md#what-was-checked-and-where)).
- **The cases**: of the eleven, the Arcade Wedge is the one that has been printed whole.
  Two are for a Raspberry Pi Zero, and nothing of the console's software has been run
  on one.

Each README says what was measured, and lists what has not been checked.
[ROADMAP.md](ROADMAP.md) is the plan the work set out from, on 21 Nov 2026. Much of it
is built since, and its tables are as they were written.

## What is here

| | What it is |
|---|---|
| [menu/](menu/README.md) | The console's software: the menu, the phone remote and gamepad, Wi-Fi, controllers, themes, screen savers, updates, the factory reset, and how to put it on a Pi |
| [store/](store/README.md) | Get Games: where games come from, and how they are found, installed, updated and removed |
| [desktop/](desktop/README.md) | Sending games to a console from a computer: an app for macOS, an installer for Omarchy, and a sender for a terminal |
| [tested-games/](tested-games/README.md) | The list of tested games, one file a game, and how to add a game or a test on your hardware by pull request |
| [third-party-games/](third-party-games/README.md) | Notes on running other people's Linux, x86 and Windows games on the Pi: what ran, how well, and how to test one |
| [os-image/](os-image/README.md) | Builds SD cards for Raspberry Pi, [Orange Pi 4 Pro](os-image/orangepi4pro/README.md) and [Orange Pi 5](os-image/orangepi5/README.md) |
| [skills/](skills/open-game-console/SKILL.md) | The skill an AI coding agent follows to make a game for the console |
| [CLAUDE.md](CLAUDE.md) | What a game must do to run well on the console, and how to check one |
| [motion-tracking/](motion-tracking/README.md) | A test of the camera, made with the motion library: it puts a box on each hand, or stretches strings between two pinches |
| [case/](case/README.md) | Eleven cases to print, each drawn by one build123d script, with its files and a README. [opengameconsole.org/designs](https://opengameconsole.org/designs/) shows the nine for a Raspberry Pi 4 or 5 in 3D. The other two are for a Raspberry Pi Zero: [8-Bit Classic Zero](case/8bit_classic_zero/README.md) and [Arcade Wedge Zero](case/arcade_wedge_zero/README.md) |
| `gen-images/`, `console-gen-images/` | The paintings the menu's opening and its Town screen saver are made from, and concept pictures for cases |

## Licence

The console's own work in this repo is under the MIT licence: [LICENSE](LICENSE).

Other people's work it carries keeps its own licence, among it the Jersey fonts (SIL
Open Font License) and the motion library's Godot addon (MIT).
[menu/LICENCES.md](menu/LICENCES.md) lists it all, with what a console carries besides,
such as the hand tracker's models (Apache License 2.0), and a console shows the same
list under Menu, then Licences.
