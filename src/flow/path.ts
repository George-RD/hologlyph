/**
 * Flow choreography, as pure functions.
 *
 * A flow carries the head from one pose to another by handing its glyphs to a
 * swarm. Every particle's position is a closed-form function of one global
 * progress value `t` in [0,1] and that particle's own constants, so a flight
 * can be paused, scrubbed and replayed frame for frame. The vertex shader in
 * `swarm.ts` mirrors `particlePosition` term for term; this file is the
 * reference the tests pin, and the shader must not drift from it.
 *
 * Timeline of one flight:
 *
 *   t in [0, window]        the dissolve front sweeps the source head; each
 *                           glyph launches as the front passes its rank
 *   t = FLOW_HANDOVER       no mesh fragment is visible; the rig jumps to the
 *                           destination pose under cover of the swarm
 *   t in [1 - window, 1]    the forming front sweeps the destination head;
 *                           each glyph lands as the front passes its rank
 */

import type { FlowBox, FlowStyle } from '../contracts';

/** A point or direction in world units. */
export type Vec3 = readonly [number, number, number];

/** How the swarm travels. A style only chooses numbers; the maths is shared. */
export type FlowStyleName = FlowStyle;

/**
 * Which glyph lands first. `fifo` rebuilds the head in the order it came
 * apart, like a thread pulled through. `lifo` reverses it, like a liquid
 * poured out and back: the last drop to leave is the first to arrive.
 */
export type FlowOrder = 'fifo' | 'lifo';

/** The rig is moved while fully dissolved, exactly half way. */
export const FLOW_HANDOVER = 0.5;

/** Share of a glyph's rank that is noise, so the front flakes instead of slicing. */
export const FLOW_RANK_JITTER = 0.22;

/** The largest launch window that still leaves the rig invisible at handover. */
export const FLOW_MAX_WINDOW = 0.45;

/** The plateau of the formation envelope, in particle-local progress. */
export const FORMATION_IN: readonly [number, number] = [0.12, 0.34];
export const FORMATION_OUT: readonly [number, number] = [0.66, 0.88];

export interface FlowTiming {
  /** Width of the launch (and landing) sweep, as a fraction of the flight. */
  readonly window: number;
  /** Landing time is `landBase + landSlope * rank`. */
  readonly landBase: number;
  readonly landSlope: number;
}

/** Resolve a launch window and landing order into the three timing numbers. */
export function flowTiming(window: number, order: FlowOrder): FlowTiming {
  const w = Math.min(FLOW_MAX_WINDOW, Math.max(0.02, Number.isFinite(window) ? window : 0.3));
  return order === 'lifo'
    ? { window: w, landBase: 1, landSlope: -w }
    : { window: w, landBase: 1 - w, landSlope: w };
}

export function clamp01(v: number): number {
  return v < 0 ? 0 : v > 1 ? 1 : v;
}

export function smoothstep(a: number, b: number, x: number): number {
  const t = clamp01((x - a) / (b - a));
  return t * t * (3 - 2 * t);
}

/** Quintic ease with zero velocity and acceleration at both ends. */
export function smootherstep(x: number): number {
  const t = clamp01(x);
  return t * t * t * (t * (t * 6 - 15) + 10);
}

/**
 * A glyph's place in the sweep, 0 first and 1 last.
 *
 * `along` is the glyph's signed distance from the body centre along the sweep
 * axis and `radius` the body's half extent. The jitter term keeps the result
 * inside [0,1] so no glyph can launch before the flight or land after it.
 */
export function flowRank(along: number, radius: number, noise: number): number {
  const base = clamp01((along / Math.max(radius, 1e-6)) * 0.5 + 0.5);
  return base * (1 - FLOW_RANK_JITTER) + clamp01(noise) * FLOW_RANK_JITTER;
}

export function launchTime(rank: number, timing: FlowTiming): number {
  return timing.window * rank;
}

export function landTime(rank: number, timing: FlowTiming): number {
  return timing.landBase + timing.landSlope * rank;
}

/** A glyph's own progress along its journey at global time `t`. */
export function particleProgress(t: number, rank: number, timing: FlowTiming): number {
  const launch = launchTime(rank, timing);
  const land = landTime(rank, timing);
  return clamp01((t - launch) / Math.max(land - launch, 1e-6));
}

/**
 * Whether the mesh still owns the fragment of this rank, at the source.
 * The rig shows a fragment until its glyph launches.
 */
export function sourceKeeps(t: number, rank: number, timing: FlowTiming): boolean {
  return t < launchTime(rank, timing);
}

/** Whether the mesh already owns the fragment of this rank, at the destination. */
export function destinationKeeps(t: number, rank: number, timing: FlowTiming): boolean {
  return t > landTime(rank, timing);
}

/**
 * The mask is one affine test, `rank * a + b > 0`, so docked, departing and
 * arriving share a shader with no branch. Docked is `(0, 1)`: always kept.
 */
export function gateCoefficients(
  t: number,
  timing: FlowTiming,
  phase: 'docked' | 'source' | 'destination',
): readonly [number, number] {
  if (phase === 'docked') return [0, 1];
  if (phase === 'source') return [timing.window, -t];
  return [-timing.landSlope, t - timing.landBase];
}

/** Cubic Bezier position. */
export function bezier(p0: Vec3, p1: Vec3, p2: Vec3, p3: Vec3, u: number): Vec3 {
  const v = 1 - u;
  const a = v * v * v;
  const b = 3 * v * v * u;
  const c = 3 * v * u * u;
  const d = u * u * u;
  return [
    a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0],
    a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1],
    a * p0[2] + b * p1[2] + c * p2[2] + d * p3[2],
  ];
}

/** Cubic Bezier derivative (unnormalised tangent). */
export function bezierTangent(p0: Vec3, p1: Vec3, p2: Vec3, p3: Vec3, u: number): Vec3 {
  const v = 1 - u;
  const a = 3 * v * v;
  const b = 6 * v * u;
  const c = 3 * u * u;
  return [
    a * (p1[0] - p0[0]) + b * (p2[0] - p1[0]) + c * (p3[0] - p2[0]),
    a * (p1[1] - p0[1]) + b * (p2[1] - p1[1]) + c * (p3[1] - p2[1]),
    a * (p1[2] - p0[2]) + b * (p2[2] - p1[2]) + c * (p3[2] - p2[2]),
  ];
}

/**
 * Rises to 1 mid-journey and is 0 at both ends: where a glyph is "in flight".
 * Taken over eased distance, not time, so a glyph that has only just launched
 * is still on the surface it left rather than already drawn into the stream.
 */
export function flightEnvelope(eased: number): number {
  return Math.sin(Math.PI * clamp01(eased));
}

/** 1 while a glyph holds its place in the formation, 0 near either head. */
export function formationEnvelope(u: number): number {
  return smoothstep(FORMATION_IN[0], FORMATION_IN[1], u)
    * (1 - smoothstep(FORMATION_OUT[0], FORMATION_OUT[1], u));
}

/** The numbers a style resolves to. Everything the shader needs, nothing else. */
export interface FlowShape {
  readonly timing: FlowTiming;
  /** Spine control points between the two body centres. */
  readonly c1: Vec3;
  readonly c2: Vec3;
  /** How far the body narrows towards the spine mid-flight, 0 to 1. */
  readonly pinch: number;
  /** Twist about the spine at mid-flight, radians. */
  readonly swirl: number;
  /** Lateral wander at mid-flight, world units. */
  readonly turbulence: number;
  /** 0 flies the spine; 1 parks every glyph in the formation grid mid-flight. */
  readonly formation: number;
  readonly box: FlowBox;
  readonly columns: number;
  readonly rows: number;
  /**
   * Explicit parking places, flat XY in [0,1] across `box` with Y up, one per
   * glyph. When present they replace the grid: this is how a `word` is spelt.
   */
  readonly slots?: Float32Array;
  /** Sweep axis in body space: which side of the head goes first. */
  readonly axis: Vec3;
  /** Glyph size multiplier at mid-flight. */
  readonly swell: number;
}

export interface FlowShapeInput {
  readonly style: FlowStyleName;
  readonly from: Vec3;
  readonly to: Vec3;
  /** The visible world rectangle on the z=0 plane. */
  readonly viewport: FlowBox;
  readonly count: number;
  /** Explicit formation rectangle; defaults per style. */
  readonly box?: FlowBox;
  /** Parking places for `word`; see `FlowShape.slots`. */
  readonly slots?: Float32Array;
  /** A point the spine must pass through half way; see `FlowOptions.via`. */
  readonly via?: Vec3;
}

function normalise(v: Vec3, fallback: Vec3): Vec3 {
  const l = Math.hypot(v[0], v[1], v[2]);
  return l > 1e-6 ? [v[0] / l, v[1] / l, v[2] / l] : fallback;
}

/** Columns and rows that tile `box` with at most `count` near-square cells. */
export function formationGrid(box: FlowBox, count: number): { columns: number; rows: number } {
  const w = Math.max(1e-6, box.maxX - box.minX);
  const h = Math.max(1e-6, box.maxY - box.minY);
  const n = Math.max(1, Math.floor(count));
  // Glyph cells are a touch taller than wide, as in a monospace grid.
  const cellAspect = 0.72;
  const columns = Math.max(1, Math.min(n, Math.round(Math.sqrt((n * w) / (h * cellAspect)))));
  const rows = Math.max(1, Math.ceil(n / columns));
  return { columns, rows };
}

/** The cell centre a glyph index holds in the formation. */
export function formationPoint(
  index: number,
  shape: Pick<FlowShape, 'box' | 'columns' | 'rows'> & { readonly slots?: Float32Array },
): Vec3 {
  const { slots } = shape;
  if (slots && slots.length >= 2) {
    const i = (index % Math.floor(slots.length / 2)) * 2;
    return [
      shape.box.minX + (slots[i] ?? 0) * (shape.box.maxX - shape.box.minX),
      shape.box.minY + (slots[i + 1] ?? 0) * (shape.box.maxY - shape.box.minY),
      0,
    ];
  }
  const col = index % shape.columns;
  const row = Math.floor(index / shape.columns) % shape.rows;
  const { box } = shape;
  return [
    box.minX + ((col + 0.5) / shape.columns) * (box.maxX - box.minX),
    box.maxY - ((row + 0.5) / shape.rows) * (box.maxY - box.minY),
    0,
  ];
}

/** How tightly the swarm is drawn as it threads a `via` point. */
export const VIA_PINCH = 0.94;

/**
 * Control points for a cubic from `from` to `to` that passes exactly through
 * `via` at its midpoint. A cubic's midpoint is `(p0 + 3c1 + 3c2 + p3) / 8`, so
 * the pair's mean is fixed; they are spread along the direct line so the curve
 * arrives at and leaves the point travelling the way the journey is going.
 */
export function controlsThrough(from: Vec3, to: Vec3, via: Vec3): { c1: Vec3; c2: Vec3 } {
  const mean = (k: 0 | 1 | 2): number => (8 * via[k] - from[k] - to[k]) / 6;
  const spread = (k: 0 | 1 | 2): number => (to[k] - from[k]) / 6;
  return {
    c1: [mean(0) - spread(0), mean(1) - spread(1), mean(2) - spread(2)],
    c2: [mean(0) + spread(0), mean(1) + spread(1), mean(2) + spread(2)],
  };
}

/** Resolve a named style into concrete numbers for one flight. */
export function flowShape(input: FlowShapeInput): FlowShape {
  const shape = styleShape(input);
  const via = input.via;
  if (!via || shape.formation > 0 || !via.every(Number.isFinite)) return shape;
  return { ...shape, ...controlsThrough(input.from, input.to, via), pinch: Math.max(shape.pinch, VIA_PINCH) };
}

function styleShape(input: FlowShapeInput): FlowShape {
  const { from, to, viewport, style } = input;
  const dx = to[0] - from[0];
  const dy = to[1] - from[1];
  const distance = Math.hypot(dx, dy);
  const dir = normalise([dx, dy, 0], [1, 0, 0]);
  // The perpendicular that bulges upwards, so arcs read as lifted not sagging.
  const perp: Vec3 = dir[0] >= 0 ? [-dir[1], dir[0], 0] : [dir[1], -dir[0], 0];
  const span = Math.max(viewport.maxY - viewport.minY, 1e-6);
  const lerp = (k: number): Vec3 => [from[0] + dx * k, from[1] + dy * k, 0];
  const offset = (p: Vec3, v: Vec3, k: number, z = 0): Vec3 => [p[0] + v[0] * k, p[1] + v[1] * k, p[2] + z];
  const base = {
    box: input.box ?? viewport,
    columns: 1,
    rows: 1,
    formation: 0,
    swell: 1,
  };

  switch (style) {
    case 'pour': {
      // Down the source, along a floor, up into the destination.
      const floor = Math.max(viewport.minY + span * 0.06, Math.min(from[1], to[1]) - span * 0.3);
      return {
        ...base,
        // Drains from the base and fills from the base. A `lifo` order would
        // be the truer pour, but it brings every glyph to the middle of the
        // path at the same instant, which reads as a ball rather than a run.
        timing: flowTiming(0.42, 'fifo'),
        c1: [from[0] + dx * 0.1, floor, 0.1],
        c2: [to[0] - dx * 0.1, floor, 0.1],
        pinch: 0.8,
        swirl: 0.6,
        turbulence: span * 0.012,
        axis: [0, 1, 0],
      };
    }
    case 'leap': {
      const lift = Math.max(span * 0.18, distance * 0.35);
      return {
        ...base,
        timing: flowTiming(0.3, 'fifo'),
        c1: offset(lerp(0.2), [0, 1, 0], lift, 0.3),
        c2: offset(lerp(0.8), [0, 1, 0], lift, 0.3),
        pinch: 0.72,
        swirl: 2.4,
        turbulence: span * 0.02,
        axis: [0, 1, 0],
      };
    }
    case 'curtain':
    case 'word':
    case 'marquee': {
      const box = input.box ?? (style !== 'marquee'
        ? viewport
        : {
            minX: viewport.minX,
            maxX: viewport.maxX,
            minY: (viewport.minY + viewport.maxY) / 2 - span * 0.06,
            maxY: (viewport.minY + viewport.maxY) / 2 + span * 0.06,
          });
      const grid = formationGrid(box, input.count);
      return {
        ...base,
        box,
        columns: grid.columns,
        rows: grid.rows,
        // A short window: every glyph must be parked when the screen swaps.
        timing: flowTiming(0.2, 'fifo'),
        c1: lerp(0.33),
        c2: lerp(0.66),
        pinch: 0,
        swirl: 0.5,
        turbulence: span * 0.01,
        formation: 1,
        axis: [0, 1, 0],
        swell: style === 'marquee' ? 1.15 : 1.5,
        ...(style === 'word' && input.slots && input.slots.length >= 2 ? { slots: input.slots } : {}),
      };
    }
    default: {
      // An S-curve: leave along one side of the direct line, arrive along the other.
      const bulge = Math.max(span * 0.1, distance * 0.28);
      return {
        ...base,
        timing: flowTiming(0.34, 'fifo'),
        c1: offset(lerp(0.3), perp, bulge, 0.25),
        c2: offset(lerp(0.7), perp, -bulge * 0.55, 0.25),
        pinch: 0.74,
        swirl: 3.2,
        turbulence: span * 0.016,
        // The side facing the destination is drawn off first.
        axis: [-dir[0], -dir[1], 0],
      };
    }
  }
}

/** Per-particle constants. */
export interface FlowParticle {
  readonly index: number;
  /** Offset from the body centre at the source and destination poses, world units. */
  readonly sourceOffset: Vec3;
  readonly destinationOffset: Vec3;
  /** Three uniform randoms in [0,1). */
  readonly seed: Vec3;
}

function rotateAbout(v: Vec3, axis: Vec3, angle: number): Vec3 {
  const c = Math.cos(angle);
  const s = Math.sin(angle);
  const d = v[0] * axis[0] + v[1] * axis[1] + v[2] * axis[2];
  const cx = axis[1] * v[2] - axis[2] * v[1];
  const cy = axis[2] * v[0] - axis[0] * v[2];
  const cz = axis[0] * v[1] - axis[1] * v[0];
  return [
    v[0] * c + cx * s + axis[0] * d * (1 - c),
    v[1] * c + cy * s + axis[1] * d * (1 - c),
    v[2] * c + cz * s + axis[2] * d * (1 - c),
  ];
}

/**
 * Where one glyph is at particle-local progress `u`.
 *
 * At `u = 0` this is exactly the source body point and at `u = 1` exactly the
 * destination body point: every mid-flight term carries an envelope that is
 * zero at both ends. That is what lets the swarm hand over to the mesh with
 * no pop.
 */
export function particlePosition(
  u: number,
  particle: FlowParticle,
  from: Vec3,
  to: Vec3,
  shape: FlowShape,
): Vec3 {
  const e = smootherstep(u);
  const env = flightEnvelope(e);
  const spine = bezier(from, shape.c1, shape.c2, to, e);
  const tangent = normalise(bezierTangent(from, shape.c1, shape.c2, to, e), [1, 0, 0]);
  const s = particle.sourceOffset;
  const d = particle.destinationOffset;
  const blended: Vec3 = [s[0] + (d[0] - s[0]) * e, s[1] + (d[1] - s[1]) * e, s[2] + (d[2] - s[2]) * e];
  const narrowed = 1 - shape.pinch * env ** 0.7;
  const twisted = rotateAbout(blended, tangent, shape.swirl * env * (0.5 + particle.seed[0]));
  const phase = u * Math.PI * 2;
  const wander: Vec3 = [
    Math.sin(particle.seed[1] * 43 + phase * 1.3),
    Math.cos(particle.seed[2] * 37 + phase * 1.1),
    Math.sin(particle.seed[0] * 29 + phase * 0.9),
  ];
  const k = shape.turbulence * env;
  const body: Vec3 = [
    spine[0] + twisted[0] * narrowed + wander[0] * k,
    spine[1] + twisted[1] * narrowed + wander[1] * k,
    spine[2] + twisted[2] * narrowed + wander[2] * k,
  ];
  const hold = shape.formation * formationEnvelope(u);
  if (hold <= 0) return body;
  const cell = formationPoint(particle.index, shape);
  // Fully parked is the cell itself, with no rounding left over from the body.
  if (hold >= 1) return cell;
  return [
    body[0] + (cell[0] - body[0]) * hold,
    body[1] + (cell[1] - body[1]) * hold,
    body[2] + (cell[2] - body[2]) * hold,
  ];
}

// --- words -------------------------------------------------------------------

/** A coverage bitmap: `data[y * width + x] > 0` is ink. Row 0 is the top. */
export interface InkMask {
  readonly width: number;
  readonly height: number;
  readonly data: ArrayLike<number>;
}

/**
 * Scatter `count` parking places over the ink of a mask. Returns flat XY in
 * [0,1] with Y up, or an empty array when the mask holds no ink. Stratified
 * over the ink pixels so the strokes fill evenly rather than clumping.
 */
export function sampleInk(mask: InkMask, count: number, rng: () => number): Float32Array {
  const ink: number[] = [];
  const total = mask.width * mask.height;
  for (let i = 0; i < total; i++) if ((mask.data[i] ?? 0) > 0) ink.push(i);
  const n = Math.max(0, Math.floor(count));
  if (ink.length === 0 || n === 0 || mask.width <= 0 || mask.height <= 0) return new Float32Array(0);
  const out = new Float32Array(n * 2);
  for (let i = 0; i < n; i++) {
    const pick = ink[Math.min(ink.length - 1, Math.floor(((i + rng()) / n) * ink.length))] ?? 0;
    const x = pick % mask.width;
    const y = Math.floor(pick / mask.width);
    out[i * 2] = (x + rng()) / mask.width;
    out[i * 2 + 1] = 1 - (y + rng()) / mask.height;
  }
  return out;
}

/** Share of a mask that is ink, 0 to 1. */
export function inkCoverage(mask: InkMask): number {
  const total = mask.width * mask.height;
  if (!(total > 0)) return 0;
  let ink = 0;
  for (let i = 0; i < total; i++) if ((mask.data[i] ?? 0) > 0) ink++;
  return ink / total;
}

/**
 * The rectangle a word of the given aspect (width over height) occupies:
 * centred in `within`, as wide as `fill` allows, never taller than half of it.
 */
export function wordBox(within: FlowBox, aspect: number, fill = 0.8): FlowBox {
  const w = within.maxX - within.minX;
  const h = within.maxY - within.minY;
  const a = Number.isFinite(aspect) && aspect > 0 ? aspect : 1;
  let width = w * fill;
  let height = width / a;
  if (height > h * 0.5) {
    height = h * 0.5;
    width = height * a;
  }
  const cx = (within.minX + within.maxX) / 2;
  const cy = (within.minY + within.maxY) / 2;
  return { minX: cx - width / 2, maxX: cx + width / 2, minY: cy - height / 2, maxY: cy + height / 2 };
}
