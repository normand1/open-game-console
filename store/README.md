# Get Games: the console's store

An entry in the console's menu that gets games from several places, each kept apart.
It opens on a choice of where to get games from:

- **itch.io**: the games tried on this console, and the player's own, downloaded under
  their own account. Most of this README is about it.
- **PortMaster**: the games PortMaster has ported to small ARM Linux computers, ready
  to run, downloaded from PortMaster's releases ("PortMaster", below).

A player picks a source and then a game on their phone (or the TV's keys), it
downloads, and it joins the menu. No game from any source is on the console's image:
each comes down when a player asks for it. More sources can be added ("Sources",
below).

| On the TV | On the phone | Downloading | Signing in |
|---|---|---|---|
| ![the TV](docs/tv.png) | ![the phone](docs/phone.png) | ![downloading](docs/phone-downloading.png) | ![signing in](docs/phone-sign-in.png) |

The TV is a capture from the Pi's own video output. The phone's pages are from WebKit
on a Mac at an iPhone's size, with the stand-in for itch.io described under
"Work on it".

It signs in to itch.io, installs a game, updates a tested one when the list moves to a
newer file, and removes it. Both screens have a sidebar of sections, as a console's
store does: **Certified** (the tested games, narrowed to free or paid if the player
likes), and, signed in, **Purchased** and one section for each of the player's itch.io
collections ("Sections", below). Each game carries a badge: Certified, Should run,
Unknown or Not tested ("Badges", below). Any of the player's own games with a Linux
build can be installed too, marked Not tested ("Installing a game nobody has tested",
below). It refuses an install that would leave the card with less than 1 GB free. It
has no search yet (see "Not done").

## What has and has not been checked

Checked on the Pi's own TV, started from the menu, on 2026-11-20:

- It starts from the menu and answers phones 3.0 s after OK.
- A phone on the menu's remote is handed its page 1.5 s after OK, and is back on the
  remote 4.6 s after "Back to the menu" (WebKit on a Mac as the phone).
- The real butler starts, takes its install folder, and reports nobody signed in.
- The TV screen's keys work: choose, install (refused, with the reason), back.
- It closes cleanly: nothing of it is left running, and the menu comes back.
- It costs 191 MB for the screen, 26 MB for the store and 24 MB for butler, with
  507 MB still available and 105 driver buffers.

Signing in with a real account, checked on 2026-11-22: the owner pasted an API key
from their itch.io settings on their phone, itch.io accepted it ("signed in" in the
log, confirmed, not offline), and the store reopened signed in from butler's saved
sign-in. Nothing was installed yet.

**Not checked: installing with an itch.io account.** No game has been downloaded from
itch.io by this store yet. Installing, updating and removing are tested against a
stand-in for butler, written from butler's own definitions and from what the real one
answered without an account. The first real install is the test of these, in
particular:

- whether itch.io's file for Spelunky is still named as the index says (the tested
  copy came from the author's GitHub release);
- how butler unpacks Sonic's `.tar.xz`;
- how much room an install really takes: the check asks for three times the file's
  size ("Room on the card", below), a guess;
- whether butler gives a second install of a game a folder of its own, as an update
  needs ("Updates", below);
- sign-in by code, which also needs the console registered (next section).

Checked off-screen on the Pi (`dev/offscreen.sh`) with the stand-in, on 2026-11-21:
both screens show the room left, a game installed from an older list shows "Update
ready" on the TV, an update runs to the end, and an update the card has no room for is
refused with the reason on the TV. The phone's page was walked through an update and a
refusal in WebKit and Chrome on the Mac.

If an install fails, `~/store/logs/store.log` on the Pi has the reason.

## Use it

1. Choose **Get Games** in the menu. A phone on the remote moves to the store's page
   by itself; another phone scans the code on the TV.
2. Choose **itch.io** or **PortMaster**. The TV follows the phone (and the phone starts
   where the TV is).
3. Tap **Install** on a game, and, at itch.io, sign in when asked.
4. Tap **Back to the menu**. The game is there.

A game whose tested file has moved on shows **Update**: tap it. Its saves stay. Both
screens show the room left on the card at the top.

Installed games need what their card says. Both games so far read only a keyboard,
and a phone plays them all the same: while one runs, the console gives each phone its
gamepad, and its buttons press the keys the index names (`run.keys`), as a
controller's do. Their cards say
which button does what. Neither has yet been played that way (see "Not done").

A keyboard or gamepad works the TV screen too: up and down choose, Enter (or A) opens
a source, or installs, updates, stops or removes, Esc (or B) goes back: from a source
to the choice of sources, and from there to the menu. Where Enter updates, Delete (or
X) removes. Signing in needs a phone.

## Sources

Each source is one object in `backend/` with the same few calls, and `backend/hub.py`
lists them, keeps the one the TV shows, and holds what belongs to Get Games as a whole
(the TV's pairing code, going back to the menu). Its docstring has the calls:
`snapshot()`, `shelf(section)`, `choose_section`, `install`, `update`, `cancel`,
`remove`, `cover_file` and `summary()`. Both screens draw any source from its state
and its shelves, with sections, rows of games, badges and one action each, so a new
source needs no new screen: add its object to the list `backend/main.py` makes. What
only itch.io has, signing in and buying, shows only where the state says the source
signs in (`signsIn`).

Every call to the web server names its source (`source` in its address or body); one
that names none is itch.io's, as before there were others. One job writes to the card
at a time, whichever source it is for: the sources share one lock.

## PortMaster

[PortMaster](https://portmaster.games) ports games to ARM Linux handhelds, and hosts
many of them ready to run, with their makers' leave. `backend/portmaster.py` is the
source.

- **What it lists.** PortMaster's list of ports (`ports.json` from its latest release
  on GitHub), fetched each time the source opens and kept in
  `~/store/portmaster/ports.json` for when it cannot be. Listed are the ports that run
  here as they come: ready to run (the game is in the download), built for ARM64, with
  no runtime of PortMaster's and no analog sticks needed, and not experimental. On
  2026-11-23 that was 494 of its 1,515. Sections: Tested here, Installed, All games,
  and one for each of PortMaster's genres. Covers are fetched from PortMaster's
  repository the first time a screen shows them.
- **Tested here.** A port tried on the console is in `tested-games/` with a
  `[portmaster]` table: the port, pinned to the download that was tested (its URL in
  PortMaster's releases, MD5 and size), and how it starts (a program, the folder to
  start in, its words, settings and keys). It is listed as its tests, Certified on a
  console like the one it ran on, and not as itself: Doom Engines is listed as
  Freedoom: Phase 1 (Crispy Doom) and Freedoom: Phase 2 (GZDoom), which share one copy
  of the port. Four so far, all tested on wizardbox on 2026-11-23
  ([third-party-games](../third-party-games/README.md#three-ready-to-run-ports-tried-2026-11-23)).
- **Installing.** The download is checked against its size and MD5, and unpacked into
  `~/store/portmaster/ports/` as PortMaster lays ports out: each port's launch script
  beside its folder. Only the port's own items are taken, nothing outside them, and
  programs and scripts are made runnable (the zips seldom say: handhelds keep ports
  on FAT cards). The room check is the same as itch.io's.
- **Starting an untested port.** Through its own launch script. Every script reads
  PortMaster's control folder (`control.txt`, its helpers, gptokeyb), so the console
  has a stand-in for it, `pi/portmaster/`, copied to `~/.local/share/PortMaster` each
  time the source opens (never over a real PortMaster's). It says where ports are,
  that nothing runs as root, the screen's size, and gives `bind_directories`, the
  `pm_*` helpers and a gptokeyb that does nothing. gptokeyb turns a handheld's buttons
  into keys; the store reads the map the script hands it (a `.gptk` file, or
  gptokeyb2's `.ini`) and puts it in the menu entry as `keys`, so a phone's buttons
  press the same keys. A map that leaves the D-pad or A to the pad is not used: the
  game is then played as a pad.
- **Refused at install, saying why.** A script that needs what the stand-in lacks
  (PortMaster's runtimes, its unpacking and patching tools, Weston, RetroArch, a disk
  image to mount), and a port whose programs need libraries this console does not
  have (`ldd` on each program its script names, with the port's own libraries first):
  some ports use libraries the handhelds' Ubuntu-based systems have and Debian 13 has
  under other names (`libjpeg.so.8`, `libFLAC.so.8`). The download is taken off
  again.
- **Removing** takes the menu entry, and the port's files once no other entry uses
  them.
- **Not done:** updates (a port PortMaster has replaced keeps its version: remove it
  and install it again), and PortMaster's runtimes (Godot, Mono, Java and others, 16
  ports).

Tried on wizardbox's TV on 2026-11-23, installed through the store and started from
the menu: the four tested ports, and six untested ones. Abuse and Bar Hop (GameMaker)
ran. 8-BIT BUCCANEER's GameMaker loader stopped at once with "Illegal instruction"
(built, it seems, for the newer ARM cores of some handhelds: nothing the store can
see). A7Xpg and Snowman Stack lacked `libFLAC.so.8` and `libjpeg.so.8`, and 2048 runs
inside RetroArch: the store now refuses those three at install. In the console's
survey of the 490 launch scripts, 69 need something the stand-in lacks.

**Nothing of PortMaster is on the image**, its list included: `os-image/check.sh`
fails an image with `~/store/portmaster`, a `portmaster-` menu entry, or
`~/.local/share/PortMaster`. The stand-in ships in Get Games' code, and holds no game.

## Signing in

The console never sees a password. butler, itch.io's own installer, does the signing
in and keeps what it gets in its own database, `~/store/butler.db`.

There are two ways, and `~/store/config.json` picks one:

| | When | The player |
|---|---|---|
| **A code from itch.io** | `{"oauth_client_id": "..."}` is set | opens itch.io from the page, allows the console, and brings back the code itch.io shows |
| **An API key** | no client ID | makes a key in their itch.io settings and pastes it |

The key is for whoever is setting a console up. itch.io asks launchers for the public
to use the code. To switch a console to it:

1. Register an application at <https://itch.io/user/settings/oauth-apps>, with the
   redirect address `urn:ietf:wg:oauth:2.0:oob`. That address makes itch.io show the
   code on its own page. The console has no address itch.io could send a phone back to.
2. Put the client ID it gives you in `~/store/config.json` on the Pi.

The client ID is not a secret. The code is useless without a second value that never
leaves the console (PKCE), so it is safe on the plain `http` page. An API key is not:
it crosses the home network unencrypted on its way to the console.

itch.io also has a sign-in made for a console: a code on the TV that the player
approves on their phone, with nothing to type. butler supports it
(`Profile.LoginWithDevice`), and itch.io gives it only to applications its support has
approved. It is the one to ask for before selling.

## The index of tested games

The list is written in [`../tested-games/`](../tested-games/README.md), one TOML file a
game, for anyone to add a game or a test on their hardware by pull request; its
README is the guide. `tested-games/build.py` checks every file and builds
[`index/games.json`](index/games.json), which is what consoles read. itch.io cannot
supply it: it knows a file is for Linux, and not whether it runs on this console. An
entry names the one file that was tried, how to start it, and the hardware it was
tried on. As `build.py` writes it:

```json
{
  "id": "sonic-time-twisted",
  "title": "Sonic Time Twisted",
  "author": "Overboundn",
  "page": "https://overboundn.itch.io/sonic-time-twisted",
  "cover": "https://img.itch.zone/...png",
  "description": "Two lines for the card.",
  "controls": "Phone: A, B or X jump, Select pause. Keys: arrows, A, S or D, Enter, Esc",
  "input": ["keyboard"],
  "tested": "59 frames a second of 60, in real time.",
  "tested_on": [{"board": "Raspberry Pi 4 Model B", "memory": 1, "os": "Raspberry Pi OS Lite 64-bit (Debian 13)",
                 "date": "2026-11-20", "result": "59 frames a second of 60, in real time.", "note": "..."}],
  "itch": {"game": 39877, "file": "SonicTimeTwisted-1.1.2-Ubuntu.tar.xz", "size": 88429680},
  "run": {
    "program": "SonicTimeTwisted",
    "with": "box64-0.4.4",
    "needs": ["x11"],
    "env": {"BOX64_LD_LIBRARY_PATH": "{game}/lib:{runtime:box64-0.4.4}/x86lib"},
    "keys": {"dup": "up", "ddown": "down", "dleft": "left", "dright": "right", "a": "a", "b": "s", "x": "d", "start": "enter", "select": "esc"},
    "seed": [{"file": "~/.config/SonicTimeTwisted/settings.ini", "text": "..."}]
  }
}
```

| Field | |
|---|---|
| `id` | Lower-case letters, digits and dashes. The menu entry is `~/games/itch-<id>`. |
| `title`, `author`, `description`, `controls`, `tested`, `page`, `cover` | What the card shows. `controls` becomes the menu's line under the description. `cover` is an `https` PNG or JPEG. |
| `input` | How the game is played: a list of any of `phones`, `pad`, `keyboard` and `hands`. It goes into the menu entry's `game.json` as it is ([Add a game](../menu/README.md#add-a-game) has what each means). Anything else and the entry is left out. Optional: left out, the entry gets an empty list. |
| `itch.game` | The game's number: `"id"` in `<the game's page>/data.json`. |
| `itch.file` | The name of the file that was tested. A game whose file is no longer on itch.io under that name is refused, with "changed since it was tested". Change it to a newer file's name, and consoles that have the game offer the update. |
| `itch.size`, `itch.upload` | Optional. The file's size in bytes and itch.io's number for it. Give them once known: they pin the entry to that exact file, and the size lets a full card refuse before itch.io is asked. The store's log prints both at each install, with the size unpacked. |
| `portmaster.port`, `.url`, `.md5`, `.size` | In place of `itch`, for a port from PortMaster: its name in PortMaster's list (its zip's, without `.zip`), and the download that was tested, from PortMaster's releases on GitHub, with its MD5 and size as the list gave them. The store installs that download, from the list's current address while PortMaster still has it, else from the release it came in. |
| `run.program` | The program to start, inside the installed folder (for a port, inside the ports folder: `SRB2/lsdlsrb2`). |
| `run.dir`, `run.args` | A port's only: the folder to start in (default: the program's), and the words it is started with. In them and in `run.env`, `{dir}` is that folder and `{home}` the home folder. |
| `run.with` | A runtime that wraps the program (Box64). Leave out for an ARM64 program. |
| `run.needs` | Runtimes the game needs without being wrapped by them. |
| `run.env` | Environment for the game. `{game}` is the program's folder, `{runtime:NAME}` a runtime's. |
| `run.seed` | Settings files to write before the first run, under `~/.config/` or `~/.local/share/`. Never written over. |
| `run.keys` | For a game that reads only a keyboard: which key each button of a phone's gamepad presses. Buttons are the gamepad page's: `a b x y lb rb select start dup ddown dleft dright` (Home is the console's). Keys are the console's virtual keyboard's: `a` to `z`, `0` to `9`, `esc backspace tab enter ctrl shift alt space up down left right`. Any other name and the entry is left out. It goes into the menu entry's `game.json` as `keys`, with `pad` added to its `input`. Optional. Say in `controls` what each button does, starting "Phone:": that line is the card's, the TV's and the menu's. |
| `saves` | Optional. Folders under `~/` where the game keeps its saves and settings. The store does not use it: the console's Factory reset deletes them, with the folders `run.seed` writes into. |
| `tested_on` | The hardware it was tested on, one or more: `board` (a name from the list in `backend/catalogue.py`, `BOARDS`), `memory` (the GB it ran with: 0.5, 1, 2, 4, 8 or 16), `os`, `date`, `result` (what was seen, shown to players), and optionally `note` and `by`. `tested` is the first one's `result`, for a store from before `tested_on`. |

To add a game: test it as [third-party-games/README.md](../third-party-games/README.md)
describes, then follow [tested-games/README.md](../tested-games/README.md).

An entry becomes a shell script on the console, so `backend/catalogue.py` checks every
field that reaches it, and an entry that fails is left out and logged. Whoever can
change the index can still choose which program a console runs, so it is signed.

**Where consoles get it.** Every console fetches the index from the address in
[`pi/index-url`](pi/index-url), the GitHub Pages site of the console's repo
(`https://normand1.github.io/open-game-console/index/games.json`, TASK-15), each time
Get Games opens. `config.json`'s `"index_url"`, or `STORE_INDEX`, comes first when set,
and a file path there is read as it is, with no signature. A fetched index is used only
with its signature beside it (the address with `.sig`), made with the console's release
key for the namespace `open-game-console-index` and checked with `ssh-keygen -Y verify`
against `~/console/release-signers`, the same file updates are checked against. One
that fails, or an address that does not answer, gives the copy fetched last
(`~/store/index-saved.json`, written whole), and failing that the one that shipped
beside the store, with a line on the TV saying which. The log names the source and
"signature good".

**Who can change it, and what protects it.** Only whoever holds the release key
(`~/.config/open-game-console/release_ed25519`, on the maintainer's Mac and nowhere
else) can make an index a console will take: GitHub, or anyone between it and the
console, can withhold one but not change one. A signature for a release does not pass
for an index's, or the other way round (two namespaces in `release-signers`). The key
has no passphrase yet (an open question in the overview).

**Publishing it**: `store/publish-index.sh` refuses an index that is not built from
the files in `tested-games/` as they are (`build.py --check`), checks every entry as
the store does and refuses the index if any would be left out, signs it, checks the signature against
`menu/pi/release-signers`, and pushes `index/games.json` and its `.sig` to the repo's
`gh-pages` branch, built in a repo of its own so nothing else is touched.
`--to DIR` copies the two files to a folder instead. GitHub Pages must be turned on for
`gh-pages`, once. Tried on the Mac against a stand-in remote and a folder, and the
folder's copy fetched and taken on wizardbox (served there by `http.server`); the
GitHub repo did not exist yet, so the real address answered 404, and Get Games showed
the index that shipped (seen on the TV). Until the index is published there, the
address answers "not found": with no copy fetched before, the store takes that as
nothing published yet, lists the index that shipped and says nothing (the 404 is in
the log). It said "Could not fetch the list of games" at first, and the owner, signing
in for the first time, took it for a failure. A network that fails, a list with no good
signature, or a copy fetched before and gone since is still told on both screens.
`dev/test_store.py` has a signed index taken, and a changed one, one signed for
releases, one with no signature, and one with no signers file refused, the shipped copy
when nothing else is there, and an address with nothing published yet.

### Runtimes

`~/store/runtimes` holds one folder for each thing a game may need that a console may
lack. `pi/setup-runtimes.sh` (run by `deploy.sh`) fills it from what the Pi has:

| | |
|---|---|
| `x11` | Xwayland is installed, so a game that draws with X11 gets the screen. |
| `box64-0.4.4` | Box64 0.4.4 with its 32-bit mode, when `libglu1-mesa` and `libopenal1` are installed too. It is copied from the tree it was built in (`~/box64-test/box64-0.4.4`, on wizardbox only), or unpacked from its archive. |

A game whose runtime is missing shows "Not for this console yet" and will not install.
A wrapping runtime says how it wraps in its `runtime.json`, so the store's code knows
nothing of Box64.

Box64 took 80 minutes to build on the Pi, so other consoles get it ready-made:
`os-image/parts/box64-0.4.4-rpi4.tar.xz`, 8.4 MB, with its sha256 beside it. It is
kept out of git. It holds the folder the tree gives: `box64`, `box64.box64rc`,
`x86lib`, `x64lib`, `runtime.json` and Box64's `LICENSE`.

- On a Pi without the tree, copy the archive to its home folder before `deploy.sh`:
  `scp ../os-image/parts/box64-0.4.4-rpi4.tar.xz pi@otherbox.local:`. Or name it:
  `sh setup-runtimes.sh ~/box64-0.4.4-rpi4.tar.xz`.
- `setup-runtimes.sh` checks the archive's sha256 against the one written in the
  script (`BOX64_SHA256`), and refuses any other.
- To make it again, from wizardbox's tree: `sh dev/pack-box64.sh`. The same tree
  packs to the same bytes. After a change to the tree, or to the `runtime.json` that
  `setup-runtimes.sh` writes, it prints a new sum: put that in `BOX64_SHA256`.

On 2026-11-21 the archive unpacked on wizardbox to the same files the tree gives, and
Sonic's Linux build started with it off-screen, as the store starts it: its title at
about 59 frames a second.

## How it works

```
the menu  --starts-->  backend/main.py  --starts-->  butler daemon   (itch.io: sign in, download, unpack)
                            |           --starts-->  screen/         (Godot: the TV)
                            +-- hub.py: the sources, itch.io (store.py) and PortMaster (portmaster.py)
                            +-- web server on port 8080
                                  /            the phones' page
                                  /api/state   a source's state: who is signed in, the sections,
                                               the one chosen (?source= for the choice of sources)
                                  /api/shelf   one section's games, as both screens draw them
                                  /api/source  the source opened on a phone or the TV
                                  /api/owned   itch.io: the account's own games
                                               (POST /api/owned/again asks itch.io again)
                                  /api/section the section, and free or paid, chosen on a phone
                                  /api/...     install, update, cancel, remove, sign in, leave
```

- **It is a game, as far as the menu knows.** `pi/game.json` is an ordinary menu entry.
  The menu's code is untouched.
- **butler does everything that touches itch.io**, as itch's
  [launcher guide](https://itch.io/docs/butler/launcher-integration.html) asks. The
  store sends it JSON over a local socket (`backend/butlerd.py`).
- **A download the network drops is tried again**, three times, 3 then 6 seconds
  apart, when butler says "There is no Internet connection" (its code 9000). On
  wizardbox's home network, which gives the Pi no IPv6 route, butler now and then
  tried the download server's IPv6 address and failed there (`dial tcp
  [2606:4700:...]:443: connect: network is unreachable`), on Cloudflare's storage
  that serves itch.io's files, though the same server answered over IPv4. butler is
  also started with `GODEBUG=netdns=cgo`, so it looks addresses up as the system
  does, which puts IPv4 first on such a network.
- **One job runs at a time.** The TV and the phones only ever read
  `/api/state`, which never waits for a job.
- **An installed game is two things:** its files, where butler put them
  (`~/store/installs/<name>`), and a menu entry the store writes
  (`~/games/itch-<id>/` with `game.json`, `run.sh` and the cover). At each start the
  store brings the two into line: an entry is written again if it was lost, and
  cleared away if its files are gone.
- **An install must leave 1 GB free on the card** (see "Room on the card").
- **An update installs beside the old version**, and takes the old one off only once
  the new one is in the menu (see "Updates").
- **Your itch.io games.** Once signed in (and at each start, signed in from before),
  the store asks butler for what the account owns, bought or claimed
  (`Fetch.ProfileOwnedKeys`), then for the games in each of its collections
  (`Fetch.ProfileCollections`, `Fetch.Collection.Games`), where a free game kept
  without claiming it is; up to 1,000 in all, each game once. A game only in a
  collection says which. The phone's page lists the games under the tested ones: each with its cover from itch.io, its maker, what it is made for
  (Windows, macOS, Linux, a web browser), and whether it is on the tested list. Only
  those install; the rest say "Not tried on this console". Whatever itch.io does not
  classify as a game (asset packs, soundtracks, tools, books) is left out, and counted
  in a line. itch.io sends these without their maker, so it is read from the page's
  address (`maker.itch.io/game`).
- **Asked again when a phone comes back to the page**, from buying a game on itch.io
  say, or taps Look again (`POST /api/owned/again`): itch.io at most every 15 seconds,
  whoever asks, with the list kept on the page meanwhile and kept if itch.io cannot be
  reached. The page asks `/api/owned` only when its `ownedRev` in `/api/state` moves,
  so an install's progress never redraws it. Any phone on the network can read it, as
  it can read the account's name; covers load on the phone from itch.io's own servers.
  The TV does not show it. Offline, butler answers from what it fetched before; with
  nothing, the page says itch.io could not be asked.
- **Sections.** Certified is the tested list (`index/games.json`); All, Free and Paid
  narrow it, from each entry's `free`. Purchased is what the account owns, and each
  collection that holds a game is a section of its own, by its name. The store builds
  each section's games as rows both screens draw alike (`Store.shelf`: picture, title,
  badge, and one state: install, installing, installed, buy, or can't run here, with
  why). A phone keeps its own section, and tells the store each time it changes
  (`POST /api/section`); the TV shows the last one chosen, so the TV follows whichever
  phone moved last. Left and right on the TV change it too. A game's details, and what
  its badge means, are a tap away on a phone; the phone's page has no other words to
  read. The account's pictures are fetched by the store (`/covers/itch-N`), so the TV
  shows them too.
- **Badges.** The store reads this console's board and the memory it runs with
  (`backend/hardware.py`: the revision code in `/proc/cpuinfo`, and `MemTotal` rounded
  up to a size boards are sold in, so a 4 GB Pi 4 held to 1 GB by `total_mem=1024` is
  a 1 GB Pi 4) and sets them against each game's `tested_on` (`catalogue.fit`, its words in
  `catalogue.BADGES`). **Certified**: tested on a board of its generation (Pi 3, 4 or 5
  family) with no more memory than it has. **Should run**: tested only on an earlier
  generation. **Unknown**: tested only on a newer generation or with more memory, or
  the console is not a board the list names. **Not tested**: one of the account's own
  games. Tapping a badge on a phone says what it means, which tests it rests on, and
  what this console is. `STORE_HARDWARE="Raspberry Pi 5:8"` stands in for the hardware
  (`dev/demo.py --hardware`).
- **Installing a game nobody has tested.** Any of the account's games with a Linux
  build has Install on its row (one in a collection only if it is free; a paid one
  says to buy it). `backend/untested.py` chooses the file: a Linux build, ARM64 if its
  name says so, then x86-64, then 32-bit x86; a full game before a demo; never a
  soundtrack or the like. After butler unpacks it, the program to start is the one an
  `.itch.toml` names, else the ELF program the folder holds (read from its header),
  ARM64 before x86, nearest the top, named like the game, largest; crash handlers,
  libraries and Unity's `_Data` folders are passed over. An x86 one runs through the
  newest `box64-*` runtime, with the game's own `lib` folders for its libraries. One
  with nothing to start is taken off again, saying so. The menu entry says "Not
  tested", and phones are game controllers in it (`"input": ["pad"]`). It is listed
  again after a restart from what its entry noted, and removing it leaves its row as
  it was.
- **Two things borrowed from PortMaster**, which runs games on ARM handhelds
  ([third-party-games](../third-party-games/README.md#portmasters-list)):
  - A game made with **Godot 4.2 or later** starts on Godot's OpenGL ES renderer
    (`--rendering-method gl_compatibility --rendering-driver opengl3_es`). The version
    is read from the game's pack, a `.pck` beside the program or one built into its
    end (`untested.godot_version`). Forsworn's own Vulkan Forward+ made 43 to 46
    frames a second in play and 7,985 of the driver's buffers; OpenGL ES 53 to 57 and
    936. Earlier Godot 4 had no OpenGL ES on Linux, and Godot 3 is left alone.
  - A game **PortMaster has ported** is played with the keys its port presses:
    `index/portmaster-keys.json` maps 128 itch.io pages to the keys each button of the
    phone's gamepad presses (`run.keys`), and the menu entry says "phones press the
    keys PortMaster's version of it uses". Only maps that cover the D-pad and A are
    kept, since with keys a phone's gamepad is a keyboard to the game and no longer a
    pad. `dev/portmaster_keys.py` makes the file from PortMaster's list and each port's
    `.gptk` file; run it again to pick up new ports. PortMaster's repository is
    MIT-licensed, and the file carries its notice. A game with no map still needs a
    keyboard if it reads only one.
  Windows builds are not offered: through Wine they were too slow to play
  ([third-party-games](../third-party-games/README.md)).
- **Ren'Py games** (visual novels, most of them) are found by their layout: `BASE.py`
  beside `renpy/`, and Ren'Py's own Python in `lib/py3-linux-ARCH/BASE`. A "pc" build
  carries only x86-64, so it runs through Box64, started as the game's own `BASE.sh`
  starts it (Ren'Py 8 with nothing more; older Ren'Py with `-EO BASE.py`), and with
  `RENPY_RENDERER=gl`: Ren'Py's own renderer of today (gl2, and its GLES one) drew
  black boxes over text on the Pi's GPU through Box64, and a scene squeezed into a
  strip at the foot of the screen; its older renderer drew them right. Mushroom Oasis
  (Ren'Py 8, 262 MB) ran well that way on wizardbox with 4 GB, its owner said, and was
  killed for memory at 26 s with 1 GB.
- **The phones' page follows the way the phone is held.** The console's rule for a
  game's controller is to lie sideways and turn itself when the phone is upright
  ([CLAUDE.md](../CLAUDE.md)). This page does not: its one piece of typing, the
  sign-in code, needs the phone's keyboard the right way up.

On the Pi:

```
~/games/get-games/     the store itself (deploy.sh replaces it)
~/games/itch-<id>/     a menu entry for each game installed from itch.io
~/games/portmaster-<id>/  and for each from PortMaster
~/store/portmaster/    PortMaster's list (ports.json), and its ports, in ports/
~/.local/share/PortMaster/  the stand-in for PortMaster's control folder (pi/portmaster)
~/store/butler/        butler, by version, and "current"
~/store/butler.db      butler's database: the sign-in, what is installed
~/store/installs/      the games' files
~/store/runtimes/      what this console can run
~/store/covers/        the cards' pictures
~/store/shipped/       for each install, the files it came with (see "Updates")
~/store/config.json    optional: "oauth_client_id", "index_url"
~/store/logs/          store.log, and the last run of each game
```

### Room on the card

Before anything downloads, the store asks whether the card can take the game and still
have 1 GB free. The console writes its logs, the games their saves and updates their
files on that card, and a card that fills halfway through an install fails in ways
that are hard to see.

- It asks twice. As the job is queued, with the index's `itch.size`, so that a full
  card refuses at once. And again just before butler is told to download, with the
  size itch.io gives: that covers an entry with no size, and a job that waited its turn
  while another filled the card.
- It counts three bytes for each byte of the file: the download, and its files unpacked
  beside it until butler deletes it. That is a guess until a real install is measured.
  After each install the log has the file's size, the size of the folder it unpacked
  to, and the room left.
- A refusal says what the game needs and what there is, on the phone and on the TV:
  "Not enough room: it needs about 265 MB, the card has 1.1 GB free, and 1 GB must stay
  free." For an entry with no size, the first check can only say what is free.
- Both screens show the room left on the card at the top (`free` in `/api/state`).
- `STORE_KEEP_FREE` (bytes) changes the 1 GB, for a test or a look at a refusal
  (`demo.py --keep-free`).

### Updates

A game is pinned to the file that was tested. When the index names another file for a
game that is installed (another `itch.file`, or another `itch.upload` or `itch.size`
where both sides know it), both screens offer **Update** beside **Remove**. The store
compares with the file butler says the install holds, or else with what the menu entry
noted (`"store"` in its `game.json`: the file's name, itch.io's number for it and its
size).

An update:

1. checks the room as an install does, and that itch.io has the new file;
2. has butler install it as a second install of the game, in a folder of its own;
3. copies across what the game wrote in its old folder (below);
4. writes the menu entry again from the index's new entry, and swaps it in whole;
5. and only then takes the old install off.

Until step 4 the menu starts the old version, so an update that fails, or is stopped,
leaves the old version as it was, and what the new one left on the card is cleared
away. It needs the room of an install: both versions are on the card for a while.

**Saves and settings.** Most games keep theirs in the home folder (`~/.config`,
`~/.local/share`), which the store never touches, and `run.seed` never writes over a
file that is there. Some keep them beside their program. For those, the store keeps a
list of the files each install came with (`~/store/shipped/`), taken before the game
first runs. Anything else in the old folder the game wrote, and it goes across to the
same place beside the new program, unless the new version comes with a file there. A
game installed before the store kept these lists has none, so nothing in its folder is
carried over, and the log says so.

If the store stops part way (a power cut), it finds two installs of the game at its
next start. It keeps the one the menu entry names, and takes the other off.

Not known until a real account tries it: whether butler gives a second install of a
game a folder of its own, as the stand-in does. If it unpacks over the old one instead,
the update still goes through, but one that fails part way does not leave the old
version whole. The store sees it (the two installs share a folder), logs it, and takes
neither off, so that no files are lost.

## Put it on the Pi

```sh
./deploy.sh                       # to pi@wizardbox.local
PI=pi@otherbox.local ./deploy.sh
sudo systemctl restart console    # on the Pi: the menu reads its entries as it opens
```

`deploy.sh` copies `pi/` and `index/` to `~/games/get-games`, fetches butler from
itch.io's own server if it is not there (`pi/get-butler.sh`: a pinned version, checked
against the checksum of the copy that was tested), and notes the runtimes. It never
touches `~/store`'s database, installs or sign-in.

To take it off: remove the games in Get Games first, then
`rm -rf ~/games/get-games ~/games/itch-* ~/games/portmaster-* ~/store ~/.local/share/PortMaster`.

## Work on it

```sh
python3 -m unittest discover -s dev -v     # 100 tests, about a minute, nothing reaches itch.io or PortMaster
python3 dev/demo.py                        # the store on this machine: http://localhost:18090
python3 dev/shots.py /tmp/shots            # walks the page in WebKit and Chrome, with pictures
```

The tests and the demo run the real store, web server and page against
`dev/fake_butlerd.py`, which takes butler's command line and speaks its protocol with
an itch.io made of one JSON file. The PortMaster tests serve a stand-in PortMaster on
this machine: a list, zips and covers. The demo's PortMaster source is the real one,
and fetches PortMaster's list from GitHub; its home folder is a temporary one, so the
stand-in for the control folder is not written into this Mac's. Sign in to the demo with the key `demo`, or the code
`demo` with `--code`. The stand-in's itch.io has an older file of each game too: install
with `--older --keep FOLDER`, run again on that folder without `--older`, and both
games offer an update. `--keep-free BYTES` asks for more room than the disk has, to see
a refusal.

On the Pi:

| | |
|---|---|
| `dev/probe.py` | Asks the real butler the questions that need no account. Run it after moving to a newer butler. |
| `dev/offscreen.sh` | The store and its TV screen on a display that exists only in memory, beside the menu, with the stand-in: installs both games from an older list, updates one, and has the other's update refused for room. Screenshots and costs, and the TV is left alone. Its files are in `/var/tmp`: `/tmp` on the Pi is in memory, with less room than an install must leave. |
| `dev/ontv.sh` | Starts it from the menu on the real TV, presses its keys, goes back. **Takes the TV.** |
| `dev/handoff.py` | From the Mac: a phone (WebKit) goes from the menu's remote to the store and back. **Takes the TV.** |
| `dev/portmaster_keys.py` | (On the Mac.) Makes `index/portmaster-keys.json` from PortMaster's list of ports and their key maps, from GitHub. `--check` says what it would write. |
| `dev/try_untested.py NUMBER` | Installs any free itch.io game (its number is `games/NNN` in its page) as an untested game of the account's, from the shell, with the store's own code: for trying games that are not on the account, such as PortMaster's ([third-party-games](../third-party-games/README.md#portmasters-list)). Copy it to `~/store-dev` and run it while Get Games is closed. |

`dev/make_cover.py` draws the menu's cover.

## Not done

- **Playing the games from a phone, for real.** Both games want a keyboard, and the
  console ships with none. Their entries map the phone gamepad's buttons to keys
  (`run.keys`), and the console presses them
  ([menu/README.md](../menu/README.md#a-gamepad-for-games-with-no-page-of-their-own)),
  but neither game has been installed from itch.io and played that way. The maps come
  from what is written down, not from each game's controls screen: Spelunky's from its
  card (arrows, Z jump, X whip, Esc pause), Sonic's from the notes of its test (arrows,
  A, S or D jump, Enter for Start, Esc pause). Spelunky's bombs, ropes and running
  have no button yet: their keys are not written down.
- **Search.** Only the index and the account's own games are shown. Most of itch.io
  is Windows-only, which did not run well here.
- **Untested games for real.** Eight real downloads have been installed on wizardbox
  this way (Mushroom Oasis, and seven from PortMaster's list with
  `dev/try_untested.py`): the file and program were right for each. A game that needs
  its own launch script's settings, or a library the Pi lacks, will install and then
  not start: what it printed is in `~/store/logs/<id>.log`, and Remove takes it off.
  PortMaster's keys were checked on wizardbox's TV with a scripted phone on the
  console's gamepad page (2026-11-23): Voidbeat, which reads only a keyboard, started
  from A (its key `x`), and its runner moved and jumped. No real phone yet.
- **Paid games.** butler downloads what the account owns, so one bought on itch.io
  should install like a free one. It has not been tried.
- **The sign-in made for consoles**, above.
- **Only a trusted phone can install, update, remove or sign out.** A phone is trusted once it
  has scanned the code on the TV (the menu's guide, or Get Games' own "On a phone"
  code: `POST /api/pair` with the secret in it, which only the TV's screen can ask
  for, `GET /api/pairing` from the Pi itself; it changes after each phone), or typed a
  code the TV shows (the menu's Trust this phone, or any row that changes the
  console). The page sends the token its browser keeps (header
  `X-Console-Phone`), and the store reads `~/.config/console/phones.json`, the menu's
  list. Others get 403 with words that send them back to the menu for the code. The
  store's own TV screen calls from the Pi itself and is never asked. Any phone can
  still look and sign in. None of them can read the sign-in back out.

The fonts are Jersey 10 and Jersey 25, under the SIL Open Font License (`pi/page/OFL.txt`).
