import { describe, expect, it } from 'vitest';
import {
  FLOW_HANDOVER, FLOW_MAX_WINDOW, destinationKeeps, flowRank, flowShape, flowTiming,
  formationEnvelope, formationGrid, formationPoint, gateCoefficients, landTime, launchTime,
  VIA_PINCH, bezier, controlsThrough, inkCoverage, particlePosition, particleProgress, sampleInk, sourceKeeps, wordBox,
  type FlowParticle, type Vec3,
} from '../src/flow/path';
import { createFlowRng, sampleSurface } from '../src/flow/sample';
import { createFlowEngine } from '../src/flow/index';
import type { FlowStyle } from '../src/contracts';

const VIEW = { minX: -2, maxX: 2, minY: -1.2, maxY: 1.2 };
const STYLES: FlowStyle[] = ['stream', 'pour', 'leap', 'curtain', 'marquee', 'word'];
const FROM: Vec3 = [-1.2, 0.1, 0];
const TO: Vec3 = [1.3, -0.6, 0];

function particle(index: number): FlowParticle {
  const rng = createFlowRng(index + 1);
  return {
    index,
    sourceOffset: [rng() - 0.5, rng() - 0.5, rng() - 0.5],
    destinationOffset: [(rng() - 0.5) * 0.3, (rng() - 0.5) * 0.3, (rng() - 0.5) * 0.3],
    seed: [rng(), rng(), rng()],
  };
}

describe('flow timing', () => {
  it('clamps the launch window so the rig is always hidden at handover', () => {
    expect(flowTiming(0.9, 'fifo').window).toBe(FLOW_MAX_WINDOW);
    expect(flowTiming(Number.NaN, 'fifo').window).toBeGreaterThan(0);
  });

  it.each(['fifo', 'lifo'] as const)('never shows a fragment at handover (%s)', (order) => {
    const timing = flowTiming(FLOW_MAX_WINDOW, order);
    for (let i = 0; i <= 20; i++) {
      const rank = i / 20;
      expect(launchTime(rank, timing)).toBeLessThan(FLOW_HANDOVER);
      expect(landTime(rank, timing)).toBeGreaterThan(FLOW_HANDOVER);
      expect(sourceKeeps(FLOW_HANDOVER, rank, timing)).toBe(false);
      expect(destinationKeeps(FLOW_HANDOVER, rank, timing)).toBe(false);
    }
  });

  it('starts whole at the source and ends whole at the destination', () => {
    const timing = flowTiming(0.3, 'fifo');
    for (let i = 0; i <= 10; i++) {
      const rank = i / 10;
      expect(sourceKeeps(-1e-6, rank, timing)).toBe(true);
      expect(destinationKeeps(1 + 1e-6, rank, timing)).toBe(true);
      expect(particleProgress(0, rank, timing)).toBe(0);
      expect(particleProgress(1, rank, timing)).toBe(1);
    }
  });

  it('lands in launch order for fifo and in reverse for lifo', () => {
    const fifo = flowTiming(0.3, 'fifo');
    const lifo = flowTiming(0.3, 'lifo');
    expect(landTime(0.2, fifo)).toBeLessThan(landTime(0.8, fifo));
    expect(landTime(0.2, lifo)).toBeGreaterThan(landTime(0.8, lifo));
  });

  it('keeps rank inside [0,1] whatever the inputs', () => {
    for (const along of [-9, -1, 0, 1, 9]) {
      for (const noise of [-1, 0, 0.5, 1, 2]) {
        const rank = flowRank(along, 1, noise);
        expect(rank).toBeGreaterThanOrEqual(0);
        expect(rank).toBeLessThanOrEqual(1);
      }
    }
    expect(Number.isFinite(flowRank(1, 0, 0.5))).toBe(true);
  });

  it('expresses the mask as one affine test that agrees with the predicates', () => {
    const timing = flowTiming(0.3, 'lifo');
    expect(gateCoefficients(0.4, timing, 'docked')).toEqual([0, 1]);
    for (const t of [0.05, 0.2, 0.8, 0.95]) {
      for (const rank of [0, 0.3, 0.7, 1]) {
        const [a, b] = gateCoefficients(t, timing, 'source');
        expect(rank * a + b > 0).toBe(sourceKeeps(t, rank, timing));
        const [c, d] = gateCoefficients(t, timing, 'destination');
        expect(rank * c + d > 0).toBe(destinationKeeps(t, rank, timing));
      }
    }
  });
});

describe('flow paths', () => {
  it.each(STYLES)('%s: a glyph leaves from and returns to exactly its body point', (style) => {
    const shape = flowShape({ style, from: FROM, to: TO, viewport: VIEW, count: 500 });
    for (let i = 0; i < 12; i++) {
      const p = particle(i);
      const start = particlePosition(0, p, FROM, TO, shape);
      const end = particlePosition(1, p, FROM, TO, shape);
      for (let k = 0; k < 3; k++) {
        expect(start[k]).toBeCloseTo((FROM[k] ?? 0) + (p.sourceOffset[k] ?? 0), 9);
        expect(end[k]).toBeCloseTo((TO[k] ?? 0) + (p.destinationOffset[k] ?? 0), 9);
      }
    }
  });

  it.each(STYLES)('%s: stays finite along the whole journey, even with no distance to go', (style) => {
    for (const to of [TO, FROM]) {
      const shape = flowShape({ style, from: FROM, to, viewport: VIEW, count: 500 });
      for (let i = 0; i < 6; i++) {
        for (let s = 0; s <= 20; s++) {
          const point = particlePosition(s / 20, particle(i), FROM, to, shape);
          expect(point.every(Number.isFinite)).toBe(true);
        }
      }
    }
  });

  it('parks formation styles where neither pose can move them', () => {
    const a = flowShape({ style: 'curtain', from: FROM, to: TO, viewport: VIEW, count: 400 });
    const b = flowShape({ style: 'curtain', from: FROM, to: [-1.8, 1, 0], viewport: VIEW, count: 400 });
    expect(formationEnvelope(0.5)).toBe(1);
    for (let i = 0; i < 10; i++) {
      const p = particle(i * 37);
      const held = particlePosition(0.5, p, FROM, TO, a);
      const retargeted = particlePosition(0.5, p, FROM, [-1.8, 1, 0], b);
      expect(held).toEqual(retargeted);
      expect(held).toEqual(formationPoint(p.index, a));
    }
  });

  it('has every glyph parked at handover for the formation styles', () => {
    for (const style of ['curtain', 'marquee', 'word'] as const) {
      const { timing } = flowShape({ style, from: FROM, to: TO, viewport: VIEW, count: 400 });
      for (let i = 0; i <= 10; i++) {
        expect(formationEnvelope(particleProgress(FLOW_HANDOVER, i / 10, timing))).toBe(1);
      }
    }
  });

  it('tiles the formation box without leaving it', () => {
    const box = { minX: -3, maxX: 3, minY: -1, maxY: 1 };
    const grid = formationGrid(box, 900);
    expect(grid.columns * grid.rows).toBeGreaterThanOrEqual(900);
    expect(grid.columns).toBeGreaterThan(grid.rows);
    for (const index of [0, 1, 450, 899]) {
      const [x, y] = formationPoint(index, { box, ...grid });
      expect(x).toBeGreaterThan(box.minX);
      expect(x).toBeLessThan(box.maxX);
      expect(y).toBeGreaterThan(box.minY);
      expect(y).toBeLessThan(box.maxY);
    }
    expect(formationGrid({ minX: 0, maxX: 0, minY: 0, maxY: 0 }, 0)).toEqual({ columns: 1, rows: 1 });
  });
});

describe('surface sampling', () => {
  const square = {
    positions: [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0],
    indices: [0, 1, 2, 0, 2, 3],
  };

  it('is deterministic for a seed and stays on the surface', () => {
    const a = sampleSurface([square], 200, createFlowRng(7));
    const b = sampleSurface([square], 200, createFlowRng(7));
    expect(Array.from(a)).toEqual(Array.from(b));
    for (let i = 0; i < 200; i++) {
      expect(a[i * 3]).toBeGreaterThanOrEqual(0);
      expect(a[i * 3]).toBeLessThanOrEqual(1);
      expect(a[i * 3 + 2]).toBe(0);
    }
  });

  it('weights by area across sources', () => {
    const big = { positions: [10, 0, 0, 13, 0, 0, 10, 3, 0] };
    const small = { positions: [0, 0, 0, 1, 0, 0, 0, 1, 0] };
    const points = sampleSurface([big, small], 2000, createFlowRng(3));
    let onBig = 0;
    for (let i = 0; i < 2000; i++) if ((points[i * 3] ?? 0) >= 10) onBig++;
    expect(onBig / 2000).toBeGreaterThan(0.85);
    expect(onBig / 2000).toBeLessThan(0.95);
  });

  it('returns nothing for degenerate input instead of NaNs', () => {
    expect(sampleSurface([{ positions: [0, 0, 0, 0, 0, 0, 0, 0, 0] }], 10, createFlowRng(1))).toHaveLength(0);
    expect(sampleSurface([], 10, createFlowRng(1))).toHaveLength(0);
  });
});

describe('flow engine without a stage', () => {
  it('is inert until a host places the head', () => {
    const flow = createFlowEngine();
    expect(flow.engaged).toBe(false);
    expect(flow.pose).toEqual({ x: 0, y: 0, scale: 1 });
    flow.update(0.016, 0);
    expect(flow.engaged).toBe(false);
    flow.place({ x: 1, y: 2, scale: 0.5 });
    expect(flow.engaged).toBe(true);
    expect(flow.pose).toEqual({ x: 1, y: 2, scale: 0.5 });
  });

  it('arrives at once when there is nothing to fly, and still honours a hold', async () => {
    const flow = createFlowEngine();
    await flow.flowTo({ x: 3, y: 0, scale: 2 }, { hold: true });
    await flow.reachHold();
    expect(flow.active).toBe(false);
    flow.retarget({ x: 4, y: 1, scale: 1 });
    flow.release();
    expect(flow.pose).toEqual({ x: 4, y: 1, scale: 1 });
  });

  it('refuses a non-finite pose rather than poisoning the rig transform', () => {
    const flow = createFlowEngine();
    flow.place({ x: Number.NaN, y: Number.POSITIVE_INFINITY, scale: -3 });
    expect(Number.isFinite(flow.pose.x)).toBe(true);
    expect(Number.isFinite(flow.pose.y)).toBe(true);
    expect(flow.pose.scale).toBeGreaterThan(0);
  });

  it('disposes idempotently and ignores calls afterwards', async () => {
    const flow = createFlowEngine();
    flow.dispose();
    flow.dispose();
    await flow.flowTo({ x: 1, y: 1, scale: 1 });
    expect(flow.engaged).toBe(false);
  });
});

describe('words', () => {
  // A 4x2 mask with ink only in the left column: an "I".
  const mask = { width: 4, height: 2, data: [1, 0, 0, 0, 1, 0, 0, 0] };

  it('parks glyphs only on ink, with Y up', () => {
    const slots = sampleInk(mask, 300, createFlowRng(5));
    expect(slots).toHaveLength(600);
    for (let i = 0; i < 300; i++) {
      expect(slots[i * 2]).toBeGreaterThanOrEqual(0);
      expect(slots[i * 2]).toBeLessThanOrEqual(0.25);
      expect(slots[i * 2 + 1]).toBeGreaterThanOrEqual(0);
      expect(slots[i * 2 + 1]).toBeLessThanOrEqual(1);
    }
    const top = { width: 1, height: 2, data: [1, 0] };
    const high = sampleInk(top, 50, createFlowRng(5));
    for (let i = 0; i < 50; i++) expect(high[i * 2 + 1]).toBeGreaterThanOrEqual(0.5);
  });

  it('fills the strokes evenly rather than clumping', () => {
    const slots = sampleInk(mask, 400, createFlowRng(9));
    let upper = 0;
    for (let i = 0; i < 400; i++) if ((slots[i * 2 + 1] ?? 0) > 0.5) upper++;
    expect(upper).toBe(200);
  });

  it('yields nothing for an empty mask and measures coverage', () => {
    expect(sampleInk({ width: 2, height: 2, data: [0, 0, 0, 0] }, 10, createFlowRng(1))).toHaveLength(0);
    expect(inkCoverage(mask)).toBe(0.25);
    expect(inkCoverage({ width: 0, height: 0, data: [] })).toBe(0);
  });

  it('fits a word inside the view, centred, whatever its aspect', () => {
    for (const aspect of [0.2, 1, 5, 40, Number.NaN]) {
      const box = wordBox(VIEW, aspect);
      expect(box.minX).toBeGreaterThanOrEqual(VIEW.minX);
      expect(box.maxX).toBeLessThanOrEqual(VIEW.maxX);
      expect(box.maxY - box.minY).toBeLessThanOrEqual((VIEW.maxY - VIEW.minY) * 0.5 + 1e-9);
      expect((box.minX + box.maxX) / 2).toBeCloseTo(0, 9);
      expect((box.minY + box.maxY) / 2).toBeCloseTo(0, 9);
    }
  });

  it('parks a word flight on its slots, and falls back to the grid without them', () => {
    const slots = sampleInk(mask, 64, createFlowRng(2));
    const box = wordBox(VIEW, 2);
    const shape = flowShape({ style: 'word', from: FROM, to: TO, viewport: VIEW, count: 64, box, slots });
    const held = particlePosition(0.5, particle(3), FROM, TO, shape);
    expect(held[0]).toBeCloseTo(box.minX + (slots[6] ?? 0) * (box.maxX - box.minX), 9);
    expect(held[1]).toBeCloseTo(box.minY + (slots[7] ?? 0) * (box.maxY - box.minY), 9);
    const plain = flowShape({ style: 'word', from: FROM, to: TO, viewport: VIEW, count: 64 });
    expect(plain.slots).toBeUndefined();
    expect(particlePosition(0.5, particle(3), FROM, TO, plain)).toEqual(formationPoint(3, plain));
  });
});

describe('threading a via point', () => {
  const via: Vec3 = [0.2, 0.9, 0];

  it('passes exactly through the point at the midpoint', () => {
    const { c1, c2 } = controlsThrough(FROM, TO, via);
    const mid = bezier(FROM, c1, c2, TO, 0.5);
    for (let k = 0; k < 3; k++) expect(mid[k]).toBeCloseTo(via[k] ?? 0, 9);
  });

  it.each(['stream', 'pour', 'leap'] as const)('%s: threads tight and keeps exact endpoints', (style) => {
    const shape = flowShape({ style, from: FROM, to: TO, viewport: VIEW, count: 100, via });
    expect(shape.pinch).toBeGreaterThanOrEqual(VIA_PINCH);
    const p = particle(4);
    const start = particlePosition(0, p, FROM, TO, shape);
    const mid = particlePosition(0.5, p, FROM, TO, shape);
    expect(start[0]).toBeCloseTo(FROM[0] + p.sourceOffset[0], 9);
    // Drawn tight: far closer to the via point than the glyph sits from its body centre.
    expect(Math.hypot(mid[0] - via[0], mid[1] - via[1])).toBeLessThan(0.2);
  });

  it('is ignored by formation styles and by a non-finite point', () => {
    const plain = flowShape({ style: 'curtain', from: FROM, to: TO, viewport: VIEW, count: 100 });
    expect(flowShape({ style: 'curtain', from: FROM, to: TO, viewport: VIEW, count: 100, via }).c1).toEqual(plain.c1);
    const stream = flowShape({ style: 'stream', from: FROM, to: TO, viewport: VIEW, count: 100 });
    expect(flowShape({ style: 'stream', from: FROM, to: TO, viewport: VIEW, count: 100, via: [Number.NaN, 0, 0] }).c1)
      .toEqual(stream.c1);
  });
});
