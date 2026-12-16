# Implementation notes

Deviations and edge cases found while building, in the order they came up.

- **Instanced interleaved buffers collapse on WebGL2.** `instancedBufferAttribute(array, 'vec3', 3, 0)`
  drew every glyph at the first glyph's home. Explicit `InstancedBufferAttribute`s fixed it.
- **The flight envelope is taken over eased distance, not time.** With a time envelope the pinch
  pulled freshly launched glyphs inside the head, behind the surface still standing, so the
  swarm was invisible for the first third of a flight.
- **Leading side first.** The `stream` sweep axis points away from the destination, so the side
  facing where the head is going is drawn off first.
- **`pour` is fifo.** The lifo order is the truer pour but puts every glyph at the path midpoint
  at the same instant. Kept in the maths, unused by any style.
- **Facing pivots on the body centre.** Rotating about the root (the bust base) shifted the head
  out of its slot when docked high or low on the screen.
- **A caption that types itself moved the slot the head was leaving.** The source pose of a flight
  is frozen at launch. The demo gives the caption a fixed measure; a host whose source element
  moves mid-flight will see the departure drift. The destination is followed every frame.
- **`cairn` is not installed here**, so `cairn scan` and `cairn hook all` were not run. The blueprint
  and decision were edited by hand to match; the language battery was run directly.
- **Pre-existing behaviour kept:** nothing in the liquid, pool, fluid, stage or compositor paths
  changed. The flow engine is inert until first used.
- **Clearing one side of `inset` collapsed the veil.** Setting `left = ''` after `inset = '0'` left the
  veil with no width, so a `word` transition showed the new screen behind the word. The veil is
  now framed with explicit left, top, width and height.
- **A covered element can change size in the swap.** The rewritten paragraph is a line taller than
  the one it replaces. The veil is re-measured after the swap; the glyph block keeps the
  rectangle it parked in, because moving parked glyphs would be a visible jump.
- **`word` without a 2D canvas is a `curtain`.** Rasterising needs `getImageData`; where there is no
  canvas (tests, exotic hosts) the flight falls back to the grid in the same box.

## Second revision (2026-12-03)

- Owner review of the video: mouth interior visible mid-dissolve, opaque skin at odds with the idea. Rebuilt so the placed head is glyphs only; see the decision's second revision.
- `bindMatrixInverse` on an attached `SkinnedMesh` is refreshed only inside its own `updateMatrixWorld`, which `updateWorldMatrix` does not call. Reading it made the glyphs lag the rig by a frame whenever the root moved. The body now derives the attached case from the bones alone.
- Glyphs must be pinned after motion writes morphs and bones, not with the pose: `FlowEngine.sync()`, called by the core after `sysMotion.update`.
- Without occlusion the head read as a skull the moment a flight began (eyeballs through lids, inner lips). Keeping the occluder on in flight needed airborne glyphs lifted along their own eye ray; pinch pulls them inside the head otherwise and they vanish.
- Independent random sampling was too uneven to carry a face at this density; stratified sampling along cumulative area fixed it. Per-glyph brightness variation is ironed out on the head and kept in the air.
- The synthesised voice test (sawtooth tones) only ever produces `aa` and `ee`: its harmonics pull the centroid up. Unit tests cover the other shapes with band-limited spectra. A real voice has not been tried.
- In the demo script the model-facing `move_to` onto a paragraph fits the head inside the paragraph, on top of its text. A real integration would mark a margin slot as the target instead.
- Review video is assembled from seeked frames, and the talking sections use scripted mouth shapes, because the software renderer cannot run in real time.

## Cavity glyphs (2026-12-06)

Owner feedback: the mouth looked wrong when talking. Cause: the bust's skin folds inwards at the mouth and nostrils, and those inner walls were sampled like any other skin. They are hidden at rest, but a viseme drops the jaw and they swing into view, filling the opening with lit glyphs. Fix: `frontDepths()` in `src/flow/body.ts` measures the frontmost forward-facing skin on a 96-cell grid (each triangle fills every cell its bounds touch, at its rearmost corner, so large or sloped triangles neither leave holes nor pass for cavities), and skin more than 1.2% of the bust height behind it gets importance 0. Backward-facing skin is kept only when it is the rearmost there, because the bust caps half its throat inside out. Edge cases found on the way: a centroid-only grid left holes that let half the throat through; filling by centroid depth bared a strip of cheek.

## Written skin (2026-12-16)

Owner feedback: the glyph head had lost the effect of letters making up the skin and drifting round it; it read as freeform. Cause: glyphs were area-sampled points with random characters, pinned in place. Rebuilt in `src/flow/rows.ts` and `src/flow/body.ts`: horizontal planes cut the skin into lines (segments chained through welded edges, so mesh seams do not break a line), each line is resampled into evenly spaced anchors pinned by barycentric weights as before, and a glyph sits between two neighbouring anchors and slides along as `GlyphBody.drift` advances. Anchors, not glyphs, follow morphs and bones, so the per-frame cost is as it was plus one blend per glyph. Deviations and edge cases:

- Density can no longer vary (back of head, base of bust), so the glyph count is spent evenly; the pitch is solved from a trial cut so the requested count is met exactly.
- Spacing by true arc length piled letters up where the cheeks turn away. Travel in Z now counts at 0.45 of its worth (`ROW_DEPTH`).
- Cavity anchors are kept on their line but inked at zero, so text passes behind the lips instead of the line breaking; lines wholly inside a cavity are dropped.
- Even text cannot model a face by density, and the light alone left the nose and mouth unreadable. `emboss()` shades anchors by relief against the surrounding skin, carried as the length of the normal.
- The atlas is drawn top row first and sampled bottom row first; harmless with random characters, wrong for text. A cell index also arrived a hair short at the fragment stage and dropped letters; it is rounded before dividing.
- Drift is advanced by the flow engine's clock and paused with it, so a seeked capture holds the text still unless the capture sets `drift` itself.
- Glyph order now follows the text, not a shuffle; formations fill in reading order.

