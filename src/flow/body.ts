/**
 * The glyph body: the places on the rig's surface where glyphs live, kept
 * up to date as the face moves.
 *
 * The head is drawn as its glyphs and nothing else (dec.glyph-flow-presence,
 * second revision), so the glyphs have to speak, blink and nod. Each one is
 * pinned to a triangle by barycentric weights; every frame its home is
 * recomputed from the mesh's live morph influences and bone matrices. That is
 * a few thousand weighted sums on the CPU, which costs far less than the
 * skinned, morphed, multi-pass mesh it replaces on the GPU.
 */
import {
  Matrix4, Vector3, type BufferAttribute, type InterleavedBufferAttribute, type Mesh, type Object3D,
  type SkinnedMesh,
} from 'three';
import { rowPlace, sliceRows, type RowLine, type RowPlace } from './rows';
import { sampleTriangles, type TriangleSource } from './sample';

/** How a glyph is inked. The shader reads this from the fourth normal component. */
export const TONE_SKIN = 1;
export const TONE_SCLERA = 0.45;
export const TONE_IRIS = 2;
export const TONE_PUPIL = 0;

/** Glyph density of the eyes, relative to the skin's. */
const EYE_DENSITY = 4;
/** A letter's advance along its row, as a fraction of the gap between rows. */
export const ROW_ADVANCE = 0.62;
/** How much travel away from the viewer counts towards a letter's advance. */
const ROW_DEPTH = 0.45;
/** Relief shading: grid cells up the bust, how many cells round a point count as its surroundings. */
const RELIEF_CELLS = 96;
const RELIEF_REACH = 4;
/** Standing this far proud of the surroundings, as a fraction of the bust's height, is full relief. */
const RELIEF_DEPTH = 0.02;
/** How much full relief darkens a hollow and brightens a rise. */
const RELIEF_SHADE = 0.6;
const RELIEF_LIFT = 0.45;
/** Rows across the bust's height in the trial cut that measures the skin's area. */
const TRIAL_ROWS = 72;

/** Morphs that move the lips and little else, and how much of their peak marks a lip. */
const LIP_MORPHS = ['viseme_pp', 'viseme_ou', 'mouth_round'] as const;
const LIP_THRESHOLD = 0.5;
/** How far above the skin tone a full lip glyph sits. */
export const TONE_LIP_ACCENT = 0.8;

/** Iris and pupil radii as fractions of the eyeball's radius. */
const IRIS_RADIUS = 0.5;
const PUPIL_RADIUS = 0.2;

type Attribute = BufferAttribute | InterleavedBufferAttribute;

interface Part {
  readonly mesh: Mesh;
  readonly first: number;
  readonly count: number;
  /** Rest position per sample, mesh local. */
  readonly rest: Float32Array;
  /** Blended morph delta per sample, one array per morph target that moves any of them. */
  readonly deltas: ReadonlyArray<Float32Array | null>;
  /** Four bone indices and weights per sample, or null for a rigid mesh. */
  readonly joints: Uint16Array | null;
  readonly jointWeights: Float32Array | null;
}

export interface GlyphBodySource {
  readonly mesh: Mesh;
  /** Eyes get an iris and pupil painted by position instead of the skin tone. */
  readonly eye?: boolean;
}

/** How far behind the frontmost skin, as a fraction of the bust's height, counts as inside a cavity. */
const CAVITY_DEPTH = 0.012;
/** Cells along the bust's height in the front-depth grid. */
const CAVITY_CELLS = 96;
/** How far in front of the rearmost skin a backward-facing wall must sit to count as inside. */
const CAVITY_BACK = 0.05;

/**
 * Measure the frontmost forward-facing skin over an XY grid, in root space.
 * Returns a lookup giving that depth at a point (the nearest of the 3x3 cells
 * around it, so a steep slope does not read as a cavity), with the rearmost
 * skin of any facing there.
 */
function frontDepths(
  soups: readonly TriangleSource[],
  sources: readonly GlyphBodySource[],
  minY: number,
  span: number,
): (x: number, y: number) => { front: number; back: number } {
  const cell = span / CAVITY_CELLS;
  const depths = new Map<number, number>();
  const backs = new Map<number, number>();
  const key = (cx: number, cy: number): number => (cx + 4096) * 8192 + (cy + 4096);
  for (let s = 0; s < soups.length; s++) {
    const soup = soups[s];
    if (!soup || sources[s]?.eye) continue;
    const p = soup.positions;
    const indices = soup.indices;
    const triangles = Math.floor((indices ? indices.length : p.length / 3) / 3);
    for (let t = 0; t < triangles; t++) {
      const i0 = (indices ? indices[t * 3] ?? 0 : t * 3) * 3;
      const i1 = (indices ? indices[t * 3 + 1] ?? 0 : t * 3 + 1) * 3;
      const i2 = (indices ? indices[t * 3 + 2] ?? 0 : t * 3 + 2) * 3;
      const ux = (p[i1] ?? 0) - (p[i0] ?? 0), uy = (p[i1 + 1] ?? 0) - (p[i0 + 1] ?? 0);
      const vx = (p[i2] ?? 0) - (p[i0] ?? 0), vy = (p[i2 + 1] ?? 0) - (p[i0 + 1] ?? 0);
      const z = ((p[i0 + 2] ?? 0) + (p[i1 + 2] ?? 0) + (p[i2 + 2] ?? 0)) / 3;
      const forwards = ux * vy - uy * vx > 0;
      const low = Math.min(p[i0 + 2] ?? 0, p[i1 + 2] ?? 0, p[i2 + 2] ?? 0);
      // Every cell the triangle's bounds touch, so a triangle larger than a
      // cell leaves no hole for a cavity wall to show through.
      const x0 = Math.floor(Math.min(p[i0] ?? 0, p[i1] ?? 0, p[i2] ?? 0) / cell);
      const x1 = Math.floor(Math.max(p[i0] ?? 0, p[i1] ?? 0, p[i2] ?? 0) / cell);
      const y0 = Math.floor((Math.min(p[i0 + 1] ?? 0, p[i1 + 1] ?? 0, p[i2 + 1] ?? 0) - minY) / cell);
      const y1 = Math.floor((Math.max(p[i0 + 1] ?? 0, p[i1 + 1] ?? 0, p[i2 + 1] ?? 0) - minY) / cell);
      for (let cx = x0; cx <= x1; cx++) {
        for (let cy = y0; cy <= y1; cy++) {
          const k = key(cx, cy);
          const rear = backs.get(k);
          if (rear === undefined || z < rear) backs.set(k, z);
          if (!forwards) continue;
          // The triangle's rearmost corner: it is at least this far forward
          // everywhere, so a slope never passes for a cavity.
          const known = depths.get(k);
          if (known === undefined || low > known) depths.set(k, low);
        }
      }
    }
  }
  return (x, y) => {
    const cx = Math.floor(x / cell);
    const cy = Math.floor((y - minY) / cell);
    let nearest = Infinity;
    let rearmost = Infinity;
    for (let dx = -1; dx <= 1; dx++) {
      for (let dy = -1; dy <= 1; dy++) {
        const k = key(cx + dx, cy + dy);
        const depth = depths.get(k);
        if (depth !== undefined && depth < nearest) nearest = depth;
        const rear = backs.get(k);
        if (rear !== undefined && rear < rearmost) rearmost = rear;
      }
    }
    return { front: nearest === Infinity ? -Infinity : nearest, back: rearmost };
  };
}

export class GlyphBody {
  readonly count: number;
  /** Flat XYZ glyph homes in root space. Rewritten in place by `update()`. */
  readonly homes: Float32Array;
  /** Flat XYZW: surface normal in root space, and the glyph's tone. Rewritten by `update()`. */
  readonly normals: Float32Array;
  /**
   * Each glyph's place in the running text: skin glyphs count on from the top
   * row, reading along each line; eye glyphs have none (-1).
   */
  readonly sequence: Int32Array;
  /** Gap between rows in root space, or 0 where the body has no rows. */
  readonly pitch: number;
  /** How far the text has drifted along its rows, in root space. The caller advances it. */
  drift = 0;

  /** Places pinned to the surface: row anchors, then eye glyphs. */
  private readonly pins: Float32Array;
  private readonly pinNormals: Float32Array;
  /** Lines of text: their anchors' pins, in reading order. */
  private readonly lines: Array<{ first: number; count: number; closed: boolean; rate: number; spacing: number }> = [];
  private readonly linePins: Uint32Array;
  /** Pins that are glyphs in their own right (the eyes), drawn after the lines' glyphs. */
  private readonly loosePins: Uint32Array;

  private readonly parts: Part[] = [];
  private readonly root: Object3D;
  private readonly rootInverse = new Matrix4();
  private readonly meshMatrix = new Matrix4();
  private readonly scratch = new Matrix4();
  private boneMatrices = new Float32Array(0);

  /**
   * Sample `count` glyph homes across the sources by area. The caller must
   * have the root at the origin with world matrices current, so "root space"
   * and "world space" coincide while the rest state is measured.
   */
  constructor(root: Object3D, sources: readonly GlyphBodySource[], count: number, rng: () => number) {
    this.root = root;
    const point = new Vector3();
    const soups: TriangleSource[] = [];
    const usable: GlyphBodySource[] = [];
    for (const source of sources) {
      const attribute = source.mesh.geometry?.attributes.position as Attribute | undefined;
      if (!attribute) continue;
      // Area is measured in root space so parts at different scales share one density.
      const positions = new Float32Array(attribute.count * 3);
      for (let i = 0; i < attribute.count; i++) {
        point.fromBufferAttribute(attribute, i).applyMatrix4(source.mesh.matrixWorld);
        positions[i * 3] = point.x;
        positions[i * 3 + 1] = point.y;
        positions[i * 3 + 2] = point.z;
      }
      soups.push({ positions, indices: source.mesh.geometry.index?.array ?? null });
      usable.push(source);
    }
    // Glyphs are spent where the head is looked at: the front more than the
    // back, the face more than the base of the bust, the eyes most of all.
    let minY = Infinity, maxY = -Infinity;
    for (const soup of soups) {
      for (let i = 1; i < soup.positions.length; i += 3) {
        const y = soup.positions[i] ?? 0;
        if (y < minY) minY = y;
        if (y > maxY) maxY = y;
      }
    }
    const span = Math.max(1e-6, maxY - minY);
    // The skin folds inwards at the mouth and nostrils. Glyphs on those inner
    // walls are hidden at rest but swing into view when the jaw drops, and
    // fill the open mouth with lit letters. So the frontmost forward-facing
    // skin is measured on a grid, and forward-facing skin well behind it
    // (the inside of a cavity) shows no glyphs: an open mouth is an opening.
    const front = frontDepths(soups, usable, minY, span);
    const place: RowPlace = { source: 0, corners: [0, 0, 0], weights: [0, 0, 0] };
    const inCavity = (at: RowPlace): boolean => {
      const p = soups[at.source]?.positions;
      if (!p) return true;
      const i0 = at.corners[0] * 3, i1 = at.corners[1] * 3, i2 = at.corners[2] * 3;
      const [w0, w1, w2] = at.weights;
      const x = (p[i0] ?? 0) * w0 + (p[i1] ?? 0) * w1 + (p[i2] ?? 0) * w2;
      const y = (p[i0 + 1] ?? 0) * w0 + (p[i1 + 1] ?? 0) * w1 + (p[i2 + 1] ?? 0) * w2;
      const z = (p[i0 + 2] ?? 0) * w0 + (p[i1 + 2] ?? 0) * w1 + (p[i2 + 2] ?? 0) * w2;
      const depth = front(x, y);
      if (!(z < depth.front - span * CAVITY_DEPTH)) return false;
      // Behind the face. Skin that looks forwards or sideways there is a
      // cavity wall; skin that looks backwards is one too unless it is the
      // back of the head itself (some rigs cap the throat inside out).
      const ux = (p[i1] ?? 0) - (p[i0] ?? 0), uy = (p[i1 + 1] ?? 0) - (p[i0 + 1] ?? 0), uz = (p[i1 + 2] ?? 0) - (p[i0 + 2] ?? 0);
      const vx = (p[i2] ?? 0) - (p[i0] ?? 0), vy = (p[i2 + 1] ?? 0) - (p[i0 + 1] ?? 0), vz = (p[i2 + 2] ?? 0) - (p[i0 + 2] ?? 0);
      const nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
      const facing = nz / (Math.hypot(nx, ny, nz) || 1);
      return facing > -0.5 || z > depth.back + span * CAVITY_BACK;
    };
    // The skin is written in rows, like lines on a page wrapped round the
    // head. A line that never leaves a cavity is dropped whole.
    const cut = (pitch: number): RowLine[] => sliceRows(soups, pitch, minY, (s) => !usable[s]?.eye, ROW_DEPTH)
      .filter((line) => {
        for (let i = 0; i < line.segments.length; i += 2) {
          const segment = line.segments[i];
          if (!segment) continue;
          place.source = segment.source;
          for (let k = 0; k < 3; k++) {
            place.corners[k] = segment.corners[k] ?? 0;
            place.weights[k] = ((segment.from[k] ?? 0) + (segment.to[k] ?? 0)) * 0.5;
          }
          if (!inCavity(place)) return true;
        }
        return false;
      });
    // A trial cut measures the skin, which settles how far apart rows must be
    // for the glyphs asked for; the eyes take their share by area first.
    const wanted = Math.max(0, Math.floor(count));
    const trial = span / TRIAL_ROWS;
    let skinArea = 0;
    for (const line of cut(trial)) skinArea += line.length * trial;
    let eyeArea = 0;
    for (let s = 0; s < soups.length; s++) {
      const soup = soups[s];
      if (!soup || !usable[s]?.eye) continue;
      const p = soup.positions;
      const indices = soup.indices;
      const triangles = Math.floor((indices ? indices.length : p.length / 3) / 3);
      for (let t = 0; t < triangles; t++) {
        const i0 = (indices ? indices[t * 3] ?? 0 : t * 3) * 3;
        const i1 = (indices ? indices[t * 3 + 1] ?? 0 : t * 3 + 1) * 3;
        const i2 = (indices ? indices[t * 3 + 2] ?? 0 : t * 3 + 2) * 3;
        const ux = (p[i1] ?? 0) - (p[i0] ?? 0), uy = (p[i1 + 1] ?? 0) - (p[i0 + 1] ?? 0), uz = (p[i1 + 2] ?? 0) - (p[i0 + 2] ?? 0);
        const vx = (p[i2] ?? 0) - (p[i0] ?? 0), vy = (p[i2 + 1] ?? 0) - (p[i0 + 1] ?? 0), vz = (p[i2 + 2] ?? 0) - (p[i0 + 2] ?? 0);
        if (ux * vy - uy * vx > 0) eyeArea += 0.5 * Math.hypot(uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx);
      }
    }
    const eyeShare = eyeArea * EYE_DENSITY;
    const eyeWanted = skinArea > 0 ? Math.round(wanted * eyeShare / (eyeShare + skinArea)) : eyeShare > 0 ? wanted : 0;
    const skinWanted = skinArea > 0 ? wanted - eyeWanted : 0;
    const pitch = skinWanted > 0 ? Math.sqrt(skinArea / (ROW_ADVANCE * skinWanted)) : 0;
    // Top row first, so the text reads down the head.
    const rows = pitch > 0 ? cut(pitch).sort((a, b) => b.row - a.row) : [];
    let written = 0;
    for (const line of rows) written += line.length;
    const shares = rows.map((line) => (written > 0 ? skinWanted * line.length / written : 0));
    const letters = shares.map((share) => Math.floor(share));
    let spare = skinWanted - letters.reduce((sum, n) => sum + n, 0);
    for (const i of shares.map((_, index) => index).sort((a, b) => ((shares[b] ?? 0) % 1) - ((shares[a] ?? 0) % 1))) {
      if (spare <= 0) break;
      letters[i] = (letters[i] ?? 0) + 1;
      spare--;
    }
    const skinCount = rows.length > 0 ? skinWanted : 0;
    const eyes = sampleTriangles(soups, eyeWanted, rng, (s, normal) => (usable[s]?.eye && normal[2] > 0 ? 1 : 0));
    this.pitch = skinCount > 0 ? pitch : 0;
    this.count = skinCount + eyes.count;
    const samples = {
      count: this.count,
      source: new Uint16Array(this.count),
      corners: new Uint32Array(this.count * 3),
      weights: new Float32Array(this.count * 3),
    };
    const hidden = new Uint8Array(this.count);
    this.sequence = new Int32Array(this.count).fill(-1);
    let anchor = 0;
    for (let l = 0; l < rows.length; l++) {
      const line = rows[l];
      const n = letters[l] ?? 0;
      if (!line || n === 0) continue;
      const spacing = line.length / n;
      // Rows drift at different rates, as lines of a ticker would.
      const stagger = (((line.row * 0.618) % 1) + 1) % 1;
      this.lines.push({ first: anchor, count: n, closed: line.closed, rate: 0.75 + stagger * 0.5, spacing });
      for (let j = 0; j < n; j++) {
        rowPlace(line, (j + 0.5) * spacing, place);
        samples.source[anchor] = place.source;
        for (let k = 0; k < 3; k++) {
          samples.corners[anchor * 3 + k] = place.corners[k] ?? 0;
          samples.weights[anchor * 3 + k] = place.weights[k] ?? 0;
        }
        hidden[anchor] = inCavity(place) ? 1 : 0;
        this.sequence[anchor] = anchor;
        anchor++;
      }
    }
    samples.source.set(eyes.source, skinCount);
    samples.corners.set(eyes.corners, skinCount * 3);
    samples.weights.set(eyes.weights, skinCount * 3);
    this.homes = new Float32Array(this.count * 3);
    this.normals = new Float32Array(this.count * 4);
    this.pins = new Float32Array(this.count * 3);
    this.pinNormals = new Float32Array(this.count * 4);
    this.linePins = new Uint32Array(skinCount);
    this.loosePins = new Uint32Array(eyes.count);

    // Group samples by source so each part is one contiguous run.
    const order = Array.from({ length: this.count }, (_, i) => i)
      .sort((a, b) => (samples.source[a] ?? 0) - (samples.source[b] ?? 0));
    let cursor = 0;
    for (let s = 0; s < usable.length; s++) {
      const source = usable[s];
      const soup = soups[s];
      if (!source || !soup) continue;
      const first = cursor;
      while (cursor < this.count && samples.source[order[cursor] ?? 0] === s) cursor++;
      const n = cursor - first;
      if (n === 0) continue;
      const mesh = source.mesh;
      const geometry = mesh.geometry;
      const position = geometry.attributes.position as Attribute;
      const vertexNormal = geometry.attributes.normal as Attribute | undefined;
      const rest = new Float32Array(n * 3);
      const corners = new Uint32Array(n * 3);
      const weights = new Float32Array(n * 3);
      const a = new Vector3();
      const b = new Vector3();
      const c = new Vector3();
      for (let i = 0; i < n; i++) {
        const from = order[first + i] ?? 0;
        if (from < skinCount) this.linePins[from] = first + i;
        else this.loosePins[from - skinCount] = first + i;
        for (let k = 0; k < 3; k++) {
          corners[i * 3 + k] = samples.corners[from * 3 + k] ?? 0;
          weights[i * 3 + k] = samples.weights[from * 3 + k] ?? 0;
        }
        const w0 = weights[i * 3] ?? 0, w1 = weights[i * 3 + 1] ?? 0, w2 = weights[i * 3 + 2] ?? 0;
        const i0 = corners[i * 3] ?? 0, i1 = corners[i * 3 + 1] ?? 0, i2 = corners[i * 3 + 2] ?? 0;
        a.fromBufferAttribute(position, i0);
        b.fromBufferAttribute(position, i1);
        c.fromBufferAttribute(position, i2);
        rest[i * 3] = a.x * w0 + b.x * w1 + c.x * w2;
        rest[i * 3 + 1] = a.y * w0 + b.y * w1 + c.y * w2;
        rest[i * 3 + 2] = a.z * w0 + b.z * w1 + c.z * w2;
        // Face normal in root space, from the soup measured above.
        const p = soup.positions;
        const ux = (p[i1 * 3] ?? 0) - (p[i0 * 3] ?? 0), uy = (p[i1 * 3 + 1] ?? 0) - (p[i0 * 3 + 1] ?? 0), uz = (p[i1 * 3 + 2] ?? 0) - (p[i0 * 3 + 2] ?? 0);
        const vx = (p[i2 * 3] ?? 0) - (p[i0 * 3] ?? 0), vy = (p[i2 * 3 + 1] ?? 0) - (p[i0 * 3 + 1] ?? 0), vz = (p[i2 * 3 + 2] ?? 0) - (p[i0 * 3 + 2] ?? 0);
        let nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
        if (vertexNormal) {
          // Smooth shading: the authored vertex normals, blended, turned into
          // root space. The face normal above only settles a degenerate blend.
          a.fromBufferAttribute(vertexNormal, i0).multiplyScalar(w0);
          a.addScaledVector(b.fromBufferAttribute(vertexNormal, i1), w1);
          a.addScaledVector(b.fromBufferAttribute(vertexNormal, i2), w2);
          a.transformDirection(mesh.matrixWorld);
          if (a.lengthSq() > 1e-8) {
            nx = a.x;
            ny = a.y;
            nz = a.z;
          }
        }
        const length = Math.hypot(nx, ny, nz) || 1;
        const g = (first + i) * 4;
        this.pinNormals[g] = nx / length;
        this.pinNormals[g + 1] = ny / length;
        this.pinNormals[g + 2] = nz / length;
        this.pinNormals[g + 3] = hidden[from] ? 0 : TONE_SKIN;
        const h = (first + i) * 3;
        this.pins[h] = (p[i0 * 3] ?? 0) * w0 + (p[i1 * 3] ?? 0) * w1 + (p[i2 * 3] ?? 0) * w2;
        this.pins[h + 1] = (p[i0 * 3 + 1] ?? 0) * w0 + (p[i1 * 3 + 1] ?? 0) * w1 + (p[i2 * 3 + 1] ?? 0) * w2;
        this.pins[h + 2] = (p[i0 * 3 + 2] ?? 0) * w0 + (p[i1 * 3 + 2] ?? 0) * w1 + (p[i2 * 3 + 2] ?? 0) * w2;
      }

      // Morph deltas, blended once per sample. A target that moves none of
      // this part's samples is dropped, so idle targets cost nothing per frame.
      const morphs = (geometry.morphAttributes.position ?? []) as Attribute[];
      const relative = geometry.morphTargetsRelative;
      const deltas: Array<Float32Array | null> = [];
      for (const morph of morphs) {
        const blended = new Float32Array(n * 3);
        let moves = false;
        for (let i = 0; i < n; i++) {
          let dx = 0, dy = 0, dz = 0;
          for (let k = 0; k < 3; k++) {
            const vertex = corners[i * 3 + k] ?? 0;
            const weight = weights[i * 3 + k] ?? 0;
            a.fromBufferAttribute(morph, vertex);
            if (!relative) a.sub(b.fromBufferAttribute(position, vertex));
            dx += a.x * weight;
            dy += a.y * weight;
            dz += a.z * weight;
          }
          blended[i * 3] = dx;
          blended[i * 3 + 1] = dy;
          blended[i * 3 + 2] = dz;
          if (Math.abs(dx) + Math.abs(dy) + Math.abs(dz) > 1e-7) moves = true;
        }
        deltas.push(moves ? blended : null);
      }

      // Lips: the glyphs the lip-shaping morphs move most. They are inked a
      // little hotter, so the mouth can be read while the head talks.
      const dictionary = mesh.morphTargetDictionary;
      if (dictionary && !source.eye) {
        const lipness = new Float32Array(n);
        let most = 0;
        for (const name of LIP_MORPHS) {
          const delta = deltas[dictionary[name] ?? -1];
          if (!delta) continue;
          for (let i = 0; i < n; i++) {
            const moved = Math.hypot(delta[i * 3] ?? 0, delta[i * 3 + 1] ?? 0, delta[i * 3 + 2] ?? 0);
            lipness[i] = (lipness[i] ?? 0) + moved;
            if ((lipness[i] ?? 0) > most) most = lipness[i] ?? 0;
          }
        }
        if (most > 0) {
          for (let i = 0; i < n; i++) {
            const amount = Math.min(1, Math.max(0, ((lipness[i] ?? 0) / most - LIP_THRESHOLD) / (1 - LIP_THRESHOLD)));
            if (amount > 0 && (this.pinNormals[(first + i) * 4 + 3] ?? 0) > 0) this.pinNormals[(first + i) * 4 + 3] = TONE_SKIN + TONE_LIP_ACCENT * Math.sqrt(amount);
          }
        }
      }

      // Skinning: each sample takes the influences of its heaviest corner.
      const skinIndex = geometry.attributes.skinIndex as Attribute | undefined;
      const skinWeight = geometry.attributes.skinWeight as Attribute | undefined;
      const skinned = (mesh as SkinnedMesh).isSkinnedMesh === true && skinIndex && skinWeight;
      let joints: Uint16Array | null = null;
      let jointWeights: Float32Array | null = null;
      if (skinned) {
        joints = new Uint16Array(n * 4);
        jointWeights = new Float32Array(n * 4);
        for (let i = 0; i < n; i++) {
          let heavy = 0;
          for (let k = 1; k < 3; k++) if ((weights[i * 3 + k] ?? 0) > (weights[i * 3 + heavy] ?? 0)) heavy = k;
          const vertex = corners[i * 3 + heavy] ?? 0;
          let sum = 0;
          for (let k = 0; k < 4; k++) {
            joints[i * 4 + k] = skinIndex.getComponent(vertex, k);
            const weight = skinWeight.getComponent(vertex, k);
            jointWeights[i * 4 + k] = weight;
            sum += weight;
          }
          if (sum > 0) for (let k = 0; k < 4; k++) jointWeights[i * 4 + k] = (jointWeights[i * 4 + k] ?? 0) / sum;
          else jointWeights[i * 4] = 1;
        }
      }
      this.parts.push({ mesh, first, count: n, rest, deltas, joints, jointWeights });
      if (source.eye) this.paintEyes(first, n);
    }
    this.emboss(span);
    this.compose();
  }

  /**
   * Shade the skin by relief. Even text has no density to model a face with,
   * so each anchor is compared with the skin around it: what stands proud
   * (nose, brow, lips, chin) is inked heavier, what sits back (eye sockets,
   * the sides of the nose, the line of the mouth) lighter. The shade is
   * carried as the length of the anchor's normal.
   */
  private emboss(span: number): void {
    const { pins, pinNormals, linePins } = this;
    const cell = span / RELIEF_CELLS;
    const heights = new Map<number, number>();
    const key = (cx: number, cy: number): number => (cx + 4096) * 8192 + (cy + 4096);
    for (const pin of linePins) {
      if ((pinNormals[pin * 4 + 2] ?? 0) <= 0 || (pinNormals[pin * 4 + 3] ?? 0) <= 0) continue;
      const k = key(Math.floor((pins[pin * 3] ?? 0) / cell), Math.floor((pins[pin * 3 + 1] ?? 0) / cell));
      const z = pins[pin * 3 + 2] ?? 0;
      const known = heights.get(k);
      if (known === undefined || z > known) heights.set(k, z);
    }
    for (const pin of linePins) {
      if ((pinNormals[pin * 4 + 2] ?? 0) <= 0) continue;
      const cx = Math.floor((pins[pin * 3] ?? 0) / cell), cy = Math.floor((pins[pin * 3 + 1] ?? 0) / cell);
      let sum = 0, n = 0;
      for (let dx = -RELIEF_REACH; dx <= RELIEF_REACH; dx++) {
        for (let dy = -RELIEF_REACH; dy <= RELIEF_REACH; dy++) {
          const z = heights.get(key(cx + dx, cy + dy));
          if (z === undefined) continue;
          sum += z;
          n++;
        }
      }
      if (n === 0) continue;
      const relief = Math.min(1, Math.max(-1, ((pins[pin * 3 + 2] ?? 0) - sum / n) / (span * RELIEF_DEPTH)));
      const shade = 1 + relief * (relief < 0 ? RELIEF_SHADE : RELIEF_LIFT);
      pinNormals[pin * 4] = (pinNormals[pin * 4] ?? 0) * shade;
      pinNormals[pin * 4 + 1] = (pinNormals[pin * 4 + 1] ?? 0) * shade;
      pinNormals[pin * 4 + 2] = (pinNormals[pin * 4 + 2] ?? 0) * shade;
    }
  }

  /**
   * Set every glyph on its line. A glyph sits between two of its line's
   * anchors, and slides from one to the next as the text drifts; on a line
   * with loose ends it fades out at one end and in at the other.
   */
  private compose(): void {
    const { homes, normals, pins, pinNormals, linePins } = this;
    let g = 0;
    for (const line of this.lines) {
      const n = line.count;
      const phase = -(this.drift * line.rate) / line.spacing;
      for (let j = 0; j < n; j++, g++) {
        let f = j + phase;
        f -= Math.floor(f / n) * n;
        let i0 = Math.floor(f);
        let t = f - i0;
        if (i0 >= n) {
          i0 = 0;
          t = 0;
        }
        let fade = 1;
        if (!line.closed && i0 === n - 1) {
          fade = Math.abs(1 - 2 * t);
          t = t < 0.5 ? 0 : 1;
        }
        const a = linePins[line.first + i0] ?? 0;
        const b = linePins[line.first + (i0 + 1) % n] ?? 0;
        const s = 1 - t;
        homes[g * 3] = (pins[a * 3] ?? 0) * s + (pins[b * 3] ?? 0) * t;
        homes[g * 3 + 1] = (pins[a * 3 + 1] ?? 0) * s + (pins[b * 3 + 1] ?? 0) * t;
        homes[g * 3 + 2] = (pins[a * 3 + 2] ?? 0) * s + (pins[b * 3 + 2] ?? 0) * t;
        normals[g * 4] = (pinNormals[a * 4] ?? 0) * s + (pinNormals[b * 4] ?? 0) * t;
        normals[g * 4 + 1] = (pinNormals[a * 4 + 1] ?? 0) * s + (pinNormals[b * 4 + 1] ?? 0) * t;
        normals[g * 4 + 2] = (pinNormals[a * 4 + 2] ?? 0) * s + (pinNormals[b * 4 + 2] ?? 0) * t;
        normals[g * 4 + 3] = ((pinNormals[a * 4 + 3] ?? 0) * s + (pinNormals[b * 4 + 3] ?? 0) * t) * fade;
      }
    }
    for (let i = 0; i < this.loosePins.length; i++, g++) {
      const pin = this.loosePins[i] ?? 0;
      homes[g * 3] = pins[pin * 3] ?? 0;
      homes[g * 3 + 1] = pins[pin * 3 + 1] ?? 0;
      homes[g * 3 + 2] = pins[pin * 3 + 2] ?? 0;
      normals[g * 4] = pinNormals[pin * 4] ?? 0;
      normals[g * 4 + 1] = pinNormals[pin * 4 + 1] ?? 0;
      normals[g * 4 + 2] = pinNormals[pin * 4 + 2] ?? 0;
      normals[g * 4 + 3] = pinNormals[pin * 4 + 3] ?? 0;
    }
  }

  /**
   * Give eye glyphs an iris and a pupil. The eyes look down +Z at rest, so a
   * glyph's tone follows its distance from the eyeball's axis; the glyphs are
   * skinned to the eye bones, so the painted iris turns with the gaze.
   */
  private paintEyes(first: number, count: number): void {
    // Split left from right about the mean X, then measure each ball.
    let meanX = 0;
    for (let i = 0; i < count; i++) meanX += this.pins[(first + i) * 3] ?? 0;
    meanX /= Math.max(1, count);
    for (const side of [-1, 1]) {
      let n = 0, cx = 0, cy = 0, minX = Infinity, maxX = -Infinity;
      for (let i = 0; i < count; i++) {
        const x = this.pins[(first + i) * 3] ?? 0;
        if ((x - meanX) * side < 0) continue;
        n++;
        cx += x;
        cy += this.pins[(first + i) * 3 + 1] ?? 0;
        minX = Math.min(minX, x);
        maxX = Math.max(maxX, x);
      }
      if (n === 0) continue;
      cx /= n;
      cy /= n;
      const radius = Math.max(1e-6, (maxX - minX) * 0.5);
      for (let i = 0; i < count; i++) {
        const g = first + i;
        const x = this.pins[g * 3] ?? 0;
        if ((x - meanX) * side < 0) continue;
        const off = Math.hypot(x - cx, (this.pins[g * 3 + 1] ?? 0) - cy) / radius;
        const front = (this.pinNormals[g * 4 + 2] ?? 0) > 0;
        this.pinNormals[g * 4 + 3] = !front ? TONE_SCLERA
          : off < PUPIL_RADIUS ? TONE_PUPIL
            : off < IRIS_RADIUS ? TONE_IRIS
              : TONE_SCLERA;
      }
    }
  }

  /** Recompute every glyph's home from the rig's live morphs and bones, and the text's drift. */
  update(): void {
    this.root.updateWorldMatrix(true, true);
    this.rootInverse.copy(this.root.matrixWorld).invert();
    const homes = this.pins;
    for (const part of this.parts) {
      const { mesh, rest, count, first } = part;
      const influences = mesh.morphTargetInfluences;
      // Root-from-mesh for a rigid part; per-bone root-from-bind for a skinned one.
      this.meshMatrix.multiplyMatrices(this.rootInverse, mesh.matrixWorld);
      const skinned = mesh as SkinnedMesh;
      const joints = part.joints;
      const jointWeights = part.jointWeights;
      let bones: Float32Array | null = null;
      if (joints && jointWeights && skinned.skeleton) {
        const skeleton = skinned.skeleton;
        const boneCount = skeleton.bones.length;
        if (this.boneMatrices.length < boneCount * 16) this.boneMatrices = new Float32Array(boneCount * 16);
        bones = this.boneMatrices;
        for (let j = 0; j < boneCount; j++) {
          const bone = skeleton.bones[j];
          const inverse = skeleton.boneInverses[j];
          if (!bone || !inverse) continue;
          this.scratch.multiplyMatrices(bone.matrixWorld, inverse).multiply(skinned.bindMatrix);
          // Attached, the mesh's own transform cancels and the bones alone
          // place the surface. (Worked out here rather than read from
          // `bindMatrixInverse`, which three refreshes only when it renders.)
          if (skinned.bindMode === 'detached') {
            this.scratch.premultiply(skinned.bindMatrixInverse).premultiply(this.meshMatrix);
          } else {
            this.scratch.premultiply(this.rootInverse);
          }
          this.scratch.toArray(bones, j * 16);
        }
      }
      const m = this.meshMatrix.elements;
      for (let i = 0; i < count; i++) {
        let x = rest[i * 3] ?? 0, y = rest[i * 3 + 1] ?? 0, z = rest[i * 3 + 2] ?? 0;
        if (influences) {
          for (let t = 0; t < part.deltas.length; t++) {
            const weight = influences[t] ?? 0;
            const delta = part.deltas[t];
            if (weight === 0 || !delta) continue;
            x += (delta[i * 3] ?? 0) * weight;
            y += (delta[i * 3 + 1] ?? 0) * weight;
            z += (delta[i * 3 + 2] ?? 0) * weight;
          }
        }
        let ox = 0, oy = 0, oz = 0;
        if (bones && joints && jointWeights) {
          for (let k = 0; k < 4; k++) {
            const weight = jointWeights[i * 4 + k] ?? 0;
            if (weight === 0) continue;
            const e = (joints[i * 4 + k] ?? 0) * 16;
            ox += weight * ((bones[e] ?? 0) * x + (bones[e + 4] ?? 0) * y + (bones[e + 8] ?? 0) * z + (bones[e + 12] ?? 0));
            oy += weight * ((bones[e + 1] ?? 0) * x + (bones[e + 5] ?? 0) * y + (bones[e + 9] ?? 0) * z + (bones[e + 13] ?? 0));
            oz += weight * ((bones[e + 2] ?? 0) * x + (bones[e + 6] ?? 0) * y + (bones[e + 10] ?? 0) * z + (bones[e + 14] ?? 0));
          }
        } else {
          ox = (m[0] ?? 0) * x + (m[4] ?? 0) * y + (m[8] ?? 0) * z + (m[12] ?? 0);
          oy = (m[1] ?? 0) * x + (m[5] ?? 0) * y + (m[9] ?? 0) * z + (m[13] ?? 0);
          oz = (m[2] ?? 0) * x + (m[6] ?? 0) * y + (m[10] ?? 0) * z + (m[14] ?? 0);
        }
        const h = (first + i) * 3;
        homes[h] = ox;
        homes[h + 1] = oy;
        homes[h + 2] = oz;
      }
    }
    this.compose();
  }
}
