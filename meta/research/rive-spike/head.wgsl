// The written glyph head, drawn as one instanced draw of letters.
// A port of hologlyph's GlyphSwarm (src/flow/swarm.ts) for the docked head:
// each glyph slides between two anchors of its row as the text drifts, and is
// lit by where its patch of surface faces.

struct Frame {
    viewProj: mat4x4<f32>,
    model: mat4x4<f32>,
    // xyz: camera position in world space.
    camera: vec4<f32>,
    // x: drift, y: glyph size, z: time, w: anchor texture width.
    params: vec4<f32>,
    ink: vec4<f32>,
    glow: vec4<f32>,
}

@group(0) @binding(0) var<uniform> frame: Frame;
// Anchors as the face moves: xyz and tone. Rewritten every frame.
@group(0) @binding(1) var anchors: texture_2d<f32>;
// Rest normals; their length carries the relief shade.
@group(0) @binding(2) var normals: texture_2d<f32>;
@group(0) @binding(3) var atlas: texture_2d<f32>;
@group(0) @binding(4) var atlasSampler: sampler;

struct VOut {
    @builtin(position) clip: vec4<f32>,
    @location(0) uv: vec2<f32>,
    @location(1) lit: f32,
    @location(2) glow: f32,
    @location(3) grain: f32,
}

fn texel(index: u32) -> vec2<i32> {
    let width = u32(frame.params.w);
    return vec2<i32>(i32(index % width), i32(index / width));
}

fn hash(n: u32) -> f32 {
    var x = n * 747796405u + 2891336453u;
    x = ((x >> ((x >> 28u) + 4u)) ^ x) * 277803737u;
    x = (x >> 22u) ^ x;
    return f32(x) / 4294967295.0;
}

@vertex
fn vs(
    @builtin(vertex_index) vertex: u32,
    @builtin(instance_index) instance: u32,
    @location(0) row: vec4<f32>,
    @location(1) glyph: vec4<f32>,
) -> VOut {
    var out: VOut;
    let first = u32(row.x);
    let count = row.y;
    let place = row.z;
    let rate = row.w;
    let spacing = glyph.x;
    let closed = glyph.y;
    let cell = glyph.z;
    let eye = glyph.w;

    // Which two anchors, and how far between them (body.ts `compose`).
    var a = first;
    var b = first;
    var t = 0.0;
    var fade = 1.0;
    if (eye >= 0.0) {
        a = u32(eye);
        b = a;
    } else {
        let phase = -(frame.params.x * rate) / spacing;
        var f = place + phase;
        f = f - floor(f / count) * count;
        var i0 = floor(f);
        t = f - i0;
        if (i0 >= count) {
            i0 = 0.0;
            t = 0.0;
        }
        if (closed < 0.5 && i0 == count - 1.0) {
            fade = abs(1.0 - 2.0 * t);
            t = select(1.0, 0.0, t < 0.5);
        }
        let n = u32(count);
        a = first + u32(i0);
        b = first + (u32(i0) + 1u) % n;
    }
    let pa = textureLoad(anchors, texel(a), 0);
    let pb = textureLoad(anchors, texel(b), 0);
    let na = textureLoad(normals, texel(a), 0).xyz;
    let nb = textureLoad(normals, texel(b), 0).xyz;
    let local = mix(pa, pb, t);
    let tone = local.w * fade;
    let shaded = mix(na, nb, t);
    let relief = length(shaded);

    let world = (frame.model * vec4<f32>(local.xyz, 1.0)).xyz;
    let normal = normalize((frame.model * vec4<f32>(shaded, 0.0)).xyz);
    let toEye = normalize(frame.camera.xyz - world);
    let facing = dot(normal, toEye);

    // The same light as the web head: a key from the upper left, a sky from
    // above, a rim at the silhouette.
    let key = max(dot(normal, normalize(vec3<f32>(-0.68, 0.5, 0.53))), 0.0);
    let sky = normal.y * 0.5 + 0.5;
    let rim = pow(1.0 - abs(facing), 3.0);
    let lit = pow(key, 1.25) * 0.6 + sky * 0.26 + 0.14 + rim * 0.3;
    let seen = smoothstep(0.04, 0.4, facing) * (sqrt(clamp(facing, 0.0, 1.0)) * 0.6 + 0.4);
    let accent = clamp(tone - 1.0, 0.0, 1.0);
    let presence = clamp(tone, 0.0, 1.0);
    let fine = 1.0 - accent * 0.4;
    let edge = frame.params.y * (clamp(lit, 0.0, 1.0) * 0.2 + 0.85) * fine;

    // A quad facing the camera, standing just proud of its surface.
    var corners = array<vec2<f32>, 6>(
        vec2(-0.5, -0.5), vec2(0.5, -0.5), vec2(0.5, 0.5),
        vec2(-0.5, -0.5), vec2(0.5, 0.5), vec2(-0.5, 0.5));
    let corner = corners[vertex];
    let right = normalize(cross(vec3<f32>(0.0, 1.0, 0.0), toEye));
    let up = cross(toEye, right);
    let centre = world + toEye * edge * 0.4;
    let position = centre + (right * corner.x + up * corner.y) * edge;
    out.clip = frame.viewProj * vec4<f32>(position, 1.0);

    // Atlas cells run top row first; a negative cell is a space.
    let c = max(cell, 0.0);
    let column = c - floor(c / 8.0) * 8.0;
    let atlasRow = floor(c / 8.0);
    out.uv = (vec2<f32>(column, atlasRow) + vec2<f32>(corner.x + 0.5, 0.5 - corner.y)) / 8.0;
    let ink = select(1.0, 0.0, cell < 0.0);
    out.lit = ((pow(clamp(lit, 0.0, 1.0), 2.2) * 1.5 + 0.04) * relief * relief * seen * presence + accent * seen) * ink;
    out.glow = max(accent, rim * 0.5);
    out.grain = hash(instance) * 0.18 + 0.86;
    return out;
}

@fragment
fn fs(in: VOut) -> @location(0) vec4<f32> {
    let coverage = textureSample(atlas, atlasSampler, in.uv).a;
    let colour = mix(frame.ink.rgb, frame.glow.rgb, clamp(in.glow, 0.0, 1.0)) * (in.grain * 0.5 + 0.6);
    let alpha = clamp(coverage * clamp(in.lit, 0.0, 1.0) * (in.grain * 0.4 + 0.6), 0.0, 1.0);
    // Premultiplied, for one / one-minus-source-alpha blending.
    return vec4<f32>(colour * alpha, alpha);
}

// The occluder: the skin mesh, drawn to depth only, so lids hide eyes and the
// head hides what is behind it, as `src/flow/occluder.ts` does on the web.
@vertex
fn vsOccluder(@location(0) position: vec3<f32>) -> @builtin(position) vec4<f32> {
    return frame.viewProj * frame.model * vec4<f32>(position, 1.0);
}

@fragment
fn fsOccluder() -> @location(0) vec4<f32> {
    return vec4<f32>(0.0);
}
