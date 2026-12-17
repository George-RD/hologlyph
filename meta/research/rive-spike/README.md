# Rive spike: the written glyph head

Findings: `meta/research/res.rive-spike.md`.

To run it (Rive CLI 1.15.0, Linux x64; preview needs libEGL, libGLESv2, libX11):

1. Serve the demo: `bunx vite demo --host 127.0.0.1 --port 5173 --strictPort`.
2. Export the head into a scratch directory holding copies of `main.as`,
   `head.wgsl` and `rive.yaml`: copy `export-head.mjs` into `tools/smoke/` so
   Playwright resolves, run `bun tools/smoke/<copy>.mjs <dir>`, then delete the
   copy. It writes `head.bin`, `occluder.bin` and `atlas.png` (not committed:
   about 9 MB, regenerated from the live head).
3. In that directory: `rive . --verify`, `rive . --screenshot=head.png`, or
   `rive .` for a live window. `rive . --bench=300` times it.

The data files are rebuilt from whatever the demo shows, so they follow
changes to `src/flow/`.
