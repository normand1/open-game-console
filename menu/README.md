# Console menu

Turns the Pi into a console: power on, a boot logo instead of scrolling text, an
opening run, then a game menu you drive with a phone, a gamepad or a keyboard. No login
prompt, no desktop. The first time it is switched on, a guide to connecting a phone or
a controller comes before the menu.

| While it boots | The end of the opening run | The menu |
|---|---|---|
| ![boot logo](docs/boot-logo.png) | ![intro](docs/intro.png) | ![menu](docs/menu.png) |

The menu is from a Mac (`pi/dev/shots.gd`), with the two entries this repo carries:
the camera test and Get Games. Each game is on a cartridge, in a row drawn in 3D
([The games list](#the-games-list)). The boot logo is drawn from its
theme's files by the same arithmetic as the theme (Plymouth only runs on the Pi), and
the end of the opening run is from the Mac recording below.

The opening run plays when the menu first opens. It is a first-person dash through the
eight paintings in `../gen-images`, about a second each, diving into each one's far
point where the next is waiting. Each painting is cut into five layers by distance, so
running in, the near walls, pillars and vines rush past while the far ones hardly move,
and in a dive everything nearer than the doorway flies past the camera. It ends with the
console's box rising over the last world's horizon into the logo intro above. [docs/opening.mp4](docs/opening.mp4) is a
recording of it, made on a Mac with Godot's movie writer (not on the Pi). It runs 9 s to
the logo and 11.6 s to the menu. Any key or button skips it.

## The first start: the controller guide

| On the TV | On the phone |
|---|---|
| ![the guide](docs/guide.png) | ![the remote](docs/remote.png) |

The guide is a capture from the Pi's own video output. The phone's page is from
WebKit on a Mac, at an iPhone's size.

A new console shows three pages before its menu:

1. **Your phone is the controller.** A QR code of the console's address. Scanning it
   opens a remote in the phone's browser: arrows, OK, Back and Menu, and three keys
   for the games list (Fav, Apps and Find). The page says so
   once a phone is in, and waits for a network cable when the console has no address.
2. **Got a game controller?** Plug one into a USB port and press a button on it. The
   page names the controller it found, then says that it works.
3. **Ready to play.** How to choose a game, and what is connected.

Any of a phone, a gamepad or a keyboard turns the pages, and the hints at the foot of
the screen name the buttons of whichever was last pressed. Closing the guide writes
`~/.config/console/guide-seen`, and the console goes straight to its menu from then
on. To see the guide again, choose **Controllers** in the system menu, or delete that
file and restart. An image made from a Pi that has been set up must not carry the file.

The remote stays on after the guide, so the menu needs nothing plugged in:

- The menu serves it on port 8080 for as long as the menu is showing. The games list
  always has the code to scan in its top right corner, with the address to type and
  how many phones are connected ([The games list](#the-games-list)).
- With the cable in and a Wi-Fi network joined, phones are given the cable's address,
  the better way in where the Wi-Fi is poor. With the cable out, the Wi-Fi address
  takes its place within four seconds, and the cable's comes back when it is plugged
  in (`lan_address()` in `launcher/remote.gd`, seen on wizardbox). Get Games and
  Wizard Siege give phones the same address: the store asks which way the network
  route goes, and Wizard Siege puts a cable's address before a Wi-Fi one as the menu
  does.
- Choosing a game closes the menu, and the port with it. The phone is told the game's
  name, then looks at the same address once a second. When a game made for phones
  answers there, the phone opens that page, so the remote turns into the game's own
  controller with nothing to scan. It took 14 seconds from OK to Wizard Siege's
  controller on the Pi 4.
- A game with no page for phones gets the console's own gamepad there instead, so
  the remote turns into a controller for it:
  [A gamepad for games with no page of their own](#a-gamepad-for-games-with-no-page-of-their-own).
- A game whose `game.json` does not say how it is played leaves the remote waiting.
  It takes up with the menu again when the game ends.
- Coming back the other way is up to the game's page: once its game has gone, it looks
  at the same address until the remote answers there, and opens it. Two phones on
  Wizard Siege were back on the remote 4.7 to 5.2 seconds after Exit, with no reload.
  The menu loading takes about 3 of those seconds.

### Which controllers work

The guide's second page says that Xbox, PlayStation, Switch and most PC controllers
work with nothing to install. That rests on what Raspberry Pi OS already has, read on
wizardbox (kernel 6.18):

| Controllers | Kernel driver |
|---|---|
| Xbox 360, One and Series by cable, and the many pads that copy them | `xpad` (120 USB ids) |
| DualSense, DualShock 4 and 3 | `hid-playstation`, `hid-sony` |
| Switch Pro, Joy-Cons | `hid-nintendo` |
| Logitech, Steam, Microsoft and plain PC pads | `hid-logitech`, `hid-steam`, `hid-microsoft`, and `hid-generic` (built in) |

- The drivers load as a pad is plugged in. The SD image needs none added for these.
- Godot reads a pad from `/dev/input/event*` (the `pi` user is in the `input` group)
  and names its buttons from the 706 Linux layouts built into 4.7.2. `/dev/hidraw*`
  is root's, so SDL's own PlayStation and Switch drivers are not used.
- **Wireless pads** pair in Menu, then Bluetooth controllers (`pi/bluetooth.py`, through
  bluez's `bluetoothctl`, which the console's user may use). The screen turns the radio
  on (`/usr/local/sbin/console-bluetooth`, from `pi/bluetooth-radio.sh`: only root may
  unblock it), looks for ten seconds, and lists the controllers in pairing mode by
  name, pads first; OK pairs, trusts and connects one, and a paired one can be
  forgotten. With nothing paired, closing the screen turns the radio off again: it
  shares 2.4 GHz with the Wi-Fi. DualSense, Switch Pro and 8BitDo pads use the
  kernel's own drivers; Xbox pads over Bluetooth need `xpadneo`, which is not on the
  console. Tried on wizardbox with no pad in reach (the radio came on, the scan found
  none, the radio went off), and against a stand-in for `bluetoothctl`
  (`python3 pi/dev/test_bluetooth.py`, 6 tests). No real pad has been paired.
  The ten seconds of looking hold up the Wi-Fi: on wizardbox, pinging the router over
  Wi-Fi while the radio looked, the slowest replies took 3 to 4 seconds, past anything
  with the radio off or on and idle (which made no difference). A phone working the
  screen over Wi-Fi may stall then; nothing looks while a game runs. A paired pad in
  use is untested (TASK-24 #6).
- A pad with no layout works with its buttons mixed up, and the guide says so
  (`Input.is_joy_known()` is false). Any of its buttons, on the guide's controller page
  (Menu, then Controllers), starts **Set up the buttons**: it asks for each face button,
  the D-pad, the shoulders, Select, Start, Home and the left stick in turn, and a
  button held two seconds skips one the pad has not got. The result is an SDL layout
  line for the pad's id, used at once (`Input.add_joy_mapping()`), kept in
  `~/.config/console/pads.txt`, and handed by `session.py` to the menu and every game
  in `SDL_GAMECONTROLLERCONFIG`. Tried on wizardbox with a virtual pad with a made-up
  maker and model and mixed-up buttons (`press.py --unknown-pad`): after the pass its A
  started a game from the menu, after a restart too, and the pad probe read its
  buttons by their right names (without the file, A read as X). Not tried with a real
  pad no layout knows. Stick and trigger steps were skipped, since the virtual pad
  cannot move them.
- Wireless Xbox pads are the gap: the dongle needs `xone`, and Bluetooth works best
  with `xpadneo`. Both are built again for each kernel (DKMS), and neither is
  installed.
- `joystick` (for `jstest`) and `evtest` show what a pad sends. They are in apt, not
  installed.
- No real controller has been plugged in yet: [Known limits](#known-limits).

## A gamepad for games with no page of their own

| On the phone | What the game sees |
|---|---|
| ![the gamepad](docs/pad.png) | ![the probe](docs/pad-probe.png) |

The phone's page is from WebKit on a Mac, at an iPhone's size. The TV is a capture from
the Pi's own video output: `pi/dev/padprobe` as the game, with a diagonal and A held on
one phone page, and B and Start on another.

Most games read a controller and know nothing of phones. While such a game runs, the
console serves a gamepad on port 8080: a D-pad, A, B, X, Y, Start, Select and Home.

- It is served for a game whose `game.json` gives an `input` without `phones` in it
  ([Add a game](#add-a-game)). A game with `phones` has the port to itself, and so
  has a game that gives no `input`.
- A phone on the menu's remote opens it by itself when the game starts, as it opens
  a game's own page. Nothing is scanned.
- Each phone is one controller, up to four. The game reads it as an Xbox 360
  controller on a cable, which appears as its phone joins.
- The D-pad is one place to put a thumb: where the thumb is decides the direction,
  two at once between its arms. A thumb rolls from one button onto the next, and
  several fingers can hold several buttons.
- A phone that reloads or drops gets its own controller back, and what it held is
  let go. One not heard from for six seconds is taken for gone. With four phones in,
  a fifth waits, and takes a place whose phone has been gone for thirty seconds.
- Home, held for a second, ends the game and brings the menu back, whatever the game
  is doing. A tap does nothing. The phones are told, and go back to the remote.
- **Keyboard**, under Start, is for a game that asks for words, a name say: it opens
  the phone's own keyboard in a box the way the phone is held, and what is typed goes
  to the game as keys as it is typed (a word the phone corrects is corrected in the
  game too), on a keyboard of the console's own (`vpad.Keyboard`, made when a phone
  first opens its keyboard). Enter sends Enter and closes the box; its backspace key
  goes on past what was typed there, into what the game held. Letters, digits and a
  US keyboard's punctuation are typed (`vpad.keys_for`): a phone's curly quotes and
  dashes become plain ones, an accented letter loses its accent, and anything else
  (emoji, other scripts) is left out. Tried in WebKit at an iPhone's size against
  `pad_host.py --fake` and in `dev/test_pad_host.py`; first used on Mushroom Oasis's
  name prompt.

How it is done:

- `pi/pad_host.py` serves the page and a WebSocket (`/gamepad`) on the one port, with
  Python's standard library, on a thread of `session.py`. `pi/pad/index.html` is the
  page. It carries no rules: it sends each button going down and coming up.
- `pi/vpad.py` makes each controller through `/dev/uinput`. `setup-pi.sh` gives that
  device to the `input` group, which the console's user is in
  (`/etc/udev/rules.d/70-console-uinput.rules`).
- The console counts the second Home is held, and stops the game as it does for a
  controller's Home: the whole process group, asked first, then killed.
- If a controller cannot be made, the page says so, and Home still works.

Measured on wizardbox on 2026-11-21. The phones were two pages in Chrome on a Mac,
through the tunnel below, and the game was `pi/dev/padprobe`, drawing 52 to 60 frames
a second:

| | |
|---|---|
| From OK on the remote to the gamepad | 1.2 s, and 1.6 s on another try |
| From Home going down to the remote back | 4.7 s and 4.8 s, the held second included |
| The console's part of a press: its message arriving, to the game's input event | 27 ms at the median, 17 to 50 ms, over 200 events |
| The network's part with the console on its cable | 5.6 ms there and back at the median, 17 ms on average, 1 in 20 over 88 ms |
| The network's part with the console on Wi-Fi | 64 ms there and back at the median, 97 ms on average, 1 in 20 over 312 ms, and 7 in 100 lost |
| Memory | `session.py` went from 18.8 MB to 20.0 MB the first time it served the gamepad, and no further with two phones on it |
| The driver's buffers while the probe ran | 117 |

- The network's part is a ping from a Mac on Wi-Fi, as a phone would be, not from a
  phone: 200 pings to the cable's address, then 300 to the Wi-Fi address with the
  cable's link taken down.
- So with the cable in, a press reaches a game about 30 ms after it leaves the phone:
  a frame or two. Most of that is the console's part. How much of it a controller on
  a cable would also wait is not measured.
- On wizardbox's Wi-Fi it is about 60 ms at the median, with stalls of a third of a
  second and more. That is where the Pi sits ([Known limits](#known-limits)), not
  the gamepad.

To measure again: `cp -r ~/console/dev/padprobe ~/games/padprobe` on the Pi,
`sudo systemctl set-environment CONSOLE_PAD_TRACE=1`, restart the console, and play
the probe from a phone page. `pad_host.py` then logs when each press arrived, and the
probe when the game saw it, both in `~/console/console.log`. Afterwards remove the
entry, `sudo systemctl unset-environment CONSOLE_PAD_TRACE`, and restart.

## Wi-Fi

| The networks | A password, on the TV | On the phone |
|---|---|---|
| ![the list](docs/wifi-list.png) | ![the password](docs/wifi-password.png) | ![the phone](docs/wifi-phone.png) |

All three are from a Mac, against a made-up Wi-Fi (`CONSOLE_WIFI_FAKE`, below): the TV
pictures are the menu's own window at 720p, and the phone is WebKit at an iPhone's
size, held upright.

**Menu, then Wi-Fi** joins the console to a Wi-Fi network, so the cable can come out.

1. A console with no Wi-Fi country first asks which country it is in. Its radio
   stays off until it knows, since each country has its own rules for Wi-Fi channels.
   The guess is the country in the phone's language setting (`en-US`), or else the
   console's time zone. Left and right choose, up and down jump a letter. A card made
   by `os-image/build.sh` already carries one (US unless the build said another), so
   a console from the image skips this and goes straight to the networks.

   The time zone is the first phone's. The first phone to reach the remote sends its
   zone, and the menu sets it through `/usr/local/sbin/console-timezone` (from
   `pi/timezone.sh`, which takes only a file under `/usr/share/zoneinfo`). It then
   leaves `~/.config/console/timezone-set`, and later phones change nothing. Delete
   that file to take the next phone's zone.
2. The networks in reach are listed, the one in use first, then the strongest. The
   arrows choose one, and OK joins it. Below them, "Look again" looks again, and
   "Country: United States" asks the question of step 1, starting on the country set
   now; Back leaves it as it was.
3. A network that needs a password brings up a box on every phone on the remote. The
   first to answer answers for all. A keyboard plugged into the console types into the
   box on the TV instead. A gamepad cannot type.
4. The TV says what happened: joined, with the address phones on that network use; a
   wrong password, with the box back and what was typed still in it, to mend; or no
   answer.

**A console with no network makes its own.** With no address for 20 seconds (no cable,
no Wi-Fi), the menu runs `wifi.py setup`. That does nothing while NetworkManager is
partway through joining a network, joins a saved network in reach if it can, and
otherwise raises the setup hotspot: a WPA2 network with a new name and password each
time (`Console-` and four letters, eight more for the password, from letters no one
mixes up on a TV), the console at `10.42.0.1`, not joined again by itself at the next
start. The guide opens on its first page with a code a phone's camera offers to join
(`WIFI:T:WPA;S:...;P:...;;`), the name and the password in words. Once a phone is on it
(the kernel's ARP table has heard from one), the code becomes the menu's address there,
`http://10.42.0.1:8080`. From that phone, Menu, then Wi-Fi lists the networks around
(scanned before the hotspot went up, if the radio cannot scan while it serves). A join
takes the hotspot down first, as the radio cannot do both: a right password keeps it
down, and the guide opens on the code for the console's new address, for phones to
follow it back to the home network; a wrong password, or a network that does not
answer, brings the same hotspot back, with the box asked again. A cable plugged in
while it is up takes it down. After a game the menu starts again and asks `wifi.py`
for the hotspot already up, and the games list shows its name and password.

`CONSOLE_HOTSPOT_AFTER=5` makes the wait five seconds. With `CONSOLE_WIFI_FAKE`, the
stand-in Wi-Fi decides the menu's address too (its cable, the network it joined, or its
hotspot), and its `"clients"` says whether a phone is on the hotspot, so the whole way
can be walked on a console that has a network. `setup-pi.sh`'s polkit rule lets the
console's user raise the hotspot (`wifi.share.protected` and `.open`).

The console keeps each network it has joined, and comes back to it at power-on.
A saved network joins without its password. When several saved networks are in reach,
NetworkManager picks one by priority, then the one used last.

How it is done:

- `pi/wifi.py` does the work through NetworkManager's `nmcli`, one command a time.
  `launcher/wifi.gd` starts it as a separate process and reads its answer from a file,
  so the menu keeps drawing through a scan (about 5 s) or a join (up to 45 s).
- The password goes from the menu to `wifi.py` in its environment, and on to `nmcli`
  on its standard input. Neither can be read by other users, as a command line can.
- `nmcli --ask` asks for the password a second time when the first was wrong. `wifi.py`
  takes that as "wrong password" at once, rather than waiting out the 45 s, and deletes
  the profile the failed try made.
- Out of time while NetworkManager waits for the router to give an address, the
  password was right. The profile is kept, NetworkManager keeps trying, and the TV says
  it is waiting for an address. This happened on wizardbox, whose Wi-Fi is poor where it
  sits.
- `setup-pi.sh` gives the console's user two things. A polkit rule lets it scan and
  join (`/etc/polkit-1/rules.d/50-console-wifi.rules`). A sudoers line lets it run one
  root command, `/usr/local/sbin/console-wifi-country` (a copy of `pi/wifi-country.sh`,
  owned by root), which sets the country through `raspi-config`.

Measured on wizardbox on 2026-11-21, worked from a phone page (WebKit through the
tunnel below):

| | |
|---|---|
| Wi-Fi screen open | 145 driver buffers 0.8 s in |
| The list of networks | 5.2 s |
| A wrong password known | 13 s, and 27 s on another try |
| Joining with the right password | 7.9 s |
| Back to a saved network | 6.9 s |

## Put it on the Pi

```sh
./deploy.sh                       # to pi@wizardbox.local
PI=pi@otherbox.local ./deploy.sh  # to a different Pi
```

It copies `pi/` to `~/console`, adds any folders in `games/` to `~/games`, and runs
`~/console/setup-pi.sh`, which is safe to run again. The Pi needs Godot at
`~/godot/godot`, plus `cage`, `wlr-randr` and `python3`. Restart the Pi to see it from
power-on.

`pi/VERSION` holds the console software's version, one line. It goes to
`~/console/VERSION`, it is the first line of `~/console/console.log`, and the menu
reads it (`read_version()` in `launcher.gd`). Raise it in any change a console in
someone else's house should get: the last number for a fix, the middle one when
something is added, the first when a console must do more than copy files to take it.
Nothing compares versions yet.

To go back to a plain text boot with a login prompt: `sh ~/console/setup-pi.sh undo`
on the Pi, then restart. The top of `pi/setup-pi.sh` lists every file it touches.

## Add a game

**From a USB stick**, with nothing else: put each game's folder (its `game.json`, cover
and files, as below) in a folder named `console-games` at the top of the stick, named
by the game's id (lower-case letters, digits and dashes), and plug the stick into the
console. The menu says "Found 2 games on the USB stick", warns that a game can do
anything on the console, and copies nothing until a game is chosen and OK pressed. A
game copied goes to `~/games/usb-<id>` (into a hidden folder first, renamed when
whole, after checking the room) and is in the menu at once. The same screen removes
it, and **USB stick** in the system menu opens it again. `pi/usb.py` does the work: it
mounts the stick read-only through udisks, which lets the console's own session with
no password, and unmounts it after. `CONSOLE_USB_FAKE=/some/folder` makes a folder
stand in for a stick, and `python3 pi/dev/test_usb.py` tests it (7 tests). Only a
stand-in has been tried: no real stick has been plugged in yet.

**On the Pi by hand:**

Give the game its own folder in `~/games` on the Pi with a `game.json` in it:

```json
{
  "title": "Wizard Siege",
  "description": "Two to four wizards, each in their own castle. Break the other castles and strike the wizards down.",
  "info": "Keyboard and mouse",
  "input": ["keyboard"],
  "command": "$GODOT --display-driver wayland --main-pack WizardSiege.pck"
}
```

| Field | |
|---|---|
| `title` | Shown under the row of cartridges, and what a search looks in. Favourites are listed first, then the rest: in each, the game played last, then the games never played in title order. Get Games is last of the rest. `session.py` notes each start in `~/.config/console/played.json`. |
| `description` | One line; longer text is cut with an ellipsis. Optional. |
| `info` | One short line under that, for players or controls. Optional. |
| `input` | How the game is played: a list of any of the four values below. Optional, but see under them. |
| `command` | Run by `sh` inside the game's folder. `$GODOT` is the Godot binary. |
| `keys` | For a game that reads only a keyboard: which key each button presses, on a phone's gamepad or on a controller plugged in (whose left stick steers as its D-pad), such as `{"a": "z", "b": "x", "dup": "up", "start": "esc"}`. Buttons are the gamepad page's (`a b x y lb rb select start dup ddown dleft dright`), keys are `vpad.py`'s names (letters, digits, `up down left right enter space esc tab shift ctrl alt backspace`). Optional. |
| `cover` | Image file name, `cover.png` if left out. Any size; the middle square is used, as the label of the game's cartridge. A game with no cover has its initial for a label. |
| `app` | `true` for something that comes with the console and is not a game: the camera test, Get Games. The Apps button lists only these. Optional. |

| `input` | The game is played with |
|---|---|
| `phones` | Phones, on a page the game serves itself on port 8080 ([CLAUDE.md](../CLAUDE.md) has what that page must do). |
| `pad` | A game controller. |
| `keyboard` | A keyboard, with or without a mouse. |
| `hands` | The camera: the player's hands. |

The menu hands the list to `session.py` with the choice, and the console's log names it
as the game starts.

- Without `phones` in the list, the console serves phones
  [its own gamepad](#a-gamepad-for-games-with-no-page-of-their-own) on port 8080 while
  the game runs. That is right for a game that reads a controller, and gives a phone
  a way out of any other.
- With `phones`, the port is the game's.
- Leave `input` out and the console assumes nothing: the port is left alone, and
  phones get no gamepad.
- A value outside the four gives the game a tile that says so, and it will not start.

The menu draws a small picture for each value before the game's `info` line: a phone,
a gamepad, a keyboard, a hand. A picture is lit when the console has that way of
playing now, and dark when it has not. Phones and pads always count, since any phone
can be a gamepad. A keyboard counts when one with letter keys is plugged in, and the
hand when a camera is (any video device but the Pi's own codecs). When a game has none
of its ways, its cartridge is shown dark and its line says what to plug in ("Needs a
keyboard"). It can still be started. The menu looks again every two seconds, so
plugging one in clears it with the menu open. `CONSOLE_HAS=keyboard,hands` (or `""`)
says what is there instead, for pictures on a computer.

A Godot game reads `override.cfg` from the folder its pack is in, so each game keeps
its own settings. A game with a broken `game.json` still gets a tile, which says what is
wrong. The menu looks at `~/games` each time it opens, so a new game shows up the next
time you come back from a game or restart.

Keeping a game folder in `games/` here means `deploy.sh` puts it on the Pi. The repo
has none: `games/` is in `.gitignore`, for the entries of your own games. A large pack
can stay on the Pi alone: Wizard Siege's is 230 MB
(`~/games/wizard-siege/WizardSiege.pck`), and only its `game.json` and cover are copied.

## Controls

| | Phone | Gamepad | Keyboard |
|---|---|---|---|
| Choose a game | ← → | D-pad or left stick, left and right | ← → |
| Put it on another cartridge | ↑ ↓ | D-pad or left stick, up and down | ↑ ↓ |
| Play | OK | A | Enter |
| Mark it a favourite, or not | Fav | Y | F |
| List only the console's apps | Apps | X | Tab |
| Search by name | Find | Select | / |
| List every game again | Back | B | Backspace |
| System menu (see below) | Menu | Start | Esc |
| Choose a row in it | ↑ ↓ | D-pad or left stick | ↑ ↓ |
| Play a game with no page for phones | the console's gamepad | the controller | the keyboard |
| Back to the menu from inside a game | hold Home on the console's gamepad for 1 second, or the game's own way out | Home, or hold Start + Select for 1 second | hold Esc for 2 seconds |

The way back from a game with a gamepad or keyboard is handled by the console, not the
game, so it works in games that have no quit button. So is Home on the console's
gamepad page. A game that serves its own page for phones has only what that page
gives.

### The games list

![the five cartridges, a search being typed, and a game starting](docs/shelf.png)

Each game is on a cartridge with its cover for a label, and the cartridges stand in one
row on a floor, drawn in 3D. The chosen game's is at the front and the biggest thing on
the screen: it sways to show itself, and turns once round every six seconds. The others
run back along the floor to either side. Left and right slide the row one place, and
every cartridge turns once round as it goes. With seven games or more the row is a
ring: left of the first game is the last. Under the floor are the chosen game's title,
one line of its description, and its line of how it is played.

- **Cartridges.** Up and down put the chosen game on another kind: Slab, Loaf, Pocket,
  Card or Disc. It turns once and comes round as the new kind, and is on it from then
  on. Until someone chooses, a game is on the kind its id gives it, so a new console
  shows all five. None copies a real cartridge.
- **Starting a game.** The other cartridges clear the way. The chosen one tumbles up,
  drops into the opening of a deck made for its kind, in the theme's colours, and is
  pressed home. It takes a second. The phones are told the game is starting as it
  begins.
- **Favourites.** F, Y on a gamepad or Fav on a phone marks the chosen game with a
  star, or takes the star off. Favourites are listed first.
- **Apps.** Tab, X or Apps lists only what came with the console: the entries whose
  `game.json` says `"app": true`, and Get Games. The same button lists every game
  again, and so does Back.
- **Search.** `/`, Select or Find. A keyboard types the name. A gamepad chooses
  letters from a row along the foot of the screen: A types the letter, X takes one
  off, up and down move through the games found, Start is done. A phone types in a
  box on its own page, and the TV's list follows each letter. A game is listed when
  its title has every word typed, in any order and whatever the case. Enter or Done
  keeps the games found listed, until Back. Esc or Cancel lists every game again, with
  the game that was chosen before the search.

- **The code for phones.** The top right corner always has the QR code that makes a
  phone a controller: the guide's own, with the secret that trusts the phone that
  scans it ("Phones must show they can see the TV", below), so a guest needs no trip
  through the system menu. Beside it are "Scan to play with a phone", the address
  to type where there is no camera, and how many phones are connected. A phone
  already in leaves the code up, for the next player's. While the console's own Wi-Fi
  is up with no phone on it, the code joins that Wi-Fi first, with its name and
  password beside it; with no network, or port 8080 taken, an empty frame says so.
  The code is 297 pixels a side at 1080p, nine to each of its squares (the guide's
  are fifteen), and the cartridges to the right pass behind it. A notice across the
  top moves it down. It is not drawn while a game starts or the menu rests
  (`_draw_phone_code()` in `launcher.gd`). A code's squares are worked out on another
  thread, as the covers are: it takes 17 ms on a Mac, and was not timed on the Pi.
  Seen on wizardbox's own display (2026-11-24): a capture of the screen read back as
  the console's address and a secret, and a stand-in phone through a tunnel showed as
  "1 connected". No real phone has scanned it yet, so how far from the TV it reads is
  not known.

What a player set is kept in `~/.config/console/shelf.json` (`pi/launcher/library.gd`):
the favourites, and each game's cartridge, by the game's id. A factory reset takes it
with the rest of that folder. The Apps button and a search are not kept: a menu opens
on every game. `godot --headless --path pi/launcher -s "$PWD/pi/dev/test_library.gd"`
tests the order, the filters, the search and the file (37 checks).

A cartridge whose game cannot be played with what is plugged in is shown dark. Covers
are loaded after the menu has drawn, the chosen game's first, on another thread, so the
row does not stutter while they come. Each is kept at about the size the chosen
cartridge's label covers of a 1080p screen (448 pixels a side up to sixteen games, 352
up to forty, 256 past that).

The row is the one thing the menu draws in 3D (`pi/launcher/shelf.gd`), and it draws
every frame while the games list shows: the menu used to draw only when something
changed. Measured on wizardbox's own display at 1080p, with 22 games and the screen's
own timing (2026-11-24):

| | |
|---|---|
| Frames a second | 54 to 59: at rest, through twenty steps along the row, a favourite, a change of cartridge, the Apps button and a search |
| The menu's first frame | 3.5 to 3.6 s after it starts (3.2 to 3.3 s before the shelf), with every cover by 4.8 to 5.2 s |
| The graphics driver's buffers | 203 to 224 on the list, 272 with the Theme screen open |
| The menu's memory | 248 MB, 269 MB when it has played the opening run |
| Processor | the menu 24% of one core while the list shows |

The code for phones came later that day, and was measured against the menu without it,
each left alone for a minute on the same 22 games: 51 to 52 frames a second at rest with
the code, 53 without (19.4 and 18.9 ms a frame). Both are under the table's numbers,
which were read while the console was being worked over SSH: see the processor's speed
in [Known limits](#known-limits).

[Known limits](#known-limits) has what each part of a frame costs, and why it is not a
steady 60. With the system menu or a question over the list, nothing moves and the menu
draws only on a change, as before.

After five minutes with nothing pressed on a phone, a pad or a keyboard, the menu
rests: the screen goes black but for a small dim logo that moves a step every three
seconds, or the screen saver chosen on the Screen screen plays
([Screen savers](#screen-savers)), so no picture stays lit on the TV. The first press
only wakes it. Phones say "Resting. Any button wakes it." The guide and the Wi-Fi
screen never rest, and a game is left alone. `CONSOLE_IDLE=10` makes it ten seconds,
for tests. With the dim logo the menu's loop ticks ten times a second while it rests.

![the system menu, with a keyboard plugged in](docs/system-menu.png)

The system menu is a list: Back to games, Controllers (the guide again), Bluetooth
controllers, Wi-Fi, Screen, Theme,
Sound, Camera (only while a camera is plugged in), About, Update ([Updates](#updates)), Factory reset, Licences, Trust this phone,
Restart and Shut down. Past nine rows it scrolls, with a tab on its frame saying how
many rows are past each edge ("▼ 6 more"). A bare arrow there was missed: with a
keyboard plugged in, Factory reset and Restart start below the fold, and were taken
for not there. The phone's remote names the row it is on, with its setting
("SSH: On").

Two rows are for whoever is developing on the console, and show only while a keyboard
is plugged in (an input device with the letter keys; `press.py`'s virtual keyboard
counts, a gamepad or a TV's remote does not):

- **SSH** turns the SSH server on and off, and says which it is. It runs
  `/usr/local/sbin/console-ssh` (from `pi/ssh.sh`) as root. A session already open
  stays open when it is turned off.
- **Exit to terminal** closes the menu and puts a normal login prompt on the TV.
  `sudo systemctl start console` brings the menu back. `~/bench.sh` also takes the
  screen away from the menu; start it again the same way afterwards.

**Screen** sets the screen's size, the margin a TV cuts off and the screen saver, over a
test picture: a red mark in each corner of the whole screen and a white one in each
corner of the margin. Left and right change the chosen row. The margin (0 to 10% of each side) shows
at once: the menu draws its words and covers inside it, and its bands still reach the
edges. A new size, 1080p or 720p, is tried by `session.py`: the menu closes, the
screen changes, and the menu comes back asking "Keep this size?" for 15 seconds. OK
keeps it. Back, or no answer (a TV that shows nothing at that size), puts the old one
back. Both are kept in `~/.config/console/screen.json`, and a size that was being tried
when the power went is put back at the next start. `CONSOLE_MODE` is over the file.
Games are told the margin in `CONSOLE_SAFE_AREA` (CLAUDE.md says how to use it). The
third row is what the menu shows while it rests ([Screen savers](#screen-savers)): Dim
logo, Bounce, Warp, Snake, Bricks, Maze, Dogfight, Town, or All seven, shuffled. OK on that row shows
it now, until the next press. It is kept in `screen.json` too, as `"saver"`.

![the Theme screen, in Midnight Grimoire](docs/theme.png)

**Theme** sets the colours the console is drawn in. Up and down choose a row, left and
right change it, Back keeps it and closes the screen. The first row is the theme:

- **Arcade Wedge**, the printed case's charcoal, coral and turquoise, as the menu
  always was. It is the theme of a console that has chosen none.
- One for each of the other cases in `case/`, so the menu can match the box it is in:
  **16-Bit Mini** (cream and lavender, with purple words), **Midnight Grimoire**,
  **Fossil Rib Cage**, **Cat Nap**, **Moonbell Cottage** (white walls, dark words) and
  **Penguin Mug**, from each case's filament colours.
- **High Contrast** (white and yellow on black, to read from across the room), **Night
  Light** (dim and warm, for a dark room), **Neon Night**, **Sherbet** (light) and
  **Forest**.
- **Custom**, the player's own.

The other five rows are a theme's five colours: the background; the band across the
middle; the accent (the band's edges, the frame round a choice, warnings, OK on a
phone); the tint (a tick, "Connected", and a little of it in the quieter words and the
background's pattern); and the text. Left and right step a colour to the next in its
row of the grid, and OK opens the grid: twelve hues and a column of greys, in seven
even steps of lightness as an eye sees it (Oklab's), 91 colours. Changing a colour makes
the theme Custom, starting from the one on show. There is one Custom.

Each change shows at once, on the TV and on every phone's remote. A copy of the games
list, a third of its size, shows the theme beside the rows: the menu's own drawing, into
a control cut to its frame, over a second shelf of cartridges that stands still, in a
view of its own. The floor, the squares behind the row, a favourite's star and the deck
a game drops into take the theme's colours; the cartridges keep their own plastic. A
theme too hard to read shows only in that copy. The words
need a contrast of 3 to 1 (WCAG's ratio) with the band and with the background, the
band's colour 2.5 to 1 with the accent (a notice is written so), and the accent 1.8 to 1
with the background. Short of that, the menu stays in the last theme that read, says
why under the band, and keeps that one. So no choice can leave a console too hard to
read to put right. A phone needs no code from the TV to change the theme, for that
reason.

The theme is kept in `~/.config/console/theme.json`: which one, the Custom five, and
the ten colours everything is drawn in (`theme.gd`'s `resolve()`), named as the phone
pages' CSS names them (`shell`, `bezel`, `bezel-down`, `panel`, `field`, `field-dark`,
`field-light`, `bone`, `bone-down`, `mist`). The phone remote's page is served in them,
and a phone on it is sent a change as it is made. The console's gamepad page
(`pad_host.py`) and Get Games, its TV screen and its page, read them as they start.
`CONSOLE_THEME=forest` is over the file, for pictures and tests. The intro keeps the
case's colours, as it is drawn over the case's icon, and floods into the theme's
background. A QR code stays dark on light: the guide's and the games list's are drawn
in the darker and the lighter of the band and the text, or in charcoal and bone if
those two are too alike for every phone's camera. Over a light theme the menu dims what is behind the system
menu with white, not black, so its hints still read.

`godot --headless --path pi/launcher -s "$PWD/pi/dev/test_theme.gd"` tests `theme.gd`
(56 checks) and prints each theme's contrasts; `dev/test_pad_host.py` checks the
gamepad page's colours. The remote was driven over its WebSocket on the Mac: two
phones were both sent a change made from one. On wizardbox's own display, before the
games list had its shelf, stepped through all twelve themes with `press.py`: the
driver's buffers 149 with the Theme screen open and 148 after the twelve, the menu at
6% of a core with the screen open. With the shelf (2026-11-24) the screen was opened
and one theme stepped to: 272 buffers with it open, the copy drawn in the theme on
show. Not yet seen on a real phone, nor the gamepad page or Get Games in a theme on the
Pi.

**Factory reset** puts the console back as a new card would be, for one that is sold on
or handed back. It asks twice: OK to go on, then OK held for three seconds while a bar
fills (letting go starts it over; Back leaves). Then `session.py` runs `pi/reset.py`,
which deletes the saved Wi-Fi networks, the itch.io sign-in and what the store keeps
(`~/store/butler.db`, installs, covers, logs), the games installed from Get Games or a
USB stick (`~/games/itch-*`, `~/games/usb-*`), Godot's saves
(`~/.local/share/godot/app_userdata`), the folders the store's index names as each
game's saves, and all of `~/.config/console`. The games the console came with, Godot,
butler and the runtimes stay. The menu then starts as on a new console: the opening,
then the controller guide. `python3 pi/reset.py --dry-run` lists it all and deletes
nothing, and `python3 pi/dev/test_reset.py` runs a whole reset against a made-up home
(4 tests). The phone's remote tells the menu when a button is let go, for the hold.

**Phones must show they can see the TV** before they change the console. Scanning
the code on the TV shows it: the guide's code and the games list's (and Get Games' "On
a phone" code) hold a secret beside the address (`/?pair=...`), and a phone whose page opens from it is
trusted from then on, with nothing to type, when it first says hello (`remote.gd`,
`pairing`). The secret changes after each phone pairs, and at each start, so a picture
of the TV pairs no one else; it is never sent to phones, and the page takes it out of
the address bar at once. A phone that came another way (the address typed, or a link)
types a code instead, the first time it needs to. Wi-Fi,
Screen, Factory reset, Restart, Shut down, SSH and Exit to terminal, chosen from a
phone the console does not trust yet, put a four-digit code on the TV and ask only
that phone to type it. The right code trusts that phone from then on: its page keeps a
token in the browser, and the menu keeps the trusted tokens in
`~/.config/console/phones.json`, so it is not asked again, after a restart either. Five
wrong codes make that phone wait a minute. A keyboard or gamepad at the console is
never asked. **Trust this phone** in the system menu asks for the code with nothing
else, for a phone that wants Get Games: the store reads the same file and refuses
install, remove and sign-out from a phone it does not trust. `CONSOLE_PHONE_CODE=1234`
makes the code the same each time, for tests, and `CONSOLE_PAIRING=HEX` the first
secret in the TV's code.

**Licences** shows what the console carries of other people's work, the licence each
comes under and a link to that licence ([LICENCES.md](LICENCES.md), which is
`pi/launcher/licences/LICENCES.md`). 57 lines, read a line or a page at a time, kept to
ASCII, the letters warmed for the screen. A link keeps a line to itself, so keep each
under 76 characters. The screen does not show the licences' texts: the owner asked for
links only (23 Nov 2026). The texts gathered in `pi/launcher/licences/` are still
copied to the console as files, and Godot's own and its parts' are in the engine
(`Engine.get_license_text()`, `get_copyright_info()`, `get_license_info()`). No one who
knows licences has read the list yet.

**Sound** chooses where sound goes: Auto (the HDMI port the TV is on, from the
kernel's connector status: HDMI-A-1 is ALSA's `vc4hdmi0`), HDMI 1, HDMI 2 or the
headphone jack, and turns the menu's own sounds on or off (a blip on a move, a rise on
OK, a fall on Back, made by `art/make_sounds.py`). `session.py` sends the menu's and
every game's sound there by `ALSA_CARD`, which ALSA's default device follows. A change
starts the menu again on its new card, back on the screen, with a test sound. The
choice is kept in `~/.config/console/sound.json`. With the menu's sounds off, the menu
runs with no sound driver (`--audio-driver Dummy`), as it always did. No one has
listened to any of it yet.

**Camera** chooses the camera the games that follow hands use (Motion Tracking Test,
Punch Quarry), and shows only while one is plugged in. It lists Automatic first (what
the tracker does with no choice: the first USB webcam, else the Pi's own camera on its
ribbon connector), then each webcam by its name, then the ribbon camera when
`rpicam-hello --list-cameras` finds one. The highlighted camera's picture shows beside
the list, small, grey and mirrored, five times a second, so a person can tell one from
another. OK chooses it. The choice is kept in `~/.config/console/camera.json` by the
camera's name under `/dev/v4l/by-id` (else `by-path`), which stays the same when it is
unplugged and plugged back in, as `/dev/videoN` does not. `session.py` hands it to a
game in `CONSOLE_CAMERA` ("auto", "ribbon" or that name), and the tracker opens it
(`motion-tracking/pi/tracker/camera_choice.py`). A chosen camera not plugged in stays
in the list, marked so; a game then takes the first one found and says so in its log.

`pi/camera.py` lists the cameras and streams the picture (320 by 240 YUYV through
`v4l2-ctl`, or `rpicam-vid` for the ribbon camera, the brightness only). It stops
when its menu has gone, so a menu quitting for a game never leaves it holding the
camera. On wizardbox with the BRIO: the menu at 8% of a core while the picture shows,
the helper under 1%, the driver's buffers at 138 to 145. `CONSOLE_CAMERA_FAKE` stands
in for the cameras (`dev/test_camera.py`). Seen on the screen with one camera only: a
second webcam only with stand-ins. A ribbon camera's picture has come through the
helper by itself, on a Pi 5 (an OV5647, 28 Nov 2026), and has not been looked at on
the Camera screen. A Pi 5 pads each row `rpicam-vid` writes (384 bytes for 320
pixels), and the helper leaves the padding out: read without that, the picture is
sheared and changes every time.

**About** shows what someone can read out when a console is not working right: the
version, the console's name, the cable and Wi-Fi addresses, the room left on the card,
the temperature, the power supply, the system's release and the board. The values come
from `pi/about.py` (one JSON answer, in 0.15 s on wizardbox), run again every two
seconds while the screen is open, in a process of its own. A power supply that is too
weak now or was since power-on (the firmware's under-voltage flags, `vcgencmd
get_throttled`) shows as a warning there, and as a notice across the top of the games
list: the menu asks `about.py` once as it opens. wizardbox was once under-powered from
a monitor's USB port, and nothing on the TV said so.

A new row is a line in `MENU_ROWS` in `pi/launcher/launcher.gd` and its action in
`_choose_row()`. `CONSOLE_MENU_TEST_ROWS=8` adds eight rows that do nothing, to see
the list scroll.

### Screen savers

![the screen saver's row on the Screen screen, and Bounce, Warp, Snake, Bricks and Maze on wizardbox](docs/savers.png)

While it rests the menu shows the small dim logo, or one of seven screen savers, chosen
on the Screen screen's third row. Each plays itself:

- **Bounce**: the console's logo crosses the screen and comes back off each wall in a
  new colour. Both walls at once is a corner, which it cheers and counts: about one
  every seven minutes.
- **Warp**: stars fly out of the middle of the screen, faster and slower, and now and
  then a wizard crosses on a broom.
- **Snake**: a snake takes the shortest way to its food and grows until it has shut
  itself in. Then it blinks, goes, and starts again. A game lasts a minute or two.
- **Bricks**: a bat keeps a ball up until it has knocked down a wall of bricks, aiming
  each ball at a brick and now and then missing one. Each wall has another shape, and
  comes down in a little over a minute.
- **Maze**: a maze is dug out of the dark, and a wizard searches it for a gem, leaving
  a dot where he has been. Then the walls go and another is dug.
- **Dogfight**: from the cockpit of a fighter that guards an armada of carriers and
  frigates, a chase after the raiders that make runs at them. The fighter picks a
  raider, banks after it and fires once it is in the sights; a raider shot down
  tumbles apart in pieces and another jumps in. The big ships' guns fire at the
  raiders too, and now and then one comes at the fighter head on and lights its
  shield. The dashboard has a radar, a target screen with the target turning in
  green, the kills, the shield and the throttle. A raider goes down about every eight
  seconds.
- **Town**: a painted village, Willowbend, with its people going about their days
  over it, drawn as a 16-bit role-playing game draws a town's people. The miller
  carries flour to the bakery, the old fisherman sits on the dock and now and then
  holds up a fish (or a boot), children play tag and fish off the bridge, the guard
  walks his round, the elder feeds the birds at the well, water is drawn, letters are
  brought to doors, and people stop each other to talk, in bubbles. Each day the
  meadow holds something: a farmers' market, a travelling merchant's wagon, a fair
  (a big top, a roundabout, a Ferris wheel, a game, a high striker, a fortune teller,
  and fireworks at night), or kites and a picnic. A day lasts eleven minutes: at dusk
  the windows light up and most go in, and at night a few stay out.
- **All seven, shuffled** plays one of the seven, another each time and every three
  minutes.

![Dogfight: a raider in the sights against the planet, a frigate passing](docs/dogfight.png)

![Town: a fair day, and the same fair at night with fireworks](docs/town.png)

They are `pi/launcher/savers.gd`, one class each, which `launcher.gd` steps and draws
while it rests. The first six are mostly black and never still, a new wall or maze
stands a little to one side of the last, and none draws anything that covers the
screen (each such draw costs this Pi about 9 ms). They play on the menu's grid, inside
the margin, and in the printed case's colours whatever the theme.

Town is the exception: a painting covers the screen
(`gen-images/villages/willowbend.png`), in its own colours, with nothing kept from the
margin but the painting's edges. It is not one to leave on a TV that keeps ghosts:
only the light through the day and the view drifting up and down over the painting
change it. It is `pi/launcher/town.gd`, with pictures made by `art/town/make.py`
([Change how it looks](#change-how-it-looks)). Its people are cut from four painted
sprite sheets of villagers walking (`gen-images/villages/willowbend-sprites/`): an old
angler, a woman with a basket, a girl from the well and a lad from the bridge, each
facing four ways. The first three are Tobin, Rosa and Lena as painted; everyone else
is the lad or the girl in their own colours and hats, so 21 townsfolk and 12 visitors
share the sheets' look. The sheets only walk, so every other pose (fishing, lifting,
sweeping, sitting) is a standing frame with its arms or legs taken off and new ones
drawn in that person's colours. The dog is the fifth sheet. Each finds its way over a
grid of the ground they may stand on, and
the parts of the painting that stand in front of them (the well, the bakery, two trees,
the bridge, the grocer's counter) are cut out of it and drawn again over anyone behind
them. On wizardbox's TV, started from the menu as a game with `pi/dev/saver_bench.gd`,
it drew 36 frames a second when asked for 60 (uneven against the TV's 60), with Godot
taking 42% of a core, so it asks for 30, and holds them (300 or 301 in ten seconds)
with its main thread at about a third of a core. That was with the first, flatter
people. The painted ones are the same number of sprites from a sheet of 1024 by 1672
instead of 937 (about 7 MB of graphics memory, not 4), and cost the same: measured
again the same way, it held 30 (300 or 301 in ten seconds), its script took 6 to 8 ms
of each frame (1 ms on the Mac), its main thread 30% of a core, the driver 112 buffers
(137 MB), and the bench 223 MB. The menu itself, resting on Town, took a quarter of a
core and held 213 buffers (149 MB) with its own. No person has watched it for hours.

Dogfight's cockpit is the one thing a saver keeps in place: it is dark, covers about a
fifth of the screen, and sways a little with each turn, and its lamps and screens never
stop changing. Its ships are boxes, shaded flat in five steps and drawn far to near as
`draw_primitive` quads, so it loads no pictures at all. The planet is a ball of quads
coloured once, as it is too far off to change. It is the costliest saver: on
wizardbox, drawn at 1080p on a screen in memory, it held 60 frames a second (1,201 in
20 s) with Godot taking 62% of a core, where Warp took 21% the same way. Its script is
about 4.5 ms of each frame. It has not yet been watched on the TV.

On wizardbox each draws 60 frames a second (595 to 601 in ten seconds), and the
driver holds 124 to 128 buffers, as it does for the menu. The menu's process takes
16% of one core for Bounce, 19% for Bricks, 22% for Maze, 24% for Snake and 28% for
Warp, against 2% for the dim logo and 4% for the lit Screen screen, and the Pi ran a
degree or two warmer (54 °C). At 30 frames a second they took half that (8 to 14%):
each scene's `frame_rate` in `savers.gd` sets the time between frames (60 a second,
or 30 for Town). The dim logo is the default: it is what a console that should do
least while it waits is left on.

## Updates

A console updates its own software from a signed release, through **Update** in the
system menu.

**Making a release**, on the Mac: raise `pi/VERSION`, then run `./release.sh`. It packs
`pi/` and the store (`store/pi/` with `store/index/`) into `~/console-releases/VERSION/`:
`console-VERSION.tar.gz`, `manifest.json` (the version, the archive's size and SHA-256,
the room it takes unpacked) and `manifest.json.sig`. Publish the three as one GitHub
release of the console's repo: `gh release create vVERSION
~/console-releases/VERSION/*`. `pi/update-url` names
`https://github.com/normand1/open-game-console/releases/latest/download`, where GitHub
serves each file of the newest release by name (TASK-15). Until the repo has a release
that address answers 404, and Update says it could not look. It signs with
`~/.config/open-game-console/release_ed25519`, which must stay out of this repo;
`pi/release-signers` holds its public half.

**What the console does.** The Update screen runs `pi/update.py` (`check`, `fetch`,
`apply`), one at a time in a process of its own. It shows the version it has, a newer
one with its size, the download's progress, or why not ("No place to fetch updates
from is set yet", "The console is not on a network", "The update was refused: it
arrived changed"). OK fetches. `update.py` takes a release only if the manifest's
signature checks against `~/console/release-signers`, its version is above the
console's, there is room, and the archive matches the manifest's SHA-256, all before
anything is unpacked. It unpacks beside the running copy and swaps by rename, keeping
`~/console.old` and `~/games/.get-games.old`. Then `session.py` runs
`/usr/local/sbin/console-update-root` through `sudo` (`pi/update-root.sh`): it copies
the release where only root can write, checks the signature against
`/etc/console/release-signers` and the archive against the signed hash again, runs that
copy's `setup-pi.sh image` for what belongs to root, and restarts the console. The menu
then says "Updated to 0.2.0." `~/store`, the other games and `~/.config` are not
touched.

**Going back.** Until the new menu has drawn and taken a press,
`~/.config/console/update-pending` counts the console's starts. A menu that has drawn
nothing in 30 s is stopped, and the session fails, which `console.service` restarts.
Before each start, `/usr/local/sbin/console-update-check` (`pi/update-check.sh`, copied
out of `~/console` so a broken update cannot break it) takes the update back on the
third: the old copies come back, the broken one is kept as `~/console.bad`, and the menu
says "The update to 0.5.0 did not start, so it was taken back." Root's files written by
the bad release stay.

Seen on wizardbox, with test releases served from the Pi itself
(`CONSOLE_UPDATE_URL`): 0.2.0 from a phone (36.9 MB, in place 1.5 s after OK, the
console restarted with its notice, kept by the first press); 0.4.0 from a pad; 0.5.0,
whose launcher did not parse, taken back to 0.4.0 78 s after OK; 0.5.1, whose
`session.py` did not parse, taken back in 19 s. The root helper refused a release with
one byte of its archive changed, and one whose manifest had been changed to match a
changed archive. On a computer, `CONSOLE_UPDATE_FAKE=/some/file.json` gives the screen
made-up answers (`{"check": ..., "fetch": ..., "apply": ...}`), and `--update` opens it.
Tests: `sh pi/dev/test_release.sh` and `python3 pi/dev/test_update.py`.

### The system's own updates

The console's releases cover the menu and the store. Debian's security fixes for the
system under them come by `unattended-upgrades`, which `setup-pi.sh` installs and
limits: Debian's security archive only (`52console-unattended`, which clears the
package's own list), once a day, never a reboot. Raspberry Pi's kernel and firmware
are left to the console's own releases.

An upgrade hurts a game. Measured on wizardbox with Wizard Siege's Phone Duel hall on
the TV and 18 security packages installed beside it (6 minutes 19 seconds, most of it
rebuilding the boot image twice): the hall's median went from 53 frames a second to
48, with seconds at 1 to 5 while packages were unpacked, and the memory available from
261 MB to 245 MB, 164 MB at the lowest. So the day's upgrade (systemd's
`apt-daily-upgrade`, about 6 in the morning) skips its turn when a game is running
then: `session.py` leaves `/run/user/UID/console-game-running` while one runs, and a
drop-in checks for it. The upgrade also runs at the lowest priority for the processor
and the card (not measured). A game started while an upgrade runs is not stopped.

## Change how it looks

- **Name in the intro.** "open game console", set as `NAME` in
  `pi/launcher/launcher.gd`. To show something else on one Pi, add
  `export CONSOLE_NAME="..."` near the top of `pi/start-console.sh`.
- **Logo.** Edit the pixel rows or colours in `art/make_art.py`, run
  `python3 art/make_art.py`, then `./deploy.sh`. That one script writes the icon for both
  the boot logo and the menu, and the boot logo's copy of the name (from `NAME`, so run
  it again after changing that).
- **Menu colours.** The themes are `PRESETS` in `pi/launcher/theme.gd`, each five
  colours (and any of the ten it wants to give itself); a new theme is an entry there,
  and `pi/dev/test_theme.gd` says whether it reads well enough to ship.
  [Theme](#controls) above has what each colour is for.
- **Menu layout.** The constants at the top of `pi/launcher/launcher.gd`, and for the
  row of cartridges those at the top of `pi/launcher/shelf.gd`: where the row and its
  floor are, how far apart and how far back the cartridges stand, how the chosen one
  turns, and the timing of a game's start.
- **Cartridges.** Each design is a function in `pi/launcher/cartridges.gd` that builds
  it from boxes and outlines pushed out into slabs (`sculpt.gd`): its plastic, the face
  its cover goes on, its size, and the opening of the deck it drops into. A new design
  is an id in `DESIGNS`, a name, and such a function. Keep the front of the plastic
  simple under the label, and nothing see-through: [Known limits](#known-limits) has
  why.
- **Opening run.** The order of the worlds, where each one's far point is and what
  the player does there are in `SCENES` at the top of `pi/launcher/opening.gd`; the
  timings and how strong the depth is are under it. The pictures come from the
  paintings in three steps:
  - `python3 art/opening/cut.py` cuts the hand and gun out of each painting with
    Meta's SAM (needs torch and transformers, and downloads a 1.2 GB model the first
    time). It writes masks to `art/opening/masks/`. The points it is given are
    clicked by hand, per painting.
  - `python3 art/opening/depth.py` guesses how far away everything in each painting
    is, with Depth Anything V2 (torch and transformers again, a 1.3 GB model). It
    writes maps to `art/opening/depth/`.
  - `python3 art/opening/make.py` (numpy and Pillow) shrinks the paintings to
    960 x 540, paints the hand and gun out, cuts each painting into layers by
    distance with what nearer layers hide painted in behind them, and writes the
    layers, hands and the one gun to `pi/launcher/opening/` (36 MB).

  The masks and depth maps are kept, so only `make.py` needs running unless a
  painting is new or changed.

  Without `pi/launcher/opening/` the menu plays only the logo intro, and the same
  happens if a picture fails to load.
- **Town.** `python3 art/town/make.py` (Pillow) makes the Town saver's pictures, into
  `pi/launcher/town/`: the painting as a WebP, the parts of it that stand in front of
  people, one sheet of every frame of every person, animal, bubble and prop (1,628 of
  them), and `town.json`, with where each frame is and the map. The people come from
  the sprite sheets in `gen-images/villages/willowbend-sprites/`, by `art/town/folk.py`:
  `art/town/labels/` holds each sheet again with every pixel marked by what it is
  (hair, face, hat, top, sleeve, hand, boot; the colours are in `folk.py`'s `LETTERS`),
  so a part can take a new colour (in OKLab, keeping its shading) or move to another
  person, and a pixel editor can correct a label. `folk.py` also draws the hats no
  sheet wears and the arms and legs of every pose; the cast is in `make.py`, and a
  person drawn from a sheet is drawn at half the size of the old pixels (`town.gd`
  reads that from each frame). What they hold, the bubbles and the animals are in
  `things.py`, the
  stalls, tents and rides are drawn from shapes in `props.py`, and where people may
  walk, the doors, seats, windows and chimneys are outlines on the painting in
  `town_map.py`. `--check=DIR` also writes every frame, large, and the walking grid
  over the painting. What they do through the day, and when each event comes, is
  `town.gd`.
- **Sounds.** Footsteps on each world's ground, each world's own sound, a rush of air
  for each dive, the landing, the box rising and its start-up chime, then the name's
  blips, the button and the panel flooding. All are made from waves and noise by
  `python3 art/make_sounds.py` (numpy), into `pi/launcher/sounds/`. When each plays is
  `cues()` in `opening.gd` (the run) and `_intro_cues()` in `launcher.gd` (the logo).
  Only the intro is heard: `session.py` starts the menu with sound for it, and silent
  afterwards.

## What is where

```
deploy.sh               copy to the Pi and run the setup
art/make_art.py         draws the logo files
games/                  game folders to install (menu entry and cover; packs stay on the Pi)
pi/setup-pi.sh          boot logo, quiet boot, and the service that starts the menu
pi/boot-logo/           the boot logo (a Plymouth theme)
pi/start-console.sh     starts cage (one full-screen app, no desktop) with the session in it
pi/session.py           menu -> game -> menu loop, and the way back out of a game: the
                        game's whole process group asked to stop, and made to after 3 s
                        (a game deaf to TERM, as Ren'Py under Box64, kept the screen);
                        dev/test_session_stop.py tests it
pi/pad_host.py          the gamepad for phones, served while a game with no page of its own runs
pi/pad/index.html       that gamepad's page
pi/vpad.py              virtual controllers and keyboards, through /dev/uinput
pi/VERSION              the console software's version
pi/preload.sh           loads the menu's programs during the boot logo
pi/launcher/            the menu itself, a Godot project run straight from this folder
pi/launcher/opening.gd  the opening run; its pictures are in pi/launcher/opening/
pi/launcher/guide.gd    the controller guide's pages and words (launcher.gd draws them)
pi/launcher/remote.gd   phones as the menu's remote; remote/index.html is their page
pi/launcher/wifi.gd     the Wi-Fi screen's state and words (launcher.gd draws them)
pi/launcher/shelf.gd    the games list's row of cartridges, in 3D: where each stands, how
                        the row moves, and a game's start
pi/launcher/cartridges.gd  the five designs a game can be shown on, the deck each drops
                        into, and a favourite's star; sculpt.gd builds their shapes
pi/launcher/library.gd  favourites and each game's cartridge (shelf.json), the list's
                        order, the Apps button and the search; dev/test_library.gd tests it
pi/launcher/theme.gd    the themes, the colours made from them, theme.json, and the Theme
                        screen's state and words; dev/test_theme.gd tests it
pi/launcher/savers.gd   the seven screen savers the resting menu can show; dev/test_savers.gd
                        plays each through half an hour in a few seconds, and
                        dev/saver_bench.gd draws one and counts its frames
pi/launcher/town.gd     the Town saver: the village's day, its people and its events;
                        its pictures are in pi/launcher/town/, made by art/town/
pi/wifi.py              scans and joins through nmcli, for wifi.gd; dev/test_wifi.py tests it
pi/wifi-country.sh      sets the Wi-Fi country, as root (setup-pi.sh installs it)
pi/ssh.sh               turns the SSH server on or off, as root (setup-pi.sh installs it)
pi/about.py             the About screen's values; pi/launcher/about.gd runs it
pi/reset.py             the factory reset; dev/test_reset.py tests it
pi/usb.py               games from a USB stick; launcher/usb.gd is its screen
pi/bluetooth.py         wireless controllers; launcher/bluetooth.gd is its screen
pi/camera.py            the cameras and a camera's picture; launcher/camera.gd is its screen,
                        dev/test_camera.py tests it
release.sh, pi/update.py, pi/update-root.sh, pi/update-check.sh   updates (see Updates)
pi/launcher/update.gd   the Update screen's state and words
pi/timezone.sh          sets the time zone, as root (setup-pi.sh installs it)
pi/launcher/pad_server.gd, qr_code.gd   the page's server and the code, from Wizard Siege
art/opening/            cuts the paintings into those pictures (cut.py, depth.py, make.py)
art/town/               makes the Town saver's people, props, map and pictures (make.py)
art/make_sounds.py      makes the intro's sounds, into pi/launcher/sounds/
pi/launcher/intro_sound.gd  plays them in time with the intro
pi/dev/press.py         press keys or gamepad buttons on the Pi over SSH (--unknown-pad: one no layout knows)
pi/launcher/padsetup.gd setting up the buttons of a pad no layout knows
pi/dev/order.py         the menu's order of games, and the presses to reach one
pi/dev/cut-check.py     after each boot, what the last power cut left (TASK-18)
pi/dev/test_pad_host.py tests the gamepad's server, its page's marker and the way out of a game
pi/dev/padprobe/        a stand-in game that shows and logs what every controller sends
pi/dev/shots.gd         run the menu on any machine with Godot and save screenshots
```

The menu quits once a game is chosen, so only the game is in memory while it runs.

## Check it without standing at the TV

To record the opening run on a Mac (it opens a window while it records):

```sh
cd pi/launcher && GAMES_DIR="$PWD/../../games" \
  godot --path . --windowed --resolution 1920x1080 \
  --write-movie /tmp/opening.avi --fixed-fps 60 --quit-after 760 -- --intro --no-guide
```

The menu takes `--guide` to show the controller guide whatever has gone before, and
`--no-guide` never to. `CONSOLE_STATE_DIR=/some/folder` keeps `guide-seen` there
instead of in `~/.config/console`, and `CONSOLE_ADDRESS=none` shows the guide as it is
with no network (any other value is the address phones are given). With the menu
running, its remote is at `http://localhost:8080`, where the arrow keys, Enter,
Backspace and Esc press its buttons.

`pi/dev/shots.gd` presses the games list's own keys too (`key:fav`, `key:apps`,
`key:search`, then `type:` for a name) and a gamepad's buttons (`pad:y`, `pad:select`,
`pad:dright`, `pad:a`), which is how the row of letters a gamepad searches with was
seen. It waits for a frame before each picture, and a window covered by another draws
none: keep the menu's window in view. `CONSOLE_SHELF_TRACE=1` has the menu print the
frames it drew a second, every five seconds while the games list shows, and
`CONSOLE_SHELF_TRACE=free` does it without waiting for the screen, to see how long a
frame takes.

`--about` opens the About screen at the start. `CONSOLE_ABOUT_FAKE=/some/file.json`
puts the values in that file over the real ones (`{"power_low_now": true}` shows the
warning).

The Wi-Fi screen works on a Mac against a made-up Wi-Fi: `--wifi` opens it at the
start, and `CONSOLE_WIFI_FAKE=/some/file.json` gives `wifi.py` the networks in that file
in place of `nmcli` (its shape is in `Fake` in `pi/wifi.py`). `dev/shots.gd` has a
`type:` step for typing a password. `python3 pi/dev/test_wifi.py` tests `wifi.py`
against a stand-in for `nmcli` that answers as the Pi's did (14 tests, 10 s).

A screen saver shows on a Mac as on the Pi: OK on its row of the Screen screen, or the
menu started with `CONSOLE_IDLE=5` once one is chosen. `godot --headless --path
pi/launcher -s "$PWD/pi/dev/test_savers.gd"` plays each of the seven through half an
hour of its own time with no window, in about a minute, and says how many games each
finished and how long they took (for Town: its errands, its days, the fish caught,
and the townsperson who did least). It ends with 1 if one has stuck.
`CONSOLE_SAVER_TRACE=1` has the menu print the frames a saver drew, every ten seconds.
`CONSOLE_TOWN=fair@520` starts Town on that day's event (`market`, `merchant`, `fair`,
`kites` or `none`) that many seconds into its 660-second day: 520 is the fair's
fireworks, 440 dusk. `pi/dev/saver_bench.gd` draws one saver as the resting menu does
and prints the frames drawn and its script's time every ten seconds; it opens no port
and writes no file, so it can run beside the menu (its comment has the command for a
screen in memory on the Pi, whose numbers are only comparable with each other).

The gamepad's server runs on a Mac too. `python3 pi/dev/test_pad_host.py` tests it with
a stand-in for the virtual controllers, and `session.py`'s way of stopping a game with
it (23 tests, 13 s). `python3 pi/pad_host.py --fake --port=18180` serves the page with no
game and prints each press, to try it in a browser. On a computer the arrow keys, Z, X,
A, S, Enter and Shift are its buttons, and Esc is Home.

On the Pi:

```sh
ssh pi@wizardbox.local
cat ~/console/console.log                                # the last session, with timings
python3 ~/console/dev/press.py right enter               # press keys in the menu
python3 ~/console/dev/press.py --pad dright a wait:5 home
python3 ~/console/vpad.py                                # make four virtual controllers, press Y on each
XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 grim shot.png   # screenshot
```

- `session.py` looks for newly plugged keyboards and gamepads every two seconds, so a
  press meant for it (the way back from a game) needs the virtual one there first:
  `press.py wait:2.5 esc:2.5`, `press.py --pad wait:2.5 home`.
- To open the Pi's remote in a browser on the Mac when the browser cannot reach the
  Pi (macOS gives the local network to the app that started it, and only its own
  tools such as `ssh` and `curl` have it everywhere): `ssh -N -L
  18080:127.0.0.1:8080 pi@wizardbox.local`, then `http://localhost:18080`.
  To try the Wi-Fi screen, tunnel to the cable's address instead
  (`-o HostKeyAlias=wizardbox.local pi@192.168.1.3`). `wizardbox.local` can answer with
  the Wi-Fi address, which goes away when the screen joins another network, and the
  tunnel goes with it.

## Boot, measured on the Pi 4 (seconds after the kernel starts)

| | |
|---|---|
| 5.7 | boot logo on screen |
| 14.6 | logo ends, menu starts loading |
| 19.7 | menu's first frame (the three-second intro, then the menu) |

After the rename (2026-11-20) the menu's first frame came at 20.3 s, and the opening
run and the logo then took 12.8 s to reach the menu: 11.6 s of intro, played a little
slow because the intro's clock moves at most 0.05 s a frame (see below).

Between the logo and the intro the screen is black for about five seconds. Most of it
is `cage` starting in the TV's 4K mode and then switching to 1080p, and Godot starting
up. `cage` has no option to start in 1080p.

## Known limits

- The guide and the remote have been checked on the Pi's own display with Chrome on
  a Mac as the phone (through the tunnel above), a virtual Xbox 360 controller and a
  virtual keyboard (`pi/dev/press.py`), and the page in WebKit and Chrome against a
  Mac. Nobody has yet scanned the code with a real phone or plugged in a real
  controller. Through the guide's first pages the graphics driver held 141 to 178
  buffers.
- The setup hotspot has been walked on wizardbox's own display with the stand-in Wi-Fi
  and the phone page in WebKit: the join code, then the address code once a "phone"
  was on it, Wi-Fi from the phone (after the TV's code), a wrong password with the
  hotspot back, the right one with the guide showing the new address's code. The
  three codes read back as they should (OpenCV). The real radio raised it once as root
  (TASK-10), and the console's user is now allowed to (pkcheck). Not yet: the cable out
  and a real phone joining it, which is what shows whether a phone stays on a network
  with no internet (an iPhone may), and how long a phone takes to find it again after
  a wrong password.
- The Wi-Fi screen has been worked from a phone page (WebKit through the tunnel), and
  checked on the Mac with a keyboard. Not yet with a real phone, a keyboard on the Pi,
  or on a new console that has no country set (wizardbox already had one). The
  country's helper has run once, through `wifi.py` by hand, setting wizardbox's own
  country again, and not from the screen. The Country row was worked on the Pi's own
  display with keys and a stand-in Wi-Fi (`CONSOLE_WIFI_FAKE`): asked, backed out of,
  and set to another country; not on the real radio.
- A Wi-Fi password crosses the home network unencrypted, from the phone's page to the
  console: the page is plain `http`.
- A phone that reached the console by the Wi-Fi address it is changing loses touch
  when the console moves to another network. The TV shows the new address.
- Hidden networks (no name) are left off the list, and networks that need a sign-in
  (802.1X, as at work) are listed but cannot be joined.
- On wizardbox, the Wi-Fi is too poor to play over where the Pi sits behind the TV:
  the link stalls for half a second to two seconds every second or two, on every
  network tried, while a Mac on the same network does not. It was not tried with the
  Pi moved.
- Any phone on the network can move through the menu, start a game, open the guide
  and About, take a controller on the gamepad page, or end the game with Home. Only a
  trusted phone can change the console (below). Someone on the network who can see
  the TV can still trust their phone.
- A trusted phone's token lives in its browser. A browser that keeps nothing (a
  private tab) gets a new one each time, and is asked again.
- The gamepad page has been worked by Chrome and WebKit on a Mac, with made-up
  touches. No finger has touched it on a real phone.
- With the menu's sounds on (the default), the menu's sound thread mixes silence
  between blips: about 6% of a core on wizardbox. That is beside what the games list
  costs now that its row of cartridges moves: 24% of a core while it shows. With
  another screen open, the system menu over the list, or the menu resting, it draws
  only on a change, as it did everywhere before.
- The games list draws 54 to 59 frames a second on wizardbox at 1080p, not a steady 60
  ([The games list](#the-games-list)). Timed without waiting for the screen, a frame
  takes 17 to 18.5 ms. Where it goes, each measured on wizardbox's own display
  (2026-11-24):
  - **A frame with nothing drawn: 11 to 12.7 ms.** Godot draws into a picture of its
    own and copies it to its window, and the compositor (`cage`) copies the window to
    the screen. The display's planes showed only `cage`'s own buffers
    (`/sys/kernel/debug/dri/1/state` and `framebuffer`), so no window is handed
    straight to the screen. Every game on the console pays these two copies. One try
    at the second (`WLR_EGL_NO_MODIFIERS=1` for `cage`) changed nothing. It has not
    been looked into further, and is the most there is to gain.
  - **The words: about 1 ms.**
  - **The code for phones: about 0.6 ms.** Timed without waiting for the screen, a
    frame at rest took 19.2 ms with it and 18.6 without. It is 88,000 pixels of
    picture, which is the cost: a code of six pixels to a square would be 39,000.
  - **The processor idles at 900 MHz while the list shows.** The menu takes about a
    quarter of one core, too little for Raspberry Pi OS's `ondemand` governor to raise
    the speed, so a frame takes longer at rest than while anything else is busy:
    samples taken as an SSH command ran were 15.4 to 17.4 ms. Held at 1500 MHz for 20
    seconds (`performance` in `/sys/devices/system/cpu/cpufreq/policy0/scaling_governor`,
    then put back), the list with the code drew 65 frames a second by the menu's own
    count. Nothing sets it yet: what it costs in heat and power, and whether to ask
    for it only while the list shows, has not been looked into.
  - **The shelf: about 4.7 ms**, nearly all of it the cartridges. On this Pi a pixel
    costs about the same whatever is drawn in it (about 3 ms for a million, 4 with a
    picture), so what counts is how many are drawn. The labels are drawn before the
    plastic under them (`render_priority` in `shelf.gd`), which saved 1.4 ms; the
    other way round cost 1.5 more. The squares behind the row cost nothing that could
    be measured, the floor about 1 ms. The old menu's backdrop, a full-screen 2D
    picture, cost 15 ms each time the menu drew: it has gone, and the background is
    the colour the screen is cleared to.
  - **Godot's depth pre-pass is off** in `project.godot`. On, it drew everything
    twice: a stand-in scene took 26.7 ms a frame with it and 18.6 without.
  - **The cartridges' edges are stepped.** Smoothing them (MSAA) took that scene from
    31 ms a frame to 77 at 2x and 95 at 4x. Drawing the 3D at half size and scaling it
    up was slower than drawing it whole (36 ms against 31).

  The screen at 720p (Menu, then Screen) has not been timed.
- The shelf has been worked on wizardbox's own display with a virtual keyboard
  (`press.py`): the row, a favourite, a change of cartridge, the Apps button, a search
  typed on keys, the Theme screen's copy, and Get Games started from it and left. A
  gamepad's search, with its row of letters, only on a Mac with scripted presses
  (`shots.gd`). The phone's three keys and its search box in Chrome and WebKit on a
  Mac, against a menu on the Mac. No finger has pressed them on a phone, and nobody
  has heard the two sounds a game's start makes (`leap` as the cartridge goes up,
  `land` as it is pressed home).
- A search finds titles only, and has no letters but A to Z, the digits and a space
  for a gamepad.
- The gamepad has no sticks, triggers or shoulder buttons. The virtual controller
  has them, and the page does not draw them.
- A game that reads only a keyboard ignores the gamepad, unless its `game.json` has
  `keys`: then each phone's buttons press those keys on a virtual keyboard instead
  (`vpad.KeyPad`). Seen on wizardbox with the pad probe as a keyboard game: a phone's
  A, B and Start pressed Z, X and Escape in it. Not yet tried with the store's games.
- A controller plugged in presses those keys too, as PortMaster's `gptokeyb` does for
  the same games (`session.py`'s `PadKeys`): its buttons by the same names, its D-pad
  and left stick the arrows' keys (the stick past half way, let go under 40%), all on
  one virtual keyboard, a key let go once nothing holds it. The game still sees the
  controller itself, as under PortMaster, so a game that reads it for some things
  gets both. A pad whose buttons were set up in the guide (no layout knew it) is not
  read this way. Played on wizardbox (2026-11-23): Voidbeat with a wired Xbox Series
  X|S pad, which the game ignored before.
- The page is plain `http`, so it cannot keep the phone's screen awake.
- On the Pi the opening run draws 16 to 21 frames a second, not the Mac's 60 (measured
  2026-11-20 with a probe since removed). Its pictures always loaded in time, and the
  driver held about 180 buffers. The graphics chip is the limit. Here each full-screen
  quad drawn with Godot's 2D shader costs about 9 ms at 1080p, a plain rectangle too:
  - the menu's backdrop, drawn behind the run though the run hid it: about 10 ms. It
    went on 2026-11-24, with the games list's shelf, and the run has not been timed
    since: hiding it measured about 24 frames a second;
  - drawing the world view onto the screen: about 10 ms;
  - each 960 x 540 layer: about 4 ms, with up to ten layers a frame in a dive.

  The
  world view could go further at 640 x 360 (`SHRINK` 3), or blitted straight to the
  screen with `RenderingServer.viewport_attach_to_screen`, which cost nothing measurable.
  None of this is done: the run is fine as it is for now.
- The sounds have been checked as numbers and in the Mac recording's mix (no clipping),
  not by ear. On the Pi, Godot finds no PulseAudio and falls back to ALSA. The TV's
  HDMI output (card 0) was open and running during the intro, but nobody has listened
  to it yet.
- What is painted in behind each layer is a guess (a smooth fill with the layer's own
  grain). It shows as a soft, plain patch where the near layers pull away from the
  hand, and for a few frames in some dives (most in the bulkhead's).

- "Shut down" has not been run (it would have left the Pi needing a power cycle). It
  uses the same code path as "Restart", which has.
- Wizard Siege is listed as "Keyboard and mouse" from reading its code (WASD or arrows
  to move, mouse to draw runes). Nobody has played it that way on the Pi yet.
- Fonts are Jersey 10 and Jersey 25, under the SIL Open Font License
  (`pi/launcher/fonts/OFL.txt`).
