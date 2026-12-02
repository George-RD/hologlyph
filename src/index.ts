/**
 * Public entry point for hologlyph.
 *
 * Re-exports the imperative engine (advanced surface) and every contract type.
 * The declarative custom element is registered separately by the element
 * module; its export line is kept here so integration resolves once that
 * module lands (it is owned by a sibling agent and may not exist yet).
 */
export { createEngine } from './core/index.js';
export type * from './contracts.js';

export { defineHologlyphHead, HologlyphHeadElement } from './element/index.js';

/** Experimental liquid controls; no second clock or renderer is created. */
export { liquidBody, liquidBodyFootprint } from './shaders/liquid-material.js';
export type { LiquidControls } from './shaders/liquid-material.js';
export type { LiquidBounds } from './shaders/liquid-dynamics.js';
export { insetLiquidBounds } from './shaders/liquid-footprint.js';
export type { LiquidFootprint } from './shaders/liquid-footprint.js';

/** The page-resident agent (dec.glyph-flow-presence); also at `hologlyph/agent`. */
export { createAgent } from './agent/index.js';
export type { Agent, AgentOptions, AgentTarget, AgentFlowOptions, AgentTransitionOptions, DockOptions } from './agent/index.js';
