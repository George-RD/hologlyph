#!/bin/sh
# Fill a project folder (film or live) with what both share: the renderer, the
# head and the shaders. Each shader is the common part followed by its own; the
# parts stay outside the project, which would try to compile them one by one.
# Usage: sh build.sh <project dir>
here="$(cd "$(dirname "$0")" && pwd)"
cp "$here/stage.as" "$here/face.as" "$here/poise.as" "$here/face.bin" "$here/atlas.png" "$1/"
for name in sim glyphs; do cat "$here/common.wgsl" "$here/letters.wgsl" "$here/$name.wgsl" > "$1/$name.wgsl"; done
for name in body post; do cat "$here/common.wgsl" "$here/$name.wgsl" > "$1/$name.wgsl"; done
