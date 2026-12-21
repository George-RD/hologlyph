// One step of the letters' physics, a texel to a letter.
@group(0) @binding(3) var positions: texture_2d<f32>;
@group(0) @binding(4) var velocities: texture_2d<f32>;
@group(0) @binding(5) var rowsOf: texture_2d<f32>;
@group(0) @binding(6) var glyphsOf: texture_2d<f32>;

struct Step { @location(0) position: vec4<f32>, @location(1) velocity: vec4<f32> }

@vertex
fn vsSim(@builtin(vertex_index) vertex: u32) -> Fullscreen { return fullscreen(vertex); }

// A swirling flow with no sources or sinks, so nothing bunches up in it.
fn eddies(p: vec3<f32>, t: f32) -> vec3<f32> {
    var v = vec3<f32>(0.0);
    var q = p * 2.3;
    var a = 1.0;
    for (var i = 0; i < 3; i++) {
        v += a * vec3<f32>(sin(q.z + t) + cos(q.y - t * 0.7), sin(q.x + t * 0.8) + cos(q.z + t * 0.5), sin(q.y - t) + cos(q.x + t * 0.6));
        q = vec3<f32>(q.y * 1.6 + q.z * 1.1, q.z * 1.6 - q.x * 1.1, q.x * 1.6 + q.y * 0.9) + 3.7;
        a *= 0.55;
    }
    return v * 0.5;
}

// Where the funnel's middle is at this height, and how fast the air turns.
fn axisAt(y: f32, t: f32) -> vec2<f32> {
    let up = clamp((y + 0.66) / 1.45, 0.0, 1.0);
    return vec2<f32>(sin(up * 3.1 + t * 1.5) * 0.13 + sin(t * 0.7) * 0.08, cos(up * 2.6 + t * 1.2) * 0.1) * (0.35 + up);
}
fn whirl(p: vec3<f32>, t: f32, grain: f32) -> vec3<f32> {
    // xz: offset from the axis, y: radians a second.
    let off = p.xz - axisAt(p.y, t);
    return vec3<f32>(off.x, (1.7 + 0.9 * grain) / (length(off) + 0.085), off.y);
}

fn seaSeat(i: u32) -> vec2<f32> {
    let a = hash(i * 3u + 1u);
    let b = hash(i * 3u + 2u);
    // Nearer water gets more letters; the far water is thin and low.
    return vec2<f32>((a - 0.5) * (4.2 + b * 6.0), 1.75 - pow(b, 1.35) * 7.0);
}

fn formSeat(kind: f32, i: u32, body: vec3<f32>, t: f32) -> vec3<f32> {
    let r0 = hash(i * 5u + 11u);
    let r1 = hash(i * 5u + 12u);
    let r2 = hash(i * 5u + 13u);
    if (kind < 0.5) {
        // Listening: a sphere whose skin answers the sound.
        let y = 1.0 - 2.0 * (f32(i) + 0.5) / frame.counts.x;
        let turn = f32(i) * 2.39996 + t * 0.25;
        let ring = sqrt(max(1.0 - y * y, 0.0));
        let d = vec3<f32>(ring * cos(turn), y, ring * sin(turn));
        let level = frame.form.w;
        let shape = noise(d * 2.6 + vec3<f32>(0.0, t * 1.1, t * 0.6)) - 0.5;
        let fine = sin(y * 26.0 - t * 9.0) * 0.5 + 0.5;
        var r = 0.36 + shape * (0.1 + level * 0.3) + fine * level * 0.05;
        if (r2 > 0.86) { r = r * (1.12 + r0 * 0.5); }
        if (r2 < 0.22) { r = r * (0.35 + r0 * 0.5); }
        return d * r + vec3<f32>(0.0, 0.03, 0.0);
    }
    if (kind < 1.5) {
        // Thinking: a galaxy of letters turning about one bright idea.
        let core = step(r2, 0.16);
        let r = 0.12 + 0.40 * pow(-log(1.0 - r0 * 0.985), 0.8);
        let arm = floor(r1 * 3.0) * (2.0 * PI / 3.0);
        let spread = (hash(i * 5u + 14u) - 0.5) + (hash(i * 5u + 15u) - 0.5);
        let a = arm + log(r + 0.05) * 2.1 + spread * (1.25 - r * 0.3) - t * 0.32 - (t - 16.0) * 0.07 / (r + 0.3);
        let lift = (hash(i * 5u + 16u) - 0.5) * 0.09 * exp(-r * 1.5);
        var p = vec3<f32>(cos(a) * r, lift, sin(a) * r);
        if (core > 0.5) {
            // The idea at the middle: a small bright ball.
            let z = 1.0 - 2.0 * r1;
            let b = hash(i * 5u + 14u) * 2.0 * PI + t * 0.9;
            p = vec3<f32>(sqrt(1.0 - z * z) * cos(b), z, sqrt(1.0 - z * z) * sin(b)) * 0.11 * pow(r0, 0.8);
        }
        let c = cos(0.62); let s = sin(0.62);
        let q = vec3<f32>(p.x, c * p.y - s * p.z * -1.0, c * p.z - s * p.y);
        return vec3<f32>(q.x * 0.97 - q.y * 0.24, q.y * 0.97 + q.x * 0.24, q.z) + vec3<f32>(0.0, 0.04, 0.0);
    }
    // Leaving for somewhere else: a braided stream from one place to the other.
    let from_ = body * frame.placeA.w + frame.placeA.xyz;
    let to_ = body * frame.placeB.w + frame.placeB.xyz;
    let own = clamp((frame.stream.x * (1.0 + frame.stream.y) - r0 * frame.stream.y), 0.0, 1.0);
    let s = own * own * (3.0 - 2.0 * own);
    let rise = vec3<f32>(0.0, 0.62, 0.25) * frame.form.z * min(distance(frame.placeA.xyz, frame.placeB.xyz) / 1.35, 1.0);
    let line = mix(from_, to_, s) + rise * sin(s * PI);
    let tight = sin(s * PI);
    let mid = mix(frame.placeA.xyz, frame.placeB.xyz, s) + rise * sin(s * PI);
    let strand = floor(r1 * 3.0) * 2.0944 + s * 11.0;
    let braid = vec3<f32>(0.0, cos(strand), sin(strand)) * frame.stream.z + (vec3<f32>(r1, r2, hash(i * 5u + 14u)) - 0.5) * 0.07;
    return mix(line, mid + braid, ramp(0.0, 0.75, tight));
}

@fragment
fn fsSim(in: Fullscreen) -> Step {
    let cell = vec2<i32>(in.clip.xy);
    let i = u32(cell.y) * u32(frame.counts.z) + u32(cell.x);
    let was = textureLoad(positions, cell, 0);
    let going = textureLoad(velocities, cell, 0);
    let seat = seatOf(textureLoad(rowsOf, cell, 0), textureLoad(glyphsOf, cell, 0));
    let t = frame.camera.w;
    let dt = frame.params.z;
    let grain = hash(i);
    let grain2 = hash(i + 77777u);
    let body = posed(seat.local);
    let home = placed(body);
    let at0 = mix(frame.placeA, frame.placeB, frame.gate.w);
    let c = at0.xyz;
    let size = at0.w;
    let grip = gateOf(seat.local, home, grain, frame.gate.y);

    var p = was.xyz;
    var lock = was.w;
    var v = going.xyz;
    let spot = seaSeat(i);
    if (frame.params.w > 0.5) {
        p = select(vec3<f32>(spot.x, swell(spot, t), spot.y), home, grip > 0.99);
        lock = step(0.99, grip);
        v = vec3<f32>(0.0);
    }

    // The turning of a storm is done exactly, about its axis: stepping along
    // the tangent instead would fling every letter outwards. It is added to
    // the speed that is kept only so that streaks show it.
    let swirling = frame.force.y * (1.0 - grip);
    if (frame.params.w < 0.5) {
        let o = whirl((p - c) / size, t - dt, grain2);
        v -= vec3<f32>(-o.z, 0.0, o.x) * o.y * swirling * size;
    }

    // What the air is doing here, and how hard it holds a letter.
    var pull = vec3<f32>(0.0);
    var drag = 0.6;
    let wind = frame.force.x;
    let storm = frame.force.y;
    let water = frame.force.z;
    let form = frame.force.w;

    if (wind > 0.001) {
        let gust = 0.95 + 0.25 * sin(t * 2.6 + p.y * 2.0 - p.x * 1.5) * sin(t * 1.1 + p.z);
        // The stream lifts, curls over and comes round again, as gusts do.
        let lift = vec3<f32>(1.0, 0.30 * sin(p.x * 1.6 - t * 1.5 + grain * 2.2) + p.y * 0.35, 0.3 * cos(p.x * 1.7 + t + grain2 * 3.0));
        let air = lift * frame.sea.w * gust * (0.6 + grain * 0.8) + eddies(p * 1.3 + vec3<f32>(-t * 0.8, 0.0, 0.0), t * 0.9) * 0.4;
        let k = wind * (2.2 + grain2 * 3.5);
        // Gusts gather what they carry into ribbons that wind about each other.
        let ribbon = floor(hash(i + 1717u) * 7.0);
        let turnR = p.x * 2.3 - t * 2.4 + ribbon * 0.9;
        let middle = vec2<f32>((ribbon - 3.0) * 0.12 + 0.17 * sin(turnR) + 0.10, 0.22 * cos(turnR * 0.9 + ribbon));
        let loose = 0.015 + 0.09 * grain * grain * grain;
        let gap = middle + (vec2<f32>(hash(i + 31u), hash(i + 32u)) - 0.5) * loose * 2.0 - (p.yz - c.yz) / size;
        pull += vec3<f32>(0.0, gap) * size * 34.0 * wind * ramp(-0.35, 0.7, (p.x - c.x) / size);
        pull += air * k;
        drag += k;
    }
    if (storm > 0.001) {
        let q = (p - c) / size;
        let h = (q.y + 0.66) / 1.45;
        let up = clamp(h, 0.0, 1.0);
        let off = q.xz - axisAt(q.y, t);
        let r = max(length(off), 0.02);
        let out = off / r;
        // Strands wound round the funnel, and letters filling it between them.
        let strand = sin(atan2(off.y, off.x) * 2.0 + h * 9.0 + t * 5.0);
        let layer = 0.25 + 1.0 * pow(grain, 0.6) + strand * 0.22;
        let skirt = 0.34 * exp(-max(h, 0.0) * 13.0) * hash(i + 4242u);
        let wall = (0.022 + 0.13 * up + 0.44 * pow(up, 3.0)) * layer + skirt;
        let high = ramp(0.82, 1.05, h);
        let far = ramp(wall + 0.25, wall + 0.75, r);
        var air = vec3<f32>(0.0);
        air += vec3<f32>(out.x, 0.0, out.y) * (clamp((wall - r) * 9.0, -2.8, 2.8) * (1.0 - high) + high * clamp((0.35 + 0.95 * grain - r) * 2.5, -1.5, 1.5));
        // Each letter has its own height in the storm and circles there, bobbing;
        // most of them low, where the funnel is narrow and has to look dense.
        let own = pow(grain2, 0.8) * 1.02;
        let climb = fract(own + t * 0.045 * (0.5 + grain));
        air.y = clamp((climb - h) * 3.0, -2.6, 1.7) + sin(t * 2.0 + grain * 40.0) * 0.12;
        air += eddies(q * 1.9, t * 1.7) * (0.16 + high * 0.25);
        let k = storm * (4.0 + 5.0 * grain);
        pull += air * size * k;
        drag += k;
    }
    if (water > 0.001) {
        // Falling, then floating. The sea draws in under a head about to rise.
        var at = spot;
        let near = select(0.0, ramp(-0.62, -0.04, home.y - frame.sea.x), frame.gate.x > 2.5 && frame.gate.y > 0.0);
        let edge = placed(posed(seat.local * vec3<f32>(1.06, 1.0, 1.06)));
        at = mix(spot + vec2<f32>(sin(t * 0.3 + spot.y), cos(t * 0.23 + spot.x)) * 0.06, edge.xz, near * near);
        let surface = swell(p.xz, t);
        let under = ramp(0.03, -0.015, p.y - surface);
        let k = water;
        pull += vec3<f32>(0.0, -3.4, 0.0) * k * (1.0 - under);
        // Underwater: buoyancy, and the spread of a splash.
        pull += vec3<f32>(0.0, (surface - p.y) * 130.0, 0.0) * k * under;
        let run = (at - p.xz) * (2.0 + near * 7.0);
        let speed = max(length(run), 1e-4);
        let flow = run / speed * min(speed, 3.2 + near * 2.0);
        pull += vec3<f32>(flow.x, 0.0, flow.y) * k * (under * 3.2 + 0.05);
        pull += eddies(vec3<f32>(p.x, t * 0.3, p.z) * 1.4, t * 0.5) * vec3<f32>(0.3, 0.0, 0.3) * k * under;
        drag += k * (0.25 + under * 3.4);
    }
    if (form > 0.001) {
        var goal = formSeat(frame.form.x, i, body, t);
        if (frame.form.x < 1.5) {
            goal = mix(goal, formSeat(frame.form.y, i, body, t), ramp(grain * 0.5, 0.5 + grain * 0.5, frame.form.z)) * size + c;
        }
        let k = form * (3.0 + 3.0 * grain) * select(1.0, 2.6, frame.form.x > 1.5);
        let want = (goal - p) * 5.5;
        let speed = max(length(want), 1e-4);
        pull += (want / speed * min(speed, 5.5) + eddies(p * 2.0, t) * 0.05) * k;
        drag += k;
    }

    // Coming home: whatever else is going on, the face wins as the front passes.
    if (grip > 0.0) {
        let want = (home - p) * 10.0;
        let speed = max(length(want), 1e-4);
        let k = grip * grip * 16.0;
        pull += want / speed * min(speed, 6.0) * k;
        drag += k;
    }
    // Implicit in the drag, so a stiff wind cannot blow the step up.
    v = (v + pull * dt) / (1.0 + drag * dt);
    p += v * dt;
    if (swirling > 0.001) {
        let o = whirl((p - c) / size, t, grain2);
        let a = o.y * dt * swirling;
        let r = vec2<f32>(o.x * cos(a) - o.z * sin(a), o.x * sin(a) + o.z * cos(a));
        p += vec3<f32>(r.x - o.x, 0.0, r.y - o.z) * size;
        v += vec3<f32>(-r.y, 0.0, r.x) * o.y * swirling * size;
    }

    if (grip > 0.985) {
        lock = min(lock + dt * 4.0, 1.0);
        p = mix(p, home, 1.0 - exp(-dt * 26.0 * lock));
    } else {
        lock = max(lock - dt * 9.0, 0.0);
    }
    if (lock >= 1.0) {
        v = vec3<f32>(0.0);
        p = home;
    }
    // Nothing comes back from being lost.
    if (!(dot(p, p) < 900.0)) { p = home; v = vec3<f32>(0.0); }
    return Step(vec4<f32>(p, lock), vec4<f32>(v, grip));
}
