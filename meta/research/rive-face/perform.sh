#!/bin/sh
# perform.sh <raw dir> <speech.bin> [scene.json]: check the performance without
# rendering it: that the lips meet and never cross, and that nothing snaps.
# Runs the real face.as and poise.as. Needs `npm i --no-save assemblyscript`.
d=$(mktemp -d); for f in face poise perform; do cp parts/$f.as $d/$f.ts; done
npx asc $d/perform.ts -o $d/p.wasm --runtime stub -O3 || exit 1
for m in calm warm serious; do echo "[[0,{\"mood\":\"$m\"}],[19,{}]]" > $d/$m.json; node parts/perform.mjs $d/p.wasm $2 $d/$m.json $d/$m.bin; done
python3 parts/check-lips.py $1 $d/calm.bin $d/warm.bin $d/serious.bin; bad=$?
[ -n "$3" ] && node parts/perform.mjs $d/p.wasm $2 $3 $d/scene.bin && python3 parts/smooth.py $d/scene.bin
rm -rf $d; exit $bad
