#!/bin/sh
# Each shader is the shared part followed by its own. The parts stay outside
# the Rive project, which would otherwise try to compile them one by one.
# Usage: sh build.sh <project dir>
here="$(cd "$(dirname "$0")" && pwd)"
for name in sim glyphs; do cat "$here/common.wgsl" "$here/letters.wgsl" "$here/$name.wgsl" > "$1/$name.wgsl"; done
for name in body post; do cat "$here/common.wgsl" "$here/$name.wgsl" > "$1/$name.wgsl"; done
