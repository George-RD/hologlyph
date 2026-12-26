#!/bin/sh
# words.sh <head dir> <fit.npz> <original atlas.png>: lay the lines of writing
# over the head, pack them, and write her eyes. <head dir> is only read; the
# head with its ears goes to `shaped/`, and with its new lines to `written/`. Then run parts/build.sh.
# PY is the Python to use. eyes.py must come last.
cd "$(dirname "$0")/.." && mkdir -p shaped written; PY=${PY:-python3}
$PY splats/ears.py "$1" shaped && $PY splats/shape.py shaped && $PY splats/even.py shaped written && $PY parts/pack.py written parts/face.bin && $PY splats/rows.py written "$2" "$3" parts && $PY splats/eyes.py written parts
