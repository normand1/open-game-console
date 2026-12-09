# Send games from a computer

A console takes games from any computer on its network: a ROM, one of GOG's installers,
or a game made for the console. Nobody signs in to anything. The file leaves your
computer, the console works out what it is, and it joins the menu.

The console serves the page for this itself, at port 4263, so any browser on any
computer can send: open the address the console's menu shows (Menu, then Send from a
computer). This folder holds what makes that a program of its own on two desktops:

| | |
|---|---|
| macOS | `mac/`: a small app round the console's page. It finds the console by itself, and games can be dropped on its Dock icon |
| Omarchy | `omarchy/install.sh`: puts the console's page in the app launcher as one of Omarchy's own web apps, and a command in the terminal |
| Any computer with Python | the console's own `send.py`, for a terminal or a script |

The first time a computer sends, the console shows a six-digit code on its TV and the
computer asks for it. That is once for each computer: only someone in the room can add
one. After that, drop games.

[store/README.md](../store/README.md#from-a-computer) has the console's side: what it
takes and what it does with each, the calls a computer makes, and what has and has not
been checked.

## What a console takes

- **ROMs**: NES, Super Nintendo, Game Boy, Game Boy Color, Game Boy Advance, Genesis,
  Master System and Game Gear, as files or in a zip. A picture with the same name
  beside a ROM becomes its cover. The console fetches RetroArch the first time one
  arrives (about 230 MB, with its progress on the page and the TV).
- **GOG's installers**, as downloaded from your GOG library in a browser: the `.exe`
  with its `.bin` files for a DOS or ScummVM game, or the `.sh` of a Linux build. The
  console must have GOG's programs, which it fetches the first time. A Windows-only
  game is refused, with words.
- **A game made for the console**: its folder, or a zip of it, with its `game.json`.

A game's own program can do anything on the console. Send only games you trust.

## macOS

```sh
sh desktop/mac/build.sh --install
```

That builds `Open Game Console.app` from `mac/main.swift` and copies it to
`/Applications`. It needs Apple's command line tools (`xcode-select --install`) and
nothing else. Without `--install` the app is left in `mac/build/`.

- Open it. It looks for a console at the address it found last time, at
  `open-game-console.local`, and for any console that announces itself on the network.
  If macOS asks whether it may find devices on the local network, allow it.
- If it finds none, type the address from the console's menu.
- Type the TV's code, once.
- Drop games on its window, or on its icon in the Dock. File, then Send Games (⌘O)
  chooses them from a panel.

The app is built and signed for the Mac it was built on. Copied to another Mac, macOS
treats it as a download from an unknown developer: build it there instead.

It can be started from a terminal with `--console HOST[:PORT]` to go straight to one
address. The top of `main.swift` has the other options, which are for trying it out.

## Omarchy

With the console on:

```sh
sh desktop/omarchy/install.sh                # a console named open-game-console
sh desktop/omarchy/install.sh 192.168.1.20   # or the address its menu shows
```

Or without a copy of this repository:

```sh
curl -fsSL https://raw.githubusercontent.com/normand1/open-game-console/main/desktop/omarchy/install.sh | sh -s -- 192.168.1.20
```

It installs two things, both in `~/.local`, neither with `sudo`:

- **Open Game Console** in the app launcher, through `omarchy-webapp-install`: the
  console's page in a window of its own. Type the TV's code once, then drop games on
  the window from the file manager.
- **`console-send`** in `~/.local/bin`: the console's own `send.py`, fetched from the
  console so the two are of one version.

`sh desktop/omarchy/install.sh --remove` takes both away. On a Linux desktop without
Omarchy the same script writes a desktop entry for whichever Chromium-family browser
is installed.

## From a terminal

Every console serves its sender at `/send.py`. It needs Python 3.8 or later and
nothing else:

```sh
curl -o console-send http://open-game-console.local:4263/send.py
python3 console-send "Racer (Europe).sfc" ~/Downloads/setup_a_game_1.0.exe ~/Downloads/setup_a_game_1.0-1.bin
python3 console-send --console 192.168.1.20 a-folder-of-roms/
python3 console-send --list
python3 console-send --forget
```

The first time it asks for the TV's code. It keeps the console's word for this computer
in `~/.config/open-game-console/send.json`, readable by you alone, and remembers which
console it used last. It prints what the console is doing with each game, and ends
with 0 when everything sent is in the menu.

## Playing a Mac's games on the TV

`mac/stream/` is another app, **Console Stream**: a window on
[Spawn](https://www.spawn.co/)'s site whose picture and sound a console plays on its
TV, with the console's players' keys, mice and gamepads sent back. It is the Mac's
half of the console's Spawn tape. Its [README](mac/stream/README.md) has how it is
built and opened, how it works, and what was seen: the Mac's page on a Pi 5's TV at 60
frames a second, started from the console's menu, with nobody yet there to play.

## What has and has not been checked

On a Mac, on 2026-12-05, against the console's receiver running on the same Mac
(`store/dev/try_portal.py`):

- **The Mac app** found the receiver at an address it was given, paired through the
  page, sent a ROM named on its command line (which goes the way a drop on the Dock
  icon does), and showed the console's progress on the page. With no console at the address it said so and asked
  for another.
- **The Omarchy script** ran with a stand-in for `omarchy-webapp-install`, which was
  asked for the three things Omarchy's own script takes (name, address, icon address),
  and without it, where it wrote a desktop entry. The command it installed paired and
  sent a ROM. Its arguments were read from Omarchy's source (4.6.0, and the 1.11, 2
  and 3 versions before it).
- **`send.py`** is run by the console's tests (`store/dev/test_portal.py`).

Against a console, the same day: a Raspberry Pi 5 on the same Wi-Fi as the Mac
([store/README.md](../store/README.md#what-was-checked-and-where) has what the
console did with what it was sent):

- **`send.py`** paired by the code on the TV, sent a ROM, and printed each step of the
  two minutes the console took to fetch RetroArch. Run again with two more, it asked
  for no code.
- **The page** in Chromium paired as a second computer and sent a ROM, opened by the
  console's address. By its name, `http://open-game-console.local:4263`, it opened in
  WebKit and for `curl`. In the Chromium the tests drive it never loaded by name,
  before and after the receiver was made to answer on IPv6 too, so that browser's own
  looking-up of the name is the likely cause.
- **The Mac app**, given the console's address, opened its page. Left to look by
  itself it found nothing: macOS had not been told whether this app may look for
  devices on the network, and until it is, Bonjour and `.local` names give the app no
  answer, while an address still does. The waiting screen now says where that is
  allowed (System Settings, Privacy & Security, Local Network).

Not checked:

- The Mac app finding a console by itself, once macOS allows it to look, and a real
  drag onto its window or its Dock icon.
- A real Chrome, Firefox or Safari against a console.
- The Omarchy script on Omarchy, or on any Linux.
