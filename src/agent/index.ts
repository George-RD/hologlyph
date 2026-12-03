/**
 * Agent: the head as a resident of a page rather than a widget in a box.
 *
 * One fixed, click-through canvas covers the viewport. The head is docked to
 * whatever element the application names, follows it through layout and
 * scroll, and travels between elements as a swarm of its own glyphs
 * (dec.glyph-flow-presence). `transition()` turns that journey into a screen
 * change: the glyphs tile the view, the application swaps what is underneath,
 * and the head re-forms wherever the new screen wants it.
 */
import type { Disposable, Engine, EngineOptions, FlowBox, FlowEngine, FlowOptions, FlowPose, FlowStyle } from '../contracts';
import { createEngine } from '../core/index.js';

/** A rectangle in CSS pixels, viewport relative, as `getBoundingClientRect` gives. */
export interface AgentRect {
  readonly left: number;
  readonly top: number;
  readonly width: number;
  readonly height: number;
}

/** Where the head should sit: an element, a rectangle, or a function of either. */
export type AgentTarget = Element | AgentRect | (() => Element | AgentRect | null);

export interface DockOptions {
  /** Share of the rectangle left empty around the bust, 0 to 0.9. Default 0.06. */
  readonly padding?: number;
}

export interface AgentFlowOptions extends DockOptions, Pick<FlowOptions, 'style' | 'duration'> {
  /** Glance at the destination before leaving. Default true. */
  readonly anticipate?: boolean;
  /**
   * Something to thread through on the way: the swarm passes through the
   * centre of this target half way, drawn tight as it goes.
   */
  readonly via?: AgentTarget;
}

export interface AgentTransitionOptions extends DockOptions {
  /** Where the head sits on the new screen. Defaults to the current anchor, re-measured. */
  readonly to?: AgentTarget;
  /** `curtain` (default), `marquee` or `word`: the styles whose hold hides a swap. */
  readonly style?: Extract<FlowStyle, 'curtain' | 'marquee' | 'word'>;
  /** What a `word` transition spells across the view, such as the new screen's name. */
  readonly label?: string;
  /**
   * Confine the transition to one element instead of the whole view: the
   * glyphs and the veil cover only its rectangle. For changing one panel, or
   * rewriting one paragraph, while the rest of the screen stays put.
   */
  readonly cover?: AgentTarget;
  readonly duration?: number;
  /** Colour of the veil drawn under the glyphs while the screen swaps; `false` for none. */
  readonly veil?: string | false;
}

export interface AgentOptions {
  /** Where the overlay canvas is appended. Default `document.body`. */
  readonly container?: HTMLElement;
  readonly engineOptions?: EngineOptions;
  /** Supply an engine instead of creating one; the agent then does not dispose it. */
  readonly engine?: Engine;
  readonly zIndex?: number;
  /** Vertical field of view, degrees. Narrow keeps a head at the edge undistorted. */
  readonly fov?: number;
}

export interface Agent extends Disposable {
  readonly engine: Engine;
  readonly canvas: HTMLCanvasElement;
  /** True while the head is in flight. */
  readonly busy: boolean;
  mount(): Promise<void>;
  /** Sit at a target at once and follow it from now on. */
  dock(target: AgentTarget, options?: DockOptions): void;
  /** Travel to a target as a swarm, then follow it. */
  flowTo(target: AgentTarget, options?: AgentFlowOptions): Promise<void>;
  /**
   * Change screens. `swap` runs while the glyphs cover the view; whatever it
   * does to the page is hidden, and the destination is measured afterwards.
   */
  transition(swap: () => void | Promise<void>, options?: AgentTransitionOptions): Promise<void>;
}

const CAMERA_DISTANCE = 10;
const DEFAULT_FOV = 14;
const DEFAULT_PADDING = 0.06;

export interface PoseFitInput {
  readonly rect: AgentRect;
  readonly viewportWidth: number;
  readonly viewportHeight: number;
  readonly fov: number;
  readonly distance: number;
  readonly bounds: NonNullable<FlowEngine['bounds']>;
  readonly padding?: number;
}

/** World units per CSS pixel on the z=0 plane for a camera looking down -z. */
export function worldPerPixel(fov: number, distance: number, viewportHeight: number): number {
  return (2 * distance * Math.tan((fov * Math.PI) / 360)) / Math.max(1, viewportHeight);
}

/**
 * The pose that fits the bust inside a page rectangle, centred. Pure, so the
 * mapping from layout to world can be tested without a browser.
 */
export function poseForRect(input: PoseFitInput): FlowPose {
  const { rect, bounds } = input;
  const wpp = worldPerPixel(input.fov, input.distance, input.viewportHeight);
  const padding = Math.min(0.9, Math.max(0, input.padding ?? DEFAULT_PADDING));
  const bodyW = Math.max(1e-6, bounds.max[0] - bounds.min[0]);
  const bodyH = Math.max(1e-6, bounds.max[1] - bounds.min[1]);
  const scale = Math.max(
    1e-4,
    Math.min((rect.width * (1 - padding) * wpp) / bodyW, (rect.height * (1 - padding) * wpp) / bodyH),
  );
  const cx = (rect.left + rect.width / 2 - input.viewportWidth / 2) * wpp;
  const cy = (input.viewportHeight / 2 - (rect.top + rect.height / 2)) * wpp;
  return {
    x: cx - ((bounds.min[0] + bounds.max[0]) / 2) * scale,
    y: cy - ((bounds.min[1] + bounds.max[1]) / 2) * scale,
    scale,
  };
}

/** Veil opacity over a held flight: up before the hold, down after it. */
export function veilOpacity(progress: number): number {
  const ramp = (a: number, b: number, x: number): number => {
    const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
    return t * t * (3 - 2 * t);
  };
  return ramp(0.2, 0.44, progress) * (1 - ramp(0.56, 0.8, progress));
}

function isElement(value: unknown): value is Element {
  return typeof Element !== 'undefined' && value instanceof Element;
}

function resolveRect(target: AgentTarget | null): AgentRect | null {
  if (!target) return null;
  const value = typeof target === 'function' ? target() : target;
  if (!value) return null;
  const rect = isElement(value) ? value.getBoundingClientRect() : value;
  return rect.width > 0 && rect.height > 0 ? rect : null;
}

function samePose(a: FlowPose, b: FlowPose): boolean {
  return Math.abs(a.x - b.x) < 1e-5 && Math.abs(a.y - b.y) < 1e-5 && Math.abs(a.scale - b.scale) < 1e-6;
}

export function createAgent(options: AgentOptions = {}): Agent {
  return new AgentImpl(options);
}

class AgentImpl implements Agent {
  readonly engine: Engine;
  readonly canvas: HTMLCanvasElement;
  private readonly ownsEngine: boolean;
  private readonly container: HTMLElement;
  private readonly veil: HTMLDivElement;
  private readonly fov: number;

  private anchor: AgentTarget | null = null;
  private anchorPadding = DEFAULT_PADDING;
  private flights = 0;
  private veiled = false;
  private mounted = false;
  private disposed = false;
  private raf = 0;
  private width = 0;
  private height = 0;

  constructor(options: AgentOptions) {
    this.container = options.container ?? document.body;
    this.fov = options.fov ?? DEFAULT_FOV;
    this.engine = options.engine ?? createEngine(options.engineOptions);
    this.ownsEngine = !options.engine;
    const z = options.zIndex ?? 2147483000;

    this.veil = document.createElement('div');
    this.veil.setAttribute('aria-hidden', 'true');
    this.veil.style.cssText =
      `position:fixed;inset:0;pointer-events:none;opacity:0;z-index:${z - 1};will-change:opacity;`;

    this.canvas = document.createElement('canvas');
    this.canvas.setAttribute('aria-hidden', 'true');
    this.canvas.style.cssText =
      `position:fixed;inset:0;width:100vw;height:100vh;pointer-events:none;z-index:${z};`;
  }

  get busy(): boolean {
    return this.flights > 0;
  }

  async mount(): Promise<void> {
    if (this.mounted || this.disposed) return;
    this.mounted = true;
    this.container.append(this.veil, this.canvas);
    this.engine.setCameraPose({ position: [0, 0, CAMERA_DISTANCE], target: [0, 0, 0], fov: this.fov });
    await this.engine.mount(this.canvas, this.container);
    if (this.disposed) return;
    // The agent is a resident, not a scroll reveal: fully emerged from the start.
    this.engine.setScrollProgress(1);
    this.applyInk();
    this.resize();
    window.addEventListener('resize', this.resize);
    this.raf = requestAnimationFrame(this.tick);
  }

  dock(target: AgentTarget, options: DockOptions = {}): void {
    this.anchor = target;
    this.anchorPadding = options.padding ?? DEFAULT_PADDING;
    const pose = this.poseFor(target, this.anchorPadding);
    if (pose) this.engine.flow.place(pose);
  }

  async flowTo(target: AgentTarget, options: AgentFlowOptions = {}): Promise<void> {
    const padding = options.padding ?? DEFAULT_PADDING;
    const pose = this.poseFor(target, padding);
    if (!pose) {
      // Nothing measurable yet: remember the anchor; the tick docks it when it appears.
      this.anchor = target;
      this.anchorPadding = padding;
      return;
    }
    this.flights++;
    this.applyInk();
    try {
      if (options.anticipate !== false) await this.glanceAt(pose);
      this.anchor = target;
      this.anchorPadding = padding;
      const viaRect = resolveRect(options.via ?? null);
      const via = viaRect ? this.boxFor(viaRect) : null;
      await this.engine.flow.flowTo(pose, {
        ...(options.style ? { style: options.style } : {}),
        ...(options.duration !== undefined ? { duration: options.duration } : {}),
        ...(via ? { via: { x: (via.minX + via.maxX) / 2, y: (via.minY + via.maxY) / 2 } } : {}),
      });
    } finally {
      this.flights--;
      this.engine.motion.setHeadTarget(0, 0);
    }
  }

  async transition(swap: () => void | Promise<void>, options: AgentTransitionOptions = {}): Promise<void> {
    const flow = this.engine.flow;
    const padding = options.padding ?? this.anchorPadding;
    this.flights++;
    // Re-read the backdrop each time: the page may have changed theme since mount.
    this.applyInk();
    this.veiled = options.veil !== false;
    if (this.veiled) this.veil.style.background = options.veil || this.backdropColour();
    const cover = resolveRect(options.cover ?? null);
    this.frameVeil(cover);
    const box = cover ? this.boxFor(cover) : null;
    try {
      // Leave for nowhere in particular: the formation does not depend on the
      // destination, which is only known once the new screen has laid out.
      const landed = flow.flowTo(flow.pose, {
        style: options.style ?? 'curtain',
        hold: true,
        ...(options.label ? { text: options.label } : {}),
        ...(box ? { box } : {}),
        ...(options.duration !== undefined ? { duration: options.duration } : {}),
      });
      await flow.reachHold();
      try {
        await swap();
      } finally {
        // The swap may have resized what is being covered; keep it covered.
        if (options.cover) this.frameVeil(resolveRect(options.cover));
        if (options.to) this.anchor = options.to;
        this.anchorPadding = padding;
        // One frame for the new screen's layout to exist before it is measured.
        await new Promise<void>((resolve) => requestAnimationFrame(() => resolve()));
        const pose = this.poseFor(this.anchor, padding);
        if (pose) flow.retarget(pose);
        flow.release();
      }
      await landed;
    } finally {
      this.flights--;
      this.veiled = false;
      this.veil.style.opacity = '0';
    }
  }

  dispose(): void {
    if (this.disposed) return;
    this.disposed = true;
    cancelAnimationFrame(this.raf);
    window.removeEventListener('resize', this.resize);
    if (this.ownsEngine) this.engine.dispose();
    this.canvas.remove();
    this.veil.remove();
  }

  // --- internals -------------------------------------------------------------

  private poseFor(target: AgentTarget | null, padding: number): FlowPose | null {
    const rect = resolveRect(target);
    const bounds = this.engine.flow.bounds;
    if (!rect || !bounds || this.height <= 0) return null;
    return poseForRect({
      rect,
      viewportWidth: this.width,
      viewportHeight: this.height,
      fov: this.fov,
      distance: CAMERA_DISTANCE,
      bounds,
      padding,
    });
  }

  /** Size the veil to a page rectangle, or to the whole view with `null`. */
  private frameVeil(rect: AgentRect | null): void {
    const style = this.veil.style;
    style.inset = 'auto';
    style.left = `${rect ? rect.left : 0}px`;
    style.top = `${rect ? rect.top : 0}px`;
    style.width = rect ? `${rect.width}px` : '100vw';
    style.height = rect ? `${rect.height}px` : '100vh';
  }

  /** A page rectangle as a rectangle on the world z=0 plane. */
  private boxFor(rect: AgentRect): FlowBox {
    const wpp = worldPerPixel(this.fov, CAMERA_DISTANCE, this.height);
    return {
      minX: (rect.left - this.width / 2) * wpp,
      maxX: (rect.left + rect.width - this.width / 2) * wpp,
      minY: (this.height / 2 - (rect.top + rect.height)) * wpp,
      maxY: (this.height / 2 - rect.top) * wpp,
    };
  }

  /**
   * Pale glyphs on a dark page, dark glyphs on a light one. The skin already
   * adapts to the backdrop; the swarm has to match it or it vanishes mid-air.
   */
  private applyInk(): void {
    const match = /rgba?\(([^)]+)\)/.exec(this.backdropColour());
    const [r = 5, g = 7, b = 13] = match ? (match[1] ?? '').split(',').map((v) => Number.parseFloat(v)) : [];
    const luminance = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255;
    if (luminance > 0.55) this.engine.flow.setInk('#1b2a44', '#2f6fd0');
    else this.engine.flow.setInk('#dbe9ff', '#5cc8ff');
  }

  /** Turn the head towards where it is about to go, for a beat. */
  private async glanceAt(pose: FlowPose): Promise<void> {
    const here = this.engine.flow.pose;
    const dx = pose.x - here.x;
    const dy = pose.y - here.y;
    const reach = Math.hypot(dx, dy);
    if (reach < 1e-4) return;
    this.engine.motion.setHeadTarget((dx / reach) * 0.42, (-dy / reach) * 0.22);
    await new Promise<void>((resolve) => setTimeout(resolve, 260));
  }

  private backdropColour(): string {
    const colour = getComputedStyle(this.container).backgroundColor;
    return colour && colour !== 'rgba(0, 0, 0, 0)' && colour !== 'transparent' ? colour : '#05070d';
  }

  private readonly resize = (): void => {
    this.width = window.innerWidth;
    this.height = window.innerHeight;
    this.engine.resize(this.width, this.height);
  };

  /** Follow the anchor through layout and scroll; drive the veil. */
  private readonly tick = (): void => {
    if (this.disposed) return;
    const flow = this.engine.flow;
    if (this.veiled) this.veil.style.opacity = String(veilOpacity(flow.progress));
    if (this.anchor && !(this.veiled && flow.progress <= 0.5)) {
      const pose = this.poseFor(this.anchor, this.anchorPadding);
      if (pose && !samePose(pose, flow.pose)) {
        if (flow.active) flow.retarget(pose);
        else flow.place(pose);
      }
    }
    this.raf = requestAnimationFrame(this.tick);
  };
}
