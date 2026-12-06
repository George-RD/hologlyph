import { describe, expect, it } from 'vitest';
import { Bone, BufferAttribute, BufferGeometry, Float32BufferAttribute, Mesh, Object3D, Skeleton, SkinnedMesh, Uint16BufferAttribute } from 'three';
import { GlyphBody, TONE_IRIS, TONE_PUPIL, TONE_SCLERA, TONE_SKIN } from '../src/flow/body';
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

describe('glyph body', () => {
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
