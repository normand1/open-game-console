extends SceneTree
## Tests children.gd: whether the console is set for children (yes until somebody says
## no), children.json, the question's presses, and the list that leaves out what is
## not for children (library.gd). Needs no screen:
##
##   godot --headless --path pi/launcher -s "$PWD/pi/dev/test_children.gd"
##
## It keeps its children.json in a folder of its own (CONSOLE_STATE_DIR).

const ForChildren := preload("res://children.gd")
const Library := preload("res://library.gd")

var _failed := 0
var _ran := 0


func _initialize() -> void:
	var folder := OS.get_cache_dir().path_join("console-children-test-%d" % Time.get_ticks_usec())
	DirAccess.make_dir_recursive_absolute(folder)
	OS.set_environment("CONSOLE_STATE_DIR", folder)

	_never_asked()
	_asked_at_a_start()
	_changed_from_the_menu()
	_back_leaves_it()
	_files_that_say_little()
	_the_list()

	DirAccess.remove_absolute(ForChildren.file())
	DirAccess.remove_absolute(Library.file())
	DirAccess.remove_absolute(folder)
	print("%d of %d tests passed" % [_ran - _failed, _ran])
	quit(1 if _failed > 0 else 0)


func _check(what: String, ok: bool, detail := "") -> void:
	_ran += 1
	if not ok:
		_failed += 1
	print("%s  %s%s" % ["ok  " if ok else "FAIL", what, "" if detail.is_empty() else ": " + detail])


func _forget() -> void:
	DirAccess.remove_absolute(ForChildren.file())


func _kept() -> Variant:
	return JSON.parse_string(FileAccess.get_file_as_string(ForChildren.file()))


func _never_asked() -> void:
	_forget()
	_check("never asked: not asked", not ForChildren.asked())
	_check("never asked: set for children", ForChildren.on())
	_check("a library on a console never asked leaves out what is not for children", Library.new().children)


func _asked_at_a_start() -> void:
	_forget()
	var screen := ForChildren.new(true)
	_check("the question starts on Yes", screen.row == ForChildren.YES)
	_check("and says where to change it", screen.asking)
	_check("Yes says what is left out", "Internet Archive" in screen.does() and "YouTube Kids" in screen.does())
	_check("the phones are asked the same", screen.phone_words()[0] == screen.title()
		and "Yes" in str(screen.phone_words()[1]))
	_check("down goes to No", not screen.press("down") and screen.row == ForChildren.NO)
	_check("No says YouTube is back", "YouTube is back" in screen.does())
	_check("down again goes back to Yes", not screen.press("down") and screen.row == ForChildren.YES)
	_check("right and left move too", not screen.press("right") and screen.row == ForChildren.NO
		and not screen.press("left") and screen.row == ForChildren.YES)
	_check("nothing is kept before an answer", not ForChildren.asked())
	_check("OK answers", screen.press("accept"))
	_check("Yes is kept", ForChildren.asked() and ForChildren.on())
	_check("children.json says so", _kept() is Dictionary and _kept().get("children") == true, str(_kept()))


func _changed_from_the_menu() -> void:
	ForChildren.keep(true)
	var screen := ForChildren.new(false)
	_check("from the menu it does not ask", not screen.asking)
	_check("set for children: it opens on Yes", screen.row == ForChildren.YES)
	screen.press("down")
	_check("No, with OK", screen.press("accept"))
	_check("No is kept", ForChildren.asked() and not ForChildren.on())
	_check("children.json says so", _kept() is Dictionary and _kept().get("children") == false, str(_kept()))
	_check("a library made now lists everything", not Library.new().children)
	_check("set for no children: it opens on No", ForChildren.new(false).row == ForChildren.NO)
	_check("asked at a start it opens on Yes all the same", ForChildren.new(true).row == ForChildren.YES)


func _back_leaves_it() -> void:
	ForChildren.keep(false)
	var screen := ForChildren.new(false)
	screen.press("up")  # Yes chosen, and not taken
	_check("Back closes it", screen.press("back"))
	_check("leaving it as it was", not ForChildren.on())

	_forget()
	screen = ForChildren.new(true)
	screen.press("down")  # No chosen, and not taken
	_check("Back on the question closes it", screen.press("back"))
	_check("set for children, as it was", ForChildren.on())
	_check("and answered: it is not asked again", ForChildren.asked())

	_forget()
	_check("Menu does what Back does", ForChildren.new(true).press("menu") and ForChildren.on() and ForChildren.asked())


func _files_that_say_little() -> void:
	for text: String in ["", "nonsense", "[]", "{}", "{\"children\": \"no\"}", "{\"children\": 0}", "{\"children\": null}"]:
		var out := FileAccess.open(ForChildren.file(), FileAccess.WRITE)
		out.store_string(text)
		out.close()
		_check("a children.json of %s leaves it set for children" % JSON.stringify(text), ForChildren.on())
	ForChildren.keep(false)
	_check("only false says no", not ForChildren.on())


## The list on a console set for children, and on one that is not: YouTube says
## "children": false, YouTube Kids says nothing.
func _the_list() -> void:
	var games: Array[Dictionary] = [
		{"id": "abuse", "title": "Abuse", "app": false, "streaming": false, "children": true},
		{"id": "get-games", "title": "Get Games", "app": true, "streaming": false, "children": true},
		{"id": "youtube", "title": "YouTube", "app": false, "streaming": true, "children": false},
		{"id": "youtube-kids", "title": "YouTube Kids", "app": false, "streaming": true, "children": true},
	]
	var ids := func(library: Library) -> Array:
		var out := []
		for place in library.shown(games):
			out.append(games[place].id)
		return out
	var library := Library.new()
	library.children = true
	_check("for children: the games are all there", ids.call(library) == ["abuse", "get-games"], str(ids.call(library)))
	library.streaming = true
	_check("for children: YouTube Kids alone in the streaming row", ids.call(library) == ["youtube-kids"], str(ids.call(library)))
	library.streaming = false
	library.query = "you"
	_check("for children: a search finds YouTube Kids alone", ids.call(library) == ["youtube-kids"], str(ids.call(library)))
	library.query = "youtube kids"
	_check("for children: and by its whole name", ids.call(library) == ["youtube-kids"], str(ids.call(library)))
	library.query = ""
	library.apps_only = true
	_check("for children: the Apps button as before", ids.call(library) == ["get-games"], str(ids.call(library)))
	library.apps_only = false

	library.children = false
	library.streaming = true
	_check("for no children: both in the streaming row", ids.call(library) == ["youtube", "youtube-kids"], str(ids.call(library)))
	library.streaming = false
	library.query = "you"
	_check("for no children: a search finds both", ids.call(library) == ["youtube", "youtube-kids"], str(ids.call(library)))
	library.query = ""
	var without_word: Array[Dictionary] = [{"id": "plain", "title": "Plain", "app": false}]
	library.children = true
	_check("an entry that says nothing is for children", library.shown(without_word) == [0])
