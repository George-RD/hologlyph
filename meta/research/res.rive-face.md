---
id: res.rive-face
nodes: [hologlyph.runtime.flow, hologlyph.runtime.renderer]
sources: []
date: 2026-12-21
---

Question: how far can the written head go in Rive as the face of an assistant, one that leaves and arrives as wind, storm and water, and moves from a browser to a phone? Built with the Rive CLI 1.15.0; sources in `meta/research/rive-face/`. It follows `res.rive-spike`.

What was built. One renderer with four shaders, directed either by a 43 second film or by a host. 42,000 letters ride 186 rows of text round the head. Their positions and speeds live in textures, and a fragment pass steps the physics once a frame. The live head is driven entirely through a view model: what to be, where, by which weather, and the mouth.

What proved right:

- **Held or free, with a front between.** Each letter has a hold on it from 0 to 1. Held, it is placed exactly on the moving face, so speech stays crisp. Free, it belongs to the forces. Every departure and arrival is one front crossing the head, and only the order changes.
- **Forces, not paths.** Wind, storm and water are forces on the same particles, so any of them can blend into any other. New weather is a new force of about 20 lines.
- **Turn a storm exactly.** Stepping letters along the tangent at 30 steps a second throws them outwards and the funnel becomes a hollow glass tube. Rotating them about the axis fixes it.
- **Dark glass under lit letters.** A lightly lit body reads as plaster and drowns the text. Kept nearly black, with the light carried by the letters, the skin reads as writing.
- **The head can be reshaped after export.** `parts/sculpt.py` bends rest positions, normals and every mouth shape through one map, so the face can change without touching the rig or breaking speech. This one is short and broad, with wide cheekbones, a jaw that holds its width past the mouth, a small chin, straight brows and cropped hair. The web head is unchanged.
- **Wishes, not commands.** The host says how things should be and the head finds its own way there. Nothing needs queueing, a change of mind half way is honoured on landing, and the same few phases cover every pair of states. Properties arrive one at a time, so it waits 40 ms for them to stop changing before it acts.
- **Weather belongs to a place.** Storm, wind, orb and galaxy are computed relative to where the head stands and at its size, so a small head in a corner has a small storm.
- **Light worked out once.** Openness to the sky and sight of the key light are ray traced when the head is packed, two bytes a point, with a third and fourth for the lips and the lash line. That gives the eye sockets, nose, lips and jaw their shadows at no cost per frame, and did more for the face than any reshaping.
- **Features need edges.** Brows, a hairline and lips drawn in the glass are what make it read as a face rather than a mask. The lip colour inherited from the web head covered only the lower lip and ran on down the chin; that was the blush. The web head still has it.
- **The weather is the head, bent.** At first letters flew home to a finished face while the glass faded in behind them, and it looked like a storm film with a head laid on top. Now one map of space (`bend()` in `parts/common.wgsl`) takes glass, letters and features together from the face to a funnel, a smear, a puddle or an orb, and the head comes home along the same map backwards. Letters only let go once the bend has put them where the free storm would have them, so the handover does not show.
- **Features go first and come back last.** A sharp face on a half bent head is grotesque: long sockets, a squashed grin. Lips, brows and lids fade in the first third of the bend, and what travels on is plain form made of lit letters.
- **Water goes through a hole; she does not change shape.** Widening every height made two pools, flattening made a blob, thinning her to a peak made a ghost, and squeezing all of her towards the drain made her face an alien's. What works is a pull that only reaches a third of a head above a small hole at the foot of the neck. Above that she slides down with her proportions whole; within it she narrows, quickens, turns and breaks into strands. The skin gives way in runs just as the pull takes hold, so no feature is ever seen stretched. What has gone through spreads over the water, first in furthest out.
- **Closed lips have to be authored closed.** The export's P shape borrows a movement meant to shut the lips over an open jaw. With the jaw shut it lifted the lower lip 0.067 of a head, over the upper one. P and F are now made in `parts/sculpt.py` by a map that keeps the lips in order, a closing mouth overrules any vowel, and `parts/check-lips.py` plays a speech track to check that they never cross and that M, B and P really close. The web head's P still has the fault (`viseme_pp` in `tools/asset-pipeline/build-bust.ts`).
- **Pack by structure.** A letter's row and place follow from its index, and a mouth shape moves only some points. With 16 bit numbers that takes the data from 16.1 MB to 4.8 MB, and a frame drawn from either differs by 53 dB PSNR. The CLI reports 5.5 MB for the live build, down from 16.9 MB.
- **Physics in steps, not frames.** One step a drawn frame leaves the letters behind the head when frames are slow. It now takes up to four, enough down to about 6 frames a second.
- **Muscles, not poses.** The export gives a finished mouth for each sound, with the jaw built in, so nothing could be smiled through and P had to fight a jaw it carried itself. `parts/muscles.py` goes back to the scan (ICT-FaceKit) for 32 separate movements, left and right where it matters, and `parts/face.as` lets sounds and feelings pull on them together. The jaw is slow and the lips are quick; lips are either together or clearly apart; corners part last; a smile gives way to a rounded mouth but not to an open one. The packed file is no larger. Much of this follows Google's GNM (github.com/google/GNM, Apache 2.0, read at 69a73d4), whose fitter penalises hairline lip gaps and whose post-processing smooths the jaw and tongue only and eases the lids as the eyes look down. No GNM code or data is used.
- **Lids belong to the eyes.** They follow the gaze, and half way down they arch outside the eyeball rather than cutting through it. Her eyes are larger than the scan's, so a blink needs 1.18 of its movement to close.
- **Everything the web head's face does is twice too large.** `optimize.ts` quantises morph positions but not base positions, and glTF-Transform divides the former by the node scale (0.5) expecting to put that scale on the node, which it only does when both are quantised. In `assets/hologlyph-bust.glb` the jaw opens 0.208 of a head; in the scan it is 0.104. The old rule here that vowels look right at about half weight was this fault, not taste. The web head still has it: the fix is to halve those deltas and retune, which moves the visual baseline.

The live head takes fifteen viseme weights and a loudness from outside, and closes its mouth if they stop. It was tested by streaming a synthesised voice's track (`flite`) into the view model at 30 writes a second. `SpectralLipSync` in `src/speech/spectral.ts` gives weights in the same names from a live voice's spectrum; the two have not been joined up in a page.

Not established:

- Speed on real hardware. Everything ran on software graphics in a container.
- Any browser or phone. The CLI saves no `.riv` without `rive login`. The browser and phone in the film are drawn by the script.
- A real handoff between two devices. That needs both to run the head and a host to pass the moment across; the film shows how it should look.
- `head-tools.ts` against a real Rive runtime. It was tested against a stand-in port.
- Changing the words the head is written in while it runs. The web head can; here they are baked in.
