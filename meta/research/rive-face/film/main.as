// The film: forty-three seconds of everything the head can do, on a fixed clock.
import { Context } from "rive/host";
import { Renderer } from "rive/renderer";
import { Paint, PaintStyle } from "rive/paint";
import { Path } from "rive/path";
import { Vector } from "rive/vector";
import { Color } from "rive/color";
import { Mat4 } from "rive/mat4";
import {
    Stage, track, wander, TEX, FOV, CAMERA, PLACE_A, PLACE_B, HEAD, GATE, FORCE, FORM, PARAMS, COUNTS, GAZE, TINT, BOLT, STREAM, VIEW, SEA,
    VOICE, BLINK, SMILE, BROWS, STORM, WIND, MELT, RISE, WARP,
} from "./stage";

const CAM_X: StaticArray<f32> = [9.3, 0, 11, 0.95, 11.8, 0.95, 13.4, 0, 15.5, 0, 16.8, -0.25, 18.4, 0.1, 21.5, -0.18, 23.2, 0, 32, 0, 33.9, 0.02, 38.2, 0.02, 40.4, 1.35];
const CAM_Y: StaticArray<f32> = [0, -0.2, 2.2, -0.14, 5, 0.08, 7.5, 0.09, 11, 0.05, 15, 0.05, 18.6, -0.3, 21.4, -0.12, 23.2, 0.08, 26.8, 0.09, 28.8, 0.0, 30.5, -0.06, 32.4, 0.04, 34, 0.04];
const CAM_Z: StaticArray<f32> = [0, 2.9, 2.5, 2.55, 5, 2.2, 7.8, 1.78, 9.2, 2.1, 11, 3.2, 12, 3.1, 13.6, 2.45, 15, 2.35, 17, 2.75, 19, 3.35, 21.4, 3.0, 23.4, 2.15, 26.6, 1.82, 28.8, 2.9, 30.5, 2.7, 32.2, 2.6, 34.2, 4.05, 38.2, 4.05, 40.6, 2.25, 43, 2.1];
const AIM_X: StaticArray<f32> = [9.3, 0, 11, 0.8, 11.8, 0.8, 13.4, 0, 32, 0, 33.9, 0.02, 38.2, 0.02, 40.4, 1.35];
const AIM_Y: StaticArray<f32> = [0, -0.26, 2.4, -0.12, 5, 0.08, 7.5, 0.09, 11, 0.08, 15, 0.05, 18.8, 0.16, 21.4, 0.1, 23.2, 0.08, 26.8, 0.09, 28.8, -0.12, 30.5, -0.12, 32.4, 0.04, 34, 0.04];
const HEAD_Y: StaticArray<f32> = [1.6, -1.12, 5.1, 0, 29.6, 0, 29.65, -1.12, 30.1, -1.12, 33.1, 0];
const SEA_Y: StaticArray<f32> = [4.5, -0.42, 5.7, -1.0, 26.7, -1.0, 28, -0.42, 32.7, -0.42, 33.8, -1.0];
const WATER: StaticArray<f32> = [5.6, 1, 5.9, 0, 26.7, 0, 27.2, 1, 33.8, 1, 34, 0];
const HOLD: StaticArray<f32> = [0.5, 0, 0.6, 1, 9.4, 1, 10.9, 0, 20.4, 0, 21.4, 1, 28.2, 1, 29.3, 0, 30, 0, 30.1, 1, 36.6, 1, 37.4, 0, 37.6, 0, 38.2, 1];
const BODY: StaticArray<f32> = [0.5, 0, 0.6, 1, 9.2, 1, 10.3, 0, 21.4, 0, 22.5, 1, 27.4, 1, 28.4, 0, 30, 0, 30.1, 1, 36.4, 1, 37.1, 0, 38.1, 0, 38.8, 1];
// How far the head is bent into its weather: skin and letters go together.
const BENT: StaticArray<f32> = [8.9, 0, 10.4, 1, 21.1, 1, 22.85, 0, 27.15, 0, 29.0, 1, 29.75, 1, 29.8, 0, 36.2, 0, 37.3, 1, 37.8, 1, 38.75, 0];
const BLOW: StaticArray<f32> = [8.8, 0, 9.3, 1, 11.4, 1, 12.6, 0, 36.2, 0];
const WHIRL: StaticArray<f32> = [17.6, 0, 18.6, 1, 21.4, 1, 23, 0];
const SHAPE: StaticArray<f32> = [11.2, 0, 12.7, 1, 17.4, 1, 18.4, 0, 36.2, 0, 36.4, 1, 38.6, 1, 39, 0];
const SHUT: StaticArray<f32> = [4.4, 1, 4.9, 0, 9.0, 0, 9.5, 1, 22.9, 1, 23.35, 0, 27.15, 0, 27.6, 1, 32.9, 1, 33.4, 0, 36.25, 0, 36.6, 1, 38.6, 1, 38.95, 0];
const PAGE: StaticArray<f32> = [32.2, 0, 33.8, 1];
// Tint keys: time, r, g, b.
const TINTS: StaticArray<f32> = [
    0, 0.10, 0.62, 0.78, 5, 0.16, 0.60, 1.0, 9, 0.30, 0.78, 0.95, 10.5, 0.50, 0.95, 0.84, 12.8, 0.28, 0.66, 1.0, 14.8, 0.28, 0.66, 1.0,
    16.4, 0.78, 0.46, 1.0, 17.6, 0.72, 0.44, 1.0, 19, 0.42, 0.44, 1.0, 22.5, 0.40, 0.50, 1.0, 25, 0.18, 0.60, 1.0, 28, 0.08, 0.66, 0.80,
    32, 0.10, 0.64, 0.86, 34, 0.16, 0.60, 1.0];
const BLINKS: StaticArray<f32> = [6.45, 7.85, 24.75, 25.5, 34.9, 40.15, 41.6];
const BOLTS: StaticArray<f32> = [19.2, 0.55, 20.7, -0.62, 22.35, 0.5];


export class Main extends Stage {
    /** Where in the film to begin, in seconds. */
    @input start: f64 = 0;
    speech: Float32Array = new Float32Array(0);
    page: f32 = 0;

    override init(context: Context): bool {
        let speech = context.blob("speech");
        if (speech == null) return false;
        this.speech = Float32Array.wrap(speech.toArrayBuffer());
        this.clock = <f32>this.start;
        this.drift = this.clock * this.driftSpeed;
        return super.init(context);
    }

    override backdrop(renderer: Renderer): void {
        if (this.page > 0.001) this.drawPage(renderer);
    }

    energy(t: f32): f32 {
        let i = <i32>(t * 60);
        return i < 0 || i * 16 + 15 >= this.speech.length ? 0 : this.speech[i * 16 + 15];
    }

    /** The film: what everything is doing at this moment. */
    override direct(dt: f32): void {
        let t = this.clock;
        let w = this.weights;
        w.fill(0);
        let i = <i32>(t * 60);
        if (i >= 0 && i * 16 + 15 < this.speech.length) for (let k = 0; k < 15; k++) w[k] = this.speech[i * 16 + k] * <f32>(k == 1 ? 0.48 : k < 6 ? 0.56 : k == 7 ? 0.6 : 0.9);
        for (let k = 1; k < 15; k++) if (k != 6 && k != 7) w[k] *= 1 - Mathf.min(1, w[6] * 1.1);
        let voice = this.energy(t);
        this.nod += (voice - this.nod) * (1 - Mathf.exp(-dt * 7));

        // Lids: shut while it is weather, and a blink now and then.
        let shut = track(t, SHUT);
        for (let k = 0; k < BLINKS.length; k++) {
            let d = t - BLINKS[k];
            if (d > 0 && d < 0.24) shut = Mathf.max(shut, d < 0.08 ? d / 0.08 : 1 - (d - 0.08) / 0.16);
        }
        // At rest the lids sit a little down; wide eyes stare.
        w[BLINK] = Mathf.max(shut * 0.8, 0.06 - w[BROWS] * 0.1);
        // A smile pulls the corners out, so it eases off while the mouth is open.
        let open = Mathf.min(1, w[1] + w[2] + w[3] + w[4] + w[5]);
        w[SMILE] = track(t, [5.0, 0.0, 5.5, 0.34, 6.3, 0.12, 8, 0.15, 8.9, 0.3, 23.2, 0.05, 25, 0.12, 27, 0.25, 33.2, 0.05, 34, 0.2, 38.6, 0.1, 40.1, 0.25, 40.9, 0.5]) * (1 - Mathf.min(1, open * 1.6));
        w[BROWS] = Mathf.max(0, track(t, [4.8, 0, 5.3, 0.5, 6.2, 0.1, 6.8, 0.3, 8, 0, 8.6, 0.35, 23.3, 0, 23.9, 0.4, 25, 0.05, 25.9, 0.3, 27, 0, 34, 0.1, 34.6, 0.45, 36, 0.25, 38.7, 0, 39.2, 0.5, 40.4, 0.15]) + 0.1 + this.nod * 0.12) * 0.55;

        // The head: always a little alive, leaning into what it says.
        let yaw = wander(t, 1.3) * 0.075 + track(t, [4.4, 0.0, 5.4, 0.08, 7, -0.09, 8.3, 0.05, 9.4, 0.3, 21, 0.3, 23.4, -0.05, 24.6, 0.1, 26, -0.08, 27.4, 0, 33.2, -0.1, 34.6, 0.02, 35.6, 0.2, 36.2, 0.42, 37.7, 0.42, 37.8, -0.2, 39.2, 0.03, 41, -0.04]);
        let pitch = wander(t, 4.7) * 0.03 + this.nod * 0.055 + track(t, [3.4, 0.24, 5, 0.0, 9, 0, 9.6, -0.1, 21, -0.1, 23.4, 0.02, 27, 0, 28.4, 0.2, 29.6, 0.2, 31.6, 0.2, 33.2, 0, 38, 0.06, 39.2, 0]);
        let roll = wander(t, 8.1) * 0.035 + track(t, [5, 0, 7, 0.05, 8.6, -0.04, 23.5, -0.03, 26, 0.05, 27, 0, 34.5, -0.05, 36, 0.04, 38, 0, 40.6, -0.07]);
        let breath = Mathf.sin(t * 1.55);
        this.set4(HEAD, yaw, pitch, roll, breath);
        // The eyes hold yours while the head moves about them, with small darts.
        let darts = Mathf.floor(t * 1.35);
        let dx = Mathf.sin(darts * 12.99) * 0.05;
        let dy = Mathf.sin(darts * 7.23 + 2) * 0.03;
        let toward = track(t, [35.0, 0, 35.25, 0.42, 37.6, 0.42, 37.7, 0]);
        this.set4(GAZE, toward * 1.5 - yaw + dx, pitch * 0.9 + dy, 0.95 + voice * 0.35, 0.35 + wander(t, 2) * 0.3);

        let cx = track(t, CAM_X);
        let cy = track(t, CAM_Y);
        let cz = track(t, CAM_Z);
        let still = 1 - track(t, PAGE);
        cx += wander(t * 0.8, 3) * 0.035 * still;
        cy += wander(t * 0.7, 6) * 0.018 * still;
        this.camX = cx;
        this.camY = cy;
        this.camZ = cz;
        this.page = 1 - still;
        let view = Mat4.lookAt(cx, cy, cz, track(t, AIM_X), track(t, AIM_Y), 0, 0, 1, 0);
        (Mat4.perspective(FOV, this.width / this.height, 0.05, 30) * view).writeToBuffer(this.block, 0);
        this.set4(CAMERA, cx, cy, cz, t);

        this.set4(PLACE_A, 0, track(t, HEAD_Y), 0, 1);
        this.set4(PLACE_B, 1.35, -0.03, 0, 0.56);
        let front = t < 5.8 ? RISE : t < 14 ? WIND : t < 26.8 ? STORM : t < 29.8 ? MELT : t < 34 ? RISE : WIND;
        this.set4(GATE, front, track(t, HOLD), track(t, BODY), t < 37.55 ? 0 : 1);
        let left = t > 17 ? Mathf.max(0, 23.1 - t) : 0;
        this.set4(WARP, track(t, BENT), -0.93 * left * left, t > 37.55 ? -1 : 1, t < 34 ? 0.12 : 0);
        this.set4(FORCE, track(t, BLOW), track(t, WHIRL), track(t, WATER), track(t, SHAPE));
        // Someone else is talking while it listens; their voice is not in the
        // track, so the orb hears a plausible one.
        let heard = Mathf.max(0, Mathf.sin(t * 9.1) * Mathf.sin(t * 3.7) * 0.6 + Mathf.sin(t * 5.3) * 0.4) * track(t, [12.8, 0, 13.4, 1, 15, 1, 15.4, 0]);
        this.set4(FORM, t < 30 ? 0 : 2, t < 30 ? 1 : 2, track(t, [15.0, 0, 16.4, 1]), heard);
        this.set4(PARAMS, this.drift, this.pitch * 1.3, 0, 0);
        this.set4(COUNTS, <f32>this.count, <f32>this.skin, <f32>TEX, 1);

        let k = 0;
        while (k + 7 < TINTS.length && t > TINTS[k + 4]) k += 4;
        let m: f32 = k + 7 < TINTS.length ? Mathf.min(1, Mathf.max(0, (t - TINTS[k]) / (TINTS[k + 4] - TINTS[k]))) : 0;
        let j = k + 7 < TINTS.length ? k + 4 : k;
        this.set4(TINT, TINTS[k + 1] + (TINTS[j + 1] - TINTS[k + 1]) * m, TINTS[k + 2] + (TINTS[j + 2] - TINTS[k + 2]) * m, TINTS[k + 3] + (TINTS[j + 3] - TINTS[k + 3]) * m, 0.75);

        let flash: f32 = 0;
        let boltX: f32 = 0.5;
        let seed: f32 = 1;
        for (let b = 0; b < BOLTS.length; b += 2) {
            let d = t - BOLTS[b];
            if (d >= 0 && d < 0.9) {
                flash = Mathf.exp(-d * 6.5) * (0.62 + 0.38 * Mathf.sin(d * 75 + 1.2));
                boltX = BOLTS[b + 1];
                seed = <f32>b + Mathf.floor(d * 11) * 0.13;
            }
        }
        this.set4(BOLT, boltX, -0.62, -0.35, flash);
        this.set4(STREAM, track(t, [36.3, 0, 38.3, 1]), 0.55, 0.075, seed);
        this.set4(VIEW, this.width, this.height, 1.0, this.page);
        this.set4(SEA, track(t, SEA_Y), 1, voice, 2.0);
        for (let v = 0; v < 16; v++) this.u[VOICE + v] = this.energy(t - <f32>v * 0.038);
    }

    // The page and the phone, drawn by Rive itself and measured in the head's
    // own space, so the camera moves through one world.
    box(r: Renderer, x: f32, y: f32, w: f32, h: f32, round: f32, color: Color, stroke: f32): void {
        let k = this.height / 2 / (Mathf.tan(FOV / 2) * this.camZ);
        let l = this.width / 2 + (x - this.camX) * k;
        let t = this.height / 2 - (y - this.camY) * k;
        let rr = l + w * k;
        let b = t + h * k;
        let q = Mathf.min(round, Mathf.min(w, h) / 2) * k;
        let c = q * 0.448;
        let p = new Path();
        p.moveTo(Vector.xy(l + q, t));
        p.lineTo(Vector.xy(rr - q, t));
        p.cubicTo(Vector.xy(rr - c, t), Vector.xy(rr, t + c), Vector.xy(rr, t + q));
        p.lineTo(Vector.xy(rr, b - q));
        p.cubicTo(Vector.xy(rr, b - c), Vector.xy(rr - c, b), Vector.xy(rr - q, b));
        p.lineTo(Vector.xy(l + q, b));
        p.cubicTo(Vector.xy(l + c, b), Vector.xy(l, b - c), Vector.xy(l, b - q));
        p.lineTo(Vector.xy(l, t + q));
        p.cubicTo(Vector.xy(l, t + c), Vector.xy(l + c, t), Vector.xy(l + q, t));
        p.close();
        let paint = new Paint();
        paint.color = color;
        if (stroke > 0) {
            paint.style = PaintStyle.stroke;
            paint.thickness = stroke * k;
        }
        r.drawPath(p, paint);
    }

    drawPage(r: Renderer): void {
        let t = this.clock;
        let on = this.page;
        let a = (v: f32): i32 => <i32>(v * 255);
        let gone = track(t, [36.4, 0, 37.6, 1]);
        let there = track(t, [35.2, 0.35, 37.4, 0.5, 38.8, 1]);
        // A dark desk for them to sit on.
        this.box(r, this.camX - 4, this.camY + 3, 8, 6, 0, Color.rgba(5, 7, 12, a(on)), 0);
        let lit = on * (1 - gone * 0.45);
        // The browser.
        this.box(r, -1.62, 0.72, 2.3, 1.36, 0.035, Color.rgba(12, 17, 27, a(lit)), 0);
        this.box(r, -1.62, 0.72, 2.3, 1.36, 0.035, Color.rgba(92, 128, 176, a(lit * 0.42)), 0.0035);
        for (let i = 0; i < 3; i++) this.box(r, -1.57 + <f32>i * 0.045, 0.683, 0.02, 0.02, 0.01, Color.rgba(96, 118, 150, a(lit * 0.7)), 0);
        this.box(r, -1.2, 0.692, 1.1, 0.04, 0.02, Color.rgba(30, 40, 58, a(lit)), 0);
        this.box(r, -1.62, 0.632, 2.3, 0.003, 0, Color.rgba(60, 84, 120, a(lit * 0.5)), 0);
        this.box(r, -1.5, 0.5, 0.62, 0.06, 0.012, Color.rgba(196, 214, 238, a(lit * 0.8)), 0);
        this.box(r, -1.5, 0.41, 0.44, 0.06, 0.012, Color.rgba(196, 214, 238, a(lit * 0.8)), 0);
        let widths: StaticArray<f32> = [0.86, 0.79, 0.84, 0.52];
        for (let i = 0; i < 4; i++) this.box(r, -1.5, 0.27 - <f32>i * 0.055, widths[i], 0.022, 0.011, Color.rgba(104, 126, 158, a(lit * 0.55)), 0);
        for (let i = 0; i < 2; i++) this.box(r, -1.5 + <f32>i * 0.46, -0.04, 0.41, 0.38, 0.025, Color.rgba(20, 28, 43, a(lit)), 0);
        let bars: StaticArray<f32> = [0.08, 0.15, 0.12, 0.21, 0.26];
        for (let i = 0; i < 5; i++) this.box(r, -1.45 + <f32>i * 0.064, -0.37 + bars[i], 0.036, bars[i], 0.008, Color.rgba(56, 140, 214, a(lit * 0.75)), 0);
        for (let i = 0; i < 4; i++) this.box(r, -0.99, -0.1 - <f32>i * 0.065, i == 3 ? 0.16 : 0.29, 0.02, 0.01, Color.rgba(104, 126, 158, a(lit * 0.5)), 0);
        // The phone.
        let glow = on * there;
        this.box(r, 1.055, 0.635, 0.59, 1.24, 0.095, Color.rgba(3, 4, 8, a(on)), 0);
        this.box(r, 1.055, 0.635, 0.59, 1.24, 0.095, Color.rgba(120, 156, 204, a(on * (0.35 + 0.4 * there))), 0.006);
        this.box(r, 1.075, 0.615, 0.55, 1.2, 0.078, Color.rgba(11, 17, 29, a(glow)), 0);
        this.box(r, 1.28, 0.59, 0.14, 0.032, 0.016, Color.rgba(2, 3, 6, a(on)), 0);
        let said = track(t, [38.9, 0, 39.4, 1]) * on;
        this.box(r, 1.115, -0.4, 0.47, 0.085, 0.0425, Color.rgba(24, 36, 58, a(glow)), 0);
        this.box(r, 1.15, -0.433, 0.24 * said + 0.001, 0.018, 0.009, Color.rgba(170, 206, 246, a(said * 0.85)), 0);
        this.box(r, 1.29, -0.578, 0.12, 0.008, 0.004, Color.rgba(150, 170, 200, a(glow * 0.6)), 0);
    }
}
