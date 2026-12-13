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

## Where a console with no network is on the way to one, on the phone's page. A new
## console with no cable takes four steps, and the page's title counts them, so that
## nobody is left wondering whether the code on the TV is the one they have scanned:
## its own Wi-Fi comes up (SOON), a phone joins it from the first code (JOIN), opens
## the menu's page from the second (OPEN), chooses the home network there (CHOOSE),
## and follows the console onto it with a last code (FOLLOW). Then the page says it
## worked, and that OK opens the games (DONE): without that the page went back to what
## it says on any console with a network, three more things to do, and its first owner
## could not tell that the four steps were over (5 Dec 2026). NONE on a console that
## has a network that is not its own, or that can raise none.
const NONE := 0
const SOON := 1
const JOIN := 2
const OPEN := 3
const CHOOSE := 4
const FOLLOW := 5
const DONE := 6
const SETUP_STEPS := 4

## The page showing.
var page := PHONE
## True when the guide came up by itself, on a new console.
var first_run := false
## The network the console joined from its own (the setup hotspot), whose phones were
## left behind: the guide tells them to follow it.
var joined := ""
## What went wrong with a join from the console's own Wi-Fi ("Wrong password for
## Elmwood"), which is back up for another go: said under the code that joins it.
var failed := ""

var _remote: RefCounted  # remote.gd
var _followed := false  # a phone has followed the console onto `joined`: the steps are over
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
			if page == PAGES - 1 or accept_does() == "games":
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

## Which step of setting up a console with no network the phone's page is at.
func setup_step() -> int:
	if not _remote.listening():
		return NONE
	if not _remote.hotspot.is_empty():
		if _remote.phones() > 0:
			return CHOOSE
		return OPEN if _remote.hotspot_client else JOIN
	if _remote.address().is_empty():
		return SOON if _remote.own_wifi_coming else NONE
	if not joined.is_empty():
		# Kept once seen: a phone that locks a moment later is not sent to scan again.
		if _remote.phones() > 0:
			_followed = true
		return DONE if _followed else FOLLOW
	return NONE


func title() -> String:
	match page:
		PHONE:
			match setup_step():
				JOIN:
					return "Step 1 of %d: scan to join Wi-Fi" % SETUP_STEPS
				OPEN:
					return "Step 2 of %d: scan the new code" % SETUP_STEPS
				CHOOSE:
					return "Step 3 of %d: choose your Wi-Fi" % SETUP_STEPS
				FOLLOW:
					return "Step 4 of %d: scan one last time" % SETUP_STEPS
				DONE:
					return "You are connected"
			return "Your phone is the controller"
		PAD:
			return "Got a game controller?"
	return "Ready to play"


## What OK does on this page, where it is not the next page: "wifi" (the Wi-Fi screen,
## once a phone on the console's own Wi-Fi has the menu's page), "games" (the guide is
## over and the games open, once the four steps are done), or "".
func accept_does() -> String:
	if page == PHONE:
		match setup_step():
			CHOOSE:
				return "wifi"
			DONE:
				return "games"
	return ""


## What goes in the square beside the steps: "code" (the address as a QR code), "join"
## (the console's own Wi-Fi as one), "soon", "no network" or "port in use" (an empty
## frame saying so), "done" (a tick: the four steps are over, and there is nothing
## left to scan), "pad" or "console".
func picture() -> String:
	match page:
		PHONE:
			return "done" if setup_step() == DONE else _remote.code_kind()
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
			match setup_step():
				SOON:
					return [
						"Have your phone at hand",
						"A code for its camera shows here in a moment",
					]
				JOIN:
					return [
						"Point your phone's camera at the code",
						"Join the Wi-Fi it offers: %s" % _remote.hotspot.ssid,
						"Look back here: a second code takes its place",
					]
				OPEN:
					return [
						"This code is new: point the camera at it again",
						"Tap the link that comes up",
					]
				CHOOSE:
					return [
						"Press OK on your phone",
						"Choose your home Wi-Fi from the list",
						"Type its password on the phone",
					]
				FOLLOW:
					return [
						"Put your phone back on %s, if it has not gone by itself" % joined,
						"Point its camera at this code",
						"Tap the link that comes up",
					]
				DONE:
					return ["Press %s to open the games" % accept]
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
			match setup_step():
				SOON:
					return "The console is making a Wi-Fi network of its own, for your phone to join. Nothing to install."
				JOIN:
					return "The console has no network yet, so it made its own. Its password is %s. A phone on it has no internet for now." % \
						_remote.hotspot.password
				OPEN:
					return "Your phone is on the console's Wi-Fi. This second code opens the controller in its browser. Or type %s:%d there." % \
						[_remote.hotspot.address, _remote.PORT]
				CHOOSE:
					return "The console then leaves its own Wi-Fi for yours, and shows one last code here for your phone."
				FOLLOW:
					return "The console's own Wi-Fi has gone, now that it is on yours. With no camera, type %s into the phone's browser." % \
						_remote.address().trim_prefix("http://")
				DONE:
					return "It worked: the console is on %s, and your phone is its controller. Other players' phones join from the code in the corner of the games." % joined
			if _remote.address().is_empty():
				if _remote.no_radio:
					return "This console has no Wi-Fi of its own, so phones reach it through your router. The code to scan shows here once the cable is in."
				return "This console's own Wi-Fi could not start, so phones reach it through your router. The code to scan shows here once the cable is in."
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
			match setup_step():
				SOON:
					return ["Getting the console's Wi-Fi ready", WAIT]
				JOIN:
					if not failed.is_empty():
						return ["%s. Scan to try again" % failed, BAD]
					return ["Waiting for a phone to join %s" % _remote.hotspot.ssid, WAIT]
				OPEN:
					return ["A phone joined the console's Wi-Fi. Now the new code", GOOD]
				FOLLOW:
					return ["The console is on %s" % joined, GOOD]
				DONE:
					if phones == 0:  # it followed, and has locked or gone since
						return ["The console is on %s" % joined, GOOD]
					return ["%s connected, on %s" % [_count(phones, "phone"), joined], GOOD]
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
			match setup_step():
				CHOOSE:
					return ["Step 3 of %d: choose your Wi-Fi" % SETUP_STEPS, "Press OK for the list of networks."]
				DONE:
					return ["You are connected", "Press OK to open the games."]
			return ["This phone is a controller", "Press OK to carry on."]
		PAD:
			return ["Game controllers", "Press OK to carry on."]
	return ["Ready to play", "OK opens the games."]


static func _count(many: int, thing: String) -> String:
	return "1 %s" % thing if many == 1 else "%d %ss" % [many, thing]
