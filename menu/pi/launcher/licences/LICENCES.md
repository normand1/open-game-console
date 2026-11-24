# Licences

What this console carries of other people's work, the licence each comes under, and
where that licence can be read. Menu, then Licences, shows this list.

## On every console

- **Godot Engine 4.7.2** (runs the menu and the store's screen): MIT.
  https://godotengine.org/license
  Godot contains many smaller parts under their own licences:
  https://github.com/godotengine/godot/blob/4.7.2-stable/COPYRIGHT.txt
- **Jersey 10 and Jersey 25** (the fonts): SIL Open Font License 1.1.
  https://openfontlicense.org/open-font-license-official-text/
- **butler** (itch.io's installer): MIT.
  https://github.com/itchio/butler/blob/master/LICENSE
- **Box64 0.4.4** (runs x86 Linux games): MIT.
  https://github.com/ptitSeb/box64/blob/v0.4.4/LICENSE
- **The libraries Box64 carries for x86 programs**:
  - libstdc++ and libgcc_s: GPL 3 with the GCC Runtime Library Exception 3.1.
    https://www.gnu.org/licenses/gpl-3.0.html
    https://www.gnu.org/licenses/gcc-exception-3.1.html
  - OpenSSL 1.0 and 1.1: the OpenSSL and SSLeay licences.
    https://github.com/openssl/openssl/blob/OpenSSL_1_1_1-stable/LICENSE
  - libpng 1.2: the libpng licence.
    https://github.com/pnggroup/libpng/blob/libpng12/LICENSE
  - zlib: the zlib licence.
    https://zlib.net/zlib_license.html
  - mbed TLS: Apache License 2.0.
    https://www.apache.org/licenses/LICENSE-2.0
  - libunwind: MIT.
    https://github.com/libunwind/libunwind/blob/master/LICENSE
- **Raspberry Pi OS (Debian 13, trixie)**, with Python, cage, Mesa, NetworkManager and
  the rest of the system: each package under its own licence, most GPL, LGPL, MIT or
  BSD. Each package's terms are on the console, in /usr/share/doc/PACKAGE/copyright.
  https://www.debian.org/legal/licenses/
- **The Linux kernel**: GNU GPL 2.
  https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
- **The Raspberry Pi's firmware**: its own licence.
  https://github.com/raspberrypi/firmware/blob/master/boot/LICENCE.broadcom
- **Punch Quarry and Motion Tracking**: MediaPipe's palm and hand models and Google's
  MoveNet, Apache License 2.0; the hand tracker's Python packages, each under its own.
  https://www.apache.org/licenses/LICENSE-2.0
- Games installed from Get Games or a USB stick come under their own makers' terms.

## Where the source is

- Debian's packages: https://sources.debian.org/ , or on a console with a network,
  `apt-get source PACKAGE`.
- Raspberry Pi's own packages, kernel and firmware: https://archive.raspberrypi.com/debian/
  and https://github.com/raspberrypi/ .
- Godot: https://github.com/godotengine/godot (tag 4.7.2-stable).
- Box64: https://github.com/ptitSeb/box64 (v0.4.4). butler: https://github.com/itchio/butler .
