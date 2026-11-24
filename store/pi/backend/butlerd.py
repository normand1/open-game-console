"""A client for butler's daemon, itch.io's own installer.

The daemon is the way itch.io supports for a launcher to sign in, download and install
(https://itch.io/docs/butler/launcher-integration.html). It speaks JSON-RPC 2.0 over a
local TCP socket, one JSON object per line, in both directions: we send requests, and
during a long call the daemon sends notifications (progress) and now and then a request
of its own that wants an answer.

Nothing here knows about the store. `Butlerd(command)` takes the whole command line, so
the tests run a stand-in daemon through the same code.
"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import threading
from typing import Callable, Optional

LISTEN = "butlerd/listen-notification"
# What JSON-RPC calls "no such method": our answer to a request nobody here handles.
NOT_HANDLED = -32601


class ButlerError(Exception):
    """A call the daemon answered with an error."""

    def __init__(self, method: str, error: dict) -> None:
        self.method = method
        self.code = error.get("code")
        self.data = error.get("data") or {}
        api = self.data.get("apiError") or {}
        # itch.io's own words, when it sent some: they are written for the user.
        self.messages = [str(m) for m in api.get("messages") or []]
        self.status = api.get("statusCode")
        text = self.messages[0] if self.messages else str(error.get("message") or "butler failed")
        super().__init__(text)


class ButlerGone(Exception):
    """The daemon stopped, or never started."""


class _Call:
    def __init__(self, method: str, notify, answer) -> None:
        self.method = method
        self.notify = notify
        self.answer = answer
        self.done = threading.Event()
        self.message: Optional[dict] = None


def daemon_command(butler: str, dbpath: str, user_agent: str) -> list[str]:
    """The command line itch's launcher guide gives for a launcher's daemon."""
    return [
        butler, "daemon", "--json", "--transport", "tcp", "--keep-alive",
        "--dbpath", dbpath,
        "--address", "https://itch.io",
        "--user-agent", user_agent,
        # The daemon stops when we do, however we go.
        "--destiny-pid", str(os.getpid()),
        # A small footprint over speed: it shares a Pi with the screen.
        "--low-power",
        # Never --log: that prints every request, sign-in ones included.
    ]


class Butlerd:
    def __init__(self, command: list[str], log: Callable[[str], None] = print) -> None:
        self.command = command
        self.log = log
        self.process: Optional[subprocess.Popen] = None
        self._socket: Optional[socket.socket] = None
        self._send = threading.Lock()
        self._lock = threading.Lock()
        self._calls: dict[int, _Call] = {}
        self._next = 0
        self._gone = False

    # ------------------------------------------------------------------ starting

    def start(self, timeout: float = 20.0) -> None:
        """Start the daemon, find where it listens, connect and give it its secret."""
        try:
            # Addresses looked up as the system does (glibc's getaddrinfo, not Go's own
            # resolver), which puts IPv4 first on a network with no IPv6: butler was
            # seen to try a download server's IPv6 address and fail on such a network.
            self.process = subprocess.Popen(
                self.command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace",
                env=dict(os.environ, GODEBUG="netdns=cgo"))
        except OSError as error:
            raise ButlerGone(f"could not start butler: {error}") from error

        found: dict = {}
        ready = threading.Event()

        def drain() -> None:
            # The first lines say where to connect; the rest is the daemon's log, read
            # for as long as it runs so its pipe never fills.
            assert self.process and self.process.stdout
            try:
                for line in self.process.stdout:
                    try:
                        said = json.loads(line)
                    except ValueError:
                        continue
                    if not isinstance(said, dict):
                        continue
                    if said.get("type") == LISTEN and not ready.is_set():
                        found.update(said)
                        ready.set()
                    elif said.get("type") == "log" and said.get("level") in ("warning", "warn", "error"):
                        self.log(f"butler: {said.get('message')}")
            except (OSError, ValueError):  # closed under us, in close()
                pass
            ready.set()  # it ended: wake whoever is waiting, with nothing found

        threading.Thread(target=drain, daemon=True).start()
        if not ready.wait(timeout) or "secret" not in found:
            self.close()
            raise ButlerGone("butler started but never said where it listens")

        host, _, port = str((found.get("tcp") or {}).get("address", "")).rpartition(":")
        try:
            self._socket = socket.create_connection((host or "127.0.0.1", int(port)), timeout=10)
        except (OSError, ValueError) as error:
            self.close()
            raise ButlerGone(f"could not reach butler at {host}:{port}: {error}") from error
        self._socket.settimeout(None)
        threading.Thread(target=self._read, daemon=True).start()
        self.call("Meta.Authenticate", {"secret": found["secret"]}, timeout=10)

    def alive(self) -> bool:
        return not self._gone and self.process is not None and self.process.poll() is None

    def close(self) -> None:
        self._gone = True
        if self._socket is not None:
            try:
                self._socket.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            self._socket.close()
        if self.process is not None:
            if self.process.poll() is None:
                self.process.terminate()
                try:
                    self.process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait()
            if self.process.stdout is not None:
                try:
                    self.process.stdout.close()
                except OSError:
                    pass

    # ------------------------------------------------------------------- calling

    def call(self, method: str, params: Optional[dict] = None, *,
             notify: Optional[Callable[[str, dict], None]] = None,
             answer: Optional[Callable[[str, dict], Optional[dict]]] = None,
             timeout: Optional[float] = None) -> dict:
        """Send a request and wait for its result.

        `notify(method, params)` hears every notification that arrives meanwhile.
        `answer(method, params)` is asked the daemon's own requests, and returns the
        result to send back, or None to leave it to another call.
        """
        if self._gone or self._socket is None:
            raise ButlerGone("butler is not running")
        call = _Call(method, notify, answer)
        with self._lock:
            self._next += 1
            number = self._next
            self._calls[number] = call
        self._write({"jsonrpc": "2.0", "id": number, "method": method, "params": params or {}})
        if not call.done.wait(timeout):
            with self._lock:
                self._calls.pop(number, None)
            raise TimeoutError(f"butler did not answer {method} in {timeout:g} s")
        message = call.message
        if message is None:
            raise ButlerGone(f"butler stopped during {method}")
        if "error" in message:
            raise ButlerError(method, message["error"] or {})
        result = message.get("result")
        return result if isinstance(result, dict) else {}

    def _write(self, message: dict) -> None:
        data = (json.dumps(message, separators=(",", ":")) + "\n").encode("utf-8")
        try:
            with self._send:
                assert self._socket is not None
                self._socket.sendall(data)
        except OSError as error:
            raise ButlerGone(f"lost the line to butler: {error}") from error

    # ------------------------------------------------------------------- reading

    def _read(self) -> None:
        assert self._socket is not None
        try:
            with self._socket.makefile("r", encoding="utf-8", errors="replace", newline="\n") as lines:
                for line in lines:
                    try:
                        message = json.loads(line)
                    except ValueError:
                        continue
                    if isinstance(message, dict):
                        self._take(message)
        except OSError:
            pass
        finally:
            # Whoever is still waiting gets "butler stopped".
            self._gone = True
            with self._lock:
                waiting = list(self._calls.values())
                self._calls.clear()
            for call in waiting:
                call.done.set()

    def _take(self, message: dict) -> None:
        method = message.get("method")
        if method is None:
            with self._lock:
                call = self._calls.pop(message.get("id"), None)
            if call is not None:
                call.message = message
                call.done.set()
            return

        params = message.get("params")
        if not isinstance(params, dict):
            params = {}
        with self._lock:
            listening = list(self._calls.values())

        if "id" not in message:  # a notification
            if method == "Log" and params.get("level") in ("warning", "warn", "error"):
                self.log(f"butler: {params.get('message')}")
            for call in listening:
                if call.notify is not None:
                    try:
                        call.notify(method, params)
                    except Exception as error:  # a handler's bug must not stop the reader
                        self.log(f"handling {method}: {error!r}")
            return

        # The daemon asks us something in the middle of one of our calls.
        reply: dict = {"jsonrpc": "2.0", "id": message["id"]}
        result = None
        for call in reversed(listening):
            if call.answer is None:
                continue
            try:
                result = call.answer(method, params)
            except Exception as error:
                self.log(f"answering {method}: {error!r}")
            if result is not None:
                break
        if result is None:
            reply["error"] = {"code": NOT_HANDLED, "message": f"{method} is not handled here"}
        else:
            reply["result"] = result
        try:
            self._write(reply)
        except ButlerGone:
            pass
