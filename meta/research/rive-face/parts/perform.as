// The performance without the picture, for parts/perform.mjs to run and measure.
import { Face, FEELINGS } from "./face";
import { Weight } from "./poise";
let face = new Face(), w = new Float32Array(32), turn = new Weight();
const out = new Float32Array(39);
export function mood(which: i32): void { for (let i = 0; i < 10; i++) face.aims[i] = FEELINGS[which * 10 + i]; }
export function say(i: i32, x: f32): void { face.says[i] = x; }
export function step(dt: f32, voice: f32, look: f32): void {
    let p = face.poise;
    p.move(dt, voice);
    let yaw = p.yaw + turn.to(look, 0.36, dt) * 0.42;
    face.move(w, dt, 0, p.pitch * 0.9 + p.eyeY);
    for (let i = 0; i < 32; i++) out[i] = w[i];
    out[32] = yaw; out[33] = p.pitch; out[34] = p.roll + face.feels[9];
    out[35] = p.glow * 0.45 + p.loud * 0.12; out[36] = p.eyeX; out[37] = p.eyeY; out[38] = p.speaking ? 1 : 0;
}
export function get(i: i32): f32 { return out[i]; }
