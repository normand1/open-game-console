extends RefCounted
## A square to hold a hand on: the button of a game that has no buttons.
##
## Nothing is pressed in a game played with the hands, and a hand passes over
## everything on its way to somewhere else. So a choice that must not be made by
## accident is a square a hand has to stay on while it fills.
##
##     const Hold := preload("res://addons/console_motion/hold.gd")
##     var again := Hold.new(Rect2(588, 12, 120, 120), 1.5)
##
##     func _process(delta: float) -> void:
##         if again.update(delta, spots):         # where the hands are: Vector2s
##             start_again()
##         ...                                    # draw again.rect, filled by again.share()
##
## Make none of them leave the game: an EXIT square was too easy to hold by accident.
## Leaving is the console's, Home held on a gamepad: the phone's, which the console
## serves while a game with no `phones` in its `input` runs, or a real one.

var rect: Rect2
var seconds: float  ## how long a hand must stay
var held := 0.0  ## seconds held so far
var waits := false  ## the hand that filled it has not yet left


func _init(where: Rect2, how_long: float) -> void:
	rect = where
	seconds = how_long


## Whether any of these places is on the square.
func has(spots: Array) -> bool:
	for spot: Vector2 in spots:
		if rect.has_point(spot):
			return true
	return false


## Call once a frame with where the hands are. True once, as the square fills.
func update(delta: float, spots: Array) -> bool:
	return press(delta, has(spots))


## The same, for a game that works out for itself whether a hand is on the square.
func press(delta: float, on: bool) -> bool:
	if waits:
		waits = on
		return false
	# A hand that slips off for a moment loses some of its time, not all of it.
	held = clampf(held + (delta if on else -2.0 * delta), 0.0, seconds)
	if held < seconds:
		return false
	wait()
	return true


## How full it is, 0 to 1: draw it filling.
func share() -> float:
	return held / seconds


## Empties it, and has the hand leave the square before it counts again: for when
## what the square does has just been done some other way.
func wait() -> void:
	held = 0.0
	waits = true


## Empties it.
func clear() -> void:
	held = 0.0
	waits = false
