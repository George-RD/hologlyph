import { describe, expect, it } from 'vitest';
import { poseForRect, veilOpacity, worldPerPixel } from '../src/agent/index';

const bounds = { min: [-0.3, 0, -0.2], max: [0.3, 0.8, 0.2] } as const;
const base = { viewportWidth: 1000, viewportHeight: 800, fov: 14, distance: 10, bounds };

describe('agent pose fitting', () => {
  it('centres the bust on the rectangle', () => {
    const wpp = worldPerPixel(14, 10, 800);
    const pose = poseForRect({ ...base, rect: { left: 400, top: 300, width: 200, height: 200 }, padding: 0 });
    // Body centre is (0, 0.4) in root space; the rectangle is the viewport centre.
    expect(pose.x).toBeCloseTo(0, 9);
    expect(pose.y + 0.4 * pose.scale).toBeCloseTo(0, 9);
    expect(0.8 * pose.scale).toBeCloseTo(200 * wpp, 9);
  });

  it('fits by the tighter dimension and never overflows the rectangle', () => {
    const wpp = worldPerPixel(14, 10, 800);
    const wide = poseForRect({ ...base, rect: { left: 0, top: 0, width: 900, height: 100 }, padding: 0 });
    expect(0.8 * wide.scale).toBeCloseTo(100 * wpp, 9);
    const tall = poseForRect({ ...base, rect: { left: 0, top: 0, width: 60, height: 700 }, padding: 0 });
    expect(0.6 * tall.scale).toBeCloseTo(60 * wpp, 9);
  });

  it('maps page down to world down and page right to world right', () => {
    const upperLeft = poseForRect({ ...base, rect: { left: 0, top: 0, width: 100, height: 100 } });
    const lowerRight = poseForRect({ ...base, rect: { left: 900, top: 700, width: 100, height: 100 } });
    expect(upperLeft.x).toBeLessThan(lowerRight.x);
    expect(upperLeft.y).toBeGreaterThan(lowerRight.y);
  });

  it('shrinks with padding and survives a degenerate rectangle', () => {
    const rect = { left: 100, top: 100, width: 300, height: 300 };
    expect(poseForRect({ ...base, rect, padding: 0.5 }).scale)
      .toBeCloseTo(poseForRect({ ...base, rect, padding: 0 }).scale * 0.5, 9);
    const none = poseForRect({ ...base, rect: { left: 0, top: 0, width: 0, height: 0 } });
    expect(none.scale).toBeGreaterThan(0);
    expect(Number.isFinite(none.x) && Number.isFinite(none.y)).toBe(true);
  });
});

describe('veil', () => {
  it('is clear at both ends and opaque across the hold', () => {
    expect(veilOpacity(0)).toBe(0);
    expect(veilOpacity(1)).toBe(0);
    expect(veilOpacity(0.5)).toBe(1);
    expect(veilOpacity(0.3)).toBeGreaterThan(0);
    expect(veilOpacity(0.3)).toBeLessThan(1);
  });
});
