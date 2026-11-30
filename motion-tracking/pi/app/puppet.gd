extends RefCounted
## The script two made-up hands follow to work the strings, to test them with no camera
## and nobody there: `--puppet` after the ` -- ` in the game's command.
##
## They make a string, flick it both ways, make a second, run a finger down through
## both, move an end of the first, pull it slowly aside until it slips, pluck the second
## while its end is being moved, and take both away. Then they start again. A hand is
## only there while it has something to do, and is a new hand each time, as the
## tracker would have it.
##
## The hands themselves are the motion library's (addons/console_motion/puppet.gd),
## which moves them by a script like this one and gives them to the game as the
## tracker would.

const Puppet := preload("res://addons/console_motion/puppet.gd")

const PICTURE := Vector2(720, 540)  # the script below is written in these pixels
const LAP := 24.5  # seconds before the script starts again

# Each hand's visits: [seconds, x, y, pinch] steps, the hand moving evenly from one to
# the next. x and y are where its first finger's tip is while it is open (pinch 0) and
# where the pinch is while it pinches (1).
const LEFT := [
	# Makes the first string with the right hand: (150, 330) to (570, 270).
	[[0.3, 270, 340, 0], [1.0, 335, 300, 0], [1.3, 335, 300, 1], [2.6, 150, 330, 1],
		[2.9, 150, 330, 1], [3.05, 150, 330, 0], [3.5, 150, 330, 0]],
	# The second, above it: (230, 150) to (520, 200).
	[[5.9, 300, 200, 0], [6.3, 325, 170, 0], [6.6, 325, 170, 1], [7.6, 230, 150, 1],
		[7.8, 230, 150, 1], [7.95, 230, 150, 0], [8.4, 230, 150, 0]],
	# Takes the first string's left end and moves it in: shorter, so higher.
	[[10.5, 140, 300, 0], [11.0, 140, 300, 0], [11.2, 150, 330, 1], [12.2, 300, 400, 1],
		[12.4, 300, 400, 1], [12.55, 300, 400, 0], [13.0, 300, 400, 0]],
	# Flicks the second while the right hand has its end.
	[[16.2, 330, 90, 0], [16.5, 330, 90, 0], [16.75, 330, 240, 0], [17.2, 330, 240, 0]],
	# Takes the second away: one end carried to the other.
	[[19.0, 216, 123, 0], [19.4, 216, 123, 0], [19.6, 230, 150, 1], [20.4, 405, 183, 1],
		[20.6, 405, 183, 1], [20.75, 405, 183, 0], [21.2, 405, 183, 0]],
]
const RIGHT := [
	[[0.3, 450, 340, 0], [1.0, 385, 300, 0], [1.3, 385, 300, 1], [2.6, 570, 270, 1],
		[2.9, 570, 270, 1], [3.05, 570, 270, 0], [3.5, 570, 270, 0]],
	# Flicks the first string down, then back up.
	[[3.9, 400, 230, 0], [4.3, 400, 230, 0], [4.5, 400, 360, 0], [4.9, 400, 360, 0],
		[5.1, 400, 230, 0], [5.5, 400, 230, 0]],
	[[5.9, 400, 200, 0], [6.3, 375, 170, 0], [6.6, 375, 170, 1], [7.6, 520, 200, 1],
		[7.8, 520, 200, 1], [7.95, 520, 200, 0], [8.4, 520, 200, 0]],
	# Down through both.
	[[8.8, 450, 110, 0], [9.2, 450, 110, 0], [9.7, 450, 400, 0], [10.1, 450, 400, 0]],
	# Pushes the first slowly aside until it slips off the finger.
	[[13.4, 440, 250, 0], [13.8, 440, 250, 0], [14.6, 440, 330, 0], [15.0, 440, 330, 0]],
	# Holds the second's right end while it is flicked, then shortens it as it rings.
	[[15.4, 510, 170, 0], [15.8, 510, 170, 0], [16.0, 520, 200, 1], [16.6, 520, 200, 1],
		[17.8, 420, 185, 1], [18.0, 420, 185, 1], [18.15, 420, 185, 0], [18.6, 420, 185, 0]],
	# Takes the first away.
	[[21.4, 584, 243, 0], [21.8, 584, 243, 0], [22.0, 570, 270, 1], [22.9, 320, 392, 1],
		[23.1, 320, 392, 1], [23.25, 320, 392, 0], [23.7, 320, 392, 0]],
]


## The hands, ready to give to the tracker (Tracker.puppet).
static func hands() -> Puppet:
	return Puppet.new(LEFT, RIGHT, LAP, PICTURE)
