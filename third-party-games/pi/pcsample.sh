#!/bin/bash
# usage: pcsample.sh PATTERN [N]  samples where the main thread and the wined3d_cs thread are executing
pid=$(pgrep -f "$1" | head -1); N=${2:-15}
for i in $(seq 1 $N); do
  sudo gdb -p $pid -batch -ex "info threads" 2>/dev/null | grep -E "\(LWP $pid\)|wined3d_cs" | sed -E "s/.*\(LWP ([0-9]+)\) \"([^\"]*)\" +(0x[0-9a-f]+) in ([^ ]+).*/\1 \2 \3 \4/"
  sleep 0.1
done > /tmp/pcs.txt
sudo cat /proc/$pid/maps > /tmp/maps.txt
python3 -I - <<"PY"
import collections
maps=[]
for l in open("/tmp/maps.txt"):
    p=l.split(); a,b=[int(x,16) for x in p[0].split("-")]; maps.append((a,b,p[1],p[5] if len(p)>5 else "[anon]"))
def where(pc):
    for a,b,perm,name in maps:
        if a<=pc<b: return f"{name.split(chr(47))[-1]} {perm}"
    return "?"
c=collections.defaultdict(collections.Counter)
for l in open("/tmp/pcs.txt"):
    p=l.split()
    if len(p)<4: continue
    c[p[1]][where(int(p[2],16))+" "+(p[3] if p[3]!="??" else "")]+=1
for n,cc in c.items(): print(n, cc.most_common(8))
PY
