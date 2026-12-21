// The face of an assistant, made of its own words.
//
// 42,000 letters ride rows of text cut round a head. While the head is held
// together each one sits exactly on the moving face, so speech stays crisp.
// When it lets go, a front crosses the head and the letters it passes belong
// to the weather: wind, a storm or water, each a force on a particle that has
// a place, a speed and a memory of both. Coming back is the front run the
// other way.
import { Layout, Context } from "rive/host";
import { Renderer } from "rive/renderer";
import { BlendMode, Paint, PaintStyle } from "rive/paint";
import { Path } from "rive/path";
import { Vector } from "rive/vector";
import { Color } from "rive/color";
import { Image, ImageSampler, ImageWrap, ImageFilter } from "rive/image";
import { Mat4 } from "rive/mat4";
import {
    GPUBindGroup, GPUBindGroupSampler, GPUBindGroupTexture, GPUBindGroupUBO, GPUBlendState, GPUBuffer, GPUCanvas,
    GPUColorAttachment, GPUColorTargetDesc, GPUDepthStencilDesc, GPUPassDesc, GPUPipeline, GPUPipelineDesc, GPURenderPass,
    GPUSampler, GPUShaderModule, GPUTexture, GPUTextureDesc, GPUTextureView, GPUVertexAttribute, GPUVertexBufferLayout,
} from "rive/gpu";
import {
    BlendFactor, BufferUsage, CompareFunction, Filter, IndexFormat, LoadOp, StoreOp, TextureFormat, VertexFormat, VertexStepMode, WrapMode,
} from "rive/gpu_enums";
import { rive_gpu_texture_upload_v1 } from "rive/bindings";

const TEX: i32 = 256;
const HDR: TextureFormat = TextureFormat.rgba16float;
const LEVELS: i32 = 5;
const FOV: f32 = 0.5;
const UBO_FLOATS: i32 = 16 + 21 * 4;
// Where each number lives in the frame block (see src/common.wgsl).
const CAMERA: i32 = 16, PLACE_A: i32 = 20, PLACE_B: i32 = 24, HEAD: i32 = 28, GATE: i32 = 32, FORCE: i32 = 36, FORM: i32 = 40,
    PARAMS: i32 = 44, COUNTS: i32 = 48, EYE_L: i32 = 52, GAZE: i32 = 60, TINT: i32 = 64, BOLT: i32 = 68,
    STREAM: i32 = 72, VIEW: i32 = 76, SEA: i32 = 80, VOICE: i32 = 84;
// Shapes in head.bin after the fifteen visemes.
const BLINK: i32 = 15, SMILE: i32 = 16, BROWS: i32 = 17;
// Fronts.
const STORM: f32 = 0, WIND: f32 = 1, MELT: f32 = 2, RISE: f32 = 3;

/** A value along a list of (time, value) pairs, eased between them. */
function track(t: f32, keys: StaticArray<f32>): f32 {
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
function wander(t: f32, seed: f32): f32 {
    return Mathf.sin(t * 0.61 + seed) * 0.5 + Mathf.sin(t * 1.07 + seed * 2.3) * 0.3 + Mathf.sin(t * 1.93 + seed * 4.1) * 0.2;
}

const CAM_X: StaticArray<f32> = [9.3, 0, 11, 0.95, 11.8, 0.95, 13.4, 0, 15.5, 0, 16.8, -0.25, 18.4, 0.1, 21.5, -0.18, 23.2, 0, 32, 0, 33.9, 0.02, 38.2, 0.02, 40.4, 1.35];
const CAM_Y: StaticArray<f32> = [0, -0.2, 2.2, -0.14, 5, 0.08, 7.5, 0.09, 11, 0.05, 15, 0.05, 18.6, -0.3, 21.4, -0.12, 23.2, 0.08, 26.8, 0.09, 28.8, 0.0, 30.5, -0.06, 32.4, 0.04, 34, 0.04];
const CAM_Z: StaticArray<f32> = [0, 2.9, 2.5, 2.55, 5, 2.2, 7.8, 1.78, 9.2, 2.1, 11, 3.2, 12, 3.1, 13.6, 2.45, 15, 2.35, 17, 2.75, 19, 3.35, 21.4, 3.0, 23.4, 2.15, 26.6, 1.82, 28.8, 2.9, 30.5, 2.7, 32.2, 2.6, 34.2, 4.05, 38.2, 4.05, 40.6, 2.25, 43, 2.1];
const AIM_X: StaticArray<f32> = [9.3, 0, 11, 0.8, 11.8, 0.8, 13.4, 0, 32, 0, 33.9, 0.02, 38.2, 0.02, 40.4, 1.35];
const AIM_Y: StaticArray<f32> = [0, -0.26, 2.4, -0.12, 5, 0.08, 7.5, 0.09, 11, 0.08, 15, 0.05, 18.8, 0.16, 21.4, 0.1, 23.2, 0.08, 26.8, 0.09, 28.8, -0.12, 30.5, -0.12, 32.4, 0.04, 34, 0.04];
const HEAD_Y: StaticArray<f32> = [1.6, -1.12, 5.1, 0, 29.6, 0, 29.65, -1.12, 30.1, -1.12, 33.1, 0];
const SEA_Y: StaticArray<f32> = [4.5, -0.42, 5.7, -1.0, 26.7, -1.0, 28, -0.42, 32.7, -0.42, 33.8, -1.0];
const WATER: StaticArray<f32> = [5.6, 1, 5.9, 0, 26.7, 0, 27.2, 1, 33.8, 1, 34, 0];
const HOLD: StaticArray<f32> = [0.5, 0, 0.6, 1, 9.0, 1, 10.9, 0, 20.9, 0, 22.5, 1, 27.2, 1, 29.3, 0, 30, 0, 30.1, 1, 36.3, 1, 37.4, 0, 37.7, 0, 38.6, 1];
const BODY: StaticArray<f32> = [0.5, 0, 0.6, 1, 9.0, 1, 10.7, 0, 21.8, 0, 23.1, 1, 27.2, 1, 29.1, 0, 30, 0, 30.1, 1, 36.2, 1, 37.1, 0, 38.1, 0, 38.9, 1];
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

const region = new rive_gpu_texture_upload_v1();

export class Main extends Layout {
    /** Where in the film to begin, in seconds. */
    @input start: f64 = 0;
    @input driftSpeed: f64 = 0.012;

    count: i32 = 0;
    skin: i32 = 0;
    shapes: i32 = 0;
    pitch: f32 = 0;
    rest: Float32Array = new Float32Array(0);
    deltas: Float32Array = new Float32Array(0);
    live: Float32Array = new Float32Array(0);
    weights: Float32Array = new Float32Array(0);
    speech: Float32Array = new Float32Array(0);
    vertices: i32 = 0;
    indices: i32 = 0;
    meshRest: Float32Array = new Float32Array(0);
    meshDeltas: Float32Array = new Float32Array(0);
    meshLive: Float32Array = new Float32Array(0);

    canvas: GPUCanvas? = null;
    atlas: Image? = null;
    ubo: GPUBuffer? = null;
    meshBuffer: GPUBuffer? = null;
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
    clock: f32 = -1;
    due: f32 = 0;
    fresh: bool = true;
    drift: f32 = 0;
    nod: f32 = 0;
    width: f32 = 1280;
    height: f32 = 720;
    camX: f32 = 0;
    camY: f32 = 0;
    camZ: f32 = 2;
    page: f32 = 0;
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
        let headBlob = context.blob("head");
        let skinBlob = context.blob("skin");
        let speechBlob = context.blob("speech");
        let sim = context.shader("sim");
        let glyphs = context.shader("glyphs");
        let body = context.shader("body");
        let post = context.shader("post");
        if (headBlob == null || skinBlob == null || speechBlob == null) return false;
        if (sim == null || glyphs == null || body == null || post == null) return false;
        this.speech = Float32Array.wrap(speechBlob.toArrayBuffer());
        this.u = Float32Array.wrap(this.block);

        let all = Float32Array.wrap(headBlob.toArrayBuffer());
        let n = <i32>all[0];
        this.count = n;
        this.skin = <i32>all[1];
        this.shapes = <i32>all[2];
        this.pitch = all[3];
        for (let k = 0; k < 8; k++) this.u[EYE_L + k] = all[4 + k];
        let rows = (n + TEX - 1) / TEX;
        this.rest = new Float32Array(rows * TEX * 4);
        this.live = new Float32Array(rows * TEX * 4);
        let normals = new Float32Array(rows * TEX * 4);
        for (let i = 0; i < n; i++) {
            for (let k = 0; k < 4; k++) {
                this.rest[i * 4 + k] = all[16 + i * 8 + k];
                normals[i * 4 + k] = all[20 + i * 8 + k];
            }
        }
        let at = 16 + n * 8;
        this.deltas = all.subarray(at, at + this.shapes * n * 3);
        at += this.shapes * n * 3;
        let rowData = new Float32Array(rows * TEX * 4);
        let glyphData = new Float32Array(rows * TEX * 4);
        for (let i = 0; i < n; i++) {
            for (let k = 0; k < 4; k++) {
                rowData[i * 4 + k] = all[at + i * 8 + k];
                glyphData[i * 4 + k] = all[at + i * 8 + 4 + k];
            }
        }
        let instances = new Float32Array(n * 8);
        instances.set(all.subarray(at, at + n * 8));
        this.weights = new Float32Array(this.shapes);

        let mesh = Float32Array.wrap(skinBlob.toArrayBuffer());
        this.vertices = <i32>mesh[0];
        this.indices = <i32>mesh[1];
        let size = this.vertices * 6;
        this.meshRest = mesh.subarray(4, 4 + size);
        this.meshDeltas = mesh.subarray(4 + size, 4 + size + this.shapes * size);
        this.meshLive = new Float32Array(size);
        this.meshLive.set(this.meshRest);
        let index = new Uint32Array(this.indices);
        for (let i = 0; i < this.indices; i++) index[i] = <u32>mesh[4 + size + this.shapes * size + i];

        this.meshBuffer = new GPUBuffer(BufferUsage.vertex, <u32>(size * 4), this.meshLive.buffer);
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

        this.simPipe = this.pipe(sim, "vsSim", "fsSim", f32x4, 0, 0, []);
        this.glyphPipe = this.pipe(glyphs, "vsGlyph", "fsGlyph", HDR, 1, 1, [glyphLayout]);
        this.bodyPipe = this.pipe(body, "vsBody", "fsBody", HDR, 1, 2, [meshLayout]);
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
        if (this.clock < 0) {
            this.clock = <f32>this.start;
            this.drift = this.clock * <f32>this.driftSpeed;
        }
        let dt = <f32>seconds;
        this.clock += dt;
        this.due += dt;
        this.drift += dt * <f32>this.driftSpeed;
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

    energy(t: f32): f32 {
        let i = <i32>(t * 60);
        return i < 0 || i * 16 + 15 >= this.speech.length ? 0 : this.speech[i * 16 + 15];
    }

    /** The film: what everything is doing at this moment. */
    direct(dt: f32): void {
        let t = this.clock;
        let w = this.weights;
        w.fill(0);
        let i = <i32>(t * 60);
        if (i >= 0 && i * 16 + 15 < this.speech.length) for (let k = 0; k < 15; k++) w[k] = this.speech[i * 16 + k] * <f32>(k == 1 ? 0.55 : k < 6 ? 0.66 : 1);
        let voice = this.energy(t);
        this.nod += (voice - this.nod) * (1 - Mathf.exp(-dt * 7));

        // Lids: shut while it is weather, and a blink now and then.
        let shut = track(t, SHUT);
        for (let k = 0; k < BLINKS.length; k++) {
            let d = t - BLINKS[k];
            if (d > 0 && d < 0.24) shut = Mathf.max(shut, d < 0.08 ? d / 0.08 : 1 - (d - 0.08) / 0.16);
        }
        // At rest the lids sit a little down; wide eyes stare.
        w[BLINK] = Mathf.max(shut, 0.16 - w[BROWS] * 0.1);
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

    /** The face as it is now: rest plus each weighted shape. */
    blend(): void {
        let live = this.live;
        live.set(this.rest);
        let n = this.count;
        let deltas = this.deltas;
        let mesh = this.meshLive;
        mesh.set(this.meshRest);
        let size = this.vertices * 6;
        let meshDeltas = this.meshDeltas;
        for (let s = 0; s < this.shapes; s++) {
            let weight = this.weights[s];
            if (weight < 0.002) continue;
            let base = s * n * 3;
            for (let i = 0; i < n; i++) {
                let o = i * 4;
                let d = base + i * 3;
                live[o] += deltas[d] * weight;
                live[o + 1] += deltas[d + 1] * weight;
                live[o + 2] += deltas[d + 2] * weight;
            }
            let from = s * size;
            for (let i = 0; i < size; i++) mesh[i] += meshDeltas[from + i] * weight;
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
        // One step of physics for the time that has passed, however long.
        let step = Mathf.min(this.due, 1.0 / 24.0);
        this.due = 0;
        u[PARAMS + 2] = step;
        u[PARAMS + 3] = this.fresh ? 1 : 0;
        this.ubo!.update(0, this.block);
        if (step > 0 || this.fresh) {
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

        if (this.page > 0.001) this.drawPage(renderer);
        renderer.drawImage(this.canvas!.image, this.imageSampler, BlendMode.srcOver, 1);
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
