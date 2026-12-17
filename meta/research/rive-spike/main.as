// The written glyph head, ported from hologlyph for a Rive spike.
//
// head.bin is exported from the live web head: 22,000 anchors pinned along
// rows cut round the bust, the morph shapes those anchors follow, and one
// record per glyph saying which row it rides and which letter it shows. Each
// frame this script blends the morph shapes on the CPU (only the few with
// weight) and uploads the anchors to a texture; the shader slides every glyph
// along its row by the drift and lights it, in one instanced draw.
import { Layout, Context } from "rive/host";
import { Renderer } from "rive/renderer";
import { BlendMode } from "rive/paint";
import { Image, ImageSampler, ImageWrap, ImageFilter } from "rive/image";
import { Mat4 } from "rive/mat4";
import {
    GPUBindGroup, GPUBindGroupSampler, GPUBindGroupTexture, GPUBindGroupUBO, GPUBlendState, GPUBuffer,
    GPUCanvas, GPUColorAttachment, GPUColorTargetDesc, GPUDepthStencilDesc, GPUPassDesc, GPUPipeline, GPUPipelineDesc,
    GPUSampler, GPUTexture, GPUTextureDesc, GPUVertexAttribute, GPUVertexBufferLayout,
} from "rive/gpu";
import {
    BlendFactor, BufferUsage, ColorWriteMask, CompareFunction, Filter, IndexFormat, LoadOp, StoreOp, TextureFormat, VertexFormat, VertexStepMode, WrapMode,
} from "rive/gpu_enums";
import { rive_gpu_texture_upload_v1 } from "rive/bindings";

const TEX_WIDTH: i32 = 256;
// Shape order in head.bin.
const SIL: i32 = 0;
const BLINK: i32 = 15;
const HAPPY: i32 = 16;
// Seconds per mouth shape while talking, and the shapes a line of speech runs
// through (indices into head.bin's shapes: aa ee ih oh ou pp ff th dd kk ch ss nn rr).
const SHAPE_SECONDS: f32 = 0.11;
const TALK: StaticArray<i32> = [0, 13, 2, 6, 2, 9, 1, 3, 9, 2, 1, 6, 0, 8, 7, 2, 9, 14, 3, 6, 4, 14, 9, 0, 0, 0, 0, 0];

const region = new rive_gpu_texture_upload_v1();

export class Main extends Layout {
    @input talking: bool = true;
    @input mouthAmount: f64 = 0.75;
    @input driftSpeed: f64 = 0.012;
    @input turn: f64 = 0.35;

    anchors: i32 = 0;
    glyphs: i32 = 0;
    shapes: i32 = 0;
    rows: i32 = 0;
    pitch: f32 = 0.01;
    rest: Float32Array = new Float32Array(0);
    deltas: Float32Array = new Float32Array(0);
    live: Float32Array = new Float32Array(0);
    weights: Float32Array = new Float32Array(0);

    // The occluder mesh: rest positions, shape deltas, live positions.
    meshVertices: i32 = 0;
    meshIndices: i32 = 0;
    meshRest: Float32Array = new Float32Array(0);
    meshDeltas: Float32Array = new Float32Array(0);
    meshLive: Float32Array = new Float32Array(0);
    meshBuffer: GPUBuffer? = null;
    indexBuffer: GPUBuffer? = null;
    occluder: GPUPipeline? = null;
    occluderGroup: GPUBindGroup? = null;
    depth: GPUTexture? = null;

    canvas: GPUCanvas? = null;
    pipeline: GPUPipeline? = null;
    group: GPUBindGroup? = null;
    instanceBuffer: GPUBuffer? = null;
    uniformBuffer: GPUBuffer? = null;
    anchorTexture: GPUTexture? = null;
    normalTexture: GPUTexture? = null;
    atlas: Image? = null;
    sampler: GPUSampler? = null;
    uniforms: ArrayBuffer = new ArrayBuffer(192);
    imageSampler: ImageSampler = ImageSampler(ImageWrap.clamp, ImageWrap.clamp, ImageFilter.bilinear);

    time: f32 = 0;
    drift: f32 = 0;
    width: f32 = 900;
    height: f32 = 900;

    override init(context: Context): bool {
        let asset = context.blob("head");
        let shader = context.shader("head");
        if (asset == null || shader == null) return false;
        let all = Float32Array.wrap(asset.toArrayBuffer());
        let anchors = <i32>all[0];
        let glyphs = <i32>all[3];
        let shapes = <i32>all[4];
        this.anchors = anchors;
        this.glyphs = glyphs;
        this.shapes = shapes;
        this.pitch = all[5];
        let rows = (anchors + TEX_WIDTH - 1) / TEX_WIDTH;
        this.rows = rows;

        // Rest anchors (xyz, tone) and normals, padded to whole texture rows.
        this.rest = new Float32Array(rows * TEX_WIDTH * 4);
        let normals = new Float32Array(rows * TEX_WIDTH * 4);
        for (let i = 0; i < anchors; i++) {
            let o = 8 + i * 8;
            for (let k = 0; k < 4; k++) {
                this.rest[i * 4 + k] = all[o + k];
                normals[i * 4 + k] = all[o + 4 + k];
            }
        }
        this.live = new Float32Array(rows * TEX_WIDTH * 4);
        this.live.set(this.rest);
        let shapeStart = 8 + anchors * 8;
        this.deltas = all.subarray(shapeStart, shapeStart + shapes * anchors * 4);
        this.weights = new Float32Array(shapes);
        let glyphStart = shapeStart + shapes * anchors * 4;
        let glyphData = new Float32Array(glyphs * 8);
        glyphData.set(all.subarray(glyphStart, glyphStart + glyphs * 8));

        let occ = context.blob("occluder");
        if (occ == null) return false;
        let mesh = Float32Array.wrap(occ.toArrayBuffer());
        let vertices = <i32>mesh[0];
        let indexCount = <i32>mesh[1];
        this.meshVertices = vertices;
        this.meshIndices = indexCount;
        this.meshRest = mesh.subarray(4, 4 + vertices * 3);
        this.meshDeltas = mesh.subarray(4 + vertices * 3, 4 + vertices * 3 + shapes * vertices * 3);
        this.meshLive = new Float32Array(vertices * 3);
        this.meshLive.set(this.meshRest);
        let indexStart = 4 + vertices * 3 + shapes * vertices * 3;
        let indices = new Uint32Array(indexCount);
        for (let i = 0; i < indexCount; i++) indices[i] = <u32>mesh[indexStart + i];
        this.meshBuffer = new GPUBuffer(BufferUsage.vertex, <u32>(vertices * 12), this.meshLive.buffer);
        this.indexBuffer = new GPUBuffer(BufferUsage.index, <u32>(indexCount * 4), indices.buffer, true);

        let canvas = context.gpuCanvas(<u32>this.width, <u32>this.height);
        if (canvas == null) return false;
        this.canvas = canvas;

        let anchorDesc = new GPUTextureDesc();
        anchorDesc.width = <u32>TEX_WIDTH;
        anchorDesc.height = <u32>rows;
        anchorDesc.format = TextureFormat.rgba32float;
        let anchorTexture = new GPUTexture(anchorDesc);
        let normalTexture = new GPUTexture(anchorDesc);
        region.width = <u32>TEX_WIDTH;
        region.height = <u32>rows;
        normalTexture.upload(region, normals.buffer);
        anchorTexture.upload(region, this.live.buffer);
        this.anchorTexture = anchorTexture;
        this.normalTexture = normalTexture;

        this.instanceBuffer = new GPUBuffer(BufferUsage.vertex, <u32>(glyphs * 32), glyphData.buffer, true);
        this.uniformBuffer = new GPUBuffer(BufferUsage.uniform, 192);
        this.sampler = new GPUSampler(Filter.linear, Filter.linear, Filter.linear, WrapMode.clampToEdge, WrapMode.clampToEdge);
        this.atlas = context.image("atlas");

        let layout = new GPUVertexBufferLayout();
        layout.stride = 32;
        layout.stepMode = VertexStepMode.instance;
        layout.attributes = [
            new GPUVertexAttribute(VertexFormat.float4, 0, 0),
            new GPUVertexAttribute(VertexFormat.float4, 1, 16),
        ];
        let blend = new GPUBlendState();
        blend.srcColor = BlendFactor.one;
        blend.dstColor = BlendFactor.oneMinusSrcAlpha;
        blend.srcAlpha = BlendFactor.one;
        blend.dstAlpha = BlendFactor.oneMinusSrcAlpha;
        let target = new GPUColorTargetDesc();
        target.format = <TextureFormat>canvas.format;
        target.blend = blend;
        let desc = new GPUPipelineDesc();
        desc.vertexModule = shader;
        desc.vertexEntryPoint = "vs";
        desc.fragmentModule = shader;
        desc.fragmentEntryPoint = "fs";
        desc.colorTargets = [target];
        desc.vertexBuffers = [layout];
        // Glyphs test against the occluder's depth and write none of their own.
        let glyphDepth = new GPUDepthStencilDesc();
        glyphDepth.format = TextureFormat.depth32float;
        glyphDepth.compare = CompareFunction.lessEqual;
        glyphDepth.write = false;
        desc.depthStencil = glyphDepth;
        this.pipeline = new GPUPipeline(desc);

        let meshLayout = new GPUVertexBufferLayout();
        meshLayout.stride = 12;
        meshLayout.attributes = [new GPUVertexAttribute(VertexFormat.float3, 0, 0)];
        let silent = new GPUColorTargetDesc();
        silent.format = <TextureFormat>canvas.format;
        silent.writeMask = <u32>ColorWriteMask.none;
        let occDepth = new GPUDepthStencilDesc();
        occDepth.format = TextureFormat.depth32float;
        occDepth.compare = CompareFunction.less;
        occDepth.write = true;
        let occDesc = new GPUPipelineDesc();
        occDesc.vertexModule = shader;
        occDesc.vertexEntryPoint = "vsOccluder";
        occDesc.fragmentModule = shader;
        occDesc.fragmentEntryPoint = "fsOccluder";
        occDesc.colorTargets = [silent];
        occDesc.vertexBuffers = [meshLayout];
        occDesc.indexFormat = IndexFormat.uint32;
        occDesc.depthStencil = occDepth;
        this.occluder = new GPUPipeline(occDesc);
        this.makeDepth();
        return true;
    }

    override resize(width: f64, height: f64, scale: f64): void {
        this.width = <f32>width;
        this.height = <f32>height;
        let canvas = this.canvas;
        if (canvas != null) canvas.resize(<u32>width, <u32>height);
        this.makeDepth();
    }

    makeDepth(): void {
        let desc = new GPUTextureDesc();
        desc.width = <u32>Mathf.max(1, this.width);
        desc.height = <u32>Mathf.max(1, this.height);
        desc.format = TextureFormat.depth32float;
        desc.renderTarget = true;
        this.depth = new GPUTexture(desc);
    }

    override advance(seconds: f64): bool {
        let dt = <f32>seconds;
        this.time += dt;
        this.drift += dt * <f32>this.driftSpeed;
        this.pose();
        this.blend();
        return true;
    }

    /** Mouth, blink and smile weights for this moment. */
    pose(): void {
        let w = this.weights;
        w.fill(0);
        if (this.talking) {
            let at = this.time / SHAPE_SECONDS;
            let n = <f32>TALK.length;
            let k = at - Mathf.floor(at / n) * n;
            let i0 = <i32>Mathf.floor(k);
            let t = k - <f32>i0;
            // Ease from one shape into the next, as a viseme stream would.
            let s = t * t * (3 - 2 * t);
            let amount = <f32>this.mouthAmount;
            let a = TALK[i0] + 1;
            let b = TALK[(i0 + 1) % TALK.length] + 1;
            if (TALK[i0] != 0 || i0 < TALK.length - 5) w[a] += amount * (1 - s);
            if (TALK[(i0 + 1) % TALK.length] != 0 || i0 < TALK.length - 6) w[b] += amount * s;
            // The pause at the end of a phrase is a closed, resting mouth.
            if (i0 >= TALK.length - 5) { w[a] = 0; w[b] = 0; w[SIL] = 0; }
        }
        // A blink every few seconds: 0.18 s down and up.
        let phase = this.time % 3.7;
        if (phase < 0.18) w[BLINK] = Mathf.sin(phase / 0.18 * Mathf.PI);
        w[HAPPY] = 0.15;
    }

    /** The anchors as the face is now: rest plus each weighted shape. */
    blend(): void {
        let live = this.live;
        live.set(this.rest);
        let anchors = this.anchors;
        let deltas = this.deltas;
        for (let s = 0; s < this.shapes; s++) {
            let weight = this.weights[s];
            if (weight == 0) continue;
            let base = s * anchors * 4;
            for (let i = 0; i < anchors; i++) {
                let o = i * 4;
                live[o] += deltas[base + o] * weight;
                live[o + 1] += deltas[base + o + 1] * weight;
                live[o + 2] += deltas[base + o + 2] * weight;
            }
        }
        let texture = this.anchorTexture;
        if (texture != null) texture.upload(region, live.buffer);

        let meshLive = this.meshLive;
        meshLive.set(this.meshRest);
        let vertices = this.meshVertices;
        let meshDeltas = this.meshDeltas;
        for (let s = 0; s < this.shapes; s++) {
            let weight = this.weights[s];
            if (weight == 0) continue;
            let base = s * vertices * 3;
            for (let i = 0; i < vertices * 3; i++) meshLive[i] += meshDeltas[base + i] * weight;
        }
        let meshBuffer = this.meshBuffer;
        if (meshBuffer != null) meshBuffer.update(0, meshLive.buffer);
    }

    override draw(renderer: Renderer): void {
        let canvas = this.canvas;
        let pipeline = this.pipeline;
        let atlas = this.atlas;
        let occluder = this.occluder;
        let depthTexture = this.depth;
        let meshBuffer = this.meshBuffer;
        let indexBuffer = this.indexBuffer;
        if (canvas == null || pipeline == null || atlas == null || occluder == null || depthTexture == null) return;
        if (meshBuffer == null || indexBuffer == null) return;
        if (this.group == null) {
            // The atlas decodes after init; bind once it has.
            if (atlas.width == 0) return;
            let view = atlas.view();
            let anchorTexture = this.anchorTexture;
            let normalTexture = this.normalTexture;
            let ubo = this.uniformBuffer;
            let sampler = this.sampler;
            if (view == null || anchorTexture == null || normalTexture == null || ubo == null || sampler == null) return;
            this.group = new GPUBindGroup(
                pipeline.getBindGroupLayout(0),
                [new GPUBindGroupUBO(0, ubo)],
                [
                    new GPUBindGroupTexture(1, anchorTexture.view()),
                    new GPUBindGroupTexture(2, normalTexture.view()),
                    new GPUBindGroupTexture(3, view),
                ],
                [new GPUBindGroupSampler(4, sampler)],
            );
            this.occluderGroup = new GPUBindGroup(occluder.getBindGroupLayout(0), [new GPUBindGroupUBO(0, ubo)]);
        }
        let occluderGroup = this.occluderGroup;
        if (occluderGroup == null) return;
        let group = this.group;
        let ubo = this.uniformBuffer;
        let instances = this.instanceBuffer;
        if (group == null || ubo == null || instances == null) return;

        // Camera on +Z looking at the face; the head turns slowly to show it is 3D.
        let aspect = this.width / Mathf.max(1, this.height);
        let projection = Mat4.perspective(0.5, aspect, 0.1, 20);
        let view = Mat4.lookAt(0, 0.05, 2.6, 0, 0.05, 0, 0, 1, 0);
        let yaw = <f32>this.turn * Mathf.sin(this.time * 0.45);
        let pitch = 0.06 * Mathf.sin(this.time * 0.31);
        let model = Mat4.fromRotationY(yaw) * Mat4.fromRotationX(pitch);
        let viewProj = projection * view;
        let u = this.uniforms;
        viewProj.writeToBuffer(u, 0);
        model.writeToBuffer(u, 64);
        let f = Float32Array.wrap(u);
        f[32] = 0; f[33] = 0.05; f[34] = 2.6; f[35] = 1;
        f[36] = this.drift; f[37] = this.pitch * 1.25; f[38] = this.time; f[39] = <f32>TEX_WIDTH;
        // Ink and glow, as the web head's defaults (#dbe9ff, #5cc8ff).
        f[40] = 0.859; f[41] = 0.914; f[42] = 1; f[43] = 1;
        f[44] = 0.361; f[45] = 0.784; f[46] = 1; f[47] = 1;
        ubo.update(0, u);

        let color = new GPUColorAttachment();
        color.loadOp = LoadOp.clear;
        color.storeOp = StoreOp.store;
        color.clearR = 0.024;
        color.clearG = 0.031;
        color.clearB = 0.047;
        color.clearA = 1;
        let desc = new GPUPassDesc();
        desc.color = [color];
        desc.depthView = depthTexture.view();
        desc.depthLoadOp = LoadOp.clear;
        desc.depthClearValue = 1;
        let pass = canvas.beginRenderPass(desc);
        pass.setPipeline(occluder);
        pass.setBindGroup(0, occluderGroup);
        pass.setVertexBuffer(0, meshBuffer);
        pass.setIndexBuffer(indexBuffer, <u32>IndexFormat.uint32);
        pass.drawIndexed(<u32>this.meshIndices);
        pass.setPipeline(pipeline);
        pass.setBindGroup(0, group);
        pass.setVertexBuffer(0, instances);
        pass.draw(6, <u32>this.glyphs);
        pass.finish();
        renderer.drawImage(canvas.image, this.imageSampler, BlendMode.srcOver, 1);
    }
}
