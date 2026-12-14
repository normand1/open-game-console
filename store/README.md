# Get Games: the console's store

An entry in the console's menu that gets games from several places, each kept apart.
It opens on a choice of where to get games from:

- **itch.io**: the games tried on this console, and the player's own, downloaded under
  their own account. Most of this README is about it.
- **PortMaster**: the games PortMaster has ported to small ARM Linux computers, ready
  to run, downloaded from PortMaster's releases ("PortMaster", below).
- **Motion Tracking**: the games played with the hands and arms, in front of a camera,
  from lists of them (RSS feeds: the console's own, and any its owner adds),
  downloaded from their makers' releases. Installing a camera game adds Motion
  Tracking Test to Apps and fetches the hand tracker if needed.
- **GOG**: the player's own games from GOG.com that run here, downloaded under their
  account. Off until a console's owner turns it on, from a phone ("GOG", below).
- **Internet Archive**: the MS-DOS games of the Internet Archive's software library,
  less its adult games: its most played, an A to Z of them all, and a search from a
  phone, played in DOSBox. Off until a
  console's owner turns it on, from a phone ("Internet Archive", below), and closed
  on a console set for children.

A player picks a source and then a game on their phone (or the TV's keys), it
downloads, and it joins the menu. No game from any source is on the console's image:
each comes down when a player asks for it. More sources can be added ("Sources",
below).

A game its owner already has as a file needs no source: a ROM, one of GOG's installers
or a game made for the console is sent from a computer on the network, with nobody
signed in to anything ("From a computer", below).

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

Until somebody has signed in, itch.io shows no game to get: every game there installs
through an account, the free ones too, so a list to pick from only led to a sign-in.
The phone opens the source on its sign-in, and says why over a **Sign in** button
after "Not now"; the TV says to sign in on a phone. GOG is the same. A game that is on
the console already stays listed for a console nobody is signed in to, to play or
remove.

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
2. Choose **itch.io**, **PortMaster**, **GOG** or **Internet Archive**. The TV follows
   the phone (and the phone starts where the TV is). At a source that searches, type a
   game's name in the box at the top.
3. At itch.io or GOG, sign in first: the page asks as the source opens, and neither
   shows a game to get until somebody has. Then tap **Install** on a game.
4. Tap **Play** on it once it is installed: Get Games closes and the game starts, with
   no menu between. Or tap **Back to the menu**: the game is there.

Later, with the game chosen in the menu's games list, **Store** on the menu's remote
(RB on a gamepad, G on a keyboard) opens Get Games on that game's page again, to
update or remove it ([A game's page, from the menu](#a-games-page-from-the-menu)).

A game whose tested file has moved on shows **Update**: tap it. Its saves stay. Both
screens show the room left on the card at the top.

Installed games need what their card says. Both games so far read only a keyboard,
and a phone plays them all the same: while one runs, the console gives each phone its
gamepad, and its buttons press the keys the index names (`run.keys`), as a
controller's do. Their cards say
which button does what. Neither has yet been played that way (see "Not done").

**TV**, in the band at the top of the phone's page, opens the menu for the TV itself that
the console's other phone pages have: the volume, the console brought to its screen,
the TV on and off, and two settings ([The TV menu on phones](../menu/README.md#the-tv-menu-on-phones)).
The page asks `POST /api/tv`, and the store runs the console's own `tv_remote.py` for
each press, one at a time (`CONSOLE_TV` names another, for a test).

A keyboard or gamepad works the TV screen too: up and down choose, Enter (or A) opens
a source, or installs, stops or plays, Esc (or B) goes back: from a source to the
choice of sources, and from there to the menu. On an installed game, Delete (or X)
removes it, and U (or Y) updates it when an update is ready. Signing in needs a phone.

### Play

Play, on an installed game from any source (`POST /api/play`), closes Get Games and
starts the game in its place. Every phone and the TV are told what is starting
(`starting` in the state), and Get Games names the game's menu entry in
`$XDG_RUNTIME_DIR/console-play-next.json` as it closes, a second after the press. The
console's session reads that and starts the game as the menu would
([Add a game](../menu/README.md#add-a-game) has the rule). The phones' page then opens
whatever answers at its address that is not itself: the game's own page, or the
console's gamepad for one with none; the menu's remote if the game ends at once.
Play is refused while any game is being installed, updated or removed, which closing
would cut short.

Checked on wizardbox's TV on 2026-11-26: Get Games started from the menu, GOG's
Installed chosen, Enter on Commander Keen Complete Pack. The TV said "Starting
Commander Keen Complete Pack", the game was up in DOSBox with the console's gamepad
answering phones 3.4 s after Enter, the menu never opened between, and Esc held
brought the menu back on Keen. The phones' page was walked through Play in WebKit and
Chrome on the Mac against `dev/demo.py`, and opened a page put up in the store's place
1.7 to 1.8 s after it answered. No real phone has pressed Play yet.

### A game's page, from the menu

The menu's games list has a Store page button for a game Get Games installed
([The games list](../menu/README.md#the-games-list): Store on a phone, RB on a gamepad,
G on a keyboard). It starts Get Games as OK on its own cartridge does, and names the
game's menu entry in `CONSOLE_SHOW` (`itch-cave-game`, the folder in `~/games`). Get
Games then opens on that game, not on its choice of sources (`Hub.show`, before the TV
screen starts):

- **Where.** The source is the one the entry's `store` note names (itch.io's notes
  name none). The section is Installed where the source has one, and else the first
  that lists the game: Certified for a tested itch.io game, Purchased or a collection
  for one of the account's own. It is shown whole, with All chosen where a section
  can be narrowed, whatever was chosen there last time.
- **The TV** opens in that source with the game chosen in the list and its details
  beside it. Enter plays it, and Delete and U remove and update it, as ever.
- **A phone** opens the same source and section with the game's details open, where
  Play, Update and Remove are. That goes for every phone that comes while both
  screens are still there, and for one whose page was up before the store knew which
  game. A phone that has chosen a source, a section or a search by hand is left where
  it is.
- **Only once.** The game is a place to start from. Closing the details leaves them
  closed, and once anybody goes to another source or section, or searches, a phone
  that comes later starts where the TV is, as always (`show` in `/api/state` is
  cleared).
- **Back to the menu** opens the menu on the game the button was pressed for, not on
  Get Games.

When there is no page to open, Get Games says why on both screens, until the next
thing chosen on either, and opens as it otherwise would:

| | It opens on | It says |
|---|---|---|
| The game's source is off on this console | the choice of sources | "Star Trader is from GOG, which is off on this console." |
| One of an itch.io account's own games, with nobody signed in | itch.io, which asks a phone to sign in | "Sign in to itch.io to see Cave Game here." |
| An entry that is not one of Get Games', or names a game its source does not know | the choice of sources | "Get Games has no page for Cave Game." |

The menu offers the button only for an entry that carries a source's note in that
source's folder, so the last is for a note that has gone stale. A ROM or a game sent
from a computer has no page, and no button.

Checked on a Mac on 2026-12-06, against `dev/demo.py` started with `CONSOLE_SHOW`
naming a game installed in it from the stand-in itch.io: the TV screen opened in
itch.io's Certified on the game, the second of two, with its details. The phones'
page, in WebKit and Chrome, opened on the game's details having pressed nothing;
closed, they stayed closed; a second phone was sent there too, and so was one whose
first two answers from the store named no game; and after one phone chose Purchased, a
phone that came later was not, and started in Purchased. With a GOG game's entry and
GOG off, both screens opened on the choice of sources and said so. `dev/test_store.py`
has five tests of it (a tested itch.io game after its section was narrowed, a
PortMaster port, and the three rows of the table), and `dev/test_gog.py` and
`dev/test_archive.py` one each. Not checked: any of it on a Pi or its TV, a real
phone, and the button's whole way from the menu to the page in one run, which was
seen in its two halves (the menu's choice, and Get Games given the same name).

## Sources

Each source is one object in `backend/` with the same few calls, and `backend/hub.py`
lists them, keeps the one the TV shows, and holds what belongs to Get Games as a whole
(the TV's pairing code, going back to the menu). Its docstring has the calls:
`snapshot()`, `shelf(section)`, `choose_section`, `install`, `update`, `cancel`,
`remove`, `cover_file` and `summary()`. Both screens draw any source from its state
and its shelves, with sections, rows of games, badges and one action each, so a new
source needs no new screen: add its object to the list `backend/main.py` makes. A
source that signs in (itch.io, GOG) says so in its state (`signsIn`), and how
(`signin`: itch.io's `code` or `key`, GOG's `address`), and has `signin_start`,
`signin_finish`, `signout` and `refresh_owned`; the page's sign-in sheet follows. A
source that searches says so (`searches`, and the words searched last in `query`) and
has `search(words)`: the phone's page shows a search box, and the results become the
source's `search` section, which the TV follows as it follows any section. A section
can have choices of its own (`choices` in the state's section: `id`, `title` and
`count` each), as the Internet Archive's A to Z has its letters: the phone's page
draws them as buttons over the list, left and right on the TV go through them, and
the one chosen is the `filter` of `shelf` and `choose_section`. A shelf too long to
send whole says so (`total`, `more`), and is asked for again with how many are wanted
(`filter` "s:200"); `heading` is what a phone writes over it.

An install that is more than one download says so in its row: `stages`, in the shape a
source being turned on has (`hub.py`'s `Stages.shown()`): which step of how many, its
words, the thing in hand, how far the step is and how far the whole. Both screens then
show the step and two bars in the game's details, and "Step 3 of 7" in its row. Motion
Tracking's first install is the one that does, while it fetches the hand tracker.

Every call to the web server names its source (`source` in its address or body); one
that names none is itch.io's, as before there were others. One job writes to the card
at a time, whichever source it is for: the sources share one lock.

### A source that is off

GOG and the Internet Archive are off on a console until its owner says otherwise, each
for a reason its own section gives. A card made from the image has no way in but its
phones, so that is where either is turned on:

- Both are in the choice of sources, after the others, marked **Off**. The TV says a
  phone turns it on, and OK does nothing there.
- Tapped on a phone, an off source opens a sheet with what turning it on means (the
  source's `terms`, in `gog.py` and `archive.py`) over one button, **Turn GOG on**.
- The button asks `POST /api/turn-on`, which is guarded as installing is: a phone the
  TV's code has not trusted is told how to be.
- The store then runs the source's own script, `setup-gog.sh` or `setup-archive.sh`,
  as a console's owner would by hand. It fetches the programs the source runs games
  with from Debian (through `sudo -n`: the console's user needs no password on a
  card) and writes the choice in `~/store/config.json`. The sheet can be closed
  meanwhile.
- While that goes on, the sheet says how far it is: the step ("Step 2 of 5:
  Downloading ScummVM, innoextract"), the thing in hand ("scummvm-data (75.5 MB), file
  104 of 105, 1min 5s left"), a bar for the step and a bar for the whole. The TV's
  row says the same in a line, with a rule under it for the whole, and the source's
  line in the phone's list has the step and the whole's percentage.
- When the script ends well the source joins the others, in the same place in the
  list, and the phone opens it. Get Games is not closed for it. When it does not (no
  internet, say), the source stays off and the sheet says so, over the same button.

`hub.py`'s `Offer` is a source that is off, and `Hub.turn_on` what the button does;
`main.py` makes an `Offer` of each source `config.json` has not turned on. Nothing on
a phone turns a source off again: the script's `--off` does, and so does a factory
reset.

A source can also be **closed**: an `Offer` with words in `closed`, which `/api/state`
sends with it. It is listed where an off one is, marked **Closed: this console is set
for children.** on a phone and **Closed for children** on the TV; tapped, its sheet
says why and has no button, and `POST /api/turn-on` is refused with the same words.
`main.py` closes the Internet Archive while the console is set for children, whatever
`config.json` says (`closed_for()`, from the menu's `~/.config/console/children.json`,
read as the store starts: [For children](../menu/README.md#for-children)). Games
installed from it before stay in the menu and play; Get Games cannot list or remove
them while it is closed, since the source is not open.

How far it has got comes from the script's own lines, which `main.py` reads as they
are printed and `hub.py`'s `Stages` makes sense of. An off source in `/api/state`'s
`sources` carries it as `progress` while `busy`: `{"stage", "stages", "words",
"detail", "part", "overall"}`, the last two from 0 to 1, and `part` null for a stage
that does not say. A script run by Get Games (`GET_GAMES` is set) prints:

| Line | Meaning |
|---|---|
| `@progress N M WORDS` | stage N of M begins |
| `@shares 5 70 12 11 2` | what part of the whole wait each stage is likely to be, for the bar that shows the whole. Without it each stage counts the same |
| `dlstatus:COUNT:PERCENT:WORDS` | apt's own, as it downloads (`-o APT::Status-Fd=1`) |
| `pmstatus:PACKAGE:PERCENT:WORDS` | apt's own, as it installs |

apt's `Get:` lines name each package as it is fetched, with its size. Downloading is a
stage of its own (`apt-get install --download-only`, then the install from what was
fetched), since it is most of the wait. None of these lines goes in the log. Run by
hand, a script prints `[2 of 5] Downloading ...` and leaves apt's lines as they are.

Checked on the Mac, with a stand-in for the scripts: the page in Chromium and WebKit
(a first try that fails and says so, a second that works and opens the source, the
sheet closed while it works, the step and both bars moving, a tap landing while they
do), and the TV screen's rows. And in a `debian:trixie` container for ARM64, as a `pi`
user with no terminal: the store's own backend turned the Internet Archive on in 20 s
and GOG in 47 s through the real scripts and Debian's real packages, on a fast line,
each source then found its programs, and the steps came through as apt said them (39
different states of progress for the Archive, 88 for GOG).

On a console, from a phone: its owner turned both on from an iPhone on 5 Dec 2026, on
a Pi 5 started from a test image, over Wi-Fi. The Internet Archive was on in 10 s, and
a game from it installed and played. GOG took 5 minutes 46 s: about five of them
downloading 40 packages (120 MB), 22 s installing them, 26 s on innoextract and the
checks. A GOG account then signed in, and a DOS game from it installed and played.
That was before the sheet said how far it was: for nearly six minutes it said only
"Fetching its programs", which is why it now says more. Not checked: the steps and
bars on a Pi.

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
- **On a board whose graphics driver has OpenGL ES alone** (an Orange Pi 4 Pro), a
  port's start script steers it to the driver, by what the session gives it
  (`for_the_console()` in `pi/backend/entries.py`): the driver's folder first where
  the port names its libraries, GameMaker's loader started with a library that asks
  for OpenGL ES before the loader makes its window, and X11 named where a tested port
  was told Wayland and there is none. On a Raspberry Pi the session gives none of it,
  and the script does as before. Seven ports were drawn by the processor there until
  then ([what was measured](../third-party-games/README.md#the-same-ports-and-three-dos-games-on-an-orange-pi-4-pro-2026-12-14)).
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

## Motion Tracking

The games played with the hands and arms, in front of a camera: those made for the
console with [Open Game Console Motion](https://github.com/normand1/open-game-console-motion),
whose tracker finds the player. `backend/motion.py` is the source. It is on from the
start and signs nobody in.

- **What it lists.** The games of lists of them, which are RSS feeds:
  [feeds/README.md](../feeds/README.md) is the standard, with how a game's version is
  told and how to make a list. The console's own list comes first: four games so far,
  all by David Norman: Punch Quarry, Elbow Room, Spark Parade, and Wizard Siege: The
  Hollow Bell. Each item names one zip in a release of the game's own repo on GitHub,
  with its size, SHA-256 and version, and the oldest tracker it runs with. Sections:
  All games, Installed once one is, and one for each list once there is more than one.
  A game of the console's own list carries the badge its tests give it, as any tested
  game does; a game of any other list is Not tested. Covers are fetched the first time
  a screen shows them. With no camera plugged in, the source says so above its games,
  and still installs them.
- **The console's own list** is fetched from
  `https://opengameconsole.org/feeds/motion-tracking.xml` each time Get Games opens,
  with its signature (`.sig` beside it: the release key, namespace
  `open-game-console-feed`, checked against `~/console/release-signers`). The copy
  saved last (`~/store/motion/lists/official.xml`) shows meanwhile. When it cannot be
  fetched, or its signature is not good, that copy stays, or the one the store shipped
  with (`index/motion-tracking.xml`, built from `feeds/`), and the source says so; while
  the address answers 404, the shipped copy is shown and nothing is said.
- **Lists the console's owner adds.** On a phone, Lists over the games opens a sheet
  with the lists read and a box for another's address. Only a phone the TV's code has
  trusted adds one or takes one away (`POST /api/lists/add`, `/api/lists/remove`). The
  address must be https; the list is fetched and read there and then, and refused with
  the reason if it is no list of games. Up to 20 are kept, in `~/store/motion/lists.json`,
  each with its copy in `~/store/motion/lists/`, and fetched again each time Get Games
  opens. The sheet says that nobody has checked such a list's games. Taking a list away
  leaves the games installed from it, in Installed, to play and remove.
- **Which game is which.** A game is its list and its id. The console's own list's
  games are `~/games/motion-<id>`; another list's are `~/games/motion-<key>-<id>`, with
  the key the first eight hex digits of the SHA-256 of the list's address. A row's id is
  `<id>`, or `<key>.<id>`.
- **[Motion Tracking Test](../motion-tracking/README.md)** appears under **Apps**
  when you install a camera game. Use it to check which hands the camera sees
  and to calibrate your reach. Each install checks for the app, even if the tracker
  is already there. The menu entry `~/games/motion-tracking` links to the copy
  inside Get Games, so the app follows console updates without a separate download.
  A copy installed by hand stays in place. The test has no entry on the lists of
  games and does not count towards Installed.
- **The hand tracker.** Games that name a tracker version start the library's tracker,
  `console-motion`, which a console keeps one copy of in `~/console-motion/venv`. It
  is not on the image. The first game that needs it fetches it (`backend/tracker.py`), and
  the source says so above its games until then. The tracker's own file comes from its
  release on GitHub and is checked against the size and SHA-256 written in the code
  (`WHEEL`); what it runs on (Google's LiteRT, NumPy, Pillow and what those need) comes
  with pip from PyPI and piwheels, at exactly the versions in `NEEDS`. About 43 MB
  comes down, and it takes 155 MB of the card. Nothing is installed with apt and
  nothing runs as root: the image already has `python3-venv`, and `rpicam-apps-lite`
  and `v4l-utils` for the cameras. `python3 backend/tracker.py` fetches it by hand,
  `--version` says which is there, and `--remove` takes it away.
- **The wait is told in steps.** Seven on a first install, five of them the tracker's:
  downloading it, making its place, downloading what it runs on (each file named,
  with its size, as pip names it), installing, and checking that it runs; then the
  game's download and its place in the menu. The phone and the TV show the step, the
  thing in hand, a bar for the step and a bar for the whole. An install with the
  tracker already there is one download, with one bar.
- **A game's zip** holds the game's folder as the menu takes one
  ([Add a game](../menu/README.md#add-a-game)): a `game.json` with its `command`, at
  the top or in the one folder the zip holds. It is downloaded (three tries, and none
  after an answer that the file is not there), checked against the list's size and
  SHA-256, and unpacked beside `~/games`: a zip with a link in it, a path out of its
  folder, more than 20,000 files or more than 2 GB is refused, and so is one whose
  `game.json` says a version other than the list's. It becomes the menu entry as it is,
  with a `"store"` note added to its `game.json`: the source, the game's id, the list's
  address, the version, the file's SHA-256 and address, and the tracker it asked for.
- **Updates, by version.** A game offers an update when its list names a higher
  version than the one in its note, and not otherwise ([Versions](../feeds/README.md#versions)):
  the new folder takes the old one's place. A game installed before lists had versions
  (0.3.8 and before) takes the list's version when its file is the list's, by SHA-256,
  and offers the update otherwise. Both screens show a game's version in its details,
  and the one it would update to.
- **A newer tracker.** A game that asks for a newer tracker than this store fetches is
  listed as not for this console, with the reason, until the console is updated. One
  that asks for a newer tracker than is on the card fetches it first, as a first
  install does. A game that names no tracker is installed without one.
- **Remove** takes the game's folder away. The test app and tracker stay. A factory
  reset clears the test's menu entry, the games and `~/store/motion` (the lists
  added, and the copies), and leaves the tracker.
- **An older console** (0.3.8 and before) reads the four games from the index it
  shipped with, as before, and does not know of lists. The index no longer holds them,
  so an index published for consoles (`publish-index.sh`) would take them off such a
  console's list, all but those it has installed: none is published yet.

**On a new card** the test is inside Get Games. `os-image/check.sh` checks for
it there and refuses an image with `~/store/motion`, a `motion-` menu entry, or
`~/console-motion`.

**A newer build of a game, a new game, or a newer tracker.** A game's new build is a
new zip in a new release of its repo, with a higher version, put into the console's
own list by `python3 feeds/build.py --latest --write`, built, and published
([The console's own list](../feeds/README.md#the-consoles-own-list)). A newer tracker
is a release of the library with its wheel attached (the library's `deploy.sh` builds
it into `dist/`), then `WHEEL` in `backend/tracker.py` (version, address, SHA-256,
size) and `NEEDS` (`pip freeze` in an environment the library's own `setup.sh` made on
a Pi), and a release of the console. Consoles fetch it when a game that asks for it is
installed. Leave old releases where they are: consoles that have not been updated
still fetch from them.

**Trying it with no GitHub.** `STORE_FEED` (or `"motion_feed"` in `config.json`) names
another address for the console's own list, or a file to read it from. `STORE_FEED_HTTP=1`
lets lists and zips be at plain http addresses, for a list served on this machine.
`STORE_MOTION_MIRROR` names an address to fetch the tracker's file from, by name.
`STORE_TRACKER` is a JSON object that stands in for the tracker's pins (`wheel`,
`needs`) and for `python3` (`python`). `dev/demo.py` sets them all: its Motion Tracking
source lists the four games of the shipped list with stand-in zips, serves a second
list to add (its address is printed), and has a stand-in for pip that names its files
and counts through them (`dev/fake_tracker.py`, slowed by `--tracker-pace`; its
`feed()` writes a list).

**What was checked, and where:**

- On the Mac (6 Dec 2026, lists and versions): `dev/test_motion.py`, 47 tests against
  stand-ins for the lists, the games' releases and pip: the format and what is left
  out, the version rule, the console's own list signed, unsigned and signed for another
  use, the saved and the shipped copies, lists added and taken away from a trusted
  phone and refused from another, updates by version and none for the same or a lower
  one, the note of a game installed before versions, a zip that says another version.
  The demo's phone page walked in WebKit and in Chrome at a phone's size: Lists, a bad
  address refused, a list added, its section, a game of it with its version and Not
  tested, the list taken away. The TV's screen drawn against the same, with the
  version beside the badge and a section for each list.
- On the Mac (earlier the same day, before lists): the phone page through a first
  install with its steps and two bars, a second game, both removed. The TV's screen
  recorded through the same install, 960 by 540.
- On a Pi 5 with 4 GB, on Wi-Fi, with no screen, before lists: this store on folders
  of its own beside the console's, with a home folder of its own, asked through its
  web server as a phone asks. All four games were installed from their releases on
  GitHub. The first also fetched the tracker from its release and made its environment
  with the Pi's own Python and pip (25.1.1) from PyPI and piwheels, in 26 seconds from
  Install to installed: nine files, the three largest 14.4, 15.3 and 6.5 MB. pip said
  how far each download was, and both bars moved. The other three took 1 to 5 seconds
  each, and each cover came from its repo. The tracker it made followed arms on the
  Pi's ribbon camera, 30 looks a second, and held the same versions as one made by the
  library's own `setup.sh` (that run was of an install with the files served from the
  Pi itself, 24 seconds). Punch Quarry, Elbow Room and Spark Parade played their rules
  with no screen (`--sim`) from the folders the store made.
- On the Mac (7 Dec 2026): the list as published on opengameconsole.org, fetched and
  read by `feeds.load` with its signature good, the same bytes as the copy that ships.
- **Not checked:** lists on any console. An install started from Get Games on a TV, or from
  a real phone. A game started from the menu entry the store made. An update of an
  installed game on a console. Any of it on a Pi 4, where pip's part will take longer.

## GOG

The player's own games from [GOG.com](https://www.gog.com), which sells them DRM-free:
those this console can run, downloaded under the player's account when they ask.
`backend/gog.py` is the source. The findings it was built from (GOG's sign-in, its
API, its terms, Humble Bundle's) are in the backlog as TASK-54.

**It is off unless a console's owner turns it on.** GOG has no sign-in for other
launchers, so this one signs in as GOG Galaxy does, with Galaxy's own client ID, as
Heroic, Lutris and Minigalaxy do. GOG's User Agreement (11.1(e)) forbids programs that
do that without its leave, and a breach can cost the account it signed in. So it is
listed as off, and a phone shows those words before the button that turns it on
("A source that is off", above). The button runs this script, which can be run by
hand too:

```sh
sh ~/games/get-games/setup-gog.sh        # on the console, as pi: asks for sudo
sh ~/games/get-games/setup-gog.sh --off
```

It installs ScummVM, DOSBox and innoextract from Debian, puts innoextract 1.13.0 in
`~/store/runtimes` (checked against the sha256 written in the script), and sets
`"gog": true` in `~/store/config.json`. Get Games reads that as it opens; turned on
from a phone, the source is taken up without that.
`"gog_client_id"` and `"gog_client_secret"` there take the place of Galaxy's, should
GOG give the console a client of its own.

- **Signing in.** The page opens GOG's own sign-in page. GOG then sends the phone to a
  page of its own that shows nothing, with the code in its address: the player copies
  the address and pastes it into the page, which takes the code out of it. The console
  swaps the code for tokens (an hour's access, refreshed as it runs out) and keeps them
  in `~/store/gog/auth.json`, readable by `pi` alone; no call reads them back. The code
  crosses the home network as plain `http`, as an itch.io API key does: someone
  watching that network could use it first. It works once, for minutes. GOG has no
  sign-in by a code on the TV (no device flow).
- **What it lists.** The account's games (`embed.gog.com/account/getFilteredProducts`),
  each with its installers (`api.gog.com/products`, which needs no sign-in) and whether
  GOG packages it with DOSBox or ScummVM (`api.gog.com/v2/games`: `isUsingDosBox`,
  and "powered by ScummVM" in its requirements). Sections: **Runs here**, **Installed**
  and **All your games**. A game is sorted by what would run it here:
  - **ScummVM**: an adventure game ScummVM plays, on the console's own ScummVM.
  - **DOSBox**: a DOS game, on the console's own DOSBox, with GOG's settings for it.
  - **Linux**: a Linux build, through Box64 (GOG's are all for PCs), as itch.io's
    untested games are.
  - Anything else is listed in All your games, saying why it cannot be installed:
    Windows and Mac only, or a program this console lacks.
  On 2026-11-26 GOG had 6,649 games: 1,395 with a Linux build, 308 packaged with
  DOSBox and at least 41 with ScummVM. Every one is badged Not tested. The account's
  games are kept in `~/store/gog/library.json`, so the list is there at once and with
  no network, and each game's details are asked for again after a month. Covers are
  GOG's box art (`_glx_vertical_cover.jpg`), fetched when a screen first shows one.
- **Installing.** A DOSBox or ScummVM game comes from its Linux installer if it has
  one, else its Windows one; English first. Each file is downloaded from the address GOG
  signs for it, resumed where a try was cut off (three tries), and checked against the
  size and MD5 in GOG's checksum file. A Linux installer is a shell script with a zip on
  its end: its `data/noarch` is the game, taken without anything outside it. A Windows
  one is unpacked by innoextract (`--gog --exclude-temp`), and the folder holding GOG's
  `goggame-*.info` is the game. Then the store does what GOG's own installer does after
  unpacking, and innoextract does not: the `supportData` steps of `goggame-*.script`,
  which copy what GOG keeps in `__support` into the game (a DOSBox game's settings are
  in `__support/app`) and make the folders it wants (`cloud_saves`). Without a script,
  `__support/app` is copied. The Windows redistributables (`__redist`: DirectX and the
  like: 100 MB of the 558 MB one DOS game's installer unpacks to) are taken off. The game goes in `~/store/gog/games/<id>`, the installer
  is deleted, and the menu entry is `~/games/gog-<id>`. The room check is the same as
  itch.io's.
- **Starting it.**
  - ScummVM: `scummvm --detect --recursive` finds the game in its files, and the entry
    starts `scummvm --fullscreen --path=FOLDER GAMEID`. ScummVM puts its pointer on a
    pad's left stick, which a phone's gamepad lacks, and a game's own keymap takes the
    D-pad, so the first install writes `~/.config/scummvm/scummvm.ini` (never over one
    there) with the pointer on the D-pad and the D-pad let go in ScummVM's default game
    keymap. A clicks, B right-clicks, Start opens ScummVM's menu.
  - DOSBox: as GOG starts it. A Windows installer's `goggame-*.info` names DOSBox's
    folder and its settings files (`-conf`); a Linux one has the two beside the game.
    Each is copied to `console-dosbox/` with its `[autoexec]` mount lines made this
    console's: forward slashes, and each folder's and disc image's name in its own case
    (a cue sheet's tracks too), since GOG wrote them for Windows. Paths inside DOS keep
    their backslashes. A cue sheet is mended the same way, whatever it is named (GOG
    names some `.ins`, with `FILE "music\track_01.ogg"` where the folder is `MUSIC`). Many of GOG's DOS games start on a launcher of its
    own that waits for a number key (`choice /c12345`), which a phone has not: the
    first `choice` becomes a jump to its first entry, the game (`if errorlevel 1 goto
    game`). A last settings file of the console's makes it full screen, shows the DOS
    picture as it is with OpenGL making its pixels bigger, and turns DOSBox's
    joystick off, as for the Internet Archive's games (below). DOSBox 0.74
    has no `-t overlay` mounts, which GOG uses to keep saves in `cloud_saves`, so a
    game's saves stay in its own folder.
    A DOS game reads a keyboard, so for an action game phones press keys: D-pad
    arrows, A Ctrl, B Alt, X Space, Y Shift, Start Enter, Select Esc.
  - Linux: Box64 around the program `untested.py` chooses in its `game` folder.
- **Phones get a touchpad or a gamepad.** A game played with a mouse gets the
  console's touchpad (`"input": ["mouse", ...]`: [menu/README.md](../menu/README.md#a-touchpad-for-games-played-with-a-mouse)):
  every ScummVM game, and any other GOG tags as point-and-click, strategy, turn-based
  or tactical, or as an adventure, RPG, simulation or puzzle game that is not also
  action, a shooter, a platformer or the like (`POINTER_TAGS` in `gog.py`). A Linux
  build GOG says plays with a controller keeps the gamepad. By GOG's tags on
  2026-11-26, that gives Master of Orion 1+2 and Beneath a Steel Sky the touchpad,
  and Tyrian 2000, Stargunner and the Commander Keen pack the gamepad.
- **A GOG installer already on the console** installs the same way, with no account:
  `dev/try_gog.py INSTALLER --route scummvm|dosbox|linux --title NAME` (copy it to
  `~/store-dev`, and run it while Get Games is closed). For a test, or a game
  downloaded from gog.com on a computer.
- **Removing** takes the menu entry and the game's folder.
- **Not done:** updates (remove and install again), a game's DLC and extras, the 54
  PortMaster ports that take a GOG copy of their game (Hollow Knight, Deponia, FTL,
  Morrowind and others: each wants its files in its own place), Mac-only games, and
  Windows games through Wine (too slow here).

**What has been checked, and what has not.** `dev/test_gog.py` runs the source and the
web server against a stand-in GOG served on the Mac (its sign-in, list, products,
signed downloads and checksums) with stand-ins for ScummVM, DOSBox and innoextract: 20
tests (24 since), among them sign-in from a pasted address, a refreshed token and a refused one,
the three ways of starting a game, a download cut off and resumed, a wrong MD5, a full
card, and the list kept for a GOG that cannot be reached. The page's sign-in, shelves
and an install were walked in WebKit and Chrome at an iPhone's size. The source read
GOG's real public data for eight games on 2026-11-26 and sorted each as expected:
Beneath a Steel Sky and Flight of the Amazon Queen to ScummVM, Tyrian 2000,
Stargunner, Master of Orion 1+2 and the Commander Keen pack to DOSBox, Helium Rain to
its Linux build, and The Witcher refused (Windows and Mac only).

On wizardbox, 2026-11-26, with a real account: signed in from a phone by the pasted
address (GOG took it at once), and the account's games listed three seconds later,
sorted by what runs them, with ScummVM, DOSBox (from Linux and from Windows
installers) and Linux builds among them. `setup-gog.sh` ran: ScummVM 2.9.0 and DOSBox
0.74-3 from Debian, and innoextract 1.13.0's ARM64 build, which runs. A DOS strategy
game's Windows installer (466 MB, its MD5 GOG's) unpacked with it, and the game
started from the menu: DOSBox full screen on the TV, its opening playing. The first
try from a phone failed ("GOG's settings for DOSBox are missing a file"): the settings
were in `__support/app`, and GOG's launcher waited for a number key. Both are handled
now (above); it was put in again from the same installer with
`dev/try_gog.py --product`. It is played with a mouse, and has the console's touchpad
now: a virtual mouse moved its pointer on the TV. Two freeware games packed
as GOG packs them went in with `dev/try_gog.py` (Lure of the Temptress as a ScummVM
Linux installer: ScummVM's real `--detect` found `lure:lure`; Tyrian 2000 in a
Windows installer's layout), not yet started.

Two things learned there: ScummVM is in `/usr/games`, which a program the menu starts
does not search (the store looks there itself now), and any run of ScummVM writes an
empty `scummvm.ini`, so the console's ScummVM settings are added to the file rather
than written only where there is none.

Not checked yet: a game played on the touchpad from a real phone; a ScummVM game on
the TV; a DOS game played with the gamepad's keys; a Linux build from GOG; how fast
either draws at 1080p; where a Linux installer's DOSBox game expects DOSBox's working
folder.

**Nothing of GOG is on the image**: `os-image/check.sh` fails an image with
`~/store/gog` (a sign-in, games), a `gog-` menu entry, or `"gog": true` in
`~/store/config.json`. ScummVM and DOSBox are not on it either: `setup-gog.sh`
installs them. The script is on it, and `check.sh` looks for it: a phone has nothing
else to turn the source on with.

## Internet Archive

The MS-DOS games of the [Internet Archive's software
library](https://archive.org/details/softwarelibrary_msdos_games): 8,945 on
2026-11-26, from shareware to commercial games, which the Archive runs in a browser in
DOSBox. `backend/archive.py` is the source. It needs no account.

**It is off unless a console's owner turns it on**: most of these games are still
under their makers' copyright, and the Archive's
[terms](https://archive.org/about/terms.php) grant access "for scholarship and research
purposes only". So it is listed as off, and a phone shows those words before the
button that turns it on ("A source that is off", above). The button runs this script,
which can be run by hand too:

```sh
sh ~/games/get-games/setup-archive.sh        # on the console: DOSBox from apt if missing, "archive": true
sh ~/games/get-games/setup-archive.sh --off
```

- **What it lists.** **Most played**: the collection's 60 most downloaded games, fetched
  as the source opens and kept in `~/store/archive/popular.json` for when the Archive
  cannot be reached. **A to Z**: every game of the collection, under the letter its
  title is filed by (next). **Search**: a phone's words, each matched against titles
  (`advancedsearch.php`; only letters, digits and spaces reach it), the 60 most
  downloaded matches. **Installed**. Pictures are the Archive's tile for each game
  (`/services/img/ID`), fetched when a screen first shows one. A game in the index of
  tested games, by its identifier (an `archive` entry: [The index of tested
  games](#the-index-of-tested-games)), carries the badge its tests earn on this
  console wherever it is listed, and its own line of controls on the card and in the
  menu; five were added on 2026-12-07 (DOOM, Duke Nukem 3D, Tomb Raider, Aladdin and
  Wolfenstein 3D, from the tests below). Every other game is badged Not tested.
- **A to Z.** The whole collection as a directory, which the console's owner asked for
  on 2026-12-06: 27 choices, A to Z and # (a title that begins with a digit or a
  letter of another alphabet), each with how many games it holds. S had 1,021 that
  day, Q 65 and # 140.
  - **On a phone** the letters are a block of buttons over the list, and the heading
    says the letter and its count ("S: 1,021 games"). **On the TV** left and right go
    through the letters while A to Z is the section shown, and on to the section
    beside it from the first: the list of sections says "A to Z: S", and under it how
    far down the letter the chosen game is ("103 of 575"). The TV follows the letter a
    phone chose, as it follows a section.
  - **A letter's games come a hundred at a time** (`PAGE`). The phone's **More games**
    button and the foot of the TV's list ask for a hundred more of the same letter:
    `filter=s:200` on `/api/shelf` is the first 200 of S, and the answer says how many
    there are (`total`) and whether that is not all of them (`more`).
  - **A title is filed as a library files it** (`filed_as()`): with no "The", "A" or
    "An" in front, none of the "MS-DOS:" that 277 uploads begin with, no accents and
    no sign before its first letter, capitals counting for nothing. "The Day 5 -
    Assault Dragon" is under D beside "Day 4, The - Icarus", and "3-D Body Adventure"
    under #.
  - **The list is fetched when somebody first opens A to Z**, not as the source opens:
    one call to the Archive's scrape API (`/services/search/v1/scrape`, which goes on
    past the 10,000 results its search stops at, a cursor at a time), about 1 MB for
    8,853 games. Both screens say it is being fetched. It is kept in
    `~/store/archive/all.json` for a week (`ALL_DAYS`), then fetched again the next
    time A to Z is opened; the kept one is shown meanwhile, and with its date when
    the Archive cannot be reached.
  - **It comes without each game's description** (1 KB a game, 8 MB in all), so
    `is_adult()` reads every mark here but the words of a description. The Archive is
    asked to leave the same games out as for a search (`NOT_ADULT`, which does read
    descriptions), and a game's whole record is read before it installs (below).
  - **Pictures** come as a row is first shown, as in every list. Walking the whole
    directory would leave 8,853 of them on the card, so the source keeps the 1,500
    fetched last (`KEPT_COVERS`), and drops the rest each time Get Games opens.
- **What it leaves out.** The collection's adult games: strip poker, Leisure Suit
  Larry, a magazine's pictures. The Archive has no switch for them and lists them with
  the rest: four of its 60 most played were adult games on 2026-12-06, when the
  console's owner asked for them gone. None is listed, found by a search or installed,
  and no setting brings them back. `is_adult()` in `archive.py` tells one by any of
  five things in the Archive's record of it:
  - the Archive's own marks, copied from MobyGames: "Adult" among the game's narrative
    genres (`mobygames_narrative`, 60 games), or the ESRB's "Adults Only" (one of
    them). "Mature" is not a mark: that is DOOM's rating;
  - a tag its uploader gave it (`subject`): `NSFW`, `adult`, `erotica` and ten more
    (13 games, none of them marked);
  - a whole word of its title or its identifier: "sex", "strip poker", "leisure suit"
    and thirty-one more (`ADULT_WORDS`). A word that is part of an innocent one is not
    among them ("tit" is in Titanic), nor one that is mostly innocent ("Penthouse" is
    also a level of RoboMaze II);
  - words of its description, where its uploader wrote what it holds: "sexual
    content", "adults only", "contains nudity" and eleven more (`ADULT_PHRASES`);
  - its identifier, for six games that nothing above tells, found by reading the
    collection's list (`ADULT_IDS`): two made with Penthouse magazine, Infocom's two
    Leather Goddesses of Phobos, and two of JAST's.

  The search the console sends asks the Archive to leave the same games out
  (`NOT_ADULT`), so Most played is still 60 games and a search's 60 are 60. Each row
  that comes back is checked again (one dropped there is in the store's log), and so
  is a game's whole record before anything downloads. Most played is saved only as
  filtered, and a list saved by an older console is not shown. The phone's page says
  "Adult games are left out" under a search that found nothing.

  It goes by marks and words, so it misses an adult game whose record and title say
  nothing: one found so goes in `ADULT_IDS`, and `FILTER` beside it goes up by one.
  That is one reason a console set for children has none of it: it is **closed**
  there, turned on or not, and says why ("A source that is off", above). A console is
  set for children until somebody answers No in the menu
  ([For children](../menu/README.md#for-children)).
  It also leaves out a few games for a mark that is the Archive's, not the console's
  ("Hobbit, The" of 1983 is a spoof marked Adult). A game installed before
  2026-12-06 stays under Installed, to play or remove; removed, it cannot be had again.
- **Installing.** The game's record (`/metadata/ID`) says how the Archive runs it:
  `emulator: dosbox`, a zip that is its C: drive, and `emulator_start`, the program or
  batch file to start (`TrafficD/IAFIX.BAT`). In the 40 most played on 2026-11-26 every
  game but one, a page of links, was so, most of them a few MB. The zip is downloaded
  from `/download/ID/FILE`, checked against its size and MD5 in the record, and
  unpacked into `~/store/archive/games/<id>/emulator/c`, taking nothing outside it.
  That is where the Archive's own emulator keeps a game's drive, and DOSBox runs in
  `~/store/archive/games/<id>`, so a start file that names the path finds it: Tomb
  Raider's `run.bat` mounts its CD from `emulator/c/TOMBENG`. A game the Archive runs
  otherwise is refused, saying so, and so is a start command with anything but a path
  and its words: DOSBox runs it.
- **Starting it.** The menu entry, `~/games/archive-<id>`, starts the console's DOSBox
  with a settings file of its own (`settings()` in `archive.py`), beside `emulator/`:
  - the TV's whole screen, `mount c` on `emulator/c`, the screen cleared of DOSBox's
    own words (`cls`), into the start command's folder, and the command (a batch file
    through `call`). DOSBox finds DOS's file names in any case;
  - **the DOS picture as it is**, each pixel made bigger by OpenGL to the nearest
    (`scaler=none`, `output=openglnb`: `SCREEN` in `gog.py`, for GOG's DOS games too).
    A board's image can name DOSBox settings of its own, read after these
    (`CONSOLE_DOSBOX_CONF`, `BOARD_DOSBOX` in `entries.py`): an Orange Pi 4 Pro's has
    no OpenGL for DOSBox but the processor's, and says `output=surface` (DOOM's demo
    drew 5.6 pictures a second there before, and 35 after).
    DOSBox's own 2x scaler, on unless told, took a fifth of Wolfenstein 3D's frames
    where the processor was short, and OpenGL's smoothing of the undoubled picture
    blurred it ([Wolfenstein 3D's frame rate](#wolfenstein-3ds-frame-rate-2026-11-30));
  - **cycles by the game's year** (its record's `year`, or its `date`): `max` from
    1990 on, and DOSBox's `auto` before (3000 for a game in real mode, `max` once it
    goes into protected mode). Real-mode games of the 1990s were choppy at 3000, and
    many older games run by the speed of the PC they were made for (below);
  - **what the game's own `dosbox.conf` says of its PC and sound**, where its zip has
    one at the top: its cycles (unless just `auto`, the template's), CPU, machine,
    memory, mixer, Sound Blaster, Gravis Ultrasound, PC speaker and DOS memory. Its
    screen, joystick, MIDI, serial ports, network and commands are left out. Digger's
    sets 400 cycles, and DOOM's turns on a Gravis Ultrasound. A Gravis Ultrasound
    turned on with no folder named is pointed at the game's own `ULTRASND` folder
    (with `MIDI` in it), where one is: DOOM's is `C:\DOOM\ULTRASND`, and its Gravis
    choice played no music until DOSBox was told;
  - no joystick (`joysticktype=none`): phones and controllers press keys, and a pad
    DOSBox made a DOS joystick of read as held down. Traffic Department 2192's menu ran
    through its choices by itself with wizardbox's SNES pad plugged in, whose axes
    rested centred; with it off, the game's own setup said "Keyboard Only" and its
    screens held still.
  A game installed before 2026-11-29 keeps the layout and settings it was installed
  with (its zip at the folder's top, `cycles=auto`) until it is removed and installed
  again, and one installed before 2026-11-30 keeps DOSBox's 2x scaler the same way.
- **Phones.** The Archive does not say whether a game is played with a mouse, so the
  entry gives phones the gamepad first, its buttons pressing the keys DOS games most
  use (as GOG's), with the console's touchpad a key away (`"input": ["pad", "mouse",
  "keyboard"]`). The phone's Keyboard types what a game asks for, such as a number to
  choose from its own menu. The menu's line under the card says so in one line (the
  first one was twice the card's width). A game whose own keys the gamepad lacks can
  have a custom gamepad (`menu/pi/gamepads/`): Tetris (1986) has one, with its 7, 9, 8
  and Space.
- **Removing** takes the menu entry and the game's folder, and with it the game's saves.

Checked: `dev/test_archive.py` (31 tests against a stand-in Archive). The page's search
and an install, in WebKit. On wizardbox, 2026-11-26: the real Archive's most played and
a search for "traffic department" listed, and Traffic Department 2192 (the item
`msdos_Traffic_Department_2192_1994`) downloaded with its MD5 matching, installed
through the source's code, and started from the menu on the TV, at its own episode
menu. Not yet: a game played from a phone, and a search from a real phone. How twenty
more ran is below.

What is left out was checked on a Mac against the real Archive on 2026-12-06, and on
no console. Over all 8,945 games, the Archive's search for the console's words and
`is_adult()` on each game's row left out the same 92: the 60 the Archive marks, and 32
by a tag, a word or the list, none of which read as a game that should have stayed.
The source's own code then listed 60 most played with none
of them among the 92 (the four that had been there were Leisure Suit Larry 1 and 5,
Strip Poker Professional and Softporn II), found nothing for "strip poker", "sex",
"softporn", "leather goddesses" and "sakura", one game for "larry" (Loader Larry) and
22 for "poker", and refused to install a game that only its own record marks. The
phone's page, in WebKit and Chrome, listed 60 most played, said "Adult games are left
out" under a search for "strip poker", and found the 22 for "poker". Not checked: what
a search costs a Pi now that each row carries its description (about 1 KB a game over
the collection).

A to Z was checked the same day, on the Mac against the real Archive and on no
console: `dev/demo.py` with the source on, the phone's page driven in WebKit and
Chrome, and the TV's screen run in Godot with scripted keys.
- The list came 3 to 4 s after A to Z was first opened: 8,853 games, none of which
  `is_adult()` tells, in a file of 1.1 MB.
- On the page: 27 letters, 100 games under S and "More games (100 of 1,021 shown)",
  200 after a press, all 65 of Q with no button, and the letter kept on coming back
  from Most played. A second browser opened on the letter the first had left. The
  letters are 30 pixels wide on a phone held sideways and 32 on a small one upright.
- On the TV: right from Most played to A to Z, and through its letters; down to the
  foot of D's first hundred brought the second; three presses left from D were A, and
  one more Most played. Twelve presses right with no wait between them ended on M
  with M's games, and thirty more on #, where the store said the same.
- Before the list had come the TV said it was being fetched, and showed it within ten
  seconds with no key pressed.

Not checked: any of it on a Pi or its TV, a real phone, a gamepad's or a TV remote's
left and right held down, how long the list takes a Pi to fetch and to sort, and a
list a week old being replaced.

### Twenty of the most played, on the TV (2026-11-29)

Twenty games from Most played were installed through the source's own code (all
twenty downloaded with their MD5s matching) and run on wizardbox's TV at 1080p, each
started by the console's session as a menu entry is, with the console's settings as
they are (`cycles=auto`). That was a **Pi 5** (wizardbox's card has been in one since
28 Nov 2026); a Pi 4 has not run them. Keys were pressed with `press.py`'s virtual
keyboard, which is what the phone's gamepad presses, and the mouse with `vpad.Mouse`,
which is what its touchpad moves. No phone and no person played them.

How it was measured: **changes a second** are the screen's page flips (the kernel's
`drm_vblank_event_delivered` trace events), with the game alone on the screen. DOSBox
draws a frame only when the DOS screen changed, so this is how often the game changed
the screen, up to 60. Prince of Persia standing still read 12, its own animation's
rate. **Sound** is a recording made by DOSBox itself (Ctrl+F6) while playing.

| Game | Reaches play | Changes a second in play | Sound | What stops it, or what it needs |
|---|---|---|---|---|
| Prince of Persia (1990) | yes | 12 | yes | |
| Jazz Jackrabbit (1994) | yes | 58, no gap over 50 ms | yes | |
| Pac-Man (1983) | yes | 52 | yes | Space starts it |
| Duke Nukem 3D | yes | 42 | yes | |
| Mortal Kombat (1993) | yes | 49, with some gaps over 50 ms | yes | a digit at a DOS menu, then F1, which is on the touchpad's keyboard and not the gamepad |
| DOOM (1993) | yes | 30 (DOOM's own limit is 35) | yes | a digit at a DOS menu, for its sound card |
| Disney's Aladdin (1994) | yes | 19, with gaps up to 1.2 s | yes | choppy (below). It asks for a word from its manual, and takes Enter |
| Wolfenstein 3D (1992) | yes | 14, with gaps up to 0.6 s | yes | choppy (below) |
| Prehistorik 2 (1993) | yes | 3 to 5 | yes | a digit to start. Whether it is slow or a still scene was not settled: look by eye |
| Scorched Earth (1991) | yes | 31 in its menus | none in its menus | menus by letter (S starts) |
| The Oregon Trail (1990) | yes | | none in its menus | typed: digits and names, on the phone's keyboard |
| Maniac Mansion (1987) | yes | 21 | yes | its pointer moves only with a mouse: the touchpad moved it and chose a kid |
| The Incredible Machine (1992) | first puzzle | | | a mouse game |
| Tetris (1986) | yes | | yes | moved with 7, 9 and 8, which the gamepad has not |
| Digger (1983) | yes, much too fast | | yes | at 3000 cycles the monsters killed the digger within 4 s. The Archive's own `dosbox.conf` for it says 400, which plays at a fair pace |
| Dune II (1992) | its intro | | | Esc did not end the intro, and its menu was not reached |
| Golden Axe (1990) | no | | yes | after a digit (4, VGA), a word from its manual |
| Stunts (1990) | no | | yes | a word from its manual. A wrong one, and the car will not race |
| Bust-A-Move (1997) | no | 59 in its menu | none | a fan-made clone. It chooses and fires with keypad 5, which neither the gamepad nor the phone's keyboard has |
| Tomb Raider (1996) | no: back to the menu at once | | | its `run.bat` mounts its CD from `emulator/c/TOMBENG`, a path in the Archive's own emulator. With `emulator/c` linked to the game's folder, for a test: its launcher, intro and first level, at 37, with sound and no CD music |

What it shows:

- **Real-mode games of the 1990s are choppy.** `cycles=auto` gives a game in real mode
  3000 cycles, a slow 286. Set by hand for a test: Wolfenstein 3D drew 26 changes a
  second at 20000 cycles (45% of a core) or at `max`, Aladdin 39 at `max`. Games in
  protected mode get `max` already: DOOM, Duke Nukem 3D, Jazz Jackrabbit, Mortal Kombat
  and Tomb Raider took 72 to 92% of a core. *Fixed: cycles by year (above).*
- **The Archive's own settings are left out.** 4 of the 22 installed zips carry a
  `dosbox.conf` at the top (Digger, DOOM, Mortal Kombat, Traffic Department 2192): its
  cycles, memory and sound cards (DOOM's turns on a Gravis Ultrasound, which its first
  choice uses). The console's settings file does not read it, so Digger runs at 3000.
  *Fixed: read (above).*
- **Many start at a DOS prompt that wants a digit**, which the gamepad has not: DOOM,
  Mortal Kombat, Golden Axe, Prehistorik 2. The phone's keyboard types it, and the
  card's line now says so.
- **2 of 20 stop at copy protection** that asks for a word from a manual the Archive
  does not offer: Golden Axe and Stunts. Aladdin asks too, and lets Enter through.
  Not fixable here.
- **A game that closes at once says nothing.** Tomb Raider's DOSBox ended with exit
  code 0, and the menu came back with no notice. *Fixed: the drive at `emulator/c`
  (above), and the menu now says "stopped as soon as it started" for any game that
  ends by itself within 5 s, whatever its exit code (`QUICK_END` in `session.py`).*
- Holding Home on a gamepad ended a game (Prehistorik 2) and the menu came back, as for
  any game.

After those fixes, the same evening, on the same TV with the 22 installed games moved
to the new layout by the store's own code (their saves kept): Wolfenstein 3D drew 26
changes a second (was 14), Aladdin 38 (was 19), and Prince of Persia kept its own pace
(13, was 12); Digger ran at its own 400 cycles; DOOM's Gravis choice loaded its MIDI
driver and played with sound throughout; Tomb Raider started from the menu at its own
launcher; Tetris answered 7, 9, 8 and Space; a game that ended at once brought the menu
back with the notice; and the card's line fitted (a GOG game's, still the old long one,
ends in "…": `launcher.gd` now cuts a line too long for the card). Not fixed: Bust-A-Move
fires with neither keypad 5 (with Num Lock on or off), Enter nor Space, though keypad
keys reach DOSBox (DOOM's prompt took keypad 2); its Fire key is not known. Mortal
Kombat sets its keys in its own setup (F10), so it has no custom gamepad. Prehistorik
2's pace and Tomb Raider's missing CD music are as they were. Not checked at `max`:
whether a game of 1990 to 1992 that times itself by the processor now runs too fast
(The Incredible Machine and Scorched Earth were not played far enough to tell).

### Wolfenstein 3D's frame rate (2026-11-30)

Downloaded afresh through the store's own code on wizardbox (a Pi 5, at 1080p) and
started from the menu, Wolfenstein 3D drew **60 frames a second, every second**:
turning on the spot (Left held) and walking in a circle (Up and Left), at the game's
own view size and at its largest (Change View, all the way up). 60 is the TV's limit;
the game's is 70. DOSBox took 85 to 91% of a core, since `max` takes what it gets, and
the processor stayed at 2.4 GHz and 47 to 50 °C, never throttled.

Measured as above (page flips), over 10 s of play reached through the game's menus with
`press.py`. Not in the demo: Wolfenstein 3D plays its demos at a fixed pace, so a demo
reads 21 or 22 frames a second whatever DOSBox is given. The 14 and 26 above were in
play with long gaps, not turning.

What 50 needs: DOSBox held to a share of a core (`cycles=max 30%`, and 20% at the game's own view), turning:

| | DOSBox's 2x scaler (until today) | The picture as it is (now) |
|---|---|---|
| Largest view, DOSBox at 28% of a core | 47.7 | 59.2 |
| Game's own view, DOSBox at 18% of a core | 31.8 | 43.2 |

So 50 at the largest view now takes under a third of a Pi 5's core. At 1.5 GHz, the
lowest the Pi 5's processor goes, it drew 60 at the largest view even with the 2x
scaler.

**On a Pi 4** (wizardbox's card moved into a Pi 4 Model B Rev 1.2 at 1.5 GHz, the same
day, on Wi-Fi), downloaded afresh and started from the menu in the same way:

| Play, 10 s | Game's own view | Largest view |
|---|---|---|
| Turning on the spot | 60.2 | 60.1 |
| Walking in a circle | 60.2 | 59.5 |
| Turning and firing, easiest level | | 60.2 |
| Turning and firing, "Bring 'em on!", guards shooting until the player died | | 58 to 60 each second until the death |

DOSBox took 85 to 91% of the core; the processor stayed at 1.5 GHz and under 55 °C,
never throttled. Its sound, recorded by DOSBox (Ctrl+F6) over 11 s of play, had sound
in 82% of it. Not tried: the SD image, which has not been on a Pi. It carries the same
store code, and its Get Games has no Internet Archive and no DOSBox until
`setup-archive.sh`, which installs the same DOSBox from Debian.

### DOSBox-X against the console's DOSBox (2026-11-30)

The console's DOSBox 0.74 has no recompiler on ARM64: it interprets every DOS
instruction. DOSBox-X 2025.02.01, in Debian too, has one (`core=dynamic_rec`). Its
packages were unpacked into a folder on wizardbox (a Pi 4 at 1.5 GHz, never
throttled) and not installed, and each DOSBox ran DOOM's own benchmark
(`DOOM.EXE -timedemo demo3`, 3,863 game tics; frames a second are tics × 35 ÷ real
tics) from a menu entry, full screen on the TV, with the console's settings
(`cycles=max`, `scaler=none`, `output=openglnb`). Both drew through Xwayland.

| | DOSBox 0.74 | DOSBox-X, `dynamic_rec` |
|---|---|---|
| No sound | 21.5 | 35.2 and 35.4 |
| Sound Blaster 16 | 20.6 | 32.9 |

So DOSBox-X ran DOOM 1.6 times as fast. Off the screen (SDL's dummy driver, the menu
running beside it), DOSBox-X's own interpreter (`core=normal`) was slower than 0.74's:
17.7 frames a second against 20.6, and its recompiler 38.6. Not checked: whether
DOSBox-X's `core=auto` picks the recompiler on ARM64 (the test named it); the
recompiler leaves 386 paging to the interpreter (Windows 95 and some DOS extenders),
so a game that turns paging on is slower than on 0.74; and the sound was played to the
TV's output with nobody listening.

The same evening, `core=auto` was found to pick the recompiler (DOOM's benchmark off
the screen: 3,505 real tics against 3,504 with it named), so the games' settings need
no change for it. Six installed games were then played in each DOSBox on the same
Pi 4 and TV, each from a menu entry with the store's settings as a fresh install now
writes them (`openglnb`, no scaler; the store's own files left alone), reached through
their menus with `press.py` and measured over 10 s of play as above (page flips;
DOSBox-X too draws only when the DOS screen changes: 8.7 a second at a still prompt,
its cursor blinking). Sound is a copy of what each DOSBox sent to the TV, through an
ALSA `file` device (`AUDIODEV`), at different moments of the same scene:

| Game, holding | DOSBox 0.74 | DOSBox-X | Sound, DOSBox-X against 0.74 |
|---|---|---|---|
| DOOM (Gravis Ultrasound), turning | 22.0 | 34.1 | music throughout; 7.5 dB quieter |
| Duke Nukem 3D, turning | 20.0 | 46.3 | throughout; 4.3 dB quieter |
| Tomb Raider, Lara's Home, turning | 12.5 | 30.3 | as 0.74's in play; its films are not (below) |
| Aladdin, running | 46.7 | 47.9 | about the same |
| Wolfenstein 3D, turning | 60.2 | 60.2 | 2.5 dB quieter |
| Tyrian 2000 (GOG's settings), flying | 35.1 | **23.4** | 2.7 dB quieter |

What would have to change, or be settled, before the console used it:

- **It does not quit when the console asks.** Sent the signal that Home sends, DOSBox-X
  asks "Are you sure to quit anyway now? y/n" on a terminal nobody sees, with the game
  frozen, until the session kills it 3 s later. `quit warning=false` in `[dosbox]`
  fixes it: it then closed in 0.4 to 0.5 s, as 0.74 does.
- **`Z:\` holds no commands.** DOSBox-X keeps MOUNT and the rest in `Z:\SYSTEM` and
  other folders of Z:, and no setting puts them back. Tomb Raider's own `run.bat` runs
  `z:\mount` for its CD: "Bad command or filename", the game ended at once and the
  menu said so. With the line made a plain `mount` it started. It was the only one of
  the 25 DOS games installed on wizardbox (22 from the Archive, 3 from GOG) to name
  `z:\`.
- **Tomb Raider's films crawl.** In DOSBox-X its films played at about a quarter of
  their speed, with DOSBox-X at 20% of a core, waiting, and Esc did not end them. Its
  opening film's sound was a full-scale buzz (samples stuck at -32768 and 0); Lara's
  Home's film had sound of a normal level. Its title, its demo and its play were
  right.
- **Tyrian 2000 is slower.** GOG's settings say `cycles=auto`, which DOSBox-X turned to
  `max` by itself ("switched to max cycles", its log), yet it drew 23 frames a second
  (a third of 70) where 0.74 drew 35 (half), at 66 to 69% of a core. The recompiler
  named outright changed nothing (23.5). Not found why.
- **It is quieter**, by 1 to 7.5 dB in these six, most with music.

The tools are in `~/dosbox-x-test` on wizardbox (`mk.py` makes the entries, `go.sh`
starts the next one, `meas.sh` measures), with DOSBox-X unpacked there and not
installed. Not tried: DOSBox-X's sound settings for Tomb Raider's films, why Tyrian is
slower, and DOSBox Staging, which has no ARM64 build of its own for Linux.

**Nothing of it is on the image**: `os-image/check.sh` fails an image with
`~/store/archive`, an `archive-` menu entry, or `"archive": true` in `config.json`.

## From a computer

A console takes games sent from a computer on its network: ROMs, GOG's installers, and
games made for the console. Nobody signs in to a service. The owner of a game brings
the file, and the console does the rest. It is not one of Get Games' sources, and Get
Games need not be open: the receiver runs for as long as the console's session does.

| The page, in a browser | Putting a ROM in, the first time |
|---|---|
| ![the page](docs/portal-page.png) | ![fetching RetroArch](docs/portal-progress.png) |

The pictures are of the page in Chromium on a Mac, against the receiver running on the
Mac (`dev/try_portal.py`).

[desktop/README.md](../desktop/README.md) has the programs for a desktop: an app for
macOS, an installer for Omarchy, and a sender for a terminal. All three use the page or
the calls below, and a browser alone is enough.

### What it takes

| Sent | Becomes | Played with |
|---|---|---|
| A ROM for the NES, Super Nintendo, Game Boy, Game Boy Color, Game Boy Advance, Genesis, Master System or Game Gear, by its ending (`.nes`, `.sfc`, `.smc`, `.gb`, `.gbc`, `.gba`, `.gen`, `.smd`, `.sms`, `.gg`; a `.md` or `.bin` only if it names itself a Genesis ROM), alone or in a zip | `rom-<system>-<name>` in `~/games`, started in RetroArch with the system's core | gamepads, or phones as gamepads (`"input": ["pad"]`) |
| One of GOG's installers: the `.exe` with its `.bin` parts, or a Linux `.sh` | `gog-<id>`, exactly what the GOG source makes of the same installer ("GOG", above), through `Gog.install_file` | as that game is from the GOG source |
| A game made for the console: a folder with a `game.json` at its top, or a zip of one | `sent-<name>` | as its `game.json` says |

A picture with a ROM's name beside it (`Racer.png` with `Racer.sfc`) is its cover. A
ROM's title is its file's name without the bracketed parts. What the console has no
use for is named on the page with the reason, and thrown away: a Windows-only GOG
game, a file that is no installer, a console game the menu could not start.

Nothing here signs in to GOG, so GOG's terms on its API are not in question as they are
for the GOG source: the installer is a file its owner downloaded from their own
library. It needs the same programs (innoextract, and ScummVM or DOSBox), which the
console fetches the first time one arrives, with `setup-portal.sh gog`. That runs
`setup-gog.sh` and then puts the GOG source back to off or on as it was.

### RetroArch

The first ROM has the console fetch RetroArch and five cores from Debian's archive
(`setup-portal.sh roms`): `retroarch`, `libretro-nestopia`, `libretro-snes9x`,
`libretro-gambatte`, `libretro-mgba` and `libretro-genesisplusgx`, without what they
recommend, about 230 MB installed. Then libretro's gamepad profiles, at one commit and
checked against its sum, into `~/store/runtimes/retroarch-profiles`. None of it is on
the image. The packages are installed as root through `sudo`, which `pi` has with no
password on the image; where it has not, the page says the programs could not be
fetched and `sh ~/games/get-games/setup-portal.sh roms` at the console does it.

Each ROM's entry starts `run.sh`, which starts RetroArch full screen with the core and
the console's settings (`portal/roms.py` writes `~/store/roms/retroarch.cfg` each time
a ROM is put in). Saves and save states are in `~/store/roms`. RetroArch's own menu is
kept out of reach, since a phone has no way back out of it: Home, held, ends the game
as it does any other. A game made for Europe's TVs runs at 50 frames a second, as it
did on its own console.

RetroArch reads a gamepad's buttons by place, so a Super Nintendo game's B is the
bottom button, where an Xbox pad has A. The console's standard gamepad for phones has
an Xbox pad's letters and no L and R, so a phone opens on a gamepad with the system's
own buttons in its place: five layouts for the eight systems, in
`menu/pi/gamepads/rom-*.json`, each for the family of entries its systems have here
(`rom-snes-*`) and marked as the one to open on
([Custom gamepads](../menu/README.md#custom-gamepads)). Gamepads, at the top of the
phone's page, changes to the standard one. On the Super Nintendo's it is at the foot,
with the page's other menu buttons, so that L and R are at the phone's top edge.

| Layout | For | Buttons |
|---|---|---|
| Super Nintendo | `rom-snes-*` | B, A, Y, X, L, R, Start, Select |
| B and A | `rom-nes-*`, `rom-gb-*`, `rom-gbc-*` | B, A, Start, Select |
| Game Boy Advance | `rom-gba-*` | B, A, L, R, Start, Select |
| Genesis | `rom-genesis-*` | A, B, C, X, Y, Z, Start, Mode |
| 1 and 2 | `rom-sms-*`, `rom-gg-*` | 1, 2, Start |

### Trust

Any computer on the network can open the page. Only one that has typed the console's
code can send:

- The page asks the console for a code. The TV shows six digits for two minutes, with
  the name the computer gave, and the computer's user types them. No code is shown
  while a game is on the TV.
- Five wrong tries from an address and it waits a minute. An address may ask for a
  code once every two seconds.
- The console gives the computer a token and keeps only what it hashes to (SHA-256),
  in `~/.config/console/computers.json`, readable by `pi` alone. The page keeps the
  token in the browser's storage for that address; the terminal's sender in
  `~/.config/open-game-console/send.json`.
- A page on another site cannot send from a trusted computer's browser: every call
  that changes anything must be `application/json`, the token goes in a header
  (`X-Console-Computer`) that no other site can set, there is no CORS, and a request
  whose `Host` is not an address, a bare name or a `.local` name is refused.
- The page has "Forget this computer". A factory reset forgets them all.

It is plain `http` on the home network, like every page the console serves. Someone
who can read the network's traffic can read a token. A game's own program can do
anything `pi` can, and `pi` may run anything as root, so a trusted computer is trusted
with the console.

### How a game arrives

The receiver is `portal/receiver.py`, on port 4263. `session.py` starts it beside the
menu and starts it again if it ends; it stops for a factory reset. It tells the network
it is there as `_ogconsole._tcp` through Avahi, if Python's D-Bus module is installed.
It answers on IPv4 and IPv6 alike, since a console's `.local` name gives a computer
both.

```
GET  /                         the page (index.html, in the console's theme)
GET  /send.py                  the sender for a terminal
GET  /api/state                the console, what it takes, and for a trusted computer
                               its games, what is arriving and what is being put in
POST /api/pair/start           {"name"} -> {"pairing", "seconds"}: the TV shows a code
POST /api/pair/finish          {"pairing", "code"} -> {"token", "computer"}
POST /api/pair/stop            {"pairing"}: the code leaves the TV
POST /api/batches              {"files": [{"name", "size"}]} -> the batch
PUT  /api/batches/<id>/<n>?offset=N    the next piece of file n
GET  /api/batches/<id>         how much of each file has arrived
POST /api/batches/<id>/done    every file is in: sort the batch and put it in
POST /api/batches/<id>/cancel
POST /api/remove               {"entry"}: a game a computer sent
POST /api/jobs/again           {"job"}: try once more
POST /api/jobs/dismiss         {"job"}, or none for all that are finished
POST /api/unpair
```

- What is dropped together is one batch. The console refuses it before a byte is sent
  if it would leave the card with less than 1 GB free, counting an installer or a zip
  three times, since it is unpacked beside itself.
- A file goes in pieces of 8 MB. A piece sent at the wrong place is answered with 409
  and how much of the file the console has, so a link that drops goes on from there,
  and so does a page that was closed and is given the same files again. A batch is
  kept in `~/store/sent/inbox/<batch>` until it is put in or cancelled, and one that
  nobody finishes is forgotten after a day.
- When a batch is whole, `portal/kinds.py` sorts its files into things to put in, and
  each is a job: `portal/portal.py` does one at a time, and none while a game is on
  the TV. What is sent then waits for the game to end.
- A job says what it is doing, what is in hand, how far that is and how far the whole
  is, on the page and on the TV. For the minutes RetroArch takes to arrive,
  `setup-portal.sh` prints a line for each stage (`@shares`, `@progress`) and passes
  on apt's own status lines, and `Progress` in `receiver.py` reads them.
- What a computer sent is listed in `~/store/sent/sent.json`. A computer can remove
  only those.

The receiver tells the menu what to show in `$XDG_RUNTIME_DIR/console-portal.json`: a
code and whose it is, a game that has just arrived (the menu reads its games again),
and what is being put in with its progress, which the menu shows across the top
([menu/README.md](../menu/README.md#send-from-a-computer)). The menu tells the
receiver nothing.

A factory reset erases the games sent, their saves, RetroArch's settings and the
computers trusted, and keeps the programs fetched (`menu/pi/reset.py`).

### Try it without a console

```sh
python3 store/dev/try_portal.py            # the receiver, at http://localhost:14263
python3 store/dev/try_portal.py --slow     # fetching RetroArch takes long enough to watch
python3 store/dev/try_portal.py --playing  # as if a game were on the TV
```

It keeps everything in a scratch folder, its TV code is always 482913, and RetroArch,
its cores and the set-up script are stand-ins. It prints what the menu would be told.
`dev/test_portal.py` has the tests: `cd store && python3 -m unittest dev.test_portal`.

### What was checked, and where

On a Mac, on 2026-12-05:

- The tests pass (33, with stand-ins for RetroArch, innoextract, GOG's pages and the
  set-up script): pairing and its limits, pieces and going on after a drop, each kind
  of game, the queue while a game plays, a restart with a batch part-way, room on the
  card, removal, and the terminal's sender end to end.
- The page, in Chromium and in WebKit against `try_portal.py`: pairing, a wrong code,
  files and a folder chosen, the two bars of progress through a slow fetch, a piece
  dropped on the way and a 30 MB file arriving whole all the same, removal, a narrow
  window. A code leaves the TV on "Not now" in both, and when the page goes to another
  address. When the page is closed it left in Chromium and not in Playwright's WebKit,
  so in Safari a code may stay its two minutes.
- The menu on the Mac beside it: the code over the games list, the Send from a
  computer screen, the line of progress, and the game in the list as it arrived.

On a Raspberry Pi 5 with 4 GB, the same day: release 0.3.5 with these files copied
over it, on Wi-Fi, its TV at 1080p. Four Super Nintendo ROMs of its owner's were sent
from a Mac. What follows was read from screenshots, logs and scripted presses, with
nobody at the TV. Its owner then started one of the four from a phone, on the menu's
remote, and left it with Home held 32 seconds later: the one time a person has had it
in hand.

- **The receiver** started with the session, was listed by the Mac's
  `dns-sd -B _ogconsole._tcp`, and was started again two seconds after it was stopped.
- **The first ROM**, from the terminal's sender: the code showed on the TV over the
  games list, was typed at the Mac, and the game was in the menu 112 seconds after the
  code was asked for. The file took under a second. The rest was `setup-portal.sh roms`
  on that Wi-Fi: a second for the list of programs, 58 downloading 34 packages (one of
  114 MB), 48 installing them, a second for the gamepad profiles. So the shares of the
  wait given to each stage (`@shares 4 55 35 6`) were near enough. The TV's top line
  and the sender said the step, the package in hand and both percentages throughout.
- **More**: two sent together were in the menu 2.1 seconds later, with no code asked
  of a computer already trusted. A fourth went through the page in Chromium, as a
  second computer with a code of its own.
- **RetroArch**: two of the four were started from the menu, and drew full screen
  under `cage`, the game's 4:3 picture in the middle of the TV. RetroArch's own
  counter read 60.0 frames a second for one, on its title screen and in a race, and
  50 for the other, a European game. Sampled for three minutes the first took a tenth
  of one core, the driver held 48 to 52 buffers and the sound's stream to the TV stayed
  open; 17 minutes in it still held 137 MB. Both games need a chip their cartridges
  carried. A save was written to `~/store/roms/saves`. The other two were not started.
- **Controls**: a gamepad made by `press.py` (the one a phone is) and the console's
  page for phones in Chromium both played. A phone
  opened on the Super Nintendo gamepad with no question, its Start and D-pad worked the
  games' menus, and it kept its seat between visits. L and R were checked by number
  only: RetroArch gives that pad's buttons the numbers the console's profile has.
  Home, held on either, ended the game in under half a second, the menu came back, and
  the phone's page went back to the remote.

Three faults showed only there, and are mended:

- A session stopped with a game running left its mark behind
  (`console-game-running`), so the receiver took a game to be on the TV for good and
  gave no computer a code. `session.py` now clears it as it starts.
- The receiver answered on IPv4 only, and the console's name gives both kinds of
  address.
- "Push B", said one game, and the phone's button in that place was marked A: the
  layouts above.

Not checked:

- **A Pi 4**, where the frame rates above are unknown.
- **Any system but the Super Nintendo.** No ROM for the other seven has been sent to a
  console, their cores have not been started, and their four gamepads have pressed
  buttons in a browser only, on a Mac. What each presses is from the cores' own lists
  of buttons.
- **A person playing**, past the owner's half minute: how the phone's gamepad suited
  the game and how it sounded are not written down. No controller has been in a hand,
  and no file dragged from a file manager onto the page. The tests choose files as a
  file input does, and drop them from a script.
- **A real controller.** An Xbox 360 pad is known by the console's own profile.
  Another make is known by libretro's, in which the button for RetroArch's own menu
  may still open it.
- **A TV that cuts off its edges**: RetroArch is not told the margin
  (`CONSOLE_SAFE_AREA`), so a game's picture is cut with the rest.
- A real GOG installer. The tests use made-up ones, and the route into the GOG
  source's installer is the tested one.
- A factory reset of a console with games sent to it, and `setup-portal.sh` where `pi`
  has no `sudo` without a password: both in the tests only.

## Signing in to itch.io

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
| `archive.id` | In place of `itch`, for a game from the Internet Archive: its item's identifier (`msdos_DOOM_1993`, from `archive.org/details/ID`). Such an entry has a `title`, an optional `controls` line and `tested_on`, and nothing else: the source installs and starts the game as it does any other, and gives it its badge and that line. A console from before 2026-12-07 leaves the entry out, with `"itch" is missing` in its log. |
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
kept out of git, and published as a file of this repo's release
[box64-0.4.4-rpi4](https://github.com/normand1/open-game-console/releases/tag/box64-0.4.4-rpi4)
on GitHub (3 Dec 2026), which `os-image/build.sh` fetches it from
(`os-image/build.sh --parts` for the parts alone). It holds the folder the tree gives:
`box64`, `box64.box64rc`, `x86lib`, `x64lib`, `runtime.json` and Box64's `LICENSE`.

The two library folders are Box64's own, byte for byte as its source has them at
v0.4.4: other people's builds of libstdc++, libgcc_s, OpenSSL, mbed TLS, libpng, zlib
and libunwind, each under its own licence. The release has every licence's text in a
file beside the archive, a console carries the same texts
(`menu/pi/launcher/licences/`), and [menu/LICENCES.md](../menu/LICENCES.md) says which
package each library was built in and where its source is. Each GCC library was
traced to its package, by the name in the file or by finding the same bytes in a
Debian or Ubuntu package. For one, the 64-bit `libstdc++.so.5`, the file names a
Mageia 9 build whose source package was not found. A new archive is a new release:
publish it with those texts, and point `BOX64_URL` in `os-image/build.sh` at it.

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
                            +-- hub.py: the sources, itch.io (store.py), PortMaster (portmaster.py),
                            |           Motion Tracking (motion.py, and tracker.py for the
                            |           hand tracker), and GOG (gog.py) and the Internet
                            |           Archive (archive.py), where config.json turns them
                            |           on, or a phone has
                            +-- web server on port 8080
                                  /            the phones' page
                                  /api/state   a source's state: who is signed in, the sections,
                                               the one chosen (?source= for the choice of sources),
                                               and the game the menu opened Get Games on (show)
                                  /api/shelf   one section's games, as both screens draw them
                                               (filter: its choice, "s", or "s:200" for more)
                                  /api/source  the source opened on a phone or the TV
                                  /api/turn-on a source that is off, turned on from a phone
                                  /api/owned   itch.io: the account's own games
                                               (POST /api/owned/again asks itch.io again)
                                  /api/section the section, and free or paid, chosen on a phone
                                  /api/search  a source's search (the Internet Archive's)
                                  /api/lists   Motion Tracking: a list of games added or taken away
                                  /api/...     install, update, cancel, remove, sign in, leave
```

- **It is a game, as far as the menu knows.** `pi/game.json` is an ordinary menu entry.
  The menu knows two things more of it: its place in the games list, and that it has a
  page for each game it installed
  ([A game's page, from the menu](#a-games-page-from-the-menu)).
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
  libraries and Unity's `_Data` folders are passed over, and of programs side by side
  whose names differ only in a version number (Forsworn's 1.2 and 1.3), all but the
  newest. An x86 one runs through the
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
~/games/gog-<id>/      a menu entry for each game installed from GOG
~/store/gog/           GOG's sign-in (auth.json), the account's games (library.json),
                       and the games themselves, in games/
~/games/archive-<id>/  a menu entry for each game installed from the Internet Archive
~/store/archive/       its most played (popular.json), every game it lists, for A to Z
                       (all.json), and its games, in games/
~/.local/share/PortMaster/  the stand-in for PortMaster's control folder (pi/portmaster)
~/store/butler/        butler, by version, and "current"
~/store/butler.db      butler's database: the sign-in, what is installed
~/store/installs/      the games' files
~/store/runtimes/      what this console can run
~/store/covers/        the cards' pictures
~/store/shipped/       for each install, the files it came with (see "Updates")
~/store/config.json    optional: "oauth_client_id", "index_url", "gog" (setup-gog.sh),
                       "archive" (setup-archive.sh): a phone that turns one of those
                       sources on has its script run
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
python3 -m unittest discover -s dev -v     # 152 tests, about two minutes, nothing reaches itch.io, PortMaster, GOG or the Archive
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
a refusal. The demo lists GOG and the Internet Archive as off, as a new console does,
and turning one on would run its script on this machine: name a program in
`STORE_SETUP` to run in the script's place (it is given the script's name, and ends 0
for "it worked").

On the Pi:

| | |
|---|---|
| `dev/probe.py` | Asks the real butler the questions that need no account. Run it after moving to a newer butler. |
| `dev/offscreen.sh` | The store and its TV screen on a display that exists only in memory, beside the menu, with the stand-in: installs both games from an older list, updates one, and has the other's update refused for room. Screenshots and costs, and the TV is left alone. Its files are in `/var/tmp`: `/tmp` on the Pi is in memory, with less room than an install must leave. |
| `dev/ontv.sh` | Starts it from the menu on the real TV, presses its keys, goes back. **Takes the TV.** |
| `dev/screen_keys.gd` | (On the Mac.) The TV's screen in a window against `dev/demo.py`, with a list of keys to press, pictures to save and the screen's own section, choice and list printed. How A to Z's left and right were checked. Its head has the command. |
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
- **Search at itch.io and PortMaster.** Only the Internet Archive's source searches.
  At itch.io only the index and the account's own games are shown: most of itch.io is
  Windows-only, which did not run well here.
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
