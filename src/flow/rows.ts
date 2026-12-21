/**
 * Rows of text across a surface.
 *
 * The head's skin is written, not sprinkled: its glyphs sit in level rows that
 * run round the surface like lines on a page, so letters can drift along them.
 * A row is where a horizontal plane cuts the mesh. Each cut is chained,
 * triangle to triangle, into a line that follows the skin; a place on a line is
 * returned as triangle corners and weights, so it can follow the surface as it
 * deforms. Pure: no GPU, no three.
 */
import type { TriangleSource } from './sample';

type Weights = readonly [number, number, number];

interface Segment {
  readonly source: number;
  readonly corners: readonly [number, number, number];
  readonly from: Weights;
  readonly to: Weights;
  readonly length: number;
  /** Welded edge the segment enters and leaves its triangle by. */
  readonly enter: number;
  readonly leave: number;
}

/** One unbroken line of a row. */
export interface RowLine {
  /** Row number, counted up from the lowest. */
  readonly row: number;
  /** True where the line runs right round and meets itself. */
  readonly closed: boolean;
  readonly length: number;
  readonly segments: readonly Segment[];
  /** Distance along the line at which each segment starts. */
  readonly starts: readonly number[];
}

/** A place on a line: which triangle, and where in it. */
export interface RowPlace {
  source: number;
  corners: [number, number, number];
  weights: [number, number, number];
}

/** Weld vertices that share a position, so a seam in the mesh does not break a line. */
function weld(positions: ArrayLike<number>, quantum: number): Uint32Array {
  const count = Math.floor(positions.length / 3);
  const ids = new Uint32Array(count);
  const seen = new Map<string, number>();
  for (let i = 0; i < count; i++) {
    const key = `${Math.round((positions[i * 3] ?? 0) / quantum)},${Math.round((positions[i * 3 + 1] ?? 0) / quantum)},${Math.round((positions[i * 3 + 2] ?? 0) / quantum)}`;
    let id = seen.get(key);
    if (id === undefined) {
      id = seen.size;
      seen.set(key, id);
    }
    ids[i] = id;
  }
  return ids;
}

/**
 * Cut the sources into rows `pitch` apart, the lowest half a pitch above
 * `minY`. Lines run the way text reads on a surface seen from +Z: left to
 * right across the front. Sources for which `include` is false are skipped.
 * Distance along a line counts travel in Z at `depthWeight` of its worth:
 * below 1, letters are spaced further apart where the surface turns away
 * from a viewer on +Z, so they do not pile up at the silhouette.
 */
export function sliceRows(
  sources: readonly TriangleSource[],
  pitch: number,
  minY: number,
  include: (source: number) => boolean = () => true,
  depthWeight = 1,
): RowLine[] {
  if (!(pitch > 0) || !Number.isFinite(pitch) || !Number.isFinite(minY)) return [];
  const rows = new Map<number, Segment[]>();
  let offset = 0;
  for (let s = 0; s < sources.length; s++) {
    const src = sources[s];
    if (!src || !include(s)) continue;
    const p = src.positions;
    const idx = src.indices;
    const welded = weld(p, pitch * 1e-4);
    const stride = welded.length + 1;
    const triangles = Math.floor((idx ? idx.length : p.length / 3) / 3);
    for (let t = 0; t < triangles; t++) {
      const v: [number, number, number] = [
        idx ? idx[t * 3] ?? 0 : t * 3, idx ? idx[t * 3 + 1] ?? 0 : t * 3 + 1, idx ? idx[t * 3 + 2] ?? 0 : t * 3 + 2,
      ];
      const y: Weights = [p[v[0] * 3 + 1] ?? 0, p[v[1] * 3 + 1] ?? 0, p[v[2] * 3 + 1] ?? 0];
      const low = Math.min(y[0], y[1], y[2]);
      const high = Math.max(y[0], y[1], y[2]);
      if (!(high > low)) continue;
      const ux = (p[v[1] * 3] ?? 0) - (p[v[0] * 3] ?? 0), uy = y[1] - y[0], uz = (p[v[1] * 3 + 2] ?? 0) - (p[v[0] * 3 + 2] ?? 0);
      const vx = (p[v[2] * 3] ?? 0) - (p[v[0] * 3] ?? 0), vy = y[2] - y[0], vz = (p[v[2] * 3 + 2] ?? 0) - (p[v[0] * 3 + 2] ?? 0);
      // Reading direction along the surface: up crossed with the face normal.
      const dx = ux * vy - uy * vx;
      const dz = -(uy * vz - uz * vy);
      const first = Math.max(0, Math.ceil((low - minY) / pitch - 0.5));
      for (let row = first; ; row++) {
        const plane = minY + (row + 0.5) * pitch;
        // A vertex on the plane counts as below it, so every cut has two ends.
        if (!(plane < high)) break;
        if (plane < low) continue;
        const ends: Array<{ weights: [number, number, number]; edge: number }> = [];
        for (let e = 0; e < 3; e++) {
          const i = e, j = (e + 1) % 3;
          const yi = y[i] ?? 0, yj = y[j] ?? 0;
          if ((yi > plane) === (yj > plane)) continue;
          const along = (plane - yi) / (yj - yi);
          const weights: [number, number, number] = [0, 0, 0];
          weights[i] = 1 - along;
          weights[j] = along;
          const wi = welded[v[i] ?? 0] ?? 0, wj = welded[v[j] ?? 0] ?? 0;
          ends.push({ weights, edge: offset + Math.min(wi, wj) * stride + Math.max(wi, wj) });
        }
        const a = ends[0], b = ends[1];
        if (!a || !b || ends.length !== 2) continue;
        const at = (w: Weights, axis: number): number =>
          w[0] * (p[v[0] * 3 + axis] ?? 0) + w[1] * (p[v[1] * 3 + axis] ?? 0) + w[2] * (p[v[2] * 3 + axis] ?? 0);
        const sx = at(b.weights, 0) - at(a.weights, 0), sz = at(b.weights, 2) - at(a.weights, 2);
        const length = Math.hypot(sx, sz * depthWeight);
        if (!(length > 0) || a.edge === b.edge) continue;
        const forwards = sx * dx + sz * dz >= 0;
        const from = forwards ? a : b, to = forwards ? b : a;
        let list = rows.get(row);
        if (!list) {
          list = [];
          rows.set(row, list);
        }
        list.push({ source: s, corners: v, from: from.weights, to: to.weights, length, enter: from.edge, leave: to.edge });
      }
    }
    // Edge numbers must not collide between sources.
    offset += stride * stride;
  }

  const lines: RowLine[] = [];
  for (const row of [...rows.keys()].sort((a, b) => a - b)) {
    const segments = rows.get(row) ?? [];
    const entering = new Map<number, number>();
    const entered = new Set<number>();
    for (let i = 0; i < segments.length; i++) {
      const segment = segments[i];
      if (segment && !entering.has(segment.enter)) entering.set(segment.enter, i);
    }
    for (const segment of segments) entered.add(segment.leave);
    const used = new Uint8Array(segments.length);
    const walk = (start: number, closed: boolean): void => {
      const chain: Segment[] = [];
      const starts: number[] = [];
      let length = 0;
      let next: number | undefined = start;
      while (next !== undefined && !used[next]) {
        const segment: Segment | undefined = segments[next];
        if (!segment) break;
        used[next] = 1;
        chain.push(segment);
        starts.push(length);
        length += segment.length;
        next = entering.get(segment.leave);
      }
      if (chain.length > 0) lines.push({ row, closed: closed && next === start, length, segments: chain, starts });
    };
    // Lines with a loose end first, from that end; what is left runs in rings.
    for (let i = 0; i < segments.length; i++) {
      const segment = segments[i];
      if (segment && !used[i] && !entered.has(segment.enter)) walk(i, false);
    }
    for (let i = 0; i < segments.length; i++) if (!used[i]) walk(i, true);
  }
  return lines;
}

/** The place `distance` along a line, written into `out`. */
export function rowPlace(line: RowLine, distance: number, out: RowPlace): RowPlace {
  const starts = line.starts;
  const d = Math.min(line.length, Math.max(0, distance));
  let lo = 0;
  let hi = starts.length - 1;
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1;
    if ((starts[mid] ?? 0) <= d) lo = mid;
    else hi = mid - 1;
  }
  const segment = line.segments[lo];
  if (!segment) return out;
  const along = Math.min(1, Math.max(0, (d - (starts[lo] ?? 0)) / segment.length));
  out.source = segment.source;
  for (let k = 0; k < 3; k++) {
    out.corners[k] = segment.corners[k] ?? 0;
    out.weights[k] = (segment.from[k] ?? 0) * (1 - along) + (segment.to[k] ?? 0) * along;
  }
  return out;
}
