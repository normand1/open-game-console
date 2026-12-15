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
point where the next is waiting. Each painting is cut into four layers by distance,
along the edges of the things in it, and what each layer hides behind the nearer ones
is painted in as pixel art, so running in, the near walls, arches and vines rush past
while the far ones hardly move, and in a dive everything nearer than the doorway flies
past the camera. It ends with the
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
   opens a remote in the phone's browser: arrows, OK, Back and Menu, and four keys
   for the games list (Fav, Apps, Find and Store). The page says so
   once a phone is in. A console with no network yet takes four counted steps here,
   from its own Wi-Fi to the home network: [Wi-Fi](#wi-fi) has them.
2. **Got a game controller?** Plug one into a USB port and press a button on it. The
   page names the controller it found, then says that it works.
3. **Ready to play.** How to choose a game, and what is connected.

Any of a phone, a gamepad or a keyboard turns the pages, and the hints at the foot of
the screen name the buttons of whichever was last pressed. Closing the guide writes
`~/.config/console/guide-seen`, and the console goes straight to its menu from then
on. To see the guide again, choose **Controllers** in the system menu, or delete that
file and restart. An image made from a Pi that has been set up must not carry the file.
After the guide comes one question, whether children will use the console
([For children](#for-children)).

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

### For children

![The question, as a console asks it at a start](docs/children.png)

The console asks whether children will use it, and the answer changes what it offers.
It is Yes until somebody says otherwise, and a console set for children:

- **Leaves YouTube out of the streaming services**, and has **YouTube Kids** there
  ([Streaming services](#streaming-services)). Any entry whose `game.json` says
  `"children": false` is left out the same way, of both rows and of a search
  (`library.gd`): YouTube's says so.
- **Closes the Internet Archive in Get Games.** It is listed as closed, saying why,
  and nothing turns it on, whatever `~/store/config.json` says: the Archive keeps its
  games for research, and some are made for adults
  ([store/README.md](../store/README.md#internet-archive)). Games installed from it
  before stay in the menu and play. GOG, a player's own account of games bought, is
  left as it is.

The question comes once by itself: on a new console, after the controller guide, and
at the first start of a console updated from a version that had no such question,
rather than YouTube going with nothing said. It opens on Yes. OK keeps the answer
chosen, and Back what was set before, which on a console never asked is Yes. Either
way it is answered, and not asked again. **For children** in the system menu asks it
again at any time, opening on the answer kept; a phone the console does not trust yet
types the TV's code first, as for Wi-Fi. The games list changes at once, and Get Games
reads the answer each time it starts.

The answer is in `~/.config/console/children.json` (`{"children": false}` for No),
which `launcher/children.gd` reads, and Get Games' `main.py` too. A file that cannot
be read leaves the console set for children, and so does a factory reset, which
erases it: the question then comes again. `--children` opens the screen at the start,
and `--no-guide` leaves the question unasked along with the guide. A console with no
network and nothing but phones cannot answer it, since phones need the network: if the
console raises its own Wi-Fi while the question waits, the question gives way to the
guide, and comes again as the guide closes.

It is a choice, not a lock: anyone at the console with a controller can change it, as
they can every setting a keyboard or a gamepad reaches.

Checked, on the Mac only, 7 Dec 2026: `godot --headless --path pi/launcher -s
"$PWD/pi/dev/test_children.gd"` (45 checks: the answer kept and read, the presses,
files that say little, and the list with and without children), and the store's tests
of a closed source. In Godot (`dev/shots.gd`): the question at a start, No, both tapes
in the streaming row, For children from the system menu, Yes, and YouTube gone from
the row and from a search, with no restart. Get Games' page in WebKit and Chrome and
its TV screen, with the Internet Archive closed. Not yet on a Pi, a TV or a real
phone.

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
  kernel's own drivers, and an Xbox Series pad the kernel's `hid-microsoft`, with the
  settings below. Tried on wizardbox with no pad in reach (the radio came on, the scan
  found none, the radio went off), and against a stand-in for `bluetoothctl`
  (`python3 pi/dev/test_bluetooth.py`, 6 tests). One real pad has been paired, an Xbox
  Series pad, and it did not work: below.
  The ten seconds of looking hold up the Wi-Fi: on wizardbox, pinging the router over
  Wi-Fi while the radio looked, the slowest replies took 3 to 4 seconds, past anything
  with the radio off or on and idle (which made no difference). A phone working the
  screen over Wi-Fi may stall then; nothing looks while a game runs. A paired pad in
  use is untested (TASK-24 #6).
- **An Xbox Series pad pairs with bluez as it comes, and then does nothing.** Seen on a
  Pi 5 on 6 Dec 2026, its own radio, with an Xbox Series X|S pad (045e:0b13 over
  Bluetooth, firmware 5.09) paired from the Bluetooth screen. The screen said
  connected, and bluez had the pad paired, bonded and trusted, but its light kept
  blinking fast and no button arrived. The kernel made its input device twice, a
  minute apart, and each was gone again.
  [xpadneo's troubleshooting guide](https://github.com/atar-axis/xpadneo/blob/master/docs/TROUBLESHOOTING.md)
  has it as "Controller Keeps Blinking After Pairing", reported on a Pi's own radio
  with this pad and firmware: the pad takes the pairing as unfinished until the host
  has sent its identity key, which bluez sends only with privacy on, and it wants to
  be heard every 7.5 to 11.25 ms where the kernel offers 30 to 50.
  - `setup-pi.sh` writes that guide's settings into `/etc/bluetooth/main.conf`, between
    its marks at the head of their sections: `Privacy = device` under `[General]`, and
    `MinConnectionInterval = 7`, `MaxConnectionInterval = 9`, `ConnectionLatency = 0`
    and `ConnectionSupervisionTimeout = 200` under `[LE]`. It starts bluez again when
    the file changes, on a console that is running, and `undo` takes them out.
    `os-image/check.sh` looks for them on an image.
  - A pad paired before the settings is forgotten on the Bluetooth screen and paired
    again. So is a pad whose pair button has been pressed since, which wipes its key.
    The guide's `JustWorksRepairing` would let such a pad pair again by itself, with
    nobody asked; it is left out.
  - On that Pi 5 the kernel took the settings
    (`/sys/kernel/debug/bluetooth/hci0/conn_min_interval` and its neighbours, and
    `privacy` in `btmgmt info`). Not seen yet: the pad working after a fresh pairing,
    a pad coming back after a restart, another maker's pad paired with privacy on (the
    guide says it stops a few unrelated devices pairing), and any of it on a Pi 4.
  - Newer firmware is said to mend it at the pad's end: the Xbox Accessories app on
    Windows, or an Xbox. Godot 4.7.2 carries the pad's layout over Bluetooth at this
    firmware (`050000005e040000130b000009050000`).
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
- The Xbox wireless dongle is the gap: it needs `xone`. Over Bluetooth `xpadneo` is
  the fuller driver for an Xbox pad, where the kernel's own reads it here (above).
  Both are built again for each kernel (DKMS), and neither is installed. An older
  Xbox One pad, whose Bluetooth is not the low-energy kind, is not tried.
- `joystick` (for `jstest`) and `evtest` show what a pad sends. They are in apt, not
  installed.
- **Real pads tried**, both by cable, on wizardbox (2026-11-23 and 24):
  - An Xbox Series X|S pad (045e:0b12). It played Voidbeat through the keys it presses
    ([Known limits](#known-limits)), and the owner played a game with it.
  - A cheap SNES-style "USB Gamepad" (DragonRise, 0079:0011). Its driver
    (`hid-generic`) gives its ten buttons a joystick's codes (`BTN_TRIGGER` to
    `BTN_BASE4`), not a gamepad's, and its D-pad is two axes. Games read it through
    SDL's layouts, which know it as "Retrolink SNES Controller": the owner played
    Sonic Robo Blast 2 with it, with nothing set up. The console's own readers in
    `session.py` read the kernel's codes, found no Start or Select on it, and Start +
    Select held did not leave the game. Now `pi/pad_layout.py` asks SDL2 (the image's
    `libsdl2-2.0-0`, in a process of its own, for a tenth of a second) for the layout
    of each pad that comes through as a joystick, and `session.py` reads its buttons
    through that: Start + Select then left SRB2, and its buttons press a keyboard
    game's keys by their right names. The log says which pads it read that way
    (`controller /dev/input/event5: read through SDL's layout for ...`). It has no
    Home button.
  - Not yet seen: the guide's second page naming either pad, the menu worked with the
    SNES-style pad, and Home or Start + Select leaving a game on the Xbox pad (TASK-2).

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

### A touchpad for games played with a mouse

A game whose `input` has `mouse` (Get Games' DOS games from GOG and the Internet
Archive, and every ScummVM game) gets a touchpad on the same page and port as well as
the gamepad, and each has a key to switch to the other (Touchpad, at the gamepad's top
left; Gamepad, beside Keyboard). The console says so as the phone joins. A phone opens
on whichever of `mouse` and `pad` the `input` names first: GOG's strategy and adventure
games open on the touchpad, its action games and the Archive's games on the gamepad.

- **Dragging** on the pad moves the pointer of one virtual mouse (`vpad.Mouse`), which
  every phone moves between them. A quick, still **tap** clicks, and two fingers
  tapped together right-click. A tap's click is held down 70 ms: some DOS games only
  look at the mouse now and then, and miss a shorter one.
- **Left** and **Right** are the mouse's buttons, down for as long as a finger holds
  them, so a drag is Left held under one thumb while the other moves on the pad.
- **Keyboard** opens the phone's keyboard as on the gamepad, with the keys a DOS game
  asks for that a phone's keyboard has not: Esc, Tab, Space, the arrows, Page Up and
  Down, F1 to F12 (each down as long as it is held), and Ctrl, Alt and Shift, which
  stay down from one tap to the next (for Ctrl and a click), and are let go as the
  keyboard closes.
- **Home**, held, ends the game, as on the gamepad.
- A phone that drops lets go of every button and key it held, unless another phone
  holds the same one.
- The page sends a move at most once a frame. The compositor speeds a fast stroke up,
  as it does a real mouse's, and the page scales the finger's travel by 1.5.

Checked: `dev/test_pad_mouse.py` (moves, clicks, the wheel, held keys, what a phone
should not send, a phone dropping, which view a phone opens on, and `session.py` giving
the touchpad). A phone played a DOS strategy game on it on wizardbox for three minutes,
2026-11-26, keyboard and all; how it felt is not yet written down. The page in
WebKit and Chrome at an iPhone's size, sideways and upright, with a drag, a tap, Left,
F1 and Ctrl walked through `pad_host.py --fake --mouse`. On wizardbox, 2026-11-26, a
virtual mouse made through `/dev/uinput` moved a DOS strategy game's pointer in DOSBox
under `cage`. Not yet: a real phone's finger on the pad, and how the speed
feels.

### Custom gamepads

A game can have gamepads of its own: a layout of buttons made for it, offered to its
players beside the standard gamepad (and the touchpad, for a game played with a
mouse). Each is one JSON file in `pi/gamepads/`, and that folder is the index: a layout
lists the games it is for by their folder names in `~/games`, and as a game starts
`session.py` hands the pad host every layout that lists it (`custom_gamepads.py`, whose
docstring is the layout's form). Each phone is sent them as it joins, asks once which
to use, keeps the choice for that game (in the browser's storage), and **Gamepads** at
the top left changes it. A layout's controls sit where it puts them, as shares of the
space below the top strip, and press keys on the console's virtual keyboard or the
phone's controller's buttons; the top strip keeps Gamepads, Keyboard and Home.

- **A family of games**: a name in a layout's `games` that ends `-*` is every game
  whose folder name starts so. The ROMs a computer sends are named by the console
  (`rom-snes-...`), so each system's pad is one layout: `pi/gamepads/rom-*.json`, five
  for the eight systems
  ([From a computer](../store/README.md#retroarch) has the list). A layout made for
  one game by name is offered before its family's.
- **`"first": true`** in a layout: a phone that has chosen nothing for the game opens
  on it and is not asked. For the pad a game was made for, as a ROM's is. The Super
  Nintendo's worked its games' menus on a Pi 5's TV from the page in Chromium; the
  other four have pressed their buttons in Chrome and WebKit on a Mac and played
  nothing.
- **`"strip": "bottom"`** in a layout: the page's strip (Gamepads, Remap, TV, Keyboard
  and Home, with its line of words) is at the foot of the phone, and the layout's
  controls start at the phone's top edge. For a pad with buttons that belong at that
  edge: the Super Nintendo's has its L and R there, 9 of a screen's 390 points down
  from it, since its owner means to print a cover for the phone with a button on top
  that taps each (asked 6 Dec 2026). Seen in Chrome and WebKit on a Mac, sideways and
  upright, every control pressing its button; on no phone and no console yet. That
  cover is drawn, for an iPhone 17 Pro, from where this layout's controls are on the
  page ([phone-cover/README.md](../phone-cover/README.md)): a test fails when they
  move without it.
- **Adding one** is one file in a pull request, no code: the agent skill
  [`.claude/skills/add-custom-gamepad/SKILL.md`](../.claude/skills/add-custom-gamepad/SKILL.md)
  has the steps, from finding the game's id to the pull request.
- `python3 pi/custom_gamepads.py` checks every layout (or the files it is given), and
  `dev/test_custom_gamepads.py` checks them all with the rest of the tests. A layout
  that fails its check is left out on the console, and the log says why.
- `python3 pi/pad_host.py --fake --layout=gamepads/NAME.json` serves the page with a
  layout to try in a browser, and prints each key it presses.
- The first is Traffic Department 2192's, **Hoverskid**
  (`pi/gamepads/traffic-department-2192.json`): the arrows on a D-pad, Fire, Boost
  (its afterburner, Insert), IR (infrared, Alt), Ship (Tab), Radio (F6), Talk (Space),
  Menu (Esc) and Yes (Y), all from the game's own words, but for Fire, which is Ctrl
  and not yet confirmed in the game.
- **Tetris (1986)** from the Internet Archive (`pi/gamepads/tetris-1986.json`): the
  game moves with 7 and 9, turns with 8 and drops with Space or 4, as its own help
  says, none of them on the standard gamepad. The D-pad presses 7, 9, 8 and 4, with
  Turn, Drop, Next (1), Faster (6) and Enter. The keys were seen moving its pieces on
  wizardbox's TV (pressed with `press.py`), and the layout pressed each in Chrome and
  WebKit through `--fake --layout`; no phone has played it.
- **YouTube remote** for the streaming service YouTube (`pi/gamepads/youtube.json`,
  for `youtube`, its folder's name, and marked `first`): a D-pad, OK (Enter), Back
  (Esc), Play/Pause (Space), Rewind (J) and Forward (L), the keys YouTube's page for
  TVs was seen to act on ([Streaming services](#streaming-services)). Each control
  pressed its key in Chrome and WebKit at an iPhone's size, sideways and upright,
  through `--fake --layout`, and the page opened on it unasked; the keys were pressed
  on the page itself from the Mac's Chrome. No phone, console or TV yet.

Checked: `dev/test_custom_gamepads.py` (every layout in the index, a layout's mistakes
refused with words, a game getting only its own, the pad host sending them and its
keys pressed, `session.py` handing them over). Hoverskid in WebKit and Chrome at an
iPhone's size through `--fake --layout`: the choice on joining, kept after a reload,
its controls sideways and upright, and Fire, Boost and the D-pad pressing their keys.
Not yet on a console with a real phone.

### Remapping buttons

**Remap**, at the top of the console's gamepad (beside TV, on the standard gamepad and on
a game's own), lets the players make any of the gamepad's buttons press a key of a
keyboard or a mouse button instead: for a game that wants a key the gamepad has not, or
a click. A button is chosen (A, B, X, Y, Start, Select, the D-pad's four, and LB and RB
when one of the game's own gamepads has them), then what it presses: Left, Right or
Middle click, or a key (Esc, Enter, Space, Tab, Backspace, Shift, Ctrl, Alt, the arrows,
A to Z, 0 to 9, F1 to F12, and the rest of `vpad.KEYS`), or "as it was". Remapped
buttons show in coral; "Every button as it was" puts them all back.

The remaps are the game's: for every phone at once, and kept for its next start in
`~/.config/console/remaps.json` (`{"game id": {"a": "key:space", "x": "mouse:left"}}`),
read by `pad_host.py` as the game starts. A remapped button presses its key on the
virtual keyboard typing uses, or its button on the virtual mouse a touchpad moves (made
for it, as the game starts or when first chosen); the rest press the controller's
buttons as before. "As it was" is the gamepad's own button, or, for a game played as a
keyboard, the key its entry gives it (`keys`). Everything held is let go as a remap
changes, so no key is left down. They are the phones' gamepad's alone: a controller
plugged into the console is not remapped. A factory reset forgets them.

Checked: `dev/test_pad_host.py` (a press of each reaching the keyboard and the mouse,
the remaps kept for the game's next start and for every phone, refused targets, taking
them back), and the page walked in WebKit and Chrome, on the standard gamepad and a
custom one, against `python3 pi/pad_host.py --fake --remaps=FILE`. Not yet tried in a
real game on the TV.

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

**A console with no network makes its own.** With no address for three seconds (no
cable, no Wi-Fi), the menu runs `wifi.py setup`. That does nothing while
NetworkManager is partway through joining a network or a cable is getting its
address, joins a saved network in reach if it can, and otherwise raises the setup
hotspot: a WPA2 network with a new name and password each time (`Console-` and four
letters, eight more for the password, from letters no one mixes up on a TV), the
console at `10.42.0.1`, not joined again by itself at the next start. While `setup`
has raised nothing the menu asks again every ten seconds. A cable plugged in while
the hotspot is up takes it down. After a game the menu starts again and asks
`wifi.py` for the hotspot already up, and the games list shows its name and password.

The guide's first page then walks the phone to the home network in four steps, and
its title counts them. Until the hotspot is up the page says a code is coming, and
asks only for a phone: nothing sends a new owner for a cable, unless this console's
own Wi-Fi cannot start at all.

1. **Scan to join Wi-Fi.** A code a phone's camera offers to join
   (`WIFI:T:WPA;S:...;P:...;;`), with the name and the password in words, and the
   word that a second code follows.
2. **Scan the new code.** Once a phone is on the hotspot (the kernel's ARP table has
   heard from one, looked at twice a second), the code becomes the menu's address
   there, `http://10.42.0.1:8080`. The TV chimes, and for twelve seconds the code
   blinks in a frame under the words NEW CODE: the first owner of a console scanned
   the first code, saw the square change, and did not know to scan again.
3. **Choose your Wi-Fi.** With the phone on the remote, OK opens the Wi-Fi screen,
   and Back from there returns to this step. The list is the one scanned before the
   hotspot went up, or at the last look below, as the radio cannot scan while it
   serves.
4. **Scan one last time.** A join takes the hotspot down first, as the radio cannot
   do both, and the phone is told it is about to lose the console. A right password
   keeps it down, and the guide shows the code for the console's address on the home
   network, for the phone to follow it there.

Once that phone has followed, the page says **You are connected**, with a tick where
the codes were: the console is on the network named, the phone is its controller,
and OK opens the games (on the phone's page too: "Press OK to open the games").
Before that page the steps ended on the guide's ordinary first page, with no step in
its title, and its first owner could not tell that the four steps were over or what
to press. The page stays if the phone locks a moment later, and Right still turns to
the guide's other two pages.

**A join that fails brings the console's own Wi-Fi back.** A wrong password, a
network that would not let the console join, a
network that has gone out of reach, a router that gives no address in 30 seconds
(`CONSOLE_WIFI_ADDRESS_WAIT`), or `nmcli` failing in any other way: `wifi.py join`
ends each by raising the same hotspot again, and a new one if that will not come
(the answer's `"hotspot"`, with the new name and password in `"raised"`). The phone
that asked is off it by then, so the Wi-Fi screen closes and the guide is back at
step 1 with the code that joins, and its status line says what went wrong: "Wrong
password for Elmwood. Scan to try again". And should a console ever be left on the
Wi-Fi screen with no network and nothing pressed for a minute
(`CONSOLE_HOTSPOT_AFTER_WIFI`), it raises its own Wi-Fi from there too. Before
0.3.5 a join that got no address left the hotspot down, and the Wi-Fi screen stayed
open with no code on it: a new console's first owner typed a password, the join
failed, and nothing but a keyboard could reach the console again.

**And it looks for its home network again.** The radio cannot scan while it serves
phones: on wizardbox `nmcli` listed one network where it had listed six, the home
network not among them, and `iw` said the device was busy. So NetworkManager never joins a saved network while the hotspot is up, and a
router that starts after the console would leave it on its own Wi-Fi for good. That
happened on 3 Dec 2026: wizardbox started with no saved network in reach in its first
47 seconds, raised the hotspot, and sat on it for five hours, until its owner joined
the home network again by hand. Now, while the hotspot is up, the menu runs
`wifi.py rejoin` now and then:

- Only with a network saved, no phone on the hotspot and the Wi-Fi screen closed. A
  console that has never joined a network never looks, and a phone that is setting
  one up is not cut off.
- The first look comes a minute after the hotspot, and each wait is twice the last, up
  to ten minutes: one, three, seven and fifteen minutes in, then every ten.
- A look takes the hotspot down, waits for the radio's list (empty for 5.4 s after it
  stopped serving, then seven networks), and joins the strongest saved network in it.
  With none to join, the same hotspot comes back, name and password, so the code on
  the TV stays good, and the list is kept for the Wi-Fi screen.
- A saved network that will not join is tried at three looks and then left alone
  until a hotspot is raised anew: a router just started may not answer yet, and one
  whose password has changed never will.
- When a look joins, the menu is as it would have been had the router been there at
  the start. The guide closes, if only the hotspot opened it and nothing has been
  pressed since, so the menu can rest and can ask about an update.

On wizardbox's radio (3 Dec 2026, scripts left running on it while its Wi-Fi was away):
a look with nothing to join (the list of saved networks made up, so that none was in
reach) took 6.5 s and brought back the same name and password at `10.42.0.1`; and the
menu's own look, a minute after it learned of a hotspot raised under it, had the
console on its home network 6.7 s after the hotspot went down, the games list showing
the code for its address there. On the Mac with the stand-in Wi-Fi, the
guide the hotspot opened closed when a look joined, and stayed open when a button had
been pressed in it. Not seen: a router that really starts late, and a saved network
that refuses.

`CONSOLE_HOTSPOT_AFTER=5` makes the wait five seconds, and `CONSOLE_REJOIN_AFTER=5` the
wait before the first look. With `CONSOLE_WIFI_FAKE`, the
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
- NetworkManager asks again in the same way when the network never let the console in:
  the radio asked to join, was refused or not answered, and no password was ever
  tried. `wifi.py` tells the two apart from the radio's own lines in the system's
  log since the join began (`journalctl -u wpa_supplicant`, which the console's user
  may read): "Associated with" means the network let it in and the password was put
  to it, and `CTRL-EVENT-ASSOC-REJECT` with no such line means it never was. The
  answer is then `"why": "refused"`, and the TV says "Elmwood would not let the
  console join", where it used to say the password was wrong. A log that cannot be
  read leaves it "wrong password", as before. Seen on a Pi 5 on 5 Dec 2026: five
  tries at a 5 GHz network, each refused in under a second (status 16, the radio's
  word for a join that did not complete), and the TV blamed a password that was
  right. Why that network refused is not known. A 2.4 GHz network beside it was
  refused once and joined three seconds later, by the radio's own second try.
- Out of time while NetworkManager waits for the router to give an address, the
  password was right. The profile is kept, NetworkManager keeps trying, and the TV says
  it is waiting for an address. This happened on wizardbox, whose Wi-Fi is poor where it
  sits.
- `setup-pi.sh` gives the console's user two things. A polkit rule lets it scan and
  join (`/etc/polkit-1/rules.d/50-console-wifi.rules`). A sudoers line lets it run one
  root command, `/usr/local/sbin/console-wifi-country` (a copy of `pi/wifi-country.sh`,
  owned by root), which sets the country through `raspi-config`, or on an Orange Pi 5,
  whose system has no `raspi-config`, in Armbian's boot settings
  (`/boot/armbianEnv.txt`).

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

**On an Orange Pi 5** the same files run, on Armbian in place of Raspberry Pi OS:
[os-image/orangepi5](../os-image/orangepi5/README.md) builds its card, and has what
the software tells apart there (the sound cards' names, the boot settings, the Wi-Fi
country, a console with no Wi-Fi radio) and what does not work on it. `setup-pi.sh`
writes its quiet boot into `/boot/armbianEnv.txt` where a system has one, and
`sh pi/dev/test_boot_settings.sh` tests that on copies of both systems' files (49
tests). No Orange Pi 5 has run any of it.

**On an Orange Pi 4 Pro** the menu starts on an X server and not under cage: the
graphics driver there, the chip maker's own, draws for X11 programs alone, and a
program that draws with it under cage crashes as it starts. `/etc/console/display`
holds `x11` on such a console (`CONSOLE_DISPLAY=x11 sh pi/setup-pi.sh` writes it),
`pi/start-console.sh` then starts `xinit` with `pi/x11-session.sh`, a window manager
that gives each window the whole screen and the session, and `session.py` sets the
screen's size with `xrandr` and names `x11` to Godot. One board runs the menu so
(13 Dec 2026), started from its image and set up from its owner's phone. Its maker's
kernel has no `uinput`, which the console's virtual controllers are made through:
the board's image carries it as a module built for that kernel, and a phone was a
gamepad in a game there. Its driver has OpenGL ES alone, so the image also has a file
of what every game needs in its environment to draw with it, `/etc/console/game-env`
(a `NAME=VALUE` a line), which `session.py` reads each time it starts a game
(`board_env()`); a console with no such file gives a game nothing more.
[os-image/orangepi4pro](../os-image/orangepi4pro/README.md) builds that image, and
has what was found and what is unchecked.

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
stand in for a stick, and `python3 pi/dev/test_usb.py` tests it. Only a
stand-in has been tried: no real stick has been plugged in yet.

A game that lists `hands` in its inputs adds [Motion Tracking Test](../motion-tracking/README.md)
to **Apps** when installed from a stick, sent from a computer or installed by Get
Games. Opening the test offers to fetch the hand tracker if needed.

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
| `info` | One short line under that, for players or controls: about 75 letters beside the pictures of three ways of playing. A longer one is cut with an ellipsis. Optional. |
| `input` | How the game is played: a list of any of the five values below. Optional, but see under them. |
| `command` | Run by `sh` inside the game's folder. `$GODOT` is the Godot binary. |
| `keys` | For a game that reads only a keyboard: which key each button presses, on a phone's gamepad or on a controller plugged in (whose left stick steers as its D-pad), such as `{"a": "z", "b": "x", "dup": "up", "start": "esc"}`. Buttons are the gamepad page's (`a b x y lb rb select start dup ddown dleft dright`), keys are `vpad.py`'s names (letters, digits, `up down left right enter space esc tab shift ctrl alt backspace`). Optional. |
| `cover` | Image file name, `cover.png` if left out. Any size; the middle square is used, as the label of the game's cartridge. A game with no cover has its initial for a label. |
| `app` | `true` for something that comes with the console and is not a game: the camera test, Get Games. The Apps button lists only these. Optional. |
| `streaming` | `true` for a streaming service: it is in the list's other row, on a video tape ([Streaming services](#streaming-services)). Optional. |
| `children` | `false` for an entry not made for children: on a console set for children it is in neither row of the list and no search ([For children](#for-children)). YouTube's says so. Optional. |
| `needs` | A program the entry cannot start without, and how the console fetches it: `{"program": "chromium", "what": "a web browser", "about": "One line for the screen that asks.", "setup": "sh ../setup-browser.sh"}`. While `program` is not on the console (a name looked for along `PATH`, or a whole path, `~/` for the home folder's), OK opens a screen that says what is needed, and fetches it with `setup`, a command run by `sh` in the entry's folder ([The browser](#the-browser) has what such a command says). Only `program` is required. Optional. |

| `input` | The game is played with |
|---|---|
| `phones` | Phones, on a page the game serves itself on port 8080 ([CLAUDE.md](../CLAUDE.md) has what that page must do). |
| `pad` | A game controller. |
| `mouse` | A mouse: phones get [a touchpad](#a-touchpad-for-games-played-with-a-mouse) in place of the gamepad. |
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

**A game may name the game to start after it.** Get Games does, for Play on a game it
installed. As it ends by itself, it writes `{"id": "itch-cave-game"}` (the folder's
name in `~/games`) to `$XDG_RUNTIME_DIR/console-play-next.json`, and `session.py`
starts that game at once, with no menu between: read from its `game.json` by the menu's
own rules (`read_entry`), served the gamepad as from the menu, and the menu after it
opens on it. A game that cannot start is named in the next menu's notice. The file is
taken once, cleared before every game, and ignored after a game stopped from Home.
`python3 pi/dev/test_play_next.py` tests it (14 tests).

**The menu may name a game for Get Games to open on.** The games list's Store page
button ([The games list](#the-games-list)) starts Get Games with one more word in the
menu's choice: `"show": "itch-cave-game"`, the chosen game's folder in `~/games`.
`session.py` gives it to the game it starts in `CONSOLE_SHOW` (`game_env`: no other
game is given one), and the menu after it opens on the game named, not on Get Games.
A name with a `/` in it, or a leading dot, is dropped. The same tests cover it.

**A game that ends by itself within 5 seconds of starting** (`QUICK_END` in
`session.py`), naming no game after it, is taken not to have started, and the next
menu's notice says so ("... stopped as soon as it started"), whatever its exit code.
DOSBox ends with 0 when the game it was to run cannot start: Tomb Raider from the
Internet Archive went straight back to the menu with no word until this (2026-11-29).

A Godot game reads `override.cfg` from the folder its pack is in, so each game keeps
its own settings. A game with a broken `game.json` still gets a tile, which says what is
wrong. The menu looks at `~/games` each time it opens, so a new game shows up the next
time you come back from a game or restart.

Keeping a game folder in `games/` here means `deploy.sh` puts it on the Pi. The repo
has none: `games/` is in `.gitignore`, for the entries of your own games. A large pack
can stay on the Pi alone: Wizard Siege's is 230 MB
(`~/games/wizard-siege/WizardSiege.pck`), and only its `game.json` and cover are copied.

## Controls

| | Phone | Gamepad | Keyboard | TV remote |
|---|---|---|---|---|
| Choose a game | ← → | D-pad or left stick, left and right | ← → | ← → |
| Put it on another cartridge | ↑ ↓ | D-pad or left stick, up and down | ↑ ↓ | ↑ ↓ |
| Play | OK | A | Enter | OK |
| Mark it a favourite, or not | Fav | Y | F | none |
| List only the console's apps | Apps | X | Tab | none |
| Show the streaming services, or the games again | Stream | LB | V | none |
| Search by name | Find | Select | / | none |
| Open its page in Get Games, for a game from there | Store | RB | G | none |
| List every game again | Back | B | Backspace | Back, when the TV passes it on |
| System menu (see below) | Menu | Start | Esc | Play or Pause |
| Choose a row in it | ↑ ↓ | D-pad or left stick | ↑ ↓ | ↑ ↓ |
| Play a game with no page for phones | the console's gamepad | the controller | the keyboard | the arrows and OK, as a keyboard's arrows and Enter |
| Back to the menu from inside a game | hold Home on the console's gamepad for 1 second, or the game's own way out | Home, or hold Start + Select for 1 second | hold Esc for 2 seconds | press Play 3 times within 2 seconds |
| The TV's volume, the console on its screen, the TV on and off | TV, on the remote, the console's gamepad and Get Games ([below](#the-tv-menu-on-phones)) | none | none | the TV's own buttons |

The way back from a game with a gamepad, keyboard or TV remote is handled by the
console, not the game, so it works in games that have no quit button. So is Home on
the console's gamepad page. A game that serves its own page for phones has only what
that page gives.

### The TV's remote

A TV can pass its own remote's presses to what is plugged into it, over HDMI (CEC:
Samsung calls it Anynet+, LG SimpLink, Sony Bravia Sync). As the console starts,
`pi/tv_remote.py` (run by `session.py` beside the first menu, so nothing waits for it):

- joins the TV's CEC bus as a player, named "Game Console" (or `CONSOLE_NAME`, if it
  is 14 letters or fewer), with `cec-ctl` (from `v4l-utils`, which Raspberry Pi OS
  Lite has);
- gives the remote's OK, Back, and play and menu buttons keys the menu reads. The
  kernel turns the presses into keys on an input device beside each HDMI port
  (`vc4-hdmi-0`), and names OK `KEY_OK` and Back `KEY_EXIT`: under `cage` neither has
  a name, and Godot never heard them. They become Enter, `KEY_BACK` and
  `KEY_PLAYPAUSE` (`KEYMAP`, set with the `EVIOCSKEYCODE_V2` ioctl);
- asks the TV to wake and show the console (Image View On, then Active Source);
- if the TV answered, leaves `$XDG_RUNTIME_DIR/console-tv-remote`, and the menu words
  its hints for the remote (OK, Back, Play) until something else is pressed. The
  remote has nothing for a favourite, the Apps button or a search, so those hints
  name the phone's keys.

A TV that answers nothing costs nothing: the log says so (`TV remote: no TV answers
on ...`), and the menu does not wait.

Tried on wizardbox with a Samsung TV (CEC 1.4, its "Anynet+" on), on the evening of
2026-11-24:

| On the remote | The menu gets | Seen |
|---|---|---|
| Arrows | the arrow keys | every time; they moved the menu |
| OK | Enter | every time; it started a game |
| Back | Back | twice in the first trial, then never (below) |
| Play, Pause | Play/Pause | every time, in a game; on the menu not yet tried |
| Fast-forward | nothing the menu reads | every time |
| Home, the coloured buttons | nothing | never: the TV keeps them |

- The TV sends each press as one tap of about 80 ms, however long the button is held,
  and no repeats. A hold means nothing from it, so the way out of a game is Play
  pressed three times within two seconds (`TAPS_TO_LEAVE` in `session.py`); held for
  two seconds works too, on a TV that repeats. Not yet tried by a person.
- Back came twice in the first trial, with the menu on the TV, as CEC's Back (0x0d).
  In the next two trials it never came: the TV sent the arrows, OK, Play and Pause,
  and nothing at all for Back, once with a game on the TV. Why is not known. One
  guess is that a Samsung sends its Return only to its own makes, as a vendor message
  of its own (`libcec` reads one): told the console was a Samsung (`cec-ctl
  --vendor-id 0x0000f0`), the TV sent nothing new in 90 seconds with nothing pressed.
  Back has not been pressed since.
- The TV switched to the console when asked from an app (Netflix), and not while its
  own home screen was open: the console was listed there under "Now playing". The
  console can put the TV on standby (`cec-ctl --to 0 --standby`) and wake it (Image
  View On): both worked, by hand. The phones' TV menu sends both (next section).
- Not yet seen: the TV switching to the console at start, after power-on, with nothing
  else done; the hints in the remote's words; a TV of another make (TASK-31).

### The TV menu on phones

Every phone page the console serves has a TV key: the menu's remote (top right), the
console's gamepad (top right; on the touchpad, above Keyboard; on a custom gamepad,
beside Keyboard and Home), and Get Games (in its band). It opens a menu over the page,
laid out the way the phone is held:

- **Vol −, Mute, Vol +**: the console's own volume, in steps of 5 from 0 to 100, kept
  in `~/.config/console/volume.json` and set again before the menu and each game.
  Each sound card's default output on Raspberry Pi OS goes through a software volume,
  "PCM", from −51 dB to 0 dB (`/usr/share/alsa/cards/vc4-hdmi.conf`), and the menu
  and every game play through it: level 50 is −25.5 dB, and Mute is −51 dB. It cannot
  go louder than the TV is set. With a soundbar or receiver on the TV (CEC's address 5
  answering), the keys are its own volume keys instead, over CEC. A TV takes volume
  keys only from one of those: wizardbox's Samsung acknowledged them from the console
  and did nothing (2026-11-27). Held, Vol − and Vol + go on. Until a phone has changed
  it, the console leaves the cards as they are.
- **Show the console**: Image View On, then Active Source: the TV wakes if it must,
  and switches to the console's input.
- **TV on**: Image View On alone. **TV off**: Standby, to the TV alone.
- Two settings, kept in `~/.config/console/tv.json`: **TV off at shut-down** (on
  unless turned off): Shut down in the menu puts the TV in standby too (`session.py`'s
  `power`); a restart leaves it. **A phone wakes the TV** (off unless turned on): a phone
  opening the menu's remote, the first after none for two minutes, wakes the TV and
  shows the console (`remote.gd`). It is off by default because it takes the TV from
  whatever is on it.

As it opens it asks the TV whether it is on, and says the console's volume and the
settings; each press is answered in words on the phone ("The console's volume is 70%.",
"The TV is turning off.", or why not). `pi/tv_remote.py ACTION [ARG]` does each one
(`command()`, which prints `{"ok", "say", ...}`): the menu's remote runs it as a
program on a thread (`remote.gd`), the gamepad's server calls it on a thread of its own
(`pad_host.py`), and Get Games runs `~/console/tv_remote.py` (`POST /api/tv`). One
press is done at a time, with up to three waiting. Any phone may.

A TV in standby lets go of the console's HDMI port: the port reads as disconnected, and
the console has no CEC address. TV on and Show the console then wake it from the
unregistered address (15), which the kernel allows for Image View On alone, on every
HDMI port, as the TV's is not known; Show the console waits up to 12 s for the port to
come back before claiming the TV's input. The TV comes back at its own size, 4K on
most, which runs games out of graphics memory. So `session.py` watches the HDMI ports
(`watch_screens`) and puts a TV that comes back, turned on by any remote or plugged in
again, at the console's size, and the console's volume back, 1, 3 and 6 s after. The
kernel tells it of each port let go or taken again (`hotplugs()`: a uevent with
`HOTPLUG=1`, on the netlink socket udev itself reads), so a TV that lets go for less
than a second is caught too. Where there is no such word, it looks every 2 s.

Why the kernel's word, and not a look every 2 s (2026-11-30, on wizardbox, a Pi 5 with
its Samsung on HDMI 1): there the port stayed connected through standby, and the TV let
go of it 0.16 s after Image View On woke it, for 0.53 to 0.58 s. It did so on 6 of 8
wakes from a minute or more of standby, and not after 15 s. In that half second wlroots
drops the screen and makes it again at the TV's preferred mode, 4K at 30 Hz. The looks
every 2 s saw the gap on some wakes only, and a wake on 2026-11-29 stayed at 4K. The
port was not let go when switching between 4K and 1080p with the TV on, nor when
restarting the console, nor when the picture went and came back with the TV on. With
the kernel's word, two wakes and a TV turned on with the console running all ended at
1080p; one of them let go, and was put back 1 s after it returned. The kernel's command
line asks for 1080p (`video=HDMI-A-1:1920x1080@60`), but only the text console takes
it: `cage` takes the TV's preferred mode. The kernel's "User-defined mode not
supported" for that 1080p, logged each time the port is let go, does no harm.

**The menu rests while the TV shows something else.** `pi/cec_watch.py`, on a thread of
`session.py`, listens on each CEC adapter as a follower (which needs no root, where
`cec-ctl`'s monitor does) and keeps `$XDG_RUNTIME_DIR/console-tv-away` there while the
TV is not showing the console: off (it let go of the port, or said Standby), or on
another input (another device's Active Source, or the TV routing to another address).
Show and TV off from a phone set it too. While it is there the menu rests as it does
after five idle minutes, with the dim logo and never a screen saver, ticking ten times
a second (`_watch_tv` in `launcher.gd`), and it wakes when the TV shows the console
again. Any press wakes it as at any rest, so a wrong word costs nothing. Running games
are left alone. A follower also takes on what the kernel did for the console while there
was none: a message sent to it that nothing handles gets Feature Abort, and asked for its
path (Set Stream Path) it says it is the active source. Every message it hears is in
the console's log (`CEC cec0: 0 to f: ...`), which is how to learn what a TV sends.

Checked on the Mac: `python3 pi/dev/test_tv.py` (34 tests: the TV against a stand-in
for `cec-ctl` written from what wizardbox's Samsung answered, the console's volume and
the settings, shut-down, the port watcher and the kernel's word to it, and the
listener's decisions),
`dev/test_pad_host.py`'s, Get Games' `dev/test_store.py`, and each page's TV menu
walked in WebKit and Chrome, held sideways and upright, against stand-ins (`pad_host.py
--fake` has a TV that takes everything). On wizardbox: Show, TV off and TV on worked from
a phone (2026-11-27, the owner); the listener heard the TV's broadcasts as `pi`, with no
root. The size put back after the TV comes back was seen on the TV (2026-11-30, above).
Not yet seen on the TV: the console's own volume, the settings, and the menu resting
when the TV shows another input (what a Samsung says then is to be learned from the
log).

### A power button

A momentary push button on header pins 5 (GPIO3) and 6 (ground) can be the console's
power button. The printed cases have a hole for one, and their READMEs have the wiring.
There are two ways to set it up, each one line in `/boot/firmware/config.txt` and a
restart:

- **Off and on, on a Pi 4:** `dtoverlay=gpio-shutdown`. A press shuts the Pi down
  cleanly (systemd-logind takes it as the power key), and the next press starts it: a
  Pi 4 that has shut down starts when GPIO3 goes to ground. **Not on a Pi 5:** on
  wizardbox's Pi 5 a press shut it down, and the next did nothing (2026-11-29). A Pi 5's
  own power button, or one soldered to its J2 pads, does both.
- **Standby, on either:** `dtoverlay=gpio-key,gpio=3,keycode=148,label=console-standby`.
  The Pi stays on, and `console-standby.service` (`pi/standby.py`) makes the button a
  standby switch:
  - **A press** puts the TV in standby (unless a phone's TV menu turned off TV off at
    shut-down), closes the menu and any game, turns the picture off, and blinks the
    Pi's green light slowly. `/run/console-standby` is there meanwhile.
  - **A press in standby** turns the picture on, wakes the TV and switches it to the
    console (Show the console), and opens the menu, with its opening run.
  - **Held for 3 s** it shuts the console down, the TV with it, as Shut down in the
    menu does. A Pi 5 then starts only from its own button, or from the power plug.

  The overlay makes the button key 148 (`KEY_PROG1`), which nothing else on the console
  uses, and `standby.py` takes it for itself, so the menu and games never see it.
  `setup-pi.sh` installs the service on every console. Without that line it finds no
  button and does nothing. It runs as root, from root's own copy
  (`/usr/local/sbin/console-standby`), and runs `tv_remote.py` as the console's user.
  A press within 2 s of the last change is ignored. In standby a Pi 5 still draws a few
  watts, where one shut down draws almost none.

GPIO3 is also I2C's clock line, so neither way can share the header with an I2C device
on pins 3 and 5, which is why `setup-pi.sh` leaves the line to the owner.

Checked on the Mac and the Pi: `python3 pi/dev/test_standby.py` (14 tests: presses,
holds and the quiet time, finding the button among the input devices, what standby,
waking and a hold do, and the light put back by a restarted service). On wizardbox (a
Pi 5, its Samsung TV on HDMI 1), 2026-11-29: the overlay made the button an input
device of its own (`button@3`) that systemd-logind does not watch, and the service took
it. A standby and a wake run from the service's own code (not yet from the button): the
TV went into standby, the menu closed, the HDMI output went off (`dpms` Off) and the
light blinked; then the TV came back showing the console, the menu opened and put the
TV back at 1080p, and the light was as before. Not yet seen: a hold, a game running
as standby comes, and what the TV does with no CEC.

### The games list

![the five cartridges, a search being typed, and a game starting](docs/shelf.png)

Each game is on a cartridge with its cover for a label, and the cartridges stand in one
row on a floor, drawn in 3D. The chosen game's is at the front and the biggest thing on
the screen: it sways to show itself, and turns once round every six seconds. The others
run back along the floor to either side. Left and right slide the row one place, and
every cartridge turns once round as it goes. With seven games or more the row is a
ring: left of the first game is the last. Under the floor are the chosen game's title,
one line of its description, and its line of how it is played. That is the list's
first look. The Screen screen has another, a game shop to walk into, each game a box
on its shelf ([The game shop](#the-game-shop)), worked the same way.

- **Cartridges.** Up and down put the chosen game on another kind: Slab, Loaf, Pocket,
  Card or Disc. It turns once and comes round as the new kind, and is on it from then
  on. Until someone chooses, a game is on the kind its id gives it, so a new console
  shows all five. None copies a real cartridge. A streaming service is on a sixth
  kind, a video tape, and stays on it.
- **Starting a game.** The other cartridges clear the way. The chosen one tumbles up,
  drops into the opening of a deck made for its kind, in the theme's colours, and is
  pressed home. It takes a second. The phones are told the game is starting as it
  begins.
- **Favourites.** F, Y on a gamepad or Fav on a phone marks the chosen game with a
  star, or takes the star off. Favourites are listed first.
- **Apps.** Tab, X or Apps lists only what came with the console: the entries whose
  `game.json` says `"app": true`, and Get Games. The same button lists every game
  again, and so does Back.
- **Streaming.** V, LB on a gamepad or Stream on a phone shows the list's other row:
  the streaming services, a video tape each
  ([Streaming services](#streaming-services)). The same button shows the games again,
  and so does Back.
- **Search.** `/`, Select or Find. A keyboard types the name. A gamepad chooses
  letters from a row along the foot of the screen: A types the letter, X takes one
  off, up and down move through the games found, Start is done. A phone types in a
  box on its own page, and the TV's list follows each letter. A game is listed when
  its title has every word typed, in any order and whatever the case. Enter or Done
  keeps the games found listed, until Back. Esc or Cancel lists every game again, with
  the game that was chosen before the search.
- **Store page.** G, RB on a gamepad or Store on a phone opens Get Games on the chosen
  game's own page, in the source it came from: the game chosen in the TV's list with
  its details beside it, and its details open on each phone, with Play, Update and
  Remove a press away. The key is listed under the other three, top left, only while
  the chosen game is one Get Games installed (`from_store()` in `library.gd`, from the
  `store` note in the game's `game.json` and its folder's name). A game from a folder
  of your own, a USB stick or a computer has none, nor has Get Games itself, and the
  key does nothing there. A phone's key is always in its place, dim while it would do
  nothing, so no key moves under a thumb. Back from Get Games opens the menu on the
  game it was opened for. The TV's remote has no key for it.
  [A game's page, from the menu](../store/README.md#a-games-page-from-the-menu) has
  what Get Games does with it, and what was checked: all of it on a Mac, none on a Pi.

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
  "1 connected". An iPhone scanned it on 2026-11-24 and opened the remote; from how far
  away was not noted.

What a player set is kept in `~/.config/console/shelf.json` (`pi/launcher/library.gd`):
the favourites, and each game's cartridge, by the game's id. A factory reset takes it
with the rest of that folder. The Apps button and a search are not kept: a menu opens
on every game. Nor is which row shows, but the menu after a streaming service opens
on their row. `godot --headless --path pi/launcher -s "$PWD/pi/dev/test_library.gd"`
tests the order, the filters, the search, the streaming services' row, the file and
which games have a page in Get Games (63 checks).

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
Sound, Camera (only while a camera is plugged in), Make a game, Send from a computer ([below](#send-from-a-computer)), About, Update ([Updates](#updates)), Factory reset, Licences, Trust this phone,
Restart and Shut down (run from a phone on 2026-11-24: the TV lost the picture, the
Pi stopped answering `ping`, and with the power pulled and put back the menu came up
as usual). Past nine rows it scrolls, with a tab on its frame saying how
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
it now, until the next press. It is kept in `screen.json` too, as `"saver"`. The
fourth, Games list, is how the games are shown: Cartridges, the row above, or Game
shop ([The game shop](#the-game-shop)). It changes as it is pressed, and the list is
seen in it from its start when the screen closes: the shop is walked into. It is kept
as `"list"`, and a console with none is on Cartridges.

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

**For children** asks the first start's question again: whether children will use the
console, which leaves out YouTube and closes the Internet Archive
([For children](#for-children)). Its row says the answer kept.

**Factory reset** puts the console back as a new card would be, for one that is sold on
or handed back. It asks twice: OK to go on, then OK held for three seconds while a bar
fills (letting go starts it over; Back leaves). Then `session.py` runs `pi/reset.py`,
which deletes:

- the saved Wi-Fi networks;
- the itch.io sign-in and what the store keeps (`~/store/butler.db`, installs, shipped,
  covers, logs);
- the GOG sign-in with the list of that account's games (`~/store/gog`), the Internet
  Archive's games (`~/store/archive`), PortMaster's ports (`~/store/portmaster`), and
  `~/store/config.json`, where a console's owner turned the GOG and Internet Archive
  sources on: they are off again, as on a new card;
- the games installed from Get Games or a USB stick (`~/games/itch-*`, `gog-*`,
  `archive-*`, `portmaster-*`, `motion-*`, `usb-*`), including the menu link to
  Motion Tracking Test;
- the games sent from a computer (`~/games/rom-*`, `sent-*`, and `~/store/sent`), their
  saves and RetroArch's settings (`~/store/roms`, `~/.config/retroarch`), and, with
  `~/.config/console`, the computers trusted to send. The receiver is stopped while
  the reset runs, so nothing arrives half-way through it;
- Godot's saves (`~/.local/share/godot/app_userdata`), ScummVM's saves and settings,
  and the folders the store's index names as each game's saves;
- the sign-in to each streaming service, with the browser's cookies and cache for it
  (`~/.local/share/console-streaming`);
- all of `~/.config/console`.

The games the console came with, Godot, butler, the runtimes, and the programs
`setup-gog.sh`, `setup-archive.sh`, `setup-portal.sh` and
`streaming/setup-browser.sh` installed (RetroArch among them, with its gamepad
profiles, and the web browser) stay. The menu then starts as on a new
console: the opening, then the controller guide, then the question whether children
will use it. `python3 pi/reset.py --dry-run` lists
it all and deletes nothing, and `python3 pi/dev/test_reset.py` runs a whole reset
against a made-up home (5 tests). The phone's remote tells the menu when a button is
let go, for the hold.

Until 3 Dec 2026 a reset left the GOG sign-in, and every game from GOG, the Internet
Archive and PortMaster: `reset.py` was older than those sources. A dry run on
wizardbox then listed 62 paths where it had listed 21, and left `~/store` with butler
and the runtimes alone. Not reset: Bluetooth controllers that were paired, the
console's name, its Wi-Fi country, and whether SSH is on.

**Phones must show they can see the TV** before they change the console. Scanning
the code on the TV shows it: the guide's code and the games list's (and Get Games' "On
a phone" code) hold a secret beside the address (`/?pair=...`), and a phone whose page opens from it is
trusted from then on, with nothing to type, when it first says hello (`remote.gd`,
`pairing`). The secret changes after each phone pairs, and at each start, so a picture
of the TV pairs no one else; it is never sent to phones, and the page takes it out of
the address bar at once. A phone that came another way (the address typed, or a link)
types a code instead, the first time it needs to. Wi-Fi,
Screen, For children, Factory reset, Restart, Shut down, SSH and Exit to terminal, chosen from a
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
`pi/launcher/licences/LICENCES.md`). 86 lines on the screen, read a line or a page at a
time, kept to ASCII, the letters warmed for the screen. A link keeps a line to itself,
so keep each under 76 characters. The screen does not show the licences' texts: the
owner asked for links only (23 Nov 2026). The texts gathered in `pi/launcher/licences/`
are still copied to the console as files, and Godot's own and its parts' are in the
engine (`Engine.get_license_text()`, `get_copyright_info()`, `get_license_info()`). No
one who knows licences has read the list yet.

**Sound** chooses where sound goes: Auto (the HDMI port the TV is on, from the
kernel's connector status: HDMI-A-1 is ALSA's `vc4hdmi0`, or `HDMI0` on an Orange
Pi 5: `CARDS` in `session.py` has each output's names), HDMI 1, HDMI 2 or the
headphone jack, and turns the menu's own sounds on or off (a blip on a move, a rise on
OK, a fall on Back, made by `art/make_sounds.py`). `session.py` sends the menu's and
every game's sound there by `ALSA_CARD`, which ALSA's default device follows. A change
starts the menu again on its new card, back on the screen, with a test sound. The
choice is kept in `~/.config/console/sound.json`. With the menu's sounds off, the menu
runs with no sound driver (`--audio-driver Dummy`), as it always did. Heard on the TV
through HDMI 1 on 2026-11-24, with Auto chosen; HDMI 2 and the jack not listened to
([Known limits](#known-limits)).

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
(`camera_choice.py` in the motion library, a repo of its own). A chosen camera not
plugged in stays in the list, marked so; a game then takes the first one found and says
so in its log.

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

**Make a game** is for a player who wants to make their own game for the console. It
shows a QR code of `https://opengameconsole.org/make-a-game` (`MAKE_ADDRESS` in
`launcher.gd`), three steps (scan the code or type the address, give an AI coding
agent the skill on that page with the game you want, put what it makes on a USB stick)
and the address in words, for a computer with no camera. Phones on the remote get the
page as a button under the heading, which opens it in a tab of its own and leaves the
remote open: `remote.gd`'s `show()` takes a link (`url`) beside its words, and the page
shows any `https` one it is sent. The page is the website's, and the skill it gives
agents is written in this repo, [`skills/open-game-console/SKILL.md`](../skills/open-game-console/SKILL.md):
how a game is made for the console, packed, installed (from a USB stick, or over SSH)
and checked on the TV, from the rules in [CLAUDE.md](../CLAUDE.md). OK or Back closes
the screen, and `--make` opens the menu on it, for pictures. Seen on wizardbox's own
display on 2026-11-27: a capture of the screen read back as the address (OpenCV's
reader), with the driver's buffers at 225. The phone's button was seen in WebKit and
Chrome on a Mac, sideways and upright, but not yet tapped on a real phone. A game made
by following the skill (a square for each controller) was installed with `usb.py` from
a stand-in stick and started from the menu: 60 frames a second, 103 buffers, a virtual
Xbox 360 pad taken as player 2 after it had started, and Home back to the menu.

A new row is a line in `MENU_ROWS` in `pi/launcher/launcher.gd` and its action in
`_choose_row()`. `CONSOLE_MENU_TEST_ROWS=8` adds eight rows that do nothing, to see
the list scroll.

### The game shop

![the shop's way in from the street, its doorway and aisle, the shelf, and a box opening as its game starts](docs/shop.png)

The games list's other look, chosen on the Screen screen's fourth row. It does all the
row of cartridges does, with the same keys, buttons and words, the same code for
phones and the same remote; only what is drawn in 3D is another
(`pi/launcher/shop.gd`, in place of `shelf.gd`). It is built in the theme's colours.
The pictures are from a Mac (`pi/dev/shots.gd`), with the two entries this repo
carries.

- **Walking in.** As the games list first shows, the eye is in the street before the
  shop: a sign that says GAMES, striped awnings, and the covers of the games listed
  as posters in its windows. It walks up to the doors, which slide open, goes in
  down the aisle between two long units of shelves, turns to face the one on its
  left, and comes up to the chosen game. That takes 3.2 seconds, and up to a second
  more for a game far along the shelf. Any press on the way sends the eye straight to
  the shelf, in under half a second, and does what it would have done there. The
  list's words come once the eye is at the shelf, and the system menu opened over the
  walk puts it there at once.
- **The shelf.** Each game is a box standing on the shelf with its cover to the front,
  side by side in the list's order, each with a price tag on the shelf's edge. The
  chosen one comes forward off the shelf and sways a little, its tag lit in the
  accent colour. Left and right choose the next box, and the eye slides along the
  shelf after it, leaning a little into the move. Right from the last game is the
  first again, as on the row of cartridges, and the eye slides back along the shelf.
  The rest of the unit, the shelf above, and the unit across the aisle (SALE) hold
  the shop's own stock, spine out. Covers of the games listed also hang over the
  counter and on the back wall.
- **Boxes.** Up and down put the chosen game in another kind of box, as they put it on
  another cartridge, and it spins round as the new one: Big box, Keep case, Pocket
  case, Tin and Jewel case. Each is the cartridge of the same place in the list
  (Slab, Loaf, Pocket, Card and Disc), kept in `shelf.json` as the cartridge is, so a
  game keeps its choice in both looks. The footer says "Box:" and the kind. A
  streaming service is in a video box, and stays in it.
- **Starting a game.** The box comes off the shelf to the eye and its lid swings open
  on what is inside: a disc printed with the game's cover, spinning up, a cartridge in
  a Pocket case, a cassette in a video box. The eye goes in to it as the screen goes
  black. It takes 1.35 seconds, against the deck's 1.05.
- **Favourites** wear the star as a sticker on the box's corner.
- The Theme screen's copy of the games list is the shop, standing still at the shelf.

`godot --headless --path pi/launcher -s "$PWD/pi/dev/test_shop.gd"` tests it with no
screen, in about a second: built for no games, one, four and forty, the walk in,
a press while walking, the system menu and a new order over the walk, left and right
to the end of forty games and back, a box turned into another kind, another theme,
and a game started. At every frame the eye has to be in the street or the shop, come
through the front only by the doorway and with the doors open, and keep clear of the
shelves; at the end of each move the chosen game's box has to be in the middle of the
picture (over 9,000 checks).

Measured on the owner's Pi 5 at 1080p on its TV, on 9 Dec 2026, started from the menu
as a game is (a copy of the menu with the shop chosen, run as an entry), with 19
games, and timed without waiting for the screen (`CONSOLE_SHELF_TRACE=free`):

| | The game shop | The row of cartridges, the same way |
|---|---|---|
| Frames a second | 112 to 116 at the shelf (8.6 to 8.9 ms), 104 to 108 over the walk in | 155 to 158 (6.3 to 6.7 ms) |
| The graphics driver's buffers | 341 to 365 | 202 to 208 |
| The menu's memory | 282 to 286 MB | 280 MB |
| Processor | 14% of one core | 20% of one core |

The shop fills the whole picture with walls, shelves and stock, where the cartridges
stand on the colour the screen is cleared to, and a pixel costs about the same
whatever is in it ([Known limits](#known-limits)). So it is drawn nearest first: the
covers, the boxes, the shelves and their stock, the street and the shop's front, and
the room last (`render_priority`), and the street is not drawn once the eye is inside.
No Pi 4 has drawn it. There the row of cartridges took about 19 ms a frame, three
times the Pi 5's; if the shop costs the Pi 4 what it costs the Pi 5 next to them, it
would take about 26 ms there, under 40 frames a second. Nobody has seen it on a Pi 4,
worked it from a phone, or seen it at 720p or with a margin on a TV.

### Streaming services

![YouTube on its tape in the streaming row, the browser being fetched, and the tape going into its deck](docs/streaming.png)

The games list has a second row, for streaming services. V on a keyboard, LB on a
gamepad or Stream on a phone shows it, and the same button or Back shows the games
again. The TV's remote has no key for it. Each service is on a video tape: black,
wider than any cartridge, with a reel of tape behind a window either side of its
label. A tape is the one kind a service has, so up and down do nothing there. OK drops
it into a deck with a row of keys along its front. The services are listed in the
games' order (favourites, then the one played last, then by title), a search finds one
by name from either row, and the Apps button lists none. The row of games spreads to
the widest thing on it, so tapes stand further apart than cartridges do.

The console carries four services: **YouTube** and **YouTube Kids**, pages played
in a browser, in `pi/streaming/youtube/` and `pi/streaming/youtube-kids/`, **Steam
Link**, an app, in `pi/streaming/steam-link/` ([Steam Link](#steam-link), below), and
**Spawn**, played from a Mac, in `pi/streaming/spawn/`
([Spawn, from a Mac](#spawn-from-a-mac)): each a `game.json`, a `run.sh` and the label
of its tape. On a console set for children the row has YouTube Kids alone
([For children](#for-children)). A release and `deploy.sh` carry the
folders with the rest of `pi/`, so they need no entry in `~/games`; a folder of the
same name there takes one's place. Pictures and tests name another folder, or none, in
`CONSOLE_STREAMING_DIR`.

- **What it opens.** YouTube's own page for TVs, `https://www.youtube.com/tv`, in
  Chromium: full screen, with no address bar, no tabs and no way to another page
  (`pi/streaming/browser.sh`).
- **How it is worked.** With the arrows, OK and Back, and in a video Play/Pause,
  Rewind and Forward. Phones open on **YouTube remote** (`pi/gamepads/youtube.json`,
  a [custom gamepad](#custom-gamepads) marked `first`), with nothing to choose: the
  D-pad, OK, Back, Play/Pause, Rewind and Forward. Gamepads on the phone still offers
  the standard one. The entry's `keys` give the arrows, OK and Back to that and to a
  controller plugged in (the D-pad, A for OK, B for Back), a keyboard has them already,
  and the TV's remote sends its arrows and OK as a keyboard's. Home held on a gamepad
  leaves, as from any game with no page of its own for phones.
- **The keys the page takes.** Its own table of keys (in its script, 7 Dec 2026)
  names a TV remote's, and these from a keyboard did what the remote's do, in Chrome
  saying it was on Linux aarch64: the arrows, Enter, Esc and Backspace (back: from a
  video to Home, from Home to its side menu), Space (play and pause, both ways), and
  J and L. The first press of J or L pauses and shows the bar, each one after moves
  it 10 seconds back or on, and Enter or Space plays on from there, as the Rewind and
  Forward of a TV's remote do. K only pauses; S and G, which the table names Search
  and Home, did nothing. Its media keys (Play/Pause, Rewind, Fast forward, Next) work
  too, and the console's virtual keyboard has none of them.
- **Signing in.** The page shows a code, and a QR code, to sign in from a phone, and
  under "More options" a way to watch as a guest. The console asks for no password
  and keeps none. The browser keeps the sign-in, in a profile for each service
  (`~/.local/share/console-streaming/youtube`), and a factory reset erases them all.
- **What the browser says it is.** Chromium says "Linux x86_64" on every Linux.
  `browser.sh` has it say the board it is on ("Linux aarch64"), which is true, and
  YouTube then gives it the page for TVs: a browser that says it is on a desktop is
  sent to YouTube's other site. No TV's name is borrowed.
- **A browser the console stopped.** Home ends the browser as it ends a game, and
  Chromium would open the next time on "Restore pages?". `browser.sh` puts the
  profile's mark of a clean exit right before each start.

**YouTube Kids** opens its own site, `https://www.youtubekids.com/`. YouTube has no
page for TVs for it any more: `https://www.youtube.com/tv/kids` says "YouTube Kids has
moved", into profiles in the YouTube app (seen 7 Dec 2026).

- **How it is worked.** The site is made for computers, and worked with a pointer:
  phones open on the touchpad (its `input` names `mouse` first), with the keyboard a
  key away for a parent's year of birth and a sign-in. On its first pages the arrows
  do nothing, and Tab and Enter step through the buttons and press one: X and A on
  the gamepad. Its `keys` give the arrows, B for Esc and Y for Space as well, for
  pages not yet seen.
- **Setting it up.** The site asks who is there, a child or a parent; a parent gives
  the year they were born, and may sign in or go on without. The browser keeps what
  they chose in the service's own profile.
- **Kept to its own pages.** Its one link out, "Learn more", opens `kids.youtube.com`,
  which sends a browser on to YouTube's own site. So its `run.sh` names the hosts its
  pages may be on, after the address (`sh ../browser.sh ID URL HOST...`):
  `youtubekids.com`, and Google's sign-in, `accounts.google.com` and
  `accounts.youtube.com`, each with its subdomains. A page anywhere else, in the
  window or a new one, is refused, and Home held leaves it. `browser.sh` writes an
  extension into the service's profile at each start (`keep-in/`) with one rule for
  Chromium's declarativeNetRequest, which blocks every whole page but those hosts', and
  starts the browser with it and no other. The page still fetches what it needs from
  anywhere: pictures, video, and the player's own calls, some of them to
  `www.youtube.com`. Only whole pages are refused.

#### The browser

No console has a browser until a service wants one: the image carries none, and nor
does a release. A service's `game.json` says what it needs (`needs`, in
[Add a game](#add-a-game)), and while that is missing its line under the row says
"Needs a web browser", and OK opens a screen that says what will be fetched and how
big it is. OK there runs `pi/streaming/setup-browser.sh`, which installs four packages
from Raspberry Pi OS's own archive with `sudo -n apt-get`: `chromium`,
`rpi-chromium-mods` (Raspberry Pi's settings for it, asked for on Raspberry Pi OS
alone) and two fonts, since a console
has no letters but the menu's own. Asked of apt on a Pi 5 on 6 Dec 2026, that came to
11 packages and 180 MB to download, with none upgraded and the Mesa the image holds
([os-image](../os-image/README.md#mesa-is-held-at-2627)) left alone.

The wait is minutes, so the screen says what is being done: the step ("Step 2 of 4",
"Downloading the browser"), the thing in hand ("chromium (98.2 MB), file 8 of 11, 20s
left"), a bar for the step and a bar for the whole. Phones are told the same in words.
Back puts the screen away and the fetch goes on: the list says across its top when
the service is ready, and no game starts meanwhile, since the menu would leave the
fetch running with nobody to say how it ended. A phone the console does not trust yet
types the TV's code before it may start one ("Phones must show they can see the TV",
above). A fetch that fails says why in words (no network, an install that failed, a
console whose user may not install programs), OK tries again, and the console's log
has the last forty lines the command said (`[menu] fetch: ...`). An install the power
stopped half-way is finished first by the next try (`dpkg --configure -a`).

`sh pi/streaming/setup-browser.sh` does the same by hand, and `--remove` takes the
browser off again. A command named in `"setup"` says how far it is in lines of its
own, as Get Games' setup scripts do, when it is run with `CONSOLE_PROGRESS` set:

| Line | |
|---|---|
| `@shares 8 62 25 5` | What part of the whole wait each stage is likely to be. Without it each stage counts the same. |
| `@progress 2 4 Downloading the browser` | Stage 2 of 4 begins, with its words. |
| `dlstatus:...` and `pmstatus:...` | apt's own, from `-o APT::Status-Fd=1`: how far the stage is, and what is in hand. A `Get:` line names the file being downloaded. |
| `@failed WORDS` | Why it stopped, in words for the TV. |

It ends with 0, and the program there, to be ready. `pi/launcher/fetch.gd` runs the
command and reads the lines, and `launcher.gd` draws the screen.

#### Steam Link

**Steam Link** is Valve's app for Steam Remote Play: it plays the games of a computer
running Steam, on the same network, on the TV, and shows that computer's desktop too.
It is the one service that is an app and not a page, so it needs no browser.

- **Fetching it.** No console has it until somebody wants it: the line under its tape
  says "Needs Valve's app", and OK fetches it as the browser is fetched (above), with
  `pi/streaming/setup-steam-link.sh`. That installs Raspberry Pi's package `steamlink`
  and the seven libraries Valve's app needs that the image lacks, from Raspberry Pi
  OS's own archive (36 packages and 27 MB on a Pi 5, 6 Dec 2026), then downloads
  Valve's own build for the system from `media.steampowered.com` (1.4.5.327: 28 MB,
  62 MB unpacked) into `~/.local/share/SteamLink`, where the entry's `needs` looks for
  it. The package is a launcher that fetches Valve's app itself; the script fetches
  the same file the same way, and keeps it only when it is signed by Valve's key, the
  one the package carries, whose fingerprint the script names. It unpacks beside the
  app's folder and swaps it in whole: a power cut once left a copy unpacked by hand as
  141 empty files, which started and did nothing. Its stages are those of the
  browser's fetch, and Valve's download says how far it is in `pmstatus:` lines of its
  own ("13.1 MB of 28.2 MB").
- **By hand.** `sh pi/streaming/setup-steam-link.sh`, run again, fetches a newer build
  when Valve has one, and nothing when it has not. `--remove` takes the app and the
  launcher off, and leaves the libraries to apt's autoremove, so that one another
  program needs stays.
- **Starting it.** `run.sh` sets what Valve's own `steamlink.sh` sets, and starts the
  app. It leaves out that script's first run, which adds udev rules with sudo (every
  USB device to the group `plugdev`, every hidraw device to `input`) that would change
  how other games see controllers, and its look for a newer app at each start. The
  app's menus are drawn through Xwayland, since its Qt has no Wayland plugin, and the
  stream through Wayland.
- **How it is played.** The console's gamepad on a phone, or a controller plugged in,
  is an Xbox 360 pad to the app, so phones open on the standard gamepad, with the
  touchpad and the keyboard a key away for the computer's desktop. The entry has no
  `keys`, which a controller plugged in would press as well as its own buttons. Home
  held leaves.
- **Pairing.** The app finds a computer with Steam open on the network and shows a
  PIN, which is typed into Steam on the computer. A Mac needed four things, on 6 Dec
  2026: Steam signed in, the PIN, Steam's streaming audio driver (the app asks for
  it), and Steam allowed under Screen & System Audio Recording, without which the TV
  says "Capture Failed" over a black picture.
- **What it keeps.** The pairing and its settings, in `~/.local/share/Valve
  Corporation` and `~/.config/Valve Corporation`. A factory reset erases both and
  leaves the app, as it leaves the browser. A console set for children leaves Steam
  Link out (`"children": false`): it streams whatever is on the computer.

Seen:

- On the owner's Pi 5, 5 and 6 Dec 2026, set up by hand as an entry in `~/games` with
  the same `run.sh`: started from the menu at 1080p, it took the console's gamepad as
  an Xbox 360 pad, opened the TV's sound, paired with a Mac and showed its desktop.
  The Mac sent HEVC, which the Pi 5 decoded in hardware, 1680x1050 scaled to 1080p;
  one core was busy throughout, at 69 °C. Home held brought the menu back. The owner
  has used it since, and said on 7 Dec 2026 that it worked.
- `setup-steam-link.sh` on that Pi, into a scratch home folder (the packages were
  there already): Valve's build fetched in 20 s, its signature good by the key the
  script names, the app in place whole; run again, it fetched nothing. The same check
  refused the archive with one byte added.
- The tape, its line and the fetch screen, on the Mac (`pi/dev/shots.gd`).
- `sh pi/dev/test_steam_link.sh` (72 checks of the script, `run.sh` and the entry,
  with stand-ins for apt, curl, gpg and the app), `test_fetch.gd` (a `program` in the
  home folder) and `test_reset.py`.

Not checked:

- The fetch from the menu, on a TV, and the script's apt stages on a console without
  the packages: in the trial they were installed by hand.
- The tape itself started from the streaming row on a console: the trial's entry was
  a game in `~/games`, with the same `run.sh`. A console with such an entry keeps it
  in place of the tape until it is deleted.
- A Pi 4, whose decoder takes HEVC too, with slower cores.
- What the owner played through it, and how it felt: not noted.
- The network: Steam Link's own test said "poor" over the Pi 5's 2.4 GHz Wi-Fi (104
  ms, 22.5% of frames lost), and low-bandwidth settings were taken. A cable is
  untried.
- A computer running Windows or Linux.

#### Spawn, from a Mac

**Spawn** plays the games of [spawn.co](https://www.spawn.co/) on the TV. They draw
with WebGPU, which a Pi's browser does not give a page (no adapter, on a Pi 4 and on
a Pi 5), so the console does not draw them: a Mac on the same network does, in a
window of **Console Stream**, an app made from this repository
([desktop/mac/stream](../desktop/mac/stream/README.md): how it is built, how it works,
and what goes between the two). The tape shows that window's picture, plays its sound,
and sends back what the console's players do. It is not made by Spawn. The owner asked
for it on 8 Dec 2026, when Spawn's page would not draw on a Pi 5.

- **Fetching it.** The picture is shown by a video player no console has until
  somebody wants it: the line under the tape says "Needs a video player", and OK
  fetches it as the browser is fetched, with `pi/streaming/setup-stream.sh`: mpv, from
  Raspberry Pi OS's own archive (38 files and 25 MB on a Pi 5: about a minute and a
  half over its Wi-Fi, 9 Dec 2026). By hand, `sh pi/streaming/setup-stream.sh`, and
  `--remove` to take it off.
- **Starting it.** `run.sh` starts `pi/streaming/stream_client.py`, which is three
  programs and itself between them: mpv full screen for the picture (HEVC, which a
  Pi decodes with its own decoder) and for the few words there are before one comes,
  `aplay` for the sound, through ALSA's default device, and the console's input
  devices read as they are (`/dev/input/event*`), none taken from the console. mpv
  is told to draw with OpenGL: left to choose it draws with Vulkan, which showed a
  Pi 5's decoded frames as a blue screen.
- **Finding the Mac.** A Mac running Console Stream announces itself on the network
  (`_ogcstream._tcp`), and the console asks once a turn. Until one answers the TV says
  "Looking for a Mac", and to open Console Stream on one. A Mac it has played from is
  tried first, where it was last. `CONSOLE_STREAM_HOST`, or `--host`, names one
  without looking.
- **Adding the console.** The first time, the TV shows a six-digit code, to type into
  Console Stream on the Mac. Each side then shows the other it knows the code without
  sending it, and they keep a key: later starts need no code. The Mac's owner can
  forget every console, and each then shows a code again.
- **How it is played.** A keyboard and a mouse plugged in are the page's keyboard and
  mouse. Phones open on the console's touchpad, since a game is chosen from Spawn's
  page with a pointer, with its keyboard and the gamepad a key away. A gamepad, a
  phone's or one plugged in, is a gamepad to the page, up to four, in the layout
  browsers call standard; Home is not passed on. The entry has no `keys`.
- **Leaving.** Home held, or Esc held on a keyboard, as from any game with no page
  for phones. Esc pressed is the page's: it lets go of a pointer a game holds.
- **Not for children.** A console set for children leaves the tape out
  (`"children": false`), as it does Steam Link: Spawn's games are made by its users.
- **What it keeps.** `~/.config/console/stream.json`: an id the console made, and for
  each Mac it was added to, its name, their key and where it was last. A factory
  reset erases it with the rest of that folder, and leaves the player.
- **When the network falls behind.** The console times each picture against the
  Mac's clock and its log says, every five seconds, how many pictures a second came,
  at what rate, and how long after the Mac took them (`[stream]` in
  `~/console/console.log`). A quarter of a second behind, it tells the Mac, which
  sends less.

Seen on the TV, on 9 Dec 2026: the owner's Pi 5 (console 0.3.9, 1080p, on 2.4 GHz
Wi-Fi), the tape as a folder in `~/games`, worked by keys and a gamepad made on the Pi
over SSH (`dev/press.py`) and read from pictures of its screen. Nobody was in the
room.

- The tape in the streaming row said it needed a video player, and the menu fetched
  mpv with each step and its bars on the screen, then offered to start it.
- Started from the menu: the waiting words, the Mac found by its announcement, the
  code, and the Mac's page on the TV once the code was typed there. The next start
  asked for no code. With the Mac's app stopped the TV said so, and played again by
  itself when the app was back. Home held on a gamepad brought the menu back, on the
  streaming row.
- mpv decoded with the Pi's own decoder and showed 60 frames a second, none dropped,
  on a tenth of one core.
- A quiet page was on the Pi's screen 85 ms after the Mac's page drew it (the median
  of 25 readings, 64 ms at best), and one reading in five was 290 to 350 ms: the
  Wi-Fi's stalls. A picture that is hard to encode did not get through that Wi-Fi
  whole: the Mac came down from 12 Mbit/s to 2 to 7, at 12 to 40 pictures a second,
  after stalls of up to 4.8 s. The Pi itself kept up.
- `aplay` had the TV's HDMI sound open at 48 kHz, keys reached the Mac's page, and
  the gamepad page for phones answered on port 8080, opening on its touchpad.

[desktop/mac/stream](../desktop/mac/stream/README.md#what-has-and-has-not-been-checked)
has the numbers, how they were read, and what was seen the day before with no
player. The tests: `python3 -m unittest dev.test_stream_client` in `pi/` (26 checks,
against a stand-in for the Mac: finding one in an answer from the network, what is
kept, a keyboard's, a mouse's and a gamepad's events, how the player is started for
the build of mpv there is, being added by a code, a stream played to a file) and
`sh pi/dev/test_stream.sh` (34 checks of the script, `run.sh` and the entry, with
stand-ins for sudo, apt and the player).

Not checked:

- Anybody watching, listening or playing: the sound was never heard, and the TV's
  own delay is not in the 85 ms.
- A real phone or controller.
- A Pi 4, and a console on a cable. The Pi 5's Wi-Fi stalled as it does for Steam
  Link, with its radio's power saving on; turning that off is untried, and is the
  first thing to try.
- A game of Spawn's played by a person: [desktop/mac/stream](../desktop/mac/stream/README.md#what-has-and-has-not-been-checked)
  has what was seen of Spawn's site, and the rest of what is unchecked on the Mac.

#### Adding a service

Give it a folder in `pi/streaming/` with a `game.json` like YouTube's, a `run.sh` that
ends in `exec sh ../browser.sh ID URL`, and a label: add its name to `LABELS` in
`art/make_streaming_art.py` and run that. A label is the sticker of a tape somebody
recorded at home and wrote on, with the service's name in the menu's own letters. It
carries nothing of the service's own artwork: a logo is its owner's. A service whose
page is worked with a pointer puts `mouse` in its `input`, for the phones' touchpad.
A service whose films are protected needs a part Chromium does not carry (Widevine);
none has been tried.
A service that is an app and not a page has a `run.sh` that starts it, a script of
its own beside `setup-browser.sh` that fetches it, named in its `needs`, and a test of
its own: Steam Link's are the pattern (`setup-steam-link.sh`,
`pi/dev/test_steam_link.sh`). A service a computer draws is played as Spawn is
(`stream_client.py`, whose Mac opens on whatever page it is told to).

#### What has and has not been checked

Seen on a Mac, on 6 Dec 2026, and on no Pi and no TV:

- The row, the tape, its deck and the fetch screen, in Godot from `pi/dev/shots.gd`,
  with a stand-in for the installer that says what apt says.
- The phone remote's Stream key in WebKit and in Chrome, sideways, upright and on a
  small phone, and both ways through the fetch screen: a phone the console trusts
  fetched, was told each step and started the service, and one it does not was asked
  for the TV's code.
- YouTube's page, from the Mac's Chrome saying it was on "Linux aarch64": the page
  for TVs came, a video played as a guest after an advert, and the arrows, Enter and
  Esc worked it. `run.sh` itself started that Chrome, hidden, on the sign-in screen,
  and started it again after it was killed with the profile's mark put right.
- The tests: `test_library.gd` (above), `godot --headless --path pi/launcher -s
  "$PWD/pi/dev/test_fetch.gd"` (47 checks: what `needs` may say, the lines a command
  says, a fetch that works and three that do not), `sh pi/dev/test_streaming.sh` (60
  checks of the two scripts and each service's entry, with stand-ins for sudo, apt and
  the browser, among them the extension that keeps YouTube Kids in) and
  `test_reset.py`.
- YouTube Kids, on 7 Dec 2026, from the Mac's Chrome saying it was on "Linux aarch64",
  at 1080p: its first pages (a child or a parent, a welcome, a parent's year of birth)
  with a pointer, Tab and Enter. With the extension `run.sh` has `browser.sh` write,
  in Chrome for Testing (which takes `--load-extension` as Chromium does): YouTube Kids
  loaded with none of its own requests failing, and its sign-in opened Google's page in
  a new window; "Learn more", `www.youtube.com`, `m.youtube.com`, Google's search and
  Google's help pages were refused.

Not checked:

- Anything on a console. Chromium has not been installed on one by this script, so
  the real apt's lines, the time it takes, and Chromium full screen under `cage` are
  unseen. Nor is its sound: it is left to find ALSA's default device, which follows
  the output chosen in the menu.
- How well video plays. The page asked the Mac's browser for VP9 video, which no Pi
  decodes in hardware, so a Pi 4 or a Pi 5 decodes it on its processor: the frame
  rate, and the picture size it can keep up with, are not measured.
- The memory a browser takes on a console with 1 or 2 GB.
- The TV's remote on the page, and a real phone or controller.
- Whether YouTube minds. Its page for TVs is made for TVs and boxes YouTube has
  approved, and it is YouTube's to change or to close to a browser at any time. The
  console borrows no approved device's name to get it.
- A parent's set-up of YouTube Kids past the year of birth, a sign-in, and a video
  played there, with or without the extension. The player's own calls are not pages,
  so the extension should leave them be, but no video has been played to see.
- That Raspberry Pi OS's Chromium takes `--load-extension`. Google's branded Chrome
  stopped taking it in version 137, behind a feature (`DisableLoadExtensionCommandLineSwitch`)
  that `browser.sh` turns off in case a build has it on. Not yet tried on a console:
  without it, YouTube Kids would play with nothing to keep it in.

### Send from a computer

A console takes games from a computer on its network: ROMs, GOG's installers, games
made for the console ([store/README.md](../store/README.md#from-a-computer) has what it
does with each, and [desktop/README.md](../desktop/README.md) the programs for a
desktop). `session.py` keeps the receiver running beside the menu
(`~/games/get-games/portal/receiver.py`, port 4263), and the menu shows what the
receiver asks it to. It reads `$XDG_RUNTIME_DIR/console-portal.json` twice a second
(`pi/launcher/computers.gd`) and sends nothing back.

| A computer's code | The screen | A game being put in |
|---|---|---|
| ![the code](docs/computer-code.png) | ![the screen](docs/computer-screen.png) | ![progress](docs/computer-progress.png) |

- **Send from a computer**, in the system menu, shows where to go: a QR code and the
  address in words (the console's address and the receiver's port), three steps, and a
  note that a game on the TV is never interrupted. Phones on the remote are told the
  address too. It is the Make a game screen with other words (`_draw_computer()`).
- **A code**: when a computer asks to be trusted, its code shows over whatever the
  menu is showing, with the name the computer gave and the seconds left. Back puts it
  away, and it goes by itself when the computer types it, gives up, or two minutes
  pass. While it shows, the menu does not rest. It waits for the opening run to end,
  and the receiver gives no code while a game is on the TV.
- **A game arriving**: the menu reads its games again and says so across the top
  ("Racer is in, sent from Tess's laptop.").
- **A long wait**: while the console fetches programs for a game (RetroArch, the
  first time), the top line says what it is doing and how far the whole is
  ("Racer: Downloading RetroArch and its cores (55%)"). It takes the place of the
  receiver's own last line and gives way to any other notice.

What the file holds is text from another computer, so `computers.gd` keeps only
printable ASCII, cut to length, and a broken file is ignored
(`pi/dev/test_computers.gd`, 36 checks).

The pictures are of the menu on a Mac, beside the receiver on the same Mac
(`store/dev/try_portal.py`), with a made-up address. On a Pi 5's TV on 5 Dec 2026
(screenshots, with nobody in the room): the receiver started by `session.py`, a code
over the games list, the top line through the two minutes a real RetroArch took to
arrive, and each game joining the list as it was sent
([store/README.md](../store/README.md#what-was-checked-and-where)). Not seen: a
code over a screen saver or the Wi-Fi screen, and what the top line costs while it
changes twice a second.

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
  the windows light up and most go in, and at night a few stay out. The seasons turn
  every two days, spring, summer, autumn and winter, each its own painting of the
  village, and it begins in the season of the year.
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
(`gen-images/villages/willowbend.png`, and `willowbend-spring.jpg`, `-autumn.jpg` and
`-winter.jpg` for the other seasons), in its own colours, with nothing kept from the
margin but the painting's edges. It is not one to leave on a TV that keeps ghosts:
only its water, the mill's wheel, the light through the day, the seasons and the view
drifting up and down over the painting change it. It is `pi/launcher/town.gd`, with pictures made by `art/town/make.py`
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
the bridge's wall, the stalls) are cut out of it and drawn again over anyone behind
them. Each is cut to its own shape, so a roof hides someone by its own edge, someone
behind the well shows between its posts, and the grocer stands inside her stall, under
its awning and behind her baskets.

The river and the mill's wheel move. The water is the painting's own, with its ripples
carried down the river, eight frames that go round in about a second; lily pads,
petals, rocks and the dock stay as painted. The wheel turns once in twelve seconds, 24
frames: its rim and spokes are drawn again for each, in the wood's painted colours,
and the boards on its near side are one painted board, moved. Both are drawn over the
painting and under everyone ([Change how it looks](#change-how-it-looks)). So are
the lit windows at night: only their glass lights, found in the painting by its
colour, so the frames and bars stay dark and anyone walking past is in front of the
light. The bakery's are drawn again on its front part, when it is drawn.

The four seasons are four paintings of the same village, to the pixel, so one map, one
walking grid and one set of windows serve them all; each has its own front parts, water
and wheel, cut from its own painting. A season lasts two days (22 minutes). The evening
before the next, its pictures are read on a thread and made into textures one a frame,
and 58 seconds into its first day it spreads down over the village from the woods at
the top, in 40 seconds, faded through the last over a band of 160 rows drawn in 10
strips: only the band is drawn twice. In winter the river has ice along its banks,
which stays still, the wheel is painted with snow on it and stands still, snow falls
and the chimneys smoke more. Leaves fall in autumn and petals in spring and summer;
butterflies come out by day only in spring and summer, and fireflies at night only in
summer. Winter's two bare trees are cut to their bark and the snow lying on it, so
someone behind one shows between its branches.

On wizardbox's TV, started from the menu as a game with `pi/dev/saver_bench.gd`,
it drew 36 frames a second when asked for 60 (uneven against the TV's 60), with Godot
taking 42% of a core, so it asks for 30, and holds them (300 or 301 in ten seconds)
with its main thread at about a third of a core. That was with the first, flatter
people. The painted ones are the same number of sprites from a sheet of 1024 by 1672
instead of 937 (about 7 MB of graphics memory, not 4), and cost the same: measured
again the same way, it held 30 (300 or 301 in ten seconds), its script took 6 to 8 ms
of each frame (1 ms on the Mac), its main thread 30% of a core, the driver 112 buffers
(137 MB), and the bench 223 MB. The menu itself, resting on Town, took a quarter of a
core and held 213 buffers (149 MB) with its own. The water and the wheel are about a
seventh of the screen drawn a second time: measured the same way, before and after,
Town still held 30 (300 to 302 in ten seconds), its main thread went from 26% of a
core to 31%, the driver from 107 buffers (131 MB) to 116 (150 MB), and the time to
load its pictures from 0.3 s to 0.7 s. Asked for 60, it drew 34 to 36 frames a second
where it had drawn 37 to 41. The menu resting on it then took a fifth of a core, and
held 231 buffers (183 MB) with its own. In winter, which has no turning wheel, it held
30 with 115 buffers (130 MB) and its main thread at 31% of a core. Through a turn of
the seasons, with both seasons' pictures in memory, it held 30 (300 or 301 in every
ten seconds) with 122 to 124 buffers (176 MB); with the band first tried, 240 rows in
16 strips, it fell to 289 and 297 in the two ten seconds when the band was all in view.
No person has watched it for hours, nor a turn of the seasons on the TV.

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

A console updates its own software from a signed release. It looks for one each time
it starts and asks before it fetches, and **Update** in the system menu looks whenever
it is opened.

**Making a release**: raise `pi/VERSION` on main, then run the Release action on GitHub
(Actions, Release, Run workflow, or `gh workflow run release.yml`). The action
([.github/workflows/release.yml](../.github/workflows/release.yml)) runs the two tests
named below, runs `./release.sh`, and publishes what that makes as the GitHub release
`vVERSION` of the commit it was made from. `release.sh` packs `pi/` and the store
(`store/pi/` with `store/index/`) into three files: `console-VERSION.tar.gz`,
`manifest.json` (the version, the archive's size and SHA-256, the room it takes
unpacked) and `manifest.json.sig`. `pi/update-url` names
`https://github.com/normand1/open-game-console/releases/latest/download`, where GitHub
serves each file of the newest release by name (TASK-15), and the action ends by
fetching the manifest from that address, to see that consoles are served the release
it made. The first release there is 0.3.0, which the action made on 2 Dec 2026. Where
a repo has no release, as a fork has none, that address answers 404: a console that
looks shows nothing as it starts, and its Update screen says it could not look.

GitHub may not list the action until a push to main has changed its file. It did not
here: the repo's first push carried `release.yml`, and three days later GitHub listed
no workflow and `gh workflow run release.yml` answered 404. A commit to main that
changed a comment in the file had it listed ten seconds later. A push of the same to
another branch did not: GitHub reads a workflow that is started by hand from the
default branch.

A version is released once. The action stops before it makes anything when
`pi/VERSION` is released already, or is not above the newest release
(`.github/release-version.sh`): a console takes only a version above its own.

On the Mac, without the action: `./release.sh` makes the same three files in
`~/console-releases/VERSION/`, and `gh release create vVERSION
~/console-releases/VERSION/*` publishes them.

**Who signs.** A console trusts the signature, not the host that serves it.
`pi/release-signers` names two keys, and neither's private half is in this repo:

- The Mac's, `~/.config/open-game-console/release_ed25519`. `release.sh` signs with it
  there, and `store/publish-index.sh` signs the index of games.
- The Release action's, the secret `RELEASE_SIGNING_KEY`, for releases only: an index
  signed with it is refused. Whoever can run the action with that secret can publish a
  release that consoles take. So the secret belongs to an environment, `release`, that
  only main may use: a workflow on another branch cannot read it. The key was made on
  the Mac (`~/.config/open-game-console/ci_release_ed25519`), and was set from there
  on 2 Dec 2026:

  ```sh
  R=normand1/open-game-console
  echo '{"deployment_branch_policy": {"protected_branches": false, "custom_branch_policies": true}}' |
      gh api -X PUT "repos/$R/environments/release" --input -
  gh api -X POST "repos/$R/environments/release/deployment-branch-policies" -f name=main
  gh secret set RELEASE_SIGNING_KEY --repo "$R" --env release <~/.config/open-game-console/ci_release_ed25519
  ```

A release carries `release-signers`, and a console has the new list once it has taken
that release (`~/console/release-signers`, and root's copy in `/etc/console`). To take
the action's key away, delete its line and its secret, and make the next release on
the Mac. A console set up before a key was added does not know it, and refuses what the
action signs until it has the new file, by `deploy.sh` or copied by hand to both
places. wizardbox had the Mac's key alone until 2 Dec 2026, when the file was copied to
it; an image built before 29 Nov 2026 needs the same.

**As it starts.** `session.py` passes `--look-for-update` to the menus of a start until
one of them has looked: the menu leaves `console-update-looked` in the session's
runtime folder, and a factory reset starts it over. The menu waits for a home network
(the console's own Wi-Fi reaches nothing), then runs `update.py check` with nothing on
the screen. While the host's name cannot be looked up, as on a network still coming
up, it looks again every ten seconds, six times in all. A newer version is asked about
once the opening run, the guide or any other screen is out of the way: "Update to
version 0.4.0?", with OK to fetch it as the Update screen does and Back for "Not now",
which leaves it until the next start. So a new or erased console asks after the guide
has put it on a network. The question takes no press in its first 0.7 s, so a press
meant for the games list starts nothing, and a phone that is not trusted types the
TV's code before its OK fetches. The question covers the games list and its code for
phones, so it shows that code itself, as the guide does: a console with nothing
plugged in is answered from a phone, and a phone that scans the code is trusted. Until
0.3.4 it showed none, and a console whose phone was not on the menu's page yet could
not be answered. For anything else (up to date, no release, a host
that fails) the menu shows nothing and `console.log` has a line: "looked for an update:
could not look (network)". It does not ask about a version this console took back
(`~/console.bad` holds it), which the Update screen still offers.

**What the console does.** The Update screen runs `pi/update.py` (`check`, `fetch`,
`apply`), one at a time in a process of its own. It shows the version it has, a newer
one with its size, the download's progress, or why not ("No place to fetch updates from
is set yet", "The console is not on a network", "The update was refused: it arrived
changed"). It is laid out as the controller guide is: the TV's code for phones in the
square on the left in every state, the words beside it, and, while a newer version waits
for an answer, how a phone gives one and who is connected ("1 phone connected", "No
phone or controller connected yet"). OK fetches. `update.py` takes a release only if the
manifest's signature checks against `~/console/release-signers`, its version is above
the console's, there is room, and the archive matches the manifest's SHA-256, all before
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
made-up answers (`{"check": ..., "fetch": ..., "apply": ...}`), `--update` opens it, and
`--look-for-update` looks as a console does when it starts.

The look as it starts, and the Release action, were added on 29 Nov 2026:

- Seen on the Mac with made-up answers: the question after the opening run and after
  the guide, Back, OK through to the menu leaving with the update, a press in its
  first moment ignored, and nothing shown for a console that is up to date, a host
  that fails and a version taken back. A scripted phone that was not trusted was asked
  for the TV's code, told its first try was wrong, and fetched on the right one.
- On wizardbox (a Pi 5 by then) off-screen only, from a copy beside the console, which
  was in standby: a real look ended in "could not look (network)", GitHub answering
  404 for a repo with no release; a made-up newer version was asked about; and with a
  host whose name cannot be looked up the menu gave up after six looks, 53 s in.
- The action's steps ran in an Ubuntu 24.04 container on the Mac, with the action's
  key and a stand-in for `gh`: both tests, `release.sh`, and its release checked
  against `pi/release-signers`. `release.sh` and its test ran only on the Mac before.
- Not seen then: the question on a TV, a real phone answering it, and a look as a
  console boots (whether the network is up by then, and what a look costs the opening
  run). The question on a TV and a look at a boot were seen three days later (below).

The action first ran on GitHub on 2 Dec 2026, and published 0.3.0 in 39 s, then 0.3.1
in 36 s:

- The three files, fetched on the Mac from the address consoles use: the manifest's
  signature was the action's key's, good for a release and refused as an index's, and
  the archive (24.7 MB) matched the manifest's SHA-256.
- `update.py` in a scratch home on the Mac, at 0.2.0 with both keys: `check` found
  0.3.0, `fetch` and `apply` put it in place with 0.2.0 kept as `console.old`, and the
  next `check` found nothing newer.
- On wizardbox (a Pi 4 at 0.2.0, with the Mac's key alone): its own `update.py check`
  refused the release ("signature"), as above. A copy of its console in a scratch
  folder beside it, with the action's line added to its `release-signers`, found,
  fetched and applied 0.3.0.
- wizardbox then took both releases for real, on its TV and on Wi-Fi, its keys pressed
  over SSH (`dev/press.py`). With the new `release-signers` copied to it by hand, its
  Update screen said "Version 0.3.0 is ready": 0.3.0 was in place 12.8 s after OK, and
  the console restarted at 18 s with "Updated to 0.3.0.", kept by the first press. 0.3.1
  was released next, and the console restarted from the menu's Restart row. It was
  back 39 s later, and within 36 s of its kernel starting the menu had looked and
  asked "Update to version 0.3.1?" by itself. OK had 0.3.1 (32.7 MB) in place in
  15.8 s, and the console restarted at 21 s with "Updated to 0.3.1.", kept by the first
  press.
- The owner took 0.3.2, which changed the version's number and nothing else, at the
  console on 3 Dec 2026, from the question. wizardbox had started with no network,
  and the look waited until it was on its home network again ([Wi-Fi](#wi-fi)): the
  update's root steps began 28 s after the network was joined. Nothing was pressed in
  the new menu until a press sent over SSH 34 minutes later, which kept it.
- 0.3.3 followed the same day, with the look for a saved network ([Wi-Fi](#wi-fi)) and
  a factory reset that leaves no sign-in ([Factory reset](#the-games-list)). The action
  published 0.3.2 in 37 s and 0.3.3 in 46 s, each checked from the consoles' address
  as 0.3.0 was, and wizardbox's own `update.py check` found 0.3.3. Not yet taken by a
  console.
- The code for phones on the Update screen, added on 3 Dec 2026 after the owner could
  not link a phone to answer the question, was seen on the Mac with made-up answers
  (`shots.gd`): the question, the screen opened from the menu, a look, a fetch, a
  failure, a console that is up to date, and one with no network (an empty frame that
  says so). The code in each picture read as the menu's address with its secret. A
  scripted phone that said the secret was shown as "1 phone connected" and fetched
  with its OK, with no code to type; one that did not was asked for the TV's code. Not
  seen: any of it on a TV, or a real phone's camera reading it there.
- 0.3.4 followed that evening, with that code and the licence texts of the libraries
  Box64 carries ([LICENCES.md](LICENCES.md)). The action published it in 39 s. A copy
  of 0.3.3 in a scratch home on the Mac found it at the consoles' address, fetched it
  and put it in place. Not yet taken by a console. The console that asks draws the
  question, so one at 0.3.3 or older asks about 0.3.4 on its old screen, with no code:
  it is answered with a keyboard or a pad, or from a phone whose browser is given the
  console's address and port 8080, which types the TV's code.
- 0.3.5 followed on 5 Dec 2026, with what a new console's first owner met on the way
  to their Wi-Fi and in Get Games: the four counted steps and the page that says the
  console is connected ([Wi-Fi](#wi-fi)), sources turned on from a phone with how far
  that has got, and itch.io's sign-in before its games
  ([store/README.md](../store/README.md#a-source-that-is-off)). The action published
  it in under a minute. A copy of 0.3.4 in a scratch home on the Mac found it at the
  consoles' address, fetched it and put it in place, and what it then held was this
  repo's `menu/pi` and `store/pi`, file for file. Not yet taken by a console.
- 0.3.6 followed on 6 Dec 2026, with games sent from a computer
  ([Send from a computer](#send-from-a-computer), and
  [store/README.md](../store/README.md#from-a-computer)) and gamepads made for a family
  of games ([Custom gamepads](#custom-gamepads)). The action published it in 39
  seconds. A copy of 0.3.5 in a scratch home on the Mac found it at the consoles'
  address, fetched it in 5 seconds and put it in place, and what it then held was this
  repo's `menu/pi` and `store/pi`, file for file. Not yet taken by a console: the Pi 5
  those games were tried on holds the same files, copied there by hand.
- 0.3.7 followed that evening, with the games list's second row, for streaming
  services ([Streaming services](#streaming-services)), the Internet Archive's A to Z
  with its adult games left out ([store/README.md](../store/README.md#internet-archive)),
  a game's page in Get Games opened from the menu
  ([The games list](#the-games-list)), the Super Nintendo gamepad's L and R at the
  phone's top edge ([Custom gamepads](#custom-gamepads)), and the settings an Xbox
  Series pad needs over Bluetooth ([Which controllers work](#which-controllers-work)).
  The action published it in 52 seconds. A copy of 0.3.6 in a scratch home on the Mac
  found it at the consoles' address, fetched it and put it in place, and what it then
  held was this repo's `menu/pi` and `store/pi`, file for file. Not yet taken by a
  console, and nothing of the streaming row has run on one.
- 0.3.8 followed that night, with Get Games' Motion Tracking source: the games played
  with the camera, and the hand tracker fetched for the first of them
  ([store/README.md](../store/README.md#motion-tracking)). The action published it in
  52 seconds. A copy of 0.3.7 in a scratch home on the Mac found it at the consoles'
  address, fetched it and put it in place, and what it then held was this repo's
  `menu/pi`, `store/pi` and `store/index`, file for file. Not yet taken by a console.
- 0.3.9 followed on 7 Dec 2026, with Steam Link in the streaming row, fetched from
  Valve the first time it is chosen ([Steam Link](#steam-link)), and Motion Tracking's
  games read from lists of them, with their versions, the console's own list among
  them ([store/README.md](../store/README.md#motion-tracking)). The action published
  it in 50 seconds. A copy of 0.3.8 in a scratch home on the Mac found it at the
  consoles' address, fetched it and put it in place, and what it then held was this
  repo's `menu/pi`, `store/pi` and `store/index`, file for file. Not yet taken by a
  console.
- [0.3.10](https://github.com/normand1/open-game-console/releases/tag/v0.3.10)
  followed on 15 Dec 2026. It adds X11 support for the Orange Pi 4 Pro, including
  [A Short Hike on Vulkan](../os-image/orangepi4pro/README.md#a-short-hike),
  the game shop view, For children, Spawn streaming and Motion Tracking Test
  alongside camera games. The [Release action](https://github.com/normand1/open-game-console/actions/runs/49482554126)
  took 49 seconds. A copy of 0.3.9 in a scratch home on the Mac found the signed
  release at the consoles' address, fetched it and applied it. All 344 files
  and their executable bits matched the tagged `menu/pi`, `store/pi` and
  `store/index`. A second check reported it up to date. Not yet taken by a console.
- Not seen: what a look costs the opening run. Whether a phone or a pad answered the
  question was not noted.

Tests: `sh pi/dev/test_release.sh`, `python3 pi/dev/test_update.py`,
`python3 pi/dev/test_update_look.py` (when `session.py` tells a menu to look), and
`godot --headless --path pi/launcher -s "$PWD/pi/dev/test_update_screen.gd"` (the
question's words and presses, 18 checks).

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
drop-in checks for it. A session clears that mark as it starts, since one stopped with
a game running left it behind (seen on a Pi 5 on 5 Dec 2026, where it also kept every
computer from being given a code). The upgrade also runs at the lowest priority for the processor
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
  turns, and the timing of a game's start. For the game shop, those at the top of
  `pi/launcher/shop.gd`: the shop's front, its room, the shelf, where the eye stands
  and walks, and the timing of the walk and of a game's start.
- **Boxes.** Each kind of box in the shop is a case in `_kind()` in
  `pi/launcher/shop.gd`: its size, its colours, the bands on its front, the picture's
  place, and what is inside.
- **Cartridges.** Each design is a function in `pi/launcher/cartridges.gd` that builds
  it from boxes and outlines pushed out into slabs (`sculpt.gd`): its plastic, the face
  its cover goes on, its size, and the opening of the deck it drops into. A new design
  is an id in `DESIGNS`, a name, and such a function. Keep the front of the plastic
  simple under the label, and nothing see-through: [Known limits](#known-limits) has
  why.
- **Opening run.** The order of the worlds, where each one's far point is and what
  the player does there are in `SCENES` at the top of `pi/launcher/opening.gd`; the
  timings and how strong the depth is are under it. The pictures come from the
  paintings in four steps:
  - `python3 art/opening/cut.py` cuts the hand and gun out of each painting with
    Meta's SAM (needs torch and transformers, and downloads a 1.2 GB model the first
    time). It writes masks to `art/opening/masks/`. The points it is given are
    clicked by hand, per painting.
  - `python3 art/opening/depth.py` guesses how far away everything in each painting
    is, with Depth Anything V2 (torch and transformers again, a 1.3 GB model). It
    writes maps to `art/opening/depth/`.
  - `python3 art/opening/paint.py` cuts each painting into four layers by distance
    and paints anew what each layer hides behind the nearer ones and the hand and
    gun, and the world 48 pixels past the frame (torch, diffusers, transformers and
    scipy, and about 7 GB of models the first time). It paints in two steps.
    `art/opening/fill.py` first fills each hole from the painting's own pixels
    (PatchMatch, as in Content-Aware Fill), so nothing of the outline of what was
    in front is left; Stable Diffusion XL's inpainting model then paints over that,
    kept to its colours and layout, so the copied stone becomes the castle's walls
    carrying on. On its own the model drew new spikes where the portcullis had been,
    and pink flowers. Depth Anything says how far away what was painted is, so a
    wall carried on behind an arch goes with the wall. What the model is told each
    world looks like is `WORLDS` there. It writes these plates to
    `art/opening/plates/` (7 MB), with the cuts they were painted for. On an M2 Mac
    a plate takes about three minutes, the 32 of them under two hours;
    `paint.py manor:0,1` paints two of one world's again.
  - `python3 art/opening/make.py` (numpy, scipy and Pillow) makes each layer from the
    painting's own pixels where they show and the plate's where they are hidden,
    made pixel art again in the painting's own colours, with hard edges, and writes
    the layers, hands and the one gun to `pi/launcher/opening/` (19 MB, in a
    minute).

  Where the cuts fall is `art/opening/layers.py`: at the distances where the depth
  jumps from one thing to the next (the edge of an arch, a log, a door), not across a
  floor or a wall that runs away from the camera, which would tear in two as its
  halves moved apart, with each edge then moved onto the painting's own edge. Each
  layer takes two pixels more than its own things, so their outlines go with them
  rather than staying behind on the layer behind as a ghost.

  The masks, depth maps and plates are kept, so only `make.py` needs running unless
  a painting is new or changed, or the cuts are: then `paint.py` again for it.

  Without `pi/launcher/opening/` the menu plays only the logo intro, and the same
  happens if a picture fails to load.
- **Town.** `python3 art/town/make.py` (Pillow) makes the Town saver's pictures, into
  `pi/launcher/town/`: for each season, in a folder of its own, its painting as a WebP
  and the parts of it that stand in front of people; and for all of them one sheet of
  every frame of every person, animal, bubble and prop (1,628 of them), the windows'
  lit glass, and `town.json`, with where each frame is and the map. The seasons, and
  where each one's painting is, are at the top of `town_map.py`. Each front part is cut
  by a mask, `art/town/masks/<season>/<name>.png`, and keeps the painting's colours for
  three clear pixels past its edge: clear pixels left black darkened the edge into a
  line round the bakery. `python3 art/town/cut.py` makes the masks with Meta's SAM
  (torch, transformers and scipy, as the opening's `cut.py`), from boxes and points
  clicked on each thing, in pieces, the same in every season but where its
  `SEASON_CUTS` says otherwise: `--season=winter` cuts one season's, and `--check=DIR`
  writes each cut to look over. Run it only when a painting or a cut changes, and then
  `make.py`. `town_map.py` has each part's
  foot (whoever's feet are above that row is behind it) and the ground it takes up.
  `python3 art/town/moving.py` (numpy, scipy and Pillow) makes what moves, into each
  season's folder: `water.webp` and `wheel.webp` (none in winter), each a sheet of
  frames, and `moving.json`, with where they go. What is water is told by its colour
  inside an outline drawn round the river (in winter only the darker blue, so the ice
  stays), and which way it flows by lines drawn down it; the wheel's middle, reach,
  spokes and boards are numbers at the top of its half. Its
  comment has how each is made. Without those three files the painting is still. The people come from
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
  `town_map.py`. A window there is a box round its panes: `make.py` lights the bluish
  pixels in it (the glass; its frame is wood), into `lights.png`. `--check=DIR` also
  writes every frame, large, and the walking grid over the painting. What they do
  through the day, and when each event comes, is `town.gd`.
  [Changing Town](#changing-town) has what to know before changing any of it.
- **Sounds.** Footsteps on each world's ground, each world's own sound, a rush of air
  for each dive, the landing, the box rising and its start-up chime, then the name's
  blips, the button and the panel flooding. All are made from waves and noise by
  `python3 art/make_sounds.py` (numpy), into `pi/launcher/sounds/`. When each plays is
  `cues()` in `opening.gd` (the run) and `_intro_cues()` in `launcher.gd` (the logo).
  Only the intro is heard: `session.py` starts the menu with sound for it, and silent
  afterwards.

### Changing Town

What to know before changing the Town saver, learned while making its lit windows and
its seasons:

- **Shared across seasons, or a season's own.** The four paintings line up to the
  pixel, so `town_map.py` serves them all: the ground people may stand on, the doors,
  the seats, the chimneys, the windows, the lantern, and each front part's foot. A
  painting added or painted again has to line up too. Lay it over summer's first: if
  anything has moved, the map is wrong for it. A season's own are its painting, its
  masks (`art/town/masks/<season>/`), its front parts, its water and its wheel. The
  lit windows are summer's alone: `make.py` finds their glass in summer's painting,
  where none is painted lit, cuts it by summer's masks, and puts it in one
  `lights.png` for all four. A season whose windows are painted otherwise (frost,
  other panes) needs lights of its own.
- **Remaking the pictures.** First `cut.py --season=<season>`, if a painting or a cut
  changed. Look over its `--check` pictures. Then `make.py`, then `moving.py`, which
  reads the masks too. Then `test_savers.gd`. A cut takes the Mac about half a minute
  a part (`HF_HUB_OFFLINE=1` once the model is downloaded).
- **A season's cuts go wrong where its painting differs.** Every season is cut from
  the same boxes and points, so a basket of different produce or a bare tree comes out
  wrong. Look over every season's check pictures, not only the season you meant to
  change. Cut from summer's points, the first stall basket's produce was missing in
  all three new seasons, autumn's second basket of apples too, and bits of path came
  away with the bridge's wall. `SEASON_CUTS` in `cut.py` gives a season a part's
  whole cut in place of the shared one: `_baskets()` and `_ARCH` are the pattern.
  SAM cuts a tree with no leaves as one blob, which would hide everyone behind it.
  `"bare": True` keeps only its bark, the snow lying on it and its dark lines
  (`bare()`).
- **Water is told by its colour.** In winter the ice along the banks is paler than
  the water and would be carried down the river with it. `moving.py` takes only the
  darker blue there (`ICY`), and the white of foam only in the boxes of `FOAM`. A
  painting with other water needs its own rule. Look at its frames with
  `town_shot.gd --count`. Winter has no wheel: its wheel is painted with snow, which
  turning would leave behind. Without a `wheel` in a season's `moving.json`, the
  painted wheel stands still.
- **What changes with the season, in `town.gd`.**
  - `_ambient()`: the snow, the leaves (`AUTUMN_LEAVES`), the petals, the butterflies,
    the fireflies and winter's extra smoke.
  - `SEASON_DAYS`, `TURN_AT`, `TURN`, `BAND` and `BAND_STEPS` at the top.
  - Anything that should change as the new season reaches the screen reads
    `_season_now()`, not `_season`, which moves on only when the turn ends.
  - `begin()` picks the first season from the month: December to February is winter.
- **The turn's cost.** Town at 30 frames a second leaves the Pi about 4 ms of each
  frame. Fading the whole painting into the next would be another draw over the whole
  screen, about 9 ms. So the turn draws only its band twice, `BAND` rows in
  `BAND_STEPS` strips. 160 rows in 10 strips holds 30 frames a second; 240 in 16
  dropped to 29 while the band was all on screen. Measure on the TV again before
  widening it.
- **Memory.** Through a turn both seasons' pictures are held: 176 MB of the driver's
  buffers, against 130 to 150 MB for one season. A season's folder is 2.2 to 2.7 MB,
  most of it the painting (WebP at quality 92). Bigger paintings or a fifth season add
  to both.
- **Reading the next season.** It is read the evening before, on a `WorkerThreadPool`
  task. Each picture is then made into a texture on the main thread, one a frame
  (each takes the Pi a few milliseconds). The task's function captures only locals,
  never the saver: the menu may let the saver go while it reads, and
  `_notification(NOTIFICATION_PREDELETE)` waits for the task. If a season's pictures
  cannot be read, `_stuck` is set, and that season stays on screen.
- **Clear pixels keep a colour.** Every Town picture is drawn with linear filtering,
  so a clear pixel is blended into its neighbours. Give a clear pixel at the edge of
  any new picture its neighbour's colour, as `make.py` does for the front parts. Left
  black, it draws a dark line round the shape.
- **Checking a turn.** `CONSOLE_TOWN=none@50@summer@turn` with `town_shot.gd
  --after=8 --count=20 --every=2` takes pictures through it. The turn waits for the
  thread's read, so on a Mac the first picture or two after 58 seconds may still show
  summer. That is the wait, not a fault.
- **Checking on the TV.** Run `pi/dev/saver_bench.gd` from the menu as a game: a
  folder in `~/games` whose `game.json` command runs it. `session.py` runs that
  command through a shell, so it can begin with `CONSOLE_TOWN=…`. wizardbox has a
  script that does this, `~/staging-town/town_ontv.sh`. It restarts the menu, so look
  before taking the screen, and delete the folder afterwards.
- **Not yet checked.** Nobody has watched a turn on the TV, or the seasons over hours.
  `docs/town.png` is from before the seasons, in summer.

## What is where

```
deploy.sh               copy to the Pi and run the setup
art/make_art.py         draws the logo files
games/                  game folders to install (menu entry and cover; packs stay on the Pi)
pi/setup-pi.sh          boot logo, quiet boot, and the service that starts the menu;
                        dev/test_boot_settings.sh tests what it and wifi-country.sh
                        write into the boot files of Raspberry Pi OS and of Armbian
pi/boot-logo/           the boot logo (a Plymouth theme)
pi/start-console.sh     starts cage (one full-screen app, no desktop) with the session in it;
                        when that fails within a minute it holds the end of the log on
                        the TV for 15 s, since the service starts it again at once
pi/session.py           menu -> game -> menu loop, and the way back out of a game: the
                        game's whole process group asked to stop, and made to after 3 s
                        (a game deaf to TERM, as Ren'Py under Box64, kept the screen);
                        dev/test_session_stop.py tests it. A game that ends may name
                        the next to start, with no menu between, and the menu may name
                        the game Get Games is to open on (dev/test_play_next.py).
                        It also keeps the receiver for games sent from a computer running
                        (keep_receiver), and stops it for a factory reset
pi/pad_host.py          the gamepad for phones, served while a game with no page of its own runs
pi/pad/index.html       that gamepad's page
pi/vpad.py              virtual controllers and keyboards, through /dev/uinput
pi/pad_layout.py        asks SDL for the layout of a pad that comes through as a joystick
pi/tv_remote.py         the TV's own remote over HDMI-CEC, switching the TV to the console, and
                        the phones' TV menu (the console's volume, show the console, on, off,
                        two settings; dev/test_tv.py)
pi/cec_watch.py         listens to the TV over CEC: whether it shows the console, for the menu
pi/VERSION              the console software's version
pi/preload.sh           loads the menu's programs during the boot logo
pi/launcher/            the menu itself, a Godot project run straight from this folder
pi/launcher/opening.gd  the opening run; its pictures are in pi/launcher/opening/
pi/launcher/guide.gd    the controller guide's pages and words (launcher.gd draws them),
                        and a new console's four steps to its home Wi-Fi;
                        dev/test_guide.gd tests it
pi/launcher/remote.gd   phones as the menu's remote; remote/index.html is their page
pi/launcher/wifi.gd     the Wi-Fi screen's state and words (launcher.gd draws them)
pi/launcher/shelf.gd    the games list's row of cartridges, in 3D: where each stands, how
                        the row moves, and a game's start
pi/launcher/cartridges.gd  the five designs a game can be shown on, the video tape a
                        streaming service is on, the deck each drops into, and a
                        favourite's star; sculpt.gd builds their shapes
pi/launcher/shop.gd     the games list's other look, chosen on the Screen screen: a game
                        shop walked into, each game a box on its shelf, and a game's
                        start; dev/test_shop.gd tests it
pi/launcher/library.gd  favourites and each game's cartridge (shelf.json), the list's
                        order, the Apps button, the search, the streaming services' row,
                        and which games Get Games installed; dev/test_library.gd tests it
pi/launcher/children.gd whether children use the console (children.json), and the
                        screen that asks (launcher.gd draws it); dev/test_children.gd
                        tests it
pi/launcher/fetch.gd    the screen that fetches a program an entry needs before it can
                        start (a streaming service's browser): its state and words
                        (launcher.gd draws them); dev/test_fetch.gd tests it
pi/streaming/           the streaming services the console carries, a folder each
                        (youtube/, youtube-kids/), browser.sh, which starts the browser
                        on a service's page, kept to its hosts if it names them, and
                        setup-browser.sh, which fetches the browser;
                        dev/test_streaming.sh tests the scripts
art/make_streaming_art.py  draws each service's label, the cover.png in its folder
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
pi/launcher/computers.gd  what the receiver for games sent from a computer asks the menu to
                        show: a code, a game that arrived, progress; dev/test_computers.gd tests it
pi/usb.py               games from a USB stick; launcher/usb.gd is its screen
pi/bluetooth.py         wireless controllers; launcher/bluetooth.gd is its screen
pi/camera.py            the cameras and a camera's picture; launcher/camera.gd is its screen,
                        dev/test_camera.py tests it
release.sh, pi/update.py, pi/update-root.sh, pi/update-check.sh   updates (see Updates)
../.github/workflows/release.yml, ../.github/release-version.sh   the Release action,
                        which runs release.sh on GitHub and publishes what it makes
pi/release-signers      the keys a release may be signed with: the Mac's and the action's
pi/launcher/update.gd   the Update screen's state and words, and the question asked
                        as the console starts
pi/timezone.sh          sets the time zone, as root (setup-pi.sh installs it)
pi/launcher/pad_server.gd, qr_code.gd   the page's server and the code, from Wizard Siege
art/opening/            cuts the paintings into those pictures (cut.py, depth.py, paint.py and fill.py, make.py; layers.py)
art/town/               makes the Town saver's people, props, map and pictures (make.py), the
                        masks its front parts are cut by (cut.py), and its water and wheel (moving.py)
art/make_sounds.py      makes the intro's sounds, into pi/launcher/sounds/
pi/launcher/intro_sound.gd  plays them in time with the intro
pi/dev/press.py         press keys or gamepad buttons on the Pi over SSH (--unknown-pad: one no layout knows)
pi/launcher/padsetup.gd setting up the buttons of a pad no layout knows
pi/dev/order.py         the menu's order of games and of streaming services, and the
                        presses to reach one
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
`key:search`, then `type:` for a name, `key:store`, and `key:stream`) and a gamepad's
buttons (`pad:y`, `pad:select`, `pad:dright`, `pad:a`, `pad:rb`, `pad:lb`), which is
how the row of letters a gamepad searches with was seen. `--next=FILE` keeps the choice the menu
hands the session as it closes. It waits for a frame before each picture, and a window covered by another draws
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
against a stand-in for `nmcli` that answers as the Pi's did (39 tests, about a
minute). `godot --headless --path pi/launcher -s "$PWD/pi/dev/test_guide.gd"` tests
the guide's four steps to the home network with a stand-in for `remote.gd`: what each
says, what a join that failed leaves on the TV, and the page that says the console is
connected (49 checks).

A screen saver shows on a Mac as on the Pi: OK on its row of the Screen screen, or the
menu started with `CONSOLE_IDLE=5` once one is chosen. `godot --headless --path
pi/launcher -s "$PWD/pi/dev/test_savers.gd"` plays each of the seven through half an
hour of its own time with no window, in about a minute, and says how many games each
finished and how long they took (for Town: its errands, its days, the fish caught,
and the townsperson who did least). It ends with 1 if one has stuck.
`CONSOLE_SAVER_TRACE=1` has the menu print the frames a saver drew, every ten seconds.
`CONSOLE_TOWN=fair@520` starts Town on that day's event (`market`, `merchant`, `fair`,
`kites` or `none`) that many seconds into its 660-second day: 520 is the fair's
fireworks, 440 dusk. `fair@520@winter` starts it in winter, and `none@50@summer@turn`
in summer with autumn coming eight seconds later. `pi/dev/town_shot.gd` stands people at points of the painting
and saves pictures, to see that a front part hides them as it should, and the water
and the wheel from one frame to the next (its comment has the command).
`pi/dev/saver_bench.gd` draws one saver as the resting menu does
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
  Mac. Through the guide's first pages the graphics driver held 141 to 178 buffers.
  On 2026-11-24 the owner's iPhone scanned the games list's code, opened the remote
  and worked the menu with it (arrows, OK, Back, Menu); Wizard Siege's Phone Duel took
  the phone over with nothing to scan, and after its Exit the phone was back on the
  remote by itself. The guide's own code was not the one scanned, and no Android phone
  has been tried. Real controllers: [Which controllers work](#which-controllers-work).
- The setup hotspot has been walked on wizardbox's own display with the stand-in Wi-Fi
  and the phone page in WebKit: the join code, then the address code once a "phone"
  was on it, Wi-Fi from the phone (after the TV's code), a wrong password with the
  hotspot back, the right one with the guide showing the new address's code. The
  three codes read back as they should (OpenCV). The real radio raised it once as root
  (TASK-10), and the console's user is now allowed to (pkcheck). On 3 Dec 2026 its owner
  walked it for real, on wizardbox with no cable: the menu raised the hotspot as its
  own user, a phone joined it and had an address 4 s later, and stayed 53 s on a
  network with no internet. The home network was joined 3.6 s after the hotspot went
  down for it. In the 28 s after that the phone followed to the new address's code,
  the guide was closed, the menu looked for an update and asked about one, and the
  owner said OK (the system's journal and the menu's log). Which phone was not noted.
  Not yet: how long a phone takes to find the hotspot again after a wrong password.
- A console was started from the published image for the first time by its owner,
  with no cable (reported 5 Dec 2026). It reached its menu, and the walk above went wrong in
  three places: the guide asked for a cable for its first 20 seconds, nothing said
  the second code was a new one to scan, and a join that failed left the console
  with no network and no way in. The four counted steps, the hotspot three seconds
  in and the hotspot brought back after every failed join are the answer to those.
  They have been walked on the Mac only, with the stand-in Wi-Fi and a scripted
  phone: each step's page, a wrong password (the TV back at step 1 with what went
  wrong), a hotspot that would not come back (a new name on the TV), and a console
  left on the Wi-Fi screen.
- On 5 Dec 2026 its owner walked the four steps for real, on a Pi 5 started from a
  test image with no cable, with an iPhone (the system's journal and the menu's log,
  read over SSH after). The console's own Wi-Fi came up, the phone joined it, scanned
  the second code and was trusted, and chose the home's 5 GHz network. That join
  failed, and 3 s later the console's own Wi-Fi was back; the phone was on it again
  54 s after that. A second try, at the home's 2.4 GHz network, joined 6.7 s after
  the hotspot went down for it, and the phone followed. Two things came of it. The
  TV had said "Wrong password" for the first try, where the network had refused the
  console before any password was tried (`"why": "refused"`, above). And after step 4
  nothing said the steps were over: the "You are connected" page. Both answers have
  been seen on the Mac only, the first against lines copied from that journal. Not
  yet: either of them on a Pi, why that network refused, and whether anyone heard
  the chime.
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
  touches, and on 2026-11-24 by the owner's iPhone, in Sonic Robo Blast 2 started from
  the phone's remote: the D-pad and a button held together both worked, nothing
  scrolled, zoomed, selected or popped up under two thumbs, the pad filled the screen
  the long way held upright and sideways, and Home held for a second brought the menu
  back with the phone on the remote. Not yet on Android, and whether the phone dims in
  a long game was not watched.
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
- The Store page button has been pressed on a Mac only (2026-12-06), against a
  made-up games folder: one game with itch.io's note, one with GOG's, one from a
  folder of its own, and Get Games. With scripted presses (`shots.gd`) the line was
  there for the two from Get Games and not for the third, G did nothing on the third,
  and on the second it flew Get Games' cartridge into its deck and handed the session
  Get Games with `"show": "gog-star-trader"`. The phone's key was walked in Chrome
  and WebKit against that menu: lit on those two games, dim on the third, on Get
  Games and with the system menu open, and pressed it said "Starting Get Games" and
  the menu closed with the same choice. A gamepad's RB was not pressed, and no Pi,
  phone or TV has seen any of it.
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
- On the Pi the opening run draws 24 to 30 frames a second, not the Mac's 60: on
  wizardbox's TV on 2026-11-25, with four layers a world, each world held 30 frames
  a second most of the time and averaged 24 to 30 (the jungle and the first moments
  least), with a probe since removed. Its pictures were late for one frame, and the
  driver held up to 250 buffers (182 MB). On 2026-11-20, with five layers a world and
  the menu as it was then, it drew 16 to 21 with about 180 buffers. The graphics chip
  is the limit. Here each full-screen quad drawn with Godot's 2D shader costs about
  9 ms at 1080p, a plain rectangle too:
  - the menu's backdrop, drawn behind the run though the run hid it: about 10 ms. It
    went on 2026-11-24, with the games list's shelf;
  - drawing the world view onto the screen: about 10 ms;
  - each 960 x 540 layer: about 4 ms, with up to eight layers a frame in a dive.

  The
  world view could go further at 640 x 360 (`SHRINK` 3), or blitted straight to the
  screen with `RenderingServer.viewport_attach_to_screen`, which cost nothing measurable.
  None of this is done: the run is fine as it is for now.
- The sounds have been checked as numbers and in the Mac recording's mix (no clipping),
  and on 2026-11-24 by ear on wizardbox's TV, through HDMI 1 (`vc4hdmi0`, the port
  beside the power): the opening, the logo, the menu's sounds and Sonic Robo Blast 2's
  music all sounded right. HDMI 2 and the headphone jack have not been listened to;
  the jack was left unheard by the owner's choice. On the Pi, Godot finds no
  PulseAudio and falls back to ALSA.
- What is painted in behind each layer is the inpainting model's guess at what is
  there, and Depth Anything's guess at how far away it is. Where the second is wrong,
  a piece of painted-in wall moves with a nearer layer, or a farther one. A floor
  that runs from far to near is in one layer, so it moves at one pace, where in a
  real room its near end would rush past. Checked by eye in the Mac recording
  (2026-11-25): the weakest is the temple's floor under the log, painted in bigger,
  flatter flagstones than the painting's, with a light seam where they meet. The
  dive still brings the next world in through a dither, as before. Seen on
  wizardbox's TV the same day, as in the recording.

- Wizard Siege is listed as "Keyboard and mouse" from reading its code (WASD or arrows
  to move, mouse to draw runes). Nobody has played it that way on the Pi yet.
- Fonts are Jersey 10 and Jersey 25, under the SIL Open Font License
  (`pi/launcher/fonts/OFL.txt`).
