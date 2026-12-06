extends RefCounted
## What a player has set for the games list, and the list's order and filters.
##
## Kept in shelf.json beside guide-seen: the games marked as favourites, and the
## cartridge each game is shown on (cartridges.gd's designs), by the game's id. A
## game with no choice is on the design its id gives it.
##
## Two things narrow the list, and neither is kept: the Apps button (only what came
## with the console: a game.json with "app": true), and a search by name.
##
## The order: favourites first, then the rest. In each, the game played last comes
## first, then the games never played in title order. Get Games is last of the rest.
##
## It also tells which games Get Games installed (from_store): those have a page
## there, which the list's Store page button opens.

const Guide := preload("res://guide.gd")
const Cartridges := preload("res://cartridges.gd")

const LONGEST_QUERY := 24

## Only the console's own apps are listed.
var apps_only := false
## What is being searched for: games whose title has every word of it are listed.
var query := ""

var _favourites := {}  # id -> true
var _designs := {}  # id -> a design's id


func _init() -> void:
	var path := file()
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(path)) if FileAccess.file_exists(path) else null
	if not data is Dictionary:
		return
	if data.get("favourites") is Array:
		for id: Variant in data.favourites:
			if id is String:
				_favourites[id] = true
	if data.get("cartridges") is Dictionary:
		for id: Variant in data.cartridges:
			var design: Variant = data.cartridges[id]
			if id is String and design is String and design in Cartridges.DESIGNS:
				_designs[id] = design


## ~/.config/console/shelf.json (CONSOLE_STATE_DIR names another folder).
static func file() -> String:
	return Guide.seen_file().get_base_dir().path_join("shelf.json")


func is_favourite(id: String) -> bool:
	return _favourites.has(id)


## Marks a game as a favourite, or takes the mark off. Returns whether it is one now.
func toggle_favourite(id: String) -> bool:
	if not _favourites.erase(id):
		_favourites[id] = true
	_save()
	return _favourites.has(id)


## The cartridge a game is shown on.
func design_of(id: String) -> String:
	return _designs.get(id, Cartridges.first_for(id))


## The next design (or with -1 the one before) for a game, kept. Returns it.
func step_design(id: String, by: int) -> String:
	var all := Cartridges.DESIGNS
	var next: String = all[posmod(all.find(design_of(id)) + by, all.size())]
	_designs[id] = next
	_save()
	return next


## Whether game `a` is listed before game `b`. `played` is when each was last started,
## by id; `store` is Get Games' id.
func before(a: Dictionary, b: Dictionary, played: Dictionary, store: String) -> bool:
	var a_first := is_favourite(a.id)
	if a_first != is_favourite(b.id):
		return a_first
	if not a_first and (a.id == store) != (b.id == store):
		return b.id == store
	var a_at := float(played.get(a.id, 0.0))
	var b_at := float(played.get(b.id, 0.0))
	if a_at != b_at:
		return a_at > b_at
	return str(a.title).naturalnocasecmp_to(str(b.title)) < 0


## Which of `games` are listed now, as their places in it: all of them, or those the
## Apps button and the search leave.
func shown(games: Array[Dictionary]) -> Array[int]:
	var places: Array[int] = []
	for i in games.size():
		if apps_only and not games[i].get("app", false):
			continue
		if not matches(str(games[i].title), query):
			continue
		places.append(i)
	return places


func narrowed() -> bool:
	return apps_only or not query.strip_edges().is_empty()


## Whether a game's folder is one Get Games wrote, and so has a page there: from the
## note Get Games leaves in its game.json ("store"). Each of its sources notes its own
## name and the game's id there (itch.io's notes name no source, as they did before
## there were others), and the two name the folder: "gog-" and the id. A game sent from
## a computer has a note too ("sent") and no page; a game from a USB stick may carry
## a note copied from anywhere, in a folder that is not the store's.
static func from_store(folder: String, note: Variant) -> bool:
	if not note is Dictionary or not note.get("id") is String:
		return false
	var source: Variant = note.get("source", "itch")
	return source is String and source != "sent" and folder == "%s-%s" % [source, note.id]


## Whether a title has every word of what was typed, in any order, whatever the case.
static func matches(title: String, typed: String) -> bool:
	var within := title.to_lower()
	for word in typed.to_lower().split(" ", false):
		if not within.contains(word):
			return false
	return true


func _save() -> void:
	var path := file()
	DirAccess.make_dir_recursive_absolute(path.get_base_dir())
	var favourites := _favourites.keys()
	favourites.sort()
	var cartridges := {}
	var ids := _designs.keys()
	ids.sort()
	for id: String in ids:
		cartridges[id] = _designs[id]
	var out := FileAccess.open(path + ".part", FileAccess.WRITE)
	if out == null:
		return
	out.store_string(JSON.stringify({"favourites": favourites, "cartridges": cartridges}, " ") + "\n")
	out.close()
	DirAccess.rename_absolute(path + ".part", path)
