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
  - libstdc++.so.6 and libgcc_s: GPL 3, with the GCC Runtime Library Exception.
    https://www.gnu.org/licenses/gpl-3.0.html
    https://www.gnu.org/licenses/gcc-exception-3.1.html
  - libstdc++.so.5 (GCC 3.3): GPL 2 or later, with its files' own exception.
    https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
  - OpenSSL 1.0 and 1.1: the OpenSSL and SSLeay licences. This product includes
    software developed by the OpenSSL Project for use in the OpenSSL Toolkit, and
    cryptographic software written by Eric Young (eay@cryptsoft.com).
    http://www.openssl.org/
    https://github.com/openssl/openssl/blob/OpenSSL_1_1_1-stable/LICENSE
  - libpng 1.2: the libpng licence.
    https://github.com/pnggroup/libpng/blob/libpng12/LICENSE
  - zlib: the zlib licence.
    https://zlib.net/zlib_license.html
  - mbed TLS 2.28: Apache License 2.0.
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
- The libraries Box64 carries are other people's builds, as Box64's own source has
  them. Where each was built, and its source:
  - libstdc++.so.6 and libgcc_s, 64-bit: Debian's gcc-15, 15.2.0-12.
    https://sources.debian.org/src/gcc-15/15.2.0-12/
  - The same two, 32-bit: Ubuntu's gcc-8, 8.3.0-6ubuntu1~18.04.1.
    https://launchpad.net/ubuntu/+source/gcc-8/8.3.0-6ubuntu1~18.04.1
  - libstdc++.so.5, 32-bit: Debian's gcc-3.3, 1:3.3.6ds1-30.
    https://sources.debian.org/src/gcc-3.3/1:3.3.6ds1-30/
  - libstdc++.so.5, 64-bit: Mageia 9's build of GCC 3.3.6, 3.3.6-19.mga9. Its own
    source package was not found; GCC's 3.3.6 is here:
    https://gcc.gnu.org/pub/gcc/releases/gcc-3.3.6/
  - OpenSSL 1.0.1 and 1.1.1n:
    https://www.openssl.org/source/old/
  - mbed TLS 2.28.3, libpng 1.2.54, zlib 1.2.3.4 and libunwind:
    https://github.com/Mbed-TLS/mbedtls/tree/v2.28.3
    https://github.com/pnggroup/libpng/tree/v1.2.54
    https://github.com/madler/zlib/tree/v1.2.3.4
    https://github.com/libunwind/libunwind

## The licences' own words

The texts of the licences named above for butler, Box64 and the libraries it carries
are files on the console, in ~/console/launcher/licences. Godot's are in the engine.
