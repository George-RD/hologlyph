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
fn posed(local: vec3<f32>) -> vec3<f32> {
    let pivot = vec3<f32>(0.0, -0.2, -0.04);
    var p = turned(local - pivot, neck(local.y)) + pivot;
    // Breath lifts the chest and is gone by the jaw.
    let chest = 1.0 - ramp(-0.42, -0.2, local.y);
    return p + vec3<f32>(0.0, 0.004, 0.006) * frame.head.w * (chest + 0.35);
}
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
    if (kind < 0.5) { return up * 0.5 + n * 0.5; }                                  // storm: lifts from the crown
    if (kind < 1.5) { return clamp(local.x / 0.74 + 0.5, 0.0, 1.0) * 0.6 + n * 0.4; } // wind: the lee side peels
    // water: runs down in lanes
    let lane = noise(vec3<f32>(local.x * 19.0, local.y * 1.6, local.z * 19.0));
    return up * 0.62 + lane * 0.3 + grain * 0.08;
}
fn held(hold: f32, key: f32, soft: f32) -> f32 {
    return ramp(0.0, soft, hold * (1.0 + soft) - key);
}
// How firmly this part of the head is held, 1 fast to 0 free.
fn gateOf(local: vec3<f32>, world: vec3<f32>, grain: f32, hold: f32) -> f32 {
    if (frame.gate.x > 2.5) {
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

// Combed back from the hairline: long along the comb, fine across it.
// x: locks, y: strands, z: single hairs.
fn combed(p: vec3<f32>) -> vec3<f32> {
    let q = p - vec3<f32>(0.0, 0.15, -0.10);
    // The angle round the front-to-back axis tells one lock from the next.
    let a = atan2(q.x, q.y + 0.03) + 0.10 * sin(q.z * 8.0 + q.x * 5.0);
    return vec3<f32>(noise(vec3<f32>(a * 11.0, q.z * 1.8, 3.0)), noise(vec3<f32>(a * 44.0, q.z * 2.6, 9.0)), noise(vec3<f32>(a * 150.0, q.z * 4.0, 5.0)));
}
// Behind the hairline: 0 on the face, 1 over the scalp. The edge is made of
// strands, not cut with a knife.
fn scalp(p: vec3<f32>, comb: vec3<f32>) -> f32 {
    let line = 0.208 + 0.80 * p.z - 0.055 * ramp(0.05, 0.16, abs(p.x));
    let ragged = (comb.y - 0.5) * 0.05 + (comb.z - 0.5) * 0.03;
    return ramp(0.0, 0.055, p.y - line + ragged) * ramp(-0.14, 0.02, p.y + ragged);
}
// Eyebrows: a tapering arc over each eye, made of the same strands.
fn brow(p: vec3<f32>) -> f32 {
    let u = (abs(p.x) - 0.036) / 0.112;   // 0 by the nose, 1 at the tail
    let arc = 0.2335 + 0.030 * u - 0.028 * u * u * u;
    let wide = 0.0085 * mix(1.0, 0.35, clamp(u, 0.0, 1.0));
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
