# Open Game Console

A Raspberry Pi 4 behind a TV that boots straight into a game menu. It ships with no
controller: each player's phone is one, with nothing to install. This repo is the
console's own software, the SD card image that carries it, and cases to print for it.

| The opening run ends on the logo | The menu | The Arcade Wedge case |
|---|---|---|
| ![the logo](menu/docs/intro.png) | ![the menu](menu/docs/menu.png) | ![the case](case/arcade_wedge/preview/assembled.png) |

[menu/docs/opening.mp4](menu/docs/opening.mp4) is a recording of the opening run, with
sound.

## What it does

- **Boots into a menu.** A boot logo, an opening run, then the games: each on a
  cartridge in a row drawn in 3D, with favourites and a search by name. No login
  prompt and no desktop.
- **Phones are the controllers.** The TV shows a QR code. A phone that scans it gets a
  web page: a remote for the menu, and a gamepad for a game that reads a controller.
  A game can serve a page of its own instead. USB and Bluetooth controllers and a
  keyboard work too.
- **Gets its games itself.** Get Games, an entry in the menu, installs games from
  itch.io and from PortMaster, chosen on a phone. No game is in this repo or on the
  image.
- **Is set up from the sofa.** Wi-Fi, the screen's size and margin, the sound output,
  the colours, controllers and updates are screens of the menu, worked from a phone.
- **Can see hands.** With a camera, a hand tracker lets a game be played with no
  controller at all.

## Where it stands

It is early, and has run on one console: a Raspberry Pi 4 with 4 GB, called
`wizardbox` in the READMEs.

- The SD card image builds and passes its own checks. It has not been booted on a Pi
  yet.
- The first release, 0.3.0, was made from main by a GitHub action on 2 Dec 2026
  ([Updates](menu/README.md#updates)). A console looks for a newer one as it starts
  and from its Update screen: `wizardbox` took 0.3.0 from that screen, and 0.3.1 from
  the question it asked at its next start.
- Of the nine cases, the Arcade Wedge is the one that has been printed whole.

Each README says what was measured, and has a list of what has not been checked.
[ROADMAP.md](ROADMAP.md) is the plan the work has followed.

## What is here

| Folder | What it is |
|---|---|
| [menu/](menu/README.md) | The console's software: the boot logo, the opening run, the menu, the phone remote and gamepad, Wi-Fi, Bluetooth controllers, themes, screen savers, updates, and how to put it on a Pi |
| [store/](store/README.md) | Get Games: how games are found, installed, updated and removed |
| [tested-games/](tested-games/README.md) | The list of tested games, one file a game, and how to add a game or a test by pull request |
| [third-party-games/](third-party-games/README.md) | Notes on running other people's Linux, x86 and Windows games on the Pi: what ran, how well, and how to test one |
| [os-image/](os-image/README.md) | Builds the SD card image, with pi-gen in Docker |
| [motion-tracking/](motion-tracking/README.md) | A test of the camera: an app that puts a box on each hand or stretches strings between two pinches. The hand tracker it is made with is the Open Game Console Motion library, a repo of its own |
| [case/](case/README.md) | Nine printed cases, each drawn by one build123d script, with files to print and a README |
| `gen-images/`, `console-gen-images/` | The eight paintings the opening run is made from, and concept pictures for cases |

## Try it

Build the image on an Apple Silicon Mac with Docker Desktop running:

```sh
os-image/build.sh          # os-image/deploy/<date>-open-game-console.img, in about ten minutes
```

[os-image/README.md](os-image/README.md) has the two parts it needs first, and what is
on the image.

Or put the software on a Pi 4 that already runs Raspberry Pi OS:
[menu/README.md](menu/README.md#put-it-on-the-pi) has what the Pi needs and the one
script that copies it over.

## Make a game for it

[CLAUDE.md](CLAUDE.md) is what a game needs to run well on the console: taking every
control from phones, what is slow on this Pi's graphics driver, and how to check a game
on the real screen. It is written for coding agents and reads as well for people.
[Add a game](menu/README.md#add-a-game) has how a game joins the menu.

A game played with the hands is made with the Open Game Console Motion library, a repo
of its own: the hand tracker, and a Godot addon a game copies in.
[motion-tracking/](motion-tracking/README.md) is a worked example of it.

## Licence

The console's own work in this repo is under the MIT licence: [LICENSE](LICENSE).

Other people's work it carries keeps its own licence, among it the Jersey fonts (SIL
Open Font License) and the motion library's Godot addon (MIT).
[menu/LICENCES.md](menu/LICENCES.md) lists it all, with what a console carries besides,
such as the hand tracker's models (Apache License 2.0), and a console shows the same
list under Menu, then Licences.
