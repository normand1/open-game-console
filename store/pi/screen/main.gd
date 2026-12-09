extends Control

const QrCode := preload("res://qr_code.gd")
## The TV screen of Get Games, the console's store.
##
## It opens on the places games come from (itch.io, PortMaster, Motion Tracking:
## ../backend/hub.py).
## Inside one: a sidebar of its sections, the chosen section's games, and the chosen
## game. The source and the section are the ones last chosen on a phone or with the
## keys here: the store keeps them (POST /api/source and /api/section), so a phone
## opening PortMaster, or moving to Purchased, moves the TV too. A section with choices
## of its own (the letters of the Internet Archive's A to Z) has left and right go
## through them, and a list too long to come whole brings more at its foot.
##
## Started from the menu's Store page button on an installed game, the store opens on
## that game (the state's "show"): its source and section as above, and the game
## chosen in the list, with its details beside it (_choose_shown()).
##
## It shows what the store's web server says (GET /api/state and /api/shelf on this
## machine, twice a second) and sends back the few presses a keyboard or gamepad can
## make: open a source, choose a section, choose a game, install it or stop, play an
## installed one, update it or remove it, go back. Play closes the store, and the
## console starts the game in its place: this screen says so until it closes. Nothing about itch.io, PortMaster or installing is written here;
## ../backend is the store. Signing in needs a browser, so it is done on a phone, whose
## address this screen shows.
##
## Drawn like the menu: a 640 x 360 grid of 3-pixel squares, in the console's theme,
## with rectangles, textures and text only.

const U := 3.0

# The colours, as the menu's Theme screen chose them (_load_theme()); these are the
# printed case's, its first theme, for a console with none chosen.
var SHELL := Color("222326")
var BEZEL := Color("f2796b")
var FIELD := Color("0e5e62")
var FIELD_DARK := Color("0a4b50")
var FIELD_LIGHT := Color("18807f")
var BONE := Color("f5efe2")
var MIST := Color("a9d9d3")

# Font sizes that put one font pixel on exactly one grid square, as in the menu.
const BIG := 123  # Jersey 25
const SMALL := 56  # Jersey 10
const LINE := 20.0

const TITLE_BASELINE := 44.0
const BAND_TOP := 60.0
const BAND_HEIGHT := 210.0
const SIDE_LEFT := 16.0
const SIDE_WIDTH := 118.0
const SIDE_ROW := 24.0
const SIDE_ROWS := 8
const LIST_LEFT := 154.0
const LIST_WIDTH := 194.0
const ROW := 48.0
const ROWS := 4
const COVER := 38.0
const MARK := 8.0  # a badge's mark, in grid squares
const DETAIL_LEFT := 366.0
const DETAIL_WIDTH := 250.0
const FOOT_LEFT := 258.0
const CODE_TOP := 282.0
const CODE_MODULE := 2.0  # grid squares to a module of the QR code
const FOOT_BASELINE := 342.0

const POLL := 0.5
const MORE := 100  # games more to ask for at the foot of a long list
const ASK_FOR := 4.0
const SAY_FOR := 6.0

var _port := 8080
var _big: FontFile
var _small: FontFile
var _state := {}
var _rev := -1
var _hub_rev := -1  # the store's own: which source the TV shows, and the TV's code
var _source := ""  # the source shown: "" for the choice of sources
var _sources: Array = []  # {id, title, about, installed, busy, off}, from the state
var _source_at := 0  # the source chosen in the choice
var _asked_source := ""  # the source the state in flight was asked for
var _switched_at := -10.0  # when these keys last opened a source: the store's word may lag
var _sections: Array = []  # {id, title}, from the state
var _section := "certified"  # the one shown
var _filter := "all"  # all, free or paid certified games, as last chosen on a phone; or
# one of a section's own choices (the letter of the Internet Archive's A to Z), which
# left and right go through here
var _depth := 0  # how many games of a long list to ask for: 0 for its first lot
var _asked_depth := 0  # how many the list in flight, or the one shown, was asked for
var _more := false  # the list shown has more games than were sent
var _total := 0  # how many it has in all, where the store says (0 where it does not)
var _turned_at := -10.0  # when left or right last chose here: the store's word may lag
var _told_section := ""  # the section and choice the store was last told of
var _told_filter := ""
var _rows: Array = []  # the shown section's games, from /api/shelf
var _shelf_rev := -1
var _shelf_of := ""
var _shelf_filter := ""
var _selected := 0
var _top := 0
var _show_n := 0  # which "show" of the store's was taken up last
var _show_key := ""  # the game it named, until the list that holds it has come: then it is chosen
var _show_section := ""
var _misses := 0
var _pad := false  # the last press came from a gamepad: the hints name its buttons
var _asking := ""  # the game "remove?" was asked of
var _ask_until := 0.0
var _said := ""  # what the store answered a press it refused
var _said_until := 0.0
var _covers := {}  # cover key -> ImageTexture
var _cover_queue: Array[String] = []
var _cover_now := ""
var _code: ImageTexture
var _coded := ""
var _pairing := ""  # the secret in the code: a phone that scans it is trusted
var _pairing_http: HTTPRequest
var _state_http: HTTPRequest
var _shelf_http: HTTPRequest
var _post_http: HTTPRequest
var _section_http: HTTPRequest
var _cover_http: HTTPRequest
var _poll: Timer
var _tick: Timer


func _ready() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--port="):
			_port = int(arg.trim_prefix("--port="))
	_big = _load_font("res://fonts/Jersey25-Regular.ttf")
	_small = _load_font("res://fonts/Jersey10-Regular.ttf")
	_load_theme()
	RenderingServer.set_default_clear_color(FIELD)

	_state_http = _http(_on_state)
	_shelf_http = _http(_on_shelf)
	_post_http = _http(_on_posted)
	_section_http = _http(func(_r: int, _c: int, _h: PackedStringArray, _b: PackedByteArray) -> void: _tell_section())
	_cover_http = _http(_on_cover)
	_pairing_http = _http(_on_pairing)
	_poll = Timer.new()
	_poll.one_shot = true
	_poll.timeout.connect(_ask_state)
	add_child(_poll)
	# Low-processor mode draws only when asked: this asks while something on screen moves.
	_tick = Timer.new()
	_tick.wait_time = 0.125
	_tick.timeout.connect(_on_tick)
	add_child(_tick)
	_tick.start()
	_ask_state()


func _http(done: Callable) -> HTTPRequest:
	var http := HTTPRequest.new()
	http.timeout = 5.0
	http.request_completed.connect(done)
	add_child(http)
	return http


## The console's colours: the ten the menu's Theme screen keeps in theme.json beside
## its other settings (menu/pi/launcher/theme.gd), by the phone pages' names. The
## case's where there is none.
func _load_theme() -> void:
	var folder := OS.get_environment("CONSOLE_STATE_DIR")
	if folder.is_empty():
		folder = OS.get_environment("HOME").path_join(".config/console")
	var path := folder.path_join("theme.json")
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(path)) if FileAccess.file_exists(path) else null
	if not data is Dictionary or not data.get("colours") is Dictionary:
		return
	var colours: Dictionary = data.colours
	var read := func(name: String, otherwise: Color) -> Color:
		var value: Variant = colours.get(name)
		return Color.html(value) if value is String and Color.html_is_valid(value) else otherwise
	SHELL = read.call("shell", SHELL)
	BEZEL = read.call("bezel", BEZEL)
	FIELD = read.call("field", FIELD)
	FIELD_DARK = read.call("field-dark", FIELD_DARK)
	FIELD_LIGHT = read.call("field-light", FIELD_LIGHT)
	BONE = read.call("bone", BONE)
	MIST = read.call("mist", MIST)


func _load_font(path: String) -> FontFile:
	var font := FontFile.new()
	font.load_dynamic_font(path)
	font.antialiasing = TextServer.FONT_ANTIALIASING_NONE
	font.hinting = TextServer.HINTING_NONE
	font.subpixel_positioning = TextServer.SUBPIXEL_POSITIONING_DISABLED
	return font


func _url(path: String) -> String:
	return "http://127.0.0.1:%d%s" % [_port, path]


func _now() -> float:
	return Time.get_ticks_msec() / 1000.0


# ----------------------------------------------------------------- the store's word

func _ask_state() -> void:
	if _state_http.get_http_client_status() == HTTPClient.STATUS_DISCONNECTED:
		_asked_source = _source
		_state_http.request(_url("/api/state?source=" + _source.uri_encode()))


func _on_state(result: int, code: int, _headers: PackedStringArray, body: PackedByteArray) -> void:
	_poll.start(POLL)
	var data: Variant = null
	if result == HTTPRequest.RESULT_SUCCESS and code == 200:
		data = JSON.parse_string(body.get_string_from_utf8())
	if not data is Dictionary:
		_misses += 1
		if _misses > 16:  # the store has gone: so does its screen
			get_tree().quit()
		return
	_misses = 0
	var sources: Variant = data.get("sources")
	_sources = sources if sources is Array else []
	if _asked_source != _source:  # asked for the source shown before: ask again
		_poll.start(0.05)
		return
	var shown := str(data.get("source", ""))
	if shown != _source and _now() - _switched_at > 1.5:  # opened on a phone: follow it
		_switch(shown)
		_poll.start(0.05)
		return
	if int(data.get("rev", -1)) == _rev and int(data.get("hubRev", -1)) == _hub_rev and not _state.is_empty():
		return
	_state = data
	_rev = int(data.get("rev", -1))
	_hub_rev = int(data.get("hubRev", -1))
	if _source.is_empty():
		_source_at = clampi(_source_at, 0, maxi(_sources.size() - 1, 0))
		if _pairing_http.get_http_client_status() == HTTPClient.STATUS_DISCONNECTED:
			_pairing_http.request(_url("/api/pairing"))
		queue_redraw()
		return
	var sections: Variant = data.get("sections")
	_sections = sections if sections is Array else []
	if _now() - _turned_at > 1.0:
		var section := str(data.get("section", "certified"))
		var filter := str(data.get("filter", "all"))
		if section != _section or filter != _filter:
			_depth = 0  # chosen on a phone: its first lot of games
		_section = section
		_filter = filter
		_told_section = section  # the store's own word: it needs no telling
		_told_filter = filter
	else:
		# Left or right was pressed a moment ago, and this may be the store's word from
		# before it heard: keep what was chosen here, and read its next word afresh.
		_rev = -1
	# The game the menu opened the store on: chosen once its section's games are here.
	var show: Variant = data.get("show")
	if show is Dictionary and int(show.get("n", 0)) != _show_n and str(show.get("source", "")) == _source:
		_show_n = int(show.get("n", 0))
		_show_key = str(show.get("key", ""))
		_show_section = str(show.get("section", ""))
		_choose_shown()
	if int(data.get("rev", -1)) != _shelf_rev or _section != _shelf_of or _filter != _shelf_filter:
		_ask_shelf()
	# The code's secret changes each time a phone pairs, and the store's rev with it.
	if _pairing_http.get_http_client_status() == HTTPClient.STATUS_DISCONNECTED:
		_pairing_http.request(_url("/api/pairing"))
	queue_redraw()


func _on_pairing(result: int, code: int, _headers: PackedStringArray, body: PackedByteArray) -> void:
	if result != HTTPRequest.RESULT_SUCCESS or code != 200:
		return
	var data: Variant = JSON.parse_string(body.get_string_from_utf8())
	if data is Dictionary and str(data.get("pair", "")) != _pairing:
		_pairing = str(data.get("pair", ""))
		queue_redraw()


## Shows another source ("" for the choice), from nothing: its state comes next.
func _switch(to: String) -> void:
	for at in _sources.size():
		if str(_sources[at].get("id", "")) == (to if not to.is_empty() else _source):
			_source_at = at
	_source = to
	_state = {}
	_rev = -1
	_sections = []
	_rows = []
	_shelf_rev = -1
	_shelf_of = ""
	_shelf_filter = ""
	_depth = 0
	_more = false
	_total = 0
	_told_section = ""
	_told_filter = ""
	_selected = 0
	_top = 0
	_asking = ""
	queue_redraw()


## Opens a source, or the choice again (""), here and on the store.
func _open_source(to: String) -> void:
	_show_key = ""  # gone elsewhere by hand
	_switch(to)
	_switched_at = _now()
	_post("/api/source", {"source": to}, true)


func _ask_shelf() -> void:
	if _source.is_empty():
		return
	if _shelf_http.get_http_client_status() == HTTPClient.STATUS_DISCONNECTED:
		# A long list comes a lot at a time: "s:200" asks for the first 200 of its S.
		var choice := _filter + (":%d" % _depth if _depth > 0 else "")
		_asked_depth = _depth
		_shelf_http.request(_url("/api/shelf?source=%s&section=%s&filter=%s" % [
			_source.uri_encode(), _section.uri_encode(), choice.uri_encode()]))


func _on_shelf(result: int, code: int, _headers: PackedStringArray, body: PackedByteArray) -> void:
	var data: Variant = null
	if result == HTTPRequest.RESULT_SUCCESS and code == 200:
		data = JSON.parse_string(body.get_string_from_utf8())
	if not data is Dictionary:
		return
	var of := str(data.get("section", ""))
	# A section whose games are narrowed (certified's, or one with choices of its own)
	# says which of them these are.
	var narrowed := of == "certified" or not _choices_of(of).is_empty()
	var sent := str(data.get("filter", "all")) if narrowed else _filter
	if of != _shelf_of or (narrowed and of != "certified" and sent != _shelf_filter):
		_selected = 0  # another section, or another letter: from its top
		_top = 0
	_shelf_of = of
	_shelf_filter = sent
	_shelf_rev = int(data.get("rev", -1))
	_more = bool(data.get("more", false))
	_total = int(data.get("total", 0))
	var rows: Variant = data.get("rows")
	_rows = rows if rows is Array else []
	_choose_shown()
	_selected = clampi(_selected, 0, maxi(_rows.size() - 1, 0))
	_top = clampi(_top, maxi(_selected - ROWS + 1, 0), _selected)
	_want_covers()
	# Come to a section with choices of its own having named none of them (the store
	# then sends the one chosen last): that one is the choice here too.
	if _section == of and narrowed and of != "certified" and _choice_index(_choices_of(of)) < 0:
		_filter = sent
	# Moved on while this was asked, or to the foot of the list and wanting more.
	if _section != of or (narrowed and _filter != _shelf_filter) or _depth != _asked_depth:
		_ask_shelf()
	queue_redraw()


## Chooses the game the menu opened the store on (the state's "show"), once the list
## shown is the section that holds it: its details are then beside it. Once only: the
## keys move on from there as from any game.
func _choose_shown() -> void:
	if _show_key.is_empty() or _shelf_of != _show_section:
		return
	for at in _rows.size():
		if str(_rows[at].get("key", "")) == _show_key:
			_selected = at
			_top = clampi(at - 1, 0, maxi(_rows.size() - ROWS, 0))  # a game above it, where there is one
			_show_key = ""
			_asking = ""
			queue_redraw()
			return


## The pictures of the games in view and just beyond, a section of hundreds is not
## fetched all at once.
func _want_covers() -> void:
	for index in range(maxi(_top - 2, 0), mini(_top + ROWS + 2, _rows.size())):
		var key := str(_rows[index].get("cover", ""))
		if not key.is_empty() and not _covers.has(key) and not key in _cover_queue and key != _cover_now:
			_cover_queue.append(key)
	_next_cover()


func _next_cover() -> void:
	if _cover_now.is_empty() and not _cover_queue.is_empty():
		_cover_now = _cover_queue.pop_front()
		if _cover_http.request(_url("/covers/" + _cover_now.uri_encode())) != OK:
			_cover_now = ""


func _on_cover(result: int, code: int, _headers: PackedStringArray, body: PackedByteArray) -> void:
	var key := _cover_now
	_cover_now = ""
	if result == HTTPRequest.RESULT_SUCCESS and code == 200:
		var image := Image.new()
		var loaded := ERR_FILE_UNRECOGNIZED
		if body.size() > 4 and body[0] == 0x89 and body[1] == 0x50:
			loaded = image.load_png_from_buffer(body)
		elif body.size() > 4 and body[0] == 0xFF and body[1] == 0xD8:
			loaded = image.load_jpg_from_buffer(body)
		if loaded == OK and not image.is_empty():
			image.convert(Image.FORMAT_RGBA8)
			var side := mini(image.get_width(), image.get_height())
			image = image.get_region(Rect2i(
				(image.get_width() - side) / 2, (image.get_height() - side) / 2, side, side))
			image.resize(int(COVER * U), int(COVER * U), Image.INTERPOLATE_LANCZOS)
			_covers[key] = ImageTexture.create_from_image(image)
			queue_redraw()
	_next_cover()


## A press, to the store. Every press inside a source names it.
func _post(path: String, body: Dictionary, as_is := false) -> void:
	if _post_http.get_http_client_status() != HTTPClient.STATUS_DISCONNECTED:
		_post_http.cancel_request()
	if not as_is and not _source.is_empty():
		body["source"] = _source
	_post_http.request(_url(path), ["Content-Type: application/json"], HTTPClient.METHOD_POST,
		JSON.stringify(body))


func _on_posted(result: int, code: int, _headers: PackedStringArray, body: PackedByteArray) -> void:
	if result == HTTPRequest.RESULT_SUCCESS and code != 200:
		var data: Variant = JSON.parse_string(body.get_string_from_utf8())
		_say(str(data.get("error", "")) if data is Dictionary else "The store did not take that.")
	_poll.stop()
	_ask_state()


func _say(words: String) -> void:
	_said = words
	_said_until = _now() + SAY_FOR
	queue_redraw()


func _on_tick() -> void:
	var now := _now()
	var moving := false
	if not _said.is_empty():
		if now > _said_until:
			_said = ""
		moving = true
	if not _asking.is_empty():
		if now > _ask_until:
			_asking = ""
		moving = true
	for row: Dictionary in _rows:
		if row.get("state") in ["queued", "working"]:
			moving = true
	if moving or _state.is_empty():
		queue_redraw()


# ---------------------------------------------------------------------------- input

func _input(event: InputEvent) -> void:
	if event is InputEventJoypadButton and event.pressed:
		_pad = true
	elif event is InputEventKey and event.pressed:
		_pad = false
	if _source.is_empty():
		_choice_input(event)
		return
	if event.is_action_pressed("ui_down", true):
		_move(1)
	elif event.is_action_pressed("ui_up", true):
		_move(-1)
	elif event.is_action_pressed("ui_left", true):
		_turn(-1)
	elif event.is_action_pressed("ui_right", true):
		_turn(1)
	elif event.is_action_pressed("ui_accept"):
		_accept()
	elif event.is_action_pressed("ui_cancel"):
		_open_source("")  # back to the choice of sources
	elif _is_remove(event):
		var row := _chosen()
		if str(row.get("state", "")) == "installed":
			_ask_remove(str(row.get("id", "")))
	elif _is_update(event):
		var row := _chosen()
		if str(row.get("state", "")) == "installed" and row.get("update", false):
			if _state.get("signsIn", false) and _state.get("account") == null:
				_say("Sign in on a phone first: scan the code on the left.")
			else:
				_post("/api/update", {"id": str(row.get("id", ""))})
	else:
		return
	queue_redraw()


## The choice of sources: up and down choose one, Enter opens it, Esc is the menu.
func _choice_input(event: InputEvent) -> void:
	if event.is_action_pressed("ui_down", true):
		_source_at = clampi(_source_at + 1, 0, maxi(_sources.size() - 1, 0))
	elif event.is_action_pressed("ui_up", true):
		_source_at = clampi(_source_at - 1, 0, maxi(_sources.size() - 1, 0))
	elif event.is_action_pressed("ui_accept"):
		if _source_at < _sources.size() and not _sources[_source_at].get("off", false):
			_open_source(str(_sources[_source_at].get("id", "")))
	elif event.is_action_pressed("ui_cancel"):
		if _state.is_empty():
			get_tree().quit()
		else:
			_post("/api/leave", {}, true)
	else:
		return
	queue_redraw()


## Delete or Backspace, or X on a gamepad: removing an installed game, which Enter plays.
func _is_remove(event: InputEvent) -> bool:
	if event is InputEventKey:
		return event.pressed and not event.echo and event.keycode in [KEY_DELETE, KEY_BACKSPACE]
	if event is InputEventJoypadButton:
		return event.pressed and event.button_index == JOY_BUTTON_X
	return false


## U, or Y on a gamepad: updating an installed game that has an update ready.
func _is_update(event: InputEvent) -> bool:
	if event is InputEventKey:
		return event.pressed and not event.echo and event.keycode == KEY_U
	if event is InputEventJoypadButton:
		return event.pressed and event.button_index == JOY_BUTTON_Y
	return false


func _chosen() -> Dictionary:
	return _rows[_selected] if _selected < _rows.size() else {}


func _move(by: int) -> void:
	_show_key = ""  # chosen by hand now
	if _rows.is_empty():
		return
	_selected = clampi(_selected + by, 0, _rows.size() - 1)
	_top = clampi(_top, _selected - ROWS + 1, _selected)
	_asking = ""
	_want_covers()
	# At the foot of a long list that came in part: ask for the next hundred as well.
	if by > 0 and _more and _selected >= _rows.size() - 1 and _depth <= _rows.size():
		_depth = _rows.size() + MORE
		_ask_shelf()


## Left and right: the section before or after, here and on the store (phones do the
## same, and the TV follows them). In a section with choices of its own (the letters of
## the Internet Archive's A to Z) they go through its choices first, and on to the
## section beside it from the first or the last.
func _turn(by: int) -> void:
	var choices := _choices_of(_section)
	var choice := _choice_index(choices)
	var at := _section_index()
	# With none of them shown yet (its games have not come), right is its first.
	var next := choice + by if choice >= 0 else (0 if by > 0 else -1)
	if next >= 0 and next < choices.size():
		_filter = str(choices[next].get("id", ""))
	else:
		var to := clampi(at + by, 0, _sections.size() - 1)
		if _sections.is_empty() or to == at:
			return
		_section = str(_sections[to].get("id", "certified"))
		if not choices.is_empty():
			_filter = "all"  # a letter is no choice of the section beside it
	_show_key = ""
	_asking = ""
	_depth = 0
	_turned_at = _now()
	_tell_section()
	_ask_shelf()


## Tells the store the section and choice shown here, unless it has been told. One
## telling at a time: this is called again as each ends, so the last press is told
## however fast the key repeats.
func _tell_section() -> void:
	if _source.is_empty() or (_section == _told_section and _filter == _told_filter):
		return
	if _section_http.get_http_client_status() != HTTPClient.STATUS_DISCONNECTED:
		return
	_told_section = _section
	_told_filter = _filter
	var body := {"source": _source, "section": _section}
	if _choice_index(_choices_of(_section)) >= 0:
		body["filter"] = _filter
	_section_http.request(_url("/api/section"), ["Content-Type: application/json"], HTTPClient.METHOD_POST,
		JSON.stringify(body))


func _section_index() -> int:
	for at in _sections.size():
		if str(_sections[at].get("id", "")) == _section:
			return at
	return 0


## A section's own choices, as the store's state gives them ({id, title, count}): the
## letters of the Internet Archive's A to Z. None for most sections.
func _choices_of(section: String) -> Array:
	for one: Variant in _sections:
		if one is Dictionary and str(one.get("id", "")) == section:
			var choices: Variant = one.get("choices")
			return choices if choices is Array else []
	return []


## Where the choice shown is among a section's choices; -1 when it is none of them.
func _choice_index(choices: Array) -> int:
	for at in choices.size():
		if choices[at] is Dictionary and str(choices[at].get("id", "")) == _filter:
			return at
	return -1


func _accept() -> void:
	var row := _chosen()
	if row.is_empty():
		return
	var id := str(row.get("id", ""))
	match str(row.get("state", "")):
		"get":
			if _state.get("signsIn", false) and _state.get("account") == null:
				_say("Sign in on a phone first: scan the code on the left.")
			elif id.is_empty():
				_post("/api/install", {"itch": int(row.get("itch", 0))})
			else:
				_post("/api/install", {"id": id})
		"queued", "working":
			if _stoppable(row):
				_post("/api/cancel", {"id": id})
		"installed":
			_post("/api/play", {"id": id})
		"blocked":
			_say(str(row.get("error", "")))
		"buy", "no":
			pass  # why is on the screen already


## Removing is asked twice: the first press asks, and a second within ASK_FOR removes.
func _ask_remove(id: String) -> void:
	if _asking == id and _now() < _ask_until:
		_asking = ""
		_post("/api/remove", {"id": id})
	else:
		_asking = id
		_ask_until = _now() + ASK_FOR


func _stoppable(row: Dictionary) -> bool:
	return not str(row.get("step", "")) in ["Removing", "Stopping", "Adding it to the menu"]


## What OK would do to the chosen game, for the hint: "" when nothing.
func _verb(row: Dictionary) -> String:
	match str(row.get("state", "")):
		"get":
			return "Install"
		"queued", "working":
			return "Stop" if _stoppable(row) else ""
		"installed":
			return "Play"
	return ""


## The few words under a game's title in the list.
func _status(row: Dictionary) -> String:
	match str(row.get("state", "")):
		"get":
			return "Not installed"
		"installed":
			return "Update ready" if row.get("update", false) else "Installed"
		"queued":
			return "Waiting"
		"working":
			var step := str(row.get("step", "Working"))
			var progress: Variant = row.get("progress")
			# An install with steps of its own says which it is on, and how far the whole is:
			# the row's bar is the whole too, and the game's details have the step's words.
			var stages: Variant = row.get("stages")
			if stages is Dictionary:
				return "Step %d of %d, %d%%" % [int(stages.get("stage", 0)), int(stages.get("stages", 0)),
					roundi(float(stages.get("overall", 0.0)) * 100.0)]
			if progress is float or progress is int:
				return "%s %d%%" % [step, roundi(float(progress) * 100.0)]
			return step
		"blocked":
			return "Not available"
		"buy":
			return "Not bought"
		"no":
			return "Can't run here"
	return ""


# -------------------------------------------------------------------------- drawing

func _draw() -> void:
	_box(0, 0, 640, 360, FIELD)
	var title_end := 24.0 + _text(_big, BIG, _source_title() if not _source.is_empty() else "Get Games", 24,
		TITLE_BASELINE, BONE)
	if _state.is_empty():
		_text(_small, SMALL, "Opening the store", 320, 190, MIST, 0)
		return
	# Play was pressed: the store is closing, and the console starts the game next.
	var starting := str(_state.get("starting", ""))
	if not starting.is_empty():
		_box(0, BAND_TOP, 640, BAND_HEIGHT, SHELL)
		_box(0, BAND_TOP, 640, 2, BEZEL)
		_box(0, BAND_TOP + BAND_HEIGHT - 2, 640, 2, BEZEL)
		_text(_small, SMALL, "Starting", 320, BAND_TOP + 80, MIST, 0)
		_text(_big, BIG, _ellipsis(_big, BIG, starting, 592.0), 320, BAND_TOP + 128, BONE, 0)
		return
	if _source.is_empty():
		_draw_choice()
		return

	# Who is signed in, top right; or, at a source that signs nobody in, what it says of itself.
	var account: Variant = _state.get("account")
	if not _state.get("signsIn", false):
		var y := 26.0
		for line in _wrap(str(_state.get("credit", "")), 230.0, 2):
			_text(_small, SMALL, line, 616, y, MIST, 1)
			y += LINE
	elif account is Dictionary:
		var name := _ellipsis(_small, SMALL, str(account.get("name", "")), 200.0)
		_text(_small, SMALL, name, 616, 26, BONE, 1)
		_text(_small, SMALL, "signed in to " + _source_title() + (", offline" if _state.get("offline", false) else ""),
			616, 46, MIST, 1)
	else:
		_text(_small, SMALL, "Not signed in", 616, 26, BONE, 1)
		_text(_small, SMALL, "sign in on a phone", 616, 46, MIST, 1)

	# The room left on the card.
	var free: Variant = _state.get("free")
	if free is float or free is int:
		# Clear of a long title (Motion Tracking's runs past where this begins).
		_text(_small, SMALL, _amount(float(free)) + " free", maxf(FOOT_LEFT, title_end + 10.0), 46, MIST)

	# The band, as in the menu: the shell's charcoal between two coral lines.
	_box(0, BAND_TOP, 640, BAND_HEIGHT, SHELL)
	_box(0, BAND_TOP, 640, 2, BEZEL)
	_box(0, BAND_TOP + BAND_HEIGHT - 2, 640, 2, BEZEL)

	_draw_sections()
	if _rows.is_empty():
		var empty := "No games here."
		if _state.get("signsIn", false) and _state.get("account") == null:
			# Nothing is offered until somebody has signed in, which a phone does.
			_text(_small, SMALL, "Sign in on a phone to see the games.", (LIST_LEFT + 616.0) / 2.0, BAND_TOP + 92, BONE, 0)
			empty = "Scan the code on the left."
		elif _section == "certified":
			empty = "No %s games in the list yet." % _filter if _filter in ["free", "paid"] else "No games in the list yet."
		elif not _choices_of(_section).is_empty():
			# A section with choices of its own that count no games is waiting for its list.
			var counted := false
			for one: Variant in _choices_of(_section):
				counted = counted or (one is Dictionary and int(one.get("count", 0)) > 0)
			empty = "No games under this one." if counted else "The list has not come yet."
		_text(_small, SMALL, empty, (LIST_LEFT + 616.0) / 2.0, BAND_TOP + 110, MIST, 0)
	else:
		_draw_list()
		_draw_detail(_chosen())
	_draw_foot()


func _source_title() -> String:
	for one: Dictionary in _sources:
		if str(one.get("id", "")) == _source:
			return str(one.get("title", ""))
	return "Get Games"


## The choice of sources: one a row, its name and what it is, the chosen one lit.
func _draw_choice() -> void:
	var free: Variant = _state.get("free")
	if free is float or free is int:
		_text(_small, SMALL, _amount(float(free)) + " free", 616, 26, MIST, 1)
	_box(0, BAND_TOP, 640, BAND_HEIGHT, SHELL)
	_box(0, BAND_TOP, 640, 2, BEZEL)
	_box(0, BAND_TOP + BAND_HEIGHT - 2, 640, 2, BEZEL)
	_text(_small, SMALL, "Get games from", 40, BAND_TOP + 22, MIST)
	var row_height := 60.0
	var first := clampi(_source_at - 1, 0, maxi(_sources.size() - 3, 0))
	for row in mini(3, _sources.size() - first):
		var index := first + row
		var one: Dictionary = _sources[index]
		var y := BAND_TOP + 30.0 + row * row_height
		var chosen := index == _source_at
		if chosen:
			_box(32, y, 576, row_height - 6.0, FIELD)
			_box(32, y, 3, row_height - 6.0, BEZEL)
		_text(_big, BIG, str(one.get("title", "")), 44, y + 30, BONE if chosen else MIST)
		var about := str(one.get("about", ""))
		var note := "Installing now" if one.get("busy", false) else (
			"%d installed" % int(one.get("installed", 0)) if int(one.get("installed", 0)) > 0 else "")
		if one.get("off", false):  # off on this console: a phone turns it on, from its page
			note = "Being turned on" if one.get("busy", false) else "Off. A phone turns it on"
			if not str(one.get("closed", "")).is_empty():  # and on a console set for children, nothing does
				note = "Closed for children"
			# How far that has got, as its script says: the stage and the thing in hand in
			# place of what the source is, and a line along the row for the whole.
			var progress: Variant = one.get("progress")
			if one.get("busy", false) and progress is Dictionary:
				note = "Step %d of %d" % [int(progress.get("stage", 0)), int(progress.get("stages", 0))]
				var part: Variant = progress.get("part")
				if part is float or part is int:
					note += ", %d%%" % roundi(float(part) * 100.0)
				about = str(progress.get("words", ""))
				if not str(progress.get("detail", "")).is_empty():
					about += ": " + str(progress.get("detail", ""))
				_box(44, y + row_height - 9.0, 540.0, 2, SHELL if chosen else FIELD)
				_box(44, y + row_height - 9.0, 540.0 * clampf(float(progress.get("overall", 0.0)), 0.0, 1.0), 2, BONE)
		_text(_small, SMALL, _fit(_small, SMALL, about, 540.0), 44, y + 47, BONE if chosen else MIST)
		if not note.is_empty():
			_text(_small, SMALL, note, 596, y + 22, MIST, 1)
	_draw_foot()


## The sidebar: one section a line, the chosen one lit.
func _draw_sections() -> void:
	_box(SIDE_LEFT + SIDE_WIDTH + 8.0, BAND_TOP + 10.0, 1, BAND_HEIGHT - 20.0, FIELD)
	var at := _section_index()
	var first := clampi(at - SIDE_ROWS + 1, 0, maxi(_sections.size() - SIDE_ROWS, 0))
	for row in mini(SIDE_ROWS, _sections.size() - first):
		var index := first + row
		var y := BAND_TOP + 10.0 + row * SIDE_ROW
		var chosen := index == at
		if chosen:
			_box(SIDE_LEFT - 8.0, y, SIDE_WIDTH + 8.0, SIDE_ROW - 2.0, FIELD)
			_box(SIDE_LEFT - 8.0, y, 3, SIDE_ROW - 2.0, BEZEL)
		var words := str(_sections[index].get("title", ""))
		if str(_sections[index].get("id", "")) == "certified" and _filter in ["free", "paid"]:
			words += ": " + _filter.capitalize()  # narrowed on a phone
		elif chosen:
			# Its own choice, where it has some: "A to Z: S".
			var choices := _choices_of(_section)
			var choice := _choice_index(choices)
			if choice >= 0:
				words += ": " + str(choices[choice].get("title", ""))
				# Under it, where the list shown is in a long one: "37 of 960".
				if _total > 0 and _shelf_of == _section and row + 1 < SIDE_ROWS and index == _sections.size() - 1:
					_text(_small, SMALL, "%d of %d" % [mini(_selected + 1, _total), _total], SIDE_LEFT,
						y + SIDE_ROW + 16.0, MIST)
		var title := _fit(_small, SMALL, words, SIDE_WIDTH - 4.0)
		_text(_small, SMALL, title, SIDE_LEFT, y + 16.0, BONE if chosen else MIST)


func _draw_list() -> void:
	var first_row := BAND_TOP + 10.0
	for row in mini(ROWS, _rows.size() - _top):
		var index := _top + row
		var game: Dictionary = _rows[index]
		var y := first_row + row * ROW
		var chosen := index == _selected
		if chosen:
			_box(LIST_LEFT - 8, y, LIST_WIDTH + 8, ROW - 2, FIELD)
			_box(LIST_LEFT - 8, y, 3, ROW - 2, BONE)
		var cover: Variant = _covers.get(str(game.get("cover", "")))
		if cover is ImageTexture:
			draw_texture_rect(cover, Rect2(LIST_LEFT * U, (y + 4) * U, COVER * U, COVER * U), false)
		else:
			_box(LIST_LEFT, y + 4, COVER, COVER, FIELD_LIGHT)
			_text(_big, BIG, str(game.get("title", "?")).left(1), LIST_LEFT + COVER / 2.0, y + 32, FIELD, 0)
		var left := LIST_LEFT + COVER + 8.0
		var room := LIST_WIDTH - COVER - 12.0
		_text(_small, SMALL, _fit(_small, SMALL, str(game.get("title", "")), room), left, y + 19, BONE)
		# Its badge's mark, then how it stands.
		var badge: Variant = game.get("badge")
		var words_left := left
		if badge is Dictionary:
			_mark(left, y + 26.0, str(badge.get("level", "")))
			words_left += MARK + 5.0
		var wrong := str(game.get("error", ""))
		var state := str(game.get("state", ""))
		if not wrong.is_empty() and state != "blocked":
			_text(_small, SMALL, "Did not work", words_left, y + 38, BEZEL)
		else:
			_text(_small, SMALL, _fit(_small, SMALL, _status(game), room - (words_left - left)), words_left,
				y + 38, MIST)
		if state in ["queued", "working"]:
			# A thin bar along the row's foot: how far, or a block going to and fro.
			_box(left, y + ROW - 6, room, 2, FIELD_DARK if chosen else FIELD)
			var progress: Variant = game.get("progress")
			if progress is float or progress is int:
				_box(left, y + ROW - 6, room * clampf(float(progress), 0.0, 1.0), 2, BONE)
			else:
				var swing := absf(fmod(_now() * 0.6, 2.0) - 1.0)
				_box(left + (room - 40.0) * swing, y + ROW - 6, 40, 2, BONE)
	# More games above or below: a small arrow at the list's edge.
	var middle := LIST_LEFT + LIST_WIDTH / 2.0
	if _top > 0:
		for k in 3:
			_box(middle - k, BAND_TOP + 4.0 + k, 2 * k + 1, 1, MIST)
	if _top + ROWS < _rows.size() or _more:
		for k in 3:
			_box(middle - k, BAND_TOP + BAND_HEIGHT - 5.0 - k, 2 * k + 1, 1, MIST)


func _draw_detail(game: Dictionary) -> void:
	if game.is_empty():
		return
	var y := BAND_TOP + 30.0
	var title := _wrap_with(_big, BIG, str(game.get("title", "")), DETAIL_WIDTH, 2)
	for line in title:
		_text(_big, BIG, line, DETAIL_LEFT, y, BONE)
		y += 30.0 if title.size() > 1 else 22.0
	var author := str(game.get("author", ""))
	if not author.is_empty():
		_text(_small, SMALL, "by " + _fit(_small, SMALL, author, DETAIL_WIDTH - 20.0), DETAIL_LEFT, y, MIST)
		y += LINE
	# The badge: its mark and its word or two.
	var badge: Variant = game.get("badge")
	if badge is Dictionary:
		var level := str(badge.get("level", ""))
		_mark(DETAIL_LEFT, y - 8.0, level)
		_text(_small, SMALL, str(badge.get("label", "")), DETAIL_LEFT + MARK + 5.0, y, _mark_colour(level))
		var version := _version_words(game)
		if not version.is_empty():
			_text(_small, SMALL, version, DETAIL_LEFT + DETAIL_WIDTH, y, MIST, 1)
		y += LINE
	y += 4.0
	var stages: Variant = game.get("stages")
	if stages is Dictionary and str(game.get("state", "")) == "working":
		_draw_stages(stages, y)
		return
	var bottom := BAND_TOP + BAND_HEIGHT - 8.0
	# What went wrong, or why it cannot be installed, in the bezel's coral.
	var wrong := str(game.get("error", ""))
	if wrong.is_empty():
		wrong = str(game.get("why", ""))
	var lines := 2 if title.size() > 1 else 3
	for line in _wrap(str(game.get("description", "")), DETAIL_WIDTH, lines):
		if y > bottom:
			return
		_text(_small, SMALL, line, DETAIL_LEFT, y, BONE)
		y += LINE
	y += 4.0
	var note := wrong if not wrong.is_empty() else str(game.get("controls", ""))
	for line in _wrap(note, DETAIL_WIDTH, 2):
		if y > bottom:
			return
		_text(_small, SMALL, line, DETAIL_LEFT, y, BEZEL if not wrong.is_empty() else MIST)
		y += LINE


## A game's version, for a game from a list of them (Motion Tracking), beside its badge:
## the one to update to where a list names a higher one, else the one installed, else
## the list's. "" for a game with none.
func _version_words(game: Dictionary) -> String:
	var listed := str(game.get("version", ""))
	var have := str(game.get("installed", ""))
	if bool(game.get("update", false)) and not listed.is_empty():
		return "update to " + listed
	if str(game.get("state", "")) == "installed" and not have.is_empty():
		return "version " + have
	return "" if listed.is_empty() else "version " + listed


## An install with steps of its own, in place of what the game is (a row's "stages": a
## Motion Tracking game that fetches the hand tracker first, as a source being turned on
## says how far it is): the step, the thing in hand, and a bar for each of the step and
## the whole.
func _draw_stages(stages: Dictionary, y: float) -> void:
	_text(_small, SMALL, "Step %d of %d" % [int(stages.get("stage", 0)), int(stages.get("stages", 0))],
		DETAIL_LEFT, y, MIST)
	y += LINE
	for line in _wrap(str(stages.get("words", "")), DETAIL_WIDTH, 2):
		_text(_small, SMALL, line, DETAIL_LEFT, y, BONE)
		y += LINE
	for line in _wrap(str(stages.get("detail", "")), DETAIL_WIDTH, 2):
		_text(_small, SMALL, line, DETAIL_LEFT, y, MIST)
		y += LINE
	y += 6.0
	const NAMED := 62.0  # room for a bar's name, and for its percentage at the other end
	const COUNT := 30.0
	for bar in [["This step", stages.get("part")], ["Overall", stages.get("overall")]]:
		var left := DETAIL_LEFT + NAMED
		var room := DETAIL_WIDTH - NAMED - COUNT
		_text(_small, SMALL, str(bar[0]), DETAIL_LEFT, y + 5.0, MIST)
		_box(left, y - 2.0, room, 4, FIELD)
		var part: Variant = bar[1]
		if part is float or part is int:
			_box(left, y - 2.0, room * clampf(float(part), 0.0, 1.0), 4, BONE)
			_text(_small, SMALL, "%d%%" % roundi(float(part) * 100.0), DETAIL_LEFT + DETAIL_WIDTH, y + 5.0, MIST, 1)
		else:  # a step that does not say how far it is: a block going to and fro
			var swing := absf(fmod(_now() * 0.6, 2.0) - 1.0)
			_box(left + (room - 40.0) * swing, y - 2.0, 40, 4, BONE)
		y += LINE + 4.0


func _mark_colour(level: String) -> Color:
	match level:
		"unknown":
			return MIST
		"untested":
			return BEZEL
	return BONE


## A badge's mark, MARK squares a side, its top left at x, y: a filled square with a
## tick (certified), a square with a tick (should run), a square with a question mark
## (unknown), a dashed square with a bar (not tested). The phone's are the same.
func _mark(x: float, y: float, level: String) -> void:
	var colour := _mark_colour(level)
	var tick := [[1, 3], [2, 4], [3, 5], [4, 4], [5, 3], [6, 2]]
	match level:
		"certified":
			_box(x, y, MARK, MARK, colour)
			for at: Array in tick:
				_box(x + at[0], y + at[1], 1, 2, FIELD_DARK)
		"likely":
			_outline(x, y, colour)
			for at: Array in tick:
				_box(x + at[0], y + at[1], 1, 1, colour)
		"untested":
			for along in [0.0, 3.0, 6.0]:  # each side in three dashes
				_box(x + along, y, 2, 1, colour)
				_box(x + along, y + MARK - 1, 2, 1, colour)
				_box(x, y + along, 1, 2, colour)
				_box(x + MARK - 1, y + along, 1, 2, colour)
			_box(x + 2, y + 3.5, 4, 1, colour)
		_:
			_outline(x, y, colour)
			for at: Array in [[3, 1], [4, 1], [2, 2], [5, 2], [5, 3], [4, 4], [4, 6]]:
				_box(x + at[0], y + at[1], 1, 1, colour)


func _outline(x: float, y: float, colour: Color) -> void:
	_box(x, y, MARK, 1, colour)
	_box(x, y + MARK - 1, MARK, 1, colour)
	_box(x, y, 1, MARK, colour)
	_box(x + MARK - 1, y, 1, MARK, colour)


func _draw_foot() -> void:
	# The phones' address, as a code and as words.
	var address := str(_state.get("address", ""))
	var left := 24.0
	if not address.is_empty():
		# The page's address, and the secret that trusts the phone that scans it.
		var target := "http://" + address + ("/?pair=" + _pairing if not _pairing.is_empty() else "")
		if _coded != target:
			_coded = target
			var picture := QrCode.image(target, int(CODE_MODULE * U), 2)
			_code = ImageTexture.create_from_image(picture) if picture != null else null
		if _code != null:
			var side := _code.get_width() / U
			draw_texture_rect(_code, Rect2(left * U, CODE_TOP * U, side * U, side * U), false)
			left += side + 10.0
		_text(_small, SMALL, "On a phone:", left, CODE_TOP + 16, MIST)
		_text(_small, SMALL, address, left, CODE_TOP + 36, BONE)
	else:
		_text(_small, SMALL, "Plug in a network cable to use a phone.", left, CODE_TOP + 16, MIST)

	# What the store has to say, above the hints.
	var words := _said
	if words.is_empty():
		words = str(_state.get("notice", ""))
	if words.is_empty() and not _state.get("ready", true):
		words = "The store's installer is not running."
	if not words.is_empty():
		var y := CODE_TOP + 16.0
		for line in _wrap(words, 640.0 - FOOT_LEFT - 24.0, 2):
			_text(_small, SMALL, line, FOOT_LEFT, y, BEZEL)
			y += LINE

	var x := FOOT_LEFT
	if _source.is_empty():  # the choice of sources
		if _sources.size() > 1:
			x = _hint(x, ["up", "down"], "Choose")
		if _source_at < _sources.size() and not _sources[_source_at].get("off", false):
			x = _hint(x, ["A" if _pad else "Enter"], "Open")
		_hint(x, ["B" if _pad else "Esc"], "Menu")
		return
	var hints: Array = []  # [caps, label], left to right
	var caps: Array = []
	if _sections.size() > 1:
		caps += ["left", "right"]
	if _rows.size() > 1:
		caps += ["up", "down"]
	if not caps.is_empty():
		hints.append([caps, "Choose"])
	var row := _chosen()
	if not row.is_empty():
		var verb := _verb(row)
		if not verb.is_empty():
			hints.append([["A" if _pad else "Enter"], verb])
		# Enter plays, so updating and removing have keys of their own.
		if str(row.get("state", "")) == "installed":
			if row.get("update", false):
				hints.append([["Y" if _pad else "U"], "Update"])
			var asked := _asking == str(row.get("id", ""))
			hints.append([["X" if _pad else "Del"], "Again to remove" if asked else "Remove"])
	hints.append([["B" if _pad else "Esc"], "Back"])
	# When they would run off the screen, the arrows are left out, then Back: the least
	# needed. (An update ready, and Remove asked: "Again to remove".)
	for spare in ["Choose", "Back"]:
		var width := 0.0
		for hint: Array in hints:
			width += _hint_width(hint[0], hint[1])
		if width <= 640.0 - 16.0 - x:
			break
		hints = hints.filter(func(hint: Array) -> bool: return hint[1] != spare)
	for hint: Array in hints:
		x = _hint(x, hint[0], hint[1])


# ----------------------------------------------------- drawing helpers (grid squares in)

## A size as the store words it: megabytes below a gigabyte, gigabytes to one place above.
func _amount(size: float) -> String:
	if size < 999.5e6:
		return "%d MB" % maxi(1, roundi(size / 1e6))
	return ("%.1f" % (size / 1e9)).trim_suffix(".0") + " GB"


func _box(x: float, y: float, w: float, h: float, colour: Color) -> void:
	draw_rect(Rect2(x * U, y * U, w * U, h * U), colour)


func _width(font: Font, size: int, text: String) -> float:
	return font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, size).x / U


## Draws text with its baseline at `baseline`. `align` is -1 to start at x, 0 to centre
## on x, 1 to end at x. Returns the text's width.
func _text(font: Font, size: int, text: String, x: float, baseline: float, colour: Color,
		align := -1) -> float:
	var width := _width(font, size, text)
	if align == 0:
		x -= width / 2.0
	elif align == 1:
		x -= width
	draw_string(font, Vector2(roundf(x) * U, baseline * U), text, HORIZONTAL_ALIGNMENT_LEFT, -1, size, colour)
	return width


func _ellipsis(font: Font, size: int, text: String, width: float) -> String:
	if _width(font, size, text) <= width:
		return text
	var cut := text
	while cut.length() > 1 and _width(font, size, cut + "…") > width:
		cut = cut.left(cut.length() - 1).strip_edges(false, true)
	return cut + "…"


func _fit(font: Font, size: int, text: String, width: float) -> String:
	return _ellipsis(font, size, text, width)


func _wrap(text: String, width: float, max_lines: int) -> Array[String]:
	return _wrap_with(_small, SMALL, text, width, max_lines)


func _wrap_with(font: Font, size: int, text: String, width: float, max_lines: int) -> Array[String]:
	var lines: Array[String] = []
	var line := ""
	for word in text.split(" ", false):
		var longer := word if line.is_empty() else line + " " + word
		if line.is_empty() or _width(font, size, longer) <= width:
			line = longer
		else:
			lines.append(line)
			line = word
	if not line.is_empty():
		lines.append(line)
	if lines.size() > max_lines:
		lines.resize(max_lines)
		lines[max_lines - 1] = _ellipsis(font, size, lines[max_lines - 1] + " …", width)
	for at in lines.size():  # a single word longer than the line
		lines[at] = _ellipsis(font, size, lines[at], width)
	return lines


## A key or button label, or an arrow ("up", "down", "left", "right"), on a keycap.
## Returns the x just past it.
func _cap(x: float, what: String) -> float:
	var top := FOOT_BASELINE - 13.0
	if not what in ["up", "down", "left", "right"]:
		var width := _width(_small, SMALL, what) + 6.0
		_box(x, top, width, 16.0, BONE)
		_text(_small, SMALL, what, x + 3.0, FOOT_BASELINE, SHELL)
		return x + width
	_box(x, top, 12.0, 16.0, BONE)
	var middle := Vector2(x + 6.0, top + 8.0)
	for k in 4:  # a triangle built from four bars, widest at the back
		var length := 2.0 * k + 1.0
		match what:
			"up":
				_box(middle.x - k - 1.0, middle.y - 3.0 + k, length, 1.0, SHELL)
			"down":
				_box(middle.x - k - 1.0, middle.y + 1.0 - k, length, 1.0, SHELL)
			"left":
				_box(middle.x - 3.0 + k, middle.y - k - 1.0, 1.0, length, SHELL)
			"right":
				_box(middle.x + 1.0 - k, middle.y - k - 1.0, 1.0, length, SHELL)
	return x + 12.0


## How far _hint() moves along for these caps and label.
func _hint_width(caps: Array, label: String) -> float:
	var width := 0.0
	for cap: String in caps:
		width += (12.0 if cap in ["up", "down", "left", "right"] else _width(_small, SMALL, cap) + 6.0) + 2.0
	return width + 3.0 + _width(_small, SMALL, label) + 14.0


func _hint(x: float, caps: Array, label: String) -> float:
	for cap: String in caps:
		x = _cap(x, cap) + 2.0
	return x + 3.0 + _text(_small, SMALL, label, x + 3.0, FOOT_BASELINE, BONE) + 14.0
