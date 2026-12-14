# Console Motion, the Godot addon

Version 0.3.0. Seven scripts that let a Godot game on the Open Game Console be played
with the hands:

| | |
|---|---|
| `tracker.gd` | Starts the console's tracker and hands over each frame: the picture, the hands or fists in it, and each player's whole figure. With people watching, it can have the player picked by their hands held up |
| `picture.gd`, `picture.gdshader` | Shows the camera's picture |
| `follower.gd` | Follows fast hands between sightings: the path swept, where to draw, a swing carried on |
| `hold.gd` | A square to hold a hand on, in place of a button |
| `fingers.gd` | Which of a hand's 21 points is which, and whether it is pinching |
| `puppet.gd` | Hands that move by a script, to test with no camera |
| `figures.gd` | Players that move by a script, one or two, the same way |

Each script's first comment says how to use it. They find each other with `preload`,
and expect to be at `res://addons/console_motion/`.

This folder is a copy. It comes from the Open Game Console Motion library, which also
has the tracker these scripts start, an example game, and the README to read first.
Change it there, and copy it into a game with the library's `tools/add_to_game.sh`.

MIT licence: [LICENSE](LICENSE).
