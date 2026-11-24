extends Control
## Strings: the motion test's second mode. Pinch with both hands and pull them apart,
## and a string is stretched between the two pinches. Flick a finger across it and it
## sounds, lower the longer it is. Pinch an end to move it.
##
## main.gd hands over each frame's hands (feed). Everything here is worked out from
## their 21 points:
##
##   a pinch   the tips of the thumb and first finger less than a third of the palm's
##             length apart. A hand that starts a pinch within reach of a string's end
##             takes that end; two hands pinching with nothing in them make a new string.
##   a flick   any fingertip of an open hand going from one side of a string to the
##             other between two looks. The string catches on the finger and is pulled
##             aside with it, then slips off and rings once pulled far enough. A fast
##             finger is past that point by the next look, so it rings at once. The
##             rest of the hand following through does not sound it again.
##
## A string is one rectangle with a shader (string.gdshader), so that one ringing costs
## the Pi no more to draw than one at rest. Hands, ends and note names are drawn with
## lines and rectangles on a layer above, only when a frame brings new hands.

const SHADER := preload("res://string.gdshader")

const SHELL := Color("222326")
const BEZEL := Color("f2796b")
const BONE := Color("f5efe2")
const MIST := Color("a9d9d3")
# A string's colour, from its pitch: A2 and below, then each octave up to A6.
const SHADES: Array[Color] = [Color("f2796b"), Color("f4c26b"), Color("d8ecc0"), Color("a9d9d3"), Color("9db8ff")]

const MOST := 8  # strings at once; a ninth takes the oldest one's place
const SHORTEST := 44.0  # pixels: a string let go shorter than this is taken away
# A string's pitch is this over its length, as a real string's is: one as long as the
# picture is wide (720) sounds A2, 110 Hz, and half that length an octave higher.
const TUNED := 110.0 * 720.0
const LOWEST := 70.0
const HIGHEST := 2200.0
const BASES: Array[int] = [110, 220, 440, 880, 1760]  # the notes in sounds/, in Hz
const PINCH_BEGINS := 0.30  # thumb tip to fingertip, as a share of the palm's length
const PINCH_ENDS := 0.45  # wider than PINCH_BEGINS, so a pinch does not flutter
const FORGET_AFTER := 0.5  # seconds out of sight before a hand's pinch is let go
const SETTLE := 0.3  # seconds after a pinch opens before that hand's fingers can flick
const FOLLOW := 0.7  # how much of the way a held end moves to the pinch at each look
const PAD := 12.0  # room round a string in its rectangle, for the glow
const EDGE := 6.0  # ends are kept this far inside the picture

const THUMB := 4
const INDEX := 8
const TIPS: Array[int] = [8, 12, 16, 20, 4]
# The lines of a hand, as pairs of its points.
const BONES: Array[int] = [0, 1, 1, 2, 2, 3, 3, 4, 0, 5, 5, 6, 6, 7, 7, 8, 5, 9, 9, 10, 10, 11,
	11, 12, 9, 13, 13, 14, 14, 15, 15, 16, 13, 17, 17, 18, 18, 19, 19, 20, 0, 17]
const NAMES: Array[String] = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


class Hand:
	var id := 0
	var points := PackedVector2Array()
	var before := PackedVector2Array()  # the points at the look before, or none after a gap
	var gap := 0.0  # seconds between those two looks
	var middle := Vector2.ZERO
	var palm := 1.0  # its length in pixels
	var pinch := Vector2.ZERO  # midway between the thumb's tip and the first finger's
	var pinched := false
	var began := false  # the pinch started at this look
	var opened := -10.0  # when it last stopped pinching
	var wire: Wire  # the string it has an end of
	var end := 0
	var seen := -10.0
	var here := false  # in the newest frame


class Wire:
	var ends: Array[Vector2] = [Vector2.ZERO, Vector2.ZERO]
	var holders: Array[int] = [0, 0]  # the id of the hand holding each end, or 0
	var near: Array[bool] = [false, false]  # an open hand is within reach of the end
	var rect: ColorRect
	var material: ShaderMaterial
	var voice: AudioStreamPlayer
	var base := 110  # the note `voice` is playing, before it is sped up or slowed
	var finger := 0  # the id of the hand it is caught on, or 0
	var tip := 0  # which of that hand's points
	var side := 0.0  # which side of the string that finger came from, +1 or -1
	var bend := 0.0  # pixels the finger has pulled it aside
	var swing := 0.0  # pixels it swings aside while it rings
	var plucked := 0.5  # where along it, 0 to 1
	var phase := 0.0  # swings shown since it was let go
	var pace := 3.0  # swings shown a second
	var dies := 1.0  # seconds for the swing to fall to about a third
	var rest := 0.0  # seconds before it can be caught again
	var passed := 0  # the id of the hand that last sounded it and is still going through
	var lit := 0.0
	var fade := 1.0
	var changed := true

	func length() -> float:
		return ends[0].distance_to(ends[1])


## main.gd's _write, to draw text with: (canvas, text, at, pixels, colour, centred).
var write: Callable
var twangs := 0  # notes sounded since the start, for the log

var _hands := {}  # id -> Hand
var _wires: Array[Wire] = []  # oldest first
var _leaving: Array[Wire] = []  # fading out
var _notes := {}  # Hz -> AudioStreamWAV
var _layer: Control
var _marks: Control


func _ready() -> void:
	clip_contents = true
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	var folder := ProjectSettings.globalize_path("res://sounds/")
	for base in BASES:
		var note := _read_wav(folder.path_join("pluck_%d.wav" % base))
		if note != null:
			_notes[base] = note
	_layer = Control.new()
	add_child(_layer)
	_marks = Control.new()
	_marks.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	_marks.draw.connect(_draw_marks)
	add_child(_marks)


## How many strings there are.
func count() -> int:
	return _wires.size()


## The middles of the hands that hold nothing and are not pinching: the ones that may
## press EXIT, so that carrying a string's end into a corner does not.
func idle_spots() -> Array[Vector2]:
	var spots: Array[Vector2] = []
	for hand: Hand in _hands.values():
		if hand.here and not hand.pinched and hand.wire == null:
			spots.append(hand.middle)
	return spots


## Stops every note and lets go of every end, as the mode is left. The strings stay
## where they are for when it is come back to.
func hush() -> void:
	for hand: Hand in _hands.values():
		_let_go(hand)
	_hands.clear()
	for wire in _wires + _leaving:
		wire.finger = 0
		wire.bend = 0.0
		wire.near = [false, false]
		wire.voice.stop()
		wire.swing = 0.0
		wire.changed = true


## The hands in the newest frame: each {id, box, points}, in this node's pixels.
func feed(seen: Array[Dictionary]) -> void:
	var now := _now()
	for hand: Hand in _hands.values():
		hand.here = false
	for record in seen:
		var hand: Hand = _hands.get(record.id)
		if hand == null:
			hand = Hand.new()
			hand.id = record.id
			_hands[hand.id] = hand
		# A hand that keeps its number was followed all the way, even through a moment
		# out of sight, so a finger that went from one side of a string to the other in
		# that moment still flicked it.
		hand.gap = now - hand.seen
		hand.before = hand.points
		hand.points = record.points
		hand.middle = record.box.get_center()
		hand.seen = now
		hand.here = true
		_read_pinch(hand, now)
	_take_hold()
	_carry()
	_flick(now)
	for wire in _wires:
		if wire.finger != 0:
			_pull(wire)
	_look_near()
	_marks.queue_redraw()


func _process(delta: float) -> void:
	if not visible:
		return
	# The tracker keeps a hand's number through a moment out of sight. Past that, what
	# the hand held stays where it was left.
	var now := _now()
	for id: int in _hands.keys():
		var hand: Hand = _hands[id]
		if now - hand.seen > FORGET_AFTER:
			_let_go(hand)
			for wire in _wires:
				if wire.finger == id:
					_slip(wire)
			_hands.erase(id)
			_marks.queue_redraw()

	for wire in _wires:
		wire.rest = maxf(wire.rest - delta, 0.0)
		if wire.swing != 0.0:
			wire.phase += delta * wire.pace
			wire.swing *= exp(-delta / wire.dies)
			if absf(wire.swing) < 0.4:
				wire.swing = 0.0
			wire.changed = true
		if wire.lit > 0.0:
			wire.lit = maxf(wire.lit - 2.5 * delta, 0.0)
			wire.changed = true
		# A string that is still sounding follows its length: stretch it and the note falls.
		if wire.voice.playing:
			wire.voice.pitch_scale = clampf(_hertz(wire) / wire.base, 0.25, 4.0)
		if wire.changed:
			_place(wire)
	for wire in _leaving.duplicate():
		wire.fade -= 4.0 * delta
		wire.voice.volume_db -= 160.0 * delta
		if wire.fade <= 0.0:
			_leaving.erase(wire)
			wire.rect.queue_free()
			wire.voice.queue_free()
		else:
			_place(wire)


func _now() -> float:
	return Time.get_ticks_msec() / 1000.0


func _hertz(wire: Wire) -> float:
	return clampf(TUNED / maxf(wire.length(), 1.0), LOWEST, HIGHEST)


func _read_pinch(hand: Hand, now: float) -> void:
	var p := hand.points
	# The palm seen flat is as long as from the wrist to the middle finger's knuckle.
	# Turned edge-on that shortens, and its width across the knuckles stands in.
	hand.palm = maxf(maxf(p[0].distance_to(p[9]), 1.4 * p[5].distance_to(p[17])), 8.0)
	var was := hand.pinched
	hand.pinched = p[THUMB].distance_to(p[INDEX]) < hand.palm * (PINCH_ENDS if was else PINCH_BEGINS)
	hand.pinch = (p[THUMB] + p[INDEX]) / 2.0
	hand.began = hand.pinched and not was
	if was and not hand.pinched:
		hand.opened = now
		_let_go(hand)


## How near a string's end a pinch must start to take it: more for a hand close to the
## camera, which is bigger in the picture and no steadier.
func _reach(hand: Hand) -> float:
	return clampf(0.9 * hand.palm, 30.0, 70.0)


## Gives each new pinch the end it started on, and makes a string between two pinches
## that hold nothing.
func _take_hold() -> void:
	var empty: Array[Hand] = []
	for hand: Hand in _hands.values():
		if not hand.here or not hand.pinched or hand.wire != null:
			continue
		if hand.began:
			var nearest: Wire = null
			var end := 0
			var least := _reach(hand)
			for wire in _wires:
				for i in 2:
					var far := wire.ends[i].distance_to(hand.pinch)
					if far < least and not _held(wire, i):
						nearest = wire
						end = i
						least = far
			if nearest != null:
				_hold(hand, nearest, end)
				continue
		empty.append(hand)
	if empty.size() >= 2:
		_stretch(empty[0], empty[1])


## Whether a hand in the picture now has this end. One that has dropped out of sight
## for a moment still has it by name, but the tracker may have found the same hand
## again under a new number, and that one must be able to take the end back.
func _held(wire: Wire, end: int) -> bool:
	var holder: Hand = _hands.get(wire.holders[end])
	return holder != null and holder.here


func _hold(hand: Hand, wire: Wire, end: int) -> void:
	var last: Hand = _hands.get(wire.holders[end])
	if last != null:
		last.wire = null
	hand.wire = wire
	hand.end = end
	wire.holders[end] = hand.id
	# A finger resting on it as the end is taken would otherwise sound it.
	wire.finger = 0
	wire.bend = 0.0
	wire.changed = true


## A new string, between two pinches.
func _stretch(first: Hand, second: Hand) -> void:
	if _wires.size() >= MOST:
		for old in _wires:
			if old.holders == [0, 0]:
				_remove(old)
				break
	var wire := Wire.new()
	wire.ends = [first.pinch, second.pinch]
	wire.material = ShaderMaterial.new()
	wire.material.shader = SHADER
	wire.material.set_shader_parameter(&"pad", PAD)
	wire.rect = ColorRect.new()
	wire.rect.material = wire.material
	wire.rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_layer.add_child(wire.rect)
	wire.voice = AudioStreamPlayer.new()
	add_child(wire.voice)
	_wires.append(wire)
	_hold(first, wire, 0)
	_hold(second, wire, 1)
	_place(wire)


## Moves each held end to the pinch that holds it.
func _carry() -> void:
	var least := Vector2(EDGE, EDGE)
	for hand: Hand in _hands.values():
		if hand.wire == null or not hand.here:
			continue
		var to := hand.pinch.clamp(least, size - least)
		# Not all the way: the points shake a little from look to look, and so would the end.
		hand.wire.ends[hand.end] = hand.wire.ends[hand.end].lerp(to, FOLLOW)
		hand.wire.changed = true


## The hand opens, or has gone: the end it held stays where it is.
func _let_go(hand: Hand) -> void:
	var wire := hand.wire
	if wire == null:
		return
	hand.wire = null
	wire.holders[hand.end] = 0
	wire.changed = true
	if wire.holders != [0, 0]:
		return  # the other hand still has its end
	if wire.length() < SHORTEST:
		_remove(wire)
	elif absf(wire.swing) < 2.0:
		# Sound it softly as it is let go, to hear what it has been tuned to. One that
		# is still ringing has been heard changing all the way.
		_twang(wire, 4.0, 0.5, 0.25)


func _remove(wire: Wire) -> void:
	_wires.erase(wire)
	for hand: Hand in _hands.values():
		if hand.wire == wire:
			hand.wire = null
	wire.holders = [0, 0]
	wire.near = [false, false]
	wire.finger = 0
	wire.bend = 0.0
	_leaving.append(wire)


## Catches a string on any fingertip that has crossed it since the look before.
func _flick(now: float) -> void:
	for hand: Hand in _hands.values():
		# A pinching hand is carrying something, and one that has only just opened is
		# still drawing away from what it let go.
		if not hand.here or hand.pinched or hand.before.is_empty() or now - hand.opened < SETTLE:
			continue
		for wire in _wires:
			if wire.finger != 0 or wire.rest > 0.0:
				continue
			var a := wire.ends[0]
			var b := wire.ends[1]
			var along := b - a
			if wire.passed == hand.id:
				# One note for each time a hand goes through. Its other fingers follow
				# the first across, and would each sound the string again: it can be
				# caught by this hand once the whole hand is on one side of it.
				if not _astride(hand, a, along):
					wire.passed = 0
				continue
			for tip in TIPS:
				var from := hand.before[tip]
				var met: Variant = Geometry2D.segment_intersects_segment(from, hand.points[tip], a, b)
				if met == null:
					continue
				# Not right beside an end: a hand that has just set an end down is still
				# there, and its other fingers are over the string.
				var length := along.length()
				var reached := (met as Vector2 - a).dot(along) / length
				var spare := minf(0.35 * hand.palm, 0.2 * length)
				if reached < spare or reached > length - spare:
					continue
				wire.finger = hand.id
				wire.tip = tip
				wire.side = signf(along.cross(from - a))
				break


## Whether the hand has fingertips on both sides of the line through `a` along `along`.
func _astride(hand: Hand, a: Vector2, along: Vector2) -> bool:
	var one := false
	var other := false
	for tip in TIPS:
		var side := along.cross(hand.points[tip] - a)
		one = one or side > 0.0
		other = other or side < 0.0
	return one and other


## Pulls a caught string aside with the finger it is on, until it slips off and rings.
func _pull(wire: Wire) -> void:
	var hand: Hand = _hands.get(wire.finger)
	if hand == null or hand.pinched:
		_slip(wire)
		return
	if not hand.here:
		return  # out of sight for a moment: the string waits where it was pulled to
	var a := wire.ends[0]
	var along := wire.ends[1] - a
	var length := maxf(along.length(), 1.0)
	along /= length
	var reached := hand.points[wire.tip] - a
	var where := reached.dot(along) / length
	var aside := along.cross(reached)  # pixels from the string's own line, signed
	var depth := -aside * wire.side  # how far past that line the finger has pushed
	var most := clampf(0.14 * length, 14.0, 44.0)  # the string slips off when pulled this far
	wire.changed = true
	if depth <= 0.0:
		# The finger went back the way it came, and the string with it.
		wire.finger = 0
		wire.bend = 0.0
	elif where < 0.02 or where > 0.98:
		wire.passed = hand.id
		_slip(wire)  # it ran off the end of the string
	elif depth >= most:
		wire.passed = hand.id
		var speed := 0.0
		if not hand.before.is_empty() and hand.gap > 0.0:
			speed = hand.before[wire.tip].distance_to(hand.points[wire.tip]) / hand.gap
		_twang(wire, -wire.side * most, where, clampf(0.45 + speed / 900.0, 0.45, 1.0))
	else:
		wire.bend = aside
		wire.plucked = clampf(where, 0.06, 0.94)


## The finger a string was caught on has gone or closed: the string springs back from
## wherever it had been pulled to.
func _slip(wire: Wire) -> void:
	if absf(wire.bend) > 5.0:
		_twang(wire, wire.bend, wire.plucked, clampf(absf(wire.bend) / 44.0, 0.3, 0.8))
	wire.finger = 0
	wire.bend = 0.0
	wire.changed = true


## Lets the string go from `aside` pixels off its line at `where` along it, and sounds it.
func _twang(wire: Wire, aside: float, where: float, strength: float) -> void:
	var hertz := _hertz(wire)
	wire.finger = 0
	wire.bend = 0.0
	wire.swing = aside
	wire.plucked = clampf(where, 0.06, 0.94)
	wire.phase = 0.0
	# The swing is shown far slower than the string really moves, a little quicker for
	# a higher note, and a higher note is over sooner.
	wire.pace = clampf(2.2 * sqrt(hertz / 110.0), 2.2, 7.0)
	wire.dies = clampf(1.5 * sqrt(110.0 / hertz), 0.45, 1.5)
	wire.rest = 0.12
	wire.lit = 1.0
	wire.changed = true
	twangs += 1

	wire.base = BASES[0]
	for base in BASES:
		if absf(log(hertz / base)) < absf(log(hertz / wire.base)):
			wire.base = base
	if _notes.has(wire.base):
		wire.voice.stream = _notes[wire.base]
		wire.voice.pitch_scale = hertz / wire.base
		wire.voice.volume_db = lerpf(-16.0, -3.0, strength)
		wire.voice.play()


## Marks the ends an open hand could take by pinching now.
func _look_near() -> void:
	for wire in _wires:
		for i in 2:
			wire.near[i] = false
			for hand: Hand in _hands.values():
				if hand.here and not hand.pinched and not _held(wire, i) \
						and wire.ends[i].distance_to(hand.pinch) < _reach(hand):
					wire.near[i] = true


## Lays the string's rectangle along it and tells its shader how it stands.
func _place(wire: Wire) -> void:
	var a := wire.ends[0]
	var along := wire.ends[1] - a
	var length := maxf(along.length(), 1.0)
	var pull := wire.bend if wire.finger != 0 else wire.swing
	var half := absf(pull) + PAD
	var area := Vector2(length + 2.0 * PAD, 2.0 * half)
	wire.rect.size = area
	wire.rect.pivot_offset = Vector2(PAD, half)
	wire.rect.position = a - Vector2(PAD, half)
	wire.rect.rotation = along.angle()
	var material := wire.material
	material.set_shader_parameter(&"size", area)
	material.set_shader_parameter(&"span", length)
	material.set_shader_parameter(&"pull", pull)
	material.set_shader_parameter(&"plucked", wire.plucked)
	material.set_shader_parameter(&"phase", wire.phase)
	material.set_shader_parameter(&"ghosts", 0.0 if wire.finger != 0 else minf(absf(wire.swing) / 6.0, 1.0))
	material.set_shader_parameter(&"lit", wire.lit)
	material.set_shader_parameter(&"fade", clampf(wire.fade, 0.0, 1.0))
	material.set_shader_parameter(&"colour", _shade(_hertz(wire)))
	wire.changed = false


func _shade(hertz: float) -> Color:
	var octaves := clampf(log(hertz / 110.0) / log(2.0), 0.0, SHADES.size() - 1.001)
	return SHADES[int(octaves)].lerp(SHADES[int(octaves) + 1], octaves - int(octaves))


## The nearest note's name, such as "A3".
func _note(hertz: float) -> String:
	var key := roundi(69.0 + 12.0 * log(hertz / 440.0) / log(2.0))
	@warning_ignore("integer_division")
	return NAMES[posmod(key, 12)] + str(key / 12 - 1)


func _draw_marks() -> void:
	for wire in _wires:
		var shade := _shade(_hertz(wire))
		for i in 2:
			var at := wire.ends[i].round()
			var held := _held(wire, i)
			var half := 6.0 if held else 4.0
			_square(at, half + 2.0, SHELL)
			_square(at, half, BEZEL if held else BONE)
			if wire.near[i]:
				_ring(at, 13.0, 2.0, BONE)
		if wire.length() < SHORTEST:
			continue  # too short to keep, and to have room for a name
		# The note's name, beside the string's middle on its upper side.
		var along := (wire.ends[1] - wire.ends[0]).normalized()
		var up := Vector2(along.y, -along.x)
		if up.y > 0.0:
			up = -up
		var middle := (wire.ends[0] + wire.ends[1]) / 2.0 + up * 20.0 + Vector2(0.0, 6.0)
		write.call(_marks, _note(_hertz(wire)), middle + Vector2(2.0, 2.0), 2, SHELL, true)
		write.call(_marks, _note(_hertz(wire)), middle, 2, shade, true)

	for hand: Hand in _hands.values():
		if not hand.here:
			continue
		var p := hand.points
		for i in range(0, BONES.size(), 2):
			_marks.draw_line(p[BONES[i]], p[BONES[i + 1]], Color(MIST, 0.75), 2.0)
		for i in p.size():
			_square(p[i].round(), 2.0, BONE)
		if hand.pinched:
			if hand.wire == null:
				_square(hand.pinch.round(), 7.0, SHELL)
				_square(hand.pinch.round(), 5.0, BEZEL)
		else:
			# The two tips that pinch, so that it shows how far apart they are.
			for tip: int in [THUMB, INDEX]:
				_square(p[tip].round(), 5.0, SHELL)
				_square(p[tip].round(), 3.0, BEZEL)


## A filled square, `half` pixels from its middle to each side.
func _square(middle: Vector2, half: float, colour: Color) -> void:
	_marks.draw_rect(Rect2(middle - Vector2(half, half), Vector2(2.0 * half, 2.0 * half)), colour)


## A square's edge, as four filled rectangles.
func _ring(middle: Vector2, half: float, thick: float, colour: Color) -> void:
	var rect := Rect2(middle - Vector2(half, half), Vector2(2.0 * half, 2.0 * half))
	_marks.draw_rect(Rect2(rect.position, Vector2(rect.size.x, thick)), colour)
	_marks.draw_rect(Rect2(rect.position.x, rect.end.y - thick, rect.size.x, thick), colour)
	_marks.draw_rect(Rect2(rect.position.x, rect.position.y + thick, thick, rect.size.y - 2 * thick), colour)
	_marks.draw_rect(Rect2(rect.end.x - thick, rect.position.y + thick, thick, rect.size.y - 2 * thick), colour)


## A WAV file of 16-bit samples on one channel, which is all make_sounds.py writes. The
## files are read straight from the folder, since a project run with `godot --path` has
## no imported copies of them.
func _read_wav(path: String) -> AudioStreamWAV:
	var bytes := FileAccess.get_file_as_bytes(path)
	if bytes.size() < 44 or bytes.slice(0, 4).get_string_from_ascii() != "RIFF":
		return null
	var sound := AudioStreamWAV.new()
	sound.format = AudioStreamWAV.FORMAT_16_BITS
	var at := 12
	while at + 8 <= bytes.size():  # a WAV is a list of named chunks
		var chunk := bytes.slice(at, at + 4).get_string_from_ascii()
		var chunk_bytes := bytes.decode_u32(at + 4)
		if chunk == "fmt ":
			sound.stereo = bytes.decode_u16(at + 10) == 2
			sound.mix_rate = bytes.decode_u32(at + 12)
		elif chunk == "data":
			sound.data = bytes.slice(at + 8, at + 8 + chunk_bytes)
			return sound
		at += 8 + chunk_bytes + chunk_bytes % 2
	return null
