#!/bin/bash
# usage: sample2.sh PATTERN SECONDS [shot-every] [shot-prefix]   samples the process matching PATTERN
P=$1; DUR=$2; EVERY=${3:-10}; PRE=${4:-t}
mkdir -p ~/box64-test/shots
for t in $(seq 5 5 "$DUR"); do
  sleep 4
  pid=$(pgrep -f "$P" | head -1)
  cpu=$(top -b -n 2 -d 1 | awk "/^top/{n++} n==2 && NR>7 && \$9+0>=3 && \$1+0>0 {printf \"%s=%s%% \", \$12, \$9}")
  rss=$([ -n "$pid" ] && awk "/VmRSS/{print int(\$2/1024)}" /proc/$pid/status)
  printf "%3ss rss=%sMB avail=%sMB cmaFree=%sMB swap=%sMB %s %s | %s| %s\n" "$t" "$rss" "$(awk "/MemAvailable/{print int(\$2/1024)}" /proc/meminfo)" "$(awk "/CmaFree/{print int(\$2/1024)}" /proc/meminfo)" "$(awk "NR==2{print int(\$4/1024)}" /proc/swaps)" "$(vcgencmd measure_temp)" "$(vcgencmd get_throttled)" "$cpu" "$(sudo cat /sys/kernel/debug/dri/fec00000.v3d/bo_stats | tr -s " \n" " ")"
  if [ $((t % EVERY)) -eq 0 ]; then XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 grim ~/box64-test/shots/$PRE$t.png 2>/dev/null; fi
done
