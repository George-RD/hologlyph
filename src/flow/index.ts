/**
 * Flow engine: the head as a presence that can be placed and can travel.
 *
 * Until a host places it, the head is the plain rig. Once placed, the rig is
 * hidden and the head is drawn as its glyphs alone: letters pinned to the
 * rig's surface, following its morphs and bones. To move, those same glyphs
 * take to the air, the rig is carried to the destination unseen, and they
 * settle back onto it there (dec.glyph-flow-presence, second revision). A
 * flight is a pure function of one progress value, so it can be held,
 * retargeted and scrubbed.
 */
import { Box3, Euler, Matrix4, Quaternion, Vector3 } from 'three';
import type { FlowBox, FlowEngine, FlowOptions, FlowPose, FlowStage, FlowStyle } from '../contracts';
import { GlyphBody, type GlyphBodySource } from './body';
import {
  FLOW_HANDOVER, flowShape, inkCoverage, sampleInk, wordBox,
  type FlowShape, type Vec3,
} from './path';
import { Occluder } from './occluder';
import { createFlowRng } from './sample';
import { createGlyphAtlas, GlyphSwarm, type AtlasCanvasFactory } from './swarm';

export * from './path';
export { createFlowRng, sampleSurface, sampleTriangles } from './sample';
export type { SurfaceSamples, TriangleSource } from './sample';

export interface FlowEngineOptions {
  /** Glyphs in the swarm. More reads denser; each is one instanced quad. */
  readonly count?: number;
  /** Characters the swarm is drawn from. */
  readonly glyphs?: string;
  readonly seed?: number;
  readonly canvasFactory?: AtlasCanvasFactory;
}

const DEFAULT_COUNT = 22000;
const DEFAULT_DURATION: Record<FlowStyle, number> = {
  stream: 1.7,
  pour: 2.0,
  leap: 1.6,
  curtain: 2.2,
  marquee: 2.0,
  word: 2.6,
};
/** Glyph edge over the spacing between glyphs: above 1 they overlap into a surface. */
const GLYPH_OVERLAP = 1.3;
/** Glyph edge over the gap between rows of the skin's text. */
const GLYPH_LINE = 1.25;
/** How fast the skin's text drifts along its rows, in bust heights a second. */
const DRIFT_SPEED = 0.012;
const HOME: FlowPose = Object.freeze({ x: 0, y: 0, scale: 1 });

interface Flight {
  readonly from: FlowPose;
  to: FlowPose;
  readonly style: FlowStyle;
  readonly duration: number;
  readonly box: FlowBox | undefined;
  /** Parking places and aspect of the word this flight spells, if any. */
  readonly via: Vec3 | undefined;
  readonly word: { readonly slots: Float32Array; readonly aspect: number; readonly coverage: number } | null;
  hold: boolean;
  t: number;
  shape: FlowShape | null;
  readonly resolve: () => void;
  holdWaiters: Array<() => void>;
}

function sanePose(pose: FlowPose): FlowPose {
  const ok = (v: number, fallback: number): number => (Number.isFinite(v) ? v : fallback);
  return { x: ok(pose.x, 0), y: ok(pose.y, 0), scale: Math.max(1e-4, ok(pose.scale, 1)) };
}

export function createFlowEngine(options: FlowEngineOptions = {}): FlowEngine {
  return new FlowEngineImpl(options);
}

class FlowEngineImpl implements FlowEngine {
  private readonly options: FlowEngineOptions;
  private body: GlyphBody | null = null;
  private occluder: Occluder | null = null;
  private stage: FlowStage | null = null;
  private swarm: GlyphSwarm | null = null;
  private box: Box3 | null = null;
  private readonly centre = new Vector3();
  private radius = 1;

  private current: FlowPose = HOME;
  private flight: Flight | null = null;
  private _engaged = false;
  private paused = false;
  private reduced = false;
  private disposed = false;
  private text = '';
  private ink = '#dbe9ff';
  private glow = '#5cc8ff';

  private readonly scratchMatrix = new Matrix4();
  private readonly scratchPosition = new Vector3();
  private readonly scratchQuaternion = new Quaternion();
  private readonly scratchEuler = new Euler(0, 0, 0, 'YXZ');
  private readonly scratchScale = new Vector3();
  private readonly scratchPivot = new Vector3();
  private readonly scratchTurned = new Vector3();

  constructor(options: FlowEngineOptions) {
    this.options = options;
  }

  // --- binding ---------------------------------------------------------------

  bind(stage: FlowStage | null): void {
    if (this.disposed) return;
    this.swarm?.dispose();
    this.swarm = null;
    this.occluder?.dispose();
    this.occluder = null;
    this.body = null;
    this.box = null;
    if (this.stage) this.stage.root.visible = true;
    this.stage = stage;
    if (!stage) return;

    // Measure with the rig at the origin, so every number is in root space
    // whatever pose a previous avatar was left in.
    const box = new Box3();
    const point = new Vector3();
    this.atOrigin(stage, () => {
      for (const mesh of stage.bodies) {
        const attribute = mesh.geometry?.attributes.position;
        if (!attribute) continue;
        for (let i = 0; i < attribute.count; i++) {
          box.expandByPoint(point.fromBufferAttribute(attribute, i).applyMatrix4(mesh.matrixWorld));
        }
      }
    });
    if (box.isEmpty()) return;
    this.box = box;
    box.getCenter(this.centre);
    this.radius = Math.max(1e-4, box.getSize(point).length() * 0.5);
    // A head nobody has placed stays the plain rig and pays nothing for glyphs.
    if (this._engaged) this.materialise();
  }

  /** Run `measure` with the rig's root at the origin, then put it back. */
  private atOrigin(stage: FlowStage, measure: () => void): void {
    const { root } = stage;
    const savedPosition = root.position.clone();
    const savedQuaternion = root.quaternion.clone();
    const savedScale = root.scale.clone();
    root.position.set(0, 0, 0);
    root.quaternion.identity();
    root.scale.set(1, 1, 1);
    root.updateMatrixWorld(true);
    try {
      measure();
    } finally {
      root.position.copy(savedPosition);
      root.quaternion.copy(savedQuaternion);
      root.scale.copy(savedScale);
      root.updateMatrixWorld(true);
    }
  }

  /** Build the glyphs the head is drawn as. Once per avatar, on first use. */
  private materialise(): void {
    const stage = this.stage;
    const box = this.box;
    if (!stage || !box || this.swarm) return;
    const rng = createFlowRng(this.options.seed ?? 0x9e3779b9);
    const count = Math.max(0, Math.floor(this.options.count ?? DEFAULT_COUNT));
    const sources: GlyphBodySource[] = [
      ...stage.bodies.map((mesh) => ({ mesh })),
      ...(stage.eyes ?? []).map((mesh) => ({ mesh, eye: true })),
    ];
    let body: GlyphBody | null = null;
    this.atOrigin(stage, () => {
      body = new GlyphBody(stage.root, sources, count, rng);
    });
    const made = body as GlyphBody | null;
    if (!made || made.count === 0) return;
    this.body = made;

    const seeds = new Float32Array(made.count * 4);
    for (let i = 0; i < seeds.length; i++) seeds[i] = rng();
    const swarm = new GlyphSwarm(
      made.homes, made.normals, seeds, { centre: this.centre, radius: this.radius },
      createGlyphAtlas(this.options.glyphs, this.options.canvasFactory),
    );
    if (made.pitch > 0) {
      // Written in rows: a glyph is as tall as its line.
      swarm.size.value = made.pitch * GLYPH_LINE;
    } else {
      // No rows (eyes alone): edge length from the mean area each glyph owns.
      const size = box.getSize(new Vector3());
      const surface = 2 * (size.x * size.y + size.y * size.z + size.z * size.x) * 0.55;
      swarm.size.value = Math.sqrt(surface / Math.max(1, swarm.count)) * GLYPH_OVERLAP;
    }
    if (this.text) swarm.setText(this.text, made.sequence, this.options.canvasFactory);
    swarm.ink.value.set(this.ink);
    swarm.glow.value.set(this.glow);
    stage.scene.add(swarm.mesh);
    this.swarm = swarm;
    this.occluder = new Occluder(stage.scene, [...stage.bodies, ...(stage.eyes ?? [])]);
    if (this.flight) this.reshape(this.flight);
  }

  // --- state -----------------------------------------------------------------

  get pose(): FlowPose {
    return this.flight ? this.flight.to : this.current;
  }

  get bounds(): FlowEngine['bounds'] {
    const box = this.box;
    return box
      ? { min: [box.min.x, box.min.y, box.min.z], max: [box.max.x, box.max.y, box.max.z] }
      : null;
  }

  get engaged(): boolean {
    return this._engaged;
  }

  get active(): boolean {
    return this.flight !== null;
  }

  get progress(): number {
    return this.flight?.t ?? 0;
  }

  get holding(): boolean {
    const flight = this.flight;
    return flight?.hold === true && flight.t >= FLOW_HANDOVER;
  }

  // --- control ---------------------------------------------------------------

  place(pose: FlowPose): void {
    if (this.disposed) return;
    this._engaged = true;
    this.materialise();
    this.finish(sanePose(pose));
  }

  flowTo(pose: FlowPose, options: FlowOptions = {}): Promise<void> {
    if (this.disposed) return Promise.resolve();
    this._engaged = true;
    this.materialise();
    const to = sanePose(pose);
    // A flight already under way lands at once; the new one leaves from there.
    if (this.flight) this.finish(this.flight.to);
    const style = options.style ?? 'stream';
    const duration = options.duration ?? DEFAULT_DURATION[style];
    if (this.reduced || !this.swarm || !(duration > 0)) {
      // Reduced motion (or nothing to fly): arrive without the journey. A
      // requested hold is still honoured so the caller's swap stays in order.
      this.current = to;
      return Promise.resolve();
    }
    return new Promise<void>((resolve) => {
      const flight: Flight = {
        from: this.current,
        to,
        style,
        duration,
        box: options.box,
        via: options.via && Number.isFinite(options.via.x) && Number.isFinite(options.via.y)
          ? [options.via.x, options.via.y, 0]
          : undefined,
        word: style === 'word' ? this.spell(options.text) : null,
        hold: options.hold === true,
        t: 0,
        shape: null,
        resolve,
        holdWaiters: [],
      };
      this.flight = flight;
      this.reshape(flight);
    });
  }

  retarget(pose: FlowPose): void {
    const flight = this.flight;
    if (!flight) {
      if (this._engaged) this.current = sanePose(pose);
      return;
    }
    flight.to = sanePose(pose);
    this.reshape(flight);
  }

  reachHold(): Promise<void> {
    const flight = this.flight;
    if (!flight?.hold || flight.t >= FLOW_HANDOVER) return Promise.resolve();
    return new Promise<void>((resolve) => flight.holdWaiters.push(resolve));
  }

  release(): void {
    if (this.flight) this.flight.hold = false;
  }

  setPaused(paused: boolean): void {
    this.paused = paused;
  }

  seek(progress: number): void {
    const flight = this.flight;
    if (!flight) return;
    flight.t = Math.min(1, Math.max(0, Number.isFinite(progress) ? progress : 0));
  }

  setInk(color: string, glow?: string): void {
    this.ink = color;
    if (glow) this.glow = glow;
    this.swarm?.ink.value.set(color);
    if (glow) this.swarm?.glow.value.set(glow);
  }

  setText(text: string): void {
    this.text = text;
    if (this.swarm && this.body && text) this.swarm.setText(text, this.body.sequence, this.options.canvasFactory);
  }

  setReducedMotion(reduced: boolean): void {
    this.reduced = reduced;
    if (reduced && this.flight) this.finish(this.flight.to);
  }

  // --- frame -----------------------------------------------------------------

  update(dt: number, rootOffsetY: number): void {
    if (this.disposed || !this._engaged) return;
    const stage = this.stage;
    const flight = this.flight;

    if (flight && !this.paused && dt > 0) {
      const next = flight.t + dt / flight.duration;
      if (flight.hold && flight.t <= FLOW_HANDOVER && next >= FLOW_HANDOVER) {
        flight.t = FLOW_HANDOVER;
      } else if (!(flight.hold && flight.t >= FLOW_HANDOVER)) {
        flight.t = next;
      }
    }
    if (flight && flight.t >= FLOW_HANDOVER && flight.holdWaiters.length > 0) {
      const waiters = flight.holdWaiters;
      flight.holdWaiters = [];
      for (const wake of waiters) wake();
    }
    if (flight && flight.t >= 1 && !this.paused) {
      this.finish(flight.to);
    }

    if (!stage) return;
    const live = this.flight;
    const atSource = live !== null && live.t < FLOW_HANDOVER;
    const rigPose = live ? (atSource ? live.from : live.to) : this.current;

    // The rig.
    this.poseMatrix(rigPose, rootOffsetY, stage, this.scratchMatrix);
    this.scratchMatrix.decompose(this.scratchPosition, this.scratchQuaternion, this.scratchScale);
    stage.root.position.copy(this.scratchPosition);
    stage.root.quaternion.copy(this.scratchQuaternion);
    stage.root.scale.copy(this.scratchScale);
    // Once a host has placed the head it is drawn as its glyphs alone: the rig
    // still animates, unseen, and the glyphs follow its surface.
    const swarm = this.swarm;
    const body = this.body;
    stage.root.visible = !swarm;
    if (!swarm || !body) return;
    swarm.mesh.visible = true;
    swarm.time.value += Math.max(0, dt);
    // The skin's text drifts along its rows; reduced motion holds it still.
    if (!this.reduced && !this.paused) body.drift += Math.max(0, dt) * DRIFT_SPEED;
    this.occluder?.set(true);
    if (!live?.shape) {
      swarm.progress.value = 0;
      this.poseMatrix(this.current, rootOffsetY, stage, swarm.source.value);
      swarm.destination.value.copy(swarm.source.value);
      swarm.sourceScale.value = this.current.scale;
      swarm.destinationScale.value = this.current.scale;
      return;
    }
    swarm.progress.value = live.t;
    this.poseMatrix(live.from, rootOffsetY, stage, swarm.source.value);
    this.poseMatrix(live.to, rootOffsetY, stage, swarm.destination.value);
    swarm.sourceScale.value = live.from.scale;
    swarm.destinationScale.value = live.to.scale;
  }

  sync(): void {
    if (this.disposed || !this._engaged || !this.swarm || !this.body) return;
    this.body.update();
    this.swarm.touchHomes();
  }

  dispose(): void {
    if (this.disposed) return;
    if (this.flight) this.finish(this.flight.to);
    this.disposed = true;
    if (this.stage) this.stage.root.visible = true;
    this.swarm?.dispose();
    this.swarm = null;
    this.occluder?.dispose();
    this.occluder = null;
    this.body = null;
    this.stage = null;
  }

  // --- internals -------------------------------------------------------------

  /** End any flight at `pose`, waking everything that was waiting on it. */
  private finish(pose: FlowPose): void {
    const flight = this.flight;
    this.flight = null;
    this.current = pose;
    if (!flight) return;
    for (const wake of flight.holdWaiters) wake();
    flight.holdWaiters = [];
    flight.resolve();
  }

  /** The visible rectangle of the world z=0 plane. */
  private viewport(stage: FlowStage): FlowBox {
    const camera = stage.camera;
    const distance = Math.max(1e-3, Math.abs(camera.position.z));
    const halfH = Math.tan((camera.fov * Math.PI) / 360) * distance;
    const halfW = halfH * camera.aspect;
    return {
      minX: camera.position.x - halfW,
      maxX: camera.position.x + halfW,
      minY: camera.position.y - halfH,
      maxY: camera.position.y + halfH,
    };
  }

  private bodyCentre(pose: FlowPose): Vec3 {
    return [
      pose.x + this.centre.x * pose.scale,
      pose.y + this.centre.y * pose.scale,
      this.centre.z * pose.scale,
    ];
  }

  /** Turn text into parking places, or null where it cannot be rasterised. */
  private spell(text: string | undefined): Flight['word'] {
    const swarm = this.swarm;
    if (!text || !swarm) return null;
    const mask = GlyphSwarm.inkMask(text, this.options.canvasFactory);
    if (!mask) return null;
    const slots = sampleInk(mask, swarm.count, createFlowRng(0x51ed270b));
    if (slots.length === 0) return null;
    return { slots, aspect: mask.width / mask.height, coverage: inkCoverage(mask) };
  }

  private reshape(flight: Flight): void {
    const stage = this.stage;
    const swarm = this.swarm;
    if (!stage || !swarm) return;
    const viewport = this.viewport(stage);
    const word = flight.word;
    const box = word ? wordBox(flight.box ?? viewport, word.aspect) : flight.box;
    flight.shape = flowShape({
      style: flight.style,
      from: this.bodyCentre(flight.from),
      to: this.bodyCentre(flight.to),
      viewport,
      count: swarm.count,
      ...(box ? { box } : {}),
      ...(word ? { slots: word.slots } : {}),
      ...(flight.via ? { via: flight.via } : {}),
    });
    // Glyphs in a word are sized from the ink each one has to cover.
    const edge = word && box
      ? Math.sqrt(((box.maxX - box.minX) * (box.maxY - box.minY) * word.coverage) / swarm.count) * 1.5
      : undefined;
    swarm.applyShape(flight.shape, edge);
  }

  /**
   * Root matrix for a pose. The rig turns to face the camera from wherever it
   * sits, so a head docked in a corner looks out of the screen rather than
   * past the viewer's shoulder.
   */
  private poseMatrix(pose: FlowPose, rootOffsetY: number, stage: FlowStage, out: Matrix4): Matrix4 {
    const camera = stage.camera;
    const cy = pose.y + this.centre.y * pose.scale;
    const depth = Math.max(1e-3, camera.position.z);
    const yaw = Math.atan2(camera.position.x - pose.x, depth);
    const pitch = -Math.atan2(camera.position.y - cy, depth);
    this.scratchEuler.set(pitch, yaw, 0, 'YXZ');
    this.scratchQuaternion.setFromEuler(this.scratchEuler);
    // Turn about the body centre, not the base, so facing never shifts the head.
    const pivot = this.scratchPivot.copy(this.centre).multiplyScalar(pose.scale);
    const turned = this.scratchTurned.copy(pivot).applyQuaternion(this.scratchQuaternion);
    this.scratchPosition.set(
      pose.x + pivot.x - turned.x,
      pose.y + rootOffsetY * pose.scale + pivot.y - turned.y,
      pivot.z - turned.z,
    );
    this.scratchScale.set(pose.scale, pose.scale, pose.scale);
    return out.compose(this.scratchPosition, this.scratchQuaternion, this.scratchScale);
  }
}
