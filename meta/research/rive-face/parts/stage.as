// The face of an assistant, made of its own words: how it is drawn and moved.
// What it does is up to a director, film.as or live.as.
//
// 42,000 letters ride rows of text cut round a head. While the head is held
// together each one sits exactly on the moving face, so speech stays crisp.
// When it lets go, a front crosses the head and the letters it passes belong
// to the weather: wind, a storm or water, each a force on a particle that has
// a place, a speed and a memory of both. Coming back is the front run the
// other way.
import { Layout, Context } from "rive/host";
import { Renderer } from "rive/renderer";
import { BlendMode } from "rive/paint";
import { Image, ImageSampler, ImageWrap, ImageFilter } from "rive/image";
import {
    GPUBindGroup, GPUBindGroupSampler, GPUBindGroupTexture, GPUBindGroupUBO, GPUBlendState, GPUBuffer, GPUCanvas,
    GPUColorAttachment, GPUColorTargetDesc, GPUDepthStencilDesc, GPUPassDesc, GPUPipeline, GPUPipelineDesc, GPURenderPass,
    GPUSampler, GPUShaderModule, GPUTexture, GPUTextureDesc, GPUTextureView, GPUVertexAttribute, GPUVertexBufferLayout,
} from "rive/gpu";
import {
    BlendFactor, BufferUsage, CompareFunction, Filter, IndexFormat, LoadOp, StoreOp, TextureFormat, VertexFormat, VertexStepMode, WrapMode,
} from "rive/gpu_enums";
import { rive_gpu_texture_upload_v1 } from "rive/bindings";

export const TEX: i32 = 256;
const HDR: TextureFormat = TextureFormat.rgba16float;
const LEVELS: i32 = 5;
export const FOV: f32 = 0.5;
const UBO_FLOATS: i32 = 16 + 22 * 4;
// Where each number lives in the frame block (see src/common.wgsl).
export const CAMERA: i32 = 16, PLACE_A: i32 = 20, PLACE_B: i32 = 24, HEAD: i32 = 28, GATE: i32 = 32, FORCE: i32 = 36, FORM: i32 = 40,
    PARAMS: i32 = 44, COUNTS: i32 = 48, EYE_L: i32 = 52, GAZE: i32 = 60, TINT: i32 = 64, BOLT: i32 = 68,
    STREAM: i32 = 72, VIEW: i32 = 76, SEA: i32 = 80, VOICE: i32 = 84, WARP: i32 = 100;
// Shapes in head.bin after the fifteen visemes.
export const BLINK: i32 = 15, SMILE: i32 = 16, BROWS: i32 = 17;
// Fronts.
export const STORM: f32 = 0, WIND: f32 = 1, MELT: f32 = 2, RISE: f32 = 3, ORB: f32 = 4;

/** A value along a list of (time, value) pairs, eased between them. */
export function track(t: f32, keys: StaticArray<f32>): f32 {
    let n = keys.length / 2;
    if (t <= keys[0]) return keys[1];
    for (let i = 1; i < n; i++) {
        if (t < keys[i * 2]) {
            let a = keys[i * 2 - 2];
            let k = (t - a) / (keys[i * 2] - a);
            k = k * k * (3 - 2 * k);
            return keys[i * 2 - 1] + (keys[i * 2 + 1] - keys[i * 2 - 1]) * k;
        }
    }
    return keys[n * 2 - 1];
}
export function wander(t: f32, seed: f32): f32 {
    return Mathf.sin(t * 0.61 + seed) * 0.5 + Mathf.sin(t * 1.07 + seed * 2.3) * 0.3 + Mathf.sin(t * 1.93 + seed * 4.1) * 0.2;
}

function padded(at: i32): i32 { return (at + 3) & ~3; }

/** How one mouth shape moves the points it touches. */
class Move {
    count: i32 = 0;
    unit: f32 = 0;
    which: Uint16Array = new Uint16Array(0);
    by: Int16Array = new Int16Array(0);

    add(to: Float32Array, weight: f32, stride: i32, width: i32): void {
        let k = weight * this.unit;
        let which = this.which;
        let by = this.by;
        for (let i = 0; i < this.count; i++) {
            let o = <i32>which[i] * stride;
            let d = i * width;
            for (let j = 0; j < width; j++) to[o + j] += <f32>by[d + j] * k;
        }
    }
}

const region = new rive_gpu_texture_upload_v1();

/** The head, its letters and its weather. A director extends this and says what happens. */
export class Stage extends Layout {
    driftSpeed: f32 = 0.012;

    count: i32 = 0;
    skin: i32 = 0;
    shapes: i32 = 0;
    pitch: f32 = 0;
    rest: Float32Array = new Float32Array(0);
    letterMoves: Array<Move> = [];
    live: Float32Array = new Float32Array(0);
    weights: Float32Array = new Float32Array(0);
    vertices: i32 = 0;
    indices: i32 = 0;
    meshRest: Float32Array = new Float32Array(0);
    meshMoves: Array<Move> = [];
    meshLive: Float32Array = new Float32Array(0);

    canvas: GPUCanvas? = null;
    atlas: Image? = null;
    ubo: GPUBuffer? = null;
    meshBuffer: GPUBuffer? = null;
    shadeBuffer: GPUBuffer? = null;
    indexBuffer: GPUBuffer? = null;
    glyphBuffer: GPUBuffer? = null;
    anchorTex: GPUTexture? = null;
    normalTex: GPUTexture? = null;
    rowTex: GPUTexture? = null;
    glyphTex: GPUTexture? = null;
    linear: GPUSampler? = null;
    pos: Array<GPUTexture> = [];
    vel: Array<GPUTexture> = [];
    posView: Array<GPUTextureView> = [];
    velView: Array<GPUTextureView> = [];
    simPipe: GPUPipeline? = null;
    glyphPipe: GPUPipeline? = null;
    bodyPipe: GPUPipeline? = null;
    eyePipe: GPUPipeline? = null;
    boltPipe: GPUPipeline? = null;
    downPipe: GPUPipeline? = null;
    upPipe: GPUPipeline? = null;
    gradePipe: GPUPipeline? = null;
    simGroups: Array<GPUBindGroup> = [];
    glyphGroups: Array<GPUBindGroup> = [];
    bodyGroup: GPUBindGroup? = null;
    eyeGroup: GPUBindGroup? = null;
    boltGroup: GPUBindGroup? = null;
    downGroups: Array<GPUBindGroup> = [];
    upGroups: Array<GPUBindGroup> = [];
    gradeGroup: GPUBindGroup? = null;
    hdrView: GPUTextureView? = null;
    depthView: GPUTextureView? = null;
    glowViews: Array<GPUTextureView> = [];
    ready: bool = false;
    side: i32 = 0;

    block: ArrayBuffer = new ArrayBuffer(UBO_FLOATS * 4);
    u: Float32Array = new Float32Array(0);
    clock: f32 = 0;
    due: f32 = 0;
    fresh: bool = true;
    drift: f32 = 0;
    nod: f32 = 0;
    width: f32 = 1280;
    height: f32 = 720;
    camX: f32 = 0;
    camY: f32 = 0;
    camZ: f32 = 2;
    imageSampler: ImageSampler = ImageSampler(ImageWrap.clamp, ImageWrap.clamp, ImageFilter.bilinear);

    texture(width: i32, height: i32, format: TextureFormat, target: bool): GPUTexture {
        let desc = new GPUTextureDesc();
        desc.width = <u32>width;
        desc.height = <u32>height;
        desc.format = format;
        desc.renderTarget = target;
        return new GPUTexture(desc);
    }

    pipe(shader: GPUShaderModule, vs: string, fs: string, format: TextureFormat, blend: i32, depth: i32, buffers: Array<GPUVertexBufferLayout>): GPUPipeline {
        let target = new GPUColorTargetDesc();
        target.format = format;
        if (blend > 0) {
            // 1: premultiplied over, 2: add.
            let b = new GPUBlendState();
            b.srcColor = BlendFactor.one;
            b.srcAlpha = BlendFactor.one;
            b.dstColor = blend == 1 ? BlendFactor.oneMinusSrcAlpha : BlendFactor.one;
            b.dstAlpha = blend == 1 ? BlendFactor.oneMinusSrcAlpha : BlendFactor.one;
            target.blend = b;
        }
        let desc = new GPUPipelineDesc();
        desc.vertexModule = shader;
        desc.vertexEntryPoint = vs;
        desc.fragmentModule = shader;
        desc.fragmentEntryPoint = fs;
        desc.colorTargets = [target];
        desc.vertexBuffers = buffers;
        if (depth > 0) {
            // 1: test only, 2: test and write.
            let d = new GPUDepthStencilDesc();
            d.format = TextureFormat.depth32float;
            d.compare = CompareFunction.lessEqual;
            d.write = depth == 2;
            desc.depthStencil = d;
        }
        if (fs == "fsBody") desc.indexFormat = IndexFormat.uint32;
        if (fs == "fsSim") {
            let second = new GPUColorTargetDesc();
            second.format = format;
            desc.colorTargets = [target, second];
        }
        return new GPUPipeline(desc);
    }

    override init(context: Context): bool {
        let blob = context.blob("face");
        if (blob == null) return false;
        let sim = context.shader("sim");
        let glyphs = context.shader("glyphs");
        let body = context.shader("body");
        let post = context.shader("post");
        if (sim == null || glyphs == null || body == null || post == null) return false;
        this.u = Float32Array.wrap(this.block);

        // Laid out by pack.py.
        let bytes = blob.toArrayBuffer();
        let head = Float32Array.wrap(bytes, 0, 16);
        let n = <i32>head[0];
        this.count = n;
        this.skin = <i32>head[1];
        this.shapes = <i32>head[2];
        this.pitch = head[3];
        for (let k = 0; k < 8; k++) this.u[EYE_L + k] = head[4 + k];
        let lineCount = <i32>head[12];
        this.vertices = <i32>head[13];
        this.indices = <i32>head[14];
        let at = 64;
        let lines = Float32Array.wrap(bytes, at, lineCount * 5);
        at += lineCount * 20;
        let anchors = Int16Array.wrap(bytes, at, n * 7);
        at = padded(at + n * 14);
        let lit = Uint8Array.wrap(bytes, at, n * 2);
        at = padded(at + n * 2);
        let ids = Int8Array.wrap(bytes, at, n);
        at = padded(at + n);

        let rows = (n + TEX - 1) / TEX;
        this.rest = new Float32Array(rows * TEX * 4);
        this.live = new Float32Array(rows * TEX * 4);
        let normals = new Float32Array(rows * TEX * 4);
        let rowData = new Float32Array(rows * TEX * 4);
        let glyphData = new Float32Array(rows * TEX * 4);
        let instances = new Float32Array(n * 8);
        const unit: f32 = 2.0 / 32767.0;
        let line = 0;
        for (let i = 0; i < n; i++) {
            let o = i * 4;
            for (let k = 0; k < 4; k++) this.rest[o + k] = <f32>anchors[i * 7 + k] * unit;
            for (let k = 0; k < 3; k++) normals[o + k] = <f32>anchors[i * 7 + 4 + k] * unit;
            // Two numbers in one: thousands of open sky, and sight of the lamp.
            normals[o + 3] = Mathf.round(<f32>lit[i * 2] / 255 * 1000) + <f32>lit[i * 2 + 1] / 255 * 0.999;
            glyphData[o + 2] = <f32>ids[i];
            if (i < this.skin) {
                while (line + 1 < lineCount && <f32>i >= lines[(line + 1) * 5]) line++;
                let l = line * 5;
                rowData[o] = lines[l];
                rowData[o + 1] = lines[l + 1];
                rowData[o + 2] = <f32>i - lines[l];
                rowData[o + 3] = lines[l + 2];
                glyphData[o] = lines[l + 3];
                glyphData[o + 1] = lines[l + 4];
                glyphData[o + 3] = -1;
            } else {
                rowData[o + 1] = 1;
                glyphData[o] = 1;
                glyphData[o + 3] = <f32>i;
            }
            for (let k = 0; k < 4; k++) {
                instances[i * 8 + k] = rowData[o + k];
                instances[i * 8 + 4 + k] = glyphData[o + k];
            }
        }
        this.weights = new Float32Array(this.shapes);

        let size = this.vertices * 6;
        let mesh = Int16Array.wrap(bytes, at, size);
        at = padded(at + size * 2);
        this.meshRest = new Float32Array(size);
        for (let i = 0; i < size; i++) this.meshRest[i] = <f32>mesh[i] * unit;
        this.meshLive = new Float32Array(size);
        this.meshLive.set(this.meshRest);
        let shadeBytes = Uint8Array.wrap(bytes, at, this.vertices * 4);
        at = padded(at + this.vertices * 4);
        let shade = new Float32Array(this.vertices * 4);
        for (let i = 0; i < shade.length; i++) shade[i] = <f32>shadeBytes[i] / 255;
        let corners = Uint16Array.wrap(bytes, at, this.indices);
        at = padded(at + this.indices * 2);
        let index = new Uint32Array(this.indices);
        for (let i = 0; i < this.indices; i++) index[i] = corners[i];
        for (let s = 0; s < this.shapes * 2; s++) {
            let wide = s < this.shapes ? 3 : 6;
            let top = Float32Array.wrap(bytes, at, 2);
            let move = new Move();
            move.count = <i32>top[0];
            move.unit = top[1] / 32767;
            at += 8;
            move.which = Uint16Array.wrap(bytes, at, move.count);
            at = padded(at + move.count * 2);
            move.by = Int16Array.wrap(bytes, at, move.count * wide);
            at = padded(at + move.count * wide * 2);
            if (wide == 3) this.letterMoves.push(move); else this.meshMoves.push(move);
        }

        this.meshBuffer = new GPUBuffer(BufferUsage.vertex, <u32>(size * 4), this.meshLive.buffer);
        this.shadeBuffer = new GPUBuffer(BufferUsage.vertex, <u32>(this.vertices * 16), shade.buffer, true);
        this.indexBuffer = new GPUBuffer(BufferUsage.index, <u32>(this.indices * 4), index.buffer, true);
        this.glyphBuffer = new GPUBuffer(BufferUsage.vertex, <u32>(n * 32), instances.buffer, true);
        this.ubo = new GPUBuffer(BufferUsage.uniform, <u32>(UBO_FLOATS * 4));
        this.linear = new GPUSampler(Filter.linear, Filter.linear, Filter.linear, WrapMode.clampToEdge, WrapMode.clampToEdge);
        this.atlas = context.image("atlas");

        region.width = <u32>TEX;
        region.height = <u32>rows;
        let f32x4 = TextureFormat.rgba32float;
        this.anchorTex = this.texture(TEX, rows, f32x4, false);
        this.normalTex = this.texture(TEX, rows, f32x4, false);
        this.rowTex = this.texture(TEX, rows, f32x4, false);
        this.glyphTex = this.texture(TEX, rows, f32x4, false);
        this.anchorTex!.upload(region, this.rest.buffer);
        this.normalTex!.upload(region, normals.buffer);
        this.rowTex!.upload(region, rowData.buffer);
        this.glyphTex!.upload(region, glyphData.buffer);
        for (let k = 0; k < 2; k++) {
            let p = this.texture(TEX, rows, f32x4, true);
            let v = this.texture(TEX, rows, f32x4, true);
            this.pos.push(p);
            this.vel.push(v);
            this.posView.push(p.view());
            this.velView.push(v.view());
        }

        let canvas = context.gpuCanvas(<u32>this.width, <u32>this.height);
        if (canvas == null) return false;
        this.canvas = canvas;

        let glyphLayout = new GPUVertexBufferLayout();
        glyphLayout.stride = 32;
        glyphLayout.stepMode = VertexStepMode.instance;
        glyphLayout.attributes = [new GPUVertexAttribute(VertexFormat.float4, 0, 0), new GPUVertexAttribute(VertexFormat.float4, 1, 16)];
        let meshLayout = new GPUVertexBufferLayout();
        meshLayout.stride = 24;
        meshLayout.attributes = [new GPUVertexAttribute(VertexFormat.float3, 0, 0), new GPUVertexAttribute(VertexFormat.float3, 1, 12)];

        let shadeLayout = new GPUVertexBufferLayout();
        shadeLayout.stride = 16;
        shadeLayout.attributes = [new GPUVertexAttribute(VertexFormat.float4, 2, 0)];

        this.simPipe = this.pipe(sim, "vsSim", "fsSim", f32x4, 0, 0, []);
        this.glyphPipe = this.pipe(glyphs, "vsGlyph", "fsGlyph", HDR, 1, 1, [glyphLayout]);
        this.bodyPipe = this.pipe(body, "vsBody", "fsBody", HDR, 1, 2, [meshLayout, shadeLayout]);
        this.eyePipe = this.pipe(body, "vsEye", "fsEye", HDR, 1, 2, []);
        this.boltPipe = this.pipe(body, "vsBolt", "fsBolt", HDR, 2, 1, []);
        this.downPipe = this.pipe(post, "vsPost", "fsDown", HDR, 0, 0, []);
        this.upPipe = this.pipe(post, "vsPost", "fsUp", HDR, 2, 0, []);
        this.gradePipe = this.pipe(post, "vsPost", "fsGrade", <TextureFormat>canvas.format, 0, 0, []);
        return true;
    }

    override resize(width: f64, height: f64, scale: f64): void {
        this.width = <f32>Math.max(16, Math.round(width));
        this.height = <f32>Math.max(16, Math.round(height));
        this.canvas!.resize(<u32>this.width, <u32>this.height);
        this.ready = false;
    }

    /** Targets the size of the picture, and every bind group over them. */
    prepare(): bool {
        let atlas = this.atlas!;
        // The atlas decodes after init; bind once it has.
        if (atlas.width == 0) return false;
        let atlasView = atlas.view();
        if (atlasView == null) return false;
        let w = <i32>this.width;
        let h = <i32>this.height;
        let hdr = this.texture(w, h, HDR, true);
        this.hdrView = hdr.view();
        this.depthView = this.texture(w, h, TextureFormat.depth32float, true).view();
        this.glowViews = [];
        for (let i = 0; i < LEVELS; i++) {
            w = max(w / 2, 1);
            h = max(h / 2, 1);
            this.glowViews.push(this.texture(w, h, HDR, true).view());
        }
        let frame = new GPUBindGroupUBO(0, this.ubo!);
        let linear = this.linear!;
        this.simGroups = [];
        this.glyphGroups = [];
        for (let k = 0; k < 2; k++) {
            this.simGroups.push(new GPUBindGroup(this.simPipe!.getBindGroupLayout(0), [frame], [
                new GPUBindGroupTexture(1, this.anchorTex!.view()), new GPUBindGroupTexture(2, this.normalTex!.view()),
                new GPUBindGroupTexture(3, this.posView[k]), new GPUBindGroupTexture(4, this.velView[k]),
                new GPUBindGroupTexture(5, this.rowTex!.view()), new GPUBindGroupTexture(6, this.glyphTex!.view()),
            ]));
            this.glyphGroups.push(new GPUBindGroup(this.glyphPipe!.getBindGroupLayout(0), [frame], [
                new GPUBindGroupTexture(1, this.anchorTex!.view()), new GPUBindGroupTexture(2, this.normalTex!.view()),
                new GPUBindGroupTexture(3, this.posView[k]), new GPUBindGroupTexture(4, this.velView[k]),
                new GPUBindGroupTexture(5, atlasView),
            ], [new GPUBindGroupSampler(6, linear)]));
        }
        this.bodyGroup = new GPUBindGroup(this.bodyPipe!.getBindGroupLayout(0), [frame]);
        this.eyeGroup = new GPUBindGroup(this.eyePipe!.getBindGroupLayout(0), [frame]);
        this.boltGroup = new GPUBindGroup(this.boltPipe!.getBindGroupLayout(0), [frame]);
        this.downGroups = [];
        this.upGroups = [];
        for (let i = 0; i < LEVELS; i++) {
            let from = i == 0 ? this.hdrView! : this.glowViews[i - 1];
            this.downGroups.push(new GPUBindGroup(this.downPipe!.getBindGroupLayout(0), [], [new GPUBindGroupTexture(1, from)], [new GPUBindGroupSampler(3, linear)]));
            this.upGroups.push(new GPUBindGroup(this.upPipe!.getBindGroupLayout(0), [], [new GPUBindGroupTexture(1, this.glowViews[i])], [new GPUBindGroupSampler(3, linear)]));
        }
        this.gradeGroup = new GPUBindGroup(this.gradePipe!.getBindGroupLayout(0), [frame],
            [new GPUBindGroupTexture(1, this.hdrView!), new GPUBindGroupTexture(2, this.glowViews[0])], [new GPUBindGroupSampler(3, linear)]);
        this.ready = true;
        return true;
    }

    override advance(seconds: f64): bool {
        let dt = <f32>seconds;
        this.clock += dt;
        this.due += dt;
        this.drift += dt * this.driftSpeed;
        this.direct(dt);
        this.blend();
        return true;
    }

    set4(at: i32, x: f32, y: f32, z: f32, w: f32): void {
        let u = this.u;
        u[at] = x;
        u[at + 1] = y;
        u[at + 2] = z;
        u[at + 3] = w;
    }

    /** What everything is doing now: fills the frame block and the weights. */
    direct(dt: f32): void {}
    /** Anything to draw behind the head. */
    backdrop(renderer: Renderer): void {}

    /** The face as it is now: rest plus each weighted shape. */
    blend(): void {
        let live = this.live;
        live.set(this.rest);
        let mesh = this.meshLive;
        mesh.set(this.meshRest);
        for (let s = 0; s < this.shapes; s++) {
            let weight = this.weights[s];
            if (weight < 0.002) continue;
            this.letterMoves[s].add(live, weight, 4, 3);
            this.meshMoves[s].add(mesh, weight, 6, 6);
        }
        this.anchorTex!.upload(region, live.buffer);
        this.meshBuffer!.update(0, mesh.buffer);
    }

    pass(target: GPUTextureView?, load: LoadOp, depth: bool): GPURenderPass {
        let color = new GPUColorAttachment();
        color.view = target;
        color.loadOp = load;
        color.storeOp = StoreOp.store;
        color.clearA = 0;
        let desc = new GPUPassDesc();
        desc.color = [color];
        if (depth) {
            desc.depthView = this.depthView;
            desc.depthLoadOp = LoadOp.clear;
            desc.depthClearValue = 1;
        }
        return this.canvas!.beginRenderPass(desc);
    }

    override draw(renderer: Renderer): void {
        if (!this.ready && !this.prepare()) return;
        let u = this.u;
        // Physics for the time that has passed: one step at a good rate, more
        // when frames come slowly, so letters keep up with the head they are on.
        // Past four it slows down instead, or a struggling device would sink.
        let steps = max(1, min(4, <i32>Mathf.ceil(this.due * 24 - 0.01)));
        let step = Mathf.min(this.due / <f32>steps, 1.0 / 24.0);
        this.due = 0;
        u[PARAMS + 2] = step;
        u[PARAMS + 3] = this.fresh ? 1 : 0;
        this.ubo!.update(0, this.block);
        for (let s = 0; s < steps && (step > 0 || this.fresh); s++) {
            let from = this.side;
            let to = 1 - from;
            let a = new GPUColorAttachment();
            a.view = this.posView[to];
            let b = new GPUColorAttachment();
            b.view = this.velView[to];
            let desc = new GPUPassDesc();
            desc.color = [a, b];
            let sim = this.canvas!.beginRenderPass(desc);
            sim.setPipeline(this.simPipe!);
            sim.setBindGroup(0, this.simGroups[from]);
            sim.draw(3);
            sim.finish();
            this.side = to;
            this.fresh = false;
        }

        let scene = this.pass(this.hdrView, LoadOp.clear, true);
        if (u[GATE + 2] > 0) {
            scene.setPipeline(this.eyePipe!);
            scene.setBindGroup(0, this.eyeGroup!);
            scene.draw(2304, 2);
            scene.setPipeline(this.bodyPipe!);
            scene.setBindGroup(0, this.bodyGroup!);
            scene.setVertexBuffer(0, this.meshBuffer!);
            scene.setVertexBuffer(1, this.shadeBuffer!);
            scene.setIndexBuffer(this.indexBuffer!, <u32>IndexFormat.uint32);
            scene.drawIndexed(<u32>this.indices);
        }
        if (u[BOLT + 3] > 0.01) {
            scene.setPipeline(this.boltPipe!);
            scene.setBindGroup(0, this.boltGroup!);
            scene.draw(432, 6);
        }
        scene.setPipeline(this.glyphPipe!);
        scene.setBindGroup(0, this.glyphGroups[this.side]);
        scene.setVertexBuffer(0, this.glyphBuffer!);
        scene.draw(6, <u32>this.count);
        scene.finish();

        for (let i = 0; i < LEVELS; i++) {
            let down = this.pass(this.glowViews[i], LoadOp.clear, false);
            down.setPipeline(this.downPipe!);
            down.setBindGroup(0, this.downGroups[i]);
            down.draw(3);
            down.finish();
        }
        for (let i = LEVELS - 1; i > 0; i--) {
            let up = this.pass(this.glowViews[i - 1], LoadOp.load, false);
            up.setPipeline(this.upPipe!);
            up.setBindGroup(0, this.upGroups[i]);
            up.draw(3);
            up.finish();
        }
        let grade = this.pass(null, LoadOp.clear, false);
        grade.setPipeline(this.gradePipe!);
        grade.setBindGroup(0, this.gradeGroup!);
        grade.draw(3);
        grade.finish();

        this.backdrop(renderer);
        renderer.drawImage(this.canvas!.image, this.imageSampler, BlendMode.srcOver, 1);
    }
}
