// Shared by every pass: the frame's numbers, where the head's surface is, how
// much of it is held together, and the shape of the sea.
struct Frame {
    viewProj: mat4x4<f32>,
    camera: vec4<f32>,   // xyz position, w time
    placeA: vec4<f32>,   // where the head stands: xyz, scale
    placeB: vec4<f32>,   // where it is going: xyz, scale
    head: vec4<f32>,     // yaw, pitch, roll, breath
    gate: vec4<f32>,     // front kind, hold, body hold, 0 at A or 1 at B
    force: vec4<f32>,    // wind, storm, water, form
    form: vec4<f32>,     // first form, second form, blend, listening level
    params: vec4<f32>,   // drift, glyph size, dt, 1 to start afresh
    counts: vec4<f32>,   // glyphs, skin glyphs, texture width, body opacity
    eyeL: vec4<f32>,     // centre, radius
    eyeR: vec4<f32>,
    gaze: vec4<f32>,     // yaw, pitch, light, pupil
    tint: vec4<f32>,     // the element's colour, amount
    bolt: vec4<f32>,     // foot of the lightning xyz, flash
    stream: vec4<f32>,   // progress, spread, helix radius, seed of the bolt
    view: vec4<f32>,     // width, height, exposure, 1 for a clear background
    sea: vec4<f32>,      // level, swell, voice energy, wind speed
    voice0: vec4<f32>,   // the last sixteen moments of the voice, newest first
    voice1: vec4<f32>,
    voice2: vec4<f32>,
    voice3: vec4<f32>,
    warp: vec4<f32>,     // how far the head is bent into its weather, turn about its axis, way the wind draws it xy
    within: vec4<f32>,   // how rounded the lips are, which shades the teeth
}
@group(0) @binding(0) var<uniform> frame: Frame;

const PI = 3.14159265;

// smoothstep, but defined whichever way round its edges come.
fn ramp(a: f32, b: f32, x: f32) -> f32 {
    let t = clamp((x - a) / (b - a), 0.0, 1.0);
    return t * t * (3.0 - 2.0 * t);
}

fn hash(n: u32) -> f32 {
    var x = n * 747796405u + 2891336453u;
    x = ((x >> ((x >> 28u) + 4u)) ^ x) * 277803737u;
    x = (x >> 22u) ^ x;
    return f32(x) / 4294967295.0;
}
fn hash3(p: vec3<f32>) -> f32 {
    var q = fract(p * vec3<f32>(0.1031, 0.1130, 0.0973));
    q = q + dot(q, q.yzx + 33.33);
    return fract((q.x + q.y) * q.z);
}
fn noise(p: vec3<f32>) -> f32 {
    let i = floor(p);
    let f = p - i;
    let u = f * f * (3.0 - 2.0 * f);
    return mix(
        mix(mix(hash3(i), hash3(i + vec3(1.0, 0.0, 0.0)), u.x), mix(hash3(i + vec3(0.0, 1.0, 0.0)), hash3(i + vec3(1.0, 1.0, 0.0)), u.x), u.y),
        mix(mix(hash3(i + vec3(0.0, 0.0, 1.0)), hash3(i + vec3(1.0, 0.0, 1.0)), u.x), mix(hash3(i + vec3(0.0, 1.0, 1.0)), hash3(i + vec3(1.0, 1.0, 1.0)), u.x), u.y), u.z);
}

// The head turns on the neck; the shoulders stay where they are.
fn turned(v: vec3<f32>, w: f32) -> vec3<f32> {
    let a = frame.head.xyz * w;
    let cz = cos(a.z); let sz = sin(a.z);
    let cx = cos(a.y); let sx = sin(a.y);
    let cy = cos(a.x); let sy = sin(a.x);
    let p = vec3<f32>(cz * v.x - sz * v.y, sz * v.x + cz * v.y, v.z);
    let q = vec3<f32>(p.x, cx * p.y - sx * p.z, sx * p.y + cx * p.z);
    return vec3<f32>(cy * q.x + sy * q.z, q.y, -sy * q.x + cy * q.z);
}
fn neck(y: f32) -> f32 { return ramp(-0.36, -0.13, y); }
fn stood(local: vec3<f32>) -> vec3<f32> {
    let pivot = vec3<f32>(0.0, -0.2, -0.04);
    var p = turned(local - pivot, neck(local.y)) + pivot;
    // Breath lifts the chest and is gone by the jaw.
    let chest = 1.0 - ramp(-0.42, -0.2, local.y);
    return p + vec3<f32>(0.0, 0.004, 0.006) * frame.head.w * (chest + 0.35);
}

// What the head turns into is the head, bent. One map of space takes the glass,
// the letters and the features alike from the face to the shape of the weather,
// and the same map run backwards is how it comes home. Letters only break away
// once it has made them part of the storm already.
fn axisAt(y: f32, t: f32) -> vec2<f32> {
    // The middle of the funnel at this height.
    let up = clamp((y + 0.66) / 1.45, 0.0, 1.0);
    return vec2<f32>(sin(up * 3.1 + t * 1.5) * 0.13 + sin(t * 0.7) * 0.08, cos(up * 2.6 + t * 1.2) * 0.1) * (0.35 + up);
}
fn funnel(up: f32) -> f32 { return 0.022 + 0.13 * up + 0.44 * up * up * up; }
fn orb(d: vec3<f32>, t: f32) -> f32 {
    // A sphere whose skin answers the sound.
    let level = frame.form.w;
    let shape = noise(d * 2.6 + vec3<f32>(0.0, t * 1.1, t * 0.6)) - 0.5;
    return 0.36 + shape * (0.1 + level * 0.3) + (sin(d.y * 26.0 - t * 9.0) * 0.5 + 0.5) * level * 0.05;
}
// Round the head and up it, as round and up a sphere.
fn orbWay(b: vec3<f32>) -> vec3<f32> {
    let y = clamp(b.y * 1.96, -0.999, 0.999);
    let out = b.xz + vec2<f32>(0.0, 0.03);
    return vec3<f32>(out.x, 0.0, out.y) / max(length(out), 1e-4) * sqrt(1.0 - y * y) + vec3<f32>(0.0, y, 0.0);
}
// How far this point has gone: not all of it at once, but with no edges.
fn gone(b: vec3<f32>) -> f32 {
    let kind = frame.gate.x;
    var first = clamp(b.y + 0.5, 0.0, 1.0);
    if (kind > 0.5 && kind < 1.5) { first = clamp(dot(b.xy, frame.warp.zw) / 0.7 + 0.5, 0.0, 1.0); }
    // A thing that melts goes down all together, or its top would fall through it.
    if (kind > 1.5 && kind < 2.5) { return frame.warp.x; }
    let late = select(0.7, 0.45, kind < 0.5);
    return ramp(0.0, 1.0, frame.warp.x * (1.0 + late) - late * (1.0 - first));
}
// Features go first and come back last. A face half way to being a storm is a
// grotesque; a plain form made of light is only on its way somewhere.
fn melting() -> bool { return frame.gate.x > 1.5 && frame.gate.x < 2.5; }
fn features(b: vec3<f32>) -> f32 {
    // Water takes her a part at a time, and the rest of her is still her.
    if (melting()) { return ramp(0.62, 0.95, pulled(b)); }
    return 1.0 - ramp(0.06, 0.34, frame.warp.x);
}
const HOLE: vec3<f32> = vec3<f32>(0.0, -0.46, -0.06);
const TALL: f32 = 0.97; // from the hole to the crown
// Where the drain has this point: height above the hole, how much of its width
// it still has, whether it has yet to go through, and its place in the order.
fn drain(b: vec3<f32>) -> vec4<f32> {
    let k = frame.warp.x;
    let high = b.y - HOLE.y;
    let place = clamp(high / TALL, 0.0, 1.0);
    let yet = max(place - k, 0.0) * TALL;
    let grip = ramp(0.0, 0.22, k);
    // Falling faster the nearer it is, so the stream is drawn out.
    let h = yet + grip * 0.11 * (1.0 - exp(-yet / 0.07)) + max(high - TALL, 0.0) * (1.0 - k) + min(high, 0.0) * (1.0 - grip);
    let width = mix(1.0, ramp(0.02, 0.34, h), grip);
    return vec4<f32>(h, width, select(0.0, 1.0, place >= k), place);
}
fn pulled(b: vec3<f32>) -> f32 {
    let d = drain(b);
    // Skin gives way in runs, some well ahead of the rest.
    let runs = noise(vec3<f32>(b.x * 26.0, b.y * 3.5, b.z * 26.0)) * 0.7 + noise(vec3<f32>(b.x * 70.0, b.y * 9.0, b.z * 70.0)) * 0.3;
    let whole = ramp(0.02, 0.34, d.x + (runs - 0.5) * 0.22) * d.z;
    return mix(1.0, whole, ramp(0.0, 0.22, frame.warp.x));
}
// How much of the writing lies above this far down: fitted to where the letters
// are, so that a pool ordered by it is evenly written.
fn share(x: f32) -> f32 {
    let d = x * 0.88;
    return clamp(d * (0.05 + d * (5.566 + d * (-8.168 + d * 3.579))) / 0.934, 0.0, 1.0);
}
fn bend(b0: vec3<f32>) -> vec3<f32> {
    let kind = frame.gate.x;
    if (frame.warp.x <= 0.0 && frame.warp.y == 0.0) { return b0; }
    let t = frame.camera.w;
    let cs = cos(frame.warp.y); let sn = sin(frame.warp.y);
    let b = vec3<f32>(b0.x * cs - b0.z * sn, b0.y, b0.x * sn + b0.z * cs);
    let k = gone(b0);
    if (kind < 0.5) {
        // Storm: drawn up, wound round, wide above and narrow below.
        let up = clamp(b.y + 0.5, 0.0, 1.0);
        let y = mix(b.y, -0.64 + 1.42 * up, k);
        let usual = 0.13 + 0.10 * ramp(-0.24, 0.0, b.y) + 0.20 * ramp(-0.30, -0.46, b.y);
        let r = mix(1.0, funnel(clamp((y + 0.66) / 1.45, 0.0, 1.0)) * 1.1 / usual, k);
        let a = k * (1.0 - up) * 5.0;
        let ca = cos(a); let sa = sin(a);
        let q = vec2<f32>(b.x * ca - b.z * sa, b.x * sa + b.z * ca) * r + axisAt(y, t) * k;
        return vec3<f32>(q.x, y, q.y);
    }
    if (kind < 1.5) {
        // Wind: smeared out downwind in lanes, the near side last to go.
        let way = frame.warp.zw;
        let across = vec2<f32>(-way.y, way.x);
        var a = dot(b.xy, way);
        var c = dot(b.xy, across);
        let lane = noise(vec3<f32>(c * 10.0, b.z * 7.0, 3.0));
        let fine = noise(vec3<f32>(c * 34.0, b.z * 20.0, 8.0));
        a += k * k * (0.3 + 1.7 * lane * lane + 0.5 * fine) * (a + 0.42);
        let k2 = k * k;
        c = mix(c, c * 0.6 + 0.10 * sin(a * 3.0 - t * 3.0 + lane * 5.0), k2);
        let z = mix(b.z, b.z * 0.6 + 0.12 * cos(a * 2.6 - t * 2.4 + lane * 4.0), k2);
        return vec3<f32>(way * a + across * c, z);
    }
    if (kind < 2.5) {
        // Water: pulled through a small hole at the foot of the neck. She slides
        // down to it as she is; only what is just above the hole feels its pull,
        // and there it narrows, quickens, turns and breaks into strands.
        let d = drain(b);
        let o = b.xz - HOLE.xz;
        let reach = max(length(o), 1e-5);
        let bore = 0.036;
        if (d.z > 0.0) {
            let loose = 1.0 - d.y;
            let turn = 1.7 * loose * loose;
            let ct = cos(turn); let st = sin(turn);
            let way = vec2<f32>(o.x * ct - o.y * st, o.x * st + o.y * ct) / reach;
            let strand = noise(vec3<f32>(o / reach * 3.2, d.x * 2.5 + t * 1.6)) + 0.6 * noise(vec3<f32>(o / reach * 8.0, d.x * 5.0 + t * 3.0)) - 0.8;
            let wide = (reach * d.y + bore * min(reach / 0.15, 1.0) * loose) * (1.0 + 1.3 * strand * loose * (1.0 - 0.6 * loose));
            return vec3<f32>(way.x * wide + HOLE.x, HOLE.y + d.x, way.y * wide + HOLE.z);
        }
        // Through it, and out across the water: first in is furthest out.
        let through = max(share(1.0 - d.w) - share(1.0 - k), 0.0);
        let a = atan2(o.y, o.x) + 1.7 * exp(-through * 5.0);
        let way = vec2<f32>(cos(a), sin(a));
        let lobe = 0.80 + 0.45 * noise(vec3<f32>(way * 1.7 + 5.0, t * 0.15));
        let ran = sqrt(bore * bore + 0.90 * through);
        let out = ran * mix(1.0, lobe, ramp(0.05, 0.4, ran));
        // The water dips where it is drawn.
        let dip = 0.04 * exp(-(ran - bore) / 0.07) * ramp(1.0, 0.9, k);
        let pool = vec3<f32>(way.x * out + HOLE.x, -0.42 - dip, way.y * out + HOLE.z);
        // The hem was never drawn in, so it has to be let down gently.
        return mix(vec3<f32>(b.x, min(b.y, HOLE.y), b.z), pool, ramp(0.0, 0.22, k));
    }
    if (kind > 3.5) {
        let d = orbWay(b);
        return mix(b, d * orb(d, t) + vec3<f32>(0.0, 0.03, 0.0), k);
    }
    return b;
}
// What the bend does to a direction, and to the way a surface faces.
fn bentAlong(b: vec3<f32>, v: vec3<f32>) -> vec3<f32> { return (bend(b + v * 0.004) - bend(b)) / 0.004; }
fn bentNormal(b: vec3<f32>, n: vec3<f32>) -> vec3<f32> {
    if (frame.warp.x <= 0.0 && frame.warp.y == 0.0) { return n; }
    let size = max(length(n), 1e-4);
    let u = n / size;
    let s = normalize(cross(u, select(vec3<f32>(0.0, 1.0, 0.0), vec3<f32>(1.0, 0.0, 0.0), abs(u.y) > 0.8)));
    let m = cross(bentAlong(b, s), bentAlong(b, cross(u, s)));
    return m / max(length(m), 1e-9) * size;
}
fn posed(local: vec3<f32>) -> vec3<f32> { return bend(stood(local)); }
fn placed(p: vec3<f32>) -> vec3<f32> {
    let at = mix(frame.placeA, frame.placeB, frame.gate.w);
    return p * at.w + at.xyz;
}
fn placeScale() -> f32 { return mix(frame.placeA.w, frame.placeB.w, frame.gate.w); }

// The order the head comes apart in, 0 last to 1 first, by what is taking it.
fn frontKey(local: vec3<f32>, grain: f32) -> f32 {
    let kind = frame.gate.x;
    let cloud = noise(local * 7.0) * 0.6 + noise(local * 17.0) * 0.4;
    let up = clamp(local.y + 0.5, 0.0, 1.0);
    let n = cloud * 0.75 + grain * 0.25;
    // It tears along the way it is being drawn, so what is left is ribbons.
    if (kind < 0.5) {
        let a = local.y * 3.0;
        let q = vec2<f32>(local.x * cos(a) - local.z * sin(a), local.x * sin(a) + local.z * cos(a));
        let strip = noise(vec3<f32>(q.x * 12.0, local.y * 2.5, q.y * 12.0)) * 0.7 + noise(vec3<f32>(q.x * 34.0, local.y * 5.0, q.y * 34.0)) * 0.3;
        return clamp(up * 0.35 + strip * 0.5 + grain * 0.15, 0.0, 1.0);
    }
    if (kind < 1.5) {
        let c = local.y * frame.warp.z - local.x * frame.warp.w;
        let strip = noise(vec3<f32>(c * 16.0, dot(local.xy, frame.warp.zw) * 1.8, local.z * 9.0)) * 0.7 + noise(vec3<f32>(c * 48.0, local.x * 3.0, local.z * 24.0)) * 0.3;
        return clamp(clamp(dot(local.xy, frame.warp.zw) / 0.74 + 0.5, 0.0, 1.0) * 0.4 + strip * 0.45 + grain * 0.15, 0.0, 1.0);
    }
    if (kind > 3.5) { return n; }
    // Water: the rim of the pool runs off first, and gathers in last.
    let lane = noise(vec3<f32>(local.x * 19.0, local.y * 1.6, local.z * 19.0));
    return (1.0 - up) * 0.25 + lane * 0.45 + grain * 0.3;
}
fn held(hold: f32, key: f32, soft: f32) -> f32 {
    return ramp(0.0, soft, hold * (1.0 + soft) - key);
}
// How firmly this part of the head is held, 1 fast to 0 free.
fn gateOf(local: vec3<f32>, world: vec3<f32>, grain: f32, hold: f32) -> f32 {
    if (abs(frame.gate.x - 3.0) < 0.5) {
        // Rising out of the sea: whatever is above the water is head.
        return ramp(-0.012, 0.05, world.y - swell(world.xz, frame.camera.w) - grain * 0.03) * step(0.001, hold);
    }
    return held(hold, frontKey(local, grain), 0.12);
}

fn swell(p: vec2<f32>, t: f32) -> f32 {
    var h = sin(p.x * 1.7 + t * 0.9 + sin(p.y * 1.1)) * 0.5;
    h += sin(p.y * 2.9 - t * 1.3 + p.x * 0.8) * 0.32;
    h += sin((p.x * 0.8 + p.y) * 5.3 + t * 2.1) * 0.14;
    h += sin((p.x - p.y * 0.6) * 9.1 - t * 2.9) * 0.07;
    // Rings run out from the head where it stands in the water.
    let d = length(p - frame.placeA.xz);
    h += sin(d * 17.0 - t * 5.0) * 0.5 * exp(-d * 2.4) * ramp(0.12, 0.3, d);
    return frame.sea.x + h * 0.05 * frame.sea.y;
}
fn swellNormal(p: vec2<f32>, t: f32) -> vec3<f32> {
    let e = 0.02;
    let h = swell(p, t);
    return normalize(vec3<f32>(h - swell(p + vec2(e, 0.0), t), e, h - swell(p + vec2(0.0, e), t)));
}

// How loud the voice was as many moments ago as it takes to travel this far.
fn voiceAt(distance: f32) -> f32 {
    let k = clamp(distance * 16.0, 0.0, 14.999);
    let i = u32(k);
    var v = array<vec4<f32>, 4>(frame.voice0, frame.voice1, frame.voice2, frame.voice3);
    let a = v[i / 4u][i % 4u];
    let b = v[(i + 1u) / 4u][(i + 1u) % 4u];
    return mix(a, b, fract(k));
}

// Hair cropped to a few millimetres: x patches, y grain, z single hairs, each
// lying back from the brow.
fn combed(p: vec3<f32>) -> vec3<f32> {
    let q = p - vec3<f32>(0.0, 0.15, -0.10);
    let a = atan2(q.x, q.y + 0.03);
    return vec3<f32>(noise(p * 22.0), noise(vec3<f32>(a * 70.0, q.z * 40.0, q.y * 30.0)), noise(vec3<f32>(a * 190.0, q.z * 75.0, q.y * 60.0)));
}
// Behind the hairline: 0 on the face, 1 over the scalp. It thins out rather
// than stopping.
fn scalp(p: vec3<f32>, comb: vec3<f32>) -> f32 {
    let x = abs(p.x);
    let line = 0.196 + 0.80 * p.z - 0.075 * ramp(0.07, 0.17, x);
    let ragged = (comb.y - 0.5) * 0.045 + (comb.z - 0.5) * 0.035;
    return ramp(-0.005, 0.060, p.y - line + ragged) * ramp(-0.02, 0.10, p.y + ragged);
}
// Eyebrows: a tapering arc over each eye, made of the same strands.
fn brow(p: vec3<f32>) -> f32 {
    let u = (abs(p.x) - 0.036) / 0.112;   // 0 by the nose, 1 at the tail
    let arc = 0.2275 + 0.024 * u - 0.012 * u * u * u;
    let wide = 0.0105 * mix(1.0, 0.40, clamp(u, 0.0, 1.0));
    let hairs = noise(vec3<f32>(p.x * 420.0 + p.y * 300.0 * sign(p.x), p.y * 90.0, 2.0));
    let off = abs(p.y - arc) + (hairs - 0.5) * 0.004;
    return ramp(wide * 1.25, wide * 0.45, off) * ramp(-0.06, 0.10, u) * ramp(1.06, 0.86, u) * ramp(0.05, 0.12, p.z);
}
// Light along a hair rather than off a surface: a band that slides as it turns.
fn band(n: vec3<f32>, toLight: vec3<f32>, toEye: vec3<f32>, shift: f32) -> f32 {
    let back = vec3<f32>(0.0, 0.25, -1.0);
    let along = normalize(back - n * dot(back, n) + n * shift);
    let d = dot(along, normalize(toLight + toEye));
    return pow(max(1.0 - d * d, 0.0), 22.0);
}

struct Fullscreen { @builtin(position) clip: vec4<f32>, @location(0) uv: vec2<f32> }
fn fullscreen(vertex: u32) -> Fullscreen {
    var out: Fullscreen;
    let p = vec2<f32>(f32((vertex << 1u) & 2u), f32(vertex & 2u));
    out.clip = vec4<f32>(p * 2.0 - 1.0, 0.0, 1.0);
    out.uv = vec2<f32>(p.x, 1.0 - p.y);
    return out;
}
