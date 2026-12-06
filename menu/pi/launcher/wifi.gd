extends RefCounted
## The Wi-Fi screen: joins the console to a Wi-Fi network. "Wi-Fi" in the system menu
## opens it.
##
## A new console first asks which country it is in: its radio stays off until it knows,
## since each country has its own rules for Wi-Fi channels. The guess is a phone's
## language setting, or else the console's time zone. Then it lists the networks in
## reach, and the player picks one with the arrows. A password is typed on a phone (the
## remote's page shows a box for it while this asks) or on a keyboard plugged into the
## console. A gamepad cannot type.
##
## The work is done by ../wifi.py, one command at a time, in a process of its own: this
## starts it and reads its answer from a file when it ends, so the menu keeps drawing
## through a scan's few seconds or a join's half minute.
##
## Like guide.gd, this holds the words and what has been seen. launcher.gd draws them
## (_draw_wifi) and hands it the presses.

## What the screen is doing.
const CHECKING := 0  # looking at the radio, setting the country or looking for networks
const COUNTRY := 1  # asking which country the console is in
const LIST := 2  # the networks, to choose one
const PASSWORD := 3  # asking for the chosen network's password
const JOINING := 4

## What a status line is, as in guide.gd.
const WAIT := 0
const GOOD := 1
const BAD := 2

const LONGEST := 63  # the longest a Wi-Fi password can be
const LOOK_EVERY := 0.2  # seconds between looks for the running command's answer

var state := CHECKING
## From wifi.py scan: {ssid, signal, secure, enterprise, saved, in_use}, the one in use
## first, then the strongest.
var networks: Array = []
## The chosen row: a network, networks.size() for "Look again", or COUNTRY_ROW() for
## the country, which an image sets before the console knows where it is.
var row := 0
var countries: Array = []  # [code, name], by name
var country := ""  # the console's Wi-Fi country, such as "US", or "" while none is set
var country_row := 0
## A password typed on a keyboard plugged into the console.
var typed := ""
## The network being asked for or joined.
var chosen := {}
## The network the console is on, and its address there.
var connected := ""
var address := ""

var _script := ""
var _job := ""  # the command running: "status", "scan", "join" or "country"
var _pid := -1
var _out := ""
var _looked := 0.0
var _status := ["Looking at the console's Wi-Fi", WAIT]
var _waiting := "Looking at the Wi-Fi"
var _region := ""
var _country_moved := false  # the player has chosen a country other than the guess
var _changing := false  # asking for the country from the list, not because none is set
## The console's own network (the setup hotspot), by name, while it is up.
var own_network := ""
## A join from the console's own network worked, and it went down: launcher.gd shows
## the guide's code for the new network, since the phones on the old one lost the console.
var hotspot_dropped := false
## A join from the console's own network failed. That network went down for the try, so
## the phone that asked has lost the console, and no one is left to press anything here:
## launcher.gd closes this screen for the guide, whose code joins it again. {"words":
## what went wrong, "why": wifi.py's, "up": whether the console's own network is back,
## "raised": its new name and password if the old one would not come back}.
var own_failed := {}


## `region` is a phone's country ("US"), if one has said, for the first guess.
func _init(region: String) -> void:
	_region = region
	_script = ProjectSettings.globalize_path("res://").path_join("../wifi.py").simplify_path()
	_start("status")


func title() -> String:
	return "Where is the console?" if state == COUNTRY else "Wi-Fi"


## The line under the band: the words, then WAIT, GOOD or BAD.
func status() -> Array:
	return _status


## A phone has said which country its language setting names. Until the player moves
## off the guess, it becomes the guess.
func hint_region(region: String) -> void:
	if region.is_empty() or region == _region:
		return
	_region = region
	if state == COUNTRY and not _country_moved:
		_pick_country([_region])


## The big words while the console is busy.
func waiting_words() -> String:
	return _waiting


## True while a scan runs behind the list.
func looking() -> bool:
	return _job == "scan"


## True while the screen wants a password typed: a keyboard's keys are letters then.
func typing() -> bool:
	return state == PASSWORD


## True while the phones should show a box for the password.
func asking() -> bool:
	return state == PASSWORD


## What the phones' box says: a heading, a line, and whether this is asked again after
## a wrong password.
func ask_words() -> Array:
	var line := "It goes to the console, which keeps it for next time."
	var again: bool = _status[1] == BAD
	if again:
		line = _status[0] + "."
	return ["Password for %s" % chosen.get("ssid", ""), line, again]


## What a phone that is the remote says above its keys.
func phone_words() -> Array:
	match state:
		COUNTRY:
			return ["Where is the console?", "%s. OK sets it." % countries[country_row][1]]
		LIST:
			if row == country_row_index():
				return ["Country: %s" % country_name(), "OK changes it."]
			if row >= networks.size():
				return ["Wi-Fi", "OK looks for networks again."]
			var network: Dictionary = networks[row]
			if network.in_use:
				return [network.ssid, "The console is on it."]
			return [network.ssid, "OK joins it."]
		PASSWORD:
			return ["Password for %s" % chosen.get("ssid", ""), "Type it on this phone."]
		JOINING:
			if not own_network.is_empty():  # the phone hears this just before it is cut off
				return [_waiting, "The console leaves its own Wi-Fi to do it, so this phone loses it now. Watch the TV."]
			return [_waiting, "This can take half a minute."]
	return ["Wi-Fi", _status[0]]


## True while no command is running and none is about to: nothing here would be cut
## short by the console raising its own Wi-Fi.
func idle() -> bool:
	return _job.is_empty() and state != JOINING and state != CHECKING


# -------------------------------------------------------------------------- presses

## Takes a press. True once the screen should close.
func press(what: String) -> bool:
	var leave := what == "back" or what == "menu"
	match state:
		COUNTRY:
			if leave and _changing:  # back to the list, with the country as it was
				_changing = false
				state = LIST
				_status = _list_status()
				return false
			_country_moved = _country_moved or what in ["left", "right", "up", "down"]
			match what:
				"left":
					country_row = wrapi(country_row - 1, 0, countries.size())
				"right":
					country_row = wrapi(country_row + 1, 0, countries.size())
				"up":
					_country_by_letter(-1)
				"down":
					_country_by_letter(1)
				"accept":
					_set_country(countries[country_row][0])
			return leave
		LIST:
			var count := networks.size() + 2  # and "Look again", and the country
			match what:
				"up":
					row = wrapi(row - 1, 0, count)
				"down":
					row = wrapi(row + 1, 0, count)
				"accept":
					if _job.is_empty():
						_choose()
			return leave
		PASSWORD:
			if what == "accept" and not typed.is_empty():
				_join(typed)
			elif leave:
				typed = ""
				state = LIST
				_status = _list_status()
			return false
	return leave  # checking or joining: only leaving


## A phone typed the password, or cancelled.
func answer(text: String, cancelled: bool) -> void:
	if state != PASSWORD:
		return
	if cancelled:
		press("back")
	elif not text.is_empty():
		_join(text)


## A character from a keyboard, while typing.
func add_character(character: String) -> void:
	if typing() and typed.length() < LONGEST:
		typed += character


func erase() -> void:
	typed = typed.left(-1)


func _country_by_letter(by: int) -> void:
	if countries.is_empty():
		return
	var letter: String = countries[country_row][1].left(1)
	var i := country_row
	for _step in countries.size():
		i = wrapi(i + by, 0, countries.size())
		if countries[i][1].left(1) != letter:
			break
	if by < 0:  # to the first country of that letter, not the last
		var first: String = countries[i][1].left(1)
		while i > 0 and countries[i - 1][1].left(1) == first:
			i -= 1
	country_row = i


func _choose() -> void:
	if row == country_row_index():
		_change_country()
		return
	if row >= networks.size():
		_scan("Looking again")
		return
	chosen = networks[row]
	if chosen.enterprise:
		_status = ["%s needs a sign-in the console cannot do yet" % chosen.ssid, BAD]
	elif chosen.in_use:
		_status = ["The console is on %s already" % chosen.ssid, GOOD]
	elif chosen.secure and not chosen.saved:
		typed = ""
		state = PASSWORD
		_status = ["Waiting for the password", WAIT]
	else:
		_join("")


func _join(password: String) -> void:
	typed = ""
	state = JOINING
	_waiting = "Joining %s" % chosen.ssid
	_status = ["This can take half a minute", WAIT]
	_start("join", [chosen.ssid], password)


func _set_country(code: String) -> void:
	state = CHECKING
	_waiting = "Turning the radio on"
	_status = ["Setting the country", WAIT]
	_start("country", [code])


func _scan(words: String) -> void:
	if state != LIST:
		state = CHECKING
		_waiting = "Looking for networks"
	_status = [words, WAIT]
	_start("scan")


# ------------------------------------------------------------------ wifi.py's answers

## Looks for the running command's answer. True when something changed.
func poll(delta: float) -> bool:
	if _job.is_empty():
		return false
	_looked += delta
	if _looked < LOOK_EVERY:
		return false
	_looked = 0.0
	# Its answer is read once it has ended: asking whether it runs also lets the system
	# clear it away, or each command would be left behind as a zombie process.
	if OS.is_process_running(_pid):
		return false
	if not FileAccess.file_exists(_out):
		_take(_job, {"ok": false, "why": "error", "detail": "the Wi-Fi helper stopped without answering"})
		return true
	var answer: Variant = JSON.parse_string(FileAccess.get_file_as_string(_out))
	DirAccess.remove_absolute(_out)
	if not answer is Dictionary:
		answer = {"ok": false, "why": "error", "detail": "the Wi-Fi helper's answer made no sense"}
	_take(_job, answer)
	return true


func _start(job: String, args: Array = [], password := "") -> void:
	var folder := OS.get_environment("XDG_RUNTIME_DIR")
	if folder.is_empty():
		folder = OS.get_user_data_dir()
	_out = folder.path_join("console-wifi-%d.json" % Time.get_ticks_usec())
	var command := PackedStringArray([_script, job])
	for arg: String in args:
		command.append(arg)
	command.append("--out=" + _out)
	# The password goes in the helper's environment, which only this user can read,
	# not on its command line, which every program can.
	if not password.is_empty():
		OS.set_environment("CONSOLE_WIFI_PASSWORD", password)
	_pid = OS.create_process("python3", command)
	OS.unset_environment("CONSOLE_WIFI_PASSWORD")
	_looked = 0.0
	_job = job
	if _pid < 0:
		_job = ""
		state = LIST
		_status = ["The console's Wi-Fi helper would not start", BAD]


func _take(job: String, answer: Dictionary) -> void:
	_job = ""
	var failed: bool = answer.get("ok", true) == false
	match job:
		"status":
			if failed:
				state = LIST
				_status = [_why(answer), BAD]
			elif str(answer.device).is_empty():
				state = LIST
				_status = ["This console has no Wi-Fi", BAD]
			else:
				connected = answer.ssid
				address = answer.address
				own_network = str(answer.get("hotspot", {}).get("ssid", ""))
				country = str(answer.country)
				if not answer.get("countries", []).is_empty():
					countries = answer.countries
				if str(answer.country).is_empty():
					_ask_country(answer)
				elif not answer.radio:
					_set_country(answer.country)  # sets it again, and turns the radio on
				else:
					_scan("Looking for networks")
		"country":
			if failed:
				state = COUNTRY
				_status = ["The country could not be set: %s" % _why(answer), BAD]
			else:
				country = str(answer.get("country", country))
				_changing = false
				_scan("Looking for networks")
		"scan":
			state = LIST
			if failed:
				_status = [_why(answer), BAD]
				return
			var was := "" if row >= networks.size() else str(networks[row].ssid)
			networks = answer.networks
			row = 0
			for i in networks.size():
				if networks[i].ssid == was:
					row = i
				if networks[i].in_use:
					connected = networks[i].ssid
			_status = _list_status()
		"join":
			var ssid: String = chosen.get("ssid", "")
			if not failed:
				if answer.get("hotspot_dropped", false):
					hotspot_dropped = true
					own_network = ""
				connected = ssid
				address = str(answer.get("address", ""))
				for network: Dictionary in networks:
					network.in_use = network.ssid == ssid
					if network.in_use:
						network.saved = true
				state = LIST
				_status = _list_status()
				return
			if answer.has("hotspot"):  # from the console's own network, which went down for it
				state = LIST
				var words := "Could not join %s" % ssid
				match answer.get("why"):
					"password":
						words = "Wrong password for %s" % ssid
					"refused":  # before any password was tried
						words = "%s would not let the console join" % ssid
					"missing":
						words = "%s is out of reach" % ssid
					"address":
						words = "%s gave the console no address" % ssid
					"timeout":
						words = "%s did not answer" % ssid
				_status = [words, BAD]
				own_failed = {"words": words, "why": str(answer.get("why", "")),
					"up": answer.get("hotspot") == true,
					"raised": answer.get("raised") if answer.get("raised") is Dictionary else {}}
				return
			match answer.get("why"):
				"password":
					state = PASSWORD
					_status = ["Wrong password for %s. Try again" % ssid, BAD]
				"refused":
					# Turned away before the password was tried: asking for it again would
					# blame a password that may be right.
					state = LIST
					_status = ["%s would not let the console join. Try again, or another network" % ssid, BAD]
				"missing":
					state = LIST
					_status = ["%s is out of reach now" % ssid, BAD]
				"address":
					# The password was right, and kept: the router is slow to give an address.
					state = LIST
					for network: Dictionary in networks:
						if network.ssid == ssid:
							network.saved = true
					_status = ["%s took the password. Waiting for it to give the console an address" % ssid, WAIT]
				"timeout":
					state = LIST
					_status = ["%s did not answer. The console may be too far from it" % ssid, BAD]
				_:
					state = LIST
					_status = ["Could not join %s: %s" % [ssid, _why(answer)], BAD]


func _ask_country(answer: Dictionary) -> void:
	countries = answer.get("countries", [])
	if countries.is_empty():
		state = LIST
		_status = ["The console has no list of countries", BAD]
		return
	country_row = 0
	_pick_country([_region, str(answer.get("guess", "")), "US"])
	state = COUNTRY
	_status = ["The radio stays off until the console knows", WAIT]


## The list's row for the country, after the networks and "Look again".
func country_row_index() -> int:
	return networks.size() + 1


## The console's country by name, or its code if the list lacks it.
func country_name() -> String:
	var found := countries.find_custom(func(c: Array) -> bool: return c[0] == country)
	if found >= 0:
		return countries[found][1]
	return country if not country.is_empty() else "not set"


## Chosen from the list: the same question as a new console's, starting on the country
## it is set to now. Back leaves it as it was.
func _change_country() -> void:
	if countries.is_empty():
		_status = ["The console has no list of countries", BAD]
		return
	_changing = true
	_country_moved = true  # a phone's language no longer moves the choice
	country_row = 0
	_pick_country([country, _region, "US"])
	state = COUNTRY
	_status = ["Back leaves it as %s" % country_name(), WAIT]


## The first of `guesses` that is a country in the list.
func _pick_country(guesses: Array) -> void:
	for guess: String in guesses:
		var found := countries.find_custom(func(c: Array) -> bool: return c[0] == guess)
		if found >= 0:
			country_row = found
			return


func _list_status() -> Array:
	if networks.is_empty():
		return ["No networks in reach", BAD]
	if connected.is_empty() and not own_network.is_empty():
		return ["The console's own Wi-Fi, %s, is up. Choose your network" % own_network, WAIT]
	if connected.is_empty():
		return ["Not on Wi-Fi yet. Choose a network", WAIT]
	if address.is_empty():
		return ["On %s" % connected, GOOD]
	return ["On %s. Phones on it find the console at %s:8080" % [connected, address], GOOD]


static func _why(answer: Dictionary) -> String:
	match answer.get("why"):
		"no wifi":
			return "this console has no Wi-Fi"
	var detail := str(answer.get("detail", ""))
	return detail if not detail.is_empty() else "something went wrong"
