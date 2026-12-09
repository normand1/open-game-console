#!/bin/sh
# YouTube on the TV: its own page for TVs, in the console's browser (../browser.sh).
# The page is worked with the arrows, OK and Back, which game.json gives a phone's
# gamepad and a controller as keys, and plays and seeks with Space, J and L: phones
# open on a remote with them all (../../gamepads/youtube.json). It signs in from a
# phone, with a code the page shows, or plays as a guest.
exec sh ../browser.sh youtube "https://www.youtube.com/tv"
