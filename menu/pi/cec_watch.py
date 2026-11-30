#!/usr/bin/env python3
"""Listens to the TV over HDMI-CEC for the console: whether the TV is showing it.

session.py runs this on a thread for as long as the console is up. It joins each HDMI
port's CEC adapter as a follower (CEC_MODE_FOLLOWER, which needs no root, where
cec-ctl's monitor does), hears what the TV says to the console and to everyone, and
keeps tv_remote.TV_AWAY there while the TV is not showing the console:

    the TV lets go of the port (it is off, or unplugged)           away
    the TV says Standby, or reports its power as standby           away
    another device says it is the active source                    away
    the TV routes to another input (Routing Change or Information,
      Set Stream Path, to an address not the console's)            away
    the TV takes the port back (on again)                          shown, as far as it knows
    the TV routes to the console's address                         shown

The menu rests while it is there (launcher.gd), and tv_remote.py's Show and Off set it
too: what they did is taken as it is found.

A follower must also answer what the kernel answered for the console while there was
none: a message sent to the console that nothing handles gets Feature Abort, as it did.
And asked for the console's path (Set Stream Path), the console says it is the active
source, as CEC asks of a player. Every message heard is logged, so what a TV sends is
known from the console's log.

    python3 cec_watch.py      listens, and prints what it hears and decides (Ctrl+C ends it)
"""
from __future__ import annotations

import errno
import fcntl
import glob
import os
import select
import struct
import sys
import time
from pathlib import Path
from typing import Callable, Optional

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import tv_remote  # noqa: E402


def _ioc(direction: int, number: int, size: int) -> int:
    return (direction << 30) | (size << 16) | (ord("a") << 8) | number


# struct cec_msg (linux/cec.h): tx_ts, rx_ts, len, timeout, sequence, flags, msg[16],
# reply, rx_status, tx_status and four counts; 56 bytes with its padding.
MSG = struct.Struct("=QQIIII16s7Bx")
# struct cec_event: ts, event, flags, and a union of 64 bytes, whose state change is
# phys_addr, log_addr_mask, have_conn_info.
EVENT = struct.Struct("=QII64s")
STATE = struct.Struct("=HHH")
CEC_TRANSMIT, CEC_RECEIVE, CEC_DQEVENT = _ioc(3, 5, MSG.size), _ioc(3, 6, MSG.size), _ioc(3, 7, EVENT.size)
CEC_S_MODE = _ioc(1, 9, 4)
MODE = 0x01 | 0x10  # CEC_MODE_INITIATOR | CEC_MODE_FOLLOWER
EVENT_STATE_CHANGE = 1
EVENT_FIRST = 0x01  # CEC_EVENT_FL_INITIAL_STATE
RX_OK = 0x01
NO_ADDRESS = 0xFFFF
BROADCAST, UNREGISTERED, TV = 0xF, 0xF, 0x0

# The messages it acts on (CEC's opcodes).
FEATURE_ABORT, IMAGE_VIEW_ON, STANDBY = 0x00, 0x04, 0x36
USER_CONTROL_PRESSED, USER_CONTROL_RELEASED = 0x44, 0x45
ROUTING_CHANGE, ROUTING_INFORMATION, ACTIVE_SOURCE = 0x80, 0x81, 0x82
SET_STREAM_PATH, REPORT_POWER_STATUS = 0x86, 0x90
# Sent to the console and never Feature Aborted: the remote's keys (the kernel's own
# work), a refusal, and Standby.
NEVER_ABORTED = {FEATURE_ABORT, USER_CONTROL_PRESSED, USER_CONTROL_RELEASED, STANDBY}
NAMES = {
    0x00: "Feature Abort", 0x04: "Image View On", 0x0D: "Text View On", 0x1A: "Give Deck Status",
    0x32: "Set Menu Language", 0x36: "Standby", 0x41: "Play", 0x42: "Deck Control", 0x44: "User Control Pressed",
    0x45: "User Control Released", 0x46: "Give OSD Name", 0x47: "Set OSD Name", 0x80: "Routing Change",
    0x81: "Routing Information", 0x82: "Active Source", 0x83: "Give Physical Address",
    0x84: "Report Physical Address", 0x85: "Request Active Source", 0x86: "Set Stream Path",
    0x87: "Device Vendor ID", 0x89: "Vendor Command", 0x8A: "Vendor Remote Button Down",
    0x8B: "Vendor Remote Button Up", 0x8C: "Give Device Vendor ID", 0x8D: "Menu Request",
    0x8F: "Give Device Power Status", 0x90: "Report Power Status", 0x91: "Get Menu Language",
    0x9D: "Inactive Source", 0x9E: "CEC Version", 0x9F: "Get CEC Version", 0xA0: "Vendor Command With ID",
}


def address_words(address: int) -> str:
    return ".".join(f"{(address >> shift) & 0xF:x}" for shift in (12, 8, 4, 0))


class Follower:
    """What one adapter's follower knows, and does with what it hears. No device here:
    `send` transmits a message (bytes), so this can be tested with none."""

    def __init__(self, name: str, send: Callable[[bytes], None], log: Callable[[str], None]) -> None:
        self.name = name
        self.send = send
        self.log = log
        self.address: Optional[int] = None  # the console's place on the TV's inputs; None: no TV
        self.ours: Optional[int] = None  # the console's logical address on this bus
        self.away = False

    def state(self, address: int, mask: int, first: bool = False) -> None:
        """The adapter's state changed: the TV took the port, or let it go. `first`: as
        it was when the follower began listening."""
        had = self.address
        self.address = None if address == NO_ADDRESS else address
        self.ours = (mask & -mask).bit_length() - 1 if mask else None
        if first:
            self.log(f"CEC {self.name}: listening; " + (f"the console is at {address_words(address)}"
                                                         if self.address is not None else "no TV on the port"))
        elif self.address is None and had is not None:
            self._away(True, "the TV let go of the port (off, or unplugged)")
        elif self.address is not None and had is None:
            self._away(False, f"the TV took the port back ({address_words(address)})")

    def heard(self, message: bytes) -> None:
        if len(message) < 2:
            return  # a poll
        sender, to, opcode, args = message[0] >> 4, message[0] & 0xF, message[1], message[2:]
        self.log(f"CEC {self.name}: {sender:x} to {to:x}: {NAMES.get(opcode, f'0x{opcode:02x}')}"
                 + (f" {args.hex()}" if args else ""))
        path = int.from_bytes(args[:2], "big") if len(args) >= 2 else None
        if opcode == STANDBY and sender == TV:
            self._away(True, "the TV went to standby")
        elif opcode == REPORT_POWER_STATUS and sender == TV and args[:1] in (b"\x01", b"\x03"):
            self._away(True, "the TV says it is in standby")
        elif opcode == ACTIVE_SOURCE and path is not None:
            self._routed(path, f"{sender:x} says it is the active source")
        elif opcode in (ROUTING_CHANGE, ROUTING_INFORMATION) and path is not None:
            new = int.from_bytes(args[2:4], "big") if opcode == ROUTING_CHANGE and len(args) >= 4 else path
            self._routed(new, "the TV routes to " + address_words(new))
        elif opcode == SET_STREAM_PATH and path is not None:
            self._routed(path, "the TV asks for " + address_words(path))
            if path == self.address and self.ours is not None:
                # Asked for the console's path: it says it is the source, as a player must.
                self.send(bytes([(self.ours << 4) | BROADCAST, ACTIVE_SOURCE]) + path.to_bytes(2, "big"))
        elif to == self.ours and to != BROADCAST and sender != UNREGISTERED and opcode not in NEVER_ABORTED:
            # Nothing here handles it, and the kernel no longer refuses it for the console.
            self.send(bytes([(to << 4) | sender, FEATURE_ABORT, opcode, 0x00]))

    def _routed(self, path: int, why: str) -> None:
        if self.address is not None:
            self._away(path != self.address, why)

    def _away(self, away: bool, why: str) -> None:
        if away != self.away:
            self.away = away
            self.log(f"CEC {self.name}: {'away' if away else 'showing the console'}: {why}")

    def showing(self) -> bool:
        return self.address is not None and not self.away


def run(log: Callable[[str], None] = print, adapters: Optional[list] = None,
        stop: Optional[Callable[[], bool]] = None) -> None:
    """Listens on every CEC adapter until `stop` says so (never, for the session), and
    keeps tv_remote.TV_AWAY as they say. Returns at once if there is none to listen on."""
    opened: dict[int, Follower] = {}
    for path in sorted(glob.glob("/dev/cec[0-9]*")) if adapters is None else adapters:
        try:
            fd = os.open(path, os.O_RDWR | os.O_NONBLOCK)
            fcntl.ioctl(fd, CEC_S_MODE, struct.pack("=I", MODE))
        except OSError as error:
            log(f"CEC {path}: cannot listen ({error})")
            continue
        opened[fd] = Follower(Path(path).name, lambda raw, fd=fd: _transmit(fd, raw, log), log)
    if not opened:
        return
    poller = select.poll()
    for fd in opened:
        poller.register(fd, select.POLLIN | select.POLLPRI)
    written: Optional[bool] = None
    try:
        while not (stop and stop()):
            for fd, events in poller.poll(1000):
                follower = opened[fd]
                if events & select.POLLPRI:
                    _events(fd, follower)
                if events & select.POLLIN:
                    _messages(fd, follower)
            # Show and Off on a phone set it too: what is found is taken as it is.
            found = tv_remote.TV_AWAY.exists()
            if written is not None and found != written:
                for follower in opened.values():
                    follower.away = found
            away = not any(follower.showing() for follower in opened.values())
            if away != found or written is None:
                tv_remote.mark_away(away)
            written = away
    finally:
        for fd in opened:
            os.close(fd)


def _events(fd: int, follower: Follower) -> None:
    while True:
        buffer = bytearray(EVENT.size)
        try:
            fcntl.ioctl(fd, CEC_DQEVENT, buffer)
        except OSError as error:
            if error.errno != errno.EAGAIN:
                follower.log(f"CEC {follower.name}: {error}")
            return
        _, event, flags, union = EVENT.unpack(buffer)
        if event == EVENT_STATE_CHANGE:
            address, mask, _ = STATE.unpack(union[:STATE.size])
            follower.state(address, mask, first=bool(flags & EVENT_FIRST))


def _messages(fd: int, follower: Follower) -> None:
    while True:
        buffer = bytearray(MSG.size)
        try:
            fcntl.ioctl(fd, CEC_RECEIVE, buffer)
        except OSError as error:
            if error.errno != errno.EAGAIN:
                follower.log(f"CEC {follower.name}: {error}")
            return
        fields = MSG.unpack(buffer)
        length, data, rx_status = fields[2], fields[6], fields[8]
        if rx_status & RX_OK:  # not the result of something sent
            follower.heard(bytes(data[:length]))


def _transmit(fd: int, raw: bytes, log: Callable[[str], None]) -> None:
    buffer = bytearray(MSG.pack(0, 0, len(raw), 0, 0, 0, raw.ljust(16, b"\0"), 0, 0, 0, 0, 0, 0, 0))
    try:
        fcntl.ioctl(fd, CEC_TRANSMIT, buffer)
    except OSError as error:
        log(f"CEC: could not send {raw.hex()}: {error}")


if __name__ == "__main__":
    try:
        run(lambda line: print(time.strftime("%H:%M:%S"), line, flush=True))
    except KeyboardInterrupt:
        pass
