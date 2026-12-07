# Lists of games

Get Games' Motion Tracking reads its games from lists of them, and this is the standard
a list keeps to. A list is an RSS feed: each item is a game made for the console, and
its enclosure is the game's zip. A console reads the console's own list, which this
folder builds, and any other list its owner adds by its address. Anybody can publish a
list of their games, anywhere on the web that serves https, and give its address to
the people who want them.

- [The format](#the-format): an example, the fields, and what a console refuses
- [Versions](#versions): how a console knows that a game has an update
- [Making a list of your own](#making-a-list-of-your-own)
- [The console's own list](#the-consoles-own-list): adding a game or a new version, and
  publishing it
- [What a console does with a list](#what-a-console-does-with-a-list)
- [What has been checked](#what-has-been-checked)

## The format

RSS 2.0, with a namespace of the console's own for what RSS has no word for:
`https://opengameconsole.org/feeds/1`, written `console:` below. A game:

```xml
<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0" xmlns:console="https://opengameconsole.org/feeds/1"
     xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:media="http://search.yahoo.com/mrss/">
  <channel>
    <title>Robin's games</title>
    <link>https://example.com/</link>
    <description>Games I made for the Open Game Console.</description>
    <item>
      <title>Snake</title>
      <link>https://example.com/snake</link>
      <description>A snake that grows. Played with a gamepad, or a phone as one.</description>
      <dc:creator>Robin</dc:creator>
      <guid isPermaLink="false">snake@1.2.0</guid>
      <pubDate>Sun, 06 Dec 2026 00:00:00 +0000</pubDate>
      <enclosure url="https://example.com/files/snake-1.2.0.zip" length="1048576" type="application/zip"/>
      <media:thumbnail url="https://example.com/files/snake.png"/>
      <console:id>snake</console:id>
      <console:version>1.2.0</console:version>
      <console:sha256>9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08</console:sha256>
      <console:input>pad</console:input>
      <console:controls>D-pad turns. Start pauses</console:controls>
    </item>
  </channel>
</rss>
```

The list, `<channel>`:

| Field | |
|---|---|
| `<title>` | Needed. The list's name, as a console shows it: in the list of lists, and as a section of its own when a console reads more than one list. Up to 60 letters are shown. |
| `<link>`, `<description>` | The list's own page, and a line about it. |

A game, `<item>`:

| Field | |
|---|---|
| `<console:id>` | Needed. Lower-case letters, digits and dashes: `snake`. The same game keeps the same id in every version. |
| `<console:version>` | Needed. The version this item is of ([Versions](#versions)). |
| `<enclosure>` | Needed. The game's zip: `url` (https), `length` (its size in bytes, exactly) and `type="application/zip"`. |
| `<console:sha256>` | Needed. The zip's SHA-256, in hex: `shasum -a 256 FILE` on a Mac, `sha256sum FILE` on Linux. A download that differs is refused. |
| `<title>` | Needed. The game's name. Up to 80 letters. |
| `<console:input>` | How the game is played: any of `phones`, `pad`, `keyboard`, `mouse` and `hands`, with spaces between, as in its `game.json` ([Add a game](../menu/README.md#add-a-game)). |
| `<console:tracker>` | For a game played with the camera: the oldest version of the hand tracker ([Open Game Console Motion](https://github.com/normand1/open-game-console-motion)) it runs with, as `0.3.0`. A console fetches the tracker before such a game, the first time. Left out, the game needs none. |
| `<dc:creator>` | Who made it, shown as "by Robin". |
| `<description>` | What it is. Plain words: any tags are taken out. Up to 400 letters are shown. |
| `<console:controls>` | A short line on how it is played, shown under the description. |
| `<link>` | The game's page, for a player who wants to know more. |
| `<media:thumbnail url>` | Its picture, a PNG or JPEG at https, square or nearly. |
| `<guid isPermaLink="false">`, `<pubDate>` | For feed readers: `id@version` and the day it came out. A console reads neither. |

A list may hold several items of one game, one for each version, as a feed of releases
does: a console takes the one with the highest version and leaves the rest.

A console leaves out an item with a needed field missing or wrong, and says why in its
log, and reads the others. It refuses a whole list that is not RSS, that declares a
DOCTYPE or entities of its own, that is over 4 MB, or that has no title. Only the first
2,000 items are read, and a zip may be up to 8 GB.

**The zip** is the game's folder as the console's menu takes one
([Add a game](../menu/README.md#add-a-game)): a `game.json` with its `command`, at the
top of the zip or in the one folder it holds. A console refuses a zip with a link in
it, a path out of its folder, more than 20,000 files, or more than 2 GB unpacked. Its
`game.json` may say `"version"`: if it does, it must be the list's version, or the
game is not installed.

## Versions

A version is one to four whole numbers with dots between: `2`, `0.3`, `1.10.2`,
`2026.12.6`. Nothing else: no `v` in front, no `-beta`, no spaces.

Two versions are compared number by number, from the left, and a missing number counts
as 0. So `1.10` is newer than `1.9`, `2` is newer than `1.99.99`, and `1.2` is the same
version as `1.2.0`.

**A console offers an update when the list's version of a game is higher than the
version it has installed, and at no other time.** A list that names a lower version,
or the same version with another file, changes nothing on a console that has the game.
So:

- Every new build of a game is a new version, higher than the last, with a zip of its
  own at an address of its own.
- Never replace the file at an address a list has named. Consoles check every
  download against the list's SHA-256, and one that already has the game would not
  know to fetch it again anyway.
- A game's version in the list and in its zip's `game.json` (if it says one) are the
  same. A release's tag on GitHub (`v1.2.0`) is the version with a `v` in front, which
  is what `build.py --latest` reads.

Each installed game's `game.json` keeps a note of where it came from: the list's
address, its id and version, the zip's address and SHA-256 (`"store"`). That note is
how the console knows which version it has. A game installed by Get Games before its
lists had versions (console 0.3.8 and before) has no version in its note: a console
takes the list's version for it when the zip it installed is the list's (by SHA-256),
and counts it as older than any version otherwise.

## Making a list of your own

1. Make each game's zip ([Add a game](../menu/README.md#add-a-game) has the folder, and
   the [skill for making a game](../skills/open-game-console/SKILL.md) how to pack a
   Godot game), and put it anywhere that serves it at a fixed https address: a release
   on GitHub, or a web server of your own. Not itch.io: its download addresses
   expire.
2. Write the list as above, one item for each game, and serve it at an https address
   too. A file in a GitHub repo served by GitHub Pages does well.
3. Give its address to the people who want your games. On the console, in Get Games,
   Motion Tracking, a phone the TV's code has trusted opens Lists, types the address,
   and adds it. Its games then show beside the console's own, in a section with your
   list's name.
4. For a new version: a new zip at a new address, and the item's `console:version`,
   `enclosure` and `console:sha256` changed to it (or a new item beside the old one).
   Consoles fetch the list each time Get Games opens, and offer the update.

A list a console's owner adds is not checked by anybody but its maker: its games show
as Not tested on every console, and Get Games says so as the list is added. Only the
console's own list carries tests, and so badges.

`store/dev/fake_tracker.py` has `feed()`, which writes a list from a few dicts, and the
store's own reader (`store/pi/backend/feeds.py`) will read one and say what it left
out and why:

```sh
cd store/pi/backend
python3 -c 'import feeds, sys; f = feeds.parse(open(sys.argv[1], "rb").read(), print); print(len(f["games"]), "games")' LIST.xml
```

## The console's own list

The games made for the console by its own makers, which every console reads first. It
is built from this folder and served by the website, signed:

| | |
|---|---|
| `motion-tracking.toml` | What the list says of itself: its title, description, page, and the address it is served at. |
| `motion-tracking/<id>.toml` | One game each: what its card shows, its repo on GitHub, the hand tracker it needs, its tests (`[[tested_on]]`, as in [tested-games](../tested-games/README.md)), and its `[release]`: the version, the day, the zip's address, SHA-256 and size. |
| `build.py` | Writes the list to `store/index/motion-tracking.xml`, the copy that ships with the store. `--check` fails while that file is not what these make (the store's tests run it). |
| `publish.sh --to DIR` | Builds and checks it, signs it with the release key, checks the signature, and copies the list and its `.sig` into `DIR`. |

**A new version of a game.** Make the release on the game's own repo, tagged `v` and
the version, with its zip (`<id>-<version>.zip`) attached, and the zip's `game.json`
saying the same version. Then:

```sh
python3 feeds/build.py --latest            # which games have a newer release than the list
python3 feeds/build.py --latest --write    # downloads each, checks its game.json, writes [release]
python3 feeds/build.py                     # the copy that ships with the store
```

**A new game**: a file in `motion-tracking/` like the others, named by its id, with its
`[release]` written by hand the first time: the version, the day, the zip's address in
its release, its SHA-256 (`shasum -a 256`) and its size in bytes (`stat -f %z` on a
Mac). Then `build.py`. From then on `--latest --write` keeps it up to date.

**Publishing it.** The list is served at
`https://opengameconsole.org/feeds/motion-tracking.xml` by the website (its own repo),
which copies it with this folder's `publish.sh`: `npm run feeds` there, then deploy.
The signature is made with the Mac's release key
(`~/.config/open-game-console/release_ed25519`, or `RELEASE_KEY`) for the namespace
`open-game-console-feed`, and checked by consoles against
[menu/pi/release-signers](../menu/pi/release-signers), as the release itself is. A
console that fetches the list unsigned, or signed by another key or for another
namespace, shows the copy it saved last, or else the one it shipped with, and says so.

The copy that ships (`store/index/motion-tracking.xml`) is what a console shows when
it cannot fetch the list at all, and while the address answers 404, with nothing said:
so a game added here and released with the console is listed before the website has
it. Commit the built file with the TOML that made it.

## What a console does with a list

Get Games' `store/pi/backend/motion.py` is the source; [its part of the store's
README](../store/README.md#motion-tracking) has the rest.

- **When.** Each time Get Games opens, every list is fetched again, in the
  background: the copies saved last time show meanwhile. A list that cannot be
  fetched shows the copy saved last, and the console says so above its games.
- **Where it keeps them.** The lists a console's owner added in
  `~/store/motion/lists.json` (up to 20), and the copy of each fetched last in
  `~/store/motion/lists/`. A factory reset erases both.
- **Which game is which.** A game is its list and its id. The console's own list's
  games are installed to `~/games/motion-<id>`, and a game of another list to
  `~/games/motion-<key>-<id>`, where the key is the first eight hex digits of the
  SHA-256 of the list's address: two lists may each have a `snake`.
- **Taking a list away** leaves the games installed from it in the menu, and in
  Get Games' Installed, to play and remove; they offer no more updates.
- **Only a trusted phone** adds a list or takes one away: one that has scanned the
  TV's code, as for installing.

## What has been checked

On the Mac (6 Dec 2026): the store's tests (`store/dev/test_motion.py`: the format,
the version rule, signed and unsigned lists, adding and taking away lists, updates by
version, the note of a game installed before versions), and the phone page's Lists
sheet walked in WebKit and in Chrome against `store/dev/demo.py`, which serves a
second list to add. The TV's screen drawn against the same, with a list added.
`publish.sh` signed the list and checked the signature.

The list was published on 7 Dec 2026, and fetched from the Mac by the store's own
reader: the same bytes as the copy that ships, and the signature good.

Not checked: any of it on a console. Consoles on 0.3.8 and before do not read lists:
the store that does comes with the next release of the console.
