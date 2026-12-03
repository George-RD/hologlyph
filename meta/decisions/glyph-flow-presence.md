---
id: dec.glyph-flow-presence
nodes:
  - hologlyph.runtime.flow
  - hologlyph.runtime.core
  - hologlyph.adapter.agent
status: accepted
date: 2026-12-02
---
# The head travels as a swarm of its own glyphs

## Context

The owner's goal, restated on 2026-12-02: "a text skinned agent, that can flow between things, transition creatively between different screens (in future applications)". The brief explicitly lifted prior decisions and the existing architecture as constraints.

What existed was a head in one canvas and, behind a gate, a liquid body: the rig collapses to a closed disc on a floor plane and slides within model-space bounds (`dec.glyph-liquid-body-lifecycle`). That answers "become liquid". It does not answer "between things" or "between screens": the disc lives on a 3D floor in one widget, has no notion of a page element, cannot change size, and its own decision records that pinch-off, merging and arbitrary obstacles are out of reach of a mesh.

## Decision

The head is made of text, so the text is what moves.

1. **A flight is a glyph swarm, not a deformed mesh.** `hologlyph.runtime.flow` samples about nine thousand points on the body surface once per avatar. To travel, a discard front sweeps the rig (the *dissolve gate*, a `maskNode` on every node material) and each patch of surface is handed to the glyph that lives there. The swarm flies; the rig is moved while nothing of it is drawn; a second front hands the surface back. Topology never matters, so the swarm can thread, fan out, tile a screen or change scale freely.

2. **Stateless choreography.** Every glyph position is a closed-form function of one progress value and per-glyph constants, evaluated in the vertex shader. No simulation, no per-frame buffer writes, one extra draw call only while in flight. A flight can therefore be paused, held, retargeted and scrubbed to any instant, which is also how it is reviewed: frame sheets at fixed progress values. `src/flow/path.ts` is the CPU reference the tests pin; `src/flow/swarm.ts` must mirror it term for term.

3. **Exact endpoints.** Every mid-flight term carries an envelope that is zero at both ends, so at launch and landing a glyph is exactly on its body point. The gate and the swarm share one rank function, so a fragment disappears at the instant its glyph launches.

4. **Styles are numbers.** `stream`, `pour`, `leap`, `curtain`, `marquee` and `word` are parameter sets for one shader. New styles are new rows in `flowShape`, not new code paths. A `via` point is the same trick: the cubic's two control points are solved so its midpoint lands on the point, and the pinch is raised so the swarm threads it as a filament. One via point only; a chain of them needs a piecewise spine.

5. **Formation styles are the screen transition.** In `curtain`, `marquee` and `word` the glyphs park in places that depend on neither pose: a grid, or for `word` the ink of a rasterised string, so the head spells the name of where it is going in letters as tall as the view allows. The parking places are one instanced attribute written once per flight. A flight can hold there indefinitely and its destination can be replaced without a visible jump. `agent.transition(swap)` uses exactly that: fly out, hold, let the application swap the screen under a veil, measure where the new screen wants the head, retarget, land. With `cover: element` the formation and the veil are confined to one element's rectangle, so the same move changes a panel or rewrites a paragraph while the rest of the screen stays put.

6. **Placement is a pose on the world z=0 plane** (`FlowPose`: x, y, uniform scale) and the rig turns about its own centre to face the camera, so a head docked in a corner still looks out of the screen. The flow engine is inert until first used: a host that never calls it gets the shipped head, untouched root transform and the original clipping plane.

7. **The page-facing API is a separate adapter, `hologlyph/agent`.** One fixed, click-through canvas covers the viewport; `dock`, `flowTo` and `transition` take DOM elements. It sets a narrow, known camera (`Engine.setCameraPose`, which also closes `todo.public-camera-pose`) so pixels map linearly to poses.

## Consequences

- The waterline clipping plane is a world plane at the origin and would cut a docked head and any glyph below it. Once flow is engaged and the body has emerged, the plane is retired; while emerging it rides with the pose.
- Plain (non-node) materials cannot take the gate. The authored eye trim is hidden for the length of a flight, as the liquid body already does.
- The swarm samples the bind pose. Head-bone rotation at launch is a few degrees and is hidden by the front's noise; a rig posed far from bind would show a seam.
- Glyph ink is a flat colour with normal blending so it works on any backdrop. The agent adapter picks pale or dark ink from the page background at mount and again at the start of every flight; the bare `FlowEngine` leaves it to the host (`setInk`).
- `lifo` landing order exists in the maths and is tested, but no shipped style uses it: it brings every glyph to the path midpoint at once, which reads as a ball.
- three r178's WebGL2 backend does not advance an instanced *interleaved* buffer per instance. The swarm uses explicit `InstancedBufferAttribute`s; the typed-array-with-stride form collapses it onto one glyph.
- The liquid body, pool, fluid, stage participants and compositor are untouched and still gated off. This decision supersedes the liquid body as the answer to "travel", not as code: nothing was removed.

## Evidence

Reviewed as contact sheets at fixed progress on Chromium with ANGLE/SwiftShader (WebGL2 backend): all five styles in `demo/flow-lab.html`; in `demo/agent.html` the home to inbox `curtain`, inbox to notes `marquee`, home to inbox `word`, notes to focus at 390x800, in-screen `stream`, `pour` and `leap`, the covered paragraph rewrite, and a `word` transition on the light theme (`?light`). These are software-rendered captures. Frame rate on real hardware and the WebGPU backend have not been measured.

## Second revision (2026-12-03): the head is its glyphs

The first build kept the text-skinned mesh and swapped it for the swarm in flight. The owner's review of the motion found the seam: mid-dissolve the mouth interior showed through skin that had already gone, and the opaque skin fought the idea of a fluid presence. The owner asked for the thing itself rather than an approximation of it.

1. **One representation.** Once a host places the head, the rig is hidden and the head is drawn only as glyphs (about 22,000), each pinned to a triangle of the rig by barycentric weights. `GlyphBody.update()` recomputes every home each frame on the CPU from live morph influences and bone matrices, so visemes, blinks, gaze and nods all happen in letters. The swarm shader is the same closed-form flight as before; at rest it is simply the flight at progress 0. The dissolve gate, its maths and its tests are deleted.
2. **Solid without a skin.** Glyphs are lit per glyph (key, sky, rim), sized by light as a halftone, and fade by facing so the far side does not show. Real occlusion (lids over eyes, lips over the mouth) comes from the rig's own surface drawn to depth only. It draws no colour, so it has no seam; it stays on in flight because airborne glyphs are lifted along their line of sight until they clear the head, which leaves where they are drawn unchanged.
3. **Glyphs go where the eye goes.** Sampling is stratified and weighted: front over back, face over the base of the bust, eyes most. Eyes get a painted iris and pupil that turn with the eye bones; lips are found from what the lip morphs move and inked hotter and finer so mouth shapes read.
4. **Cost only when used.** The body, swarm and occluder are built on first placement. A head nobody places is the shipped rig, untouched, and the visual eval baseline is unaffected.
5. **Lip-sync from sound.** A voice agent supplies audio, not phonemes. `engine.lipSync(source)` estimates mouth shapes from the spectrum each frame. It is a heuristic; a provider with real viseme timings should stay on the `TTSAdapter` path.
6. **Tools.** `createAgentTools` is the SDK surface for an application's own model: named targets only, results instead of exceptions.

Consequences: the chin blush and the opaque-skin artefacts of the old material do not exist on a placed head, because that material is not drawn. The classic single-canvas head still uses it. At small sizes (a 60 px chip) glyphs are sub-pixel and the head is a soft point cloud. Not verified: frame rate on real hardware with 22,000 glyphs re-pinned per frame, the WebGPU backend, and the spectral lip-sync against a real human voice (it was exercised with synthesised tones only).

On Rive: Rive's CLI now compiles a text scene format to `.riv` without the editor, and its runtimes are genuinely cross-platform. It is a 2D vector runtime, though: a head of twenty thousand letters following a 3D rig's morphs is outside what it is built for, so a Rive build would be a different, flatter character. What ports is the choreography, which is closed-form arithmetic over one progress value and not tied to three.js.

