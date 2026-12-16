/**
 * The glyph swarm: one instanced draw of billboarded letters.
 *
 * Every glyph's position is computed in the vertex shader from a single
 * progress uniform, mirroring `particlePosition` in `path.ts` term for term.
 * Nothing is simulated and no buffer is rewritten per frame, so a flight costs
 * one draw call and can be scrubbed to any instant.
 */
import {
  CanvasTexture, Color, DataTexture, DynamicDrawUsage, InstancedBufferAttribute, InstancedMesh, LinearFilter, Matrix4, PlaneGeometry,
  Vector2, Vector3, type Texture,
} from 'three';
import { SpriteNodeMaterial } from 'three/webgpu';
import {
  cameraPosition, cos, cross, dot, float, floor, instancedBufferAttribute, instanceIndex, mix, mod,
  select, sin, smoothstep, texture, uniform, uv, varying, vec2, vec3, vec4,
} from 'three/tsl';
import { FLOW_RANK_JITTER, FORMATION_IN, FORMATION_OUT, type FlowShape, type InkMask } from './path';

const ATLAS_GRID = 8;
const ATLAS_CELL = 48;
const DEFAULT_GLYPHS = 'HOLOGLYPHhologlyph0123456789{}[]<>/\\|=+-*#@&%$?!:;.,^~_abcdefxyzAEIOUTRNSM';

/** Anything with a 2D context; injectable so tests need no real canvas. */
export type AtlasCanvasFactory = (size: number) => HTMLCanvasElement | OffscreenCanvas | null;

function defaultCanvas(size: number): HTMLCanvasElement | OffscreenCanvas | null {
  if (typeof OffscreenCanvas !== 'undefined') return new OffscreenCanvas(size, size);
  if (typeof document !== 'undefined') {
    const canvas = document.createElement('canvas');
    canvas.width = size;
    canvas.height = size;
    return canvas;
  }
  return null;
}

/**
 * White glyphs on transparent, one per cell. Where no 2D context exists the
 * atlas degrades to a single opaque texel, so the swarm draws as dots.
 */
export function createGlyphAtlas(glyphs: string = DEFAULT_GLYPHS, factory: AtlasCanvasFactory = defaultCanvas): Texture {
  const size = ATLAS_GRID * ATLAS_CELL;
  type Context = CanvasRenderingContext2D | OffscreenCanvasRenderingContext2D;
  const open = (): { canvas: HTMLCanvasElement | OffscreenCanvas; ctx: Context } | null => {
    try {
      const made = factory(size);
      const context = made?.getContext('2d') as Context | null | undefined;
      return made && context ? { canvas: made, ctx: context } : null;
    } catch {
      return null;
    }
  };
  const opened = open();
  if (!opened) {
    const fallback = new DataTexture(new Uint8Array([255, 255, 255, 255]), 1, 1);
    fallback.needsUpdate = true;
    return fallback;
  }
  const { canvas, ctx } = opened;
  const chars = [...(glyphs.replace(/\s+/g, '') || DEFAULT_GLYPHS)];
  ctx.clearRect(0, 0, size, size);
  ctx.fillStyle = '#fff';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.font = `600 ${Math.round(ATLAS_CELL * 0.78)}px ui-monospace, "SF Mono", Menlo, Consolas, monospace`;
  for (let i = 0; i < ATLAS_GRID * ATLAS_GRID; i++) {
    const ch = chars[i % chars.length] ?? '#';
    ctx.fillText(ch, ((i % ATLAS_GRID) + 0.5) * ATLAS_CELL, (Math.floor(i / ATLAS_GRID) + 0.5) * ATLAS_CELL + 2);
  }
  const atlas = new CanvasTexture(canvas as HTMLCanvasElement);
  atlas.minFilter = LinearFilter;
  atlas.magFilter = LinearFilter;
  atlas.generateMipmaps = false;
  return atlas;
}

export interface SwarmBody {
  /** Body centre and half extent in root space. */
  readonly centre: Vector3;
  readonly radius: number;
}

/** The uniforms a flight writes. All are plain values; none allocates per frame. */
export class GlyphSwarm {
  readonly mesh: InstancedMesh;
  readonly count: number;

  readonly progress = uniform(0);
  readonly window = uniform(0.3);
  readonly landBase = uniform(0.7);
  readonly landSlope = uniform(0.3);
  readonly source = uniform(new Matrix4());
  readonly destination = uniform(new Matrix4());
  readonly sourceScale = uniform(1);
  readonly destinationScale = uniform(1);
  readonly centre = uniform(new Vector3());
  readonly radius = uniform(1);
  readonly axis = uniform(new Vector3(0, 1, 0));
  readonly c1 = uniform(new Vector3());
  readonly c2 = uniform(new Vector3());
  readonly pinch = uniform(0);
  readonly swirl = uniform(0);
  readonly turbulence = uniform(0);
  readonly formation = uniform(0);
  /** 1 parks glyphs at their `slots`, 0 in the index grid. */
  readonly slotted = uniform(0);
  readonly boxMin = uniform(new Vector2());
  readonly boxSize = uniform(new Vector2(1, 1));
  readonly columns = uniform(1);
  readonly rows = uniform(1);
  /** Glyph edge length in root space while on the body. */
  readonly size = uniform(0.01);
  /** Glyph edge length in world units while parked in a formation. */
  readonly formationSize = uniform(0.01);
  readonly swell = uniform(1);
  /** Seconds, free running: drives the shimmer of glyphs held in a formation. */
  readonly time = uniform(0);
  readonly ink = uniform(new Color('#dbe9ff'));
  readonly glow = uniform(new Color('#5cc8ff'));

  /** Per-glyph parking places for a word. Rewritten once per flight, never per frame. */
  private readonly slots: InstancedBufferAttribute;
  /** Glyph homes in root space; the body rewrites the array, `touchHomes` uploads it. */
  private readonly homes: InstancedBufferAttribute;
  /** Surface normals and tones; the body rewrites these too as its text drifts. */
  private readonly surfaces: InstancedBufferAttribute;
  /** Atlas cell per glyph; below zero draws nothing (a space in the text). */
  private readonly cells: InstancedBufferAttribute;
  private readonly atlasNode: { value: Texture };
  private readonly material: SpriteNodeMaterial;
  private atlas: Texture;
  private disposed = false;

  /**
   * @param homes flat XYZ glyph homes in root space, rewritten by the caller as the face moves
   * @param normals flat XYZW: rest normal in root space, and tone (see `body.ts`)
   * @param seeds flat XYZW uniform randoms, one quad per glyph
   */
  constructor(homes: Float32Array, normals: Float32Array, seeds: Float32Array, frame: SwarmBody, atlas: Texture) {
    this.count = Math.floor(homes.length / 3);
    this.atlas = atlas;
    this.centre.value.copy(frame.centre);
    this.radius.value = frame.radius;

    // Explicit InstancedBufferAttributes: the typed-array-with-stride form goes
    // through an interleaved buffer that three r178's WebGL2 backend does not
    // advance per instance, which collapses the whole swarm onto one glyph.
    this.homes = new InstancedBufferAttribute(homes, 3);
    this.homes.setUsage(DynamicDrawUsage);
    const home = instancedBufferAttribute(this.homes);
    this.surfaces = new InstancedBufferAttribute(normals, 4);
    this.surfaces.setUsage(DynamicDrawUsage);
    const surface = instancedBufferAttribute(this.surfaces);
    const seed = instancedBufferAttribute(new InstancedBufferAttribute(seeds, 4));
    const cells = new Float32Array(this.count);
    for (let i = 0; i < this.count; i++) cells[i] = Math.floor((seeds[i * 4 + 3] ?? 0) * ATLAS_GRID * ATLAS_GRID);
    this.cells = new InstancedBufferAttribute(cells, 1);
    const cell_ = instancedBufferAttribute(this.cells);
    this.slots = new InstancedBufferAttribute(new Float32Array(this.count * 2), 2);
    const slot = instancedBufferAttribute(this.slots);

    // --- timing: rank, launch, land, particle-local progress -----------------
    const along = dot(home.sub(this.centre), this.axis);
    const rank = along.div(this.radius.max(1e-6)).mul(0.5).add(0.5).clamp(0, 1)
      .mul(1 - FLOW_RANK_JITTER).add(seed.x.mul(FLOW_RANK_JITTER));
    const launch = this.window.mul(rank);
    const land = this.landBase.add(this.landSlope.mul(rank));
    const u = this.progress.sub(launch).div(land.sub(launch).max(1e-6)).clamp(0, 1).toVar();
    // smootherstep
    const e = u.mul(u).mul(u).mul(u.mul(u.mul(6).sub(15)).add(10)).toVar();
    const env = sin(e.mul(Math.PI)).toVar();

    // --- spine ---------------------------------------------------------------
    const p0 = this.source.mul(vec4(this.centre, 1)).xyz;
    const p3 = this.destination.mul(vec4(this.centre, 1)).xyz;
    const v = float(1).sub(e);
    const spine = p0.mul(v.mul(v).mul(v))
      .add(this.c1.mul(v.mul(v).mul(e).mul(3)))
      .add(this.c2.mul(v.mul(e).mul(e).mul(3)))
      .add(p3.mul(e.mul(e).mul(e)));
    const rawTangent = this.c1.sub(p0).mul(v.mul(v).mul(3))
      .add(this.c2.sub(this.c1).mul(v.mul(e).mul(6)))
      .add(p3.sub(this.c2).mul(e.mul(e).mul(3)));
    const tangentLength = rawTangent.length();
    const tangent = select(tangentLength.greaterThan(1e-6), rawTangent.div(tangentLength.max(1e-6)), vec3(1, 0, 0));

    // --- the body, carried along the spine -------------------------------------
    const sourceOffset = this.source.mul(vec4(home, 1)).xyz.sub(p0);
    const destinationOffset = this.destination.mul(vec4(home, 1)).xyz.sub(p3);
    const blended = mix(sourceOffset, destinationOffset, e);
    const narrowed = float(1).sub(this.pinch.mul(env.max(0).pow(0.7)));
    const angle = this.swirl.mul(env).mul(seed.x.add(0.5));
    const ca = cos(angle);
    const sa = sin(angle);
    const twisted = blended.mul(ca)
      .add(cross(tangent, blended).mul(sa))
      .add(tangent.mul(dot(tangent, blended)).mul(float(1).sub(ca)));
    const phase = u.mul(Math.PI * 2);
    const wander = vec3(
      sin(seed.y.mul(43).add(phase.mul(1.3))),
      cos(seed.z.mul(37).add(phase.mul(1.1))),
      sin(seed.x.mul(29).add(phase.mul(0.9))),
    );
    const body = spine.add(twisted.mul(narrowed)).add(wander.mul(this.turbulence.mul(env)));

    // --- the formation -------------------------------------------------------
    const hold = this.formation
      .mul(smoothstep(FORMATION_IN[0], FORMATION_IN[1], u))
      .mul(float(1).sub(smoothstep(FORMATION_OUT[0], FORMATION_OUT[1], u)))
      .toVar();
    const index = float(instanceIndex);
    const column = mod(index, this.columns);
    const row = mod(floor(index.div(this.columns)), this.rows);
    const cell = vec3(
      this.boxMin.x.add(column.add(0.5).div(this.columns).mul(this.boxSize.x)),
      this.boxMin.y.add(this.boxSize.y).sub(row.add(0.5).div(this.rows).mul(this.boxSize.y)),
      0,
    );
    // A word's parking places come per glyph; the grid's come from the index.
    const place = vec3(this.boxMin.add(slot.mul(this.boxSize)), 0);
    const position = mix(body, mix(cell, place, this.slotted), hold);

    // --- size, tilt, colour --------------------------------------------------
    const bodySize = this.size.mul(mix(this.sourceScale, this.destinationScale, e)).mul(mix(float(1), this.swell, env));
    const flatEdge = mix(bodySize, this.formationSize, hold);

    // --- the head's own light --------------------------------------------------
    // On the head a glyph is lit by where its patch of surface faces: glyphs on
    // the far side fade out, so the head reads as a solid without a mesh behind
    // it. In the air every glyph is lit alike.
    const turnedSource = this.source.mul(vec4(surface.xyz, 0)).xyz;
    const turnedDestination = this.destination.mul(vec4(surface.xyz, 0)).xyz;
    const normal = mix(turnedSource, turnedDestination, e).normalize();
    const toEye = cameraPosition.sub(position).normalize();
    const facing = dot(normal, toEye);
    // A key from the upper left and a sky from above: the brow, the nose, the
    // lips and the chin each shade what is beneath them, which is what makes a
    // cloud of letters read as a face.
    const key = dot(normal, vec3(-0.68, 0.5, 0.53)).max(0);
    const sky = normal.y.mul(0.5).add(0.5);
    const rim = float(1).sub(facing.abs()).pow(3);
    const lit = key.pow(1.25).mul(0.6).add(sky.mul(0.26)).add(0.14).add(rim.mul(0.3));
    const aloft = env.mul(4).clamp(0, 1).max(hold);
    // Fading by facing also thins the pile-up of glyphs along the silhouette.
    const seen = mix(smoothstep(0.04, 0.4, facing).mul(facing.clamp(0, 1).pow(0.5).mul(0.6).add(0.4)), float(1), aloft);
    const tone = surface.w;
    // Halftone: a glyph in shade is smaller as well as fainter.
    // Accented glyphs (lips, irises) are drawn finer, so they outline a shape
    // instead of filling it in: an open mouth has to stay open.
    const fine = float(1).sub(tone.sub(1).clamp(0, 1).mul(0.4));
    const edge = flatEdge.mul(mix(lit.clamp(0, 1).mul(0.2).add(0.85).mul(fine), float(1), aloft));
    // Docked, a glyph stands just proud of the surface it belongs to, so the
    // occluder hides what is behind the head and never the head's own glyphs.
    // Aloft, it is lifted along its own line of sight until it clears the head
    // entirely. That leaves where it is drawn untouched and puts it in front of
    // the occluder, which can therefore stay on for the glyphs still docked.
    const clearance = this.radius.mul(mix(this.sourceScale, this.destinationScale, e)).mul(2.5);
    const proud = position.add(toEye.mul(mix(edge.mul(0.4), clearance, aloft)));

    const material = new SpriteNodeMaterial();
    material.transparent = true;
    material.depthWrite = false;
    material.depthTest = true;
    material.positionNode = proud;
    material.scaleNode = vec2(edge, edge);
    // A glyph tumbles in flight and is upright on the head and in a formation.
    material.rotationNode = env.mul(float(1).sub(hold)).mul(seed.z.sub(0.5)).mul(2.4);

    // Whole numbers, rounded before they are divided: a cell index that
    // arrives a hair short must not fall into the cell before it.
    const glyph = floor(cell_.max(0).add(0.5));
    const atlasRow = floor(glyph.add(0.5).div(ATLAS_GRID));
    const atlasUv = vec2(glyph.sub(atlasRow.mul(ATLAS_GRID)), atlasRow).add(uv()).div(ATLAS_GRID);
    const sample = texture(atlas, atlasUv);
    this.atlasNode = sample as unknown as { value: Texture };
    const vInked = varying(cell_.greaterThanEqual(0).select(float(1), float(0)));
    const vEnv = varying(env);
    // Tone 1 is skin. Above it (an iris) the glyph burns in the glow colour;
    // below it (sclera, pupil) it thins out. Aloft, every glyph is skin.
    const accent = mix(tone.sub(1).clamp(0, 1), float(0), aloft);
    const presence = mix(tone.clamp(0, 1), float(1), aloft);
    // The body's relief shade rides in on the length of the normal.
    const relief = surface.xyz.length();
    const vLit = varying(mix(lit.clamp(0, 1).pow(2.2).mul(1.5).add(0.04).mul(relief.mul(relief)), float(0.85), aloft).mul(seen).mul(presence).add(accent.mul(seen)));
    const vGlow = varying(env.mul(0.7).max(accent).max(mix(rim.mul(0.5), float(0), aloft)));
    // On the head a glyph is the page's ink, lit; in the air it takes the glow
    // colour and thins out, so a dense stream reads as letters, not as a slab.
    // Glyphs differ in brightness in the air, where it reads as sparkle; on the
    // head that variation is noise over the features, so it is mostly ironed out.
    // Held in a formation, the glyphs are at work: a band of light sweeps
    // across them and each flickers on its own beat.
    const sweep = sin(position.x.mul(this.boxSize.x.max(1e-6).reciprocal()).mul(9).sub(this.time.mul(5.5))).mul(0.5).add(0.5);
    const flicker = sin(this.time.mul(seed.z.mul(9).add(4)).add(seed.x.mul(40))).mul(0.5).add(0.5);
    const vWork = varying(mix(float(1), sweep.pow(2).mul(0.55).add(flicker.mul(0.2)).add(0.3), hold));
    const vGrain = varying(mix(seed.y.mul(0.18).add(0.86), seed.y.mul(0.55).add(0.45), aloft));
    material.colorNode = mix(this.ink, this.glow, vGlow.clamp(0, 1)).mul(vGrain.mul(0.5).add(0.6));
    material.opacityNode = sample.a.mul(vLit.clamp(0, 1)).mul(vGrain.mul(0.4).add(0.6)).mul(float(1).sub(vEnv.mul(0.3))).mul(vWork).mul(vInked);

    this.material = material;
    this.mesh = new InstancedMesh(new PlaneGeometry(1, 1), material, this.count);
    this.mesh.name = 'hologlyph_flow_swarm';
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = 3;
    this.mesh.visible = false;
  }

  /**
   * Write one flight's shape. Poses and progress are written by the engine.
   * `formationSize`, when given, overrides the grid-derived glyph edge.
   */
  applyShape(shape: FlowShape, formationSize?: number): void {
    this.window.value = shape.timing.window;
    this.landBase.value = shape.timing.landBase;
    this.landSlope.value = shape.timing.landSlope;
    this.axis.value.set(shape.axis[0], shape.axis[1], shape.axis[2]);
    this.c1.value.set(shape.c1[0], shape.c1[1], shape.c1[2]);
    this.c2.value.set(shape.c2[0], shape.c2[1], shape.c2[2]);
    this.pinch.value = shape.pinch;
    this.swirl.value = shape.swirl;
    this.turbulence.value = shape.turbulence;
    this.formation.value = shape.formation;
    this.boxMin.value.set(shape.box.minX, shape.box.minY);
    this.boxSize.value.set(shape.box.maxX - shape.box.minX, shape.box.maxY - shape.box.minY);
    this.columns.value = shape.columns;
    this.rows.value = shape.rows;
    this.swell.value = shape.swell;
    const cellWidth = (shape.box.maxX - shape.box.minX) / Math.max(1, shape.columns);
    const cellHeight = (shape.box.maxY - shape.box.minY) / Math.max(1, shape.rows);
    this.formationSize.value = Math.min(cellWidth * 1.25, cellHeight) * 0.98;
    const slots = shape.slots;
    if (slots && slots.length >= 2) {
      const target = this.slots.array as Float32Array;
      const pairs = Math.floor(slots.length / 2);
      for (let i = 0; i < this.count; i++) {
        const from = (i % pairs) * 2;
        target[i * 2] = slots[from] ?? 0;
        target[i * 2 + 1] = slots[from + 1] ?? 0;
      }
      this.slots.needsUpdate = true;
      this.slotted.value = 1;
    } else {
      this.slotted.value = 0;
    }
    if (formationSize !== undefined && formationSize > 0) this.formationSize.value = formationSize;
  }

  /** Upload the homes and surfaces after the body has rewritten them. */
  touchHomes(): void {
    this.homes.needsUpdate = true;
    this.surfaces.needsUpdate = true;
  }

  /**
   * Write the head's text: an atlas of its characters and the cell each glyph
   * shows. `sequence` is each glyph's place in the running text (see
   * `GlyphBody.sequence`); glyphs with none keep a character of their own.
   */
  setText(text: string, sequence: Int32Array, factory?: AtlasCanvasFactory): void {
    const line = [...text.replace(/\s+/g, ' ').trim()];
    const letters = [...new Set(line.filter((ch) => ch !== ' '))].slice(0, ATLAS_GRID * ATLAS_GRID);
    if (line.length === 0 || letters.length === 0) return;
    // The atlas is drawn top row first and sampled bottom row first.
    const flip = (i: number): number => (i % ATLAS_GRID) + (ATLAS_GRID - 1 - Math.floor(i / ATLAS_GRID)) * ATLAS_GRID;
    const cellOf = new Map(letters.map((ch, i) => [ch, flip(i)] as const));
    const cells = this.cells.array as Float32Array;
    for (let i = 0; i < this.count; i++) {
      const at = sequence[i] ?? -1;
      if (at < 0) {
        cells[i] = flip((i * 7) % letters.length);
        continue;
      }
      const ch = line[at % (line.length + 1)];
      // The text runs on, a space between one pass and the next.
      cells[i] = ch === undefined || ch === ' ' ? -1 : cellOf.get(ch) ?? flip(at % letters.length);
    }
    this.cells.needsUpdate = true;
    const atlas = createGlyphAtlas(letters.join(''), factory);
    this.atlas.dispose();
    this.atlas = atlas;
    this.atlasNode.value = atlas;
  }

  /** Rasterise text to a coverage mask, or null where no 2D canvas exists. */
  static inkMask(text: string, factory: AtlasCanvasFactory = defaultCanvas): InkMask | null {
    const line = text.replace(/\s+/g, ' ').trim();
    if (!line) return null;
    try {
      const height = 72;
      const font = `800 ${Math.round(height * 0.86)}px ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif`;
      const probe = factory(8)?.getContext('2d') as CanvasRenderingContext2D | null | undefined;
      if (!probe) return null;
      probe.font = font;
      const width = Math.min(1600, Math.max(8, Math.ceil(probe.measureText(line).width) + 8));
      const canvas = factory(Math.max(width, height));
      const ctx = canvas?.getContext('2d') as CanvasRenderingContext2D | null | undefined;
      if (!canvas || !ctx) return null;
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.fillStyle = '#fff';
      ctx.font = font;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(line, width / 2, height / 2 + 2, width - 4);
      const pixels = ctx.getImageData(0, 0, width, height).data;
      const data = new Uint8Array(width * height);
      for (let i = 0; i < data.length; i++) data[i] = (pixels[i * 4 + 3] ?? 0) > 96 ? 1 : 0;
      return { width, height, data };
    } catch {
      return null;
    }
  }

  dispose(): void {
    if (this.disposed) return;
    this.disposed = true;
    this.mesh.removeFromParent();
    this.mesh.geometry.dispose();
    this.material.dispose();
    this.atlas.dispose();
  }
}
