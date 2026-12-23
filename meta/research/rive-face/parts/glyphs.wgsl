// The letters: lying in the skin when they are the face, and thrown out along
// their own motion when they are weather.
@group(0) @binding(3) var positions: texture_2d<f32>;
@group(0) @binding(4) var velocities: texture_2d<f32>;
@group(0) @binding(5) var atlas: texture_2d<f32>;
@group(0) @binding(6) var atlasSampler: sampler;

struct Ink {
    @builtin(position) clip: vec4<f32>,
    @location(0) uv: vec2<f32>,
    @location(1) @interpolate(flat) colour: vec4<f32>, // rgb light, a cover
}

fn rainbow(x: f32) -> vec3<f32> {
    return 0.5 + 0.5 * cos(6.2832 * (x + vec3<f32>(0.0, 0.33, 0.62)));
}

@vertex
fn vsGlyph(
    @builtin(vertex_index) vertex: u32,
    @builtin(instance_index) instance: u32,
    @location(0) row: vec4<f32>,
    @location(1) glyph: vec4<f32>,
) -> Ink {
    var out: Ink;
    let state = textureLoad(positions, texel(instance), 0);
    let moving = textureLoad(velocities, texel(instance), 0);
    let seat = seatOf(row, glyph);
    let t = frame.camera.w;
    let grain = hash(instance);
    let isEye = instance >= u32(frame.counts.y);
    let home = placed(posed(seat.local));
    let on = ramp(0.35, 1.0, state.w);
    let world = mix(state.xyz, home, on);
    // How much it still looks like skin: less and less as the head bends, so by
    // the time it lets go it is weather already.
    let bent = select(0.0, gone(stood(seat.local)), frame.warp.x > 0.0);
    let plain = features(stood(seat.local));
    let look = on * select(1.0 - max(ramp(0.35, 0.8, bent), 0.75 * ramp(0.12, 0.45, frame.warp.x)), plain, melting());
    let v = moving.xyz;
    let speed = length(v);
    let water = frame.force.z * (1.0 - look);
    let toEye = normalize(frame.camera.xyz - world);

    // On the face.
    let w = neck(seat.local.y);
    let n = bentNormal(stood(seat.local), turned(seat.normal, w));
    let facing = dot(n, toEye);
    let key = max(dot(n, normalize(vec3<f32>(-0.55, 0.55, 0.62))), 0.0);
    let fill = max(dot(n, normalize(vec3<f32>(0.85, 0.05, 0.45))), 0.0);
    let half_ = normalize(normalize(vec3<f32>(-0.55, 0.55, 0.62)) + toEye);
    let gloss = pow(max(dot(n, half_), 0.0), 38.0);
    let rim = pow(1.0 - clamp(facing, 0.0, 1.0), 3.0) * ramp(-0.6, 0.2, n.y);
    let relief = seat.relief * seat.relief;
    let accent = clamp(seat.tone - 1.0, 0.0, 1.0) * plain;
    // Teeth are marked -1, the tongue -0.5.
    let bite = seat.tone < -0.02;
    let tongue = seat.tone > -0.6;
    let presence = select(clamp(seat.tone, 0.0, 1.0), 1.0, bite);
    let mouth = vec3<f32>(0.0, -0.025, 0.29);
    let away = distance(seat.local, mouth);
    let eyeAt = select(frame.eyeL.xyz, frame.eyeR.xyz, seat.local.x > 0.0);
    // Finer writing on the lids, which would otherwise hang over the eye.
    let lid = length((seat.local.xy - eyeAt.xy) * vec2<f32>(0.8, 1.25));
    let voice = voiceAt(max(away - 0.05, 0.0) * 1.7) * exp(-away * 3.4);
    let cool = vec3<f32>(0.42, 0.66, 1.0);
    let pearl = vec3<f32>(1.0, 0.965, 0.93);
    // Light that can reach here, and light that has bled through from next door.
    let sky = seat.open * seat.open;
    let sun = seat.key * seat.key;
    let bled = ramp(0.0, 0.45, key) * ramp(0.75, 0.15, key) * seat.key;
    var skin = pearl * pow(key, 1.9) * 1.32 * mix(0.05, 1.0, sun) + vec3<f32>(0.46, 0.20, 0.30) * bled * 0.13;
    skin += cool * (fill * 0.20 + 0.03 + 0.075 * (n.y * 0.5 + 0.5)) * sky;
    skin *= 0.62 + 0.62 * grain;
    skin = skin * relief + vec3<f32>(1.0, 0.98, 0.96) * gloss * 1.1 * relief * sun;
    // Hair, or the idea of it: words combed back from the hairline.
    let comb = combed(seat.local);
    let hair = scalp(seat.local, comb);
    let lit = band(n, normalize(vec3<f32>(-0.45, 0.75, 0.5)), toEye, (comb.y - 0.5) * 0.5);
    let strand = ramp(0.45, 0.85, comb.y * 0.6 + comb.x * 0.4);
    skin = mix(skin, cool * 0.05 + (pearl * lit * 0.8 + frame.tint.rgb * 0.10) * (0.12 + strand) * (0.4 + 0.6 * seat.open), hair);
    // Brows are drawn in the glass; the words over them step back.
    skin *= 1.0 - 0.95 * plain * max(brow(seat.local + vec3<f32>(0.0, 0.0035, 0.0)), brow(seat.local - vec3<f32>(0.0, 0.0035, 0.0)));
    // Light gathers in the socket rather than leaving a hole.
    let socket = ramp(0.095, 0.045, lid) * step(0.1, seat.local.z);
    skin += vec3<f32>(0.50, 0.50, 0.62) * socket * (0.10 + 0.16 * key) * relief;
    skin += sky * mix(cool, rainbow(rim * 0.9 + n.y * 0.35 + t * 0.03), 0.45) * rim * 0.5;
    skin = mix(skin, skin * vec3<f32>(0.86, 0.64, 0.72) + vec3<f32>(0.04, 0.02, 0.03), accent);
    skin += (frame.tint.rgb + 0.15) * voice * (0.25 + 0.75 * step(0.55, hash(instance + 313u))) * 0.75;
    // The chest is where the letters run out.
    let hem = ramp(-0.5, -0.3, seat.local.y + (grain - 0.5) * 0.12);
    var skinCover = ramp(0.02, 0.3, facing) * presence * hem;
    // Nostrils are holes; nothing is written across them.
    skinCover *= ramp(0.012, 0.030, distance(vec3<f32>(abs(seat.local.x), seat.local.yz), vec3<f32>(0.015, 0.069, 0.295)));
    if (bite) {
        let lit = seat.open * (1.0 - 0.6 * frame.within.x);
        let wrap = clamp((dot(n, normalize(vec3<f32>(-0.45, 0.45, 0.75))) + 0.4) / 1.4, 0.0, 1.0);
        skin = select(vec3<f32>(1.10, 1.13, 1.18) * (0.10 + wrap * wrap) + vec3<f32>(0.7) * gloss, vec3<f32>(0.42, 0.24, 0.33) * (0.15 + wrap), tongue) * lit * (0.88 + 0.2 * grain);
        // Unseen while the lips in front of them dissolve, then weather like the rest.
        skinCover = ramp(0.05, 0.35, facing) * plain;
    }
    if (isEye) {
        skinCover = presence * 0.55 * hash(instance + 41u);
        skin = frame.tint.rgb * 0.55 + vec3<f32>(0.16, 0.2, 0.26);
    }

    // In the weather.
    let flashAt = distance(world, frame.bolt.xyz + vec3<f32>(0.0, 0.5, 0.0));
    let flash = frame.bolt.w * (1.6 / (0.35 + flashAt * flashAt * 2.4));
    let depth = exp(-max(length(frame.camera.xyz - world) - 2.0, 0.0) * 0.33);
    let tinted = mix(vec3<f32>(0.62, 0.78, 1.0), frame.tint.rgb, frame.tint.w * (0.55 + 0.45 * grain));
    let spark = step(0.965, hash(instance + 991u));
    var free = tinted * (0.26 + 0.13 * min(speed, 4.0) + spark * 1.8) * depth;
    free += vec3<f32>(0.8, 0.85, 1.0) * flash;
    // On the water: lit by the moonward slope.
    let wave = swellNormal(world.xz, t);
    let glint = pow(max(dot(reflect(-toEye, wave), normalize(vec3<f32>(0.0, 0.32, -1.0))), 0.0), 26.0);
    let sheen = pow(1.0 - max(dot(wave, toEye), 0.0), 4.0);
    let afloat = water * ramp(0.12, 0.0, abs(world.y - swell(world.xz, t)));
    let sea = tinted * (0.10 + sheen * 0.35) + vec3<f32>(0.85, 0.96, 1.0) * glint * 1.8 + tinted * min(speed, 3.0) * 0.13;
    free = mix(free, sea * (0.4 + 0.6 * depth), afloat);
    // The front itself burns a little as it passes.
    let burning = moving.w * (1.0 - moving.w) * 4.0;
    let light = mix(free, skin, look) + frame.tint.rgb * burning * 0.25;

    // How it lies: in the row, on the water, or facing us along its motion.
    let up0 = vec3<f32>(0.0, 1.0, 0.0);
    var right = normalize(cross(up0, toEye));
    var up = cross(toEye, right);
    let spinA = (grain - 0.5) * 5.0 + t * (grain - 0.5) * 2.5;
    let sr = right * cos(spinA) + up * sin(spinA);
    let su = up * cos(spinA) - right * sin(spinA);
    let flatR = normalize(cross(up0, wave) + vec3<f32>(1.0, 0.0, 0.0));
    let lieR = mix(sr, normalize(flatR), afloat);
    let lieU = mix(su, normalize(cross(wave, normalize(flatR))) , afloat);
    // Streaks: the quad stretches along what the eye sees of the velocity.
    let seen = v - toEye * dot(v, toEye);
    let fast = ramp(0.35, 1.6, length(seen)) * (1.0 - look);
    let dir = seen / max(length(seen), 1e-4);
    let side = normalize(cross(toEye, dir + vec3<f32>(1e-5, 0.0, 0.0)));
    let size = frame.params.y;
    let freeSize = size * mix(1.25 + grain * 0.7 + spark * 0.6, 2.7, afloat);
    let stretch = 1.0 + min(length(seen), 6.0) * 1.5 * fast;
    var ax = mix(lieR, dir * stretch, fast) * freeSize;
    var ay = mix(lieU, side * 0.62, fast) * freeSize;
    // In the skin, leaning a little to the eye so a turned cheek still reads.
    let face = normalize(n + toEye * 0.35);
    var along = turned(seat.along, w);
    if (bent > 0.0 || frame.warp.y != 0.0) { along = bentAlong(stood(seat.local), normalize(along + vec3<f32>(1e-6, 0.0, 0.0))); }
    along = along - face * dot(along, face);
    if (dot(along, along) < 1e-10) { along = right; }
    along = normalize(along);
    var over = cross(face, along);
    if (over.y < 0.0) { along = -along; over = -over; }
    var s = size * placeScale() * (0.92 + 0.14 * grain) * (1.0 - accent * 0.25) * (mix(0.72, 1.0, ramp(0.040, 0.058, lid)) + 0.16 * ramp(0.045, 0.065, lid) * ramp(0.11, 0.075, lid));
    if (bite) { s = size * placeScale() * 0.46; }
    ax = mix(ax, along * s, look);
    ay = mix(ay, over * s, look);

    var corners = array<vec2<f32>, 6>(vec2(-0.5, -0.5), vec2(0.5, -0.5), vec2(0.5, 0.5), vec2(-0.5, -0.5), vec2(0.5, 0.5), vec2(-0.5, 0.5));
    let c = corners[vertex];
    let proud = mix(toEye * 0.0, n * 0.0035 + toEye * 0.002, look) * placeScale();
    out.clip = frame.viewProj * vec4<f32>(world + proud + ax * c.x + ay * c.y, 1.0);
    let id = max(glyph.z, 0.0);
    out.uv = (vec2<f32>(id - floor(id / 8.0) * 8.0, floor(id / 8.0)) + vec2<f32>(c.x + 0.5, 0.5 - c.y) * 0.96 + 0.02) / 8.0;
    // A space on the face is a gap; loose in the weather nobody misses it.
    let shown = select(1.0, 0.0, glyph.z < 0.0);
    let thin = 1.0 / (1.0 + (stretch - 1.0) * 0.45);
    // Packed as close as teeth are they would shine through a head of loose
    // letters, so they are seen again only once they have left each other.
    let loose = select(1.0, ramp(0.10, 0.45, distance(state.xyz, home)), bite);
    let cover = mix((0.75 + 0.2 * grain) * thin * loose, skinCover, look) * shown;
    // A stream seen under the sea floor of the frame would only be noise.
    out.colour = vec4<f32>(max(light, vec3<f32>(0.0)) * cover, cover * mix(0.12, 0.55, look));
    if (cover < 0.004) { out.clip = vec4<f32>(2.0, 2.0, 2.0, 1.0); }
    return out;
}

@fragment
fn fsGlyph(in: Ink) -> @location(0) vec4<f32> {
    // Small writing covers many texels a pixel: average them, or it shimmers.
    let dx = dpdx(in.uv) * 0.25; let dy = dpdy(in.uv) * 0.25;
    let a = textureSample(atlas, atlasSampler, in.uv + dx + dy).a + textureSample(atlas, atlasSampler, in.uv + dx - dy).a
        + textureSample(atlas, atlasSampler, in.uv - dx + dy).a + textureSample(atlas, atlasSampler, in.uv - dx - dy).a;
    return in.colour * a * 0.25;
}
