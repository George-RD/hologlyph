/**
 * Area-weighted surface sampling for the glyph swarm.
 *
 * The swarm's glyphs must start and finish on the head, so their homes are
 * drawn from the body's own triangles. Sampling is deterministic for a given
 * RNG: the same avatar always yields the same swarm, which keeps captures
 * comparable from run to run.
 */

/** Deterministic 32-bit generator (mulberry32). */
export function createFlowRng(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export interface TriangleSource {
  /** Flat XYZ positions, already in the space the samples should live in. */
  readonly positions: ArrayLike<number>;
  /** Triangle indices; omitted for non-indexed geometry. */
  readonly indices?: ArrayLike<number> | null;
}

/**
 * Draw `count` points uniformly by area from one or more triangle soups.
 * Returns flat XYZ. Degenerate input yields an empty array rather than NaNs.
 */
export function sampleSurface(
  sources: readonly TriangleSource[],
  count: number,
  rng: () => number,
): Float32Array {
  // Cumulative area table across every source.
  const tris: Array<{ s: number; a: number; b: number; c: number }> = [];
  const cumulative: number[] = [];
  let total = 0;
  for (let s = 0; s < sources.length; s++) {
    const src = sources[s];
    if (!src) continue;
    const p = src.positions;
    const idx = src.indices;
    const triCount = Math.floor((idx ? idx.length : p.length / 3) / 3);
    for (let t = 0; t < triCount; t++) {
      const a = idx ? (idx[t * 3] ?? 0) : t * 3;
      const b = idx ? (idx[t * 3 + 1] ?? 0) : t * 3 + 1;
      const c = idx ? (idx[t * 3 + 2] ?? 0) : t * 3 + 2;
      const ax = p[a * 3] ?? 0, ay = p[a * 3 + 1] ?? 0, az = p[a * 3 + 2] ?? 0;
      const ux = (p[b * 3] ?? 0) - ax, uy = (p[b * 3 + 1] ?? 0) - ay, uz = (p[b * 3 + 2] ?? 0) - az;
      const vx = (p[c * 3] ?? 0) - ax, vy = (p[c * 3 + 1] ?? 0) - ay, vz = (p[c * 3 + 2] ?? 0) - az;
      const area = 0.5 * Math.hypot(uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx);
      if (!(area > 0) || !Number.isFinite(area)) continue;
      total += area;
      tris.push({ s, a, b, c });
      cumulative.push(total);
    }
  }
  const n = Math.max(0, Math.floor(count));
  if (tris.length === 0 || n === 0) return new Float32Array(0);

  const out = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) {
    const target = rng() * total;
    let lo = 0;
    let hi = cumulative.length - 1;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if ((cumulative[mid] ?? 0) < target) lo = mid + 1;
      else hi = mid;
    }
    const tri = tris[lo];
    const p = tri ? sources[tri.s]?.positions : undefined;
    if (!tri || !p) continue;
    let u = rng();
    let v = rng();
    if (u + v > 1) {
      u = 1 - u;
      v = 1 - v;
    }
    const w = 1 - u - v;
    for (let k = 0; k < 3; k++) {
      out[i * 3 + k] =
        w * (p[tri.a * 3 + k] ?? 0) + u * (p[tri.b * 3 + k] ?? 0) + v * (p[tri.c * 3 + k] ?? 0);
    }
  }
  return out;
}
