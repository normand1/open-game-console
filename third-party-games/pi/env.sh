# Environment for running the Windows build under Box64 + Wine. Source it.
export W=/home/pi/box64-test/wine-10.0-amd64-wow64
export WINEPREFIX=/home/pi/box64-test/prefix
export WINEARCH=win64
export PATH=$W/bin:$PATH
export BOX64_LOG=${BOX64_LOG:-0}
export BOX64_NOBANNER=1
export WINEDEBUG=${WINEDEBUG:--all}
export WINEDLLOVERRIDES="mscoree=d;mshtml=d;winemenubuilder.exe=d"
# Which Box64 runs a game: a launcher sets BOX64_WHICH=new for the v0.4.4 build in this folder;
# anything else is Debian 0.3.4 in /usr/bin.
if [ "$BOX64_WHICH" = new ]; then
  export BOX64BIN=/home/pi/box64-test/box64-0.4.4/build/box64
  export BOX64_LD_LIBRARY_PATH=/home/pi/box64-test/box64-0.4.4/x64lib:/usr/x86_64-linux-gnu/lib
  export BOX64_RCFILE=/home/pi/box64-test/box64-0.4.4/system/box64.box64rc
else
  export BOX64BIN=/usr/bin/box64
fi
