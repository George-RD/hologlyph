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

/** Relative glyph density for a triangle, from its unit normal and centroid. */
export type TriangleImportance = (
  source: number,
  normal: readonly [number, number, number],
  centroid: readonly [number, number, number],
) => number;

/** Where each sample sits: its source, its triangle's corners and weights. */
export interface SurfaceSamples {
  readonly count: number;
  /** Index into the sources, one per sample. */
  readonly source: Uint16Array;
  /** Three vertex indices per sample. */
  readonly corners: Uint32Array;
  /** Three barycentric weights per sample, matching `corners`. */
  readonly weights: Float32Array;
}

/**
 * Choose `count` places uniformly by area across one or more triangle soups,
 * returned as triangle corners and barycentric weights so a caller can follow
 * a surface that deforms. Degenerate input yields zero samples, never NaNs.
 */
export function sampleTriangles(
  sources: readonly TriangleSource[],
  count: number,
  rng: () => number,
  importance?: TriangleImportance,
): SurfaceSamples {
  const tris: number[] = [];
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
      const weight = importance
        ? Math.max(0, importance(s, [
          (uy * vz - uz * vy) / (2 * area), (uz * vx - ux * vz) / (2 * area), (ux * vy - uy * vx) / (2 * area),
        ], [ax + (ux + vx) / 3, ay + (uy + vy) / 3, az + (uz + vz) / 3]))
        : 1;
      if (!(weight > 0)) continue;
      total += area * weight;
      tris.push(s, a, b, c);
      cumulative.push(total);
    }
  }
  const n = cumulative.length === 0 ? 0 : Math.max(0, Math.floor(count));
  const source = new Uint16Array(n);
  const corners = new Uint32Array(n * 3);
  const weights = new Float32Array(n * 3);
  // Stratified along the cumulative area: every stretch of surface gets its
  // share, so the samples are far more even than independent draws. The order
  // is then shuffled, so a glyph's index says nothing about where it lives.
  const order = Array.from({ length: n }, (_, i) => i);
  for (let i = n - 1; i > 0; i--) {
    const j = Math.floor(rng() * (i + 1));
    const held = order[i] ?? 0;
    order[i] = order[j] ?? 0;
    order[j] = held;
  }
  for (let k = 0; k < n; k++) {
    const i = order[k] ?? 0;
    const target = ((k + rng()) / n) * total;
    let lo = 0;
    let hi = cumulative.length - 1;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if ((cumulative[mid] ?? 0) < target) lo = mid + 1;
      else hi = mid;
    }
    let u = rng();
    let v = rng();
    if (u + v > 1) {
      u = 1 - u;
      v = 1 - v;
    }
    source[i] = tris[lo * 4] ?? 0;
    corners[i * 3] = tris[lo * 4 + 1] ?? 0;
    corners[i * 3 + 1] = tris[lo * 4 + 2] ?? 0;
    corners[i * 3 + 2] = tris[lo * 4 + 3] ?? 0;
    weights[i * 3] = 1 - u - v;
    weights[i * 3 + 1] = u;
    weights[i * 3 + 2] = v;
  }
  return { count: n, source, corners, weights };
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
  const samples = sampleTriangles(sources, count, rng);
  const out = new Float32Array(samples.count * 3);
  for (let i = 0; i < samples.count; i++) {
    const p = sources[samples.source[i] ?? 0]?.positions;
    if (!p) continue;
    for (let c = 0; c < 3; c++) {
      const vertex = samples.corners[i * 3 + c] ?? 0;
      const weight = samples.weights[i * 3 + c] ?? 0;
      for (let k = 0; k < 3; k++) out[i * 3 + k] = (out[i * 3 + k] ?? 0) + weight * (p[vertex * 3 + k] ?? 0);
    }
  }
  return out;
}
