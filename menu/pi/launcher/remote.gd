extends RefCounted
## Phones as the menu's remote.
##
## The menu serves a small page (remote/index.html) on port 8080, the port every game
## on the console uses for its own phone controller. A phone that opens the page gets
## arrows, OK, Back and Menu, and five keys for the games list: Fav, Apps, Find, Stream
## (the list's other row, the streaming services) and Store (the chosen game's page in
## Get Games, lit while it has one: store_key). Each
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
##
## The page's TV key opens a menu for the TV itself: the volume, the console brought to
## its screen, the TV turned on and off, and two settings. Each press is run by
## ../tv_remote.py on a thread (it may wait for a TV to wake), one at a time, and the
## phone that pressed is sent what came of it. With its setting on, a phone arriving
## (the first after none for ARRIVED_AFTER seconds) wakes the TV and shows the console.

## A phone pressed "left", "right", "up", "down", "accept", "back" or "menu", or one of
## the games list's own: "fav", "apps", "search", "stream" or "store".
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

## What the TV menu may ask for (tv_remote.py's ACTIONS), and how many presses may wait.
const TV_ACTIONS := ["status", "volume-up", "volume-down", "mute", "show", "on", "off", "set"]
const TV_WAITING_MOST := 3
## What "set" may set: tv_remote.py's SETTINGS, each "=on" or "=off".
const TV_SETTINGS := ["off_with_console", "wake_with_phones"]
## Seconds with no phone after which the next is taken to have just arrived.
const ARRIVED_AFTER := 120.0

const PORT := 8080
const BUTTONS := ["left", "right", "up", "down", "accept", "back", "menu", "fav", "apps", "search", "stream", "store"]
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
## Whether the page's Store key does anything now: the chosen game came from Get Games
## and has a page there. The phones are told with the next words (show), and show the
## key dim while it does nothing.
var store_key := false
## With no network: whether the console's own Wi-Fi is on its way (launcher.gd asks for
## it a few seconds after starting). False once that has failed, as on a console with no
## radio: a cable is then the only way to it, and the guide says so.
var own_wifi_coming := true
## Whether the console has no Wi-Fi radio at all (wifi.py's "no wifi"), as an Orange Pi 5
## with no adapter plugged in: the guide then says so, in place of saying one failed.
var no_radio := false

var _server := PadServer.new()
var _phones := {}  # pad -> true, once its page has said hello
var _address := ""
var _head := ""
var _line := ""
var _url := ""  # a page for the phones to open, under the words, or ""
var _store := false  # store_key, as the phones were last told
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

var _tv_jobs: Array = []  # [pad, action, arg] for each TV press, the first being run; pad -1: no phone's
var _tv_thread: Thread  # running tv_remote.py for the first
var _alone_since := -ARRIVED_AFTER  # when the last phone went (seconds since start), or long ago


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
## why there is none to show: "soon" (its own Wi-Fi is coming up), "no network" or
## "port in use".
func code_kind() -> String:
	if not listening():
		return "port in use"
	if not hotspot.is_empty():
		return "code" if hotspot_client else "join"
	if _address.is_empty():
		return "soon" if own_wifi_coming else "no network"
	return "code"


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


## The words every phone shows above its keys, now and when one joins, and a link to
## open under them (`url`, a page on the internet), or none.
func show(head: String, line: String, url := "") -> void:
	if head == _head and line == _line and url == _url and store_key == _store:
		return
	_head = head
	_line = line
	_url = url
	_store = store_key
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
	_poll_tv()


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
	var words := {"t": "show", "head": _head, "line": _line, "store": _store}
	if not _url.is_empty():
		words.url = _url
	return words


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
				var now := Time.get_ticks_msec() / 1000.0
				if _phones.is_empty() and now - _alone_since >= ARRIVED_AFTER and _wake_with_phones() \
						and _tv_jobs.size() <= TV_WAITING_MOST:
					print("[menu] a phone arrived: waking the TV to show the console")
					_tv_jobs.append([-1, "show", ""])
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
		"tv":
			var what: Variant = message.get("do")
			var arg: Variant = message.get("arg", "")
			if what == "set" and not (arg is String and String(arg).get_slice("=", 0) in TV_SETTINGS
					and String(arg).get_slice("=", 1) in ["on", "off"]):
				return
			if _phones.has(pad) and what is String and what in TV_ACTIONS and arg is String \
					and _tv_jobs.size() <= TV_WAITING_MOST:
				_tv_jobs.append([pad, what, arg])
		"ping":
			_server.send(pad, {"t": "pong"})


## The TV press being run, once it has finished: its answer to the phone that pressed,
## and the next one begun.
func _poll_tv() -> void:
	if _tv_thread != null:
		if _tv_thread.is_alive():
			return
		var result: Variant = _tv_thread.wait_to_finish()
		_tv_thread = null
		var job: Array = _tv_jobs.pop_front()
		if _phones.has(job[0]) and result is Dictionary:
			var answer := {"t": "tv", "do": job[1], "ok": result.get("ok") == true, "say": str(result.get("say", ""))}
			for more in ["volume", "settings", "power"]:  # status says these too
				if result.get(more) is Dictionary or result.get(more) is String:
					answer[more] = result[more]
			_server.send(job[0], answer)
		elif job[0] < 0 and result is Dictionary:
			print("[menu] TV: %s" % result.get("say", ""))
	if not _tv_jobs.is_empty():
		_tv_thread = Thread.new()
		_tv_thread.start(_run_tv.bind(String(_tv_jobs[0][1]), String(_tv_jobs[0][2])))


## Runs tv_remote.py for one TV press, on _tv_thread. It prints {"ok", "say", ...}.
func _run_tv(action: String, arg: String) -> Dictionary:
	var folder := ProjectSettings.globalize_path("res://").rstrip("/").get_base_dir()
	var output := []
	var words := [folder.path_join("tv_remote.py"), action]
	if not arg.is_empty():
		words.append(arg)
	var code := OS.execute("python3", words, output)
	var lines := (String(output[0]) if not output.is_empty() else "").strip_edges().split("\n")
	var parsed: Variant = JSON.parse_string(lines[lines.size() - 1])
	if code == 0 and parsed is Dictionary:
		return parsed
	return {"ok": false, "say": "The console could not reach the TV."}


## Waits for a TV press being run, so its thread is not left behind as the menu quits.
func close_tv() -> void:
	_tv_jobs = _tv_jobs.slice(0, 1)
	if _tv_thread != null:
		_tv_thread.wait_to_finish()
		_tv_thread = null


## Whether a phone arriving wakes the TV: tv_remote.py's setting, in tv.json.
static func _wake_with_phones() -> bool:
	var path := trusted_file().get_base_dir().path_join("tv.json")
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(path)) if FileAccess.file_exists(path) else null
	return data is Dictionary and data.get("wake_with_phones") == true


func _on_closed(pad: int) -> void:
	_tokens.erase(pad)
	if _phones.erase(pad):
		if _phones.is_empty():
			_alone_since = Time.get_ticks_msec() / 1000.0
		changed.emit()
