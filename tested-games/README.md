# Tested games

The games the console's store, Get Games, lists as tested: one file per game, and in
each the hardware it was tested on. If you have run a game on a Raspberry Pi with this
console's software, a pull request here is how it gets on the list, or how your
hardware gets added to a game already on it.

The store reads `store/index/games.json`, which `build.py` makes from these files. Never
edit `games.json` by hand.

## What a console shows from it

Each console reads its own board and memory and sets them against a game's tests. On a
phone, and on the TV, each game then carries one of four badges:

| Badge | When | Example, for a game tested on a Pi 4 with 1 GB |
|---|---|---|
| Certified | Tested on a board of this console's generation, with no more memory than it has | A Pi 4 with 1, 2, 4 or 8 GB, a Pi 400, a Compute Module 4 |
| Should run | Tested only on an earlier generation, with no more memory | A Pi 5 or Pi 500 |
| Unknown | Tested only on a newer generation, or with more memory than this console has | A Pi 3, or a Pi 4 with 512 MB |
| Not tested | Not on this list: one of the player's own itch.io games, installed anyway | |

The generations: the Pi 3 family (3 B, 3 B+, 3 A+, Zero 2 W, Compute Module 3 and 3+),
the Pi 4 family (4 B, 400, Compute Module 4), and the Pi 5 family (5, 500, Compute
Module 5). Boards of one generation share a processor and graphics.

"Memory" is what the game had to run with, not what the board has. A board can be held
to less than it has, to test as a smaller console: `total_mem=1024` (or 2048) in
`/boot/firmware/config.txt`, then a reboot; take the line out and reboot to go back.
The project's dev console, a 4 GB Pi 4, was held to 1 GB until 22 Nov 2026, so its
tests before then say 1 GB; it has used all 4 since. `free -h` on the Pi shows the
memory it runs with; report the size it rounds up to: 512 MB (0.5), 1, 2, 4, 8 or
16 GB.

## Add a test on your hardware

To a game already here, add a `[[tested_on]]` block at the end of its file:

```toml
[[tested_on]]
board = "Raspberry Pi 5"
memory = 4
os = "Raspberry Pi OS Lite 64-bit (Debian 13)"
date = 2026-12-01
result = "60 frames a second. Starts in 2 seconds. Through Box64 0.4.4."
note = "Played with a phone as its gamepad, and with a keyboard."
by = "your-github-name"
```

| Field | |
|---|---|
| `board` | One of: Raspberry Pi 3 Model B, Raspberry Pi 3 Model B+, Raspberry Pi 3 Model A+, Raspberry Pi Zero 2 W, Compute Module 3, Compute Module 3+, Raspberry Pi 4 Model B, Raspberry Pi 400, Compute Module 4, Raspberry Pi 5, Raspberry Pi 500, Compute Module 5. `tr -d '\0' < /proc/device-tree/model` on the Pi names it |
| `memory` | The GB the game ran with (above): 0.5, 1, 2, 4, 8 or 16 |
| `os` | The system, as `cat /etc/os-release` names it |
| `date` | The day of the test, unquoted |
| `result` | What was seen, in a line or two: frames a second, how long it takes to start, the build and route. A console shows this to players |
| `note` | Optional: anything else a player or the next tester should know |
| `by` | Optional: who tested it |

What counts as tested is in
[../third-party-games/README.md](../third-party-games/README.md#test-it-on-the-pi): it
started from the console's menu, a level was played to the end, it ran at a speed you
would play at, and it closed back to the menu. Say what you saw, slow parts included.

## Add a game

Copy a file here and change everything in it. Its name is the game's id: lower-case
letters, digits and dashes (`spelunky-classic-hd.toml`). The fields:

| Field | |
|---|---|
| `title`, `author`, `description` | As a player should see them. The description at most 400 letters |
| `page`, `cover` | The game's itch.io page, and its cover picture (https addresses) |
| `free` | `true` if it costs nothing on itch.io (no price, or pay what you want from nothing), else `false`. Players narrow the certified games to free or paid by it. `<the game's page>/data.json` has its price |
| `controls` | One line: which button of the phone's gamepad does what, and the keys |
| `input` | How it is played: `"keyboard"`, `"pad"`, `"phones"` or `"hands"` ([../menu/README.md](../menu/README.md#add-a-game)) |
| `saves` | Where it keeps its saves, for a factory reset to clear |
| `[itch]` `game` | The game's number on itch.io (`butler` or the page's source shows it) |
| `[itch]` `file` | The name of the file you tested, exactly as itch.io lists it |
| `[itch]` `size` | Optional: its size in bytes, so a console can refuse it before downloading when the card is too full |
| `[run]` `program` | The program to start, inside the download's folder |
| `[run]` `with` | Optional: a runtime wrapped round it, such as `box64-0.4.4` for an x86 build |
| `[run]` `needs` | Runtimes it needs (`x11` for a game that draws through X11) |
| `[run.env]` | Optional: what to set. `{game}` is the program's folder, `{runtime:NAME}` a runtime's |
| `[run.keys]` | For a game that reads only a keyboard: the key each of the phone gamepad's buttons presses (`a`, `b`, `x`, `y`, `start`, `select`, `dup`, `ddown`, `dleft`, `dright`) |
| `[[run.seed]]` | Optional: a settings file written before its first run, where its own first settings do not suit a TV |
| `[[tested_on]]` | At least one, as above |

**A port from PortMaster** (Get Games' PortMaster source) has a `[portmaster]` table in
place of `[itch]`, and no `free` (every port is free to download).
`sonic-robo-blast-2.toml` is the example to copy.

| Field | |
|---|---|
| `[portmaster]` `port` | The port's name in PortMaster's list: its zip's name, without `.zip` |
| `[portmaster]` `url`, `md5`, `size` | The download you tested, as PortMaster's list (`ports.json` in its latest release) gave them: its address in PortMaster's releases on GitHub, its MD5 and its size |
| `[run]` `program` | The program to start, inside the ports folder (`SRB2/lsdlsrb2`): run it yourself, not the port's launch script |
| `[run]` `dir` | Optional: the folder to start in, inside the ports folder (default: the program's) |
| `[run]` `args` | Optional: the words the program is started with |
| `[run.env]` | Optional: what to set. `{dir}` is the folder it starts in, `{home}` the home folder |

A tested port is listed as its tests, not as itself: two files may name one port, for
two games in it (Freedoom: Phase 1 and Phase 2 both start PortMaster's Doom Engines).

**A game played with the camera** (Get Games' Motion Tracking source), made with
[Open Game Console Motion](https://github.com/normand1/open-game-console-motion), has a
`[motion]` table in place of `[itch]`, and no `[run]`, `free` or `saves`. Its `input`
has `"hands"` in it. `punch-quarry.toml` is the example to copy.

| Field | |
|---|---|
| `[motion]` `url` | The game's zip, in a release of its repo on GitHub: `https://github.com/OWNER/REPO/releases/download/TAG/FILE.zip` |
| `[motion]` `sha256`, `size` | That file's SHA-256 (`shasum -a 256 FILE.zip`) and its size in bytes. A console refuses a download that is not this file |
| `[motion]` `tracker` | The oldest hand tracker the game runs with, as `console-motion --version` names it: `"0.3.0"` |
| `page`, `cover` | The game's repo, and a cover picture in it. Give the cover's address at a commit, not a branch (`https://raw.githubusercontent.com/OWNER/REPO/COMMIT/cover.png`), so it does not change under a console |

The zip is the game's folder, as the menu takes one
([../menu/README.md](../menu/README.md#add-a-game)): `game.json` with its `command` at
the top, or inside the one folder the zip holds, and everything the command names
beside it. A console unpacks it as `~/games/motion-<id>` and starts it as it is, so
test the zip itself: unpack it into `~/games` on your console and start it from the
menu. From a game kept as the motion library's games are, with the folder in `pi/`:

```sh
git archive --format=tar --prefix=punch-quarry/ HEAD:pi | tar -x     # what is committed, and no more
cp LICENSE punch-quarry/
zip -r -X punch-quarry-0.1.0.zip punch-quarry
shasum -a 256 punch-quarry-0.1.0.zip && stat -f %z punch-quarry-0.1.0.zip   # stat -c %s on Linux
```

Attach the zip to a release, and write its address, SHA-256 and size here. A new
build is a new file in a new release: change the three fields, and consoles that have
the game offer the update. Leave the old release where it is, for consoles that have
not fetched the new list yet.

Then build, and commit both the file and `store/index/games.json`:

```sh
python3 tested-games/build.py
python3 store/dev/test_store.py   # includes a check that games.json is built from these files
```

`build.py` checks every file as a console checks the list it is sent, and stops on a
mistake a console would quietly pass over, such as a misspelt field.

## Getting it to consoles

A console takes the list from the store it shipped with, and from the address in
`store/pi/index-url` once the list is published there: `store/publish-index.sh` signs
`store/index/games.json` with the project's release key, and a console refuses a list
that is not signed with it ([../store/README.md](../store/README.md)). So a pull request
here reaches consoles when a maintainer merges it and publishes.
