import { describe, expect, it } from 'vitest';
import { SpectralLipSync, visemesFromSpectrum } from '../src/speech/spectral';

const RATE = 48000;
const BINS = 512;
const HZ = RATE / (BINS * 2);

/** A spectrum with one band of energy centred on `hz`. */
function tone(hz: number, level = 200, width = 150): Uint8Array {
  const bins = new Uint8Array(BINS);
  for (let i = 0; i < BINS; i++) if (Math.abs(i * HZ - hz) <= width) bins[i] = level;
  return bins;
}

const loudest = (weights: Record<string, number>): string =>
  Object.entries(weights).sort((a, b) => b[1] - a[1])[0]?.[0] ?? '';

describe('spectral lip-sync', () => {
  it('keeps the mouth shut in silence and under the noise gate', () => {
    expect(Object.values(visemesFromSpectrum(new Uint8Array(BINS), RATE)).every((w) => w === 0)).toBe(true);
    expect(Object.values(visemesFromSpectrum(tone(900, 12), RATE)).every((w) => w === 0)).toBe(true);
  });

  it('picks the vowel from where the voice sits', () => {
    expect(loudest(visemesFromSpectrum(tone(400, 255, 250), RATE))).toBe('viseme_ou');
    expect(loudest(visemesFromSpectrum(tone(800, 255, 250), RATE))).toBe('viseme_oh');
    expect(loudest(visemesFromSpectrum(tone(1250, 255, 250), RATE))).toBe('viseme_aa');
    expect(loudest(visemesFromSpectrum(tone(2300, 255, 250), RATE))).toBe('viseme_ee');
  });

  it('reads hiss with no voice under it as a sibilant', () => {
    expect(loudest(visemesFromSpectrum(tone(6500, 255, 2000), RATE))).toBe('viseme_ss');
  });

  it('opens further for a louder voice and never past one', () => {
    const quiet = visemesFromSpectrum(tone(1250, 110, 600), RATE).viseme_aa;
    const loud = visemesFromSpectrum(tone(1250, 255, 600), RATE).viseme_aa;
    expect(loud).toBeGreaterThan(quiet);
    const all = visemesFromSpectrum(tone(1250, 255, 3000), RATE);
    expect(Object.values(all).reduce((sum, w) => sum + w, 0)).toBeLessThanOrEqual(1.0001);
  });

  it('eases in, eases out, and hands the remainder to rest', () => {
    const sync = new SpectralLipSync();
    const voice = tone(1250, 255, 600);
    const first = sync.update(1 / 60, voice, RATE).weights;
    for (let i = 0; i < 30; i++) sync.update(1 / 60, voice, RATE);
    const settled = sync.update(1 / 60, voice, RATE).weights;
    expect(first.viseme_aa ?? 0).toBeLessThan(settled.viseme_aa ?? 0);
    expect(sync.active).toBe(true);
    for (let i = 0; i < 60; i++) sync.update(1 / 60, new Uint8Array(BINS), RATE);
    const closed = sync.update(1 / 60, new Uint8Array(BINS), RATE).weights;
    expect(closed.viseme_aa ?? 0).toBeLessThan(0.01);
    expect(closed.viseme_sil ?? 0).toBeGreaterThan(0.98);
    expect(sync.active).toBe(false);
  });

  it('survives degenerate input', () => {
    expect(visemesFromSpectrum(new Uint8Array(2), RATE).viseme_aa).toBe(0);
    expect(visemesFromSpectrum(tone(900), 0).viseme_aa).toBe(0);
  });
});
