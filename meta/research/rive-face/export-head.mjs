// Export the written glyph head from the live demo for the Rive film.
// Usage: with the demo served on 127.0.0.1:5173, copy this file into
// tools/smoke (so playwright resolves), then: bun tools/smoke/<copy>.mjs <outDir> [glyphs]
// Writes head.bin (rows, glyphs, shapes), skin.bin (the skin mesh) and atlas.png.
import { writeFileSync } from 'node:fs';
import { chromium } from 'playwright';

const out = process.argv[2];
const COUNT = Number(process.argv[3] ?? 42000);
// What the skin says. Glyphs read it left to right, row after row.
const TEXT = 'I am made of words. Every question asked, every letter sent, every story told at night. '
  + 'I leave on the wind, arrive in a storm, and settle like water. Speak, and I will gather. Look away, and I will follow.';
const SHAPES = [
  'viseme_sil', 'viseme_aa', 'viseme_ee', 'viseme_ih', 'viseme_oh', 'viseme_ou', 'viseme_pp', 'viseme_ff',
  'viseme_th', 'viseme_dd', 'viseme_kk', 'viseme_ch', 'viseme_ss', 'viseme_nn', 'viseme_rr',
  'exp_blink', 'exp_happy', 'exp_brow_up', 'exp_surprised',
];
const b = await chromium.launch({ executablePath: '/opt/pw-browsers/chromium', args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const p = await b.newPage({ viewport: { width: 1280, height: 800 } });
p.on('pageerror', (e) => console.log('PAGEERR', e.message.slice(0, 300)));
await p.goto('http://127.0.0.1:5173/hologlyph/agent.html#home');
await p.waitForFunction(() => window.__agentDemo?.ready, null, { timeout: 90000 });
await p.waitForTimeout(2500);

const data = await p.evaluate(({ SHAPES, COUNT, TEXT }) => {
  const flow = window.__agentDemo.agent.engine.flow;
  const live = flow.body;
  const root = live.root;
  // Everything below runs in one synchronous task, so no frame intervenes.
  for (const part of live.parts) part.mesh.skeleton?.pose();
  const zero = () => { for (const part of live.parts) part.mesh.morphTargetInfluences?.fill(0); };
  zero();
  // A second, denser body on the same rig, measured at the origin.
  const keep = [root.position.clone(), root.quaternion.clone(), root.scale.clone()];
  root.position.set(0, 0, 0); root.quaternion.identity(); root.scale.set(1, 1, 1);
  root.updateMatrixWorld(true);
  let seed = 0x9e3779b9;
  const rng = () => { seed = (seed + 0x6d2b79f5) >>> 0; let t = seed; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  const skinPart = live.parts.find((part) => (part.mesh.morphTargetDictionary?.viseme_aa ?? -1) >= 0);
  const sources = live.parts.map((part) => ({ mesh: part.mesh, eye: part !== skinPart }));
  const body = new live.constructor(root, sources, COUNT, rng);
  body.update();
  const rest = Float32Array.from(body.pins);
  const order = [...body.linePins, ...body.loosePins];
  const n = order.length;
  const line = [...TEXT];
  const letters = [...new Set(line.filter((ch) => ch !== ' '))].slice(0, 64);
  const cellOf = new Map(letters.map((ch, i) => [ch, i]));

  const head = new Float32Array(16 + n * 8 + SHAPES.length * n * 3 + n * 8);
  let o = 16;
  for (const pin of order) {
    head.set([rest[pin * 3], rest[pin * 3 + 1], rest[pin * 3 + 2], body.pinNormals[pin * 4 + 3],
      body.pinNormals[pin * 4], body.pinNormals[pin * 4 + 1], body.pinNormals[pin * 4 + 2], 0], o);
    o += 8;
  }
  const missing = [];
  for (const name of SHAPES) {
    zero();
    let found = false;
    for (const part of live.parts) {
      const index = part.mesh.morphTargetDictionary?.[name];
      if (index !== undefined) { part.mesh.morphTargetInfluences[index] = 1; found = true; }
    }
    if (!found) missing.push(name);
    body.update();
    for (const pin of order) for (let k = 0; k < 3; k++) head[o++] = body.pins[pin * 3 + k] - rest[pin * 3 + k];
  }
  zero();
  const skin = body.linePins.length;
  for (const l of body.lines) {
    for (let j = 0; j < l.count; j++) {
      const ch = line[(l.first + j) % (line.length + 1)];
      head.set([l.first, l.count, j, l.rate, l.spacing, l.closed ? 1 : 0, ch === undefined || ch === ' ' ? -1 : cellOf.get(ch), -1], o);
      o += 8;
    }
  }
  for (let e = 0; e < body.loosePins.length; e++) { head.set([0, 1, 0, 0, 1, 0, (e * 7) % letters.length, skin + e], o); o += 8; }

  // The eyeballs, as spheres: centre and radius from their own vertices.
  const Vec = root.position.constructor;
  const eyes = [];
  for (const part of live.parts) {
    if (part === skinPart) continue;
    const pos = part.mesh.geometry.attributes.position;
    const sides = [[], []];
    for (let i = 0; i < pos.count; i++) { const q = new Vec().fromBufferAttribute(pos, i).applyMatrix4(part.mesh.matrixWorld); sides[q.x < 0 ? 0 : 1].push(q); }
    for (const side of sides) {
      if (!side.length) continue;
      const lo = new Vec(Infinity, Infinity, Infinity), hi = new Vec(-Infinity, -Infinity, -Infinity);
      for (const q of side) { lo.min(q); hi.max(q); }
      const r = (hi.x - lo.x) / 2;
      eyes.push((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, hi.z - r, r);
    }
  }
  head.set([n, skin, SHAPES.length, body.pitch], 0);
  head.set(eyes.slice(0, 8), 4);

  // The skin mesh: position and normal, and both kinds of delta per shape.
  const mesh = skinPart.mesh, g = mesh.geometry;
  const pos = g.attributes.position, nor = g.attributes.normal, v = pos.count;
  const skinData = new Float32Array(4 + v * 6 + SHAPES.length * v * 6 + g.index.count);
  skinData.set([v, g.index.count, SHAPES.length, 0], 0);
  let q = 4;
  const m3 = mesh.matrixWorld.clone().setPosition(0, 0, 0);
  const t = new Vec();
  for (let i = 0; i < v; i++) {
    t.fromBufferAttribute(pos, i).applyMatrix4(mesh.matrixWorld); skinData.set([t.x, t.y, t.z], q);
    t.fromBufferAttribute(nor, i).applyMatrix4(m3).normalize(); skinData.set([t.x, t.y, t.z], q + 3);
    q += 6;
  }
  const scale = mesh.matrixWorld.getMaxScaleOnAxis();
  for (const name of SHAPES) {
    const index = mesh.morphTargetDictionary[name];
    const mp = g.morphAttributes.position[index], mn = g.morphAttributes.normal?.[index];
    for (let i = 0; i < v; i++) {
      t.fromBufferAttribute(mp, i).applyMatrix4(m3); skinData.set([t.x, t.y, t.z], q);
      if (mn) { t.fromBufferAttribute(mn, i).applyMatrix4(m3).divideScalar(scale); skinData.set([t.x, t.y, t.z], q + 3); }
      q += 6;
    }
  }
  skinData.set(g.index.array, q);
  root.position.copy(keep[0]); root.quaternion.copy(keep[1]); root.scale.copy(keep[2]);

  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 768;
  const ctx = canvas.getContext('2d');
  ctx.fillStyle = '#fff'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  ctx.font = '600 76px ui-monospace, "SF Mono", Menlo, Consolas, monospace';
  letters.forEach((ch, i) => { ctx.fillText(ch, ((i % 8) + 0.5) * 96, (Math.floor(i / 8) + 0.5) * 96 + 3); });

  const b64 = (f) => { const u = new Uint8Array(f.buffer); let s = ''; for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode(...u.subarray(i, i + 32768)); return btoa(s); };
  return { head: b64(head), skin: b64(skinData), atlas: canvas.toDataURL('image/png').split(',')[1], info: { n, skin, lines: body.lines.length, pitch: body.pitch, eyes, vertices: v, triangles: g.index.count / 3, morphNormals: !!g.morphAttributes.normal, relative: g.morphTargetsRelative, missing } };
}, { SHAPES, COUNT, TEXT });
for (const [name, key] of [['head.bin', 'head'], ['skin.bin', 'skin'], ['atlas.png', 'atlas']]) writeFileSync(`${out}/${name}`, Buffer.from(data[key], 'base64'));
console.log(JSON.stringify(data.info));
await b.close();
