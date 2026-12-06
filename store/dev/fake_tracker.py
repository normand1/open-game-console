"""Stand-ins for what fetching the hand tracker runs (pi/backend/tracker.py), and for a
game's zip as its maker publishes it: for the tests (test_motion.py) and the demo
(demo.py). Nothing here reaches PyPI or installs anything.

put(folder) writes a stand-in for `python3`, good only for `-m venv DIR`: the
environment it makes holds a stand-in pip, which prints what pip prints as it
downloads and installs, writes what it was asked in DIR/pip.log, and "installs" the
tracker as a script that says its version. What the stand-in pip reads from the
environment:

    PIP_IS      the version it says it is (25.1.1)
    PIP_FAILS   set: it fails as pip does for a version that does not exist
    PIP_SLOW    seconds to wait in the middle of each download (0)
    PIP_PACE    seconds between the lines it prints, to watch the bars move (0)
"""
import io
import json
import stat
import zipfile
from pathlib import Path

FAKE_PIP = r"""#!/bin/sh
here=$(cd "$(dirname "$0")/.." && pwd)
if [ "$1" = "--version" ]; then echo "pip ${PIP_IS:-25.1.1} from $here (python 3.13)"; exit 0; fi
echo "$@" >> "$here/pip.log"
if [ -n "${PIP_FAILS:-}" ]; then
  echo "ERROR: Could not find a version that satisfies the requirement numpy==2.5.5"
  exit 1
fi
last=""
for word in "$@"; do last=$word; done
case "$last" in
  *.whl)
    version=$(basename "$last" | cut -d- -f2)
    sleep "${PIP_PACE:-0}"
    mkdir -p "$here/lib/python3.13/site-packages/open_game_console_motion-$version.dist-info"
    printf '#!/bin/sh\necho "console-motion %s (protocol 1)"\n' "$version" > "$here/bin/console-motion"
    chmod +x "$here/bin/console-motion"
    echo "Successfully installed open-game-console-motion-$version" ;;
  *)
    for need in "$@"; do
      case "$need" in *==*) ;; *) continue ;; esac
      echo "Collecting $need"
      file="${need%%==*}-${need##*==}-cp313-cp313-manylinux_2_28_aarch64.whl"
      echo "  Downloading $file.metadata (9.1 kB)"
      echo "  Downloading $file (14.6 MB)"
      echo "Progress 0 of 200"
      sleep "${PIP_PACE:-0}"
      echo "Progress 100 of 200"
      sleep "${PIP_SLOW:-0}"
      sleep "${PIP_PACE:-0}"
      echo "Progress 200 of 200"
    done
    echo "Installing collected packages: numpy"
    sleep "${PIP_PACE:-0}"
    echo "Successfully installed numpy-2.5.5" ;;
esac
"""
FAKE_PYTHON = """#!/bin/sh
# Stands in for `python3 -m venv DIR`.
[ "$1" = "-m" ] && [ "$2" = "venv" ] || exit 2
mkdir -p "$3/bin" "$3/lib/python3.13/site-packages"
cp "{pip}" "$3/bin/pip"
chmod +x "$3/bin/pip"
"""


def put(folder: Path) -> Path:
    """Writes the stand-ins in `folder`, and returns the one for python3."""
    pip = folder / "fake-pip"
    pip.write_text(FAKE_PIP)
    python = folder / "fake-python"
    python.write_text(FAKE_PYTHON.format(pip=pip))
    python.chmod(0o755)
    return python


def zipped(files: dict, links: dict = None) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as box:
        for name, data in files.items():
            box.writestr(name, data)
        for name, to in (links or {}).items():
            info = zipfile.ZipInfo(name)
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
            box.writestr(info, to)
    return out.getvalue()


def cartridge(title: str, more: dict = None, inside: str = "") -> bytes:
    """A game's zip as its maker publishes it: the game's folder, game.json and all."""
    listing = {"title": title, "info": "Camera, and a gamepad to leave", "input": ["hands"],
               "command": "$GODOT --display-driver wayland --rendering-driver opengl3_es --path app"}
    files = {"game.json": json.dumps(listing), "cover.png": b"\x89PNG\r\n\x1a\n" + b"c" * 20,
             "app/project.godot": "[application]\n", "app/main.gd": "extends Node\n"}
    files.update(more or {})
    return zipped({inside + name: data for name, data in files.items()})
