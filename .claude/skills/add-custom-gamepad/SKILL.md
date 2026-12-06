---
name: add-custom-gamepad
description: Add or change a custom gamepad for one game on the console - a phone button layout made for that game, offered to its players beside the standard gamepad. Use when asked to make a game its own gamepad, controller layout or phone controls.
---

# Add a custom gamepad for a game

A custom gamepad is one JSON file, a **layout**, in `menu/pi/gamepads/`. That folder is
the **index**: when a game starts, the console sends phones every layout that lists the
game, each phone asks once which to use (the standard gamepad stays a choice), and
Gamepads at the top left of the phone changes it later. The pull request is that one
new file. No code changes.

The layout's form, every field and limit, is the docstring of
`menu/pi/custom_gamepads.py`; read it before writing. A worked example:
`menu/pi/gamepads/traffic-department-2192.json`.

## 1. Find the game's id

A layout names games by **id**: the game's folder name in `~/games` on a console, the
same on every console.

- On a console: `ls ~/games`.
- From the Internet Archive (store item `msdos_...`): from the repo's root,
  `python3 -c "import sys; sys.path.insert(0, 'store/pi/backend'); import archive; print('archive-' + archive.game_id('ITEM', set()))"`.
- From GOG: `gog-` and GOG's slug for it, its underscores made dashes
  (`beneath_a_steel_sky` is `gog-beneath-a-steel-sky`).
- From the tested list: `itch-` or `portmaster-` and the `id` in its file in
  `tested-games/`.

A game a console can get from two places has two ids: list both.

A name that ends `-*` is a family: every game whose id starts so. Use one only where
the console names the folders itself and one pad fits them all, as the ROMs a computer
sends are named (`rom-snes-*`: `menu/pi/gamepads/rom-snes.json` is the example).
`"first": true` beside it makes the layout what a phone opens on, with no question:
only for the pad the games were made for.

Done when: you hold each id as an exact string.

## 2. Learn the game's controls

Every action a player needs, and the key or button the game reads for it, from the
game itself: its manual, its in-game help, the words in its files
(`strings FILE | grep -i -E "hit|press|key"` finds a DOS game's own instructions), or
playing it with a keyboard. Note where each one came from.

Done when: each action has its key and its source, and anything not confirmed is
marked so.

## 3. Write the layout

Make `menu/pi/gamepads/NAME.json`, NAME the game's name in lower-case words joined by
dashes. Lay it out for a phone held sideways:

- the D-pad, or the steering, under the left thumb (x below 0.3);
- the main action, the largest button, under the right thumb (x above 0.75);
- the rarer actions between them, smaller;
- short labels in the game's own words ("Boost", not "Ins").

The phone's top strip always carries Gamepads, Keyboard and Home, so the layout holds
only the game's own actions. `"strip": "bottom"` in the layout moves that strip to the
foot of the phone, and the controls then start at its top edge: for a pad with buttons
that belong there (`menu/pi/gamepads/rom-snes.json` has its L and R so). Keys are the names in `vpad.KEYS`:
`python3 -c "import sys; sys.path.insert(0, 'menu/pi'); import vpad; print(' '.join(vpad.KEYS))"`.
Words a game asks for (a name, a number from its menu) go through Keyboard.

Done when: every action from step 2 is a control, or is reached through Keyboard.

## 4. Check it

```sh
python3 menu/pi/custom_gamepads.py menu/pi/gamepads/NAME.json
cd menu/pi && python3 -m unittest dev.test_custom_gamepads
```

Done when: the first says `good`, and the tests say `OK`.

## 5. Look at it, and press every control

```sh
cd menu/pi && python3 pad_host.py --port=18095 --fake --layout=gamepads/NAME.json
```

Open `http://localhost:18095` in a browser at a phone's size held sideways (844 by 390,
with touch), choose the layout, and press each control in turn: the terminal prints
each key as it goes down and up. Hold the phone upright (390 by 844) too: the page
turns itself. Take a screenshot of each.

Done when: every control printed its key, no two overlap, and every label fits.

## 6. Open the pull request

One new file, `menu/pi/gamepads/NAME.json`. Commit it as the repo's `CLAUDE.md` says.
In the pull request's description:

- the game, and its ids;
- a table of each control, its key, and where the key came from (step 2);
- whether it was played on a console, or only checked as above;
- the screenshots.

A merged layout reaches consoles with their next update of the console's software.
