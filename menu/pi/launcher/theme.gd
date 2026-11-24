extends RefCounted
## The console's colours, and the Theme screen that changes them.
##
## A theme is five colours: the background, the band across the middle of the screen,
## the accent (the band's edges, the frame round a choice, warnings, OK on a phone),
## the tint (a tick, "Connected", and a little of it in the quieter words and in the
## background's pattern), and the text. resolve() makes from those the ten that the
## menu, Get Games and the phones' pages draw with, by the names the pages give them.
##
## The menu keeps the theme in theme.json beside guide-seen: which one, the player's
## own five, and the ten, which Get Games and the phones' pages read. A theme whose
## words would be hard to read (problem()) is never drawn with or kept, so no choice
## can leave a console too hard to read to put right.
##
## On the screen (launcher.gd draws it), up and down choose the theme or one of its
## colours, and left and right change it. OK on a colour opens a grid of them all. The
## menu takes each change at once, and a small copy of the games list beside the rows
## shows it there too. A change that is hard to read shows only in that copy.

const Guide := preload("res://guide.gd")

## The five colours a theme is made of, in the screen's order, and what it calls them.
const ROLES := ["field", "shell", "bezel", "panel", "bone"]
const ROLE_NAMES := {"field": "Background", "shell": "Band", "bezel": "Accent", "panel": "Tint", "bone": "Text"}
const CUSTOM := "custom"
const DEFAULT := "arcade-wedge"
## The least contrast (WCAG's ratio, from 1 to 21) each pair needs: the text on the band
## and on the background; the band's colour on the accent, as a notice and a step's
## number are written; the accent on the background, as a choice is framed.
const READABLE := 3.0
const ACCENT_READABLE := 2.5
const ACCENT_SEEN := 1.8

## The themes the console comes with: the printed case's first, as the menu always
## was, then one for each of the other cases in case/, so the menu can match the box it
## is in, then five more. A theme may give any of the ten itself; the first gives them
## all, so it is exactly the colours the menu had before it had themes.
const PRESETS := [
	{
		"id": "arcade-wedge", "name": "Arcade Wedge",
		"about": "The printed case: charcoal, coral and turquoise.",
		"field": Color("0e5e62"), "shell": Color("222326"), "bezel": Color("f2796b"),
		"panel": Color("34bdb5"), "bone": Color("f5efe2"),
		"field-dark": Color("0a4b50"), "field-light": Color("18807f"), "mist": Color("a9d9d3"),
		"bone-down": Color("a9d9d3"), "bezel-down": Color("c85e52"),
	},
	{
		"id": "16-bit-mini", "name": "16-Bit Mini",
		"about": "Cream and lavender, with purple words.",
		"field": Color("a88bd4"), "shell": Color("f0e8d2"), "bezel": Color("5b3a8c"),
		"panel": Color("8a6cc0"), "bone": Color("2a1840"),
	},
	{
		"id": "midnight-grimoire", "name": "Midnight Grimoire",
		"about": "Navy covers, cream pages, gold stars and pale blue moons.",
		"field": Color("1c2463"), "shell": Color("0d1130"), "bezel": Color("c99a32"),
		"panel": Color("a9cde0"), "bone": Color("efdfb4"),
	},
	{
		"id": "fossil-rib-cage", "name": "Fossil Rib Cage",
		"about": "Old bone over a plum body, with an orange button.",
		"field": Color("4a2347"), "shell": Color("1e0f1d"), "bezel": Color("e2852e"),
		"panel": Color("c48bbd"), "bone": Color("e9dfc3"),
	},
	{
		"id": "cat-nap", "name": "Cat Nap",
		"about": "A white cat asleep on a purple cushion, under a gold star.",
		"field": Color("6b2db5"), "shell": Color("2a1245"), "bezel": Color("d9a521"),
		"panel": Color("c9a6f5"), "bone": Color("f3f1ec"),
	},
	{
		"id": "moonbell-cottage", "name": "Moonbell Cottage",
		"about": "White walls, a purple roof and a blue door.",
		"field": Color("d8c8f0"), "shell": Color("f3f1ec"), "bezel": Color("7a2fc9"),
		"panel": Color("1479dc"), "bone": Color("1b1b1e"),
	},
	{
		"id": "penguin-mug", "name": "Penguin Mug",
		"about": "A black mug with a white face, a gold beak and a blue handle.",
		"field": Color("0b2a66"), "shell": Color("141416"), "bezel": Color("f0a830"),
		"panel": Color("6fa8ff"), "bone": Color("f3f1ec"),
	},
	{
		"id": "high-contrast", "name": "High Contrast",
		"about": "White and yellow on black, to read from across the room.",
		"field": Color("000000"), "shell": Color("000000"), "bezel": Color("ffd400"),
		"panel": Color("4dff88"), "bone": Color("ffffff"),
		"field-dark": Color("000000"), "field-light": Color("000000"), "mist": Color("e6e6e6"),
		"bone-down": Color("bdbdbd"),
	},
	{
		"id": "night-light", "name": "Night Light",
		"about": "Dim and warm, for a dark room.",
		"field": Color("1c120c"), "shell": Color("0e0906"), "bezel": Color("a4542a"),
		"panel": Color("7a5a32"), "bone": Color("c9a77c"),
	},
	{
		"id": "neon-night", "name": "Neon Night",
		"about": "Hot pink and electric blue on deep violet.",
		"field": Color("2a0d4a"), "shell": Color("12061f"), "bezel": Color("ff4fa3"),
		"panel": Color("3fe0ff"), "bone": Color("fff0fa"),
	},
	{
		"id": "sherbet", "name": "Sherbet",
		"about": "Raspberry and mint on peach and vanilla.",
		"field": Color("ffd9c9"), "shell": Color("fff4e3"), "bezel": Color("e0446a"),
		"panel": Color("1f9e8c"), "bone": Color("3b1d40"),
	},
	{
		"id": "forest", "name": "Forest",
		"about": "Pine green, amber and new leaves.",
		"field": Color("1f3a2a"), "shell": Color("101d16"), "bezel": Color("e8b04a"),
		"panel": Color("8fd18a"), "bone": Color("eef3e2"),
	},
]

## The grid a colour is picked from: twelve hues across, then greys, light at the top
## and dark at the bottom, in even steps of lightness as an eye sees it (Oklab's). Each
## row of hues is [lightness, saturation]: the darkest and lightest less bright.
const HUES := 12
const COLUMNS := HUES + 1
const SHADES := [[0.93, 0.5], [0.83, 0.7], [0.71, 0.85], [0.58, 0.9], [0.45, 0.8], [0.32, 0.7], [0.18, 0.6]]
const GREYS := [1.0, 0.86, 0.72, 0.56, 0.4, 0.22, 0.0]
const FIRST_HUE := 25.0 / 360.0  # red

static var _swatches: Array[Color] = []

var row := 0  ## 0 the theme, then each of ROLES
var id := DEFAULT  ## the theme on show: a preset's id, or CUSTOM
var custom := {}  ## the player's own five, as they are being changed
var picking := false  ## the grid is open, for the colour on `row`
var at := Vector2i.ZERO  ## the grid's square chosen while picking
var changed := false  ## the colours to draw with changed: launcher.gd takes applied()
var _kept_id := DEFAULT  ## the last theme on show that reads well
var _kept_custom := {}  ## and the player's own five, as they last read well
var _before := Color()  ## the colour before the grid opened, for Back


## `saved` is read()'s answer.
func _init(saved: Dictionary) -> void:
	id = saved.id
	custom = saved.custom.duplicate()
	_kept_id = id
	_kept_custom = custom.duplicate()


## The theme on show: its five, and any of the ten it gives itself.
func picks() -> Dictionary:
	return custom if id == CUSTOM else preset(id)


## The ten of the theme on show, for the copy of the games list.
func shown() -> Dictionary:
	return resolve(picks())


## The ten to draw with: the theme on show, or the last one that read well.
func applied() -> Dictionary:
	return resolve(_kept_custom if _kept_id == CUSTOM else preset(_kept_id))


## Why the theme on show is too hard to read, in words, or "".
func trouble() -> String:
	return problem(shown())


func title() -> String:
	return "Custom" if id == CUSTOM else String(preset(id).name)


## What the screen says under its band: the theme, or why it is not used.
func about() -> String:
	var why := trouble()
	if not why.is_empty():
		return "Too hard to read, so not used: %s." % why
	return "Your own colours." if id == CUSTOM else String(preset(id).about)


## The colour on a row (1 to 5) of the theme on show.
func colour(on_row: int) -> Color:
	return picks()[ROLES[on_row - 1]]


func phone_words() -> Array:
	var why := trouble()
	if picking:
		var role: String = ROLE_NAMES[ROLES[row - 1]]
		return ["%s colour" % role, "Not used: %s." % why if not why.is_empty()
			else "The arrows choose. OK uses it, Back puts the old one back."]
	var line := "Theme: %s" % title() if row == 0 \
		else "%s: #%s" % [ROLE_NAMES[ROLES[row - 1]], colour(row).to_html(false).to_upper()]
	return ["Theme", line + (". Too hard to read, so not used." if not why.is_empty() else "")]


## A press on the screen. True when it closes, with its theme kept.
func press(what: String) -> bool:
	if picking:
		match what:
			"left":
				at.x = wrapi(at.x - 1, 0, COLUMNS)
			"right":
				at.x = wrapi(at.x + 1, 0, COLUMNS)
			"up":
				at.y = wrapi(at.y - 1, 0, SHADES.size())
			"down":
				at.y = wrapi(at.y + 1, 0, SHADES.size())
			"accept":
				picking = false
			"back", "menu":
				picking = false
				_set_colour(_before)
		if what in ["left", "right", "up", "down"]:
			_set_colour(swatch(at))
		return false
	match what:
		"up":
			row = wrapi(row - 1, 0, ROLES.size() + 1)
		"down":
			row = wrapi(row + 1, 0, ROLES.size() + 1)
		"left", "right":
			var by := -1 if what == "left" else 1
			if row == 0:
				var all := ids()
				id = all[wrapi(all.find(id) + by, 0, all.size())]
				_shown_changed()
			else:  # the next colour in the grid's row, beside the one nearest this
				var square := nearest(colour(row))
				square.x = wrapi(square.x + by, 0, COLUMNS)
				_set_colour(swatch(square))
		"accept":
			if row == 0:
				save()
				return true
			picking = true
			_before = colour(row)
			at = nearest(_before)
		"back", "menu":
			save()
			return true
	return false


## The colour on `row` changed. A preset on show becomes the player's own first: there
## is one Custom, and changing a preset's colour starts it again from that preset.
func _set_colour(chosen: Color) -> void:
	if id != CUSTOM:
		custom = {}
		for role: String in ROLES:
			custom[role] = preset(id)[role]
		id = CUSTOM
	custom[ROLES[row - 1]] = chosen
	_shown_changed()


func _shown_changed() -> void:
	if not trouble().is_empty():
		return
	_kept_id = id
	if id == CUSTOM:
		_kept_custom = custom.duplicate()
	changed = true


## Keeps the theme in theme.json: the last one that read well.
func save() -> void:
	picking = false
	var mine := {}
	for role: String in ROLES:
		mine[role] = "#" + (_kept_custom[role] as Color).to_html(false)
	var data := {"theme": _kept_id, "custom": mine, "colours": hex(applied())}
	var path := file()
	DirAccess.make_dir_recursive_absolute(path.get_base_dir())
	var out := FileAccess.open(path + ".part", FileAccess.WRITE)
	if out == null:
		return
	out.store_string(JSON.stringify(data, " ") + "\n")
	out.close()
	DirAccess.rename_absolute(path + ".part", path)
	print("[menu] theme: %s" % _kept_id)


# ------------------------------------------------------------------ the colours alone

## The presets' ids, then CUSTOM: the order left and right go through.
static func ids() -> Array[String]:
	var all: Array[String] = []
	for each: Dictionary in PRESETS:
		all.append(each.id)
	all.append(CUSTOM)
	return all


static func preset(wanted: String) -> Dictionary:
	for each: Dictionary in PRESETS:
		if each.id == wanted:
			return each
	return {}


## The ten a theme draws with, from its five, by the names the phones' pages give them:
## the five, the accent pressed (a phone's OK held down), the background a little darker
## and a little towards the tint (the two ends of the background's pattern), and the
## text towards the tint (quieter words, and a phone's key held down). Any of the ten
## the theme gives itself it keeps.
static func resolve(given: Dictionary) -> Dictionary:
	var field: Color = given.field
	var text: Color = given.bone
	var tint: Color = given.panel
	var colours := {
		"shell": given.shell, "bezel": given.bezel, "panel": tint, "field": field, "bone": text,
		"bezel-down": (given.bezel as Color).darkened(0.18),
		"field-dark": _readable_toward(field, Color.BLACK, 0.2, text),
		"field-light": _readable_toward(field, tint, 0.35, text),
		"mist": text.lerp(tint, 0.4),
	}
	colours["bone-down"] = colours.mist
	for key: String in colours:
		if given.has(key):
			colours[key] = given[key]
	return colours


## `from` moved up to `most` of the way to `to`, but not so far the text stops reading
## on it: the pattern behind the games' titles never takes the words away.
static func _readable_toward(from: Color, to: Color, most: float, text: Color) -> Color:
	var amount := most
	while amount > 0.0 and contrast(text, from.lerp(to, amount)) < READABLE:
		amount -= 0.05
	return from.lerp(to, maxf(amount, 0.0))


## What makes these colours too hard to read, in words, or "" when they read well.
static func problem(colours: Dictionary) -> String:
	if contrast(colours.bone, colours.shell) < READABLE:
		return "the text is too close to the band"
	if contrast(colours.bone, colours.field) < READABLE:
		return "the text is too close to the background"
	if contrast(colours.bezel, colours.shell) < ACCENT_READABLE:
		return "the accent is too close to the band"
	if contrast(colours.bezel, colours.field) < ACCENT_SEEN:
		return "the accent is lost on the background"
	return ""


## WCAG's contrast ratio of two colours: 1 for the same, 21 for black and white.
static func contrast(a: Color, b: Color) -> float:
	var la := a.srgb_to_linear().get_luminance()
	var lb := b.srgb_to_linear().get_luminance()
	return (maxf(la, lb) + 0.05) / (minf(la, lb) + 0.05)


## The colours as "#rrggbb", for theme.json and the phones.
static func hex(colours: Dictionary) -> Dictionary:
	var out := {}
	for key: String in colours:
		out[key] = "#" + (colours[key] as Color).to_html(false)
	return out


## The grid's colour at a square: x the hue (HUES is the greys), y the lightness.
static func swatch(square: Vector2i) -> Color:
	if _swatches.is_empty():
		for y in SHADES.size():
			for x in COLUMNS:
				var made := Color.from_ok_hsl(0.0, 0.0, GREYS[y]) if x == HUES else \
					Color.from_ok_hsl(fposmod(FIRST_HUE + x / float(HUES), 1.0), SHADES[y][1], SHADES[y][0])
				_swatches.append(Color.html(made.to_html(false)))  # whole bytes, as the file keeps them
	return _swatches[square.y * COLUMNS + square.x]


## The grid's square whose colour is nearest this one, as an eye sees it: by Oklab's
## lightness, hue and saturation, not by red, green and blue.
static func nearest(wanted: Color) -> Vector2i:
	var best := Vector2i.ZERO
	var gap := INF
	var place := _seen(wanted)
	for y in SHADES.size():
		for x in COLUMNS:
			var away := _seen(swatch(Vector2i(x, y))).distance_squared_to(place)
			if away < gap:
				gap = away
				best = Vector2i(x, y)
	return best


static func _seen(colour: Color) -> Vector3:
	var angle := colour.ok_hsl_h * TAU
	var chroma := colour.ok_hsl_s * 0.5
	return Vector3(colour.ok_hsl_l, chroma * cos(angle), chroma * sin(angle))


static func file() -> String:
	return Guide.seen_file().get_base_dir().path_join("theme.json")


## The theme kept in theme.json: {"id": a preset's id or CUSTOM, "custom": the player's
## own five}. The case's theme where there is none, or it is broken or hard to read.
## CONSOLE_THEME=ID is over the file, for pictures and tests.
static func read() -> Dictionary:
	var path := file()
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(path)) if FileAccess.file_exists(path) else null
	var saved: Dictionary = data if data is Dictionary else {}
	var own := {}
	var mine: Variant = saved.get("custom")
	if mine is Dictionary:
		for role: String in ROLES:
			var value: Variant = mine.get(role)
			if value is String and Color.html_is_valid(value):
				own[role] = Color.html(value)
	var good := own.size() == ROLES.size() and problem(resolve(own)).is_empty()
	if not good:
		own = {}
		for role: String in ROLES:
			own[role] = preset(DEFAULT)[role]
	var wanted: Variant = OS.get_environment("CONSOLE_THEME") if OS.has_environment("CONSOLE_THEME") \
		else saved.get("theme")
	var chosen := DEFAULT
	if wanted is String and (not preset(wanted).is_empty() or (wanted == CUSTOM and good)):
		chosen = wanted
	return {"id": chosen, "custom": own}


## The ten to draw with, from the theme kept.
static func kept() -> Dictionary:
	var saved := read()
	return resolve(saved.custom if saved.id == CUSTOM else preset(saved.id))
