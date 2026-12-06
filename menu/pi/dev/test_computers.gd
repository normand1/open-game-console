extends SceneTree
## Tests computers.gd: what the menu takes from the file the receiver for games sent
## from a computer writes (console-portal.json). Needs no screen and no receiver:
##
##   godot --headless --path pi/launcher -s "$PWD/pi/dev/test_computers.gd"
##
## It writes the file itself, in a folder of its own, as the receiver would.

const Computers := preload("res://computers.gd")

var _failed := 0
var _ran := 0
var _folder := ""


func _initialize() -> void:
	_folder = OS.get_cache_dir().path_join("console-computers-test-%d" % Time.get_ticks_usec())
	DirAccess.make_dir_recursive_absolute(_folder)

	_no_file_is_nothing()
	_a_code_shows_until_its_time_and_can_be_put_away()
	_what_was_written_before_the_menu_opened()
	_a_game_that_came_and_a_line_to_say()
	_how_far_a_thing_is()
	_a_broken_file_is_nothing()
	_names_are_made_plain()
	_the_address_for_a_browser()

	DirAccess.remove_absolute(_folder.path_join("console-portal.json"))
	DirAccess.remove_absolute(_folder)
	print("%d of %d tests passed" % [_ran - _failed, _ran])
	quit(1 if _failed > 0 else 0)


func _check(what: String, ok: bool, detail := "") -> void:
	_ran += 1
	if not ok:
		_failed += 1
	print("%s  %s%s" % ["ok  " if ok else "FAIL", what, "" if ok or detail.is_empty() else ": " + detail])


func _write(told: Variant) -> void:
	var file := FileAccess.open(_folder.path_join("console-portal.json"), FileAccess.WRITE)
	file.store_string(told if told is String else JSON.stringify(told))
	file.close()


func _now() -> float:
	return Time.get_unix_time_from_system()


## A reader that has made its first read of what is there now.
func _opened() -> RefCounted:
	var computers := Computers.new(_folder)
	computers.poll(1.0)
	return computers


func _no_file_is_nothing() -> void:
	DirAccess.remove_absolute(_folder.path_join("console-portal.json"))
	var computers := Computers.new(_folder)
	_check("no file: nothing to show", not computers.poll(1.0) and computers.code.is_empty() and computers.doing.is_empty())
	_check("no file: the receiver's own port", computers.port == 4263)
	_check("nothing is read between looks", not computers.poll(0.1))


func _a_code_shows_until_its_time_and_can_be_put_away() -> void:
	_write({"port": 4263, "games": 0, "notice": null, "waiting": 0, "doing": null,
		"pairing": {"id": "a1", "code": "482913", "name": "Tess’s laptop", "until": _now() + 120.0}})
	var computers := Computers.new(_folder)
	_check("a code: the look says so", computers.poll(1.0))
	_check("a code: its numbers", computers.code == "482913", computers.code)
	_check("a code: whose, in plain letters", computers.code_for == "Tess's laptop", computers.code_for)
	_check("a code: its seconds", computers.code_left >= 119 and computers.code_left <= 120, str(computers.code_left))
	computers.put_away()
	_check("put away: gone", computers.code.is_empty())
	_write({"port": 4263, "games": 0, "notice": null, "waiting": 1, "doing": null,
		"pairing": {"id": "a1", "code": "482913", "name": "Tess's laptop", "until": _now() + 120.0}})
	computers.poll(1.0)
	_check("put away: the same asking stays away", computers.code.is_empty())
	_write({"port": 4263, "games": 0, "notice": null, "waiting": 0, "doing": null,
		"pairing": {"id": "b2", "code": "007311", "name": "Tess's laptop", "until": _now() + 120.0}})
	computers.poll(1.0)
	_check("put away: a new asking shows", computers.code == "007311", computers.code)
	# Its time over, with nothing written: the receiver may have gone.
	_write({"port": 4263, "games": 0, "notice": null, "waiting": 0, "doing": null,
		"pairing": {"id": "c3", "code": "555555", "name": "Old", "until": _now() - 1.0}})
	computers.poll(1.0)
	_check("a code past its time is not shown", computers.code.is_empty())
	_write({"port": 4263, "pairing": {"id": "d4", "code": "<b>", "name": "x", "until": _now() + 60.0}})
	computers.poll(1.0)
	_check("a code that is not numbers is not shown", computers.code.is_empty())


func _what_was_written_before_the_menu_opened() -> void:
	_write({"port": 4263, "pairing": null, "games": 1796500000123456789, "waiting": 0, "doing": null,
		"notice": {"at": _now() - 600.0, "text": "Racer is in, sent from Tess's laptop."}})
	var computers := _opened()
	_check("at opening: the games are the ones just read", not computers.take_games())
	_check("at opening: an old line is not said", computers.take_notice().is_empty())
	# A game that went in as the menu was starting, after the one before it ended.
	_write({"port": 4263, "pairing": null, "games": 1796500000123456789, "waiting": 0, "doing": null,
		"notice": {"at": _now() - 3.0, "text": "Racer is in, sent from Tess's laptop."}})
	computers = _opened()
	_check("at opening: a new line is said", computers.take_notice() == "Racer is in, sent from Tess's laptop.")
	_check("at opening: and once", computers.take_notice().is_empty())


func _a_game_that_came_and_a_line_to_say() -> void:
	_write({"port": 4263, "pairing": null, "games": 100, "notice": null, "waiting": 0, "doing": null})
	var computers := _opened()
	_write({"port": 4263, "pairing": null, "games": 200, "waiting": 0, "doing": null,
		"notice": {"at": _now(), "text": "Cave Hop is in, sent from Tess's laptop."}})
	_check("a game came: the look says so", computers.poll(1.0))
	# Until the menu takes it, each look says so: it may be in its opening, or leaving.
	_check("a game came: said until taken", computers.poll(1.0))
	_check("a game came: the menu reads its games again", computers.take_games())
	_check("a game came: once", not computers.take_games() and not computers.poll(1.0))
	_check("a game came: the line", computers.take_notice() == "Cave Hop is in, sent from Tess's laptop.")


func _how_far_a_thing_is() -> void:
	_write({"port": 4263, "pairing": null, "games": 100, "notice": null, "waiting": 2,
		"doing": {"title": "Racer", "step": "Downloading RetroArch and its cores", "from": "Tess's laptop",
			"detail": "retroarch-assets (108 MB), file 3 of 70", "progress": 0.4, "overall": 0.26}})
	var computers := _opened()
	_check("doing: the thing and its step", computers.doing.title == "Racer"
		and computers.doing.step == "Downloading RetroArch and its cores")
	_check("doing: how far", is_equal_approx(computers.doing.progress, 0.4) and is_equal_approx(computers.doing.overall, 0.26))
	_check("doing: how many wait", computers.waiting == 2)
	_write({"port": 4263, "pairing": null, "games": 100, "notice": null, "waiting": 1,
		"doing": {"title": "Racer", "step": "Adding it to the menu", "detail": "", "progress": null, "overall": null, "from": "x"}})
	computers.poll(1.0)
	_check("doing: a step that cannot say how far", computers.doing.progress < 0.0 and computers.doing.overall < 0.0)
	_write({"port": 4263, "pairing": null, "games": 100, "notice": null, "waiting": 0, "doing": null})
	computers.poll(1.0)
	_check("doing: over", computers.doing.is_empty())


func _a_broken_file_is_nothing() -> void:
	var computers := _opened()
	for text: String in ["{\"port\": 4263, \"pairing\": {\"co", "[1, 2, 3]", "", "{\"pairing\": 7, \"doing\": \"x\", \"notice\": []}"]:
		_write(text)
		computers.poll(1.0)
		_check("a broken file (%s): nothing to show" % text.left(12), computers.code.is_empty() and computers.doing.is_empty()
			and computers.port == 4263)


func _names_are_made_plain() -> void:
	_check("plain: curly marks", Computers.plain("Tess’s “big” Mac – 2", 40) == "Tess's \"big\" Mac - 2")
	_check("plain: other letters", Computers.plain("Zoë’s", 40) == "Zo?'s")
	_check("plain: no longer than asked", Computers.plain("x".repeat(100), 40).length() == 40)


func _the_address_for_a_browser() -> void:
	var computers := Computers.new(_folder)
	_check("address: the remote's machine, the receiver's port",
		computers.address("http://192.168.1.20:8080") == "192.168.1.20:4263", computers.address("http://192.168.1.20:8080"))
	_check("address: none without a network", computers.address("").is_empty())
	_write({"port": 14263, "pairing": null})
	computers.poll(1.0)
	_check("address: the port the file names", computers.address("http://192.168.1.20:8080") == "192.168.1.20:14263")
