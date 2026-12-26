# Rive face: a head made of words, and the weather it travels as

Findings: `meta/research/res.rive-face.md`. It follows `rive-spike/`.

One renderer, `parts/stage.as` with four shaders, and two things that direct it:

- `live/` is the head as an application would use it. It does nothing on its
  own but breathe, blink and look about; a host writes to its view model.
- `film/` is a fixed 43 second film of everything it can do.

## Driving the live head

Write to the bound `Head` view model. Say how things should be; the head works
out how to get there, and a wish made half way through a transition is honoured
when it lands.

| Property | Values |
|---|---|
| `be` | `face`, `wind`, `storm`, `water`, `listen` (an orb), `think` (a galaxy) |
| `via` | `auto`, `wind`, `storm`, `water`: the weather it travels or arrives by |
| `x`, `y`, `size` | centre and height as shares of the stage. Small changes slide, large ones travel |
| `mood` | `calm`, `warm`, `curious`, `serious`, `surprised`, `concerned`, `playful` |
| `lookX`, `lookY` | -1 to 1; 0, 0 is the person |
| `mouth/sil` to `mouth/rr`, `voice` | the fifteen viseme weights and loudness, as often as you have them |
| `hearing` | 0 to 1, how loud the person is; the orb answers it |
| `tint` | a colour; transparent leaves it to the weather |
| `clear` | `true` for no background, over a page |
| `phase` | read only: `held`, `leaving`, `loose`, `arriving`, `travelling` |

`head-tools.ts` wraps this as tool definitions for an AI, plus `speak()` for a
voice agent's mouth weights. In a live window,
`tail -f commands.txt | rive live`, then append lines such as `data be=storm`.

## Rebuilding

Generated files (`*.bin`, `atlas.png`, `film.wav`, the joined shaders) are not
committed. You need Rive CLI 1.15.0 (Linux x64 with libEGL, libGLESv2 and
libX11), `flite`, ffmpeg, and Python 3 with numpy, trimesh and embreex.

1. Copy this directory to a scratch directory and make `v2/`, `v3/`, `raw/`, `whole/` and `t/` in it.
2. Serve the demo: `bunx vite demo --host 127.0.0.1 --port 5173 --strictPort`.
3. Copy `export-head.mjs` into `tools/smoke/` so Playwright resolves, run
   `bun tools/smoke/<copy>.mjs <scratch>/v2`, then delete the copy.
4. `python3 voice.py <scratch>/v2` speaks the film's lines and writes the mouth
   track (`speech.bin`) and the soundtrack (`film.wav`).
5. Copy `v2/atlas.png` into `parts/` and `v2/speech.bin` into `film/`.
6. `python3 fetch-scan.py <repo> ict` fetches the scan, checking each file.
   `python3 parts/muscles.py v2 ict v3` gives the head its muscles; `python3 parts/sculpt.py v3 raw` reshapes it and
   bakes its light; `sh perform.sh raw v2/speech.bin` checks that speech closes
   the lips and never crosses them;
   `python3 parts/teeth.py raw whole` adds teeth and a tongue, and
   `python3 parts/pack.py whole parts/face.bin` packs it.
7. `sh parts/build.sh live` (or `film`) fills in the project. Then, in that
   folder, `rive . --verify`, or `rive .` for a live window.

`python3 talk.py v2` speaks a harder test, `talk.bin`: play it with
`SPEECH=v2/talk.bin sh run.sh talk 640x720 1`.

`python3 speak.py <model dir> v2/voice < lines.json` speaks lines with a much
better voice, Kokoro. It needs `pip install kokoro-onnx onnx`, and in the model
dir `kokoro-v1.0.fp16.onnx` and `voices-v1.0.bin` from the `model-files-v1.0`
release of github.com/thewh1teagle/kokoro-onnx. `against-real.py` compares her
lips with a real speaker's.

`sh still.sh <seconds> <absolute out.png>` renders one moment of the film.
`sh segments.sh <absolute out dir> 1920x1080` renders all of it in four parts at
once. `cp scenes/s1.json t/; sh run.sh s1 1280x720 1` plays a list of host
writes to the live head and saves the frames.

Where to change things: how it gets from one state to another is `decide()` in
`live/main.as`; the shape of the face is `shape()` in `parts/sculpt.py`; what each sound asks of
the mouth and what each mood is made of are the tables at the top of
`parts/face.as`; how the head and eyes behave as she talks is `parts/poise.as`; what
the head bends into is `bend()` in `parts/common.wgsl`; the weather is `parts/sim.wgsl`; the look is `parts/glyphs.wgsl` and `parts/body.wgsl`.

## The head with no surface

`splats/` makes the same head out of letters alone, fitted as Gaussian splats are. It is a fork: a patch over `parts`, `live` and `film`. Run it on a copy of this folder.

```sh
patch -p1 < splats/letters-only.patch
cd splats                                                  # numpy, numba, scipy, trimesh, embreex, Pillow
python paint.py <head dir> targets.npz                     # pictures to learn from, about a minute
python splat.py <head dir> targets.npz ../parts/atlas.png fit.npz   # about a minute and a half on four cores
python dress.py <head dir> fit.npz ../parts/atlas.png ../parts      # writes splats.bin and adds to the atlas
```

`<head dir>` is the one `pack.py` reads. Give `dress.py` the original atlas each time.

### Words that travel, one calm layer

The version to carry on from. Fit as above up to `splat.py` (only the atlas and the outline of her eyes are still taken from the fit), then on a fresh copy of this folder:

```sh
patch -p1 < splats/calm.patch
PY=<that python, with rtree> sh splats/words.sh <head dir> <fit.npz> <original atlas.png>   # seconds
sh splats/check.sh face eyes shut turn talk small      # builds, verifies live, photographs into t/
cd film && rive . --verify                             # check.sh does not verify the film
```

`check.sh` wants two mouth tracks in `v2/`: `poses.bin`, one mouth shape after another (any track will do), and `kokoro-bf_emma.bin`, made by `speak.py`.

| To change | Where |
|---|---|
| The sentences | `SAYS` in `splats/even.py` |
| Space between lines, letter spacing | `GAP`, `PITCH` in `splats/even.py`; `GAP` is also in `parts/glyphs.wgsl` and must match |
| Shape of her lips; of her brows | `CONTOUR` and `CORNER`; `ARCH`, in `splats/paint.py` |
| Writing on lips, teeth, lids and brows | `LIP_*`, `BITE` and `STEP`, `foldPoint`, `browAt` in `parts/letters.wgsl`; `LIP_*` must match `parts/stage.as` |
| Letter size on the nose and round the eyes | `NOSE_`, `EYES_` in `splats/even.py` |
| How much a smile gives way to speech | `yields` and `speech` in `parts/face.as` |
| How fast the words travel | `driftSpeed` in `parts/stage.as` |
| Main light and its colours; shadow side; outline | `litBy` and `inkOf`; `fillOn`; `back`, in `parts/glyphs.wgsl` |
| Shape of her nose; of her ears | `shaped` and `Relief` in `splats/nose.py`; `form` in `splats/ears.py`, whose outline must match `earPolar` in `parts/letters.wgsl` |
| Length of her chin, width of her jaw | `RISE`, `IN` and `UP` in `splats/shape.py`; `parts/common.wgsl` holds the same numbers |
| What each mood does | `FEELINGS` in `parts/face.as` |
| Breathing, looks and small movements at rest | `breathe` and `glance` in `parts/poise.as`; `stir` in `parts/face.as` |
| Modelling of cheeks | the soft patches made with `blob` in `vsGlyph`, same file |
| Iris, whites, lights in her eyes | `splats/eyes.py`, and `eyeLetter` in `parts/letters.wgsl` |
