extends RefCounted
## The controller guide: what a new console shows before its menu, the first time it
## is switched on. Three pages: a phone as the controller, a USB game controller, and
## how the menu is worked. "Controllers" in the system menu shows it again.
##
## This script holds the pages' words, and what has been seen of phones and
## controllers. launcher.gd draws them (_draw_guide) and hands it the presses.
##
## Once the guide has been closed, a file says so, and the console goes straight to
## its menu from then on. The file is ~/.config/console/guide-seen (CONSOLE_STATE_DIR
## names another folder for it). Delete it to see the guide at the next start.

const PHONE := 0
const PAD := 1
const READY := 2
const PAGES := 3

## What a status line is: something still looked for, something that works, or
## something that is wrong.
const WAIT := 0
const GOOD := 1
const BAD := 2

## The page showing.
var page := PHONE
## True when the guide came up by itself, on a new console.
var first_run := false
## The network the console joined from its own (the setup hotspot), whose phones were
## left behind: the guide tells them to follow it.
var joined := ""

var _remote: RefCounted  # remote.gd
var _proved := {}  # controller -> true, once a button on it has been pressed


func _init(remote: RefCounted) -> void:
	_remote = remote


static func seen_file() -> String:
	var folder := OS.get_environment("CONSOLE_STATE_DIR")
	if folder.is_empty():
		folder = OS.get_environment("HOME").path_join(".config/console")
	return folder.path_join("guide-seen")


static func seen() -> bool:
	return FileAccess.file_exists(seen_file())


static func mark_seen() -> void:
	DirAccess.make_dir_recursive_absolute(seen_file().get_base_dir())
	var file := FileAccess.open(seen_file(), FileAccess.WRITE)
	if file != null:
		file.store_line("The controller guide has been shown. Delete this file to see it at the next start.")
		file.close()


## Takes a press. True once the guide is over.
func press(what: String) -> bool:
	match what:
		"accept":
			if page == PAGES - 1:
				return true
			page += 1
		"right":
			page = mini(page + 1, PAGES - 1)
		"back", "left":
			page = maxi(page - 1, 0)
		"menu":
			return true
	return false


## A button was pressed on a controller. True if it is the first from that controller
## while the page asks for one: the press is then the proof, not also a choice.
func pad_pressed(device: int) -> bool:
	var first := not _proved.has(device)
	_proved[device] = true
	return first and page == PAD


func pad_gone(device: int) -> void:
	_proved.erase(device)


# ------------------------------------------------------------------ the pages' words

func title() -> String:
	match page:
		PHONE:
			return "Your phone is the controller"
		PAD:
			return "Got a game controller?"
	return "Ready to play"


## What goes in the square beside the steps: "code" (the address as a QR code),
## "no network" or "port in use" (an empty frame saying so), "pad" or "console".
func picture() -> String:
	match page:
		PHONE:
			return _remote.code_kind()
		PAD:
			return "pad"
	return "console"


## The numbered steps. `accept` is the name of the button that chooses, on whatever
## the player is holding.
func steps(accept: String) -> PackedStringArray:
	match page:
		PHONE:
			if not _remote.listening():
				return []
			if not _remote.hotspot.is_empty():
				if not _remote.hotspot_client:
					return [
						"Point your phone's camera at the code",
						"Join the Wi-Fi it offers: %s" % _remote.hotspot.ssid,
						"The code for the menu shows here next",
					]
				return [
					"Point the phone's camera at this code",
					"Tap the link that comes up",
					"Then Menu, Wi-Fi: choose your home network",
				]
			if _remote.address().is_empty():
				return ["Plug a network cable from your router into the console"]
			return [
				"Put your phone on your home Wi-Fi",
				"Point its camera at the code",
				"Tap the link that comes up",
			]
		PAD:
			return ["Plug it into a USB port on the console", "Press any button on it"]
	return ["Pick a game with the arrows", "Press %s to play it" % accept]


## The smaller words under the steps.
func note() -> String:
	match page:
		PHONE:
			if not _remote.listening():
				return "The menu's page for phones cannot open. It will as soon as the port is free."
			if not _remote.hotspot.is_empty():
				if not _remote.hotspot_client:
					return "The console has no network yet, so it made its own. Its password is %s. A phone on it has no internet for now." % \
						_remote.hotspot.password
				return "Or type %s:%d into the phone's browser. Once the console is on your Wi-Fi, its own network goes." % \
					[_remote.hotspot.address, _remote.PORT]
			if _remote.address().is_empty():
				return "Phones reach the console through your router. The code to scan shows here once the cable is in. Then Menu, Wi-Fi can join it to your Wi-Fi instead."
			return "Nothing to install. With no camera, type %s into the phone's browser." % \
				_remote.address().trim_prefix("http://")
		PAD:
			return "Xbox, PlayStation, Switch and most PC controllers work by cable. Wireless ones pair in Menu, then Bluetooth controllers."
	return "A game made for phones puts its own controller on your phone as it starts. For this guide again: Menu, then Controllers."


## What has been seen so far: the words, then WAIT, GOOD or BAD.
func status() -> Array:
	var phones: int = _remote.phones()
	var pads := Input.get_connected_joypads()
	match page:
		PHONE:
			if not _remote.listening():
				return ["Something else on the console is using port %d" % _remote.PORT, BAD]
			if not _remote.hotspot.is_empty() and phones == 0:
				if _remote.hotspot_client:
					return ["A phone is on the console's Wi-Fi. Now the code", WAIT]
				return ["The console's own Wi-Fi is up: %s" % _remote.hotspot.ssid, WAIT]
			if not joined.is_empty() and phones == 0 and not _remote.address().is_empty():
				return ["The console is on %s. Put your phone back on it, then scan" % joined, GOOD]
			if _remote.address().is_empty():
				return ["Not on a network yet", WAIT]
			if phones == 0:
				return ["Waiting for a phone", WAIT]
			return [_count(phones, "phone") + " connected", GOOD]
		PAD:
			if pads.is_empty():
				return ["No controller yet. Phones alone are enough", WAIT]
			for pad in pads:
				if _proved.has(pad):
					if not Input.is_joy_known(pad):
						return ["%s works, but its buttons may be mixed up. Any of its buttons sets them up" % Input.get_joy_name(pad), BAD]
					return ["%s works" % Input.get_joy_name(pad), GOOD]
			return ["Found %s. Press a button on it" % Input.get_joy_name(pads[0]), WAIT]
	return connected(phones, pads.size())


## What there is to press with: the phones on the menu's page and the controllers
## plugged in, as a status. The Update screen says it too, under its code.
static func connected(phones: int, pads: int) -> Array:
	if phones == 0 and pads == 0:
		return ["No phone or controller connected yet", WAIT]
	var have := PackedStringArray()
	if phones > 0:
		have.append(_count(phones, "phone"))
	if pads > 0:
		have.append(_count(pads, "controller"))
	return [" and ".join(have) + " connected", GOOD]


## What a phone that is the remote says above its keys: a heading, then a line.
func phone_words() -> Array:
	match page:
		PHONE:
			return ["This phone is a controller", "Press OK to carry on."]
		PAD:
			return ["Game controllers", "Press OK to carry on."]
	return ["Ready to play", "OK opens the games."]


static func _count(many: int, thing: String) -> String:
	return "1 %s" % thing if many == 1 else "%d %ss" % [many, thing]
