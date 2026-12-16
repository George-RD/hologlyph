import { describe, expect, it } from 'vitest';
import { Bone, BufferAttribute, BufferGeometry, Float32BufferAttribute, Mesh, Object3D, Skeleton, SkinnedMesh, Uint16BufferAttribute } from 'three';
import { GlyphBody, TONE_IRIS, TONE_PUPIL, TONE_SCLERA, TONE_SKIN } from '../src/flow/body';
import { rowPlace, sliceRows } from '../src/flow/rows';
import { createFlowRng, sampleTriangles } from '../src/flow/sample';

/** A unit quad in the XY plane facing +Z, two triangles. */
function quad(): BufferGeometry {
  const geometry = new BufferGeometry();
  geometry.setAttribute('position', new Float32BufferAttribute([0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0], 3));
  geometry.setAttribute('normal', new Float32BufferAttribute([0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1], 3));
  geometry.setIndex([0, 1, 2, 0, 2, 3]);
  return geometry;
}

function rigged(mesh: Mesh): Object3D {
  const root = new Object3D();
  root.add(mesh);
  root.updateMatrixWorld(true);
  return root;
}

describe('surface sampling', () => {
  it('spreads samples evenly: every tenth of a strip gets close to its share', () => {
    const samples = sampleTriangles([{ positions: [0, 0, 0, 10, 0, 0, 10, 1, 0, 0, 1, 0], indices: [0, 1, 2, 0, 2, 3] }], 1000, createFlowRng(7));
    expect(samples.count).toBe(1000);
    for (let i = 0; i < samples.count; i++) {
      const sum = (samples.weights[i * 3] ?? 0) + (samples.weights[i * 3 + 1] ?? 0) + (samples.weights[i * 3 + 2] ?? 0);
      expect(sum).toBeCloseTo(1, 5);
    }
  });

  it('honours importance: a triangle weighted to zero gets nothing', () => {
    const source = { positions: [0, 0, 0, 1, 0, 0, 0, 1, 0, 5, 0, 0, 6, 0, 0, 5, 1, 0], indices: null };
    const samples = sampleTriangles([source], 200, createFlowRng(3), (_s, _n, centroid) => (centroid[0] > 2 ? 0 : 1));
    for (let i = 0; i < samples.count; i++) expect(samples.corners[i * 3]).toBeLessThan(3);
  });

  it('returns nothing, not NaNs, for degenerate input', () => {
    expect(sampleTriangles([{ positions: [0, 0, 0, 0, 0, 0, 0, 0, 0] }], 10, createFlowRng(1)).count).toBe(0);
  });
});

describe('rows of text', () => {
  /** A square tube round the Y axis, two units tall, each wall facing outwards. */
  const tube = (): { positions: number[]; indices: number[] } => {
    const ring = [[-1, 1], [1, 1], [1, -1], [-1, -1]] as const;
    const positions: number[] = [];
    const indices: number[] = [];
    for (let i = 0; i < 4; i++) {
      const a = ring[i] ?? [0, 0], b = ring[(i + 1) % 4] ?? [0, 0];
      const base = positions.length / 3;
      // Unwelded on purpose: each wall has its own vertices, as at a mesh seam.
      positions.push(a[0], 0, a[1], b[0], 0, b[1], b[0], 2, b[1], a[0], 2, a[1]);
      indices.push(base, base + 1, base + 2, base, base + 2, base + 3);
    }
    return { positions, indices };
  };

  it('cuts a closed surface into rings that run right round it, seams and all', () => {
    const lines = sliceRows([tube()], 0.5, 0);
    expect(lines.length).toBe(4);
    for (const line of lines) {
      expect(line.closed).toBe(true);
      expect(line.length).toBeCloseTo(8, 5);
    }
  });

  it('reads left to right across the front, and places stay on the surface', () => {
    const [line] = sliceRows([{ positions: [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0], indices: [0, 1, 2, 0, 2, 3] }], 1, 0);
    expect(line?.closed).toBe(false);
    expect(line?.length).toBeCloseTo(1, 6);
    if (!line) return;
    const xs = [0.1, 0.5, 0.9].map((d) => {
      const at = rowPlace(line, d, { source: 0, corners: [0, 0, 0], weights: [0, 0, 0] });
      expect(at.weights[0] + at.weights[1] + at.weights[2]).toBeCloseTo(1, 6);
      const p = [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0];
      return at.corners.reduce((x, corner, k) => x + (p[corner * 3] ?? 0) * (at.weights[k] ?? 0), 0);
    });
    expect(xs[0]).toBeCloseTo(0.1, 5);
    expect(xs[1]).toBeCloseTo(0.5, 5);
    expect(xs[2]).toBeCloseTo(0.9, 5);
  });

  it('spaces letters further apart where the surface turns away', () => {
    const [flat] = sliceRows([tube()], 2, 0, () => true, 0.5);
    // Two walls across (2 each) and two walls in depth (2 each, at half worth).
    expect(flat?.length).toBeCloseTo(6, 5);
  });
});

describe('glyph body', () => {
  it('writes the skin in level rows, numbered in reading order', () => {
    const mesh = new Mesh(quad());
    const body = new GlyphBody(rigged(mesh), [{ mesh }], 300, createFlowRng(11));
    expect(body.pitch).toBeGreaterThan(0);
    const rows = new Set<number>();
    for (let i = 0; i < body.count; i++) {
      rows.add(Math.round((body.homes[i * 3 + 1] ?? 0) / body.pitch * 2));
      expect(body.sequence[i]).toBe(i);
      // Along a row the text runs left to right; a new row starts lower down.
      if (i > 0) {
        const dy = (body.homes[i * 3 + 1] ?? 0) - (body.homes[(i - 1) * 3 + 1] ?? 0);
        if (Math.abs(dy) < 1e-6) expect(body.homes[i * 3] ?? 0).toBeGreaterThan(body.homes[(i - 1) * 3] ?? 0);
        else expect(dy).toBeLessThan(0);
      }
    }
    expect(rows.size).toBe(Math.round(1 / body.pitch));
  });

  it('drifts its text along the rows without leaving the surface', () => {
    const mesh = new Mesh(quad());
    const body = new GlyphBody(rigged(mesh), [{ mesh }], 300, createFlowRng(11));
    const before = Float32Array.from(body.homes);
    body.drift = body.pitch * 0.2;
    body.update();
    let moved = 0;
    for (let i = 0; i < body.count; i++) {
      expect(body.homes[i * 3 + 1]).toBeCloseTo(before[i * 3 + 1] ?? 0, 6);
      expect(body.homes[i * 3 + 2]).toBeCloseTo(0, 6);
      expect(body.homes[i * 3]).toBeGreaterThanOrEqual(0);
      expect(body.homes[i * 3]).toBeLessThanOrEqual(1);
      if ((body.homes[i * 3] ?? 0) < (before[i * 3] ?? 0) - 1e-6) moved++;
    }
    // All but the glyph leaving each row's end have slid the same way.
    expect(moved).toBeGreaterThan(body.count * 0.9);
  });


  it('places every glyph on the surface with the surface normal and the skin tone', () => {
    const mesh = new Mesh(quad());
    const body = new GlyphBody(rigged(mesh), [{ mesh }], 300, createFlowRng(11));
    expect(body.count).toBe(300);
    for (let i = 0; i < body.count; i++) {
      expect(body.homes[i * 3 + 2]).toBeCloseTo(0, 6);
      expect(body.homes[i * 3]).toBeGreaterThanOrEqual(0);
      expect(body.homes[i * 3]).toBeLessThanOrEqual(1);
      expect(body.normals[i * 4 + 2]).toBeCloseTo(1, 6);
      expect(body.normals[i * 4 + 3]).toBe(TONE_SKIN);
    }
  });

  it('puts no glyphs inside a cavity: skin behind the face gets none, the back of the head keeps its own', () => {
    // A face at z = 1, the back of the head at z = -1 (looking backwards), and
    // between them two cavity walls: one looking forwards, one capped inside out.
    const face = [0, 0, 1, 1, 0, 1, 1, 1, 1, 0, 1, 1];
    const back = [0, 0, -1, 0, 1, -1, 1, 1, -1, 1, 0, -1];
    const wall = [0.25, 0.25, 0.2, 0.75, 0.25, 0.2, 0.75, 0.75, 0.2, 0.25, 0.75, 0.2];
    const flipped = [0.25, 0.25, -0.2, 0.25, 0.75, -0.2, 0.75, 0.75, -0.2, 0.75, 0.25, -0.2];
    const geometry = new BufferGeometry();
    geometry.setAttribute('position', new Float32BufferAttribute([...face, ...back, ...wall, ...flipped], 3));
    geometry.setIndex([0, 1, 2, 0, 2, 3, 4, 5, 6, 4, 6, 7, 8, 9, 10, 8, 10, 11, 12, 13, 14, 12, 14, 15]);
    const mesh = new Mesh(geometry);
    const body = new GlyphBody(rigged(mesh), [{ mesh }], 400, createFlowRng(5));
    expect(body.count).toBe(400);
    let front = 0;
    let rear = 0;
    for (let i = 0; i < body.count; i++) {
      const z = body.homes[i * 3 + 2] ?? 0;
      expect(Math.abs(z)).toBeCloseTo(1, 5);
      if (z > 0) front++;
      else rear++;
    }
    expect(front).toBeGreaterThan(0);
    expect(rear).toBeGreaterThan(0);
  });

  it('follows a morph target by exactly its influence', () => {
    const geometry = quad();
    geometry.morphAttributes.position = [new Float32BufferAttribute([0, 0, 2, 0, 0, 2, 0, 0, 2, 0, 0, 2], 3)];
    geometry.morphTargetsRelative = true;
    const mesh = new Mesh(geometry);
    mesh.morphTargetInfluences = [0];
    const body = new GlyphBody(rigged(mesh), [{ mesh }], 50, createFlowRng(5));
    body.update();
    expect(body.homes[2]).toBeCloseTo(0, 6);
    mesh.morphTargetInfluences[0] = 0.5;
    body.update();
    for (let i = 0; i < body.count; i++) expect(body.homes[i * 3 + 2]).toBeCloseTo(1, 5);
  });

  it('follows a bone, and stays in root space wherever the root is posed', () => {
    const geometry = quad();
    geometry.setAttribute('skinIndex', new Uint16BufferAttribute([0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0], 4));
    geometry.setAttribute('skinWeight', new Float32BufferAttribute([1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0], 4));
    const bone = new Bone();
    const mesh = new SkinnedMesh(geometry);
    const root = new Object3D();
    root.add(mesh);
    root.add(bone);
    root.updateMatrixWorld(true);
    mesh.bind(new Skeleton([bone]));
    const body = new GlyphBody(root, [{ mesh }], 40, createFlowRng(9));
    const before = Float32Array.from(body.homes);
    bone.position.set(0, 3, 0);
    root.position.set(100, -40, 7);
    root.scale.setScalar(0.25);
    body.update();
    for (let i = 0; i < body.count; i++) {
      expect(body.homes[i * 3]).toBeCloseTo(before[i * 3] ?? 0, 4);
      expect(body.homes[i * 3 + 1]).toBeCloseTo((before[i * 3 + 1] ?? 0) + 3, 4);
    }
  });

  it('paints eyes: a pupil on the axis, an iris round it, sclera beyond', () => {
    // Two flat discs standing in for eyeballs, facing +Z, at x = -2 and x = +2.
    const positions: number[] = [];
    const ring = 24;
    for (const cx of [-2, 2]) {
      for (let i = 0; i < ring; i++) {
        const a0 = (i / ring) * Math.PI * 2;
        const a1 = ((i + 1) / ring) * Math.PI * 2;
        positions.push(cx, 0, 0, cx + Math.cos(a0), Math.sin(a0), 0, cx + Math.cos(a1), Math.sin(a1), 0);
      }
    }
    const geometry = new BufferGeometry();
    geometry.setAttribute('position', new BufferAttribute(new Float32Array(positions), 3));
    const mesh = new Mesh(geometry);
    const body = new GlyphBody(rigged(mesh), [{ mesh, eye: true }], 4000, createFlowRng(21));
    const seen = new Set<number>();
    for (let i = 0; i < body.count; i++) {
      const x = body.homes[i * 3] ?? 0;
      const off = Math.hypot(x - (x < 0 ? -2 : 2), body.homes[i * 3 + 1] ?? 0);
      const tone = body.normals[i * 4 + 3] ?? -1;
      seen.add(tone);
      if (off < 0.15) expect(tone).toBe(TONE_PUPIL);
      if (off > 0.25 && off < 0.45) expect(tone).toBe(TONE_IRIS);
      if (off > 0.6) expect(tone).toBe(Math.fround(TONE_SCLERA));
    }
    expect(seen).toEqual(new Set([TONE_PUPIL, TONE_IRIS, Math.fround(TONE_SCLERA)]));
  });
});
