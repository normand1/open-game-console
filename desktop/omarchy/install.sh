#!/bin/sh
# Open Game Console on Omarchy: puts the console's page for sending it games in the app
# launcher, as a window of its own, and a command for a terminal beside it.
#
#   sh install.sh                    the console at open-game-console.local
#   sh install.sh 192.168.1.20       the console at this address (its menu shows it:
#                                    Menu, then Send from a computer)
#   sh install.sh --remove           take both away again
#
# The window is one of Omarchy's own web apps (omarchy-webapp-install), so it is
# removed, renamed and themed like any other. On a Linux desktop without Omarchy the
# same window is made with a desktop entry and whichever Chromium-family browser is
# installed.
#
# Everything comes from the console itself, so it has to be on: its page, its icon, and
# the command (console-send, the console's own send.py, of the console's own version).
# Nothing is installed with sudo, and nothing outside ~/.local.
set -eu

NAME="Open Game Console"
PORT=4263
APPS=$HOME/.local/share/applications
BIN=$HOME/.local/bin
ICONS=$HOME/.local/share/icons/hicolor

say() { printf '%s\n' "$*"; }
fail() { printf 'install.sh: %s\n' "$*" >&2; exit 1; }

if [ "${1:-}" = "--remove" ]; then
  rm -f "$APPS/$NAME.desktop" "$BIN/console-send" \
    "$ICONS/256x256/apps/open-game-console.png" "$ICONS/512x512/apps/open-game-console.png" \
    "$APPS/icons/$NAME.png"
  say "Removed. The console still trusts this computer: its page has Forget this computer,"
  say "and a factory reset of the console forgets every computer."
  exit 0
fi

# The address: a name or a number, with a port if the console's is not the usual one.
WHERE=${1:-open-game-console.local}
WHERE=${WHERE#http://}
WHERE=${WHERE%%/*}
case $WHERE in
  "" | *[!A-Za-z0-9.:-]*) fail "that is not an address: it looks like 192.168.1.20, or open-game-console.local" ;;
  *:*) AT=$WHERE ;;
  *) AT=$WHERE:$PORT ;;
esac
URL=http://$AT

command -v curl >/dev/null 2>&1 || fail "curl is needed: sudo pacman -S curl"

if ! curl -fsS --max-time 8 "$URL/api/state" 2>/dev/null | grep -q '"console"'; then
  say "No console answers at $AT." >&2
  say "It has to be on, and on the same network as this computer. Its menu has its" >&2
  say "address: Menu, then Send from a computer. Then: sh install.sh THAT-ADDRESS" >&2
  exit 1
fi

# ------------------------------------------------------------------- the window
if command -v omarchy-webapp-install >/dev/null 2>&1; then
  # Three arguments exactly: fewer and it asks questions, and older versions take no
  # more. An icon by its address is the one form every version accepts.
  omarchy-webapp-install "$NAME" "$URL/" "$URL/icon.png"
else
  BROWSER_FOUND=
  for B in chromium google-chrome-stable google-chrome brave brave-browser helium-browser vivaldi microsoft-edge-stable; do
    if command -v "$B" >/dev/null 2>&1; then
      BROWSER_FOUND=$B
      break
    fi
  done
  mkdir -p "$APPS" "$ICONS/512x512/apps"
  curl -fsS --max-time 10 -o "$ICONS/512x512/apps/open-game-console.png" "$URL/icon.png" ||
    say "The icon could not be fetched: the launcher will show a plain one."
  if [ -n "$BROWSER_FOUND" ]; then
    RUN="$BROWSER_FOUND --app=$URL/"
  else
    RUN="xdg-open $URL/"   # a tab in whatever browser there is
  fi
  cat >"$APPS/$NAME.desktop" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=$NAME
Comment=Send games to the console
Exec=$RUN
Icon=open-game-console
Terminal=false
Categories=Game;Utility;
StartupNotify=true
EOF
  chmod +x "$APPS/$NAME.desktop"
  command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APPS" >/dev/null 2>&1 || true
fi

# ------------------------------------------------------------------ the command
SENT=
if command -v python3 >/dev/null 2>&1; then
  mkdir -p "$BIN"
  if curl -fsS --max-time 20 -o "$BIN/console-send.new" "$URL/send.py" &&
    head -n 1 "$BIN/console-send.new" | grep -q '^#!.*python3'; then
    chmod +x "$BIN/console-send.new"
    mv "$BIN/console-send.new" "$BIN/console-send"
    SENT=yes
  else
    rm -f "$BIN/console-send.new"
    say "The console did not hand over its command for a terminal: its software may be"
    say "older than this script. The window works all the same."
  fi
else
  say "python3 is not installed, so there is no command for a terminal. The window"
  say "works all the same. (sudo pacman -S python, then run this again.)"
fi

say ""
say "$NAME is in the app launcher. Open it, type the code your TV shows (once"
say "for this computer), and drop games on its window: ROMs, GOG's installers, or a"
say "game made for the console."
if [ -n "$SENT" ]; then
  say ""
  if [ "$AT" = "open-game-console.local:$PORT" ]; then
    say "From a terminal:  console-send GAME..."
  else
    say "From a terminal:  console-send --console $WHERE GAME..."
    say "(the address is remembered after the first time)"
  fi
  case ":$PATH:" in
    *":$BIN:"*) ;;
    *) say "$BIN is not on your PATH: add it, or run $BIN/console-send." ;;
  esac
fi
