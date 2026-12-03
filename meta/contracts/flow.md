---
node: hologlyph.runtime.flow
---

# Contract for hologlyph.runtime.flow

FlowEngine: places the rig on the world z=0 plane and carries it between poses as a swarm of its own glyphs. Owns the glyph body, the swarm and the depth-only occluder (second revision: no dissolve gate; once engaged the rig is hidden and the head is its glyphs, re-pinned to the surface by `sync()` each frame after motion). Formerly owned the dissolve gate on the rig's materials and the instanced swarm draw. Inert until a host first calls `place()` or `flowTo()`. Refer to `src/contracts.ts` (`FlowEngine`, `FlowPose`, `FlowOptions`, `FlowStyle`, `FlowStage`) for the TypeScript declarations and to `src/flow/path.ts` for the choreography the vertex shader mirrors.
