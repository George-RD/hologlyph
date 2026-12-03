/**
 * Lip-sync from sound alone.
 *
 * A voice agent hands over audio, not phonemes: a WebRTC track, a streamed
 * element, a node in somebody else's audio graph. This turns a frequency
 * spectrum into viseme weights with nothing but arithmetic, so the mouth
 * follows any voice with no model and no latency beyond one analyser frame.
 *
 * It is a heuristic, not recognition. Loudness opens the mouth; where the
 * energy sits between 200 Hz and 3.5 kHz picks the vowel shape (low: rounded,
 * middle: open, high: spread); energy above 4 kHz with little voicing is a
 * sibilant. A provider that supplies real viseme timings should be wired as a
 * `TTSAdapter` instead, which is exact.
 */
import type { VisemeFrame } from '../contracts';

export interface SpectralLipSyncOptions {
  /** Loudness below this is silence, in [0,1] of full scale. */
  readonly gate?: number;
  /** Loudness that opens the mouth fully. */
  readonly ceiling?: number;
  /** Seconds for a shape to rise and to fall. */
  readonly attack?: number;
  readonly release?: number;
}

export type SpectralWeights = {
  viseme_aa: number;
  viseme_oh: number;
  viseme_ou: number;
  viseme_ee: number;
  viseme_ss: number;
};

const SHAPES = ['viseme_aa', 'viseme_oh', 'viseme_ou', 'viseme_ee', 'viseme_ss'] as const;

function bandEnergy(bins: ArrayLike<number>, hzPerBin: number, from: number, to: number): number {
  const first = Math.max(1, Math.floor(from / hzPerBin));
  const last = Math.min(bins.length - 1, Math.ceil(to / hzPerBin));
  if (last < first) return 0;
  let sum = 0;
  for (let i = first; i <= last; i++) {
    const level = (bins[i] ?? 0) / 255;
    sum += level * level;
  }
  return sum / (last - first + 1);
}

const tent = (x: number, lo: number, peak: number, hi: number): number =>
  x <= lo || x >= hi ? 0 : x < peak ? (x - lo) / (peak - lo) : (hi - x) / (hi - peak);

/**
 * Instantaneous mouth shapes for one spectrum. `bins` is an analyser's byte
 * frequency data (0..255 per bin, bin `i` centred on `i * sampleRate / fftSize`).
 */
export function visemesFromSpectrum(
  bins: ArrayLike<number>,
  sampleRate: number,
  options: SpectralLipSyncOptions = {},
): SpectralWeights {
  const out: SpectralWeights = { viseme_aa: 0, viseme_oh: 0, viseme_ou: 0, viseme_ee: 0, viseme_ss: 0 };
  if (bins.length < 8 || !(sampleRate > 0)) return out;
  const hzPerBin = sampleRate / (bins.length * 2);
  const voiced = bandEnergy(bins, hzPerBin, 120, 3500);
  const hiss = bandEnergy(bins, hzPerBin, 4000, 9000);
  const loud = Math.sqrt(Math.max(voiced, hiss));
  const gate = options.gate ?? 0.12;
  const ceiling = Math.max(gate + 1e-3, options.ceiling ?? 0.55);
  const open = Math.min(1, Math.max(0, (loud - gate) / (ceiling - gate)));
  if (open <= 0) return out;

  // Sibilants: the energy is up high and there is little voice under it.
  const sibilance = Math.min(1, Math.max(0, (hiss / (voiced + hiss + 1e-9) - 0.45) / 0.3));

  // Spectral centroid of the voiced band picks the vowel.
  const first = Math.max(1, Math.floor(200 / hzPerBin));
  const last = Math.min(bins.length - 1, Math.ceil(3500 / hzPerBin));
  let weight = 0;
  let moment = 0;
  for (let i = first; i <= last; i++) {
    const level = (bins[i] ?? 0) / 255;
    const power = level * level;
    weight += power;
    moment += power * i * hzPerBin;
  }
  const centroid = weight > 0 ? moment / weight : 0;
  const vowel = open * (1 - sibilance);
  out.viseme_ou = vowel * tent(centroid, 0, 420, 800);
  out.viseme_oh = vowel * tent(centroid, 450, 800, 1200);
  out.viseme_aa = vowel * tent(centroid, 750, 1250, 1900);
  out.viseme_ee = vowel * tent(centroid, 1400, 2200, 3600);
  out.viseme_ss = open * sibilance;
  return out;
}

/** Smooths spectral shapes over time and emits frames a motion engine can take. */
export class SpectralLipSync {
  private readonly options: SpectralLipSyncOptions;
  private readonly held: SpectralWeights = { viseme_aa: 0, viseme_oh: 0, viseme_ou: 0, viseme_ee: 0, viseme_ss: 0 };

  constructor(options: SpectralLipSyncOptions = {}) {
    this.options = options;
  }

  /** Advance by `dt` seconds on a new spectrum; returns the frame to apply. */
  update(dt: number, bins: ArrayLike<number>, sampleRate: number): VisemeFrame {
    const target = visemesFromSpectrum(bins, sampleRate, this.options);
    const attack = Math.max(1e-3, this.options.attack ?? 0.045);
    const release = Math.max(1e-3, this.options.release ?? 0.09);
    const step = Math.max(0, dt);
    let total = 0;
    for (const shape of SHAPES) {
      const goal = target[shape];
      const rate = goal > this.held[shape] ? attack : release;
      this.held[shape] += (goal - this.held[shape]) * (1 - Math.exp(-step / rate));
      total += this.held[shape];
    }
    const weights: Record<string, number> = { ...this.held };
    // Whatever the shapes do not claim is rest, so the mouth closes between words.
    weights.viseme_sil = Math.max(0, 1 - total);
    return { time: 0, weights };
  }

  /** True while the mouth is still visibly open. */
  get active(): boolean {
    return SHAPES.some((shape) => this.held[shape] > 0.01);
  }
}
