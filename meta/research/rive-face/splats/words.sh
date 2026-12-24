#!/bin/sh
# words.sh <head dir> <fit.npz> <original atlas.png>: lay the lines of writing
# over the head, pack them, and write her eyes. <head dir> is only read; the
# head with its new lines goes to `written/`. Then run parts/build.sh.
# PY is the Python to use. eyes.py must come last.
cd "$(dirname "$0")/.." && mkdir -p written; PY=${PY:-python3}
$PY splats/even.py "$1" written && $PY parts/pack.py written parts/face.bin && $PY splats/rows.py written "$2" "$3" parts && $PY splats/eyes.py written parts
