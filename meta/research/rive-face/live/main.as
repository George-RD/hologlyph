// The live head. A host writes to the Head view model and this decides how to
// get there: what comes apart, in which weather, and what puts it together.
//
// The host only ever says how things should be, never what to do next. So
// nothing it writes can be lost or arrive at a bad moment: a wish made while
// the head is in pieces is simply where it goes when it can.
import { Context } from "rive/host";
import { ViewModel, PropertyNumber, PropertyEnum, PropertyBoolean, PropertyColor } from "rive/data";
import { Color } from "rive/color";
import { Mat4 } from "rive/mat4";
import {
    Stage, wander, TEX, FOV, CAMERA, PLACE_A, PLACE_B, HEAD, GATE, FORCE, FORM, PARAMS, COUNTS, GAZE, TINT, BOLT, STREAM, VIEW, SEA,
    VOICE, BLINK, SMILE, BROWS, STORM, WIND, MELT, ORB, WARP,
} from "./stage";

// What it can be.
const FACE: i32 = 0, BREEZE: i32 = 1, TEMPEST: i32 = 2, WATER: i32 = 3, LISTEN: i32 = 4, THINK: i32 = 5;
const KINDS: StaticArray<string> = ["face", "wind", "storm", "water", "listen", "think"];
const COLOURS: StaticArray<f32> = [0.16, 0.60, 1.0, 0.50, 0.95, 0.84, 0.42, 0.44, 1.0, 0.08, 0.66, 0.80, 0.28, 0.66, 1.0, 0.78, 0.46, 1.0];
// Where it is in getting there.
const HELD: i32 = 0, LEAVING: i32 = 1, LOOSE: i32 = 2, ARRIVING: i32 = 3, TRAVEL: i32 = 4;
const PHASES: StaticArray<string> = ["held", "leaving", "loose", "arriving", "travelling"];

const EYE: f32 = 2.6;          // camera distance
const LOW: f32 = -1.2;         // the sea when there is none, in heads
const HIGH: f32 = -0.42;       // the sea when there is one
const VISEMES: StaticArray<string> = ["sil", "aa", "ee", "ih", "oh", "ou", "pp", "ff", "th", "dd", "kk", "ch", "ss", "nn", "rr"];

/** 0 before `a`, 1 after `b`, eased between. */
function ease(a: f32, b: f32, t: f32): f32 {
    let k = Mathf.min(1, Mathf.max(0, (t - a) / (b - a)));
    return k * k * (3 - 2 * k);
}
/** Towards `to` at most `by`. */
function toward(from: f32, to: f32, by: f32): f32 {
    return from < to ? Mathf.min(to, from + by) : Mathf.max(to, from - by);
}
function chance(n: f32): f32 {
    let x = Mathf.sin(n * 12.9898) * 43758.547;
    return x - Mathf.floor(x);
}

export class Main extends Stage {
    be: PropertyEnum? = null;
    via: PropertyEnum? = null;
    mood: PropertyEnum? = null;
    phaseOut: PropertyEnum? = null;
    x: PropertyNumber? = null;
    y: PropertyNumber? = null;
    size: PropertyNumber? = null;
    lookX: PropertyNumber? = null;
    lookY: PropertyNumber? = null;
    hearing: PropertyNumber? = null;
    voiceIn: PropertyNumber? = null;
    clear: PropertyBoolean? = null;
    tint: PropertyColor? = null;
    mouth: Array<PropertyNumber?> = [];

    begun: bool = false;
    asked: f32 = 0;
    calm: f32 = 0;             // seconds since the host last changed its mind
    phase: i32 = HELD;
    since: f32 = 0;            // seconds in this phase
    kind: i32 = FACE;          // the weather or form it is in, or was last
    front: f32 = WIND;
    hold: f32 = 1;
    body: f32 = 1;
    bent: f32 = 0;             // how far the head is bent into its weather
    spin: f32 = 0;
    shut: f32 = 0;
    wind: f32 = 0;
    storm: f32 = 0;
    water: f32 = 0;
    form: f32 = 0;
    think: f32 = 0;
    sea: f32 = LOW;
    hereX: f32 = 0;
    hereY: f32 = 0;
    here: f32 = 1;
    thereX: f32 = 0;
    thereY: f32 = 0;
    there: f32 = 1;
    arc: f32 = 1;
    colour: Float32Array = new Float32Array(3);
    lips: Float32Array = new Float32Array(15);
    heardBefore: f32 = 0;
    stale: f32 = 0;            // seconds since the host last moved the mouth
    level: f32 = 0;
    past: Float32Array = new Float32Array(64);
    pastAt: i32 = 0;
    pastDue: f32 = 0;
    smile: f32 = 0.12;
    brows: f32 = 0.1;
    gazeX: f32 = 0;
    gazeY: f32 = 0;
    blinkAt: f32 = 2.4;
    boltAt: f32 = 0;
    boltX: f32 = 0.5;

    override init(context: Context): bool {
        let vm = context.viewModel();
        // Not bound yet: the runtime builds this again once it is.
        if (vm == null) return false;
        this.be = vm.getEnum("be");
        this.via = vm.getEnum("via");
        this.mood = vm.getEnum("mood");
        this.phaseOut = vm.getEnum("phase");
        this.x = vm.getNumber("x");
        this.y = vm.getNumber("y");
        this.size = vm.getNumber("size");
        this.lookX = vm.getNumber("lookX");
        this.lookY = vm.getNumber("lookY");
        this.hearing = vm.getNumber("hearing");
        this.voiceIn = vm.getNumber("voice");
        this.clear = vm.getBoolean("clear");
        this.tint = vm.getColor("tint");
        this.mouth = [];
        let mouth = vm.getViewModel("mouth");
        let shapes: ViewModel? = mouth == null ? null : mouth.value;
        for (let i = 0; i < VISEMES.length; i++) this.mouth.push(shapes == null ? null : shapes.getNumber(VISEMES[i]));
        return super.init(context);
    }

    num(p: PropertyNumber?, otherwise: f32): f32 {
        if (p == null) return otherwise;
        let v = <f32>p.value;
        return isFinite(v) ? v : otherwise;
    }
    kindOf(p: PropertyEnum?): i32 {
        if (p != null) for (let i = 0; i < KINDS.length; i++) if (p.value == KINDS[i]) return i;
        return -1;
    }
    enter(phase: i32): void {
        this.phase = phase;
        this.since = 0;
        let out = this.phaseOut;
        if (out != null) out.value = PHASES[phase];
    }
    /** The front that a kind of weather takes the head apart with. */
    frontOf(kind: i32): f32 {
        return kind == TEMPEST ? STORM : kind == WATER ? MELT : kind >= LISTEN ? ORB : WIND;
    }

    /** Where the host wants it, in the head's own space. */
    wantX(): f32 {
        let tall = 2 * Mathf.tan(FOV / 2) * EYE;
        return (this.num(this.x, 0.5) - 0.5) * tall * this.width / this.height;
    }
    wantY(): f32 { return (0.5 - this.num(this.y, 0.5)) * 2 * Mathf.tan(FOV / 2) * EYE; }
    wantSize(): f32 { return Mathf.min(3, Mathf.max(0.05, this.num(this.size, 0.75))) * 2 * Mathf.tan(FOV / 2) * EYE; }

    /** One step of deciding: which phase, and how firmly everything is held. */
    decide(dt: f32): void {
        this.since += dt;
        let goal = max(this.kindOf(this.be), FACE);
        let via = this.kindOf(this.via);
        if (via < BREEZE || via > WATER) via = -1;
        let wx = this.wantX(), wy = this.wantY(), ws = this.wantSize();
        // A host writes one property at a time; act once it has finished. The
        // first moments are for saying how things should be from the start.
        let asked = wx * 3.1 + wy * 7.7 + ws * 13.3 + <f32>goal * 101 + <f32>via * 1009;
        this.calm = asked == this.asked ? this.calm + dt : 0;
        this.asked = asked;
        let settled = this.calm > 0.04;
        if (!this.begun) {
            this.begun = this.clock > 0.15;
            this.fresh = true;
            this.hereX = wx;
            this.hereY = wy;
            this.here = ws;
            this.kind = goal;
            for (let k = 0; k < 3; k++) this.colour[k] = COLOURS[goal * 3 + k];
            this.hold = 1;
            this.body = 1;
            this.shut = 0;
            this.sea = LOW;
            if (goal != FACE) {
                this.hold = 0;
                this.body = 0;
                this.shut = 1;
                this.sea = goal == WATER ? HIGH : LOW;
            }
            this.enter(goal == FACE ? HELD : LOOSE);
        }
        let s = this.since;

        if (this.phase == HELD) {
            this.hold = 1;
            this.body = 1;
            this.bent = 0;
            this.spin = 0;
            let gap = Mathf.hypot(wx - this.hereX, wy - this.hereY);
            // The sea has to be well gone before another front can cross.
            let ready = this.water == 0 && s > 0.15 && settled;
            if (goal != FACE) {
                if (ready) {
                    this.kind = goal;
                    this.front = this.frontOf(goal >= LISTEN && via > 0 ? via : goal);
                    this.enter(LEAVING);
                }
            } else if (gap > 0.16 * this.here + 0.05 || ws > this.here * 1.35 || ws < this.here / 1.35) {
                if (ready) {
                    this.thereX = wx;
                    this.thereY = wy;
                    this.there = ws;
                    this.kind = via > 0 ? via : BREEZE;
                    this.front = this.frontOf(this.kind);
                    // Wind goes over, a storm nearly straight, water runs under.
                    this.arc = <f32>(this.kind == WATER ? -0.55 : this.kind == TEMPEST ? 0.35 : 1);
                    this.enter(TRAVEL);
                }
            } else {
                // Close by: the whole head slides, as when a page scrolls.
                let k = 1 - Mathf.exp(-dt * 14);
                this.hereX += (wx - this.hereX) * k;
                this.hereY += (wy - this.hereY) * k;
                this.here += (ws - this.here) * k;
            }
        } else if (this.phase == LEAVING) {
            // First the whole head bends into the shape of the weather, skin and
            // all. Only then does the skin tear and the letters let go.
            let melt = this.front == MELT, blown = this.front == WIND;
            this.bent = ease(0.05, blown ? 1.5 : melt ? 2.9 : 1.8, s);
            this.body = 1 - (blown ? ease(0.45, 1.5, s) : melt ? ease(2.0, 2.8, s) : ease(0.4, 1.4, s));
            this.hold = 1 - (blown ? ease(0.6, 1.9, s) : melt ? ease(2.3, 3.3, s) : ease(1.2, 2.3, s));
            this.spin = this.front == STORM ? (s < 1.8 ? 1.4 * s * s : 4.536 + 5.04 * (s - 1.8)) : 0;
            if (s > (melt ? 3.3 : 2.3)) this.enter(LOOSE);
        } else if (this.phase == LOOSE) {
            this.hold = 0;
            this.body = 0;
            this.bent = 1;
            // Nothing is anywhere in particular, so the place can drift over.
            let k = 1 - Mathf.exp(-dt * 2.5);
            this.hereX += (wx - this.hereX) * k;
            this.hereY += (wy - this.hereY) * k;
            this.here += (ws - this.here) * k;
            if (goal != FACE) {
                if (goal != this.kind) this.since = 0;
                this.kind = goal;
            } else if (settled) {
                // Asked to come home by another weather, it takes that up first.
                let last = via > 0 ? via : this.kind;
                if (last != this.kind) {
                    this.kind = last;
                    this.since = 0;
                } else if (s > (last == WATER ? 2.0 : last == TEMPEST ? 1.7 : 0.3)) {
                    this.hereX = wx;
                    this.hereY = wy;
                    this.here = ws;
                    this.front = this.frontOf(last);
                    this.enter(ARRIVING);
                }
            }
        } else if (this.phase == ARRIVING) {
            // The same road back: caught while still storm, then unbent.
            this.hold = ease(0, 1.0, s);
            const melt = this.front == MELT;
            this.body = ease(1.0, melt ? 1.6 : 2.0, s);
            this.bent = 1 - ease(0.65, melt ? 3.3 : 2.4, s);
            // It winds down to face whoever is there.
            let left = Mathf.max(0, 2.7 - s);
            this.spin = this.front == STORM ? -0.93 * left * left : 0;
            if (s > (melt ? 3.6 : 2.75)) this.enter(HELD);
        } else {
            this.bent = s < 1.4 ? ease(0, 1.05, s) : 1 - ease(1.5, 2.75, s);
            this.hold = s < 1.4 ? 1 - ease(0.35, 1.2, s) : ease(1.42, 2.1, s);
            this.body = s < 1.4 ? 1 - ease(0.25, 1.05, s) : ease(1.9, 2.6, s);
            this.spin = this.front == STORM ? (s < 1.4 ? 1.8 * s * s : -1.8 * Mathf.max(0, 2.8 - s) * Mathf.max(0, 2.8 - s)) : 0;
            if (s > 2.85) {
                this.hereX = this.thereX;
                this.hereY = this.thereY;
                this.here = this.there;
                this.enter(HELD);
            }
        }

        // The weather follows from the phase.
        let out = this.phase == LEAVING || this.phase == LOOSE;
        let kind = this.kind;
        s = this.since;
        let blowing = (out && kind == BREEZE) || (this.phase == LEAVING && this.front == WIND && s < 1.7);
        this.wind = toward(this.wind, blowing ? 1 : 0, dt * <f32>(out ? 2 : 0.9));
        let stormy = (out && kind == TEMPEST) || (this.phase == LEAVING && this.front == STORM) || (this.phase == ARRIVING && kind == TEMPEST && s < 0.5);
        let gusting = this.phase == TRAVEL && kind == TEMPEST && s < 1.3;
        this.storm = toward(this.storm, stormy ? 1 : gusting ? <f32>0.45 : <f32>0, dt * <f32>(stormy ? 1.1 : 0.75));
        let shaped = this.phase == TRAVEL ? s < 2.35 : (this.phase == LOOSE || (this.phase == LEAVING && s > 1.4)) && kind >= LISTEN;
        this.form = this.phase == TRAVEL && shaped ? toward(this.form, 1, dt * 5) : toward(this.form, shaped ? 1 : 0, dt * <f32>(shaped ? 0.7 : 1.4));
        let rising = this.phase == ARRIVING && this.front == MELT;
        let wet = (out && (kind == WATER || (this.phase == LEAVING && this.front == MELT))) || (rising && s < 1.3);
        this.sea = toward(this.sea, wet ? HIGH : LOW, dt * <f32>(wet ? 0.6 : 0.75));
        this.water = toward(this.water, wet ? 1 : 0, dt * <f32>(wet ? 2 : 3));
        this.think = toward(this.think, kind == THINK ? 1 : 0, dt * 0.7);
        if (this.form < 0.01) this.think = kind == THINK ? 1 : 0;

        // Eyes close before it goes and open once there is a face to open them in.
        let open = this.phase == HELD ? true : this.phase == LEAVING ? s < 0.15 : this.phase == ARRIVING ? s > 2.35 : this.phase == TRAVEL ? s > 2.55 : false;
        this.shut = toward(this.shut, open ? 0 : 1, dt * <f32>(open ? 2.3 : 4));
    }

    override direct(dt: f32): void {
        this.decide(dt);
        let t = this.clock;
        let w = this.weights;
        let travel = this.phase == TRAVEL;
        let over = travel && this.since > 1.4;

        // The mouth. A host that stops sending has stopped talking.
        let sum: f32 = 0;
        for (let i = 0; i < 15; i++) sum += this.num(this.mouth[i], 0) * <f32>(i + 1);
        let spoken = Mathf.min(1, Mathf.max(0, this.num(this.voiceIn, 0)));
        sum += spoken * 17;
        this.stale = sum == this.heardBefore ? this.stale + dt : 0;
        this.heardBefore = sum;
        let talking = this.stale < 0.3;
        w.fill(0);
        let quick = 1 - Mathf.exp(-dt * 30);
        for (let i = 0; i < 15; i++) {
            let to = talking ? Mathf.min(1, Mathf.max(0, this.num(this.mouth[i], 0))) * <f32>(i == 1 ? 0.48 : i > 1 && i < 6 ? 0.56 : i == 7 ? 0.6 : 0.9) : 0;
            this.lips[i] += (to - this.lips[i]) * quick;
            w[i] = this.lips[i];
        }
        // Closing wins: lips on their way together take the vowel with them.
        let open: f32 = 1 - Mathf.min(1, this.lips[6] * 1.1);
        for (let i = 1; i < 15; i++) if (i != 6 && i != 7) w[i] *= open;
        this.level += ((talking ? spoken : 0) - this.level) * (1 - Mathf.exp(-dt * 22));
        let voice = this.level;
        this.nod += (voice - this.nod) * (1 - Mathf.exp(-dt * 7));
        // The voice's last moments, a sixtieth apart, for the light it sends out.
        this.pastDue += dt;
        while (this.pastDue >= 1.0 / 60.0) {
            this.pastDue -= 1.0 / 60.0;
            this.pastAt = (this.pastAt + 1) & 63;
            this.past[this.pastAt] = voice;
        }

        // Mood, then whatever the mouth leaves room for.
        let mood = this.mood == null ? "calm" : this.mood!.value;
        let soft = 1 - Mathf.exp(-dt * 5);
        this.smile += (<f32>(mood == "warm" ? 0.42 : mood == "curious" ? 0.14 : mood == "serious" ? 0.0 : 0.15) - this.smile) * soft;
        this.brows += (<f32>(mood == "curious" ? 0.6 : mood == "warm" ? 0.28 : mood == "serious" ? 0.0 : 0.12) - this.brows) * soft;
        let shut = this.shut;
        if (t > this.blinkAt + 0.24) this.blinkAt = t + 1.6 + chance(t) * 4;
        let d = t - this.blinkAt;
        if (d > 0) shut = Mathf.max(shut, d < 0.08 ? d / 0.08 : 1 - (d - 0.08) / 0.16);
        w[BROWS] = Mathf.min(1, this.brows + this.nod * 0.12) * 0.55;
        w[BLINK] = Mathf.max(shut * (0.8 + 0.2 * Mathf.min(1, this.bent * 4)), 0.06 - w[BROWS] * 0.1 + this.smile * 0.12);
        let mouthOpen = Mathf.min(1, w[1] + w[2] + w[3] + w[4] + w[5]);
        w[SMILE] = this.smile * (1 - Mathf.min(1, mouthOpen * 1.6));

        // The camera steps back a little to take the weather in, unless this is
        // an overlay, where the page would not step back with it.
        let clear = this.clear != null && this.clear!.value;
        let wide: f32 = clear || travel ? 0 : Mathf.max(1 - this.hold, this.bent) * 0.55;
        let cz = EYE + wide;
        this.camZ = cz;
        let view = Mat4.lookAt(0, 0, cz, 0, 0, 0, 0, 1, 0);
        (Mat4.perspective(FOV, this.width / this.height, 0.05, 30) * view).writeToBuffer(this.block, 0);
        this.set4(CAMERA, 0, 0, cz, t);

        // The head looks where it is asked to, eyes first. Wherever it stands
        // it faces whoever is watching.
        let lx = Mathf.min(1, Mathf.max(-1, this.num(this.lookX, 0)));
        let ly = Mathf.min(1, Mathf.max(-1, this.num(this.lookY, 0)));
        this.gazeX += (lx - this.gazeX) * (1 - Mathf.exp(-dt * 4));
        this.gazeY += (ly - this.gazeY) * (1 - Mathf.exp(-dt * 4));
        let atX = over ? this.thereX : this.hereX;
        let atY = over ? this.thereY : this.hereY;
        let faceX = Mathf.atan2(-atX, cz);
        let faceY = Mathf.atan2(atY, cz);
        // While travelling it turns to go, and arrives turned the other way.
        let lead: f32 = travel ? Mathf.min(1, Mathf.max(-1, (this.thereX - this.hereX) * 1.5)) * 0.35 * (over ? -(1 - ease(1.8, 2.7, this.since)) : ease(0, 0.4, this.since)) : 0;
        let yaw = wander(t, 1.3) * 0.075 + this.gazeX * 0.42 + faceX + lead;
        let pitch = wander(t, 4.7) * 0.03 + this.nod * 0.055 + this.gazeY * 0.22 + faceY - (this.phase == LEAVING && this.front != MELT ? 0.1 * ease(0, 0.8, this.since) : 0);
        let roll = wander(t, 8.1) * 0.035 + <f32>(mood == "curious" ? 0.07 : 0) * ease(0, 1, this.phase == HELD ? this.since : 0);
        this.set4(HEAD, yaw, pitch, roll, Mathf.sin(t * 1.55));
        let darts = Mathf.floor(t * 1.35);
        this.set4(GAZE, lx * 0.75 - (yaw - faceX) + Mathf.sin(darts * 12.99) * 0.05, ly * 0.45 - (pitch - faceY) * 0.9 + Mathf.sin(darts * 7.23 + 2) * 0.03,
            0.95 + voice * 0.35, 0.35 + wander(t, 2) * 0.3);

        // The wind draws it out towards where it is going, and from where it was.
        let gx: f32 = 1, gy: f32 = 0.12;
        if (travel) {
            let far = Mathf.max(0.001, Mathf.hypot(this.thereX - this.hereX, this.thereY - this.hereY)) * <f32>(over ? -1 : 1);
            gx = (this.thereX - this.hereX) / far;
            gy = (this.thereY - this.hereY) / far;
        } else if (this.phase == ARRIVING || this.phase == LOOSE) gx = -1;
        this.set4(WARP, this.bent, this.spin, gx, gy);
        this.set4(PLACE_A, this.hereX, this.hereY, 0, this.here);
        this.set4(PLACE_B, this.thereX, this.thereY, 0, this.there);
        this.set4(GATE, this.front, this.hold, this.body, over ? 1 : 0);
        this.set4(FORCE, this.wind, this.storm, this.water, this.form);
        let heard = Mathf.min(1, Mathf.max(voice, this.num(this.hearing, 0)));
        if (travel) this.set4(FORM, 2, 2, this.arc, heard); else this.set4(FORM, 0, 1, this.think, heard);
        // Text keeps its size on screen in proportion to the head it is on.
        this.set4(PARAMS, this.drift, this.pitch * 1.3, 0, 0);
        this.set4(COUNTS, <f32>this.count, <f32>this.skin, <f32>TEX, 1);

        let own = this.tint == null ? <Color>0 : this.tint!.value;
        let mix = 1 - Mathf.exp(-dt * 1.8);
        let shown = this.phase == HELD || (this.phase == ARRIVING && this.since > 1) ? FACE : this.kind;
        for (let k = 0; k < 3; k++) {
            let to = Color.alpha(own) > 0 ? <f32>(k == 0 ? Color.red(own) : k == 1 ? Color.green(own) : Color.blue(own)) / 255 : COLOURS[shown * 3 + k];
            this.colour[k] += (to - this.colour[k]) * mix;
        }
        this.set4(TINT, this.colour[0], this.colour[1], this.colour[2], 0.75);

        // Lightning, whenever a storm has got going.
        if (this.storm > 0.85 && t > this.boltAt + 1.1 + chance(this.boltAt) * 1.8) {
            this.boltAt = t;
            this.boltX = (chance(t + 3) > 0.5 ? 1 : -1) * (0.42 + chance(t + 7) * 0.3);
        }
        let since = t - this.boltAt;
        let flash: f32 = this.boltAt > 0 && since < 0.9 ? Mathf.exp(-since * 6.5) * (0.62 + 0.38 * Mathf.sin(since * 75 + 1.2)) : 0;
        this.set4(BOLT, this.hereX + this.boltX * this.here, this.hereY - 0.62 * this.here, -0.35, flash);
        this.set4(STREAM, travel ? ease(0.05, 2.2, this.since) : 0, 0.55, 0.075, Mathf.floor(this.boltAt * 3) + Mathf.floor(since * 11) * 0.13);
        this.set4(VIEW, this.width, this.height, 1.0, clear ? 1 : 0);
        this.set4(SEA, this.hereY + this.sea * this.here, this.here, voice, 2.0);
        for (let v = 0; v < 16; v++) this.u[VOICE + v] = this.past[(this.pastAt - <i32>(<f32>v * 2.28)) & 63];
    }
}
