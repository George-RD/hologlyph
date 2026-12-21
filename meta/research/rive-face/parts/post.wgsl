// Glow, sky and grade.
@group(0) @binding(1) var source: texture_2d<f32>;
@group(0) @binding(2) var glow: texture_2d<f32>;
@group(0) @binding(3) var smooth_: sampler;

@vertex
fn vsPost(@builtin(vertex_index) vertex: u32) -> Fullscreen { return fullscreen(vertex); }

@fragment
fn fsDown(in: Fullscreen) -> @location(0) vec4<f32> {
    let o = 1.0 / vec2<f32>(textureDimensions(source));
    var c = textureSampleLevel(source, smooth_, in.uv, 0.0).rgb * 0.5;
    c += textureSampleLevel(source, smooth_, in.uv + o * vec2(1.0, 1.0), 0.0).rgb * 0.125;
    c += textureSampleLevel(source, smooth_, in.uv + o * vec2(-1.0, 1.0), 0.0).rgb * 0.125;
    c += textureSampleLevel(source, smooth_, in.uv + o * vec2(1.0, -1.0), 0.0).rgb * 0.125;
    c += textureSampleLevel(source, smooth_, in.uv + o * vec2(-1.0, -1.0), 0.0).rgb * 0.125;
    return vec4<f32>(min(c, vec3<f32>(24.0)), 1.0);
}
@fragment
fn fsUp(in: Fullscreen) -> @location(0) vec4<f32> {
    let o = 1.0 / vec2<f32>(textureDimensions(source));
    var c = textureSampleLevel(source, smooth_, in.uv + o * vec2(1.0, 0.0), 0.0).rgb;
    c += textureSampleLevel(source, smooth_, in.uv + o * vec2(-1.0, 0.0), 0.0).rgb;
    c += textureSampleLevel(source, smooth_, in.uv + o * vec2(0.0, 1.0), 0.0).rgb;
    c += textureSampleLevel(source, smooth_, in.uv + o * vec2(0.0, -1.0), 0.0).rgb;
    return vec4<f32>(c * 0.25 * 0.85, 1.0);
}

fn sky(uv: vec2<f32>) -> vec3<f32> {
    let t = frame.camera.w;
    let aspect = frame.view.x / frame.view.y;
    let p = vec2<f32>((uv.x - 0.5) * aspect, 0.5 - uv.y);
    let d = length(p - vec2<f32>(0.0, 0.08));
    let tint = frame.tint.rgb;
    var c = mix(vec3<f32>(0.012, 0.017, 0.030), vec3<f32>(0.002, 0.003, 0.007), ramp(0.0, 0.95, d));
    c += tint * 0.030 * exp(-d * d * 5.0);
    // Cloud: heavy in the storm, barely there otherwise.
    let q = vec3<f32>(p * vec2<f32>(1.6, 2.6) + vec2<f32>(t * 0.05, 0.0), t * 0.07);
    let bank = noise(q * 1.7) * 0.5 + noise(q * 3.9 + 5.0) * 0.3 + noise(q * 8.3) * 0.2;
    let storm = frame.force.y;
    let cloud = ramp(0.35, 0.85, bank) * (0.35 + ramp(-0.1, 0.5, p.y));
    c += tint * cloud * (0.012 + storm * 0.05);
    let lit = exp(-pow(length(p - vec2<f32>(frame.bolt.x * 0.35, 0.42)) * 1.7, 2.0));
    c += vec3<f32>(0.42, 0.48, 0.85) * frame.bolt.w * (cloud * 0.9 + 0.06) * lit;
    // A low light on the horizon while there is a sea.
    let water = frame.force.z;
    if (water > 0.001) {
        let eye = frame.viewProj * vec4<f32>(frame.camera.x, frame.camera.y, frame.camera.z - 60.0, 1.0);
        let y = eye.y / eye.w * 0.5;
        c += tint * water * (0.16 * exp(-abs(p.y - y) * 17.0) + 0.05 * exp(-abs(p.y - y) * 4.0)) * exp(-p.x * p.x * 1.2);
    }
    return c;
}
fn film(x: vec3<f32>) -> vec3<f32> {
    return clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), vec3<f32>(0.0), vec3<f32>(1.0));
}
@fragment
fn fsGrade(in: Fullscreen) -> @location(0) vec4<f32> {
    // A touch of lens: red and blue part company at the corners.
    let off = (in.uv - 0.5) * dot(in.uv - 0.5, in.uv - 0.5) * 0.006;
    let mid = textureSampleLevel(source, smooth_, in.uv, 0.0);
    let scene = vec3<f32>(textureSampleLevel(source, smooth_, in.uv + off, 0.0).r, mid.g, textureSampleLevel(source, smooth_, in.uv - off, 0.0).b);
    let halo = textureSampleLevel(glow, smooth_, in.uv, 0.0).rgb;
    let clear = frame.view.w;
    let a = clamp(mid.a, 0.0, 1.0);
    let back = sky(in.uv) * (1.0 - clear);
    var c = scene + halo * 0.06 + back * (1.0 - a);
    let v = in.uv - 0.5;
    c *= 1.0 - dot(v, v) * 0.75 * (1.0 - clear);
    c = film(c * frame.view.z);
    c = pow(c, vec3<f32>(1.0 / 2.2));
    // A little more depth in the shadows.
    c = mix(c, c * c * (3.0 - 2.0 * c), 0.45);
    let grain = hash3(vec3<f32>(in.clip.xy, fract(frame.camera.w) * 61.0)) - 0.5;
    c += grain * 0.022 * (1.0 - clear);
    // Over a page, only what is lit or solid covers what is behind.
    let cover = mix(1.0, clamp(max(a, max(c.r, max(c.g, c.b)) * 0.9), 0.0, 1.0), clear);
    return vec4<f32>(max(c, vec3<f32>(0.0)), cover);
}
