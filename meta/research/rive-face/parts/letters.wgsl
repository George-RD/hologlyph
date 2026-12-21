// Where a glyph sits on the face: it rides a row of text between two anchors.
@group(0) @binding(1) var anchors: texture_2d<f32>;
@group(0) @binding(2) var normals: texture_2d<f32>;

struct Seat { local: vec3<f32>, normal: vec3<f32>, along: vec3<f32>, tone: f32, relief: f32, open: f32, key: f32 }

fn texel(index: u32) -> vec2<i32> {
    let width = u32(frame.counts.z);
    return vec2<i32>(i32(index % width), i32(index / width));
}
// Letters with no row to ride come off the crown like breath on a cold day:
// up, back and gone, each on its own small loop.
fn wisp(i: u32) -> Seat {
    let t = frame.camera.w;
    let life = fract(hash(i + 5u) + t * (0.05 + 0.05 * hash(i + 6u)));
    let a = (hash(i + 7u) - 0.5) * 5.0;
    let up = 0.12 + hash(i + 8u) * 0.36;
    let ring = sqrt(max(1.0 - pow((up - 0.17) / 0.33, 2.0), 0.0));
    let skin = vec3<f32>(sin(a) * 0.212 * ring, up, -cos(a) * 0.27 * ring - 0.045);
    let out = normalize(vec3<f32>(skin.x * 1.2, (up - 0.1) * 0.7, skin.z));
    let sway = vec3<f32>(sin(t * 0.9 + up * 9.0 + life * 5.0), sin(t * 0.6 + a * 2.0 + life * 4.0) * 0.5, cos(t * 0.7 + a * 3.0)) * 0.05;
    var seat: Seat;
    seat.local = skin + out * 0.20 * life + vec3<f32>(0.0, 0.10, -0.12) * life * life + sway * life;
    seat.normal = out;
    seat.along = vec3<f32>(1.0, 0.0, 0.0);
    seat.tone = sin(life * PI) * (1.0 - life * 0.5);
    seat.relief = 1.0;
    seat.open = 1.0;
    seat.key = 1.0;
    return seat;
}
fn seatOf(row: vec4<f32>, glyph: vec4<f32>) -> Seat {
    var a = u32(max(glyph.w, 0.0));
    var b = a;
    var t = 0.0;
    var fade = 1.0;
    if (glyph.w < 0.0) {
        let first = u32(row.x);
        let count = row.y;
        var f = row.z - frame.params.x * row.w / glyph.x;
        f = f - floor(f / count) * count;
        var i0 = min(floor(f), count - 1.0);
        t = f - i0;
        if (glyph.y < 0.5 && i0 == count - 1.0) {
            fade = abs(1.0 - 2.0 * t);
            t = select(1.0, 0.0, t < 0.5);
        }
        a = first + u32(i0);
        b = first + (u32(i0) + 1u) % u32(count);
    }
    let pa = textureLoad(anchors, texel(a), 0);
    let pb = textureLoad(anchors, texel(b), 0);
    let na = textureLoad(normals, texel(a), 0);
    let nb = textureLoad(normals, texel(b), 0);
    let n = mix(na.xyz, nb.xyz, t);
    var seat: Seat;
    seat.local = mix(pa.xyz, pb.xyz, t);
    seat.tone = mix(pa.w, pb.w, t) * fade;
    seat.relief = length(n);
    seat.normal = n / max(seat.relief, 1e-4);
    seat.along = pb.xyz - pa.xyz;
    // Openness to the sky in thousands, and sight of the lamp in the rest.
    seat.open = mix(floor(na.w), floor(nb.w), t) / 1000.0;
    seat.key = mix(fract(na.w), fract(nb.w), t);
    if (glyph.w >= 0.0) { return wisp(u32(glyph.w)); }
    return seat;
}
