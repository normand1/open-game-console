#!/bin/sh
# Tests what the console writes into a system's boot files, on copies of them, so it
# needs no Pi and no Orange Pi:
#
#   sh pi/dev/test_boot_settings.sh
#
# setup-pi.sh's quiet boot, on each system it knows: Raspberry Pi OS (cmdline.txt and
# config.txt) and Armbian, on an Orange Pi 5 (armbianEnv.txt). Only that part of
# setup-pi.sh is run here, cut out of it by its headings. wifi-country.sh: the country
# kept through Raspberry Pi's own tool where there is one, and in Armbian's boot
# settings where there is not, with stand-ins for raspi-config, iw, rfkill and nmcli.
# streaming/setup-browser.sh: which packages it asks for on each system.
set -u

HERE=$(cd "$(dirname "$0")/.." && pwd)
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
BIN=$WORK/bin
mkdir -p "$BIN"

ran=0
failed=0
check() {  # check WHAT COMMAND...: the command says whether it holds
  ran=$((ran + 1))
  what=$1
  shift
  if "$@" >/dev/null 2>&1; then echo "ok    $what"; else echo "FAIL  $what"; failed=$((failed + 1)); fi
}
has_line() { grep -qxF -- "$1" "$2"; }
count_is() { [ "$(grep -c -- "$2" "$3")" = "$1" ]; }

# --- setup-pi.sh's quiet boot ---------------------------------------------------------
# The part between these two headings, run with the names the rest of setup-pi.sh gives it.
sed -n '/^# --- quiet boot/,/^# --- the menu, started by the system/p' "$HERE/setup-pi.sh" >"$WORK/quiet.sh"
check "setup-pi.sh still has its quiet boot between the two headings" grep -q armbian_set "$WORK/quiet.sh"
quiet() {  # quiet IMAGE: runs the quiet boot on the files in $WORK/boot
  SUDO="" IMAGE="$1" CMDLINE=$WORK/boot/cmdline.txt CONFIG=$WORK/boot/config.txt \
    ARMBIAN_ENV=$WORK/boot/armbianEnv.txt sh -eu "$WORK/quiet.sh"
}

# Armbian, as its image for an Orange Pi 5 has the file.
armbian() {
  rm -rf "$WORK/boot"
  mkdir -p "$WORK/boot"
  cat >"$WORK/boot/armbianEnv.txt" <<'EOF'
verbosity=1
bootlogo=false
console=both
extraargs=cma=256M
overlay_prefix=orangepi-5 rockchip-rk3588
fdtfile=rockchip/rk3588s-orangepi-5.dtb
rootdev=UUID=4c4891fe-c61d-4fdc-8a5f-b81cefffa204
rootfstype=ext4
EOF
}
ENV=$WORK/boot/armbianEnv.txt
armbian
cp "$ENV" "$WORK/as-it-came"
quiet "" >"$WORK/out" 2>&1
check "on Armbian it ends well" [ $? -eq 0 ]
check "the boot logo is turned on" has_line "bootlogo=true" "$ENV"
check "the kernel's console leaves the TV" has_line "console=serial" "$ENV"
check "the words are added to what extraargs had" \
  has_line "extraargs=cma=256M console=tty3 quiet vt.global_cursor_default=0" "$ENV"
check "each setting is there once" sh -c "[ \"\$(grep -c '^bootlogo=' '$ENV')\" = 1 ] && [ \"\$(grep -c '^console=' '$ENV')\" = 1 ] && [ \"\$(grep -c '^extraargs=' '$ENV')\" = 1 ]"
check "the root partition and the board's device tree are left as they were" \
  sh -c "grep -qxF 'rootdev=UUID=4c4891fe-c61d-4fdc-8a5f-b81cefffa204' '$ENV' && grep -qxF 'fdtfile=rockchip/rk3588s-orangepi-5.dtb' '$ENV' && grep -qxF 'overlay_prefix=orangepi-5 rockchip-rk3588' '$ENV'"
check "the file as it came is kept for undo" cmp -s "$WORK/as-it-came" "$ENV.before-console"
check "nothing half-written is left" [ ! -e "$ENV.part" ]
cp "$ENV" "$WORK/once"
quiet "" >"$WORK/out" 2>&1
check "run again, it changes nothing" cmp -s "$WORK/once" "$ENV"
check "and the copy for undo is still the first" cmp -s "$WORK/as-it-came" "$ENV.before-console"

armbian
quiet 1 >"$WORK/out" 2>&1
check "on an image being built the copy for undo is kept too (the file is whole there)" \
  cmp -s "$WORK/as-it-came" "$ENV.before-console"

armbian
grep -v '^extraargs=' "$WORK/as-it-came" >"$ENV"
quiet "" >"$WORK/out" 2>&1
check "with no extraargs line, one is made" has_line "extraargs=console=tty3 quiet vt.global_cursor_default=0" "$ENV"

armbian
sed 's/^extraargs=.*/extraargs=cma=256M cfg80211.ieee80211_regdom=US quiet/' "$WORK/as-it-came" >"$ENV"
quiet "" >"$WORK/out" 2>&1
check "a word extraargs has already is not added again" \
  has_line "extraargs=cma=256M cfg80211.ieee80211_regdom=US quiet console=tty3 vt.global_cursor_default=0" "$ENV"

# Raspberry Pi OS: one line in cmdline.txt, and config.txt beside it.
pi_os() {
  rm -rf "$WORK/boot"
  mkdir -p "$WORK/boot"
  echo "console=serial0,115200 console=tty1 root=PARTUUID=edae810e-02 rootfstype=ext4 fsck.repair=yes rootwait" >"$WORK/boot/cmdline.txt"
  printf 'dtparam=audio=on\ncamera_auto_detect=1\n' >"$WORK/boot/config.txt"
}
pi_os
quiet "" >"$WORK/out" 2>&1
check "on Raspberry Pi OS it ends well" [ $? -eq 0 ]
check "cmdline.txt is still one line, with the quiet boot's words" \
  has_line "console=serial0,115200 console=tty3 root=PARTUUID=edae810e-02 rootfstype=ext4 fsck.repair=yes rootwait quiet splash plymouth.ignore-serial-consoles loglevel=3 vt.global_cursor_default=0" "$WORK/boot/cmdline.txt"
check "config.txt turns the rainbow square off" has_line "disable_splash=1" "$WORK/boot/config.txt"
check "both are kept as they came" sh -c "grep -q 'console=tty1' '$WORK/boot/cmdline.txt.before-console' && ! grep -q disable_splash '$WORK/boot/config.txt.before-console'"
check "no Armbian file is made on a Raspberry Pi" [ ! -e "$ENV" ]
cp "$WORK/boot/cmdline.txt" "$WORK/once"
quiet "" >"$WORK/out" 2>&1
check "run again, it changes nothing" sh -c "cmp -s '$WORK/once' '$WORK/boot/cmdline.txt' && [ \"\$(grep -c disable_splash '$WORK/boot/config.txt')\" = 1 ]"
pi_os
quiet 1 >"$WORK/out" 2>&1
check "on an image being built no copy is kept: pi-gen names the root partition later" \
  [ ! -e "$WORK/boot/cmdline.txt.before-console" ]

rm -rf "$WORK/boot"
mkdir -p "$WORK/boot"
quiet "" >"$WORK/out" 2>&1
check "a system with neither file is left alone, and told so" \
  sh -c "[ $? -eq 0 ] && grep -q 'left as it is' '$WORK/out' && [ -z \"\$(ls '$WORK/boot')\" ]"

# --- wifi-country.sh ------------------------------------------------------------------
# A copy that keeps Armbian's settings where this test can write them, and stand-ins
# that note what they were asked.
sed "s|^ENV=/boot/armbianEnv.txt\$|ENV=$ENV|" "$HERE/wifi-country.sh" >"$WORK/wifi-country.sh"
check "wifi-country.sh names Armbian's boot settings where this test looks for them" \
  grep -qxF "ENV=$ENV" "$WORK/wifi-country.sh"
for tool in iw rfkill nmcli; do
  printf '#!/bin/sh\necho "%s $*" >>"%s/asked"\n' "$tool" "$WORK" >"$BIN/$tool"
  chmod +x "$BIN/$tool"
done
country() { PATH=$BIN:$PATH sh "$WORK/wifi-country.sh" "$@"; }

armbian
: >"$WORK/asked"
country GB >"$WORK/out" 2>&1
check "on Armbian the country is set, and it ends well" [ $? -eq 0 ]
check "it goes in extraargs, after what was there" has_line "extraargs=cma=256M cfg80211.ieee80211_regdom=GB" "$ENV"
check "it is applied at once, and the radio turned on" \
  sh -c "grep -qxF 'iw reg set GB' '$WORK/asked' && grep -qxF 'nmcli radio wifi on' '$WORK/asked'"
country US >"$WORK/out" 2>&1
check "another country takes its place" has_line "extraargs=cma=256M cfg80211.ieee80211_regdom=US" "$ENV"
check "and there is still one extraargs line" count_is 1 '^extraargs=' "$ENV"
check "the other settings are untouched" has_line "rootdev=UUID=4c4891fe-c61d-4fdc-8a5f-b81cefffa204" "$ENV"
quiet "" >/dev/null 2>&1
country FR >"$WORK/out" 2>&1
check "with the quiet boot's words there, they are kept" \
  has_line "extraargs=cma=256M console=tty3 quiet vt.global_cursor_default=0 cfg80211.ieee80211_regdom=FR" "$ENV"
cp "$ENV" "$WORK/once"
country gb >"$WORK/out" 2>&1
check "a code that is not two capitals is refused" sh -c "[ $? -eq 2 ] && cmp -s '$WORK/once' '$ENV'"
country ZZ >"$WORK/out" 2>&1
check "a code no country has is refused" sh -c "[ $? -eq 2 ] && cmp -s '$WORK/once' '$ENV'"

rm -rf "$WORK/boot"
mkdir -p "$WORK/boot"
country GB >"$WORK/out" 2>&1
check "with nowhere to keep it, it fails and says so" sh -c "[ $? -eq 1 ] && grep -q 'nowhere' '$WORK/out'"

armbian
printf '#!/bin/sh\necho "raspi-config $*" >>"%s/asked"\n' "$WORK" >"$BIN/raspi-config"
chmod +x "$BIN/raspi-config"
: >"$WORK/asked"
country GB >"$WORK/out" 2>&1
check "where Raspberry Pi's tool is, it is asked, and Armbian's file is left alone" \
  sh -c "grep -qxF 'raspi-config nonint do_wifi_country GB' '$WORK/asked' && cmp -s '$WORK/as-it-came' '$ENV'"
rm -f "$BIN/raspi-config"

# --- streaming/setup-browser.sh: the packages -------------------------------------------
# Stand-ins that note what apt-get is asked for, and "install" a chromium.
cat >"$BIN/sudo" <<'EOF'
#!/bin/sh
[ "$1" = "-n" ] && shift
[ "$1" = "env" ] && { shift; while [ "${1#*=}" != "$1" ]; do shift; done; }
exec "$@"
EOF
cat >"$BIN/apt-get" <<EOF
#!/bin/sh
echo "apt-get \$*" >>"$WORK/asked"
case " \$* " in *" install "*) case " \$* " in *" --download-only "*) ;; *)
  printf '#!/bin/sh\necho 1.2.3\n' >"$BIN/chromium"; chmod +x "$BIN/chromium" ;; esac ;; esac
EOF
printf '#!/bin/sh\nexit 0\n' >"$BIN/dpkg"
chmod +x "$BIN/sudo" "$BIN/apt-get" "$BIN/dpkg"
browser() {  # browser RPI_ISSUE_FILE
  rm -f "$BIN/chromium"
  : >"$WORK/asked"
  PATH=$BIN:/usr/bin:/bin CONSOLE_RPI_ISSUE=$1 sh "$HERE/streaming/setup-browser.sh" </dev/null >"$WORK/out" 2>&1
}
touch "$WORK/rpi-issue"
browser "$WORK/rpi-issue"
check "on Raspberry Pi OS the browser comes with Raspberry Pi's settings for it" \
  grep -q 'install .*chromium .*rpi-chromium-mods' "$WORK/asked"
browser "$WORK/no-such-file"
check "on another system it is fetched, and it ends well" sh -c "[ $? -eq 0 ] && grep -q 'install .*chromium' '$WORK/asked'"
check "without a package only Raspberry Pi's archive has" sh -c "! grep -q rpi-chromium-mods '$WORK/asked'"

# --- Orange Pi's own system (an Orange Pi 4 Pro) ---------------------------------------
# Made from Armbian: the same settings, in a file of its own name. setup-pi.sh takes it
# where there is no armbianEnv.txt, and says where the menu is to start.
sed -n '/^ARMBIAN_ENV=/,/^DISPLAY_FILE=/p' "$HERE/setup-pi.sh" >"$WORK/which.sh"
echo 'echo "$ARMBIAN_ENV"' >>"$WORK/which.sh"
which_env() { CONSOLE_ARMBIAN_ENV=$WORK/boot/armbianEnv.txt CONSOLE_ORANGEPI_ENV=$WORK/boot/orangepiEnv.txt sh -eu "$WORK/which.sh"; }
armbian
check "Armbian's settings are Armbian's file" sh -c "[ \"$(which_env)\" = '$WORK/boot/armbianEnv.txt' ]"
mv "$WORK/boot/armbianEnv.txt" "$WORK/boot/orangepiEnv.txt"
check "Orange Pi's own system has them in orangepiEnv.txt" sh -c "[ \"$(which_env)\" = '$WORK/boot/orangepiEnv.txt' ]"
rm -rf "$WORK/boot"; mkdir -p "$WORK/boot"
check "with neither, the name is Armbian's, which is not there" sh -c "[ \"$(which_env)\" = '$WORK/boot/armbianEnv.txt' ]"

sed -n '/^# --- the display the menu starts on/,/^esac/p' "$HERE/setup-pi.sh" >"$WORK/display.sh"
check "setup-pi.sh still has its display step" grep -q DISPLAY_FILE "$WORK/display.sh"
display() { SUDO="" DISPLAY_FILE=$WORK/display CONSOLE_DISPLAY=$1 sh -eu "$WORK/display.sh"; }
rm -f "$WORK/display"
display ""
check "the display is left alone when nothing is asked" sh -c "[ ! -e '$WORK/display' ]"
display x11
check "CONSOLE_DISPLAY=x11 writes it" has_line x11 "$WORK/display"
display ""
check "and a later set-up, an update's, keeps it" has_line x11 "$WORK/display"
display wayland
check "CONSOLE_DISPLAY=wayland takes it away" sh -c "[ ! -e '$WORK/display' ]"
check "any other word is refused" sh -c "! SUDO='' DISPLAY_FILE='$WORK/display' CONSOLE_DISPLAY=mir sh -eu '$WORK/display.sh'"

# start-console.sh starts an X server where that file says x11, and cage everywhere else.
mkdir -p "$WORK/start" "$WORK/startbin"
cp "$HERE/start-console.sh" "$HERE/x11-session.sh" "$WORK/start/"
for name in cage xinit; do
  printf '#!/bin/sh\necho "%s $*" >>"%s/started"\n' "$name" "$WORK" >"$WORK/startbin/$name"
  chmod +x "$WORK/startbin/$name"
done
start() { : >"$WORK/started"; PATH=$WORK/startbin:/usr/bin:/bin CONSOLE_DISPLAY_FILE=$1 XDG_VTNR=1 XDG_RUNTIME_DIR=$WORK sh "$WORK/start/start-console.sh" >/dev/null 2>&1 </dev/null; }
start "$WORK/no-such-file"
check "with no display file the menu starts under cage" grep -q '^cage -d -s -- python3 .*session.py' "$WORK/started"
echo x11 >"$WORK/display"
start "$WORK/display"
check "with x11 in it, on an X server, on this terminal's screen, with no cursor" \
  grep -q '^xinit .*/x11-session.sh -- :0 vt1 .*-nocursor' "$WORK/started"
check "and cage is not started there" sh -c "! grep -q '^cage' '$WORK/started'"

echo "$((ran - failed)) of $ran tests passed"
[ "$failed" -eq 0 ]
