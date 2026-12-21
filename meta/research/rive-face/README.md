# Rive face: a head made of words, and the weather it travels as

Findings: `meta/research/res.rive-face.md`. It follows `rive-spike/`.

The film is one Rive script, `main.as`, with four shaders. Generated files
(`*.bin`, `atlas.png`, `film.wav`, the joined shaders) are not committed.

To rebuild it (Rive CLI 1.15.0, Linux x64 with libEGL, libGLESv2 and libX11;
`flite`, Python 3 with numpy, ffmpeg):

1. Make a scratch directory with `v2/` and `face/` in it, and copy in `parts/`,
   `still.sh` and `segments.sh`. Copy `main.as` and `rive.yaml` into `face/`.
2. Serve the demo: `bunx vite demo --host 127.0.0.1 --port 5173 --strictPort`.
3. Copy `export-head.mjs` into `tools/smoke/` so Playwright resolves, run
   `bun tools/smoke/<copy>.mjs <scratch>/v2`, then delete the copy.
4. `python3 voice.py <scratch>/v2` speaks the lines and writes the mouth track
   (`speech.bin`) and the soundtrack (`film.wav`).
5. Copy `v2/speech.bin` and `v2/atlas.png` into `face/`.
6. `python3 parts/sculpt.py v2 face` reshapes the head.
7. `sh parts/build.sh face` joins the shaders. Then, in `face/`:
   `rive . --verify`, or `rive .` for a live window.

`sh still.sh <seconds> <absolute out.png>` renders one moment.
`sh segments.sh <absolute out dir> 1920x1080` renders all 1,290 frames in four
parts at once, each starting where every letter is held to the face.

Where to change things: the cues are the tables at the top of `main.as`; the
shape of the face is `shape()` in `parts/sculpt.py`; the weather is
`parts/sim.wgsl`; the look is `parts/glyphs.wgsl` and `parts/body.wgsl`.
