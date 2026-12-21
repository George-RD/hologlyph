#!/bin/sh
# segments.sh <out dir> <WxH>: the whole film at 30 fps in four parts at once.
# Each part begins where every letter is held to the face, so the joins match.
out=$1; size=$2; mkdir -p "$out"; rm -f "$out"/f*.png
part() { # first frame, last frame
  d=$(mktemp -d); cp face/*.* "$d"; sh parts/build.sh "$d"
  sed -i "s/@input start: f64 = 0;/@input start: f64 = $(python3 -c "print($1/30)");/" "$d/main.as"
  python3 -c "
print('viewport=$size')
for i in range($1,$2):
    print('advance=33.33333ms'); print('screenshot=$out/f%04d.png'%i)" > "$d/c.txt"
  (cd "$d" && ~/.rive/bin/rive . --commands=c.txt > "$out/log$1.txt" 2>&1); rm -rf "$d"
}
part 0 210 & part 210 740 & part 740 1035 & part 1035 1290 &
wait; ls "$out"/f*.png | wc -l
