#!/bin/sh
# run.sh <name> <WxH> <every>: play t/<name>.json to a copy of the live head with
# a host inside it, saving every nth frame in t/<name>/. LIVE is the project,
# SPEECH the mouth track, FPS the rate.
p=${LIVE:-live}
rm -rf t/$1; mkdir -p t/$1; python3 drive.py t/$1.json t/$1.txt $2 $PWD/t/$1 $3
d=$(mktemp -d); cp $p/*.* $d; python3 standin.py $d t/$1.json ${SPEECH:-v2/speech.bin} || exit 1
(cd $d; ~/.rive/bin/rive . --commands=$OLDPWD/t/$1.txt 2>&1 | grep -E "err|warn" | grep -v lint | sort | uniq -c | head -5); rm -rf $d
