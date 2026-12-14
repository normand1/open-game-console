Tests of 2026-11-20: three itch.io games run on this Pi through Box64. Two are playable.

Two Box64 versions are here: Debian 0.3.4 in /usr/bin (apt), and v0.4.4 built from the official source in
box64-0.4.4/build/box64 (not installed; env.sh picks it when a launcher sets BOX64_WHICH=new).
Windows builds run on an x86-64 Wine 10.0 (Kron4ek build, wine-10.0-amd64-wow64/, prefix in prefix/).

Sonic Time Twisted 1.1.2 (overboundn.itch.io/sonic-time-twisted), GameMaker Studio 1.4, 32-bit
  stt-linux/      the Linux build. PLAYABLE on Box64 0.4.4 (its 32-bit mode): 60 fps, real-time, starts in 6 s.
                  Needs apt packages xwayland, libglu1-mesa, libopenal1. Screen size is set to "Window 4x"
                  in its Video options (its own Full screen gives a tiny picture under cage).
  run-stt-linux.sh  what the kiosk runs;  tv-stt.sh  puts it on the TV
  stt-win/        the Windows build through Wine: 15 to 17 fps, a quarter speed, on either Box64.
  run-stt-win.sh, stt-intro.sh, stt-linux-go.sh, stt-linux-starts.sh   launchers and tests
  stt-extra-env.sh  switches on Mesa frame-rate graph and log (the tests need it on)

Spelunky Classic HD 1.2.2 (yancharkin.itch.io/spelunky-classic-hd), GameMaker Studio 2, 64-bit
  sch-x64/        the x86-64 Linux AppImage and its contents (unpacked with: box64 X.AppImage --appimage-extract).
                  PLAYABLE on Box64 0.4.4: steady 30 fps (the game's own rate), starts in 4 s, full screen.
  run-sch-x64.sh  what the kiosk runs;  tv-sch.sh  puts it on the TV;  sch-go.sh, sch-starts.sh  tests
  native-libs/    Debian's ARM64 libpulse0 and its dependencies, unpacked here and NOT installed. Box64 wraps
                  it; with the AppImage's own old PulseAudio the game aborted in audio setup.
  sch-arm64/      the game's native ARM64 build (run-sch-arm64.sh): runs with no Box64 at all.

All Hell Unleashed: Ultimate Edition (8bitslasher.itch.io/ahu), a Mesen NES emulator with the ROM inside
  ahu/            the game; settings.json differs from settings.orig.json only in ShowFps and DisableOsd
  extra-env.sh    the two settings it needs (OpenGL 3.3 override, ANGLE off) and why
  run-ahu.sh, tv.sh, play.sh, onerun.sh, ahu-starts.sh   launcher and tests. Box64 0.3.4: 48 fps of 60, half the
                  starts fail. Box64 0.4.4: never playable (runs out of memory, interface dead).

  press.py        the menu test key presser with more keys
  sample2.sh / threads.sh / pcsample.sh   memory, CPU and where-is-it-stuck samplers
  ~/.cache/box64  translation cache written by Box64 0.4.4

Remove everything:
  rm -rf ~/box64-test ~/.cache/box64 ~/.config/SonicTimeTwisted ~/.config/SpelunkyClassicHD
  sudo apt purge --autoremove box64 libxkbregistry0 xwayland libglu1-mesa libopenal1

Tests of 2026-12-10, on the owner's Pi 5 (third-party-games/README.md, "The itch.io games again, on a Pi 5"):
  frames.py       sudo python3 frames.py SECONDS LABEL: frames that reached the TV each second, from the
                  kernel's page flips (drm_vblank_event_delivered). Changes nothing in the game.
  next.sh         next.sh ID: starts ~/games/ID as Get Games' Play does (console-play-next.json), ending the
                  game running now. Start the first game from the menu.

Tests of 2026-12-14, on the owner's Orange Pi 4 Pro (third-party-games/README.md, "The same ports, and three
DOS games, on an Orange Pi 4 Pro"). Its screen is an X server's, and its kernel has no tracing for frames.py:
  xframes.py      python3 xframes.py SECONDS LABEL: pictures handed to the X server each second, from its
                  DAMAGE reports. Needs python3-xlib. Changes nothing in the game.
  xlook.sh        sh xlook.sh SECONDS LABEL: xframes.py, then the three busiest programs, memory left, the
                  hottest sensor and a screenshot in ~/bench/shots.
  xtry.sh         sh xtry.sh ID WAIT SECONDS LABEL [NAME=VALUE ...]: starts ~/games/ID as the console does
                  with more in its environment for this start, then xlook.sh. It keeps the game's script as
                  run.sh.orig: mv it back when done.
  get.py          python3 get.py [--remove] SOURCE ID...: installs through Get Games' own page calls, as a
                  phone does. Get Games must be open.
  Use the console's own ~/console/dev/press.py there: the press.py in this folder is older and has no digits.
