---
node: hologlyph.adapter.agent
---

# Contract for hologlyph.adapter.agent

`createAgent()`: one fixed, click-through canvas over the viewport and an engine behind it. `dock(target)` sits the head at a page element and follows it; `flowTo(target)` travels there; `transition(swap)` covers the view with glyphs while the application swaps screens, then re-forms the head wherever the new screen puts it. `poseForRect` and `veilOpacity` are the pure halves. Exported as `hologlyph/agent`.
