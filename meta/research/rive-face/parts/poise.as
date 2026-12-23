// How she carries herself: what the head and eyes do while she talks, listens
// or waits. Nothing here is recorded from anyone. It comes from the voice.
//
// A head has weight, so it never starts or stops at once. It moves in whole
// gestures, a few to a sentence, and rests between them: a new posture as a
// phrase begins, a nod that falls quickly and comes back slowly on some of the
// words leant on, and a settling as the phrase ends. The eyes get there first.

export function chance(n: f32): f32 {
    let x = Mathf.sin(n * 12.9898) * 43758.547;
    return x - Mathf.floor(x);
}
/** Something with weight on a spring that never overshoots. It keeps its speed
    when its aim changes, so a change of mind is a curve and not a corner. */
export class Weight {
    x: f32 = 0;
    v: f32 = 0;
    /** `takes` is about how long it lags behind its aim, in seconds. */
    to(aim: f32, takes: f32, dt: f32): f32 {
        let w: f32 = 2 / takes;
        let d = this.x - aim, c = this.v + w * d, e = Mathf.exp(-w * dt);
        this.x = aim + (d + c * dt) * e;
        this.v = (this.v - w * c * dt) * e;
        return this.x;
    }
}
/** One nod: down in the first third, back over the rest, at rest at both ends. */
function stroke(k: f32): f32 {
    if (k <= 0 || k >= 1) return 0;
    let x: f32 = k < 0.34 ? k / 0.34 : 1 - (k - 0.34) / 0.66;
    return x * x * x * (x * (x * 6 - 15) + 10);
}
function between(n: f32, a: f32, b: f32): f32 { return a + (b - a) * chance(n); }

export class Poise {
    yaw: f32 = 0;              // added to where the head was going to look
    pitch: f32 = 0;
    roll: f32 = 0;
    eyeX: f32 = 0;             // where the eyes have wandered to
    eyeY: f32 = 0;
    beat: f32 = 0;             // the nod in progress, for the brows to go with
    lean: f32 = 0;             // and which brow leads, -1 to 1
    chest: f32 = 0;            // the breath taken before speaking
    loud: f32 = 0;             // loudness as a syllable has it, without the buzz
    glow: f32 = 0;             // and as a phrase has it
    blinks: bool = false;      // asks for a blink, this step only

    clock: f32 = 0;
    speaking: bool = false;
    quiet: f32 = 9;            // since anything was heard
    n: f32 = 0;                // gestures so far: chance is drawn from this
    shiftAt: f32 = 1.2;
    aimYaw: f32 = 0;
    aimPitch: f32 = 0;
    aimRoll: f32 = 0;
    takes: f32 = 0.5;
    nodAt: f32 = -9;
    nodTakes: f32 = 0.6;
    nodBy: f32 = 0;
    dartAt: f32 = 0.5;
    toX: f32 = 0;
    toY: f32 = 0;
    away: f32 = 0;             // until when the eyes are off thinking
    a: Weight = new Weight();
    b: Weight = new Weight();
    c: Weight = new Weight();
    air: Weight = new Weight();
    near: Weight = new Weight();
    far: Weight = new Weight();
    base: Weight = new Weight();
    lively: Weight = new Weight();

    /** Take up a new way of holding the head, `size` of the usual change. */
    shift(size: f32, takes: f32): void {
        let n = (this.n += 1) * 1.7;
        // Mostly across to the other side, as a person shifts, and never far.
        let side: f32 = this.aimYaw > 0 ? -1 : 1;
        if (chance(n) < 0.25) side = -side;
        this.aimYaw = side * between(n + 1, 0.02, 0.10) * size;
        this.aimPitch = between(n + 2, -0.045, 0.035) * size;
        // The head tips the way it turns, more often than not.
        this.aimRoll = (chance(n + 3) < 0.7 ? -side : side) * between(n + 4, 0.01, 0.055) * size;
        this.takes = takes * between(n + 5, 0.85, 1.25);
        this.shiftAt = this.clock + (this.speaking ? between(n + 6, 0.9, 2.1) : between(n + 6, 2.2, 4.6));
    }
    nod(by: f32, takes: f32): void {
        this.nodAt = this.clock; this.nodBy = by; this.nodTakes = takes;
        this.lean = chance(this.n * 7.7 + this.clock) * 2 - 1;
    }

    move(dt: f32, voice: f32): void {
        let t = (this.clock += dt);
        this.blinks = false;
        this.loud = this.near.to(voice, 0.075, dt);
        this.glow = this.far.to(voice, 0.42, dt);
        let usual = this.base.to(voice, 0.9, dt);

        this.quiet = voice > 0.06 ? 0 : this.quiet + dt;
        if (!this.speaking && this.loud > 0.08) {
            // A phrase begins: draw itself up, and half the time look off for
            // a moment, as people do to find the words.
            this.speaking = true;
            this.shift(1, 0.7);
            if (chance(this.n * 3.3) < 0.45) {
                this.away = t + between(this.n * 4.1, 0.5, 1.0);
                this.toX = (this.aimYaw > 0 ? <f32>1 : <f32>-1) * between(this.n * 2.9, 0.12, 0.22);
                this.toY = between(this.n * 5.9, -0.03, 0.09);
                this.dartAt = this.away;
            }
        } else if (this.speaking && this.quiet > 0.28) {
            // And ends: come back, settle, and blink.
            this.speaking = false;
            this.shift(0.45, 0.9);
            this.blinks = true;
            if (t > this.nodAt + this.nodTakes) this.nod(0.45, 0.95);
        } else if (t > this.shiftAt) {
            this.shift(this.speaking ? 0.9 : 0.6, this.speaking ? 0.85 : 1.3);
            if (chance(this.n * 6.1) < 0.35) this.blinks = true;
        }

        // Some of the words leant on get a nod; most do not need one.
        if (this.speaking && this.loud > usual + 0.16 && t > this.nodAt + this.nodTakes + 0.6) {
            this.n += 1;
            this.nod(between(this.n * 3.1, 0.25, 1.0), between(this.n * 2.3, 0.7, 1.05));
        }
        this.beat = stroke((t - this.nodAt) / this.nodTakes) * this.nodBy;

        // Never quite still, but slower than anything that could be a gesture.
        // More so while speaking, when a person's head hardly ever stops.
        let life: f32 = <f32>0.55 + <f32>0.45 * this.lively.to(this.speaking ? <f32>1 : <f32>0, 0.8, dt);
        let idle = (Mathf.sin(t * 1.31 + 1.3) * 0.45 + Mathf.sin(t * 2.17 + 3.0) * 0.32 + Mathf.sin(t * 0.61) * 0.45) * life;
        let idly = (Mathf.sin(t * 1.13 + 4.7) * 0.45 + Mathf.sin(t * 2.51 + 1.0) * 0.32 + Mathf.sin(t * 0.53 + 2.0) * 0.45) * life;
        this.yaw = this.a.to(this.aimYaw, this.takes, dt) + idle * 0.024;
        this.pitch = this.b.to(this.aimPitch, this.takes * 0.9, dt) + this.beat * 0.062 + idly * 0.016;
        this.roll = this.c.to(this.aimRoll, this.takes * 1.15, dt) + (idly * 0.6 - idle * 0.4) * 0.014 + this.beat * this.lean * 0.012;
        this.chest = this.air.to(this.speaking ? 0.5 : 0, 0.35, dt);

        // Eyes go in quick steps with rests between. They stay on whoever is
        // there, bar small steps about the face, unless off finding a word.
        if (t > this.dartAt) {
            let n = t * 7.3;
            this.dartAt = t + between(n, 0.45, 1.1) + chance(n + 1) * chance(n + 4) * 2.4;
            this.toX = (chance(n + 2) - 0.5) * 0.07;
            this.toY = (chance(n + 3) - 0.5) * 0.04;
        }
        let quick: f32 = 1 - Mathf.exp(-dt * 42);
        this.eyeX += (this.toX - this.eyeX) * quick;
        this.eyeY += (this.toY - this.eyeY) * quick;
    }
}
