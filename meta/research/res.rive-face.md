---
id: res.rive-face
nodes: [hologlyph.runtime.flow, hologlyph.runtime.renderer]
sources: []
date: 2026-12-21
---

Question: how far can the written head go in Rive as the face of an assistant, one that leaves and arrives as wind, storm and water, and moves from a browser to a phone? Built with the Rive CLI 1.15.0; sources in `meta/research/rive-face/`. It follows `res.rive-spike`.

What was built. One script and four shaders play a 43 second film. 42,000 letters ride 186 rows of text round the head. Their positions and speeds live in textures, and a fragment pass steps the physics once a frame. The film is scripted from cue tables; it is not yet driven by live inputs.

What proved right:

- **Held or free, with a front between.** Each letter has a hold on it from 0 to 1. Held, it is placed exactly on the moving face, so speech stays crisp. Free, it belongs to the forces. Every departure and arrival is one front crossing the head, and only the order changes: downwind side first for wind, crown first in lanes for water, whatever is above the waterline for the rise.
- **Forces, not paths.** Wind, storm and water are forces on the same particles, so any of them can blend into any other. New weather is a new force of about 20 lines.
- **Turn a storm exactly.** Stepping letters along the tangent at 30 steps a second throws them outwards and the funnel becomes a hollow glass tube. Rotating them about the axis fixes it.
- **Dark glass under lit letters.** A lightly lit body reads as plaster and drowns the text. Kept nearly black, with the light carried by the letters, the skin reads as writing.
- **The head can be reshaped after export.** `parts/sculpt.py` bends rest positions, normals and every mouth shape through one map, so the face can change without touching the rig or breaking speech. This one has a finer jaw and nose, larger eyes, fuller lips and a longer neck. The web head is unchanged.
- **Smaller vowels.** The rig's open vowels are too wide for calm speech; 55 to 66 per cent of the authored weight looks natural. A smile must ease off as the mouth opens, or the corners pull into a grimace.

Lip sync here is driven by a synthesised voice (`flite`) whose phoneme times become mouth weights ahead of time. A live voice agent would need the page to work out those weights and send them in, as noted in the spike.

Not established:

- Speed on real hardware. Everything ran on software graphics in a container.
- Any browser or phone. The CLI saves no `.riv` without `rive login`. The browser and phone in the film are drawn by the script.
- A real handoff between two devices. That needs both to run the head and a host to pass the moment across; the film shows how it should look.
- File size on a phone: 16.8 MB, of which 12.3 MB is letter data that half floats and fewer shapes would cut.
