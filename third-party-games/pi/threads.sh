#!/bin/bash
# usage: threads.sh PATTERN [SECONDS]   per-thread user/system CPU and context switches of the matching process
pid=$(pgrep -f "$1" | head -1); N=${2:-5}
snap() { for t in /proc/$pid/task/*; do tid=${t##*/}; set -- $(sed "s/^[0-9]* ([^)]*) //" $t/stat 2>/dev/null); echo "$tid ${12} ${13} $(awk "/^voluntary_ctxt/{v=\$2} /^nonvoluntary/{n=\$2} END{print v, n}" $t/status 2>/dev/null) $(cat $t/comm 2>/dev/null | tr " " "_")"; done | sort; }
snap > /tmp/s1; sleep $N; snap > /tmp/s2
echo "tid  name  user%  sys%  vol-switch/s  invol-switch/s"
join /tmp/s1 /tmp/s2 | awk -v n=$N "{u=(\$7-\$2)/n; s=(\$8-\$3)/n; if (u+s>=2) printf \"%s  %s  %d  %d  %d  %d\n\", \$1, \$6, u, s, (\$9-\$4)/n, (\$10-\$5)/n}"
