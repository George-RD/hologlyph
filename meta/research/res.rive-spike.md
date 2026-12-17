---
id: res.rive-spike
nodes: [hologlyph.runtime.flow, hologlyph.runtime.renderer]
sources: []
date: 2026-12-17
---

Question: can the written glyph head (`src/flow/body.ts`, `src/flow/rows.ts`, `src/flow/swarm.ts`) run in Rive, so one file could serve web, iOS, Android and desktop? Spike with the Rive CLI 1.15.0 (technical preview), sources in `meta/research/rive-spike/`.

What was built. `export-head.mjs` captures the head from the live demo in one synchronous task, with the skeleton at its bind pose: 22,000 anchors (20,015 on 138 rows of skin, 1,985 on the eyes) with tone and relief-shaded normals, the anchor deltas of 17 morph shapes (15 visemes, blink, smile), one record per glyph (row, place, rate, spacing, letter), the skin mesh with the same shapes as an occluder (7,472 vertices, 14,034 triangles), and the letter atlas. In Rive, `main.as` (AnimaScript) blends the shapes with weight on the CPU each frame, uploads the anchors to an `rgba32float` texture and the occluder to a vertex buffer; `head.wgsl` draws the occluder to depth only, then all glyphs in one instanced draw, sliding each between two anchors of its row by the drift and lighting it as the web shader does. A scripted talk cycle, blinks and a slow head turn stand in for live input.

Result. It renders and reads as the same head: written rows drifting, a clean open mouth, lids over the eyes, relief shading. Headless, on the CLI's software GL in a cloud container, `rive --bench=300` reported advance 5.4 ms mean (morph blending in the script interpreter, no ahead-of-time compile) and render 41 ms mean; real GPUs and the compiled script tier were not measured. Data: 9.2 MB raw, about 2.5 MB gzipped; packing as half floats and fewer shapes would cut it further.

Findings that bear on adopting it:

- 3D in Rive is a hand-written renderer: GPU canvas, WGSL, buffers, textures. There is no scene graph, glTF loader, skinning or morph system, so the rig is baked by our pipeline into blobs. Head bones (nods, gaze) were not ported; morphs were.
- Rive cannot take a live audio stream. Lip sync stays in the host (`engine.lipSync`) and would drive script inputs or view-model numbers each frame; not wired in this spike.
- Page docking, screen transitions and the agent tools are host concerns either way.
- The CLI saves no `.riv` without `rive login`, so nothing here was loaded in a web page or app. CLI exports are announced as free with a Rive splash screen, paid to remove it.
- A release bake (`--bench`) reported a 118 MB build against 10 MB for the preview build; not explained.
- Open portability risks: `rgba32float` sampled with `textureLoad` in a vertex shader, and `depth32float`, both fine in the CLI's GL backend, untested on WebGPU, Metal and Android.

Conclusion: feasible, and the port is mechanical because the flow maths is pure. Not yet a reason to move the web build off Three.js; worth revisiting as a second runtime once the look settles and a signed-in export can be tested in a page and on a phone.
