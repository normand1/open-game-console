#!/bin/sh
# YouTube Kids on the TV: its own site, in the console's browser (../browser.sh).
#
# YouTube has no page for TVs for it any more: https://www.youtube.com/tv/kids says
# "YouTube Kids has moved", into the YouTube app's profiles (seen 7 Dec 2026). So this
# is the site made for computers, worked with a pointer: a phone's touchpad first
# (game.json's "mouse"), and its keyboard. On the pages that set it up, Tab and Enter
# work it too (X and A on a gamepad), and the arrows do nothing. A parent sets it up
# once: the site asks the year they were born, and offers a sign-in. The browser keeps
# what they chose, in this service's own profile.
#
# The page is kept to YouTube Kids and Google's sign-in (the hosts after the address).
# Its one link out, "Learn more", opens YouTube's own site, from which the whole of
# YouTube is a click away: on a console set for children, YouTube is what is left out.
exec sh ../browser.sh youtube-kids "https://www.youtubekids.com/" \
  youtubekids.com accounts.google.com accounts.youtube.com
