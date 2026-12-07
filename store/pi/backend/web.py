"""The store's web server: the phones' page, and the same few calls for the TV screen.

Get Games has several sources (hub.py): each call names the one it is for, "source" in
its address or its body. A call that names none is for itch.io, the first source, as
before there were others: a phone with an older page open keeps working.

    GET  /                       the page (../page/index.html), and its two fonts beside it
    GET  /api/state?source=ID    everything a screen shows of a source, as JSON;
                                 source= (empty) for the choice of sources
    GET  /api/shelf?source=ID&section=...&filter=...   one section's games
    GET  /covers/<key>           a game's picture
    POST /api/source        {"source": ID or ""}   a phone or the TV opened a source
    POST /api/turn-on       {"source": ID}   a source that is off on this console (hub.Offer):
                            it returns at once, and the state's "sources" say how it goes
    POST /api/section       {"source", "section", "filter"}
    POST /api/install       {"source", "id"}
    POST /api/update        {"source", "id"}   an installed game, to the file the index names now
    POST /api/cancel        {"source", "id"}
    POST /api/remove        {"source", "id"}
    POST /api/leave         back to the console's menu
    POST /api/play          {"source", "id"} -> {"title"}: an installed game, started in
                            Get Games' place once it has closed (hub.py's play)
    POST /api/tv            {"do": one of TV_ACTIONS, "arg": for "set"} -> {"ok", "say"}, and
                            for status "volume", "settings" and "power": the page's TV menu,
                            done by the console's tv_remote.py (main.py)
  A source that signs in (itch.io, GOG):
    POST /api/signin/start  {"source"} -> {"url": the page that signs the player in}
    POST /api/signin        {"source", "code": ...} or itch.io's {"key": ...}; GOG's "code"
                            may be the whole address its sign-in ended on
    POST /api/signout       {"source"}
    POST /api/owned/again   {"source"}: ask for the account's games again
  A source that takes lists of games (Motion Tracking, "addsLists" in its state):
    POST /api/lists/add     {"source", "url"} -> {"id", "title", "games"}: a list read
                            and kept, or a 400 saying why not
    POST /api/lists/remove  {"source", "id"}: a list the owner added, taken away
  A source that searches (the Internet Archive, "searches" in its state):
    POST /api/search        {"source", "q"} -> {"found": N}; the results become its
                            "search" section, which both screens then show
  itch.io's own:
    GET  /api/owned         the account's games

A call that cannot be done answers 400 with {"error": words for the screen}.

Install, update, remove, sign out and turning a source on change the console, so a phone
must be trusted for them: its page sends the token it keeps (header X-Console-Phone), and the menu keeps the
tokens of phones that typed a code shown on the TV in ~/.config/console/phones.json.
Anything else answers 403 with {"error": ..., "untrusted": true}. The store cannot show
a code, so the words send the phone back to the menu for one. The store's own TV
screen calls from this machine, and is never asked.

Every POST must be sent as application/json. A browser will not send that to another
site's address without asking first, and this server never says yes, so a web page the
phone happens to visit cannot press the store's buttons.
"""
from __future__ import annotations

import json
import os
import re
import sys
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable

from hub import Hub
from store import Refused

MAX_BODY = 64 * 1024
KINDS = {".png": "image/png", ".jpg": "image/jpeg"}
# The console's two fonts, beside the page (the menu's remote serves them at these names too).
FONTS = ("/jersey10.ttf", "/jersey25.ttf")
# The calls only a trusted phone may make.
GUARDED = ("/api/install", "/api/update", "/api/remove", "/api/signout", "/api/turn-on",
           "/api/lists/add", "/api/lists/remove")
# The calls for one source, named in their body ("source", itch.io when it is not).
SOURCED = ("/api/install", "/api/update", "/api/cancel", "/api/remove", "/api/section",
           "/api/signin/start", "/api/signin", "/api/signout", "/api/owned/again", "/api/search",
           "/api/lists/add", "/api/lists/remove")
# The calls that take the screens somewhere else: the game the menu opened Get Games on
# (hub.show) is then no longer where they are. And the calls that are no press at all.
MOVES = ("/api/source", "/api/section", "/api/search")
NO_PRESS = ("/api/pair", "/api/tv")
# What the page's TV menu may ask for (the console's tv_remote.py ACTIONS).
TV_ACTIONS = ("status", "volume-up", "volume-down", "mute", "show", "on", "off", "set")
TV_MORE = ("volume", "settings", "power")  # what an answer may carry besides its words
UNTRUSTED = ("This phone has not typed the TV's code yet. Go back to the menu, choose Menu, "
             "then Trust this phone, and type the code the TV shows.")


def trusted_phone(token: str) -> bool:
    """Whether the menu trusts the phone whose page keeps this token (remote.gd)."""
    folder = Path(os.environ.get("CONSOLE_STATE_DIR") or Path.home() / ".config/console")
    try:
        data = json.loads((folder / "phones.json").read_text())
    except (OSError, ValueError):
        return False
    return bool(token) and isinstance(data, dict) and token in data.get("trusted", [])


def themed(page: bytes, bar: str = "shell") -> bytes:
    """The page in the console's colours, over its own: the ones the menu's Theme screen
    keeps in theme.json (menu/pi/launcher/theme.gd), as CSS variables in a style before
    </head>, and its theme-color (the browser's bar) the one named `bar`. The menu's
    pad_host.py themes the console's gamepad page the same way. The page as it is when
    there is no theme."""
    folder = Path(os.environ.get("CONSOLE_STATE_DIR") or Path.home() / ".config/console")
    try:
        colours = json.loads((folder / "theme.json").read_text())["colours"]
    except (OSError, ValueError, KeyError, TypeError):
        return page
    if not isinstance(colours, dict):
        return page
    good = {name: value for name, value in colours.items()
            if isinstance(name, str) and re.fullmatch(r"[a-z-]{1,20}", name)
            and isinstance(value, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", value)}
    if not good:
        return page
    text = page.decode("utf-8")
    style = " ".join(f"--{name}: {value};" for name, value in good.items())
    text = text.replace("</head>", f'<style id="theme">:root {{ {style} }}</style>\n</head>', 1)
    if bar in good:
        text = re.sub(r'(<meta name="theme-color" content=")#[0-9a-fA-F]{6}', rf"\g<1>{good[bar]}", text, count=1)
    return text.encode("utf-8")


def trust_phone(token: str) -> bool:
    """Adds a phone to the menu's trusted phones (phones.json, written whole, as
    remote.gd writes it). False if the token is not one a page makes."""
    if not (16 <= len(token) <= 64) or any(c not in "0123456789abcdef" for c in token):
        return False
    folder = Path(os.environ.get("CONSOLE_STATE_DIR") or Path.home() / ".config/console")
    try:
        data = json.loads((folder / "phones.json").read_text())
    except (OSError, ValueError):
        data = {}
    trusted = [t for t in data.get("trusted", []) if isinstance(t, str)] if isinstance(data, dict) else []
    if token not in trusted:
        trusted.append(token)
    folder.mkdir(parents=True, exist_ok=True)
    part = folder / "phones.json.part"
    part.write_text(json.dumps({"trusted": trusted}, indent=1) + "\n")
    os.replace(part, folder / "phones.json")
    return True


class QuietServer(ThreadingHTTPServer):
    """A phone that locks, or closes its tab, drops its connection: nothing went wrong,
    so no traceback in the log for it. Anything else is still printed."""

    def handle_error(self, request, client_address) -> None:
        if isinstance(sys.exc_info()[1], (ConnectionResetError, BrokenPipeError, TimeoutError)):
            return
        super().handle_error(request, client_address)


def serve(hub: Hub, page: Path, port: int, log: Callable[[str], None],
          trusted: Callable[[str], bool] = trusted_phone, trust_this_machine: bool = True,
          tv: Callable[..., dict] | None = None) -> ThreadingHTTPServer:
    """Start answering on `port` (0 picks a free one). Returns the server; .shutdown() stops it.
    `tv` does one of TV_ACTIONS and returns {"ok", "say"}: None for a console with no way
    to the TV."""
    itch = hub.sources.get("itch")

    def itch_only():
        if itch is None:
            raise Refused("This console does not get games from itch.io.")
        return itch

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "console-store"

        def log_message(self, *_args) -> None:  # the state is asked for twice a second
            pass

        def _send(self, status: int, body: bytes, kind: str, keep: bool = False) -> None:
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "max-age=86400" if keep else "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, status: int, data: dict) -> None:
            self._send(status, json.dumps(data).encode("utf-8"), "application/json")

        def do_GET(self) -> None:
            path = self.path.split("?", 1)[0]
            if path in ("/", "/index.html"):
                try:
                    self._send(200, themed(page.read_bytes()), "text/html; charset=utf-8")
                except OSError:
                    self._send(500, b"the store's page is missing", "text/plain")
            elif path in FONTS:
                try:
                    self._send(200, (page.parent / path[1:]).read_bytes(), "font/ttf", keep=True)
                except OSError:
                    self._send(404, b"", "text/plain")
            elif path == "/api/state":
                try:
                    self._json(200, hub.state(self._source()))
                except Refused as error:
                    self._json(400, {"error": str(error)})
            elif path == "/api/owned":
                try:
                    self._json(200, itch_only().owned())
                except Refused as error:
                    self._json(400, {"error": str(error)})
            elif path == "/api/pairing":
                # The secret for the TV's code: the TV's screen asks, from this machine.
                # A phone asking is told nothing, or it could pair itself.
                if self.client_address[0] in ("127.0.0.1", "::1") and trust_this_machine:
                    self._json(200, {"pair": hub.pairing})
                else:
                    self._send(404, b"", "text/plain")
            elif path == "/api/shelf":
                asked = self._asked()
                try:
                    source = hub.get(self._source() or "itch")
                except Refused as error:
                    self._json(400, {"error": str(error)})
                    return
                self._json(200, source.shelf((asked.get("section") or [""])[0] or None,
                                             (asked.get("filter") or ["all"])[0]))
            elif path.startswith("/covers/"):
                file = hub.cover_file(urllib.parse.unquote(path[len("/covers/"):]))
                if file is None:
                    self._send(404, b"", "text/plain")
                else:
                    self._send(200, file.read_bytes(), KINDS.get(file.suffix, "application/octet-stream"))
            else:
                self._send(404, b"", "text/plain")

        def _asked(self) -> dict:
            return urllib.parse.parse_qs(self.path.split("?", 1)[1] if "?" in self.path else "",
                                         keep_blank_values=True)

        def _source(self) -> str:
            """The source the address names: itch.io when it names none, "" for the
            choice of sources."""
            return (self._asked().get("source") or ["itch"])[0]

        def do_POST(self) -> None:
            path = self.path.split("?", 1)[0]
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = -1
            kind = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            if kind != "application/json" or not 0 <= length <= MAX_BODY:
                self.close_connection = True
                self._json(400, {"error": "Send JSON."})
                return
            try:
                body = json.loads(self.rfile.read(length) or b"{}")
            except ValueError:
                body = None
            if not isinstance(body, dict):
                self._json(400, {"error": "Send a JSON object."})
                return
            here = self.client_address[0] in ("127.0.0.1", "::1") and trust_this_machine
            if path in GUARDED and not here and not trusted(self.headers.get("X-Console-Phone") or ""):
                log(f"{path}: refused, the phone is not trusted")
                self._json(403, {"error": UNTRUSTED, "untrusted": True})
                return
            try:
                answer = self._do(path, body)
                if path not in NO_PRESS:
                    hub.pressed(moved=path in MOVES)
                self._json(200, answer)
            except Refused as error:
                self._json(400, {"error": str(error)})
            except KeyError:
                self._send(404, b"", "text/plain")
            except Exception as error:  # say so on the phone, and keep serving
                log(f"{path}: unexpected {error!r}")
                self._json(500, {"error": "The store hit a problem. See its log."})

        def _do(self, path: str, body: dict) -> dict:
            source = hub.get(body.get("source", "itch")) if path in SOURCED else None
            if path.startswith("/api/signin") or path in ("/api/signout", "/api/owned/again"):
                if not hasattr(source, "signin_start"):
                    raise Refused("Nobody signs in to get games from there.")
            if path == "/api/signin/start":
                return source.signin_start()
            if path == "/api/signin":
                return source.signin_finish(code=str(body.get("code") or ""), key=str(body.get("key") or ""))
            if path.startswith("/api/lists/") and not hasattr(source, "add_list"):
                raise Refused("That place takes no lists of games.")
            if path == "/api/lists/add":
                return dict(source.add_list(body.get("url")), ok=True)
            if path == "/api/signout":
                source.signout()
            elif path == "/api/lists/remove":
                source.remove_list(body.get("id"))
            elif path == "/api/install":
                if "itch" in body and source is itch:  # one of the account's games, not tested
                    itch.install_untested(body.get("itch"))
                else:
                    source.install(body.get("id"))
            elif path == "/api/update":
                source.update(body.get("id"))
            elif path == "/api/cancel":
                source.cancel(body.get("id"))
            elif path == "/api/remove":
                source.remove(body.get("id"))
            elif path == "/api/source":
                hub.choose(body.get("source"))
            elif path == "/api/turn-on":  # a source that is off on this console
                hub.turn_on(body.get("source"))
            elif path == "/api/leave":
                hub.leave.set()
            elif path == "/api/play":
                return dict(hub.play(body.get("source", "itch"), body.get("id")), ok=True)
            elif path == "/api/tv":
                action, arg = body.get("do"), body.get("arg", "")
                if action not in TV_ACTIONS or not isinstance(arg, str) or len(arg) > 40:
                    raise Refused("The console does not know that.")
                if tv is None:
                    return {"ok": False, "say": "This console cannot reach the TV."}
                result = tv(action, arg) if arg else tv(action)
                answer = {"ok": result.get("ok") is True, "say": str(result.get("say") or "")}
                answer.update({more: result[more] for more in TV_MORE if isinstance(result.get(more), (dict, str))})
                return answer
            elif path == "/api/pair":
                # A phone opened the page from the TV's code: it can see the TV.
                token = self.headers.get("X-Console-Phone") or ""
                if not hub.paired(body.get("pair")):
                    raise Refused("That code has been used. Scan the one on the TV now.")
                if not trust_phone(token):
                    raise Refused("This phone's browser keeps no settings, so it cannot be trusted.")
                log("a phone scanned the TV's code, and is trusted")
            elif path == "/api/section":
                source.choose_section(body.get("section"), body.get("filter"))
            elif path == "/api/owned/again":
                return {"ok": True, "asking": source.refresh_owned()}
            elif path == "/api/search":
                if not hasattr(source, "search"):
                    raise Refused("There is no searching there.")
                return dict(source.search(body.get("q")), ok=True)
            else:
                raise KeyError(path)
            return {"ok": True}

    server = QuietServer(("0.0.0.0", port), Handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
