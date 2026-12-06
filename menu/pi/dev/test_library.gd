extends SceneTree
## Tests library.gd: favourites, the cartridge each game is shown on, shelf.json, the
## list's order, the Apps button, the search, the row of streaming services, and which
## games came from Get Games.
## Needs no screen:
##
##   godot --headless --path pi/launcher -s "$PWD/pi/dev/test_library.gd"
##
## It keeps its shelf.json in a folder of its own (CONSOLE_STATE_DIR).

const Library := preload("res://library.gd")
const Cartridges := preload("res://cartridges.gd")

const STORE := "get-games"

var _failed := 0
var _ran := 0


func _initialize() -> void:
	var folder := OS.get_cache_dir().path_join("console-library-test-%d" % Time.get_ticks_usec())
	DirAccess.make_dir_recursive_absolute(folder)
	OS.set_environment("CONSOLE_STATE_DIR", folder)

	_nothing_kept_yet()
	_favourites_are_kept()
	_designs_are_kept()
	_order()
	_filters()
	_search()
	_streaming()
	_from_store()
	_broken_files()

	DirAccess.remove_absolute(Library.file())
	DirAccess.remove_absolute(folder)
	print("%d of %d tests passed" % [_ran - _failed, _ran])
	quit(1 if _failed > 0 else 0)


func _check(what: String, ok: bool, detail := "") -> void:
	_ran += 1
	if not ok:
		_failed += 1
	print("%s  %s%s" % ["ok  " if ok else "FAIL", what, "" if detail.is_empty() else ": " + detail])


func _games() -> Array[Dictionary]:
	var games: Array[Dictionary] = [
		{"id": "wizard-siege", "title": "Wizard Siege", "app": false},
		{"id": STORE, "title": "Get Games", "app": true},
		{"id": "motion-tracking", "title": "Motion Tracking Test", "app": true},
		{"id": "abuse", "title": "Abuse", "app": false},
		{"id": "sonic-2", "title": "Sonic Robo Blast 2", "app": false},
	]
	return games


func _sorted(library: Library, played: Dictionary) -> Array:
	var games := _games()
	games.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return library.before(a, b, played, STORE))
	return games.map(func(game: Dictionary) -> String: return game.id)


func _nothing_kept_yet() -> void:
	var library := Library.new()
	_check("no file: no favourites", not library.is_favourite("abuse"))
	_check("no file: a game is on the design its id gives",
		library.design_of("abuse") == Cartridges.first_for("abuse"))
	_check("the same game is always on the same design",
		Cartridges.first_for("abuse") == Cartridges.first_for("abuse"))
	var seen := {}
	for i in 60:
		seen[Cartridges.first_for("game-%d" % i)] = true
	_check("sixty games between them are on every design", seen.size() == Cartridges.DESIGNS.size(), str(seen.keys()))
	_check("every design has a name", Cartridges.DESIGNS.all(func(id: String) -> bool: return Cartridges.NAMES.has(id)))


func _favourites_are_kept() -> void:
	var library := Library.new()
	_check("marking a favourite says it is one", library.toggle_favourite("abuse"))
	_check("and it is", library.is_favourite("abuse"))
	_check("read again, it still is", Library.new().is_favourite("abuse"))
	_check("marking it again takes the mark off", not library.toggle_favourite("abuse"))
	_check("read again, it is not", not Library.new().is_favourite("abuse"))


func _designs_are_kept() -> void:
	var library := Library.new()
	var first := library.design_of("abuse")
	var all := Cartridges.DESIGNS
	var next := library.step_design("abuse", 1)
	_check("down is the next design", next == all[(all.find(first) + 1) % all.size()], next)
	_check("read again, the game is on it", Library.new().design_of("abuse") == next)
	_check("up is the one before", library.step_design("abuse", -1) == first)
	for i in all.size():
		library.step_design("abuse", 1)
	_check("all the way round is the first again", library.design_of("abuse") == first)
	_check("another game's is not touched", library.design_of("sonic-2") == Cartridges.first_for("sonic-2"))


func _order() -> void:
	var library := Library.new()
	_check("never played: by title, Get Games last",
		_sorted(library, {}) == ["abuse", "motion-tracking", "sonic-2", "wizard-siege", STORE], str(_sorted(library, {})))
	var played := {"wizard-siege": 100.0, "sonic-2": 200.0, STORE: 300.0}
	_check("played last comes first, Get Games still last",
		_sorted(library, played) == ["sonic-2", "wizard-siege", "abuse", "motion-tracking", STORE], str(_sorted(library, played)))
	library.toggle_favourite("motion-tracking")
	_check("a favourite is before them all",
		_sorted(library, played) == ["motion-tracking", "sonic-2", "wizard-siege", "abuse", STORE], str(_sorted(library, played)))
	library.toggle_favourite("wizard-siege")
	_check("two favourites: the one played last first",
		_sorted(library, played) == ["wizard-siege", "motion-tracking", "sonic-2", "abuse", STORE], str(_sorted(library, played)))
	library.toggle_favourite(STORE)
	_check("Get Games as a favourite is among the favourites",
		_sorted(library, played) == [STORE, "wizard-siege", "motion-tracking", "sonic-2", "abuse"], str(_sorted(library, played)))
	for id: String in ["motion-tracking", "wizard-siege", STORE]:
		library.toggle_favourite(id)


func _filters() -> void:
	var library := Library.new()
	var games := _games()
	_check("nothing set: every game is listed", library.shown(games) == [0, 1, 2, 3, 4] and not library.narrowed())
	library.apps_only = true
	_check("Apps: only the console's own", library.shown(games) == [1, 2] and library.narrowed(), str(library.shown(games)))
	library.query = "get"
	_check("Apps and a search: both", library.shown(games) == [1], str(library.shown(games)))
	_check("neither is kept", not Library.new().apps_only and Library.new().query.is_empty())


func _search() -> void:
	_check("part of a word", Library.matches("Sonic Robo Blast 2", "bla"))
	_check("whatever the case", Library.matches("Sonic Robo Blast 2", "SONIC"))
	_check("every word, in any order", Library.matches("Sonic Robo Blast 2", "blast son"))
	_check("not when one word is missing", not Library.matches("Sonic Robo Blast 2", "sonic time"))
	_check("nothing typed matches everything", Library.matches("Abuse", "") and Library.matches("Abuse", "  "))
	var library := Library.new()
	library.query = "s"
	_check("one letter lists the titles with it", library.shown(_games()) == [0, 1, 2, 3, 4].filter(
		func(i: int) -> bool: return str(_games()[i].title).to_lower().contains("s")), str(library.shown(_games())))
	library.query = "zzz"
	_check("a name no game has lists none", library.shown(_games()).is_empty())


## Which games have a page in Get Games, for the Store page button: the ones whose
## game.json carries the note a source of Get Games writes, in that source's folder.
## The games above, and two streaming services after them, as the menu's list has them.
func _with_services() -> Array[Dictionary]:
	var games := _games()
	games.append({"id": "youtube", "title": "YouTube", "app": false, "streaming": true})
	games.append({"id": "tube-two", "title": "Another Tube", "app": false, "streaming": true})
	return games


func _streaming() -> void:
	var library := Library.new()
	var games := _with_services()
	_check("the games' row has no streaming service", library.shown(games) == [0, 1, 2, 3, 4] and not library.narrowed(),
		str(library.shown(games)))
	library.streaming = true
	_check("the other row has only them", library.shown(games) == [5, 6] and library.narrowed(), str(library.shown(games)))
	library.query = "you"
	_check("a search there finds among them", library.shown(games) == [5], str(library.shown(games)))
	library.query = "sonic"
	_check("and no game", library.shown(games).is_empty(), str(library.shown(games)))
	library.streaming = false
	library.query = "tube"
	_check("a search of the games finds a streaming service too", library.shown(games) == [5, 6], str(library.shown(games)))
	library.query = "a"
	_check("beside the games it finds", library.shown(games) == [0, 1, 2, 3, 4, 6].filter(
		func(place: int) -> bool: return Library.matches(str(games[place].title), "a")), str(library.shown(games)))
	library.apps_only = true
	library.query = ""
	_check("the Apps button lists none", library.shown(games) == [1, 2], str(library.shown(games)))
	_check("which row shows is not kept", not Library.new().streaming)

	_check("a streaming service is on a tape", library.design_of("youtube", true) == Cartridges.TAPE)
	_check("whatever its id would have given it, or was kept for it",
		library.step_design("youtube", 1) != Cartridges.TAPE and library.design_of("youtube", true) == Cartridges.TAPE)
	_check("no game is given a tape", not Cartridges.TAPE in Cartridges.DESIGNS and Cartridges.NAMES.has(Cartridges.TAPE))
	_check("the tape is a design of its own, wider than any cartridge", Cartridges.DESIGNS.all(
		func(id: String) -> bool: return Cartridges.new().design(Cartridges.TAPE).size.x > Cartridges.new().design(id).size.x))

	library = Library.new()
	var sort := func(played: Dictionary) -> Array:
		var sorted := _with_services()
		sorted.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return library.before(a, b, played, STORE))
		return sorted.map(func(game: Dictionary) -> String: return game.id)
	_check("the streaming services are after every game, by title",
		sort.call({}) == ["abuse", "motion-tracking", "sonic-2", "wizard-siege", STORE, "tube-two", "youtube"], str(sort.call({})))
	_check("one played last is first of them, and still after the games",
		sort.call({"youtube": 30.0, "abuse": 10.0}) == ["abuse", "motion-tracking", "sonic-2", "wizard-siege", STORE, "youtube", "tube-two"],
		str(sort.call({"youtube": 30.0, "abuse": 10.0})))
	library.toggle_favourite("tube-two")
	_check("a favourite among them is first of them, and still after the games",
		sort.call({"youtube": 30.0}) == ["abuse", "motion-tracking", "sonic-2", "wizard-siege", STORE, "tube-two", "youtube"],
		str(sort.call({"youtube": 30.0})))
	library.toggle_favourite("tube-two")
	DirAccess.remove_absolute(Library.file())


func _from_store() -> void:
	_check("itch.io's, whose note names no source", Library.from_store("itch-cave-game", {"id": "cave-game", "cave": "c1"}))
	for source: String in ["portmaster", "gog", "archive"]:
		_check("%s's" % source, Library.from_store(source + "-keen", {"source": source, "id": "keen"}))
	_check("not a game with no note", not Library.from_store("wizard-siege", null))
	_check("not a note that is no note", not Library.from_store("itch-x", "x") and not Library.from_store("itch-x", {"id": 7}))
	_check("not a ROM sent from a computer",
		not Library.from_store("rom-snes-kart", {"source": "sent", "kind": "rom", "id": "rom-snes-kart"}))
	_check("not a game sent from a computer, whatever it notes", not Library.from_store("sent-blocks", {"source": "sent", "id": "blocks"}))
	_check("not a note copied into another folder (a USB stick's)", not Library.from_store("usb-cave-game", {"id": "cave-game"}))
	_check("not a source that is no word", not Library.from_store("7-keen", {"source": 7, "id": "keen"}))
	_check("not Get Games itself", not Library.from_store("get-games", null))


func _broken_files() -> void:
	for text: String in ["", "not json", "[]", "{\"favourites\": 3, \"cartridges\": []}",
			"{\"favourites\": [1, \"abuse\"], \"cartridges\": {\"abuse\": \"brick\", \"sonic-2\": \"disc\"}}"]:
		var out := FileAccess.open(Library.file(), FileAccess.WRITE)
		out.store_string(text)
		out.close()
		var library := Library.new()
		_check("a file of %s is read without harm" % JSON.stringify(text.left(24)),
			library.design_of("abuse") == Cartridges.first_for("abuse"))
	var kept := Library.new()
	_check("what is right in a file that is partly wrong is kept",
		kept.is_favourite("abuse") and kept.design_of("sonic-2") == "disc")
