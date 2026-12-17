// Export the written glyph head from the live demo for the Rive spike.
// Usage: with the demo served on 127.0.0.1:5173, copy this file into
// tools/smoke (so playwright resolves), then: bun tools/smoke/<copy>.mjs <outDir>
// Writes head.bin (the anchors, rows, glyphs and morph shapes) and atlas.png.
import { chromium } from 'playwright';
import { writeFileSync } from 'node:fs';

const out = process.argv[2];
const SHAPES = [
  'viseme_sil', 'viseme_aa', 'viseme_ee', 'viseme_ih', 'viseme_oh', 'viseme_ou', 'viseme_pp', 'viseme_ff',
  'viseme_th', 'viseme_dd', 'viseme_kk', 'viseme_ch', 'viseme_ss', 'viseme_nn', 'viseme_rr', 'exp_blink', 'exp_happy',
];
const b = await chromium.launch({ executablePath: '/opt/pw-browsers/chromium', args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const p = await b.newPage({ viewport: { width: 1280, height: 800 } });
p.on('pageerror', (e) => console.log('PAGEERR', e.message.slice(0, 300)));
await p.goto('http://127.0.0.1:5173/hologlyph/agent.html#home');
await p.waitForFunction(() => window.__agentDemo?.ready, null, { timeout: 90000 });
await p.waitForTimeout(2500);

const data = await p.evaluate((SHAPES) => {
  const engine = window.__agentDemo.agent.engine;
  const flow = engine.flow;
  const body = flow.body;
  // One synchronous task: no frame runs between the captures, so whatever
  // pose the bones are in is the same for every one of them.
  const saved = body.parts.map((part) => part.mesh.morphTargetInfluences?.slice() ?? null);
  const zero = () => { for (const part of body.parts) part.mesh.morphTargetInfluences?.fill(0); };
  const capture = () => { body.update(); return Float32Array.from(body.pins); };
  // The skeleton at its bind pose, so anchors and the occluder mesh agree.
  for (const part of body.parts) part.mesh.skeleton?.pose();
  body.root.updateMatrixWorld(true);
  zero();
  const rest = capture();
  const restNormals = Float32Array.from(body.pinNormals);
  const shapes = [];
  for (const name of SHAPES) {
    zero();
    let found = false;
    for (const part of body.parts) {
      const index = part.mesh.morphTargetDictionary?.[name];
      if (index !== undefined && part.mesh.morphTargetInfluences) { part.mesh.morphTargetInfluences[index] = 1; found = true; }
    }
    const moved = capture();
    for (let i = 0; i < moved.length; i++) moved[i] -= rest[i];
    shapes.push({ name, found, delta: Array.from(moved) });
  }
  // The occluder: the skin mesh itself, in root space, with the same shapes.
  const skinPart = body.parts.find((part) => (part.mesh.morphTargetDictionary?.viseme_aa ?? -1) >= 0);
  const mesh = skinPart.mesh;
  const geometry = mesh.geometry;
  const toRoot = body.root.matrixWorld.clone().invert().multiply(mesh.matrixWorld);
  const pos = geometry.attributes.position;
  const vec = new (mesh.position.constructor)();
  const meshRest = new Float32Array(pos.count * 3);
  for (let i = 0; i < pos.count; i++) {
    vec.fromBufferAttribute(pos, i).applyMatrix4(toRoot);
    meshRest[i * 3] = vec.x; meshRest[i * 3 + 1] = vec.y; meshRest[i * 3 + 2] = vec.z;
  }
  const meshShapes = SHAPES.map((name) => {
    const index = mesh.morphTargetDictionary[name];
    const morph = geometry.morphAttributes.position[index];
    const delta = new Float32Array(pos.count * 3);
    for (let i = 0; i < pos.count; i++) {
      vec.fromBufferAttribute(morph, i);
      if (!geometry.morphTargetsRelative) vec.sub(new (mesh.position.constructor)().fromBufferAttribute(pos, i));
      // Root-space direction with the mesh's scale kept: transform two points.
      const a = new (mesh.position.constructor)().fromBufferAttribute(pos, i);
      const b = a.clone().add(vec);
      a.applyMatrix4(toRoot); b.applyMatrix4(toRoot);
      delta[i * 3] = b.x - a.x; delta[i * 3 + 1] = b.y - a.y; delta[i * 3 + 2] = b.z - a.z;
    }
    return Array.from(delta);
  });
  const meshIndex = Array.from(geometry.index.array);
  body.parts.forEach((part, i) => { if (saved[i]) saved[i].forEach((v, k) => { part.mesh.morphTargetInfluences[k] = v; }); });
  body.update();

  // Anchors in line order, then the eyes: a line's anchors are contiguous.
  const order = [...body.linePins, ...body.loosePins];
  const pick = (src, stride) => {
    const outArr = new Float32Array(order.length * stride);
    order.forEach((pin, i) => { for (let k = 0; k < stride; k++) outArr[i * stride + k] = src[pin * stride + k]; });
    return outArr;
  };
  const text = (flow.text || '').replace(/\s+/g, ' ').trim();
  const line = [...text];
  const letters = [...new Set(line.filter((ch) => ch !== ' '))].slice(0, 64);
  const cellOf = new Map(letters.map((ch, i) => [ch, i]));
  const skin = body.linePins.length;
  const glyphs = [];
  for (const l of body.lines) {
    for (let j = 0; j < l.count; j++) {
      const at = l.first + j; // the sequence number of this glyph
      const ch = line[at % (line.length + 1)];
      const cell = ch === undefined || ch === ' ' ? -1 : cellOf.get(ch) ?? at % letters.length;
      glyphs.push([l.first, l.count, j, l.rate, l.spacing, l.closed ? 1 : 0, cell, -1]);
    }
  }
  for (let e = 0; e < body.loosePins.length; e++) glyphs.push([0, 1, 0, 0, 1, 0, (e * 7) % letters.length, skin + e]);

  // The atlas: 8 x 8 cells of 64 px, top row first.
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 512;
  const ctx = canvas.getContext('2d');
  ctx.fillStyle = '#fff';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.font = '600 50px ui-monospace, "SF Mono", Menlo, Consolas, monospace';
  letters.forEach((ch, i) => ctx.fillText(ch, ((i % 8) + 0.5) * 64, (Math.floor(i / 8) + 0.5) * 64 + 2));

  return {
    text, pitch: body.pitch, skin, eyes: body.loosePins.length, lines: body.lines.length,
    rest: Array.from(pick(rest, 3)), normals: Array.from(pick(restNormals, 4)),
    shapes: shapes.map((s) => ({ name: s.name, found: s.found, delta: Array.from(pick(Float32Array.from(s.delta), 3)) })),
    glyphs, atlas: canvas.toDataURL('image/png'),
    mesh: { rest: Array.from(meshRest), shapes: meshShapes, index: meshIndex },
  };
}, SHAPES);

const anchors = data.rest.length / 3;
console.log(JSON.stringify({ anchors, skin: data.skin, eyes: data.eyes, lines: data.lines, glyphs: data.glyphs.length, pitch: data.pitch, text: data.text, missing: data.shapes.filter((s) => !s.found).map((s) => s.name) }));

// head.bin, little-endian f32 throughout:
//   header (8): anchors, skin anchors, eye anchors, glyphs, shapes, pitch, 0, 0
//   per anchor (8): rest x y z, tone, normal x y z (length is the relief shade), 0
//   per shape, per anchor (4): delta x y z, 0
//   per glyph (8): line first, line count, place in line, rate, spacing, closed, atlas cell, eye anchor or -1
const shapeCount = data.shapes.length;
const floats = 8 + anchors * 8 + shapeCount * anchors * 4 + data.glyphs.length * 8;
const buf = new Float32Array(floats);
let o = 0;
buf.set([anchors, data.skin, data.eyes, data.glyphs.length, shapeCount, data.pitch, 0, 0], o); o += 8;
for (let i = 0; i < anchors; i++) {
  buf.set([data.rest[i * 3], data.rest[i * 3 + 1], data.rest[i * 3 + 2], data.normals[i * 4 + 3],
    data.normals[i * 4], data.normals[i * 4 + 1], data.normals[i * 4 + 2], 0], o);
  o += 8;
}
for (const s of data.shapes) {
  for (let i = 0; i < anchors; i++) { buf.set([s.delta[i * 3], s.delta[i * 3 + 1], s.delta[i * 3 + 2], 0], o); o += 4; }
}
for (const g of data.glyphs) { buf.set(g, o); o += 8; }
writeFileSync(`${out}/head.bin`, Buffer.from(buf.buffer));
// occluder.bin, little-endian f32: header (4): vertices, indices, shapes, 0;
// rest xyz per vertex; per shape, xyz per vertex; indices as floats.
{
  const v = data.mesh.rest.length / 3;
  const n = data.mesh.index.length;
  const occ = new Float32Array(4 + v * 3 + shapeCount * v * 3 + n);
  let q = 0;
  occ.set([v, n, shapeCount, 0], q); q += 4;
  occ.set(data.mesh.rest, q); q += v * 3;
  for (const s of data.mesh.shapes) { occ.set(s, q); q += v * 3; }
  occ.set(data.mesh.index, q);
  writeFileSync(`${out}/occluder.bin`, Buffer.from(occ.buffer));
  console.log('occluder vertices', v, 'triangles', n / 3);
}
writeFileSync(`${out}/atlas.png`, Buffer.from(data.atlas.split(',')[1], 'base64'));
console.log('bytes', buf.byteLength, 'shapes', data.shapes.map((s) => s.name).join(' '));
await b.close();
