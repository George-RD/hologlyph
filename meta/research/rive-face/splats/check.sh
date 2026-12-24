#!/bin/sh
# check.sh [views]: build, verify and photograph the head from the standard views,
# into t/<view>.png. Views: face calm turn left talk small, close: eyes shut half lids mouth ntalk smile
# nose nturn nleft nup, moving: storm water scroll
# (default: face eyes). sheet.png puts them all on one page.
cd "$(dirname "$0")/.."; mkdir -p t; for p in live film; do sh parts/build.sh $p; done
(cd live; ~/.rive/bin/rive . --verify 2>&1 | grep -E "error|verified")
shot() { # view, size, last frame, scene
  echo "$4" > t/v-$1.json; FPS=30 SPEECH=${5:-v2/poses.bin} sh run.sh v-$1 $2 $3 | grep "error "; f=$(printf "t/v-$1/f%04d.png" $3); cp $f t/$1.png; }
for v in ${@:-face eyes}; do case $v in
face)  shot face 1080x1080 24 '[[0,{"size":1.3,"y":0.56,"mood":"warm"}],[0.85,{}]]' ;;
eyes)  shot eyes 2400x1200 15 '[[0,{"size":3.2,"y":1.15,"mood":"calm"}],[0.55,{}]]'
       python3 -c "from PIL import Image; i=Image.open('t/eyes.png').convert('RGB'); o=Image.new('RGB',(1600,1340)); o.paste(i.crop((480,220,1920,700)).resize((1600,533),Image.LANCZOS),(0,0)); o.paste(i.crop((520,300,1000,540)).resize((1600,800),Image.LANCZOS),(0,540)); o.save('t/eyes.png')" ;;
shut)  shot shut 1400x700 24 '[[0,{"size":3.2,"y":0.95,"mood":"calm"}],[0.3,{"be":"water"}],[0.9,{}]]' ;;
turn)  shot turn 1080x1080 40 '[[0,{"size":1.3,"y":0.56,"mood":"curious","lookX":1,"lookY":0.2}],[1.4,{}]]' ;;
talk)  shot talk 1080x1080 35 '[[0,{"size":1.3,"y":0.56,"mood":"warm"}],[0.4,{"say":[0.4,8.9]}],[1.2,{}]]' v2/kokoro-bf_emma.bin ;;
small) shot small 320x320 24 '[[0,{"size":1.0,"y":0.56,"mood":"warm"}],[0.85,{}]]' ;;
half)  shot half 1400x1000 24 '[[0,{"size":3.4,"y":1.0,"mood":"calm"}],[0.85,{}]]' ;;
calm)  shot calm 1080x1080 40 '[[0,{"size":1.3,"y":0.56,"mood":"calm"}],[1.4,{}]]' ;;
mouth) shot mouth 1400x1000 35 '[[0,{"size":3.4,"y":0.32,"mood":"calm"}],[0.4,{"say":[0.4,8.9]}],[1.2,{}]]' v2/kokoro-bf_emma.bin ;;
nose)  shot nose 1400x1000 24 '[[0,{"size":3.4,"y":0.70,"mood":"calm"}],[0.85,{}]]' ;;
lids)  shot lids 1400x1000 24 '[[0,{"size":3.4,"y":1.0,"mood":"calm"}],[0.3,{"be":"water"}],[0.9,{}]]' ;;
nturn) shot nturn 1400x1000 40 '[[0,{"size":2.6,"y":0.68,"mood":"curious","lookX":1,"lookY":0.2}],[1.4,{}]]' ;;
nleft) shot nleft 1400x1000 40 '[[0,{"size":2.6,"y":0.68,"mood":"curious","lookX":-1,"lookY":0.0}],[1.4,{}]]' ;;
left)  shot left 1080x1080 40 '[[0,{"size":1.3,"y":0.56,"mood":"curious","lookX":-1,"lookY":0.0}],[1.4,{}]]' ;;
nup)   shot nup 1400x1000 40 '[[0,{"size":2.6,"y":0.68,"mood":"calm","lookX":0.4,"lookY":1}],[1.4,{}]]' ;;
smile) shot smile 1400x1000 40 '[[0,{"size":2.6,"y":0.50,"mood":"playful"}],[1.4,{}]]' ;;
ntalk) shot ntalk 1080x1080 45 '[[0,{"size":2.6,"y":0.55,"mood":"warm"}],[0.4,{"say":[0.4,8.9]}],[1.6,{}]]' v2/kokoro-bf_emma.bin ;;
storm) echo '[[0,{"size":1.1,"y":0.55,"mood":"warm"}],[0.2,{"be":"storm"}],[3.0,{}]]' > t/v-storm.json; FPS=30 SPEECH=v2/speech.bin sh run.sh v-storm 540x540 9 ;;
water) echo '[[0,{"size":1.1,"y":0.55,"mood":"warm"}],[0.2,{"be":"water"}],[2.7,{}]]' > t/v-water.json; FPS=30 SPEECH=v2/speech.bin sh run.sh v-water 540x540 9 ;;
scroll) echo '[[0,{"size":2.2,"y":0.75,"mood":"warm"}],[1.7,{}]]' > t/v-scroll.json; FPS=30 sh run.sh v-scroll 900x900 10 ;;
esac; done
python3 - <<'P'
from PIL import Image; import glob, os
o = Image.new('RGB', (2000, 2000)); x = lambda p, s, at: os.path.exists(p) and o.paste(Image.open(p).convert('RGB').resize(s, Image.LANCZOS), at)
x('t/face.png', (800, 800), (0, 0)); x('t/turn.png', (600, 600), (800, 0)); x('t/talk.png', (600, 600), (1400, 0))
x('t/eyes.png', (600, 500), (0, 800)); x('t/shut.png', (1000, 500), (1000, 800)); x('t/small.png', (320, 320), (820, 610))
for r, n in enumerate(('storm', 'water')):
    f = sorted(glob.glob(f't/v-{n}/*.png'))[1:]
    for i, p in enumerate(f[:8]): x(p, (250, 250), (i * 250, 1300 + r * 250))
o.save('t/sheet.png')
P
