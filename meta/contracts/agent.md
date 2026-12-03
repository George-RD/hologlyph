---
node: hologlyph.adapter.agent
---

# Contract for hologlyph.adapter.agent

`createAgent()`: one fixed, click-through canvas over the viewport and an engine behind it. `dock(target)` sits the head at a page element and follows it; `flowTo(target)` travels there; `transition(swap)` covers the view with glyphs while the application swaps screens, then re-forms the head wherever the new screen puts it. `poseForRect` and `veilOpacity` are the pure halves. Exported as `hologlyph/agent`.

Second revision adds `workOn`, `spell`, `say`, `lipSync` on `Agent`, and `createAgentTools` (`src/agent/tools.ts`): the agent as JSON-schema tool definitions plus a `call(name, input)` that never throws. Targets are names, from `data-agent-target` attributes on laid-out elements or the `targets` option; a model cannot address arbitrary DOM. `rewrite` writes through `options.write` when given.
