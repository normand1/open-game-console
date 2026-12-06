#!/bin/sh
# YouTube on the TV: its own page for TVs, in the console's browser (../browser.sh).
# The page is worked with the arrows, OK and Back, which game.json gives a phone's
# gamepad and a controller as keys. It signs in from a phone, with a code the page
# shows, or plays as a guest.
exec sh ../browser.sh youtube "https://www.youtube.com/tv"
