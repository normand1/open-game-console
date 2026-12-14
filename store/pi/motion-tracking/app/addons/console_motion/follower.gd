extends RefCounted
## Follows hands from one sighting to the next, for a game in which they move fast.
##
## The Pi sees a hand 16 to 27 times a second, and a game draws 60 frames in that
## second. A hand that is swung covers a lot of screen between two sightings. Three
## things make that play well, and this does all three:
##
##   the path     everything between the last sighting and this one counts. A fast
##                swipe then cannot jump over a block between two looks of the camera.
##   shown        where to draw the hand: a little ahead of its last sighting, moved on
##                every frame, to hide the camera's and the tracker's delay.
##   a carry      a fast hand that drops out of sight, as a blurred fist does in the
##                middle of a punch, is taken to go on the way it was going for a
##                moment more.
##
##     const Follower := preload("res://addons/console_motion/follower.gd")
##     var follower := Follower.new()
##
##     func _process(delta: float) -> void:
##         var now := Time.get_ticks_msec() / 1000.0
##         var frame := tracker.take()
##         if frame != null:
##             var found := []
##             for hand in frame.hands:
##                 found.append({"id": hand.id, "at": hand.middle(), "reach": 30.0})
##             for hand in follower.sight(found, now):
##                 ...                  # strike what lies along hand.path
##         for hand in follower.update(delta, now):
##             ...                      # a swing carried on: strike along hand.carry
##         ...                          # draw each of follower.hands at hand.shown
##
## Positions are in the game's own pixels: the numbers below suit a screen 960 across.
## Give sight() arms, not hands by their fingers (`--follow=arms`), where they are
## thrown: a hand followed by its fingers is lost in a punch.


## One hand being followed. A game that keeps notes of its own on each hand extends
## this, and gives its class to _init.
class Hand:
	var id := 0
	var at := Vector2.ZERO  ## where the camera last saw it
	var was := Vector2.ZERO  ## and the time before
	var shown := Vector2.ZERO  ## where to draw it: ahead of `at`, and smoothed
	var speed := Vector2.ZERO  ## pixels a second, between the last two sightings
	var reach := 30.0  ## how far from `at` it touches, as the game said in sight()
	var seen := 0.0  ## when it was last seen, on the game's clock
	var news := false  ## a sighting has arrived since the last update()
	var first := true  ## there is no sighting before this one to have moved from
	## From `was` to `at` in short steps, ending on `at`. One point on a first sighting.
	var path := PackedVector2Array()
	var sightings := 0  ## in a row, without a gap
	var carried := false  ## its swing has been carried on since it was last seen
	## The way a carried-on swing went, in short steps onward from `at`.
	var carry := PackedVector2Array()
	var carried_to := Vector2.ZERO  ## and where it ended


## id -> Hand, for every hand seen in the last `gone` seconds.
var hands := {}

var gone := 0.35  ## seconds without word of a hand before it is forgotten
var gap := 0.3  ## seconds without word of it before its next sighting counts as a first
## Pixels. Further than this between two sightings is not one movement: the tracker has
## mistaken one arm for the other, or found someone else. Not a swing through
## everything between.
var jump := 300.0
var top_speed := 2500.0  ## pixels a second: no hand is taken to move faster
var step := 14.0  ## pixels between the points of a path
var lead := 0.03  ## seconds `shown` runs ahead, beyond the time since the last sighting
var most_lead := 0.1  ## and the most it runs ahead in all
var ease := 28.0  ## how quickly `shown` closes on where it is aimed: higher is quicker
## Whether swings are carried on. A game turns it off while nothing can be struck.
var carrying := true
var overdue := 0.11  ## seconds without word of a fast hand before its swing is carried on
var fast := 600.0  ## pixels a second: a hand slower than this is not swinging
var carry_for := 0.1  ## seconds of its last speed a swing is carried on for
var carry_most := 200.0  ## pixels: the furthest a swing is carried

var _kind: Variant = Hand


## `kind` is the class of hand to make: Hand, or the game's own that extends it.
func _init(kind: Variant = null) -> void:
	if kind != null:
		_kind = kind


## Takes the camera's latest sighting of the hands, [{id, at, reach}], at time `now` in
## seconds on any steady clock. `reach` may be left out. Returns the hands just seen,
## each with its new `path`.
func sight(found: Array, now: float) -> Array:
	var just_seen := []
	for seen: Dictionary in found:
		var hand: Hand = hands.get(seen.id)
		var fresh := hand == null
		if fresh:
			hand = _kind.new()
			hand.id = seen.id
			hand.at = seen.at
			hand.shown = seen.at
			hands[seen.id] = hand
		hand.first = fresh or (not hand.news and now - hand.seen > gap) \
				or hand.at.distance_to(seen.at) > jump
		hand.sightings = 1 if hand.first else hand.sightings + 1
		hand.carried = false
		hand.was = hand.at
		hand.at = seen.at
		hand.reach = seen.get("reach", hand.reach)
		hand.news = true
		if hand.first:
			hand.speed = Vector2.ZERO
			hand.was = hand.at
		else:
			hand.speed = ((hand.at - hand.was) / maxf(now - hand.seen, 0.01)).limit_length(top_speed)
		hand.seen = now

		var steps := 1 if hand.first else clampi(ceili(hand.was.distance_to(hand.at) / step), 1, 48)
		hand.path.resize(steps)
		for i in steps:
			hand.path[i] = hand.was.lerp(hand.at, float(i + 1) / steps)
		just_seen.append(hand)
	return just_seen


## Moves every hand on by `delta` seconds: call it once for each frame the game draws,
## after sight(), with the same clock. It forgets hands that have gone and moves each
## `shown`. Returns the hands whose swing has just been carried on, each with the way it
## went in `carry`: a guess, so let it break a block but never cost the player anything.
func update(delta: float, now: float) -> Array:
	var carried := []
	for id: int in hands.keys():
		var hand: Hand = hands[id]
		if now - hand.seen > gone:
			hands.erase(id)
			continue
		# Ahead of the last sighting by the time since it and a little more.
		var aim := hand.at + hand.speed * clampf(now - hand.seen + lead, 0.0, most_lead)
		hand.shown = hand.shown.lerp(aim, 1.0 - exp(-delta * ease))
		if carrying and not hand.carried and now - hand.seen > overdue and hand.sightings >= 2 \
				and hand.speed.length() > fast:
			hand.carried = true
			var onward := (hand.speed * carry_for).limit_length(carry_most)
			var steps := clampi(ceili(onward.length() / step), 1, 16)
			hand.carry.resize(steps)
			for i in steps:
				hand.carry[i] = hand.at + onward * float(i + 1) / steps
			hand.carried_to = hand.at + onward
			carried.append(hand)
		hand.news = false
	return carried


## The hand that has just moved into `rect`, or null: how a block on a menu is struck.
## A hand that was already there does not count, nor one seen for the first time. The
## rectangle is taken as larger by `grow` of the hand's reach.
func entered(rect: Rect2, grow := 0.5) -> Hand:
	for hand: Hand in hands.values():
		if not hand.news or hand.first:
			continue
		var grown := rect.grow(hand.reach * grow)
		if grown.has_point(hand.was):
			continue
		for point in hand.path:
			if grown.has_point(point):
				return hand
	return null


## Whether a hand is drawn over `rect`.
func hovering(rect: Rect2) -> bool:
	for hand: Hand in hands.values():
		if rect.has_point(hand.shown):
			return true
	return false


## Where each hand is drawn: what hold.gd takes.
func spots() -> Array[Vector2]:
	var all: Array[Vector2] = []
	for hand: Hand in hands.values():
		all.append(hand.shown)
	return all
