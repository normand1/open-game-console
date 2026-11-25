extends RefCounted
## Phones as the menu's remote.
##
## The menu serves a small page (remote/index.html) on port 8080, the port every game
## on the console uses for its own phone controller. A phone that opens the page gets
## arrows, OK, Back and Menu, and three keys for the games list: Fav, Apps and Find. Each
## press arrives here, and launcher.gd treats it as it treats a key. The page carries no
## rules: it shows the words it is sent.
##
## While the menu needs something typed (a Wi-Fi password), the page also shows a box
## for it (ask), and the first phone to answer answers for all. A search of the games
## list is typed in that box too, and each letter is sent as it is typed (typed).
##
## The menu quits before a game starts, so the port is free for the game. The phones
## are told a game is starting. Their page then waits for the game's own page to
## answer at the same address, and opens it.

## A phone pressed "left", "right", "up", "down", "accept", "back" or "menu", or one of
## the games list's own: "fav", "apps" or "search".
signal pressed(what: String, pad: int)
## A phone let go of a button it pressed.
signal released(what: String)
## A phone came or went, or where phones find the console changed.
signal changed
## A phone answered what ask() asked: the text typed, or that it cancelled.
signal answered(text: String, cancelled: bool)
## What is in the box now, from a phone asked with `live`: sent with each change.
signal typed(text: String, pad: int)

const PadServer := preload("res://pad_server.gd")

const PORT := 8080
const BUTTONS := ["left", "right", "up", "down", "accept", "back", "menu", "fav", "apps", "search"]
const LONGEST_ANSWER := 63  # a Wi-Fi password's longest
## Network interfaces that are not a home network: loopback, tunnels, containers.
const SKIP := [
	"lo", "pdp_ip", "utun", "ipsec", "awdl", "llw", "anpi", "gif", "stf",
	"docker", "br-", "veth", "bridge", "tun", "tap", "wg", "tailscale",
]
## Seconds between looks at the network, and between tries at the port.
const LOOK_EVERY := 2.0
## The page's icon is the console's, this many times its size, on a square of the shell.
const ICON_SIDE := 180
const ICON_GROW := 4

## The console's name, for the page to show.
var console_name := ""
## The console's own Wi-Fi while it is up, {ssid, password, address, device}: the
## setup hotspot, raised by launcher.gd when the console has no network. The guide
## shows the code that joins it, then the address on it.
var hotspot := {}
## Whether a phone has joined it.
var hotspot_client := false

var _server := PadServer.new()
var _phones := {}  # pad -> true, once its page has said hello
var _address := ""
var _head := ""
var _line := ""
var _looked := LOOK_EVERY  # so the first poll looks
var _ask := {}  # what the phones are asked to type, while they are
var _region := ""  # the country a phone's language setting names, such as "US"
var _zone := ""  # the first phone's time zone, such as "America/Chicago"
var _tokens := {}  # pad -> the token its page keeps, from its hello
var _trusted := {}  # token -> true: phones that have typed a code from the TV
var _ask_pad := -1  # the one phone being asked, or -1 for all
var _page := ""  # remote/index.html, as it is in the case's colours
var _theme := {}  # the console's colours, by the page's names: set_theme()
## The secret in the TV's code for phones (the guide's, and pair_address()): a phone
## that opens the page from it has scanned the TV, so it is trusted from then on, as one
## that typed a code from the TV is. A new one each time a phone pairs, and each start,
## so a picture of the TV pairs no one else. Phones are never sent it.
var pairing := ""


func _init() -> void:
	# Not "/pad", where a game's controller page talks to its game: one of those left
	# open on a phone keeps asking for it after the game has closed.
	_server.socket_path = "/remote"
	_server.received.connect(_on_message)
	_server.closed.connect(_on_closed)
	_load_trusted()
	_new_pairing()
	_page = FileAccess.get_file_as_string("res://remote/index.html")
	_server.serve("/", "text/html; charset=utf-8", _page.to_utf8_buffer())
	_server.serve("/jersey10.ttf", "font/ttf", FileAccess.get_file_as_bytes("res://fonts/Jersey10-Regular.ttf"), true)
	_server.serve("/jersey25.ttf", "font/ttf", FileAccess.get_file_as_bytes("res://fonts/Jersey25-Regular.ttf"), true)
	var icon := Image.load_from_file(ProjectSettings.globalize_path("res://art/icon.png"))
	if icon != null and not icon.is_empty():
		icon.convert(Image.FORMAT_RGBA8)
		icon.resize(icon.get_width() * ICON_GROW, icon.get_height() * ICON_GROW, Image.INTERPOLATE_NEAREST)
		var square := Image.create(ICON_SIDE, ICON_SIDE, false, Image.FORMAT_RGBA8)
		square.fill(Color("222326"))
		square.blend_rect(icon, Rect2i(Vector2i.ZERO, icon.get_size()),
			(Vector2i(ICON_SIDE, ICON_SIDE) - icon.get_size()) / 2)
		_server.serve("/icon.png", "image/png", square.save_png_to_buffer(), true)


## The console's colours (theme.gd's ten, as "#rrggbb"): the page is served in them
## from now on, and the phones on it change to them now.
func set_theme(colours: Dictionary) -> void:
	_theme = colours
	_server.serve("/", "text/html; charset=utf-8", themed(_page, colours).to_utf8_buffer())
	for pad: int in _phones:
		_server.send(pad, {"t": "theme", "colours": colours})


## A page with the console's colours over its own: a style before its </head>, and
## its theme-color (the colour of the browser's bar) the one named `bar`. Get Games'
## page and the console's gamepad page are themed the same way, in Python.
static func themed(page: String, colours: Dictionary, bar := "field") -> String:
	if colours.is_empty():
		return page
	var lines := PackedStringArray()
	for name: String in colours:
		lines.append("--%s: %s;" % [name, colours[name]])
	page = page.replace("</head>", "<style id=\"theme\">:root { %s }</style>\n</head>" % " ".join(lines))
	if colours.has(bar):
		var meta := RegEx.create_from_string("(<meta name=\"theme-color\" content=\")#[0-9a-fA-F]{6}")
		page = meta.sub(page, "${1}" + str(colours[bar]))
	return page


## Where a phone finds the page, such as "http://192.168.1.3:8080". Empty while the
## console is on no home network, or the port cannot be had.
func address() -> String:
	return _address


## The address for the TV's code: the page, and the secret that trusts the phone that
## scans it. Empty while there is no address.
func pair_address(base := "") -> String:
	var at := base if not base.is_empty() else _address
	return "" if at.is_empty() else "%s/?pair=%s" % [at, pairing]


## What the TV's code for phones is now: "code" (the page's address, to scan), "join"
## (the console's own Wi-Fi, which a phone must be on before the address answers), or
## why there is none to show: "no network" or "port in use".
func code_kind() -> String:
	if not listening():
		return "port in use"
	if not hotspot.is_empty():
		return "code" if hotspot_client else "join"
	return "no network" if _address.is_empty() else "code"


func _new_pairing() -> void:
	# CONSOLE_PAIRING=HEX makes the first secret that, for tests, as CONSOLE_PHONE_CODE
	# does the typed code; after a phone pairs it is a new one as ever.
	if pairing.is_empty() and OS.has_environment("CONSOLE_PAIRING"):
		pairing = OS.get_environment("CONSOLE_PAIRING")
		return
	pairing = Crypto.new().generate_random_bytes(8).hex_encode()


## False while something else holds the port.
func listening() -> bool:
	return _server.active()


## How many phones have the page open.
func phones() -> int:
	return _phones.size()


## The words every phone shows above its keys, now and when one joins.
func show(head: String, line: String) -> void:
	if head == _head and line == _line:
		return
	_head = head
	_line = line
	for pad: int in _phones:
		_server.send(pad, _words())


## Asks every phone to type something, with a heading and a line over the box. Phones
## that join meanwhile are asked too. The answer comes as `answered`. `again` says the
## last answer was wrong: the phone that gave it puts it back in the box, to be mended.
## `only` asks that one phone, and takes an answer from no other. `live`, a string: the
## box starts with it, the phone sends what is in the box with each change (typed), and
## it may answer with nothing in it.
func ask(head: String, line: String, again := false, only := -1, button := "", digits := false,
		live: Variant = null) -> void:
	var message := {"t": "ask", "head": head, "line": line, "again": again}
	if not button.is_empty():
		message.button = button  # in place of "Join"
	if digits:
		message.digits = true  # a phone shows its number keys
	if live is String:
		message.live = true
		message.text = live
	if message == _ask and only == _ask_pad:
		return
	_ask = message
	_ask_pad = only
	for pad: int in _phones:
		if only < 0 or pad == only:
			_server.send(pad, _ask)


## Whether a phone has shown it can see the TV, by typing a code shown there. Its page
## keeps a token in the browser, so this outlasts a reload and a restart of the menu.
func trusted(pad: int) -> bool:
	return _trusted.has(_tokens.get(pad, ""))


func connected(pad: int) -> bool:
	return _phones.has(pad)


func token_of(pad: int) -> String:
	return _tokens.get(pad, "")


## Trusts a phone from now on: its token goes into phones.json (written whole), which
## the store reads too.
func trust(pad: int) -> void:
	var token: String = _tokens.get(pad, "")
	if token.is_empty():
		return
	_trusted[token] = true
	var path := trusted_file()
	DirAccess.make_dir_recursive_absolute(path.get_base_dir())
	var file := FileAccess.open(path + ".part", FileAccess.WRITE)
	if file == null:
		return
	file.store_string(JSON.stringify({"trusted": _trusted.keys()}, " ") + "\n")
	file.close()
	DirAccess.rename_absolute(path + ".part", path)


## ~/.config/console/phones.json, beside the guide's mark (CONSOLE_STATE_DIR names
## another folder for both).
static func trusted_file() -> String:
	var folder := OS.get_environment("CONSOLE_STATE_DIR")
	if folder.is_empty():
		folder = OS.get_environment("HOME").path_join(".config/console")
	return folder.path_join("phones.json")


func _load_trusted() -> void:
	var path := trusted_file()
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(path)) if FileAccess.file_exists(path) else null
	if data is Dictionary and data.get("trusted") is Array:
		for token: Variant in data.trusted:
			if token is String:
				_trusted[token] = true


## Takes the box away again.
func unask() -> void:
	if _ask.is_empty():
		return
	_ask = {}
	_ask_pad = -1
	for pad: int in _phones:
		_server.send(pad, {"t": "unask"})


## The country of the last phone whose language setting names one ("en-US": "US"), or
## "". The Wi-Fi screen's guess at where the console is.
func region() -> String:
	return _region


## The time zone of the first phone that named one ("America/Chicago"), or "".
func zone() -> String:
	return _zone


## Tells the phones the menu is closing for a game. They hear at once: the menu is
## gone a moment later.
func starting(title: String) -> void:
	for pad: int in _phones:
		_server.send(pad, {"t": "starting", "title": title})


## Tells the phones the menu is closing for good, and what to say about it.
func closing(say: String) -> void:
	for pad: int in _phones:
		_server.send(pad, {"t": "bye", "say": say})


func poll(delta: float) -> void:
	_looked += delta
	if _looked >= LOOK_EVERY:
		_looked = 0.0
		if not _server.active():
			_server.open(PORT)
		var found := ""
		if _server.active():
			var host := lan_address()
			if not host.is_empty():
				found = "http://%s:%d" % [host, PORT]
		if found != _address:
			_address = found
			changed.emit()
	_server.poll(delta)


## This machine's address on a home network (Wi-Fi or wired), or "" if it has none.
## The cable's comes first: behind a TV the Wi-Fi is the worse way in, and Godot may
## list it first. CONSOLE_ADDRESS, if set, is used instead: for a console on several
## networks, or "none" to see the menu as it is with no network.
static func lan_address() -> String:
	var forced := OS.get_environment("CONSOLE_ADDRESS")
	if not forced.is_empty():
		return "" if forced == "none" else forced
	var fake := OS.get_environment("CONSOLE_WIFI_FAKE")
	if not fake.is_empty():
		# The stand-in Wi-Fi (wifi.py's Fake) decides the address too, so the way from no
		# network, through the console's own, to joined can be walked on a console that
		# has a network: its cable, else the network it joined, else its own.
		var state: Variant = JSON.parse_string(FileAccess.get_file_as_string(fake))
		if state is Dictionary:
			if not str(state.get("wired", "")).is_empty():
				return str(state.wired)
			if not str(state.get("ssid", "")).is_empty():
				return "192.168.1.13"
			if state.get("hotspot") is Dictionary and not (state.hotspot as Dictionary).is_empty():
				return str(state.hotspot.address)
		return ""
	var wireless := ""
	for face in IP.get_local_interfaces():
		var name := String(face.name)
		if SKIP.any(func(prefix: String) -> bool: return name.begins_with(prefix)):
			continue
		for address: String in face.addresses:
			if not _private(address):
				continue
			if not name.begins_with("wl"):
				return address
			if wireless.is_empty():
				wireless = address
	return wireless


## An IPv4 address in one of the ranges kept for private networks.
static func _private(address: String) -> bool:
	var parts := address.split(".")
	if parts.size() != 4:
		return false
	var a := int(parts[0])
	var b := int(parts[1])
	return a == 10 or (a == 172 and b >= 16 and b <= 31) or (a == 192 and b == 168)


func _words() -> Dictionary:
	return {"t": "show", "head": _head, "line": _line}


func _on_message(pad: int, message: Dictionary) -> void:
	match String(message.t):
		"hello":
			var lang: Variant = message.get("lang")
			if lang is String:
				var parts := String(lang).replace("_", "-").split("-")
				if parts.size() >= 2 and parts[parts.size() - 1].length() == 2:
					_region = parts[parts.size() - 1].to_upper()
			var token: Variant = message.get("token")
			if token is String and String(token).length() >= 16 and String(token).length() <= 64 \
					and String(token).is_valid_hex_number():
				_tokens[pad] = token
			var zone: Variant = message.get("zone")
			if _zone.is_empty() and zone is String and String(zone).length() <= 64:
				_zone = zone
			# Opened from the TV's code: it can see the TV.
			var pair: Variant = message.get("pair")
			if pair is String and not pairing.is_empty() and pair == pairing and _tokens.has(pad):
				trust(pad)
				_new_pairing()
				print("[menu] a phone scanned the TV's code, and is trusted")
				changed.emit()
			if not _phones.has(pad):
				_phones[pad] = true
				_server.send(pad, {"t": "welcome", "name": console_name})
				# A page loaded before the theme last changed takes it now.
				if not _theme.is_empty():
					_server.send(pad, {"t": "theme", "colours": _theme})
				_server.send(pad, _words())
				if not _ask.is_empty() and (_ask_pad < 0 or _ask_pad == pad):
					_server.send(pad, _ask)
				changed.emit()
		"press":
			var what: Variant = message.get("b")
			if _phones.has(pad) and what is String and what in BUTTONS:
				pressed.emit(what, pad)
		"release":
			var what: Variant = message.get("b")
			if _phones.has(pad) and what is String and what in BUTTONS:
				released.emit(what)
		"answer":
			if not _phones.has(pad) or _ask.is_empty() or (_ask_pad >= 0 and pad != _ask_pad):
				return
			if message.get("cancel") == true:
				answered.emit("", true)
			else:
				var text: Variant = message.get("text")
				if text is String and text.length() <= LONGEST_ANSWER \
						and (not text.is_empty() or _ask.get("live", false)):
					answered.emit(text, false)
		"typing":
			var text: Variant = message.get("text")
			if _phones.has(pad) and _ask.get("live", false) and (_ask_pad < 0 or pad == _ask_pad) \
					and text is String and text.length() <= LONGEST_ANSWER:
				typed.emit(text, pad)
		"ping":
			_server.send(pad, {"t": "pong"})


func _on_closed(pad: int) -> void:
	_tokens.erase(pad)
	if _phones.erase(pad):
		changed.emit()
