# Console Stream

Plays a Mac's browser games on the TV. [Spawn](https://www.spawn.co/)'s games draw with
WebGPU, which the browser of no Raspberry Pi gives a page (tried on a Pi 4 and a
Pi 5: no adapter), so a console cannot draw them. A Mac can. Console Stream is a
window on Spawn's site on the Mac; the console's **Spawn** tape, in its streaming row,
finds that Mac, shows the window's picture on the TV, plays its sound, and sends back
what the console's players do, on a phone, a controller, a keyboard or a mouse.

It is not made by Spawn, and carries nothing of Spawn's but its address. The owner
asked for it on 8 Dec 2026, "like the Steam streaming app": Steam Link plays what
Steam runs, and Spawn's games run in no program Steam Link could show but a browser.

Two ends, which change together:

| | |
|---|---|
| The Mac | This folder: five Swift files and a `build.sh`, no Xcode project |
| The console | `menu/pi/streaming/stream_client.py`, started by the tape in `menu/pi/streaming/spawn/`. [Spawn, from a Mac](../../../menu/README.md#spawn-from-a-mac) has the tape, the player it fetches and what the TV says |

## Build it and open it

```sh
sh desktop/mac/stream/build.sh             # build/Console Stream.app
sh desktop/mac/stream/build.sh --install   # and a copy in /Applications
```

It needs Apple's command line tools and macOS 14 or later. The app is signed for this
Mac alone, as the app that sends games is ([macOS](../../README.md#macos)).

1. Open Console Stream, and sign in to Spawn in its window, once. macOS asks whether
   it may find devices on the local network: allow it, or no console finds the Mac.
   Until then the foot of the window says that consoles cannot find this Mac, and a
   console's TV stays on "Looking for a Mac".
2. On the console: the streaming row, then Spawn. The first time, the TV shows a
   six-digit code, and the foot of the app's window asks for it. Type it there.
3. The first time a console plays, macOS asks whether Console Stream may record the
   screen and its sound. Allow it and open the app again: it records its own window
   and nothing else, but that is the permission macOS has for it.
4. The window can go behind others, and the Mac can be used for other things: the
   page goes on drawing, and takes the console's keys and not the Mac's. The Mac is
   kept awake while a console plays.

The foot of the window says who is playing, how many pictures a second go out and at
what rate. **Console Stream, Forget Every Console…** makes every console show a code
again.

Options, for a terminal (`Console Stream.app/Contents/MacOS/ConsoleStream`):

| | |
|---|---|
| `--url ADDRESS` | The page it opens on, in place of Spawn's |
| `--port N` | The port consoles connect to (4264) |
| `--mbit N` | The most it sends, in megabits a second (12) |
| `--h264` | H.264 in place of HEVC |
| `--no-code` | Take a console without a code, from this Mac alone: for a test here, or a console reached through `ssh -R` |
| `--behind` | Open behind the other windows |
| `--probe`, `--busy` | Open on `probe.html`, a page that shows and says what reaches it; `--busy` has it draw a picture that is hard to encode |
| `--record FILE`, `--shot FILE`, `--seconds N` | With no console: write the stream to a file, and one picture as a PNG, for that long |

Started from a terminal, it takes the TV's code as a line typed there too.

## How it works

- **The window** (`main.swift`) is a WKWebView, which has WebGPU. On a Retina screen
  the page is laid out as 1280×720 with 1.5 device pixels to each of its own, which is
  1920×1080 real pixels with nothing scaled; on another screen it is 1280×720. While a
  console plays, the window says it is the key window whatever is in front, so the
  page takes keys, and WebKit is told not to stop drawing a window that is covered.
  macOS has a say of its own: an app none of whose windows can be seen is slowed,
  whatever the app asks for. A console that began to play a minute or more after
  another had left got a page drawn 30 times a second, for as long as it played. A
  window of the app's shown, hidden or moved brings 60 back for some 40 seconds, seen
  or not. So while a console plays, the app keeps one point of itself in a corner of
  the screen, all but clear and nothing to the mouse, and moves it a point along and
  back every 15 seconds (`pointOnShow`).
- **The picture and the sound** (`Capture.swift`) are ScreenCaptureKit's, of the web
  view's part of the window alone, 60 times a second, with the app's own sound at
  48 kHz. VideoToolbox encodes HEVC with its low-latency rate control: no frames out
  of order, and a key frame only when one is asked for (a console joining, or
  pictures left out).
- **Keys and the mouse** (`Input.swift`) are AppKit events made here and handed to the
  web view, so a page sees them as trusted, with no permission to control the
  computer, and the Mac's own pointer never moves. A pointer is drawn over the page
  for the console's mouse. Three things WebKit needed:
  - A mouse event made from a Quartz event has no window, and its place is then a
    place on the screen. Each is made, read back, and made again moved by the
    difference.
  - A move with no button down reaches a page only in the window WebKit takes for
    the active one. It is handed over as a move with the left button, which reaches
    it always.
  - A page is told which buttons are down from what AppKit says of the Mac's own
    mouse. That one question is answered with the console's buttons, within this app.
  A page may hold the pointer (first-person games do); it is let go by Esc, as in a
  browser.
- **Gamepads** (`Pads.swift`) are given to pages by a script that answers
  `navigator.getGamepads()` in every frame: a console's pads have nothing to do with
  the Mac's. Up to four, in the layout browsers call standard. Spawn's player asked
  for gamepads when a game's page loaded.
- **The connection** (`Wire.swift`) is one TCP connection the console opens, to port
  4264. The Mac announces itself as `_ogcstream._tcp` (Bonjour), and a console asks
  the network once for that. Each message is a letter, four bytes of length and a
  body: `J` for words as JSON, both ways, `V` for a picture (when it was taken, a
  byte for a key frame, the frame with start codes) and `A` for sound (16 bits, two
  channels, 48 kHz). One console plays at a time.
- **Adding a console.** A console the Mac does not know shows a six-digit code on its
  TV. When it is typed at the Mac, each side proves to the other that it knows the
  code, without sending it (an HMAC of it with a salt and the console's id), and the
  Mac sends a key the two keep. From then on a console proves it holds the key. Three
  wrong codes end the try. This keeps another device on the network from connecting;
  it does not hide the stream from one that can listen to the network, where it
  crosses in the clear, as the key does the once.
- **A network that falls behind.** TCP delivers late what it cannot deliver now. The
  Mac leaves pictures out when a quarter of a second of stream is waiting to be sent,
  and starts again on a key frame. The console times each picture against the Mac's
  clock, and says so when it is a quarter of a second behind its own best: the Mac
  then sends a quarter less, and a tenth more every ten seconds that pass quietly.

## What has and has not been checked

Seen on 8 Dec 2026, with a MacBook (Apple M2, macOS 27) and the owner's Pi 5, with no
player on the Pi:

- **On the Mac alone**, the console's side run there against the app, `--probe`:
  1920×1080 HEVC at 55 to 60 pictures a second, 7 to 8 ms from the Mac taking a
  picture to the other end having it. With the window behind others the page drew 60
  frames a second and took keys (with Shift, and repeating), text typed into a box,
  clicks, a double click, the right button, the wheel, moves with and without a
  button held, a held pointer let go by Esc, and a gamepad's buttons, sticks and
  leaving. The page's tick, once a second at 880 Hz, was in the sound that arrived.
- **The player on the Mac** (mpv 0.40 in a window, given the stream as the console's
  side gives it): decoded by the Mac's decoder at 60 frames a second, none dropped,
  and the waiting words and the code drawn in the menu's letters.
- **Being added**: a wrong code refused with nothing told of the right one, the right
  one taken, and the next connection needing none.
- **To the Pi 5, over its 2.4 GHz Wi-Fi**, the console's side run there by hand with
  no player: it found the Mac by its announcement, was added by its code, and took
  60 pictures a second. The test page (0.6 Mbit/s) arrived 14 to 25 ms after the Mac
  took it, half the time, and 12 Mbit/s of the busy one 29 to 87 ms, for 45 s. In
  every five seconds one picture was a quarter to four tenths of a second late; twice
  in the 45 s the Mac left pictures out for a moment. Pings to the Pi at the time
  stalled the same way (31 ms on average, 241 ms the worst), and its radio's power
  saving was on.
- **The console's own input**: a gamepad, a keyboard and a mouse made on the Pi as
  the console makes a phone's (`vpad.py`) reached the page on the Mac: the pad
  joining, a button, a stick, a trigger, a key, the mouse moved, the pad leaving.
- **The sound on the Pi**: given to `aplay`, to its silent device, for the length of
  a run.
- **Spawn's site** in the app's window: one game's page loaded and drew, with nothing
  pressed and nobody signed in.

Seen on 9 Dec 2026, on the TV: the same Mac and Pi 5 (console 0.3.9, a 1080p TV, mpv
0.40 from Raspberry Pi OS's archive, the Pi on 2.4 GHz Wi-Fi and the Mac on 5 GHz),
the tape started from the menu and worked by keys and a gamepad made on the Pi over
SSH, the Mac showing `--probe`:

- **Fetched and started from the menu.** The tape said it needed a video player, and
  the menu fetched it, each step on the screen with its two bars: 38 files in about a
  minute and a half over that Wi-Fi, and the Mesa the image holds left as it was.
  Started, the TV showed the waiting words in the menu's letters, found the Mac by its
  announcement, showed the code, and played once the code was typed at the Mac. The
  next start asked for no code. With the app stopped on the Mac the TV said the Mac
  had stopped answering, and was playing again twelve seconds after the app was back,
  with nothing pressed. Home held on a gamepad ended it, and the menu came back on
  the streaming row.
- **The player on a Pi 5.** HEVC decoded by the Pi's own decoder (mpv calls it `drm`),
  60 frames a second, none dropped by the decoder or the player, mpv using a tenth of
  one core. Three things were wrong at first, and `stream_client.py` sets each since:
  - Left to choose, mpv draws with Vulkan, and the TV was one blue colour, sixty
    times a second. Drawn with OpenGL (`--gpu-context=wayland`) it is the picture.
  - mpv's careful scaling took some 20 ms a frame for a picture already the screen's
    size. The plain kind takes 4.4 ms.
  - `--wayland-disable-vsync` is `--wayland-internal-vsync=no` in mpv 0.40.

  Also tried there: the same stream decoded in software took 82% of a core, a copy
  of each decoded frame (`drm-copy`) 30%, and mpv's `dmabuf-wayland` output stopped
  as it started.
- **How late the picture is on the Pi's screen**, read from the test page's clock in
  pictures of the screen (`grim`), the two clocks compared over SSH. The cable and the
  TV's own delay come after that and are not in it. The quiet page was there 85 ms
  after the page drew it, at the median of 25 readings (a reading takes 35 ms, so
  between 70 and 104), and 64 ms at best. Five of the 25 were 290 to 350 ms: that
  Wi-Fi's stalls. The console's own count at the time, from the Mac taking a picture
  to the console having it, was 17 to 38 ms.
- **A busy picture did not get through that Wi-Fi whole.** Within half a minute of
  `--busy` the Mac was down from 12 Mbit/s to between 4 and 7, at 24 to 40 pictures a
  second. After two stalls of 2.9 and 4.8 s it sent 2 to 3.4 Mbit/s and 12 to 20
  pictures a second (the encoder leaves pictures out of one so busy at that rate),
  162 ms late on the screen at the median. The Pi kept up, with nothing waiting to be
  read, and the page on the Mac drew 60 frames a second throughout. Pings to the
  router at the time, 150 from each: from the Pi 40 ms on average and 275 at worst,
  with 21 over 100 ms; from the Mac 16 on average and 104 at worst. The day before,
  the same picture held 12 Mbit/s to the same Pi for 45 s.
- **Sound**: `aplay` had the TV's HDMI output open at 48 kHz and two channels, a tenth
  of a second waiting in it. Nobody was in the room to hear it.
- **Input from the menu's tape**: keys reached the page as real ones, and the gamepad
  joined the page and left it. The console's gamepad page for phones answered on port
  8080, opening on its touchpad. No phone opened it.
- **macOS's question.** Opened as the app, macOS asked whether Console Stream may find
  devices on local networks, and until that is answered the Mac is not announced: the
  TV stayed on "Looking for a Mac", and the app was told nothing. The question was
  left for the Mac's owner, and the window says so since. A copy of the app's binary
  run from a terminal was not announced either: its signature carries the app's
  name. So everything above was seen with a second build of the same code
  (`swiftc -module-name stream`, as [Trying it without a console](#trying-it-without-a-console)
  has it), which a terminal's own leave covers.

Not checked:

- **Anybody in the room.** The TV was read through pictures of the Pi's screen: no
  person has watched it, heard it, or played. The TV's own delay is unmeasured.
- **The app itself, allowed by its owner**: opened from the Finder, found by a
  console once macOS's question is answered, and its second question, to record the
  screen, which a terminal's build is not asked.
- A real phone and a real controller.
- A Pi 4, whose decoder is the same and whose processor is slower.
- A console on a cable. The Wi-Fi above is the console's worst case, with its radio's
  power saving on: a cable, or the power saving turned off, is untried, and is the
  first thing to try for a picture that stalls.
- A game of Spawn's played through it by a person signed in, and whether its games
  take a gamepad as well as ask for one.
- A Mac with an Intel processor or a screen that is not Retina, a Mac that sleeps or
  locks while a console plays, and two consoles at once (the one that comes later
  plays, and the first is told so).
- Whether Spawn minds. The app is a browser window a person signs in to and plays in,
  from another room. Nothing here plays for them, and Spawn was not asked.

## Trying it without a console

```sh
APP="desktop/mac/stream/build/Console Stream.app/Contents/MacOS/ConsoleStream"
"$APP" --probe --behind --no-code --port 4274 &
python3 menu/pi/streaming/stream_client.py --host 127.0.0.1:4274 \
    --no-screen --no-sound --no-input --seconds 7 --script presses.json --save out.hevc
```

`presses.json` is a list of `[seconds, event]`, each event as a console sends it:
`["k", 30, 1]` (a key, by Linux's number: down, `0` up, `2` held), `["m", dx, dy]`,
`["b", 0, 1]` (a mouse button), `["w", 0, -1]` (the wheel), `["p", 0, "on", 1]`,
`["p", 0, "b", 0, 1.0]` and `["p", 0, "a", 0, -1.0]` (a gamepad joining, a button, an
axis). The app says what the page heard, and `ffprobe out.hevc` reads the stream.
With `mpv` on the Mac, leave `--no-screen` out and add
`CONSOLE_STREAM_PLAYER_FLAGS="--fullscreen=no --geometry=1600x900"` for the player in
a window. `python3 -m unittest dev.test_stream_client` in `menu/pi` tests the
console's side against a stand-in for the Mac.

Against a real console, the app's binary run from a terminal is still the app to
macOS: it waits on the same question about the local network, and keeps its consoles
with the app's. A second build of the same files is a program of the terminal's,
which announces itself and records under the terminal's own leave, and keeps its
consoles apart:

```sh
cd desktop/mac/stream && mkdir -p /tmp/stream && cp probe.html /tmp/stream/
swiftc -O -swift-version 5 -module-name stream -o /tmp/stream/stream \
    main.swift Wire.swift Capture.swift Input.swift Pads.swift
/tmp/stream/stream --probe --behind      # a console's TV shows its code: type it here
```

Three things to know. An exception as the app starts is said on its output and not
swallowed (`StreamApp`), since AppKit otherwise leaves the app open and deaf. A
named pipe did not do for the player on a Mac, whose `poll()` never says one can be
read: the picture goes down the player's standard input. And with nobody playing,
macOS slows the page behind other windows within a minute, to between three and six
frames a second, which is as well: the test page says how fast it draws (`probe: fps`
on the app's output), and it is sixty again within a second of a console starting.
