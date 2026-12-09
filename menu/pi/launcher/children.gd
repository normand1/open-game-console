extends RefCounted
## Whether children use this console, and the screen that asks.
##
## A console set for children leaves out what is not made for them: YouTube, from the
## streaming services (a game.json with "children": false, which library.gd leaves out
## of the list), where YouTube Kids stays; and the Internet Archive, from Get Games'
## sources (store/pi/backend/main.py reads the same file). The archive's games are kept
## for research, and some are made for adults.
##
## It is on until somebody says otherwise: a console that has never been asked is set
## for children. The question comes once by itself, after the controller guide on a new
## console, and at the first start of a console that had none before. "For children"
## in the system menu asks it again at any time.
##
## The answer is kept in ~/.config/console/children.json, beside guide-seen
## (CONSOLE_STATE_DIR names another folder): {"children": true or false}. Its being
## there says the question has been answered. A factory reset erases it, and the
## question comes again.

const Guide := preload("res://guide.gd")

const YES := 0
const NO := 1

## The row chosen: YES or NO.
var row := YES
## True when the screen came up by itself, at a start: it asks, and says where to
## change the answer later.
var asking := false


func _init(asking_itself: bool) -> void:
	asking = asking_itself
	row = YES if asking_itself or on() else NO


static func file() -> String:
	return Guide.seen_file().get_base_dir().path_join("children.json")


## Whether the question has been answered on this console.
static func asked() -> bool:
	return FileAccess.file_exists(file())


## Whether the console is set for children: yes, unless children.json says no. A file
## that cannot be read leaves it set for children.
static func on() -> bool:
	if not asked():
		return true
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(file()))
	return not (data is Dictionary and data.get("children") is bool and not data.children)


## Keeps the answer, written whole so that nothing reads half of it.
static func keep(for_children: bool) -> void:
	var path := file()
	DirAccess.make_dir_recursive_absolute(path.get_base_dir())
	var out := FileAccess.open(path + ".part", FileAccess.WRITE)
	if out == null:
		return
	out.store_string(JSON.stringify({"children": for_children}) + "\n")
	out.close()
	DirAccess.rename_absolute(path + ".part", path)


## Takes a press. True once the screen is done, with the answer kept: OK keeps the row
## chosen, Back keeps the setting as it was (set for children, on a console never asked).
func press(what: String) -> bool:
	match what:
		"up", "down", "left", "right":
			row = NO if row == YES else YES
		"accept":
			keep(row == YES)
			return true
		"back", "menu":
			keep(on())
			return true
	return false


func title() -> String:
	return "Will children use this console?"


## What the row chosen does, in a sentence or two.
func does() -> String:
	if row == YES:
		return "Get Games leaves out the Internet Archive: its games are kept for research, " \
			+ "and some are made for adults. YouTube is left off the streaming services, " \
			+ "and YouTube Kids is there for them."
	return "Get Games can offer the Internet Archive once a phone turns it on, " \
		+ "and YouTube is back beside YouTube Kids."


func phone_words() -> Array:
	var answer := "Yes" if row == YES else "No"
	return [title(), "%s: %s OK chooses it." % [answer, does()]]
