# Roadmap

What the console still needs before someone with only the box and a phone can set it
up and use it. Written on 2026-11-21, after the Wi-Fi screen, by reading the docs here
and comparing with RetroPie. Nothing in it was built then. Much of it has been since,
as numbered tasks (the TASK numbers in the READMEs), which are kept outside this repo:
each README says what is built and what has been checked.

The settings RetroPie has are mostly not what is missing. The console cannot yet be set
up or fully used from a phone alone, and that comes first.

## Against RetroPie

| Area | RetroPie | This console | Gap |
|---|---|---|---|
| Boot to a menu | Splash screen, EmulationStation | Boot logo, opening run, menu | None |
| Wi-Fi | Menu, or a file on the SD card | Menu, worked from a phone | First setup needs a cable or keyboard |
| Controllers | Mapping pass on first start, Bluetooth pairing menu | USB pads through the kernel, phone remote | No Bluetooth, no mapping for unknown pads |
| Leaving a game | Hotkey on the pad | Home, Start+Select, or Esc held | Nothing for a phone, unless the game has its own page |
| Getting games | Copy ROMs by USB, Samba or SFTP | Get Games (itch.io) | Never run with a real account; no updates |
| Updates | RetroPie-Setup updates itself, packages and the OS | `deploy.sh` from the Mac | No update path at all |
| Sound | Output and mixer menu | Intro only, never heard by ear | No output choice, menu silent |
| Screen | Through `raspi-config` | Forced to 1080p | No safe-area setting for TVs that crop |
| Library | Favourites, last played, collections, kid mode | One row in title order | Fine at five games, not at thirty |
| System info | Show IP, `raspi-config` | Address on the menu | No version, storage or power warning |
| Image | Ready-made SD image | Stock Pi OS with first-boot settings | The console software is not known to be on it |

## What wizardbox already has

Read on the dev Pi on 2026-11-21, without changing it. These decide how much each step
below has to add to the image.

| | |
|---|---|
| Bluetooth | `bluez` and `bluez-firmware` installed, the service running |
| Hotspot | `wlan0` reports access-point mode, and `dnsmasq-base` is installed |
| TV remote | `/dev/cec0` and `/dev/cec1` exist, and `cec-ctl` is there (`v4l-utils`) |
| Sound | Three ALSA cards: two HDMI ports and the headphone jack. No PipeWire or PulseAudio |
| USB sticks | `udisks2` installed |
| Updates | `unattended-upgrades` not installed |
| Disk | Root is plain read-write ext4, no overlay. 7.6 GB used of a 29 GB card, 1.5 GB of it `~/games` |
| Clock | Synchronised, but the time zone is still Europe/London, the image's default |
| Access | SSH by key only. `pi` has `sudo` without a password |

## 0. Check what exists on real hardware

Half a day, and only a person at the TV can do it. Anything that fails here re-orders
the rest.

- Scan the guide's code with a real phone.
- Plug in a real USB controller.
- Listen to the intro on the TV.
- Run "Shut down".
- Install one game through Get Games with a real itch.io account
  ([store/README.md](store/README.md#what-has-and-has-not-been-checked)).
- Open the Wi-Fi screen on a new card that has no country set.

## 1. Make a phone enough

The console ships with no controller, so everything must be in reach of a phone.

### A phone pad for games with no page of their own

Today a phone on the remote is told "This remote comes back when the game ends" (read
from `menu/pi/launcher/remote/index.html`, not tried on the TV). A phone-only player who
starts Spelunky has no way out of it, and no way to play it.

- `menu/pi/session.py` serves a gamepad page on port 8080 while such a game runs. The
  page's presses become a virtual pad through `/dev/uinput`, as `menu/pi/dev/press.py`
  already makes one. `press.py` needs `sudo` for that, so `setup-pi.sh` gives the
  console's user the device.
- The page has a Home button that ends the game, so a phone can leave any game.
- `game.json` gains a field saying whether the game serves its own page. A game that
  does (Wizard Siege, Get Games) keeps the port for itself.
- Spelunky ignored a virtual pad at its default settings
  ([third-party-games/README.md](third-party-games/README.md#not-yet-known)), so the
  store's index needs a per-game map from the pad's buttons to keys.
- When the game ends the page looks at `/` for the menu's remote, as Get Games' page
  does.
- Measure the delay from a press to the game over Wi-Fi and over the cable.

This also makes the store's two games playable from a phone, which
[store/README.md](store/README.md#not-done) calls the larger piece of work.

### A setup hotspot

A console with no cable and no keyboard cannot be reached by a phone
([menu/README.md](menu/README.md#known-limits)).

- With no network at start, the console raises a Wi-Fi network of its own
  (`nmcli device wifi hotspot`). The guide's first page shows a code that joins it, then
  the console's address.
- The phone picks the home network and types its password on the Wi-Fi screen that
  exists. The console drops the hotspot and joins. If that fails the hotspot comes back.
- The Pi has one radio. It should scan before raising the hotspot and show that list,
  since scanning while the hotspot is up may drop the phone.
- Open point: the radio stays off until a country is set, and the country is asked
  through the phone that cannot connect yet. Either the image carries a country, or the
  hotspot comes up on a channel allowed everywhere and the real country is set from the
  phone once it is in.

### Wizard Siege's page hands phones back

Its page stays on "lost touch" after the game closes. It should look at `/` and load
the remote, as [CLAUDE.md](CLAUDE.md) asks of every game. Small.

## 2. Make it shippable

### Build the image

`os-image/open-game-console-lite.img` is stock Raspberry Pi OS Lite with first-boot
settings. Whether anything of the console is on it is unchecked.

- One script that produces the SD image with Godot, the menu, the store, butler, the
  runtimes and the games.
- It must carry no dev SSH key and no `~/.config/console/guide-seen`.
- Docker is on this Mac, so `pi-gen` can run here. Not tried.
- Box64 0.4.4 took 80 minutes and two tries to build on the Pi. The image needs it as a
  ready-made package, not built each time.

### Updates

There is no way to update a console except `deploy.sh` from this Mac.

- An "Update" row in the system menu (`MENU_ROWS` in `menu/pi/launcher/launcher.gd`).
- A release is one signed file holding the menu, the store and the index. It is
  unpacked beside the old one and swapped in by rename.
- The old one is kept, and comes back if the menu fails to start.
- What `setup-pi.sh` does as root needs a root helper, as the Wi-Fi country has.
- OS security updates through `unattended-upgrades`, which is not installed.

### Pulling the plug

The Pi 4 has no power button, so people will pull the plug, and root is plain
read-write ext4.

- Test first: cut the power 50 times in the menu and in the middle of an install, and
  see what breaks.
- Write the console's own state atomically (a temporary file, then rename).
- Go to a read-only root only if the test corrupts the card. It complicates updates and
  saved Wi-Fi networks.

### Reset, licences and a PIN

- **Factory reset.** Clears saves, Wi-Fi networks, the itch.io sign-in and
  `guide-seen`. Needed for returns and resale.
- **Licences screen.** Godot, Box64, butler, the fonts and Linux each carry notice
  terms. Check these before selling.
- **A PIN shown on the TV** for Wi-Fi, power and store actions. Any phone on the
  network can do all three today.
- **SSH off** in the shipped image, with a way to turn it on.

## 3. The settings people expect

Each follows the Wi-Fi screen's pattern: a helper script run as its own process, and a
screen in the launcher that draws its state.

- **Bluetooth controllers.** A pairing screen over `bluetoothctl`. DualSense, Switch Pro
  and 8BitDo pads use the kernel's own drivers. Xbox pads over Bluetooth need `xpadneo`
  ([Which controllers work](menu/README.md#which-controllers-work)), so leave them out
  at first. The Pi 4's Bluetooth shares its radio with 2.4 GHz Wi-Fi, which is already
  poor behind the TV.
- **Button mapping.** For a pad Godot does not know, a "press the button shown" pass
  writes an SDL layout, and `session.py` exports it to the menu and every game as
  `SDL_GAMECONTROLLERCONFIG`.
- **Sound.** Choose the output from the three cards. Give the menu its sounds: it runs
  silent after the intro (`--audio-driver Dummy`).
- **Screen.** 720p or 1080p, and a safe-area margin for TVs that crop the picture.
- **About.** Version, address, free space, temperature, and the under-voltage flag
  (`vcgencmd get_throttled`).
- **Time zone.** Set it from the phone's browser on first connect. The Wi-Fi screen's
  fallback guess at the country reads the time zone, and would say Britain today.
- **TV remote over HDMI-CEC.** The devices and `cec-ctl` are already there. An hour's
  trial would show whether a TV's own remote can work the menu. It varies by TV.

The system menu becomes a settings list at this point. "Exit to terminal" should show
only with a keyboard plugged in.

## 4. Library and store growth

- **Menu.** Recently played first, a grid past ten games, a badge for what each game
  needs (phone, pad, keyboard, camera), and removing a game.
- **Store.** Updates, a free-space check before an install, itch.io's sign-in made for
  consoles, a hosted index, and more games
  ([store/README.md](store/README.md#not-done)).
- **Games from a USB stick**, for other developers: a folder with a `game.json` is
  offered for install.
- **Idle.** Dim the screen after some minutes, and put the TV on standby over CEC.

## Left out on purpose

Emulators and ROM transfer, the scraper, themes, shaders, save states, netplay, the
config editor and the file manager. They serve ROM collections. This console's library
comes from a tested index that already carries covers and descriptions.

One exception to look at later: an emulator as a store runtime, for itch.io games that
are a ROM with an emulator around it
([third-party-games/README.md](third-party-games/README.md#judge-a-game-from-its-page)).

## Still to decide

- **Where releases and the store's index are hosted.** The repo has no remote yet, and
  updates need an address.
- **Whether the hotspot or the phone pad comes first.** The phone pad is the suggestion:
  it also makes the store's two games playable from a phone.
