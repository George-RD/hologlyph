// The face: what each muscle does, given what is being said and felt.
//
// A sound is not a picture of a mouth. It asks something of the jaw, the lips
// and the corners, each of which gets there in its own time and may still be
// finishing the last sound or be busy smiling. So nothing here blends poses:
// sounds and feelings pull on the same muscles, and the muscles have weight.

import { Poise, Weight, chance } from "./poise";

// In the order of parts/muscles.py.
export const JAW: i32 = 0, SEAL: i32 = 1, PRESS: i32 = 2, TUCK: i32 = 3, FUNNEL: i32 = 4, PUCKER: i32 = 5, SMILE_L: i32 = 6, SMILE_R: i32 = 7,
    STRETCH: i32 = 8, DIMPLE: i32 = 9, FROWN: i32 = 10, UPPER: i32 = 11, LOWER: i32 = 12, SHRUG: i32 = 13, ZIP: i32 = 14, SWAY: i32 = 15,
    BLINK_L: i32 = 16, BLINK_R: i32 = 17, ARC_L: i32 = 18, ARC_R: i32 = 19, SQUINT_L: i32 = 20, SQUINT_R: i32 = 21, WIDE: i32 = 22,
    DOWN: i32 = 23, UP: i32 = 24, CHEEK_L: i32 = 25, CHEEK_R: i32 = 26, FROWN_IN: i32 = 27, BROW_IN: i32 = 28, BROW_L: i32 = 29,
    BROW_R: i32 = 30, SNEER: i32 = 31, TONGUE: i32 = 32;

// What each sound asks for.  jaw   press tuck  funnel pucker smile stretch dimple upper lower shrug
const ASKS: StaticArray<f32> = [
    /* sil */ 0.00, 0.0, 0.0, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00,
    /* aa  */ 0.48, 0.00, 0.00, 0.00, 0.00, 0.05, 0.12, 0.00, 0.45, 0.75, 0.00,
    /* ee  */ 0.20, 0.00, 0.00, 0.00, 0.00, 0.75, 0.30, 0.30, 0.32, 1.45, 0.00,
    /* ih  */ 0.14, 0.00, 0.00, 0.00, 0.00, 0.35, 0.16, 0.15, 0.50, 0.80, 0.00,
    /* oh  */ 0.23, 0.00, 0.00, 0.31, 0.80, 0.00, 0.00, 0.00, 0.00, 0.02, 0.00,
    /* ou  */ 0.05, 0.00, 0.00, 0.18, 1.08, 0.00, 0.00, 0.00, 0.00, 0.06, 0.00,
    /* pp  */ 0.02, 1.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.04,
    /* ff  */ 0.03, 0.00, 1.00, 0.00, 0.00, 0.05, 0.00, 0.00, 0.10, 0.00, 0.22,
    /* th  */ 0.10, 0.00, 0.00, 0.00, 0.00, 0.10, 0.08, 0.00, 0.32, 0.35, 0.00,
    /* dd  */ 0.03, 0.00, 0.00, 0.00, 0.00, 0.18, 0.04, 0.10, 0.52, 0.40, 0.04,
    /* kk  */ 0.18, 0.00, 0.00, 0.00, 0.00, 0.12, 0.06, 0.10, 0.45, 0.85, 0.00,
    /* ch  */ 0.01, 0.00, 0.00, 0.45, 0.35, 0.00, 0.00, 0.00, 0.30, 0.35, 0.03,
    /* ss  */ 0.00, 0.00, 0.00, 0.00, 0.00, 0.40, 0.20, 0.20, 0.38, 0.45, 0.02,
    /* nn  */ 0.07, 0.00, 0.00, 0.00, 0.00, 0.15, 0.02, 0.10, 0.45, 0.60, 0.00,
    /* rr  */ 0.05, 0.00, 0.00, 0.18, 0.56, 0.00, 0.00, 0.00, 0.15, 0.04, 0.00,
];
const PARTS: i32 = 11;
// How long each takes to get there, in seconds. The jaw is bone, the lips are not.
const TAKES: StaticArray<f32> = [0.066, 0.020, 0.024, 0.036, 0.036, 0.040, 0.036, 0.036, 0.024, 0.024, 0.028];

// What each mood is made of.
//                          smile  lop  browIn browOut lift1 frownIn squint wide frown tilt
export const FEELS: i32 = 10;
export const MOODS: StaticArray<string> = ["calm", "warm", "curious", "serious", "surprised", "concerned", "playful"];
export const FEELINGS: StaticArray<f32> = [
    /* calm      */ 0.32, 0.00, 0.08, 0.08, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00,
    /* warm      */ 1.05, 0.06, 0.12, 0.28, 0.00, 0.00, 0.20, 0.00, 0.00, 0.00,
    /* curious   */ 0.30, 0.15, 0.35, 0.30, 0.75, 0.00, 0.00, 0.18, 0.00, 0.07,
    /* serious   */ 0.00, 0.00, 0.00, 0.00, 0.00, 1.00, 0.35, 0.00, 0.35, 0.00,
    /* surprised */ 0.10, 0.00, 0.90, 1.00, 0.00, 0.00, 0.00, 0.90, 0.00, 0.00,
    /* concerned */ 0.00, 0.00, 1.20, 0.00, 0.00, 0.45, 0.10, 0.00, 1.10, 0.05,
    /* playful   */ 0.95, 0.45, 0.05, 0.10, 0.95, 0.30, 0.30, 0.00, 0.00, -0.06,
];

function ramp(a: f32, b: f32, x: f32): f32 {
    let k = Mathf.min(1, Mathf.max(0, (x - a) / (b - a)));
    return k * k * (3 - 2 * k);
}
/** Past what the scan's own face did, but not by much. */
function most(x: f32): f32 { return x <= 0 ? 0 : x < 1 ? x : 1 + 0.45 * (1 - Mathf.exp((1 - x) / 0.45)); }
function unit(x: f32): f32 { return Mathf.min(1, Mathf.max(0, x)); }

export class Face {
    /** The sounds being made now, 0 to 1. Set these. */
    says: Float32Array = new Float32Array(15);
    /** The feeling being shown: see FEELINGS. Moves towards what mood() was given. */
    feels: Float32Array = new Float32Array(FEELS);
    aims: Float32Array = new Float32Array(FEELS);
    /** How the head and eyes are held: read yaw, pitch, roll, eyeX and eyeY. */
    poise: Poise = new Poise();
    parts: StaticArray<Weight> = new StaticArray<Weight>(PARTS);
    moods: StaticArray<Weight> = new StaticArray<Weight>(FEELS);
    tongue: f32 = 0;           // its tip: 0 at rest, 1 behind the upper teeth
    tip: Weight = new Weight();
    open: Weight = new Weight();   // how open and how round the mouth has lately been:
    rounds: Weight = new Weight(); // the cheeks do not jump with every syllable
    stick: f32 = 1;            // how far the corners are still held together
    clock: f32 = 0;
    blinkAt: f32 = 2.4;
    blunk: f32 = -9;           // when the last one ended

    constructor() {
        for (let i = 0; i < PARTS; i++) this.parts[i] = new Weight();
        for (let i = 0; i < FEELS; i++) this.moods[i] = new Weight();
    }

    mood(name: string): void {
        let which = 0;
        for (let i = 0; i < MOODS.length; i++) if (MOODS[i] == name) which = i;
        for (let i = 0; i < FEELS; i++) this.aims[i] = FEELINGS[which * FEELS + i];
    }
    blink(): void { this.blinkAt = this.clock; }

    /** One step, after poise.move(). `shut` closes the eyes from outside; `gaze` is how far up they look, in radians. */
    move(w: Float32Array, dt: f32, shut: f32, gaze: f32): void {
        this.clock += dt;
        let t = this.clock;
        w.fill(0);
        let p = this.parts;
        let poise = this.poise;
        if (poise.blinks && t < this.blinkAt && t > this.blunk + 2) this.blinkAt = t;
        let says = this.says;

        // The mouth. Each part heads for what the sounds together ask of it.
        for (let k = 0; k < PARTS; k++) {
            let to: f32 = 0;
            for (let i = 0; i < 15; i++) to += says[i] * ASKS[i * PARTS + k];
            // However brief, an M, B or P closes: half meant, it is still a closure.
            if (k == 1) to = ramp(0.18, 0.5, to);
            to = Mathf.min(1.3, to);
            // Lips meet fast and part a little slower.
            p[k].to(to, k == 1 && to < p[1].x ? <f32>0.028 : TAKES[k], dt);
        }
        this.tongue = this.tip.to(unit(says[8] * 1.2 + says[9] * 1.6 + says[13] * 1.6), 0.05, dt);
        // Loud speech opens wider.
        let jaw = p[0].x * (0.88 + 0.24 * poise.loud);
        // Closing wins, whatever the jaw is still doing: the lips meet over it.
        // And lips are either together or clearly apart, never a hair's breadth.
        let press = unit(p[1].x * 1.15);
        let tuck = p[2].x * (1 - press);
        let free: f32 = 1 - press;
        let apart = ramp(0.02, 0.08, jaw + (p[8].x + p[9].x) * 0.14) * free;
        this.stick += ((apart > 0.5 ? 0 : 1) - this.stick) * (1 - Mathf.exp(-dt / <f32>(apart > 0.5 ? 0.085 : 0.03)));
        let seal = Mathf.max(1 - apart, tuck * 0.9);
        w[JAW] = jaw;
        w[SEAL] = jaw * seal * 0.9;
        w[ZIP] = jaw * (1 - seal) * this.stick * 0.8;
        w[PRESS] = press;
        w[TUCK] = tuck * 0.55;
        w[FUNNEL] = p[3].x * (1 - press * 0.9);
        w[PUCKER] = p[4].x * (1 - press * 0.75);
        w[STRETCH] = p[6].x * free;
        w[DIMPLE] = p[7].x * (1 - press * 0.8);
        w[UPPER] = p[8].x * apart;
        w[LOWER] = p[9].x * apart * (1 - tuck);
        w[SHRUG] = p[10].x;

        // Feeling. It stays through speech: a smile gives way to a rounded
        // mouth, and only leans back for an open one.
        let f = this.feels;
        // The brows change first and the smile follows.
        for (let i = 0; i < FEELS; i++) f[i] = this.moods[i].to(this.aims[i], i < 2 || i == 8 ? 0.42 : <f32>0.28, dt);
        let round = this.rounds.to(unit((p[3].x + p[4].x) * 0.8), 0.10, dt);
        let wide = this.open.to(ramp(0.05, 0.4, jaw), 0.16, dt);
        let smile = f[0] * (1 - 0.8 * round) * (1 - 0.40 * wide) * (1 - 0.15 * press);
        let lop = f[1];
        w[SMILE_L] = most(smile * (1 + lop) + p[5].x * free * (1 - f[0] * 0.5));
        w[SMILE_R] = most(smile * (1 - lop) + p[5].x * free * (1 - f[0] * 0.5));
        w[FROWN] = f[8] * (1 - 0.6 * wide);
        w[SWAY] = Mathf.sin(t * 0.83) * 0.02 + lop * f[0] * 0.10;
        // A real smile reaches the eyes.
        w[CHEEK_L] = smile * (1 + lop) * 0.42;
        w[CHEEK_R] = smile * (1 - lop) * 0.42;
        w[SQUINT_L] = f[6] + smile * 0.12;
        w[SQUINT_R] = f[6] + smile * 0.12;

        // Brows: the mood, what the voice leans on, and never quite still or even.
        let idle = (Mathf.sin(t * 0.47 + 1) * 0.5 + Mathf.sin(t * 1.13) * 0.5) * 0.03 + 0.03;
        let beat = poise.beat, even = poise.lean * 0.15;
        w[BROW_IN] = most(f[2] + beat * 0.34 + idle);
        w[BROW_L] = most(f[3] + f[4] + beat * (0.42 + even) + idle);
        w[BROW_R] = most(f[3] + beat * (0.42 - even) + idle);
        w[FROWN_IN] = f[5] * (1 - beat * 0.4);
        w[SNEER] = f[5] * 0.08 + p[8].x * apart * 0.10;

        // Lids go with the eyes, down further than up.
        let down = unit(-gaze / 0.45), up = unit(gaze / 0.35);
        if (t > this.blinkAt + 0.26) {
            // Now and then twice.
            this.blinkAt = t + (chance(t) < 0.12 && t > this.blunk + 0.6 ? <f32>0.06 : 2.4 + chance(t + 5) * 3.8);
            this.blunk = t;
        }
        let d = t - this.blinkAt;
        if (d > 0) shut = Mathf.max(shut, d < 0.075 ? ramp(0, 0.075, d) : 1 - ramp(0.10, 0.26, d));
        // At rest they sit a little low: wide open, she stares.
        let low: f32 = 0.12 * (1 - unit(f[7] * 1.2)) * (1 - 0.6 * up);
        let left: f32 = (low + (1 - low) * shut) * (1 - 0.45 * down);
        w[DOWN] = down * 0.8;
        w[UP] = up * (1 - shut);
        w[WIDE] = (f[7] + beat * 0.10) * (1 - shut);
        w[BLINK_L] = left;
        w[BLINK_R] = left;
        w[ARC_L] = 4 * left * (1 - left);
        w[ARC_R] = w[ARC_L];
        w[SQUINT_L] *= 1 - shut;
        w[SQUINT_R] *= 1 - shut;
    }
}
