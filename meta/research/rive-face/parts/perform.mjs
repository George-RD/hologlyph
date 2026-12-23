// Run the real face and poise code over a speech track, outside Rive.
// Usage: node perform.mjs <perform.wasm> <speech.bin> <scene.json> <out.bin> [fps]
// out.bin: f32, 39 a frame: 32 muscles, yaw, pitch, roll, light, eye x, eye y, speaking.
import fs from 'node:fs';
const [wasm, track, scene, to, rate = '60'] = process.argv.slice(2), fps = +rate;
const { instance } = await WebAssembly.instantiate(fs.readFileSync(wasm), { env: { abort() { throw new Error('aborted'); } } });
const { say, step, get, mood } = instance.exports;
const b = fs.readFileSync(track), said = new Float32Array(b.buffer.slice(b.byteOffset, b.byteOffset + b.length));
const plan = JSON.parse(fs.readFileSync(scene, 'utf8')), MOODS = ['calm', 'warm', 'curious', 'serious', 'surprised', 'concerned', 'playful'];
const n = Math.floor(plan.at(-1)[0] * fps), rows = new Float32Array(n * 39); let at = 0, look = 0;
for (let f = 0; f < n; f++) {
  while (at < plan.length && plan[at][0] <= f / fps) { const x = plan[at++][1]; if (x.mood) mood(MOODS.indexOf(x.mood)); if ('lookX' in x) look = x.lookX; }
  const i = Math.min(said.length / 16 - 1, Math.floor(f / fps * 60)) * 16;
  for (let k = 0; k < 15; k++) say(k, said[i + k]);
  step(1 / fps, said[i + 15], look);
  for (let k = 0; k < 39; k++) rows[f * 39 + k] = get(k);
}
fs.writeFileSync(to, Buffer.from(rows.buffer));
