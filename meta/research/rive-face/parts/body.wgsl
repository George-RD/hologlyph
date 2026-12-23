// The glass the letters lie in, and the eyes behind it.
struct Glass {
    @builtin(position) clip: vec4<f32>,
    @location(0) local: vec3<f32>,
    @location(1) world: vec3<f32>,
    @location(2) normal: vec3<f32>,
    @location(3) shade: vec4<f32>, // open to the sky, sight of the lamp, how far into the lips, how near the lashes
}
@vertex
fn vsBody(@location(0) position: vec3<f32>, @location(1) normal: vec3<f32>, @location(2) shade: vec4<f32>) -> Glass {
    var out: Glass;
    out.local = position;
    out.shade = shade;
    out.world = placed(posed(position));
    out.normal = bentNormal(stood(position), turned(normal, neck(position.y)));
    out.clip = frame.viewProj * vec4<f32>(out.world, 1.0);
    return out;
}

fn film(x: f32) -> vec3<f32> { return 0.5 + 0.5 * cos(6.2832 * (x + vec3<f32>(0.0, 0.33, 0.62))); }

// Teeth and tongue: a smoky glass for their letters to lie on. Light reaches
// them only between the lips, so it is the bite that shows.
fn mouthGlass(in: Glass, toEye: vec3<f32>, plain: f32) -> vec3<f32> {
    var n = normalize(in.normal);
    let light = normalize(vec3<f32>(-0.45, 0.45, 0.75));
    let wrap = clamp((dot(n, light) + 0.4) / 1.4, 0.0, 1.0);
    let gloss = pow(max(dot(n, normalize(light + toEye)), 0.0), 46.0);
    let lit = in.shade.x * in.shade.y * (1.0 - 0.6 * frame.within.x) * plain;
    let tooth = vec3<f32>(0.150, 0.168, 0.196) * (0.15 + wrap * wrap) + vec3<f32>(0.16, 0.18, 0.21) * gloss;
    let tongue = vec3<f32>(0.046, 0.022, 0.036) * (0.2 + wrap) + vec3<f32>(0.07, 0.06, 0.07) * gloss;
    // Where one tooth meets the next: the glass only darkens there.
    let seam = mix(1.0 - 0.45 * in.shade.w, 1.0, in.shade.z);
    return vec3<f32>(0.004, 0.006, 0.011) + seam * mix(tooth, tongue, in.shade.z) * lit;
}

@fragment
fn fsBody(in: Glass, @builtin(front_facing) front: bool) -> @location(0) vec4<f32> {
    // Skin drawn out too thin is gone, and its letters fly on without it. What
    // was always inside, behind the lids and lips, is never part of the sheet.
    let drawn = length(fwidth(in.world)) / max(length(fwidth(in.local)) * placeScale(), 1e-7);
    let away_ = ramp(0.04, 0.16, frame.warp.x);
    let sound = mix(1.0, ramp(3.4, 1.7, drawn) * ramp(0.10, 0.35, in.shade.x) * ramp(0.7, 0.95, length(in.normal)), away_);
    // Water does not tear. What has drained is letters; what still stands is glass.
    let melting = melting();
    let own = stood(in.local);
    let still = pulled(own);
    let plain = features(own);
    let held_ = select(gateOf(in.local, in.world, 0.5, frame.gate.z) * sound,
frame.gate.z * mix(1.0, ramp(0.7, 0.95, length(in.normal)), away_ * (1.0 - plain)) * ramp(0.45, 0.85, still), melting);
    let hem = ramp(-0.49, -0.33, in.local.y);
    let solid = held_ * frame.counts.w;
    if (solid * hem < 0.06) { discard; }
    let toEye = normalize(frame.camera.xyz - in.world);
    var n = normalize(in.normal);
    // Drawn out, it is a thin sheet with two sides, not a head with an inside.
    let sheet = frame.warp.x > 0.02 && length(in.normal) > 0.8;
    let back = sheet && dot(n, toEye) < 0.0;
    if (back) { n = -n; }
    let facing = dot(n, toEye);
    let mouth = vec3<f32>(0.0, -0.025, 0.27);
    if (length(in.normal) < 0.3) { return vec4<f32>(mouthGlass(in, toEye, plain), 1.0) * solid; }
    if (!front && !sheet) {
        // In the mouth, or behind the lids.
        let deep = exp(-distance(in.local, mouth) * 9.0);
        return vec4<f32>(frame.tint.rgb * 0.004 * deep, 1.0) * solid;
    }
    let light = normalize(vec3<f32>(-0.55, 0.55, 0.62));
    let key = max(dot(n, light), 0.0);
    // Light wraps and warms at the turn, as it does in something translucent.
    let wrap = clamp((dot(n, light) + 0.35) / 1.35, 0.0, 1.0);
    let fill = max(dot(n, normalize(vec3<f32>(0.85, 0.05, 0.45))), 0.0);
    let gloss = pow(max(dot(n, normalize(light + toEye)), 0.0), 60.0);
    let sheen = pow(max(dot(n, normalize(light + toEye)), 0.0), 9.0);
    // The rim comes from above and beside, never from under the jaw.
    let fres = pow(1.0 - clamp(facing, 0.0, 1.0), 3.2) * ramp(-0.55, 0.25, n.y);
    // A drop has no hollows for shadow to sit in.
    let bare = select(0.0, 1.0 - plain, melting);
    let sky = mix(in.shade.x * in.shade.x, 1.0, bare);
    let sun = mix(in.shade.y * in.shade.y, 1.0, bare);
    let comb = combed(in.local);
    let hair = scalp(in.local, comb);
    var c = vec3<f32>(0.008, 0.014, 0.026) * (0.3 + 0.7 * sky);
    c += (vec3<f32>(0.020, 0.030, 0.052) * wrap * wrap * sky + vec3<f32>(0.046, 0.050, 0.058) * key * mix(0.08, 1.0, sun)) * (1.0 - hair * 0.8);
    c += vec3<f32>(0.008, 0.022, 0.045) * fill * sky;
    c += (vec3<f32>(0.045, 0.052, 0.066) * sheen + vec3<f32>(0.24, 0.26, 0.29) * gloss) * (1.0 - bare) * sun * (1.0 - hair * 0.85);
    // Lips: a deeper glass, and wetter.
    let red = ramp(0.485, 0.545, in.shade.z) * plain;
    c = mix(c, c * vec3<f32>(0.92, 0.62, 0.72) + vec3<f32>(0.022, 0.010, 0.018) * (0.25 + wrap) * sky, red);
    c += vec3<f32>(0.26, 0.24, 0.27) * pow(max(dot(n, normalize(light + toEye)), 0.0), 34.0) * red * sun;
    // Hair: dark, with light running along it in two bands, one white and one
    // the colour of whatever the head is being.
    let eyeAt = select(frame.eyeL.xyz, frame.eyeR.xyz, in.local.x > 0.0);
    let lid = length((in.local.xy - eyeAt.xy) * vec2<f32>(0.8, 1.25));
    // The socket holds some light, and closes to a lash line at the lid.
    c += vec3<f32>(0.050, 0.055, 0.080) * ramp(0.10, 0.045, lid) * step(0.1, in.local.z) * (0.35 + 0.65 * wrap) * plain;
    c = mix(c, vec3<f32>(0.004, 0.007, 0.014), 0.92 * brow(in.local) * plain);
    // Lashes: a dark line on the edge of the lid, smoke above it.
    c = mix(c, c * vec3<f32>(0.42, 0.34, 0.46), ramp(0.25, 0.85, in.shade.w) * plain);
    c = mix(c, vec3<f32>(0.002, 0.003, 0.007), ramp(0.80, 0.93, in.shade.w) * plain);
    let shift = (comb.y - 0.5) * 0.55 + (comb.z - 0.5) * 0.35;
    let lamp = normalize(vec3<f32>(-0.45, 0.75, 0.5));
    let strands = (0.25 + 0.75 * ramp(0.3, 0.8, comb.z)) * (0.35 + 0.65 * ramp(0.25, 0.75, comb.y)) * (0.45 + 0.55 * ramp(0.25, 0.7, comb.x));
    c += hair * strands * sky * (vec3<f32>(0.62, 0.72, 0.86) * band(n, lamp, toEye, shift) * 0.55
        + frame.tint.rgb * band(n, lamp, toEye, shift - 0.45) * 0.30 + vec3<f32>(0.016, 0.026, 0.045));
    c += mix(vec3<f32>(0.25, 0.5, 0.95), film(fres * 0.8 + n.y * 0.4 + in.local.x), 0.5) * fres * 0.42 * (0.25 + 0.75 * sky) * mix(1.0, 0.25 + strands, hair);
    // A rim light from behind on each side, so the head stands off the dark.
    c += frame.tint.rgb * pow(clamp(1.0 - facing, 0.0, 1.0), 5.0) * 0.4 * sky * ramp(-0.55, 0.25, n.y);
    // The voice, travelling out through the glass from the lips.
    let away = max(distance(in.local, mouth) - 0.05, 0.0);
    c += frame.tint.rgb * voiceAt(away * 1.7) * exp(-away * 5.0) * 0.045;
    c += frame.bolt.w * (1.0 - 0.85 * away_) * vec3<f32>(0.5, 0.55, 0.8) * (0.2 + 0.8 * max(dot(n, normalize(vec3<f32>(0.6, 0.5, 0.3))), 0.0));
    // Nostrils are holes, not highlights.
    c *= ramp(0.008, 0.03, distance(vec3<f32>(abs(in.local.x), in.local.yz), vec3<f32>(0.015, 0.069, 0.295))) * 0.9 * (1.0 - bare) + 0.1 + 0.9 * bare;
    // Past the lips it falls away into the dark, behind the teeth.
    let inside = ramp(0.8, 0.5, length(in.normal)) * (1.0 - bare);
    c = mix(c, vec3<f32>(0.004, 0.006, 0.012) + frame.tint.rgb * 0.003, inside);
    // It gives its light up to the letters as it goes.
    c *= (1.0 - 0.7 * select(ramp(0.12, 0.7, frame.warp.x), 1.0 - plain, melting)) * select(1.0, 0.35, back);
    let burn = solid * (1.0 - solid) * 4.0;
    c += frame.tint.rgb * burn * 0.10;
    let a = ramp(0.06, 0.6, solid) * hem;
    return vec4<f32>(c * a, a);
}

struct Ball {
    @builtin(position) clip: vec4<f32>,
    @location(0) local: vec3<f32>,
    @location(1) world: vec3<f32>,
    @location(2) dir: vec3<f32>,
}
@vertex
fn vsEye(@builtin(vertex_index) vertex: u32, @builtin(instance_index) which: u32) -> Ball {
    // A sphere from nothing but its vertex number: 24 slices of 16 stacks.
    let quad = vertex / 6u;
    var steps = array<vec2<u32>, 6>(vec2(0u, 0u), vec2(1u, 0u), vec2(1u, 1u), vec2(0u, 0u), vec2(1u, 1u), vec2(0u, 1u));
    let s = steps[vertex % 6u];
    let a = f32(quad % 24u + s.x) / 24.0 * 2.0 * PI;
    let b = f32(quad / 24u + s.y) / 16.0 * PI;
    var out: Ball;
    out.dir = vec3<f32>(sin(b) * cos(a), cos(b), sin(b) * sin(a));
    let eye = select(frame.eyeL, frame.eyeR, which == 1u);
    out.local = eye.xyz + out.dir * eye.w * 0.985;
    out.world = placed(posed(out.local));
    out.clip = frame.viewProj * vec4<f32>(out.world, 1.0);
    return out;
}
@fragment
fn fsEye(in: Ball) -> @location(0) vec4<f32> {
    let solid = gateOf(in.local, in.world, 0.5, frame.gate.z) * frame.counts.w * step(frame.warp.x, 0.12);
    if (solid < 0.06) { discard; }
    let d = normalize(in.dir);
    // Into the eye's own frame, so the iris is wherever it is looking.
    let cy = cos(-frame.gaze.x); let sy = sin(-frame.gaze.x);
    let cx = cos(frame.gaze.y); let sx = sin(frame.gaze.y);
    let q = vec3<f32>(cy * d.x + sy * d.z, d.y, -sy * d.x + cy * d.z);
    let g = vec3<f32>(q.x, cx * q.y - sx * q.z, sx * q.y + cx * q.z);
    let r = length(g.xy);
    let a = atan2(g.y, g.x);
    let iris = 0.45;
    let pupil = 0.19 + frame.gaze.w * 0.08;
    let n = turned(d, 1.0);
    let toEye = normalize(frame.camera.xyz - in.world);
    let light = normalize(vec3<f32>(-0.55, 0.55, 0.62));
    // The white: soft, shaded by the lids, never bright.
    let shade = 0.35 + 0.65 * ramp(0.75, -0.15, g.y);
    var c = vec3<f32>(0.42, 0.45, 0.50) * (0.25 + 0.75 * max(dot(n, light), 0.0)) * shade * (1.0 - 0.55 * ramp(0.55, 1.0, r));
    if (g.z > 0.0) {
        let k = clamp((r - pupil) / (iris - pupil), 0.0, 1.0);
        let fibres = noise(vec3<f32>(cos(a) * 9.0, sin(a) * 9.0, r * 5.0)) * 0.6 + noise(vec3<f32>(cos(a) * 26.0, sin(a) * 26.0, r * 7.0)) * 0.5;
        let glow = frame.tint.rgb * 0.34 + vec3<f32>(0.03, 0.12, 0.17);
        var i = glow * (0.18 + fibres * 1.0) * mix(1.0, 0.5, k) * frame.gaze.z * 0.8;
        i += vec3<f32>(0.75, 0.85, 0.8) * glow * exp(-k * 7.0) * 0.5 * frame.gaze.z;
        i *= 1.0 - ramp(0.5, 1.0, k) * 0.93;
        i = mix(vec3<f32>(0.004), i, ramp(pupil - 0.02, pupil + 0.025, r));
        c = mix(i * (0.55 + 0.45 * shade), c, ramp(iris - 0.025, iris + 0.03, r));
    }
    // The cornea: one window, one soft lamp.
    let h = normalize(light + toEye);
    let bulge = normalize(n + (n - toEye) * 0.25);
    c += vec3<f32>(1.0, 1.0, 1.05) * ramp(0.985, 0.994, dot(bulge, h)) * 2.0;
    c += vec3<f32>(0.4, 0.6, 0.9) * ramp(0.965, 0.99, dot(bulge, normalize(normalize(vec3<f32>(0.6, -0.1, 0.7)) + toEye))) * 0.25;
    let s = ramp(0.06, 0.6, solid);
    return vec4<f32>(c * s, s);
}

// Lightning: a jagged ribbon from the cloud to the ground, and two forks.
struct Arc { @builtin(position) clip: vec4<f32>, @location(0) across: f32, @location(1) power: f32 }
fn boltPoint(k: f32, fork: f32) -> vec3<f32> {
    let seed = frame.stream.w * 17.0 + fork * 5.0;
    let top = vec3<f32>(mix(frame.placeA.x, frame.bolt.x, 0.45) + fork * 0.12, 0.95, frame.bolt.z - 0.15);
    let foot = frame.bolt.xyz + vec3<f32>(fork * 0.32, fork * fork * 0.45, 0.0);
    var p = mix(top, foot, k);
    var a = 0.17;
    var f = 5.0;
    for (var i = 0; i < 4; i++) {
        let u = k * f;
        let i0 = floor(u);
        let m = fract(u);
        let n0 = vec2<f32>(hash3(vec3<f32>(i0, seed, f)), hash3(vec3<f32>(i0, seed + 9.0, f))) - 0.5;
        let n1 = vec2<f32>(hash3(vec3<f32>(i0 + 1.0, seed, f)), hash3(vec3<f32>(i0 + 1.0, seed + 9.0, f))) - 0.5;
        let o = mix(n0, n1, m) * a * (1.0 - fork * 0.0);
        p += vec3<f32>(o.x, 0.0, o.y);
        a *= 0.55;
        f *= 2.3;
    }
    return p;
}
@vertex
fn vsBolt(@builtin(vertex_index) vertex: u32, @builtin(instance_index) which: u32) -> Arc {
    let fork = f32(which % 3u);
    let kind = select(-fork, fork, fork < 1.5) * select(1.0, 0.5, fork > 1.5);
    let wide = which / 3u;
    var steps = array<vec2<f32>, 6>(vec2(0.0, -1.0), vec2(1.0, -1.0), vec2(1.0, 1.0), vec2(0.0, -1.0), vec2(1.0, 1.0), vec2(0.0, 1.0));
    let s = steps[vertex % 6u];
    let from_ = select(0.0, 0.3, which % 3u > 0u);
    let k = from_ + (f32(vertex / 6u) + s.x) / 72.0 * (1.0 - from_);
    let main = boltPoint(k, 0.0);
    let own = mix(main, boltPoint(k, kind), ramp(from_, 1.0, k));
    let next = mix(boltPoint(k + 0.012, 0.0), boltPoint(k + 0.012, kind), ramp(from_, 1.0, k + 0.012));
    let p = select(own, main, which % 3u == 0u);
    let q = select(next, boltPoint(k + 0.012, 0.0), which % 3u == 0u);
    let toEye = normalize(frame.camera.xyz - p);
    let side = normalize(cross(toEye, q - p + vec3<f32>(0.0, -1e-4, 0.0)));
    let width = select(0.0035, 0.045, wide == 1u) * select(1.0, 0.55, which % 3u > 0u);
    var out: Arc;
    out.clip = frame.viewProj * vec4<f32>(p + side * s.y * width, 1.0);
    out.across = s.y;
    out.power = select(9.0, 0.5, wide == 1u) * select(1.0, 0.45, which % 3u > 0u) * frame.bolt.w;
    return out;
}
@fragment
fn fsBolt(in: Arc) -> @location(0) vec4<f32> {
    let e = 1.0 - abs(in.across);
    return vec4<f32>(vec3<f32>(0.62, 0.7, 1.0) * in.power * e * e, 0.0);
}
