# Game console

A Raspberry Pi 4 behind a TV that boots straight into a game menu. It ships with no
controller: each player's phone is one. This file is what a game needs to run well on
it. Wizard Siege is the first game on it, and the worked example for every rule here.

## Where things are

- `menu/`: the console's own software. [menu/README.md](menu/README.md) covers adding a
  game (a folder in `~/games` with a `game.json`), the menu's controls, the games
  list's row of cartridges in 3D (favourites, a search, the console's own apps, and a
  button that opens Get Games on the page of a game it installed), the list's other
  look, chosen on the Screen screen: a game shop in 3D, walked into from the street,
  each game a box on its shelf (`menu/pi/launcher/shop.gd`; the owner asked for it on
  9 Dec 2026, and [The game shop](menu/README.md#the-game-shop) has what it costs on a
  Pi 5 and that no Pi 4 has drawn it), its second row
  for streaming services (YouTube, on a video tape, played on its page for TVs in a
  browser the menu fetches the first time, Steam Link, Valve's app for playing a
  computer's Steam games, fetched the same way, and Spawn, whose games a Mac draws
  and the console plays, below under `desktop/`: `menu/pi/streaming/`, and
  [Streaming services](menu/README.md#streaming-services) for what is unchecked,
  which for YouTube is everything on a Pi, and for Spawn anybody playing it), the
  controller guide a new console starts with, the question after it whether children
  will use the console ([For children](menu/README.md#for-children): yes until answered,
  and then YouTube Kids stands in for YouTube and Get Games' Internet Archive is
  closed; the owner asked for it on 7 Dec 2026), the phone remote, the gamepad it serves phones for
  a game that has no page of its own, the Wi-Fi screen, the Theme screen (the
  console's colours, which its phone pages and Get Games follow), the screen savers
  the resting menu can show, a power button on header pins 5 and 6 (shut-down on a Pi 4,
  a standby switch on either: a Pi 5 cannot be started from them), deploying, and
  pressing keys and taking screenshots over SSH. [Updates](menu/README.md#updates) has
  how a release is made (the Release action on GitHub, `.github/workflows/release.yml`,
  from `menu/pi/VERSION` on main), who signs it, and the look for a newer one that a
  console makes each time it starts, asking before it fetches.
  [Releasing](#releasing), below, has the steps Claude runs to make one. It also covers the opening run before the logo: how its
  pictures and sounds are made
  ([Change how it looks](menu/README.md#change-how-it-looks)), how to record it on the
  Mac ([Check it without standing at the TV](menu/README.md#check-it-without-standing-at-the-tv)),
  and what it costs on the Pi ([Known limits](menu/README.md#known-limits)).
  [menu/docs/opening.mp4](menu/docs/opening.mp4) is that recording, with sound. The
  README's pictures are in `menu/docs/`.
- `gen-images/`: the eight paintings the menu's opening run is made from
  (`menu/art/opening/` turns them into `menu/pi/launcher/opening/`). Three models from
  Hugging Face cut them up: [SAM](https://huggingface.co/facebook/sam-vit-large) for the
  hand and gun,
  [Depth Anything V2](https://huggingface.co/depth-anything/Depth-Anything-V2-Large-hf)
  for the layers by distance, and
  [Stable Diffusion XL's inpainting model](https://huggingface.co/diffusers/stable-diffusion-xl-1.0-inpainting-0.1)
  to paint what each layer hides. `gen-images/villages/` holds four painted villages:
  Willowbend is the Town screen saver's, painted in each season (`willowbend-spring.jpg`
  and so on, the same village to the pixel), and `willowbend-sprites/` the painted villagers
  its people are cut from (`menu/art/town/folk.py`; [Screen savers](menu/README.md#screen-savers)
  has how it plays and what it costs, and [Changing Town](menu/README.md#changing-town)
  what to know before changing it).
- The motion library (Open Game Console Motion): `~/open-game-console-motion`, a repo
  of its own. What a game played with the hands is made with. It has the tracker
  (`console-motion`, a program a console keeps one copy of, in `~/console-motion`: the
  library's `deploy.sh` puts it there, and so does Get Games' Motion Tracking source,
  the first time a game from it is installed),
  and a Godot addon a game copies in (`addons/console_motion/`): the tracker's frames,
  the camera's picture, fast hands followed between sightings, a square to hold in
  place of a button, pinches, and scripted hands for testing. Read its README before
  making a game with the camera: the least a game does, the tracker's options, the
  tools for working with no camera, what was measured and what is unchecked.
  `tools/add_to_game.sh` copies the addon into a game, and `deploy.sh` puts the
  tracker on a Pi.
- `motion-tracking/`: a test of the camera, made with that library. It puts a box on
  each hand the camera sees. Its second mode stretches strings between two pinches, to
  flick and play: `pi/app/strings.gd` is the pattern for reading a flick from a hand's
  21 points. Its [README](motion-tracking/README.md) has what was measured and what is
  unchecked.
- Punch Quarry: `~/punch-quarry`, a repo of its own. The first game played with the
  hands: smash the blocks that close in round your picture. Its README has how it is
  made and measured. It is made with the motion library too.
- Elbow Room: `~/elbow-room`, a repo of its own. A party game for two players at once,
  side by side in front of the camera, in a run of mini-games. It is the pattern for
  following two players (`pi/app/players.gd`), for a menu worked by hands
  (`choices.gd`), and for rules that run with no screen (`--sim`). Its mini-games are
  picked with a gamepad, or a phone as one, from a scrolling row of cards with a
  picture and a name each: the owner asked for that in place of a menu held by hand
  (29 Nov 2026). `picker.gd` and `_held` in `main.gd` are the pattern for a screen
  worked by the console's gamepad in a game played with the camera, and for saying
  how to get one when there is none (a code for a phone's camera). No person has
  played it yet: its README has what was measured and what is unchecked, and its
  `PLAN.md` where it stands.
- Spark Parade: `~/spark-parade`, a repo of its own. A game played to music: notes fly
  out to the player's reach, and each is swiped with the hand of its colour, the way
  it points, on the beat. It is the pattern for keeping time with a song
  (`pi/app/sound.gd`'s `song_time()`, and `lag` and `lean` in `game.gd`), for placing
  things round a player by their own shoulders, and for songs and their notes made by
  one script (`dev/make_songs.py`). No person has played it yet: its README has what
  was measured and what is unchecked.
- The Hollow Bell: `~/the-hollow-bell`, a repo of its own. A chapter of Wizard Siege
  seen from Caradoc's eyes, that walks itself. An arm held in a place for two seconds,
  out to the side or up, takes that place's rune in hand, and the rune stays in hand
  until another is chosen. Both hands brought together aim: a mark on the screen goes
  where they point, placed from the player's own shoulders, and the rune in hand is
  cast there a third of a second after the hands meet and every 0.6 s while they stay
  together. A cast strikes the foe the mark is on, or nothing. Both hands up, apart,
  raise the ward. The owner asked for the pose held two seconds and the two hands
  pointed together on 6 Dec 2026, in place of a sign traced after each pose; the
  charge's levels and the fusions of before are cast from the keyboard only since.
  It has two chapters: the keep, and the Greywood, a wood with
  falls 118 metres tall at the end of the trail. It is the pattern for reading held
  poses from a player's figure (`game/poses.gd`), for a choice made by holding a pose
  through a count the screen shows, for aiming with two hands held together
  (`joined()` and `aim_share()` there, and `pairs` in `game/arms.gd`: such hands hide
  each other, below), for showing the player their own figure with the places
  round it, for a clip of a person in each pose made from one photo
  (`tools/make_poses_clip.py`), for a wood
  of thousands of billboards drawn in a few MultiMeshes (`game/forest.gd`,
  `game/plants.gdshader`), and for pixel-art trees, rocks and tiles drawn from numbers
  (`tools/make_forest_art.py`). The owner has played the held poses on the TV, when
  they cast by themselves, and the signs that came after, in the keep
  (29 Nov 2026, on a Pi 5 with its ribbon camera: 58 to 60 frames
  a second beside 30 looks); nobody has played the count of two seconds, the aim
  or the Greywood, and the Greywood's frame rate on the TV is not
  measured. Its README has what was measured, and the ways of casting that were
  tried and dropped.
- Grain Garden: `~/grain-garden`, a repo of its own. A box of falling sand played with
  the hands: a pinch pours what a hand holds, an open hand is solid in the world (it
  catches, carries and pushes), and a hand kept on a square along the top takes that
  square's thing. Its world is a GDExtension in plain C (`native/grain.c`, built for
  the console, a PC and a Mac by `native/build.sh` with `zig cc`, and kept built in
  the repo). It is the pattern for work too heavy for GDScript beside the tracker,
  for a native library in a project never opened in the editor (`world.gd` loads it
  as the game starts and calls it by its methods' names: a script cannot name its
  class), for hands followed by their fingers as solid shapes (`hands.gd`), and for
  the camera's picture as a backdrop in the art's own colours (`garden.gdshader`).
  No person has played it, and it has run on no Pi 4 and no TV: its README has what
  was measured (a Pi 5, off-screen) and what is unchecked.
- Brilliant Cut: `~/brilliant-cut`, a repo of its own. Precious stones are tossed up
  in front of the player, turning in 3D, and a hand swiped through one cuts it into
  sections that fall apart along the line the hand took (the owner's ask, 7 Dec 2026).
  It is the pattern for solids cut as the game runs (`pi/app/solid.gd`: a convex solid
  as a list of flat faces, split by a plane in a fraction of a millisecond on the Mac,
  and `dev/check_solid.gd`, which checks every piece is closed), for 3D things over
  the camera's picture (`stage.gd`: an orthographic camera, a pixel to a unit, with
  the picture as a backdrop), for a faceted look worked out at the corners and not
  for each pixel (`gem.gdshader`), and for a menu whose choices are things to strike.
  `dev/scripted_tracker.py` plays a person in the tracker's own protocol, hands held
  up and all, with no camera and no models. No person has played it, and it has run
  on no Pi at all: its README has what was seen on the Mac and what is unchecked.
- Maestro Meadow: `~/maestro-meadow`, a repo of its own. A conducting game for
  children (the owner's ask, 7 Dec 2026): a band of five animals naps round the
  player's picture, each at a place measured from the player's own shoulders, and a
  wave at one wakes it to play its part of the song, or sends it back to sleep. Four
  songs, five instruments each. It is the pattern for music whose parts are turned
  on and off as it plays (`pi/app/sound.gd`: five files of one length, started
  together with the mixer held and never stopped, so that a part that rests is only
  turned down), for songs written as notes and played by instruments made of waves,
  with a check that reads the files back (`dev/make_songs.py`, `dev/check_songs.py`),
  for a cue read from a hand that stays or turns back, and not from one that passes
  (`sight()` in `pi/app/game.gd`), and for cartoon characters drawn by a script
  (`dev/make_art.py`). No person has played it and nobody has heard it: its README
  has what was measured (a Pi 5, off-screen) and what is unchecked.
- Giant's Keep: `~/giants-keep`, a repo of its own. A castle stands at the left of
  the player's picture and small stick monsters run at it (the owner's ask,
  7 Dec 2026): a hand brought down on one squashes it, one swing ending one monster,
  any other fast hand only shoves it over, a slow hand that stays on one picks it
  up, and a swing throws it at the others. Coins buy walls and weapons between
  levels, the weapons fire by themselves, a hand kept on one lets off its barrage.
  It is played on easy, medium, hard or impossible, chosen by a hand kept on a card,
  with a board of the ten best games for each. It is the pattern for
  telling a blow from a grab with no grip to read (by the hand's speed: `sight()` in
  `pi/app/game.gd`), for a throw let go at the top of a swing (`_swing()`), for
  framing the camera's picture on the player so that the ground and the cards are
  within their reach (`_frame_picture()` in `main.gd`), for a shop of cards to keep
  a hand on, for a board signed a letter at a time (`scores.gd`, and `_letters()` in
  `main.gd`), for modes that are a few numbers each on one road of levels (`MODE`
  and `threat_at()` in `game.gd`), and for setting how hard a game is with nobody at
  the camera: whole games with no screen by a stand-in of a chosen skill, many at
  once, with players who do not aim among them and any of the rules' numbers changed
  for a run (`--sim`, `standin.gd`, `dev/balance.py`). The owner played its first
  version on the TV (7 Dec 2026, ten levels, the castle untouched until the tenth)
  and found it much too easy, with too many coins: on those rules a swing ended
  every monster on its path, and a stand-in that only swept its arms about never
  lost. The blows, coins, prices, levels and modes since are unplayed: its README
  has what the games with no screen showed, what was measured (a Pi 5, off-screen:
  62 frames a second) and what is unchecked, how hard each mode is among them.
- Muddle Green: `~/muddle-green`, a repo of its own. Crazy golf for two, taking turns
  in front of the camera, in 3D: seven holes through a village of wizards, cows,
  chickens, pigs, a dog and a cat, the last in through the castle's gates (the owner's
  ask, 7 Dec 2026). An arm held out to the side turns the aim, all the way round;
  both hands held above the head set the stroke's strength by how far apart they are,
  and bringing them down makes it. Each player makes a golfer first, with a phone as
  a gamepad: the owner found poses too complex for that menu, the same day. It is the
  pattern for a game two players take by turns at one camera (`tracker.let_go()` as
  each is called, and both hands up as "go on" on every screen: `_hands_up()` in
  `pi/app/main.gd`), for a measure read from the distance between two hands
  (`pi/app/poses.gd`: taken from before the hands began to fall, and acted on only
  once a hand is seen down), for a menu in a camera game worked from the console's
  gamepad with the code for a phone on the screen (`_create()`, and `hud.gd`), for a
  3D village built from numbers as the game starts (`village.gd`, `shapes.gd`:
  34,370 triangles, unlit, lit at the corners), for rules that run with no screen
  (`course.gd`, `--sim`), and for a made-up body that plays the whole game through
  the tracker's own types (`actor.gd`, `--standin`), and for the player's own
  figure on the screen with each pose's place drawn from the rule that reads it
  (`out_shape()` in `poses.gd`, `_mirror()` in `hud.gd`). The owner played it once
  on the TV (7 Dec 2026) and found two faults: a hand inside the square drawn for an
  arm out was not read as out, the square being drawn wider than its rule, and the
  aim turned much too fast. Both are mended and unplayed since: its README has
  them, what was measured (a Pi 5, off-screen: 62 frames a second) and what is
  unchecked, hands close together overhead through the real tracker among them.
- Spiralwood (a working title): `~/spiralwood`, a repo of its own. A turn-based
  strategy game for four wizards with hands of cards, for iOS and for the console
  from one project (the owner's design and ask, 7 Dec 2026). On the console the TV
  keeps the map and each phone is its player's hand and controls; on a phone or a
  tablet everything is on its screen. It is the pattern for a game whose phones hold
  what the TV must not show (`game/net/couch.gd`: each phone is sent only its own
  hand, and presses count only on its own turn), for one set of presses fed by a
  phone, a finger, a gamepad and a keyboard alike (`game/play/turn_control.gd`), for
  rules with no screen that the computer's players and the tests both drive
  (`game/core/`, `tests/sim.gd`), for a page tried in Chromium and WebKit as two
  phones (`tools/try_phones.py`), for card faces made from two drawn frames
  (`tools/make_cards.py`), for cards handled as cards under a finger
  (`game/view/hand_view.gd`: picked up, bent in upright strips and sprung flat,
  carried to the table to play or to a discard pile to throw away, and held up as
  large as the screen on a tap), for a view a pinch and a drag move, beside one
  finger that plays (`game/play/play.gd`'s `_gui_input`, and the camera in
  `game/view/table.gd`), for a move proposed by a touch, drawn as a path, and made
  only when approved (`route` in `game/play/turn_control.gd`, `_draw_route()` in
  `table.gd`), and for scripted fingers that check all of it with nobody at the
  screen (`--do` in `game/main.gd`). The owner played its first build on their
  iPhone (7 Dec 2026) and asked for those, for the computer's turns to take no
  time, and for a rival's health and crystals to be off the screen; then, of the
  build with them, that the cards stood too close to the bottom of the phone (a
  hand stands on the safe area's bottom line, not on the glass: a phone's home bar
  and its edge swipes are below it). All built the same evening, on that phone and
  on the Pi 5; asked how the last build plays in the hand, the owner answered
  that it feels right (8 Dec 2026). The console's page carries cards the
  same way since: it is the pattern for things picked up and carried on a phone's
  page with pointer events (`game/pad/index.html`: one capture on the stage, a
  finger's place turned into the page's own when the phone is upright, a card that
  must travel before a zone takes it, a hand laid out inside the room a notch
  takes), for a TV's view that goes to whoever's turn it is and is stepped from
  their phone (`zoom_step()` in `table.gd`), and for a phone page played in iOS
  Safari itself, in a simulator, with real touches (`tools/try_safari.sh`: below,
  under On this Mac). No real phone has opened that page: its README has what was
  checked (a Mac, an iPhone simulator's Safari, and a Pi 5 started from the menu
  on its own screen with a browser as its phone: 60 frames a second) and what is
  not, and its `docs/RULES.md` which rules were in the design and which were
  filled in. The owner found too few cards in it (8 Dec 2026), and 14 kinds became
  49 the same day: six more creatures, thirteen spells any wizard can learn, four
  of each wizard's own, and a painting for each in every deck it is in. It is the
  pattern for a deck that grows through a match from a book of three offers bought
  with crystals (`book_page()` and `learn()` in `game/core/match.gd`: the same book
  for the same seed, and each phone sent only its own), for card pictures painted
  by a model inside a drawn frame (`tools/make_cards.py`: its README has the three
  things that went wrong, a prompt cut at 77 tokens among them), and for setting
  cards' numbers with nobody playing: whole matches between the computer's wizards
  with the wizards moved round the corners (`tests/sim.gd --rotate`, and `--with`
  to try a number before it is written), 1,600 at a time, since one run does not
  tell a lead under three points in a hundred. Nobody has played with the new
  cards: its README has what the matches showed and which choices were filled in.
- Block Blaster: the owner's iPhone game, a first-person blaster on a block island, in a
  repo of its own. On the TV (`--couch --lite`) up to four phones play it in split
  screen. It is the pattern for a 3D game on the Pi, and for 3D split screen (a
  SubViewport for each pane, looking into one world). Its `docs/CONSOLE.md` has what was
  measured and what is unchecked. No real phone has played it yet.
- `case/`: the printed cases, for a Bambu Lab P2S. Each is drawn by one build123d
  script (`uv run` it to remake the files), and its README has the print plates, how
  each part lies on the bed, the hardware, assembly, wiring and the parameters.
  - Arcade Wedge (with the camera): its README is the folder's own,
    [case/README.md](case/README.md), and its files are in `case/arcade_wedge/`. The
    one that has been printed. Both of its fan clips snapped as the fan went in:
    [Fan](case/README.md#fan) has why, and the arms drawn since, which are not printed
    yet: [Try it before printing the shell](case/README.md#try-it-before-printing-the-shell).
    Its base and shell are drawn for a Pi 4 and for a Pi 5, and the Pi 5's are not
    printed: [What has been checked for the Pi 5](case/README.md#what-has-been-checked-for-the-pi-5).
  - 16-Bit Mini (with or without the camera):
    [case/16bit_mini/README.md](case/16bit_mini/README.md). Not printed:
    [What has been checked](case/16bit_mini/README.md#what-has-been-checked).
  - Midnight Grimoire (a spell book, no camera):
    [case/grimoire/README.md](case/grimoire/README.md). Not printed:
    [What has been checked](case/grimoire/README.md#what-has-been-checked).
  - Fossil Rib Cage (a skeleton over a purple body, no camera):
    [case/ribcage/README.md](case/ribcage/README.md). Its shell and its cage each
    failed their first print, and the fix to the cage is not printed yet. Read
    [What has been checked](case/ribcage/README.md#what-has-been-checked) before
    drawing another case: a part has to start on the bed as one piece, and nothing
    may lean for long while it stands alone. The slicer warns of neither.
    [Printing](case/ribcage/README.md#printing) has why the shell prints upside-down.
  - Cat Nap (a white cat asleep on a purple quilted cushion, no camera, no power
    button): [case/catnap/README.md](case/catnap/README.md). Not printed:
    [What has been checked](case/catnap/README.md#what-has-been-checked). Its cat and
    star are meshes made from blended rounded shapes, not solids, so they are in its
    STL and 3MF files but not its STEP file. It is its concept picture seen in a
    mirror, so the cables leave behind the cat:
    [What differs](case/catnap/README.md#what-differs-from-the-concept-picture).
  - Moonbell Cottage (a white cottage with a purple shingle roof, no camera):
    [case/cottage/README.md](case/cottage/README.md). Not printed:
    [What has been checked](case/cottage/README.md#what-has-been-checked). Seven parts
    in five colours. Its walls print upside-down and its roof on end:
    [Printing](case/cottage/README.md#printing) has why, and why the gables are a
    separate block. Its moon is a mesh, so it is not in its STEP file. It too is its
    concept picture seen in a mirror:
    [What differs](case/cottage/README.md#what-differs-from-the-concept-picture).
  - Penguin Mug (a round black mug with a penguin's face and a blue handle, no
    camera): [case/penguin/README.md](case/penguin/README.md). Not printed:
    [What has been checked](case/penguin/README.md#what-has-been-checked). Eight parts
    in four colours. It is round, so the Pi's sockets are in two recesses up to
    27 mm deep: [Check before printing](case/penguin/README.md#check-before-printing).
    Its beak is a mesh, so it is not in its STEP file. Not a mirror image:
    [What differs](case/penguin/README.md#what-differs-from-the-concept-picture).
  - Star Dart (a purple dart with cream stripes, a gold flash and a blue button, no
    camera): [case/dart/README.md](case/dart/README.md). Not printed:
    [What has been checked](case/dart/README.md#what-has-been-checked). Twelve parts
    in five colours, all solids. Its nose prints upside-down and tipped, its sloped
    top flat on the bed: [Printing](case/dart/README.md#printing). Its blue cap rests
    on the real button's plunger, so measure the button before printing the cap:
    [Check before printing](case/dart/README.md#check-before-printing). It too is its
    concept picture seen in a mirror:
    [What differs](case/dart/README.md#what-differs-from-the-concept-picture).
  - Open Loop (two hoops of cream tube on a tray, the Pi upright on a pegboard in the
    open, no camera): [case/loop/README.md](case/loop/README.md). Not printed:
    [What has been checked](case/loop/README.md#what-has-been-checked). Eleven parts
    in three colours, all solids. Nothing covers the Pi, so every socket and the
    microSD card are reached with the case assembled. Its hoops print lying on a flat
    along their backs, two to a plate with a leg of each inside the other:
    [Printing](case/loop/README.md#printing). Four of its screws are 41 mm down a
    hole: [Hardware](case/loop/README.md#hardware) has the screwdriver that needs.
    Not a mirror image, and its picture is of a full-size PC case:
    [What differs](case/loop/README.md#what-differs-from-the-concept-picture).
  - Two cases for a Raspberry Pi Zero, the first for that board (the owner's ask,
    9 Dec 2026), with no camera, fan or power button. Neither is printed, no Pi Zero
    has been in either, and nothing of the console's software has been run on one.
    The board's figures are from Raspberry Pi's drawing of the Zero 2 W; how far a
    card stands out past the board is a usual figure, to measure before printing.
    A Zero holds its card by friction, with no spring, so each case has a window in
    its right side large enough to pinch the card's end, which is level with the
    outside of the wall. Both take seven M2.5 × 6 screws, the Pi's own in the other
    cases.
    - 8-Bit Classic Zero (a light grey shell on a black base, a red stripe between
      them, 78 × 44 × 26 mm):
      [case/8bit_classic_zero/README.md](case/8bit_classic_zero/README.md). Four
      parts in three colours. Its board stands on tall posts, above the stripe, so
      every opening is a notch up from the shell's lower edge and the red ring is
      never cut:
      [What has been checked](case/8bit_classic_zero/README.md#what-has-been-checked).
    - Arcade Wedge Zero (the Arcade Wedge made small, 80 × 50 × 34 mm):
      [case/arcade_wedge_zero/README.md](case/arcade_wedge_zero/README.md). Four
      parts in three colours. No screw holds its front: the panel slides into the
      bezel, and the bezel slides 3 mm up the shell's front on rails whose lips run
      in grooves, where the base then keeps it. Nothing like that has been printed
      here: [Check before printing](case/arcade_wedge_zero/README.md#check-before-printing).
    - The website has no page for either: its pages are for a Pi 4 and a Pi 5, and
      say so throughout. Adding a board there is the owner's to ask for.
  - Run a new part through `uv run case/print_check.py <part>.stl` before calling it
    printable: it makes those two checks layer by layer, and marks both parts that
    failed.
  - The website's pages for the cases (`/designs/`: one for each, with its model in
    3D, its pictures and its files to download) are built from this folder by the
    website's repo, `~/Open Game Console Web`: `npm run designs` there after a case
    changes or one is added, then deploy. A page reads the opening lines and the
    Printing and Hardware tables of the case's README, so keep their shape. A new
    case, or a case newly drawn for a Pi 5, also goes in that repo's
    `scripts/designs/catalog.py` and `export.sh`: until then its Pi 5 version shows
    as "coming soon".
- `phone-cover/`: Pad Cover, a printed front for an iPhone 17 Pro that makes the Super
  Nintendo gamepad a pad with real buttons. Each printed button hangs on thin arms and
  carries conductive tape from the finger to a pad that lands on the glass over the
  same button on the page; L and R are hoods over the phone's top edge. It is drawn
  from the page: `measure.py` reads where the buttons are (WebKit, at the phone's
  size) into `targets.json`, and `pad_cover.py` draws the part from that. So the
  layout and the cover go together: the menu's tests fail when the controls of
  `menu/pi/gamepads/rom-snes.json` differ from the ones the cover was drawn for.
  Read its [README](phone-cover/README.md) before moving a control of that layout or
  changing how the gamepad page sizes a custom gamepad (`#area`, `--u`, the strip):
  [Drawing it again](phone-cover/README.md#drawing-it-again). Not printed, and drawn
  with no phone at hand:
  [What has been checked](phone-cover/README.md#what-has-been-checked).
- `os-image/`: the SD card image. `os-image/build.sh` makes it from this repo with
  pi-gen in Docker, on GitHub by the Image action (pi-gen under four minutes) or on
  this Mac (about half an hour): Raspberry Pi OS Lite with the
  menu, Godot, Get Games, butler and its runtimes, SDL2 for games that link it, and no
  key, network, sign-in or `guide-seen`. `build.sh --dev` adds this Mac's SSH key and turns SSH on. Its
  [README](os-image/README.md) has the parts it fetches into `os-image/parts/`
  (Godot, Box64 from this repo's release `box64-0.4.4-rpi4`, and the Mesa it holds),
  the packages, and what is on the image and what is left off.
  - Mesa is held at 26.2.7 on the image. pi-gen takes whatever Raspberry Pi's
    archive has on the day, and with 26.2.8 the menu closed as it started, over and
    over, on a Pi 5 (5 Dec 2026). Read
    [Mesa is held at 26.2.7](os-image/README.md#mesa-is-held-at-2627) before
    changing a graphics package or letting go of the hold: what the menu said is not
    known, nor whether a Pi 4 is caught.
  - `check.sh` checks an image, and `build.sh` runs it at the end. `list.sh` lists a
    path on an image, since the Mac cannot read ext4. `try-menu.sh` starts the menu
    from an image in a container, on a screen in memory drawn by the processor: it
    tells whether an image's system has what the menu needs to start, and nothing of
    the board.
  - A built image is published to download, in a release of its own (`image-0.3.8`
    holds `open-game-console-0.3.8.img.xz`), and the website's `/install` page offers
    it. Such a release, like a part's, is made with `--latest=false`: a console looks
    for an update at the latest release, which has to be a version's. The Image
    action (`.github/workflows/image.yml`) builds, checks and publishes one on one of
    GitHub's arm64 machines, so that a build takes nothing of this Mac: the owner
    asked for that on 6 Dec 2026. Every image up to 0.3.8 was built on this Mac.
    [The published image](os-image/README.md#the-published-image) has how one is made,
    and [Releasing](#releasing) the steps Claude runs.
  - Only Get Games is on it. Its owner has started one Pi from the first published
    image, `image-0.3.4` (reported 5 Dec 2026), and it has no SSH to look at that Pi
    over:
    [What has and has not been checked](os-image/README.md#what-has-and-has-not-been-checked)
    has what went wrong on that first start, and what dev images on the same Pi, a
    Pi 5, showed later that day. No Pi has been started from a later image yet, and
    none from any image on a Pi 4. Its first boot
    names the Pi `open-game-console`; the dev Pi is still `wizardbox`, which the deploy
    scripts and the notes below use. The old `open-game-console-lite.img` is plain
    Raspberry Pi OS with first-boot settings and nothing of the console.
  - `pi` may run anything as root with no password, on the image (pi-gen's
    `010_pi-nopasswd`) as on wizardbox. The console's root helpers have narrow sudoers
    lines of their own, which only guard anything once that rule is gone: an open
    question.
  - `os-image/orangepi5/`: the image for an Orange Pi 5 (the owner asked for a card
    for one on 12 Dec 2026, with the Orange Pi 5's page. The board they have turned
    out the next day to be an Orange Pi 4 Pro: an Allwinner A733 with an Imagination
    BXM-4-64 GPU, a different maker's chip, which starts from no Orange Pi 5 image,
    this one or Orange Pi's own. Nobody here has an Orange Pi 5, and nothing of the
    console has been tried on the 4 Pro). Raspberry Pi OS does not start on
    that board, so `orangepi5/build.sh` makes the image from Armbian's (Debian 13, the
    mainline kernel 6.18, pinned by its sha256 in `os-image/parts/`): it installs the
    console's packages inside it and runs the Raspberry Pi image's own stage scripts,
    in under two minutes. `check.sh --board=orangepi5` checks it. The same console
    files run on both boards, and tell apart the sound cards' names (`CARDS` in
    `session.py`), the boot settings (`setup-pi.sh` writes `/boot/armbianEnv.txt`
    where there is one), where the Wi-Fi country is kept, and a console with no
    Wi-Fi radio, which this board is: it needs a network cable, and the guide says
    so. **No Orange Pi has been started from the image**: it builds, passes its
    checks, and its menu starts from the image's files in a container. Its
    [README](os-image/orangepi5/README.md) has what does not work there (the TV's
    remote and the volume from a phone, ribbon cameras, a power button on the pins)
    and what is unchecked, which is everything on the board: read it before changing
    the image, or taking anything about the board as known. The base and its kernel
    were the session's choice, not the owner's. It is not published, the website
    has no page for it, and Get Games does not know the board: each is the owner's
    to ask for.
  - `os-image/orangepi4pro/`: the image for the owner's Orange Pi 4 Pro, made in
    Docker in three minutes by `orangepi4pro/build.sh --base=ARCHIVE` from Orange
    Pi's own Debian 13, the one system known to start the board (its archive is
    downloaded in a browser).
    [BOARD.md](os-image/orangepi4pro/BOARD.md) is the board itself, by subject, with
    how each fact is known: read it before working on the board, or adding a
    controller, a driver or a renderer there. It has how to tell the board from an
    Orange Pi 5 (a card made for the wrong one shows a red light and nothing else),
    its hardware as read on it (its boot flash is empty, so it starts from its card
    alone), what Orange Pi's image comes with, what its kernel lacks (`uinput`, every
    joystick driver, `hidraw`, `uhid`, tracing), which graphics calls the driver
    answers and which Mesa's software answers in its place, how to work on it over
    SSH, and what nobody has tried. Its graphics driver (Imagination's, closed) draws for
    X11 programs alone, and under cage every program that draws with it crashes, so
    on this board the menu starts on an X server: `/etc/console/display` holds
    `x11`, `menu/pi/start-console.sh` starts `xinit` with `menu/pi/x11-session.sh`,
    and `session.py` tells the two displays apart by `WAYLAND_DISPLAY`. It is the
    pattern for a console on a board whose driver has no Wayland. Orange Pi's kernel
    has no `uinput`, which a phone is made a gamepad through, nor a driver for Xbox
    pads: the build makes both as modules from kernel.org's source. It names
    Debian's own servers for packages, where Orange Pi's image names a mirror at
    Huawei Cloud, and takes Docker off: the owner asked for trusted American
    sources for packages and indexes (13 Dec 2026). The boot loader, the kernel and
    the graphics driver can come from Orange Pi alone. It also turns off what
    Orange Pi's desktop starts and a console does not use (a VPN server that
    listens on the network among them) and Orange Pi's first-start script, which
    starts the SSH server by itself. The owner's board was started from a dev image
    (13 Dec 2026) and set up from a phone: the Internet Archive source turned on,
    Prince of Persia installed and started, the phone its gamepad, Home held to
    leave. That is from the console's log: what the owner saw and heard is not
    written down, and the menu was measured only on a card set up by hand before
    (145 frames a second at 1080p). The driver supports OpenGL ES through EGL
    and Vulkan on X11. Seven PortMaster ports and a DOS game, as Get Games installed
    them, were drawn by the processor (14 Dec 2026: 5.6 to 35 frames a second with
    four to seven cores busy). The image now has `/etc/console/game-env`, what every
    game needs in its environment there, which `session.py` gives a game
    (`board_env()`) and the store's start scripts read (`for_the_console()` and
    `BOARD_DOSBOX` in `store/pi/backend/entries.py`): the same games then drew 30 to
    105. It is the pattern for a board that needs every game steered to its driver,
    and
    [third-party-games](third-party-games/README.md#the-same-ports-and-three-dos-games-on-an-orange-pi-4-pro-2026-12-14)
    has the table, the four ways a game lands on the processor there, and
    `pi/xframes.py`, which counts frames on an X server with no kernel tracing. Its
    [README](os-image/orangepi4pro/README.md) has what was found, what the build
    changes and what still needs a board test, including Wi-Fi, Bluetooth,
    physical controllers and a first boot of the published cards. The
    [0.3.10 release](https://github.com/normand1/open-game-console/releases/tag/orangepi4pro-image-0.3.10)
    has a standard image and one with `--ov5647` for a single ribbon camera on
    CAM1. Both carry the 344 files of the signed software update. Compare a card
    with the release using `os-image/same-as-release.sh --board=orangepi4pro IMAGE ARCHIVE`.
    The Raspberry Pi Image workflow builds a different card. For this board,
    use `orangepi4pro/build.sh` from a clean checkout of the software tag, and
    keep the image release off the latest channel. The Linux itch.io build of
    [A Short Hike](os-image/orangepi4pro/README.md#a-short-hike) uses Vulkan
    through Box64, set by `menu/pi/short_hike.py` for this board alone. The
    website's tested games page has the board's frame rates, in a
    column beside the Pi 5's and the Pi 4's (the owner's ask, 14 Dec 2026), and
    says that its image is not the one on the install page: a game tested on the
    board goes in that column too.
- `third-party-games/`: other people's games, natively or through Box64. Read its
  [README](third-party-games/README.md) before trying a downloaded Linux, x86 or Windows
  game: what ran and how well, how to judge a game from its page, the test steps, and
  fixes by symptom. Its "PortMaster's list" has where to find games to try, and what
  that list does and does not promise.
- `store/`: Get Games, the menu entry that gets games from several sources, kept
  apart: it opens on a choice of them (`store/pi/backend/hub.py` says what a source
  is, for adding another).
  - itch.io: the tested games, through butler, itch.io's own installer, and any other
    game on the player's account with a Linux build, marked as not tested. It shows
    no game to get until somebody has signed in, as GOG does: the owner asked for
    that on 5 Dec 2026, since every install there needs an account. Two things
    it borrows from PortMaster for those: Godot 4.2+ games start on OpenGL ES, and a
    game PortMaster ported gets its key map (`store/index/portmaster-keys.json`).
  - PortMaster: its ready-to-run ARM64 ports, downloaded from its releases. A port
    starts through its own launch script, with a console stand-in for PortMaster's
    control folder (`store/pi/portmaster`), or as its test says.
  - Motion Tracking: the games played with the camera (Punch Quarry, Elbow Room, Spark
    Parade and The Hollow Bell, their publisher shown as David Norman: the owner asked
    for both on 6 Dec 2026), read from lists of games that are RSS feeds (the owner
    asked for that the same day, in place of pins in the index). The console's own
    list is built from `feeds/` (`feeds/build.py`, which also finds each game's newer
    releases on GitHub) and served signed from
    `https://opengameconsole.org/feeds/motion-tracking.xml`, with the store's shipped
    copy (`store/index/motion-tracking.xml`) shown when it cannot be fetched; a phone
    the TV trusts adds other lists by their address. A game's version decides its
    updates: [feeds/README.md](feeds/README.md) is the standard, and has how to
    publish the list. Each game is a zip in a release of the game's own repo, pinned
    in its list by its size and SHA-256. The
    first one installed fetches the hand tracker too (`store/pi/backend/tracker.py`:
    its wheel from the library's release, pinned in the code, then pip at pinned
    versions), told step by step on the phone and the TV: 26 seconds on a Pi 5.
    [Motion Tracking](store/README.md#motion-tracking) has what is checked: all four
    installed from GitHub on a Pi 5 with no screen, and none from the menu on a TV;
    lists and versions on the Mac only.
  - GOG: the player's own GOG.com games that run here, on the console's own ScummVM
    or DOSBox, or a Linux build through Box64. Off until a console's owner turns it
    on: it signs in as GOG Galaxy does, which GOG's terms forbid
    without GOG's leave ([GOG](store/README.md#gog) has why, and what has and has not
    been checked: a real account has signed in, and a DOS game from it played on the TV).
  - Internet Archive: the MS-DOS games of its software library, searched from a phone
    and played in DOSBox. Off until a console's owner turns it on, and closed, turned
    on or not, on a console set for children (`closed_for()` in `main.py`):
    most are under copyright, and the Archive grants access for research
    ([Internet Archive](store/README.md#internet-archive)). Its adult games are left
    out of every list and search, and not installed: the owner asked for that on
    6 Dec 2026. `is_adult()` in `store/pi/backend/archive.py` tells one by the
    Archive's own marks, its tags and words of its title, and the search is asked to
    leave the same games out. Checked against the real Archive from the Mac, on no
    console. Beside its most played it has an A to Z of every game, a letter at a
    time and a hundred games at a time (the owner asked for a directory the same
    day). A to Z is the pattern for a section with choices of its own (`choices`,
    which a phone draws as buttons and the TV's left and right go through) and for a
    list too long to send whole (`total`, `more`, and `filter` "s:200"). Its list of
    8,853 games is fetched when A to Z is first opened and kept a week. Seen on the
    Mac in both browsers and in Godot, on no console.
  - A source that is off is listed as off in Get Games' choice of sources, and turned
    on from a phone the TV's code has trusted, which reads why it is off first. The
    store then runs the source's script (`store/pi/setup-gog.sh`,
    `setup-archive.sh`: Debian's ScummVM, DOSBox and innoextract through `sudo -n`),
    as a console's owner can by hand. A card made from the image has no other way in
    ([A source that is off](store/README.md#a-source-that-is-off): its owner turned
    both on from a phone on a Pi 5 on 5 Dec 2026, GOG in nearly six minutes with
    nothing to say how far it was). The scripts now say each step
    (`@progress N M WORDS`) and have apt say how far it is, and the phone and the TV
    show the step, the thing in hand, and a bar for the step and for the whole: seen
    on the Mac and in a Debian container, not on a Pi.
  - No game from any source is on the OS image: each downloads when a player asks.
  - From a computer: not a source. `store/pi/portal/receiver.py` runs beside the menu
    for as long as the session does (`session.py` keeps it up), on port 4263, and
    takes ROMs (played in RetroArch, fetched the first time one arrives), GOG's
    installers (through the GOG source's own installer, with nobody signed in) and
    games made for the console from a computer that has typed a code off the TV.
    [From a computer](store/README.md#from-a-computer) has the calls, the trust, and
    what is checked: on a Pi 5 on 5 Dec 2026 four Super Nintendo ROMs were sent from
    a Mac, and the two started ran at 60 frames a second and at 50 (a European one,
    its own speed), by scripted presses. The owner started one from a phone and left
    it with Home, half a minute in. No other system has been tried, and none on
    a Pi 4. Phones open on a gamepad with the system's own letters
    (`menu/pi/gamepads/rom-*.json`). `store/dev/try_portal.py` runs it on the Mac.
  Read its [README](store/README.md) before changing how games are found or installed:
  what is checked, the index's fields, the badges, and the tools that run it without
  the TV.
- `desktop/`: what sends games to a console from a computer. The page is the
  console's own (`store/pi/portal/page/`), so a browser is enough: `desktop/mac/` is
  an app round it (one Swift file and a `build.sh`, no Xcode project), and
  `desktop/omarchy/install.sh` makes it one of Omarchy's web apps. The sender for a
  terminal is the console's too (`store/pi/portal/send.py`, served at `/send.py`). Its
  [README](desktop/README.md) has what was tried: the sender and the page against a
  console, the app only when given its address (macOS keeps an app from looking on
  the network until its owner allows it), and the Omarchy script on no Linux at all.
  - `desktop/mac/stream/`: Console Stream, the Mac's half of the streaming row's
    Spawn tape (the owner's ask, 8 Dec 2026: Spawn's games draw with WebGPU, which
    no Pi's browser gives a page). A window on Spawn's site whose picture and sound
    go to a console as HEVC, with the console's keys, mice and gamepads coming back;
    the console's half is `menu/pi/streaming/stream_client.py`, which shows the
    picture in mpv. The two change together (`Wire.swift` has the messages, and a
    test fails when they disagree on the port, the version or the name). It is the pattern for a WKWebView
    that goes on drawing and taking keys behind other windows, for keys and mouse
    events a page trusts with no permission to control the computer, for gamepads
    given to a page by a script, for a console added to a computer by a code on
    its TV, and for reading how late a TV's picture is from a clock drawn in it
    (`probe.html`'s squares, and `grim`). Two things it found that the next such app
    will meet: macOS slows an app none of whose windows can be seen, to 30 frames a
    second at best, so a point of it is kept on the screen and moved while a console
    plays, and a Pi's mpv must draw with OpenGL, since with Vulkan its decoded
    frames are a blue screen. Its
    [README](desktop/mac/stream/README.md) has how it works and what was seen: on
    the owner's Pi 5, from the menu (9 Dec 2026), the Mac's page on the TV at 60
    frames a second through the Pi's own decoder, 85 ms after the page drew it, and
    the Pi's Wi-Fi too weak that day for a busy picture. Nobody was in the room: no
    person has watched, heard or played it, and macOS's question to the app's owner
    was left unanswered. Read it before changing either half.
- `tested-games/`: the list of tested games, one TOML file a game with the hardware it
  was tested on, which `tested-games/build.py` builds into `store/index/games.json`.
  Others add games and tests by pull request: its [README](tested-games/README.md) is
  the guide, and has what each badge on a console means (certified, should run,
  unknown, not tested). Never edit `games.json` by hand.
- `skills/open-game-console/SKILL.md`: the skill for anyone's AI agent that makes a game
  for the console: the console, choosing how it is played, Godot settings, packing,
  `game.json`, installing from a USB stick or over SSH, checking it on the TV, sharing
  it, and this file's rules for games, written for strangers with no access to this
  Mac, the Pi or the owner's games. The website serves it at
  `https://opengameconsole.org/make-a-game/SKILL.md` (its repo is
  `~/Open Game Console Web`: `npm run skill` copies it there, and `npm test` fails while
  the two differ), and Menu, then Make a game, shows that page's code. When a rule
  under "What a game must do" changes, change the skill too.
- Wizard Siege: `~/wizard_game`. Its `docs/COUCH.md` documents the phone controllers,
  the Pi build and the frame rates measured.

## This repo is public

Everything committed here is published on GitHub (`normand1/open-game-console`), and
stays in its history. Keep each commit fit for a stranger to read:

- **The console only.** A game lives in a repo of its own, the owner's games too:
  Wizard Siege in `~/wizard_game`, Punch Quarry in `~/punch-quarry`, Elbow Room in
  `~/elbow-room`. The camera test in `motion-tracking/` is the one app kept here. The
  motion library is in a repo of its own as well (`~/open-game-console-motion`), and
  the camera test carries a copy of its addon. A doc may name a game as its example,
  and links only to files in this repo.
- **Your own games' menu entries** go in `menu/games/`, which git ignores and
  `menu/deploy.sh` copies to the Pi all the same.
- **Task notes** stay in `backlog/`, which git ignores. A doc says "TASK-15" and
  leaves it there.
- **Made-up details in tests and pictures.** Network names, serial numbers and
  Bluetooth addresses are invented. A Wi-Fi picture is taken against
  `CONSOLE_WIFI_FAKE`, a menu picture with the two entries the repo carries, and a
  camera picture over a plain background with a photo of a hand or the script's
  (`--puppet`). The home's network names, the owner's room, a person's face and an
  account's name are what this keeps out.
- **Commit as `dave@opengameconsole.org`**: look at `git config user.email` first.
- **Private keys stay out of the repo.** `menu/pi/release-signers` has the public
  halves of the two keys a release may be signed with. The Mac's private half is in
  `~/.config/open-game-console/` and goes nowhere else. The Release action's is a
  secret of the repo on GitHub (`RELEASE_SIGNING_KEY`), for releases only: the owner
  chose that on 29 Nov 2026, so that an action can publish a release
  ([Updates](menu/README.md#updates)).

## A new feature starts in a worktree

When the owner asks for a new feature, Claude builds it in a git worktree on a branch
of its own, and merges it into main when it is finished, unasked (the owner's word,
7 Dec 2026). A fix, a doc and a release are done on main.

1. From the repo's root, `git worktree add .claude/worktrees/NAME -b worktree-NAME
   main`. Do all of the feature's work there, and commit it there.
2. A worktree has nothing git ignores: `backlog/` and `menu/games/` are in the main
   checkout alone, so read them there.
3. Finished is all four: what was asked for works, the tests of all that changed pass
   (step 1 of [A version](#a-version) names them), the docs say what changed, and
   every change is committed on the branch.
4. In the worktree, `git merge main`, and run the tests again if that brought
   anything. Then in the main checkout, `git merge --ff-only worktree-NAME`. Other
   sessions leave uncommitted work there, and git refuses a merge that would change a
   file of theirs: stop, leave their files as they are, and tell the owner which.
5. Once main has the work, `git worktree remove .claude/worktrees/NAME` and
   `git branch -d worktree-NAME`.

The merge is into main on this Mac. Pushing main publishes it, and waits for the
owner to ask or for a release.

## Releasing

Claude starts the releases (the owner's word, 7 Dec 2026): when the owner asks for
one, Claude runs every step below, start to end, checks each, and says what it saw.
None is started unasked. Three things go out, each on its own:

- **A version** of the console's software, `vX.Y.Z`: what every console looks for as
  it starts, and asks before it takes.
- **An image**, `image-X.Y.Z`: the card the website's `/install` page offers. It
  carries a released version, so it comes after one. One is worth making when a new
  card would differ for a new owner (the first start, what is on the card), or when
  asked.
- **The list of Motion Tracking's games**, when one of them has a new release:
  [Publishing it](feeds/README.md#the-consoles-own-list), signed with the Mac's key.

### A version

1. Commit what is to go out, staging only your own hunks: other sessions leave
   uncommitted work in the same files, often in this one and the READMEs. A file less
   another's hunks is staged without touching it with `git hash-object -w` and
   `git update-index --cacheinfo`. Then run the tests of all that changed since the
   last release: the store's (`python3 -m unittest discover -s dev` in `store/`,
   which checks `tested-games/` and `feeds/` too), the menu's `pi/dev/test_*.py`,
   `test_release.sh`, `test_streaming.sh`, `test_boot_settings.sh` and its Godot checks
   (`godot --headless --path pi/launcher -s "$PWD/pi/dev/test_guide.gd"` and the
   others). Another session's branch or worktree holding work main has not got is
   the owner's to merge, or not: ask
   ([your own feature's](#a-new-feature-starts-in-a-worktree) you merge yourself).
2. Raise `menu/pi/VERSION` (its last number, unless the owner says otherwise) in a
   commit of its own, "Menu: version X.Y.Z", and push main.
3. `gh workflow run release.yml`, and wait for it (`gh run list --workflow
   release.yml`): under a minute. It refuses a version released already or not above
   the newest, tests, signs with its own key, publishes `vX.Y.Z` as the latest
   release, and looks for it where the consoles look.
4. Take it as a console would: a copy of the last release in a scratch home
   (`git archive vPREVIOUS menu/pi store/pi store/index`, laid out as `console/` and
   `games/get-games/` with `index/` in it), then
   `CONSOLE_HOME=HOME python3 HOME/console/update.py check`, `fetch` and `apply`.
   What it then holds must be `menu/pi`, `store/pi` and `store/index`, file for file.
5. Add it to the list of releases in [Updates](menu/README.md#updates): what it
   brought, how long the action took, how it was checked, and "Not yet taken by a
   console". Commit "Updates: X.Y.Z released", and push.

A console takes it at its next start, when somebody answers its question: nothing is
sent to one. wizardbox and the owner's Pi 5 are consoles like any other, left to ask
unless the owner says to update one.

### An image

1. Release the version first. The Image action stops when the console's files on
   main differ from those of `vX.Y.Z`.
2. `gh workflow run image.yml`: about ten minutes, on one of GitHub's arm64 machines,
   none of it on this Mac. It builds with `build.sh` (which ends with `check.sh`),
   packs, checks with `same-as-release.sh` that the image holds the release file for
   file, writes the notes with `image-notes.sh`, publishes `image-X.Y.Z` (never the
   latest), and fetches it back. `-f publish=false` builds and checks only: the way
   to try a change to the image's stages.
3. Read the notes (`gh release view image-X.Y.Z`). What is new is the subject of each
   commit that changed the card: rewrite a terse one for a new owner, and add a change
   to Godot, Box64 or Mesa by hand, which the list leaves out
   (`gh release edit image-X.Y.Z --notes-file FILE`).
4. The website, `~/Open Game Console Web`, which has no commits: first check that
   nothing else there changed since its last deploy (`npx wrangler deployments list`,
   then the files' times), and say so if something did. Put the lines the run's
   summary gives in `public/install/image.js`, and the same version, file name, size
   and sum on `public/install/index.html`. `npm test`, then `npm run deploy`, with
   Node 24 first (`export PATH="$HOME/.nvm/versions/node/v24.13.0/bin:$PATH"`).
   Check that `https://opengameconsole.org/download` sends a browser to the new file,
   and that the file downloaded from there has the release's sha256.
5. Name it in the root README (the file under "Download the image", and its release's
   link), in [The published image](os-image/README.md#the-published-image) with what
   was checked, and in this file's `os-image/` entry. Commit "Image: X.Y.Z published",
   and push.

### Never

- Make a release the latest that is not a version's: a console reads its manifest
  from `releases/latest`. A part's release and an image's are made with
  `--latest=false`, and `gh release view` names the newest version after.
- Release a version twice, or move a tag: raise the version.
- Move, copy or replace the signing keys, or put a private key in a file anywhere.
- Expect a new or changed workflow to run before its file is on main: GitHub runs
  `workflow_dispatch` from the default branch.

## The machine

| | |
|---|---|
| Board | Pi 4 with 4 GB, all of it in use since 22 Nov 2026 (before that it was held to 1 GB, and the games tested up to then were tested so). To test as a smaller console, add `total_mem=1024` (or 2048) to `/boot/firmware/config.txt` and reboot; take the line out and reboot to go back. A game started from the menu gets the whole machine, as the menu quits first |
| Graphics memory | A 512 MB pool (CMA) out of the board's memory, shared with everything else |
| Screen | 1080p, set by the menu as it starts, or 720p chosen in Menu, then Screen. At 4K a game runs out of graphics memory. A TV that lets go of the port comes back at its own size (4K), unplugged or waking from standby (wizardbox's Samsung lets go for half a second as it wakes), and `session.py` puts it back as the kernel says so ([The TV's remote](menu/README.md#the-tvs-remote)). Check with `wlr-randr \| grep current` before measuring |
| Engine | Godot 4.7.2 arm64 at `~/godot/godot`, running an exported pack with `--main-pack` |
| Renderer | Godot's Vulkan "Mobile" renderer, on Mesa's V3DV driver |
| Controls | Phones. The menu is worked from a phone too (its remote is a page on port 8080), or a gamepad, a keyboard, or the TV's own remote over HDMI-CEC ([The TV's remote](menu/README.md#the-tvs-remote): wizardbox's Samsung passes its arrows, OK and Play, but its Back only sometimes). A game with no page for phones gets the console's gamepad page on that port |
| USB controllers | None ships with it. Wired Xbox, PlayStation, Switch and most PC pads work with the drivers in Raspberry Pi OS's kernel, so the image needs none added. Wireless ones pair in Menu, then Bluetooth controllers (one real pad tried, an Xbox Series pad on a Pi 5 on 6 Dec 2026: it paired and sent nothing, and with the Bluetooth settings `setup-pi.sh` writes since, it is not seen working yet), and a pad no layout knows has its buttons set up from the guide. A cheap pad whose driver gives it a joystick's buttons (a DragonRise SNES-style pad, tried) is read through SDL's layout for it, by games and by the console's way out of a game alike. Read [Which controllers work](menu/README.md#which-controllers-work) before adding a driver, for a pad whose buttons are mixed up, or for a wireless Xbox pad |
| Network | A cable to the router, or Wi-Fi joined from the menu (Menu, then Wi-Fi: [Wi-Fi](menu/README.md#wi-fi)). A console with neither raises a Wi-Fi network of its own within a few seconds, and the guide counts a phone four steps from it to the home network: join it from a code, scan the new code, choose the home network, scan one last time. The TV then says it is connected, and OK opens the games. A join that fails brings the console's own network back, and the TV says why: a wrong password, or a network that would not let the console join before any password was tried ([Wi-Fi](menu/README.md#wi-fi): its owner walked the four steps and the way back on a Pi 5 on 5 Dec 2026; the page that says it is connected, and the second of those two reasons, are seen on the Mac only). While its own network is up the radio cannot look for others, so with no phone on it the menu takes it down for about seven seconds now and then, to look for a saved network and join it. The image carries a Wi-Fi country (US unless `build.sh --country` says another), so the radio is on from the first boot |
| Camera | The one chosen in Menu, then Camera; with none chosen, a USB webcam if one is plugged in (a Logitech BRIO, read with `v4l2-ctl` at 640x480), else an OV5647 on the ribbon connector, read with `rpicam-vid`. On this Pi the ribbon input stopped receiving on 19 Nov 2026, with two cameras and two cables: the webcam is what works. The same card in a Pi 5 on 28 Nov 2026 read an OV5647 on its ribbon, 30 frames a second. A Pi 5 pads each row of the raw frames `rpicam-vid` writes (768 bytes for 704 pixels, 384 for 320): the motion library's tracker and the menu's Camera screen take the padding out, and a game that reads the camera itself must too, or its picture is bands of colour |

The menu quits while a game runs, so a game has the whole machine. `session.py` starts
a game with `ALSA_CARD` set to the sound output chosen in the menu (play through ALSA's
default device and it follows), `CONSOLE_SAFE_AREA` (below), any controller layouts
set up in the menu in `SDL_GAMECONTROLLERCONFIG`, and the camera chosen in the menu in
`CONSOLE_CAMERA`: "auto", "ribbon", or a webcam's name under `/dev/v4l/by-id`, which
survives unplugging. The motion library's tracker reads it; a game that opens a camera
itself should too.

## What a game must do

### Take every control from phones

No one can press anything on the TV.

- Put every choice on a phone: joining, settings, starting, pausing, playing again,
  leaving. The TV only shows.
- Serve the controller from the game: a web page and a WebSocket on one port, with the
  address on the TV as a QR code. Phones install nothing. Put the Pi's IP address in
  the code, since some phones cannot look up `.local` names.
- Use port 8080. Port 80 needs a system setting the Pi does not have. The menu's
  remote has that port while the menu shows, and the menu quits before a game starts.
- Say so in the game's `game.json`: `"input": ["phones"]`
  ([Add a game](menu/README.md#add-a-game) has the other values). Without `phones`
  there, the console serves its own gamepad on port 8080 while the game runs, and the
  game cannot have the port.
- Serve the page at `/`, and keep its socket off `/remote`, which is the menu's. A
  phone on the menu's remote is told a game is starting, looks at `/` once a second,
  and opens whatever page answers there that is not the remote: the game's controller,
  with nothing to scan.
- Hand the phones back the same way. A page whose game has closed should look at `/`
  again and load it when the menu's remote answers (it carries
  `<meta name="console-remote">`). Get Games' page does (`seek()` in
  `store/pi/page/index.html`): a phone was back on the remote 4.6 s after leaving.
  So does Wizard Siege's (`seek()` in `game/pad/index.html`): two phones were back 4.7
  to 5.2 s after Exit, about 3 s of it the menu loading.
- Tell every phone the game is closing (Wizard Siege sends `bye`), then quit a moment
  later so the word goes out. The page then says so, where it would otherwise say it
  has lost touch. Look at `/` too when the game has been out of reach a couple of
  seconds with no goodbye: a game that dies says nothing.
- Write those words in two pieces in the page's own script
  (`'name="console-' + 'remote"'`). The remote opens whatever page at `/` lacks
  `name="console-remote"` anywhere in its text, so a page that holds the words whole
  is taken for the remote and never opened.
- Close from a phone. A game that exits returns to the menu. The console's own way
  back out of a game needs a keyboard, a gamepad, the TV's remote or its gamepad page, and a game with
  a page of its own has taken that page's place.
- Keep a player's seat when their phone drops. Phones lock and browsers reload: the
  page keeps a token and gets its seat back, and the game covers for it meanwhile.
- Send a phone only what it should show, and read its input in the game. The page
  carries no rules.
- Lay the page out for a phone held sideways, and turn it yourself when the phone is
  upright: many phones have rotation locked.
- The page is plain `http`. What a browser gives only to `https` pages is out: tilt
  and motion, keeping the screen awake.

Start from Wizard Siege's `PadServer`, `QrCode`, `CouchSession` and
`game/pad/index.html` rather than from nothing.

### Or read a controller, and leave phones to the console

A game that reads a controller needs no page. Its `game.json` says
`"input": ["pad"]`, and the console gives each phone a gamepad of its own
([menu/README.md](menu/README.md#a-gamepad-for-games-with-no-page-of-their-own) has
how, and what was measured).

- Each phone is an Xbox 360 controller to the game, up to four. One appears when its
  phone joins, after the game has started: take controllers as they come. GZDoom
  does not, so phones play it as a keyboard
  ([third-party-games](third-party-games/README.md#three-ready-to-run-ports-tried-2026-11-23)).
- A controller plugged into the console is there before any phone. A game that gives
  player 1 the first pad it finds (SRB2 does) gives it to that controller.
- It has a D-pad, A, B, X, Y, Start and Select. No sticks, triggers or shoulder
  buttons: a game that needs them needs its own page.
- A game played with a mouse puts `mouse` in its `input`, and phones get a touchpad
  as well, a key away: drag to move one virtual mouse, Left and Right buttons, and a
  keyboard with Esc, the arrows and F1 to F12. Of `mouse` and `pad`, the one named
  first is what phones open on
  ([A touchpad](menu/README.md#a-touchpad-for-games-played-with-a-mouse)).
- A game can have custom gamepads: one JSON file each in `menu/pi/gamepads/`, offered
  to its players beside the standard one. To add one, follow the skill
  `.claude/skills/add-custom-gamepad/SKILL.md` ([Custom gamepads](menu/README.md#custom-gamepads)).
  A layout can name a family of games (`rom-snes-*`) and be what phones open on
  (`"first": true`): the ROMs a computer sends have their systems' own pads so. One
  can put the page's menu buttons at the foot of the phone (`"strip": "bottom"`), with
  its controls from the top edge: the Super Nintendo's does, for its L and R.
- Home is the console's. Held for a second it ends the game, so the game needs no way
  out of its own for phones.
- Players can remap any of the gamepad's buttons to a key or a mouse button (Remap on
  the console's gamepad), kept for the game: a key the gamepad lacks is theirs to add
  ([Remapping buttons](menu/README.md#remapping-buttons)).
- A press reaches the game about 30 ms after it leaves the phone, with the console on
  its cable.
- A phone that drops keeps its controller, with every button let go. The game sees
  nothing unplugged.

### Render the letters before drawing them

Godot renders a letter the first time it is drawn, then sends that font size's whole
sheet of letters to the graphics card again. V3DV sets memory aside for every one. A
screen that brings a few hundred new letters at once took 20,000 buffers within a
second, and the Pi killed the game.

- Before the first screen with many words, render every letter of every font size and
  outline the game uses: `TextServer.font_render_range(font_rid, Vector2i(size,
  outline), 32, 126)`. Wizard Siege's `Look.warm()` is the pattern. Warmed, the same
  screen took 700 buffers.
- Add a size there whenever a screen uses a new one.
- How it looks when missed: the game dies as a wordy screen first appears, with exit
  code 137, 134 or 1 and `MESA: error: Failed to allocate device memory for BO`. A
  screen with few words (a HUD) survives, which hides it until a lobby or a menu.

### Draw with rects, lines and textures

Each `draw_circle`, `draw_arc`, `draw_colored_polygon` or `draw_polyline` builds its
own buffer on this driver, every frame: 115 to 343 µs a call, against 1 µs for
`draw_rect` or `draw_texture_rect`. Replacing them took Wizard Siege's battle from 42
frames a second to 54.

- Draw circles as a disc texture, arcs and polylines with `draw_line`, polygons with
  `draw_primitive`. Wizard Siege's `FastDraw` (`game/fx/fast_draw.gd`) has drop-in
  versions.

### Keep each pixel cheap

- Ship an `override.cfg` beside the pack with `window/stretch/mode="viewport"`: the
  game draws at its own size (960×540) and is scaled up.
- Keep loops out of full-screen shaders. Wizard Siege's dungeon lights every pixel
  from up to 32 lights and draws 15 to 25 frames a second, where its island draws 60.
  A game can leave a heavy level off the console's list (`--couch-arenas`).
- Count the full-screen draws. On the menu's OpenGL renderer (`gl_compatibility`) at
  1080p, each full-screen quad Godot draws costs this Pi about 9 ms, even a plain
  rectangle, and drawing a SubViewport onto the screen about 10 ms. The opening run's
  numbers are in [menu/README.md](menu/README.md#known-limits). Not measured on Vulkan.
- For 3D on that renderer, turn Godot's depth pre-pass off
  (`rendering/driver/depth_prepass/enable=false`): on, everything is drawn twice. Nine
  boxes took 19.9 ms a frame with it and 13.2 without. Leave MSAA off (2x took a 31 ms
  frame to 77), and draw the 3D at the screen's own size: at half size, scaled up, it
  was slower. That was nine boxes; a whole 3D world is the other way (below).
- For a 3D game, use the OpenGL renderer: `--rendering-method gl_compatibility
  --rendering-driver opengl3_es` in the entry's command. Block Blaster on its own Vulkan
  renderer (Mobile) never drew a frame: compiling its scene's shaders kept every core
  busy for over a minute.
- A whole 3D world runs out of pixels. Block Blaster drew one view at 8 frames a
  second at 1080p, 25 at 960×540 and 37 at 640×360. Drawn at 640×360 for the whole
  screen (each pane a share of it) and stretched to fill it, one to four players drew
  27 to 30. Unlit materials, with each face's shade in the vertex colours, took two
  players from 22 to 29.
- Lay an overlay over one pane, such as the gun in hand, inside that pane's own
  SubViewport, not over the whole screen: each full-screen layer is another 9 ms.
- Count the pixels, not the detail. There a pixel costs about the same whatever is
  drawn in it: about 3 ms for a million in 3D with no lighting, more in 2D (a
  full-screen 2D backdrop cost the menu 15 ms a frame). A frame with nothing drawn
  already takes 11 to 13 ms: Godot copies its picture to its window, and the
  compositor copies the window to the screen. Draw what is in front first, so what
  it hides is skipped: a material's `render_priority` sets the order, lowest first.
  The menu's row of cartridges is the pattern (`menu/pi/launcher/shelf.gd`), and it
  draws 54 to 59 frames a second.

### Budget the frame by what is on show

A frame costs about as much as the ground it shows. Wizard Siege: one view 60 frames a
second, two phones' split screen about 45, four 33 to 40.

- On a split screen, look closer the more panes there are.
- Draw the world once and give each pane a camera on it, with every layer that culls
  told all the panes' rectangles.
- In 3D, give each pane a SubViewport with no world of its own: it draws the game's,
  through its own camera. Put what only one player should see, or should not (their own
  figure, the snow round them), on a layer of its own, and leave it out of the other
  cameras' `cull_mask`. Block Blaster's `CouchPane` is the pattern.

### Leave the cores to the hand tracker, if the game uses the camera

The motion library's tracker (`console-motion`) finds hands and writes them down a
pipe, a box and 21 points each. A game reads it through the library's Godot addon
(`tracker.gd`): make the game with that library, not from a copy of another game's
code. Following one hand takes three of the four cores about 25 ms a frame. These were
measured off-screen. The one run on the TV so far came close: 22 looks a second for a
real hand, 108 buffers:

- With the tracker running beside a Godot screen: 25 looks a second for one hand, 19
  for two, 27 with `--hands=1`.
- Show the camera's picture with the OpenGL renderer (`--rendering-driver opengl3_es`
  and `gl_compatibility`, as the menu runs). A texture replaced every frame took three
  quarters of a core and 1,900 buffers on V3DV, a quarter of a core and under 200 on
  OpenGL.
- A game that shows no picture can start the tracker with `--no-picture`, and one
  that shows it small or in big pixels with `--picture=240x180`.
- Draw only when something changed (`run/low_processor_mode`), if the game can. Punch
  Quarry cannot: drawing 60 frames a second, it has two hands looked for 16 times a
  second on the TV, and one 19 times off-screen. Holding it to 30 frames gained a
  look or two.
- Where hands move fast, follow arms, not hands (`--follow=arms`). Played
  for real, Punch Quarry lost every punched hand: followed by its fingers, a hand has
  left its square between two looks. A body-pose model finds both fists in one 25 ms
  look, 25 times a second in the game, whatever they did since the last.
- For two players at once, ask for `--follow=arms --players=2`: a player in each half
  of the picture, looked at by turns, each with their whole figure of seventeen
  points. Measured with a clip, on the TV: 29 looks a second in all, so each player is
  found 14 times a second, beside a game drawing 60 frames a second. Send the picture
  whole: asking for a smaller one (`--picture`) cost five looks a second. Elbow Room's
  `players.gd` is the pattern.
- Expect more people in the room than players. Following arms, the tracker takes the
  figure nearest the middle of the picture: the owner's gloves in Punch Quarry went to
  people watching. Ask for `--pick=hands-up` too (the library's 0.3.0): nobody is
  followed until they have held both hands up for a moment, and then that body alone.
  The game asks for it on the screen, shows who is being picked (`player.picked`), puts
  nothing there to strike until somebody is followed, and calls `tracker.let_go()` as
  each new game begins, so the next player can take over. Punch Quarry's `main.gd` is
  the pattern for one player and Elbow Room's line-up for two. On clips of three and
  four people it followed the right one in every look, where without it the wrong one
  was followed in all of them. No person has tried it yet.
- Count the whole path between two sightings of a hand, not the sightings alone, draw
  the hand every frame a little ahead of its last sighting, and carry a fast swing on
  a moment when its fist drops out of sight. The addon's `follower.gd` does all three
  (Punch Quarry's `game.gd` is the pattern for using it).
- A game that shows no picture and places a cursor by the player's shoulders magnifies
  every error in them. Keep the shoulders through a look in which the model is unsure
  of one, hold back a fist or a shoulder that leaps in one look until the next agrees,
  follow each fist with the addon's `follower.gd`, and make every button a `hold.gd`
  square. The Hollow Bell's arm version dropped both cursors whenever either shoulder
  was unsure for one look: with made-up jitter it never held a button in 8 s, and
  made the other way it held one in 0.6 s.
- Cast, choose and strike with poses that are held, not with motions that have to be
  read. In The Hollow Bell the owner tried strokes of an arm ended by a pause, then
  flicks of a hand followed by its fingers, and could rely only on both hands raised.
  Give each place a wide way in and a wider way out, cast a moment after an arm
  arrives, and repeat while it stays, so that the same thing can be done fast. A real
  arm at full stretch puts its fist 2.1 to 2.8 shoulder widths from its shoulder,
  through the tracker's model; the addon's made-up figure stops at 1.7. A player
  does not hold one at full stretch: the owner's, held out in Muddle Green with the
  elbow bent, had its fist about 1.2 from the shoulder, and a rule that began at 1.5
  missed it over and over (7 Dec 2026). Begin a place out to the side well inside a
  straight arm's reach, and where the screen shows the place, draw it from the rule
  itself. What an arm held out sets going should start slowly: an aim that turned 80
  degrees a second 1.3 s after the arm went out was much too fast for the owner.
- A pose can hold something for the next one to let go: in The Hollow Bell, until
  6 Dec 2026, both hands up charged, and the places the arms came to next chose the
  spell. Take an arm's place
  as chosen only when it came there after the charge began, has stayed a tenth of a
  second and has slowed: an arm swung from the top to level passes up and out on the
  way. Let the first arm to choose wait a moment for the other. Through the tracker's
  model, an arm's angle from its own shoulder read within 3 degrees of the truth above
  level and 7 to 11 degrees nearer level below it, so places 35 to 45 degrees apart
  are told apart.
- Hands held together hide each other. Shown 19 photos of people with their hands
  together (6 Dec 2026), the tracker's model was under 0.3 sure of a wrist in 11, and
  the tracker sends no fist for such a wrist; where it sent both, the fists were 0.07
  to 0.23 of a shoulder's width apart. A game that reads two hands together makes a
  fist from a wrist the model is 0.15 sure of when the other wrist is beside it
  (0.3 of the forearm beyond the wrist, where the tracker puts one), goes
  on with one fist for a second, placed by where the other was beside it, and counts
  only a fist found in the last look: the follower keeps a lost fist where it was for
  nearly half a second, which drags a mark that moves. A cast due while the hands
  move fast, or in a look that found neither fist, waits: hands let fall are lost
  for a look or two on the way down, and cast then. The
  Hollow Bell's `arms.gd` (`pairs`) and `poses.gd` (`joined()`, `SWIFT`) are the
  pattern: by those rules 15 of 16 such photos read as hands together. The photos
  were mostly side-on: no player facing the camera with their hands pointed at it
  has been seen by it, and no person has played it.
- Two hands followed by their fingers beside a 3D game were seen only ten times a
  second on the TV, with the game at 44 to 46 frames (The Hollow Bell's finger
  version, from its log of the owner's play). Its arms were seen 24 to 28 times, at 60.
- For a hand followed by its fingers, read where it is from its palm (the wrist and the
  four knuckles), not its box: the box shrinks as the fingers close, which reads as a
  move. A finger is curled when its tip is nearer the wrist than its middle joint:
  through the tracker's model, photos of open fingers came out at 1.30 to 1.35 of
  that, and a fist's at 0.57 to 0.73. Keep a hand's place off the screen while reading
  it, and clamp only to draw: a clamped leap is too short to be caught as a bad look.
- The hands are the controller: put every choice on them, a block to strike or a
  square to hold (the addon's `hold.gd`), as the rule for phones above puts every
  choice on a phone. Every choice but leaving: nothing on the screen leaves the game.
  The owner found an EXIT square too easy to hold by accident (29 Nov 2026), and took
  it out of every game played with the hands. Leaving is the console's, Home held on a
  gamepad: the phone's, served while a game with no `phones` in its `input` runs, or a
  controller plugged in. Esc on a keyboard too. The `info` line in `game.json` says so
  ("Camera, and a gamepad to leave"). Elbow Room has one more choice off the hands,
  by the owner's wish: which mini-game is next, picked with a gamepad or a phone
  (above). Its READY and AGAIN are still squares to hold.
- Test with no camera: scripted hands (the addon's `puppet.gd`, `--puppet` in the
  camera test), a clip played to the real tracker (`--source`), and the library's
  `tools/offscreen.sh` on the Pi with no TV.
- Two hands are looked at one after the other. Looking at both at once on two cores
  each was no quicker: the Pi's memory is the limit, not its cores.
- These games run from their folders with `godot --path`, as the menu does. Such a
  project has no `class_name`s: its scripts `preload` each other.

### Keep time by the song, if the game is played to music

Spark Parade is the pattern: 60 frames a second on the TV, beside a tracker looking 28
times a second, with the game's clock 2 ms from the song's on average.

- The song's clock is the sound's, not the frames': `get_playback_position()` and
  `AudioServer.get_time_since_last_mix()`, less how late the sound is heard. Godot's
  `AudioServer.get_output_latency()` says 0 on the Pi: take the engine's own buffer,
  15 ms, and leave what the TV adds to be learned.
- Play WAV files, which cost nothing to play, and read them on a `Thread` as the game
  starts. A 5 MB song read as it was chosen stopped the game for a moment and ran the
  sound dry (`ALSA ... underrun occurred` in the log).
- The camera reports a fist about a tenth of a second after it was there. Date each
  sighting back by that, time a blow at the point of the swing nearest its target
  (between two sightings, not at the later one), and learn the rest from how early or
  late the player's own blows fall. A TV adds a delay of its own that nothing measures.
- Leave what is struck on show a moment after its beat. The player swings on the beat
  and sees their picture's hand arrive a tenth of a second later.

### Keep words inside the TV's margin

Some TVs cut the edges off the picture. Menu, then Screen, sets a margin from 0 to 10%
of each side, with a test picture to set it by, and the menu keeps its own words inside
it.

- A game is told it in `CONSOLE_SAFE_AREA`: a whole number, the percentage of the
  screen's width and height to keep clear on each side ("0" to "10"). Keep words,
  scores and controls that far in. Backgrounds can still fill the screen.
- In Godot: `var margin := int(OS.get_environment("CONSOLE_SAFE_AREA")) / 100.0`,
  then lay the HUD out inside `Rect2(size * margin, size * (1.0 - 2.0 * margin))`.

### Say so before a long wait

Building a level takes this Pi six or seven seconds, with the game deaf meanwhile.

- Put the words on the TV, and send the phones their message, before the wait begins.
- Give the page twenty seconds of quiet at those moments before it takes the game for
  lost.
- Work that would stop the game for more than a frame goes on a `Thread`, reading a
  copy of what it needs, and its result is swapped in when ready. Block Blaster's
  chunks of island took the Pi 80 ms each to rebuild, once for every block a shot
  popped. Several threads at once were no quicker than one, in GDScript.

## Checking a game on the Pi

A game is ready for the console when each of these has been seen on the Pi's own
display, started from the menu:

1. Every screen reached once, with the driver's buffers staying in the hundreds or low
   thousands through each screen's first second.
2. The frame rate read for each screen and each number of players, and written into the
   game's docs.
3. A level begun, finished and begun again from phones alone.
4. The game closed from a phone, and the menu back.
5. Memory steady over a few minutes of play.

`--headless` on the Pi proves only that phones can reach the game: the failures above
show only on the real display. Start the game from the menu to measure it. Beside the
menu it has less memory than it will really have, since the menu and its screen hold
about 300 MB of the graphics memory.

```sh
sudo systemctl restart console        # the menu reads game.json only as it opens
sudo cat /sys/kernel/debug/dri/fec00000.v3d/bo_stats   # the driver's buffers, now
grep -a "Project FPS" ~/console/console.log | tail     # with --print-fps in the command
sudo dmesg | grep -i "out of memory"                   # what killed it, if anything
```

- [menu/README.md](menu/README.md) has the commands to press keys and take a screenshot.
- A screenshot costs the running game a frame: with `grim` taking one every fifteen
  seconds, Spark Parade drew a frame of 30 to 60 ms every fifteen seconds. Without,
  it drew one frame over 17 ms in four minutes. Do not judge how even a game's frames
  are from a run that takes them.
- `~/staging-phones/try.sh` on the Pi starts the phone-duel entry from the menu with
  other arguments, samples memory and frame rate, and puts the entry back. Copy it for
  another game.
- Wizard Siege's `scripts/couch_phones.gd` plays as scripted phones from the Mac.
- After a restart `wizardbox.local` may not answer for a while: use the Pi's address
  with `ssh -o HostKeyAlias=wizardbox.local`.
- A TV that is off reads as unplugged (`cat /sys/class/drm/card1-HDMI-A-1/status` says
  `disconnected`): a game then draws one frame a second and cannot open the HDMI sound.
  Look before measuring. A screen in memory measures drawing without the TV
  (`store/dev/offscreen.sh` is the pattern), but not with Godot's OpenGL renderer:
  there `cage`'s headless backend cannot hand frames over (`Failed to get backend DRM
  FD`), and an empty project draws 13 frames a second. Such numbers compare only with
  each other.
- A game that draws a lot may be fine on a small screen and far too slow at 1080p:
  VertSky made 57 frames a second at 640×480 and 6 at 1080p
  ([third-party-games](third-party-games/README.md#portmasters-list)).
- wizardbox is on Wi-Fi as well as the cable (since 21 Nov 2026), and
  `wizardbox.local` may answer with the Wi-Fi address (192.168.1.13). Behind the TV
  that link stalls for half a second to two seconds every second or two, and the
  address goes when the menu's Wi-Fi screen moves to another network. Time things and
  tunnel over the cable's address, 192.168.1.3, and play phone games with the cable in.
- Other sessions use the same Pi, and only one thing has its screen: starting
  `kiosk.service` stops the menu, and restarting the menu stops a game. Look before
  taking it (`systemctl is-active console kiosk`, `pgrep -af godot`), and when a test
  goes black, at who did what: `sudo journalctl --since "-5 min" | grep COMMAND=`.
- The menu lists favourites first, then the game played last, then the games never
  played in title order, then Get Games, and opens on the first. The order changes
  with every game played and every favourite marked, so a script must not count
  presses: `~/console/dev/order.py --presses ID`
  prints the presses from the first entry, from the order the menu wrote as it
  opened. Delete `$XDG_RUNTIME_DIR/console-menu-order` before restarting the menu and
  add `--wait` to wait for the new one, then press Backspace to skip the opening run
  (on the games list it only undoes a search or the Apps button). `motion-tracking/dev/ontv.sh` is the pattern.
- A console that has never closed the controller guide opens on it, and the first
  scripted presses turn its pages. wizardbox has closed it. Then it asks once whether
  children will use it, and so does a console updated from a version that did not
  (wizardbox too, the first time it starts with it). On a new card, run
  `mkdir -p ~/.config/console && touch ~/.config/console/guide-seen` and write
  `{"children": true}` to `~/.config/console/children.json` first.
- Xwayland is installed (the third-party games need it), so `cage` sets `DISPLAY`.
  Start Godot with `--display-driver wayland`, as the menu's entries do, or it picks
  X11.

## On this Mac

- A local tool sends `GET /` to every port a program opens. A game's server must
  answer or drop it quietly: an engine error for it fails a test suite at random.
  That is why `PadServer` does the WebSocket handshake itself.
- Check a phone page in WebKit as well as Chrome: iPhones are WebKit whatever the
  browser's name. Playwright's WebKit cannot reach the Pi from here, so drive the page
  against a game on the Mac with WebKit, and against the Pi with Chrome.
- Playwright's WebKit is not an iPhone's Safari, and its mouse is not a finger. A
  page that is dragged on, pinched or laid out round a notch is worth playing in a
  simulator's own Safari with touches made by XCTest: Spiralwood's
  `tools/try_safari.sh` is the pattern (one UI test, its project made by xcodegen,
  the page's words and pictures found by their names, the game's own log saying
  what reached it). The first run there (7 Dec 2026) found three faults both
  Playwright browsers had passed: a pinch in is Safari's own, for its row of tabs,
  whatever the page refuses, so give a page buttons and not a pinch; on its side
  the page's own size takes in the room it leaves for the notch, which a layout
  worked out from that size must take off; and a phone turned does not lay the
  page out again by itself. A page left open in the simulator's Safari joins the
  next game started on the Mac: close Safari there (`xcrun simctl terminate`).
- When Chrome and Python cannot reach the Pi either (`No route to host`, while `curl`
  and `ssh` can: macOS gives the local network to the app that started them), tunnel:
  `ssh -N -L 18080:127.0.0.1:8080 pi@wizardbox.local`, then `http://localhost:18080`.
  WebKit reaches the Pi that way too.
- A second program can open port 8080 on the Mac while another holds it (seen with
  `python3 -m http.server` beside the menu), and a browser is then answered by either.
  The Pi refuses the second, and the menu's guide says the port is in use. Look with
  `lsof -i :8080` before a test, and after one for what it left running.
