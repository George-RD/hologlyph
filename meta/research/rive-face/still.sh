#!/bin/sh
# still.sh <seconds> <out.png> [WxH] [frames before]: one frame, from a held start
d=$(mktemp -d); here=$(pwd); cp film/*.* "$d"; sh parts/build.sh "$d"
n=${4:-6}; s=$(python3 -c "print($1-$n/30)")
sed -i "s/@input start: f64 = 0;/@input start: f64 = $s;/" "$d/main.as"
{ echo "viewport=${3:-1920x1080}"; for i in $(seq $n); do echo "advance=33.333ms"; echo "screenshot=$2"; done; } > "$d/c.txt"
(cd "$d" && ~/.rive/bin/rive . --commands=c.txt 2>&1 | grep -iE "error|err " | head -5); rm -rf "$d"
