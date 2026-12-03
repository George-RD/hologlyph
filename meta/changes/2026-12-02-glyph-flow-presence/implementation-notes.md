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
