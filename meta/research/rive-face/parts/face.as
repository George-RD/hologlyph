// The face: what each muscle does, given what is being said and felt.
//
// A sound is not a picture of a mouth. It asks something of the jaw, the lips
// and the corners, each of which gets there in its own time and may still be
// finishing the last sound or be busy smiling. So nothing here blends poses:
// sounds and feelings pull on the same muscles, and the muscles have weight.

// In the order of parts/muscles.py.
export const JAW: i32 = 0, SEAL: i32 = 1, PRESS: i32 = 2, TUCK: i32 = 3, FUNNEL: i32 = 4, PUCKER: i32 = 5, SMILE_L: i32 = 6, SMILE_R: i32 = 7,
    STRETCH: i32 = 8, DIMPLE: i32 = 9, FROWN: i32 = 10, UPPER: i32 = 11, LOWER: i32 = 12, SHRUG: i32 = 13, ZIP: i32 = 14, SWAY: i32 = 15,
    BLINK_L: i32 = 16, BLINK_R: i32 = 17, ARC_L: i32 = 18, ARC_R: i32 = 19, SQUINT_L: i32 = 20, SQUINT_R: i32 = 21, WIDE: i32 = 22,
    DOWN: i32 = 23, UP: i32 = 24, CHEEK_L: i32 = 25, CHEEK_R: i32 = 26, FROWN_IN: i32 = 27, BROW_IN: i32 = 28, BROW_L: i32 = 29,
    BROW_R: i32 = 30, SNEER: i32 = 31;

// What each sound asks for.  jaw   press tuck  funnel pucker smile stretch dimple upper lower shrug
const ASKS: StaticArray<f32> = [
    /* sil */ 0.00, 0.0, 0.0, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00,
    /* aa  */ 0.54, 0.00, 0.00, 0.00, 0.00, 0.00, 0.12, 0.00, 0.12, 0.20, 0.00,
    /* ee  */ 0.11, 0.00, 0.00, 0.00, 0.00, 0.60, 0.14, 0.30, 0.20, 0.24, 0.00,
    /* ih  */ 0.22, 0.00, 0.00, 0.00, 0.00, 0.25, 0.10, 0.15, 0.12, 0.18, 0.00,
    /* oh  */ 0.32, 0.00, 0.00, 0.70, 0.55, 0.00, 0.00, 0.00, 0.00, 0.05, 0.00,
    /* ou  */ 0.11, 0.00, 0.00, 0.30, 1.20, 0.00, 0.00, 0.00, 0.00, 0.05, 0.00,
    /* pp  */ 0.04, 1.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.06,
    /* ff  */ 0.08, 0.00, 1.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.06, 0.00, 0.00,
    /* th  */ 0.19, 0.00, 0.00, 0.00, 0.00, 0.00, 0.08, 0.00, 0.10, 0.18, 0.00,
    /* dd  */ 0.15, 0.00, 0.00, 0.00, 0.00, 0.10, 0.00, 0.14, 0.08, 0.16, 0.00,
    /* kk  */ 0.24, 0.00, 0.00, 0.00, 0.00, 0.05, 0.05, 0.10, 0.08, 0.12, 0.00,
    /* ch  */ 0.05, 0.00, 0.00, 0.48, 0.40, 0.00, 0.00, 0.00, 0.04, 0.05, 0.00,
    /* ss  */ 0.05, 0.00, 0.00, 0.00, 0.00, 0.34, 0.10, 0.24, 0.14, 0.24, 0.00,
    /* nn  */ 0.14, 0.00, 0.00, 0.00, 0.00, 0.08, 0.00, 0.12, 0.07, 0.14, 0.00,
    /* rr  */ 0.12, 0.00, 0.00, 0.34, 0.50, 0.00, 0.00, 0.00, 0.04, 0.06, 0.00,
];
const PARTS: i32 = 11;
// How long each takes to get there, in seconds. The jaw is bone, the lips are not.
const TAKES: StaticArray<f32> = [0.040, 0.016, 0.022, 0.042, 0.042, 0.050, 0.045, 0.045, 0.026, 0.026, 0.040];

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

function chance(n: f32): f32 {
    let x = Mathf.sin(n * 12.9898) * 43758.547;
    return x - Mathf.floor(x);
}
function ramp(a: f32, b: f32, x: f32): f32 {
    let k = Mathf.min(1, Mathf.max(0, (x - a) / (b - a)));
    return k * k * (3 - 2 * k);
}
/** Past what the scan's own face did, but not by much. */
function most(x: f32): f32 { return Mathf.min(1.45, Mathf.max(0, x)); }
function unit(x: f32): f32 { return Mathf.min(1, Mathf.max(0, x)); }

export class Face {
    /** The sounds being made now, 0 to 1. Set these. */
    says: Float32Array = new Float32Array(15);
    /** The feeling being shown: see FEELINGS. Moves towards what mood() was given. */
    feels: Float32Array = new Float32Array(FEELS);
    aims: Float32Array = new Float32Array(FEELS);
    parts: Float32Array = new Float32Array(PARTS);
    jawBy: f32 = 0;            // the jaw's first stage: it has to get moving
    stick: f32 = 1;            // how far the corners are still held together
    voice: f32 = 0;            // loudness, quick
    slow: f32 = 0;             // loudness, slow
    beat: f32 = 0;             // the push of a stressed syllable
    beats: f32 = 0;            // how many there have been
    beaten: f32 = 0;           // since the last one
    clock: f32 = 0;
    blinkAt: f32 = 2.4;
    dartAt: f32 = 0;
    dartX: f32 = 0;            // where the eyes have wandered to
    dartY: f32 = 0;
    toX: f32 = 0;
    toY: f32 = 0;

    mood(name: string): void {
        let which = 0;
        for (let i = 0; i < MOODS.length; i++) if (MOODS[i] == name) which = i;
        for (let i = 0; i < FEELS; i++) this.aims[i] = FEELINGS[which * FEELS + i];
    }
    blink(): void { this.blinkAt = this.clock; }

    /** One step. `shut` closes the eyes from outside; `gaze` is how far up they look, in radians. */
    move(w: Float32Array, dt: f32, voice: f32, shut: f32, gaze: f32): void {
        this.clock += dt;
        let t = this.clock;
        w.fill(0);
        let p = this.parts;
        let says = this.says;

        // The mouth. Each part heads for what the sounds together ask of it.
        for (let k = 0; k < PARTS; k++) {
            let to: f32 = 0;
            for (let i = 0; i < 15; i++) to += says[i] * ASKS[i * PARTS + k];
            to = Mathf.min(1.3, to);
            let by = 1 - Mathf.exp(-dt / TAKES[k]);
            // Lips meet fast and part a little slower.
            if (k == 1 && to < p[1]) by = 1 - Mathf.exp(-dt / 0.034);
            if (k == 0) {
                this.jawBy += (to - this.jawBy) * by;
                to = this.jawBy;
            }
            p[k] += (to - p[k]) * by;
        }
        // Loud speech opens wider.
        let jaw = p[0] * (0.88 + 0.24 * voice);
        // Closing wins, whatever the jaw is still doing: the lips meet over it.
        // And lips are either together or clearly apart, never a hair's breadth.
        let press = unit(p[1] * 1.15);
        let tuck = p[2] * (1 - press);
        let free = 1 - press;
        let apart = ramp(0.03, 0.10, jaw + (p[8] + p[9]) * 0.10) * free;
        this.stick += ((apart > 0.5 ? 0 : 1) - this.stick) * (1 - Mathf.exp(-dt / <f32>(apart > 0.5 ? 0.085 : 0.03)));
        let seal = Mathf.max(1 - apart, tuck * 0.55);
        w[JAW] = jaw;
        w[SEAL] = jaw * seal;
        w[ZIP] = jaw * (1 - seal) * this.stick * 0.8;
        w[PRESS] = press;
        w[TUCK] = tuck * 0.7;
        w[FUNNEL] = p[3] * (1 - press * 0.6);
        w[PUCKER] = p[4] * (1 - press * 0.4);
        w[STRETCH] = p[6] * free;
        w[DIMPLE] = p[7] * (1 - press * 0.5);
        w[UPPER] = p[8] * apart;
        w[LOWER] = p[9] * apart * (1 - tuck);
        w[SHRUG] = p[10];

        // The voice: how loud, and when a syllable is leant on.
        this.voice += (voice - this.voice) * (1 - Mathf.exp(-dt * 22));
        this.slow += (voice - this.slow) * (1 - Mathf.exp(-dt * 2.5));
        this.beaten += dt;
        if (this.voice > this.slow + 0.22 && this.beaten > 0.55) { this.beaten = 0; this.beats += 1; }
        let push = this.beaten < 0.14 && this.beats > 0 ? 0.35 + 0.65 * chance(this.beats * 3.1) : <f32>0;
        this.beat += (push - this.beat) * (1 - Mathf.exp(-dt * <f32>(push > this.beat ? 14 : 4.5)));

        // Feeling. It stays through speech: a smile gives way to a rounded
        // mouth, and only leans back for an open one.
        let f = this.feels;
        for (let i = 0; i < FEELS; i++) f[i] += (this.aims[i] - f[i]) * (1 - Mathf.exp(-dt * 5));
        let round = unit((p[3] + p[4]) * 0.8);
        let smile = f[0] * (1 - 0.8 * round) * (1 - 0.40 * ramp(0.05, 0.4, jaw)) * (1 - 0.25 * press);
        let lop = f[1];
        w[SMILE_L] = most(smile * (1 + lop) + p[5] * free * (1 - f[0] * 0.5));
        w[SMILE_R] = most(smile * (1 - lop) + p[5] * free * (1 - f[0] * 0.5));
        w[FROWN] = f[8] * (1 - 0.6 * ramp(0.05, 0.4, jaw));
        w[SWAY] = Mathf.sin(t * 0.83) * 0.02 + lop * f[0] * 0.10;
        // A real smile reaches the eyes.
        w[CHEEK_L] = w[SMILE_L] * 0.42;
        w[CHEEK_R] = w[SMILE_R] * 0.42;
        w[SQUINT_L] = f[6] + w[SMILE_L] * 0.12;
        w[SQUINT_R] = f[6] + w[SMILE_R] * 0.12;

        // Brows: the mood, what the voice leans on, and never quite still or even.
        let idle = (Mathf.sin(t * 0.47 + 1) * 0.5 + Mathf.sin(t * 1.13) * 0.5) * 0.03 + 0.03;
        let even = chance(this.beats * 7.7) - 0.5;
        w[BROW_IN] = most(f[2] + this.beat * 0.30 + idle);
        w[BROW_L] = most(f[3] + f[4] + this.beat * (0.36 + even * 0.3) + idle);
        w[BROW_R] = most(f[3] + this.beat * (0.36 - even * 0.3) + idle);
        w[FROWN_IN] = f[5] * (1 - this.beat * 0.4);
        w[SNEER] = f[5] * 0.08 + p[8] * apart * 0.10;

        // Eyes wander, in quick steps with rests between, and less when they
        // are on somebody. A large step often carries a blink with it.
        if (t > this.dartAt) {
            let n = t * 7.3;
            this.dartAt = t + 0.35 + chance(n) * chance(n + 1) * 3.2;
            this.toX = (chance(n + 2) - 0.5) * 0.11;
            this.toY = (chance(n + 3) - 0.5) * 0.06;
        }
        let quick = 1 - Mathf.exp(-dt * 40);
        this.dartX += (this.toX - this.dartX) * quick;
        this.dartY += (this.toY - this.dartY) * quick;

        // Lids go with the eyes, down further than up.
        let down = unit(-gaze / 0.45), up = unit(gaze / 0.35);
        if (t > this.blinkAt + 0.26) {
            // Now and then twice.
            this.blinkAt = t + (chance(t) < 0.16 ? <f32>0.06 : 1.4 + chance(t + 5) * 4.2);
        }
        let d = t - this.blinkAt;
        if (d > 0) shut = Mathf.max(shut, d < 0.075 ? ramp(0, 0.075, d) : 1 - ramp(0.10, 0.26, d));
        // At rest they sit a little low: wide open, she stares.
        let low = 0.12 * (1 - unit(f[7] * 1.2)) * (1 - 0.6 * up);
        let left = (low + (1 - low) * shut) * (1 - 0.45 * down);
        w[DOWN] = down * 0.8;
        w[UP] = up * (1 - shut);
        w[WIDE] = (f[7] + this.beat * 0.10) * (1 - shut);
        w[BLINK_L] = left;
        w[BLINK_R] = left;
        w[ARC_L] = 4 * left * (1 - left);
        w[ARC_R] = w[ARC_L];
        w[SQUINT_L] *= 1 - shut;
        w[SQUINT_R] *= 1 - shut;
    }
}
