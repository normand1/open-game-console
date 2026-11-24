"""What this console is: its board, and the memory it runs with.

Each game in the index lists the hardware it was tested on (`tested_on`, catalogue.py),
and the store compares that with this console to say whether a game is certified for
it, should run on it, or is unknown on it (catalogue.fit).

The board comes from the revision code in /proc/cpuinfo, which names the model and is
the same on every Pi of that model. The memory is what the system has to run with
(/proc/meminfo), rounded up to the sizes boards are sold in: a Pi held to less than it
has (config.txt's total_mem, as the dev Pi is held to 1 GB of its 4) counts as the
smaller one, since that is what a game gets.

STORE_HARDWARE="BOARD:GB" stands in for the real thing, for tests and for trying the
badges on a Mac: "Raspberry Pi 5:4". "none" is hardware the store does not know.
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Optional

from catalogue import BOARDS, MEMORY_SIZES

# The model in a new-style revision code (bits 4 to 11), as the Raspberry Pi
# documentation lists them, by the names catalogue.BOARDS uses.
MODELS = {
    0x08: "Raspberry Pi 3 Model B", 0x0A: "Compute Module 3", 0x0D: "Raspberry Pi 3 Model B+",
    0x0E: "Raspberry Pi 3 Model A+", 0x10: "Compute Module 3+", 0x12: "Raspberry Pi Zero 2 W",
    0x11: "Raspberry Pi 4 Model B", 0x13: "Raspberry Pi 400", 0x14: "Compute Module 4",
    0x15: "Compute Module 4", 0x17: "Raspberry Pi 5", 0x18: "Compute Module 5", 0x19: "Raspberry Pi 500",
}


def board_of(revision: int) -> Optional[str]:
    if not revision & (1 << 23):  # an old-style code: a Pi before the 3, none of ours
        return None
    return MODELS.get((revision >> 4) & 0xFF)


def memory_class(kilobytes: int) -> float:
    """The smallest size a board is sold in that holds `kilobytes`: what is left after
    the firmware's share, 0.88 GB on a Pi held to 1 GB, is still a 1 GB console."""
    gigabytes = kilobytes / (1024 * 1024)
    return next((size for size in MEMORY_SIZES if gigabytes <= size), MEMORY_SIZES[-1])


def detect(proc: Path = Path("/proc")) -> Optional[dict]:
    """{"board": a name in catalogue.BOARDS, "memory": GB}, or None when this is not a
    board the index can name."""
    stand_in = os.environ.get("STORE_HARDWARE", "")
    if stand_in:
        if stand_in == "none":
            return None
        board, _, memory = stand_in.rpartition(":")
        if board in BOARDS and memory.replace(".", "", 1).isdigit():
            return {"board": board, "memory": float(memory) if "." in memory else int(memory)}
        return None
    try:
        cpuinfo = (proc / "cpuinfo").read_text()
        meminfo = (proc / "meminfo").read_text()
    except OSError:
        return None
    revision = re.search(r"^Revision\s*:\s*([0-9a-fA-F]+)", cpuinfo, re.M)
    total = re.search(r"^MemTotal:\s*(\d+)\s*kB", meminfo, re.M)
    board = board_of(int(revision[1], 16)) if revision else None
    if board is None or total is None:
        return None
    return {"board": board, "memory": memory_class(int(total[1]))}
