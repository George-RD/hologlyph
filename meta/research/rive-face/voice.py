"""Speak the film's lines with flite, and turn its phoneme timings into the
mouth track the head follows (speech.bin) and a soundtrack (film.wav).
speech.bin: f32, 60 frames a second, 16 per frame: 15 viseme weights, energy."""
import subprocess, sys, wave
import numpy as np
out = sys.argv[1]; SR = 48000; LEN = 43.0
LINES = [(5.3, "Hello. I am made of words."), (8.1, "I can leave on the wind."), (23.6, "Arrive in a storm."),
         (25.7, "And settle, like water."), (34.0, "So wherever you look next,"), (38.9, "I am already there.")]
# viseme order: sil aa ee ih oh ou pp ff th dd kk ch ss nn rr
V = dict(aa=(1,.62),ae=(1,.5),ah=(1,.42),ax=(3,.4),ay=(1,.58),aw=(1,.55),ao=(4,.55),ow=(4,.6),oy=(4,.6),eh=(2,.45),ey=(2,.55),
  iy=(2,.6),ih=(3,.5),uh=(5,.5),uw=(5,.7),w=(5,.75),er=(14,.6),r=(14,.6),l=(13,.55),n=(13,.5),ng=(10,.4),m=(6,1),p=(6,1),b=(6,1),
  f=(7,.9),v=(7,.85),th=(8,.75),dh=(8,.6),d=(9,.5),t=(9,.5),k=(10,.5),g=(10,.5),hh=(3,.25),s=(12,.6),z=(12,.6),sh=(11,.7),ch=(11,.7),jh=(11,.7),y=(2,.45))
n = int(LEN * SR); voice = np.zeros(n); track = np.zeros((int(LEN * 60) + 2, 16)); ft = np.arange(len(track)) / 60
for at, text in LINES:
    said = subprocess.run(["flite", "-voice", "slt", "-psdur", "--setf", "duration_stretch=1.12", "-t", text, "-o", "/tmp/l.wav"], capture_output=True, text=True).stdout
    w = wave.open("/tmp/l.wav"); x = np.frombuffer(w.readframes(w.getnframes()), np.int16) / 32768; r = w.getframerate()
    y = np.interp(np.arange(int(len(x) / r * SR)) / SR, np.arange(len(x)) / r, x); i = int(at * SR); voice[i:i + len(y)] += y
    prev = 0.0
    for tok in said.split():
        ph, end = tok.split(":"); end = float(end)
        if ph in V:
            k, a = V[ph]; a0, a1 = at + prev - .045, at + end - .035   # the mouth leads the sound
            # a soft box: neighbouring sounds overlap, as they do in speech
            s = .028; box = 1 / (1 + np.exp(-(ft - a0) / s * 1.7)) * 1 / (1 + np.exp((ft - a1) / s * 1.7))
            track[:, k] = np.maximum(track[:, k], a * box)
        prev = end
lips = np.clip(track[:, 6:7] * 1.3, 0, 1); track[:, 1:6] *= 1 - lips * .85   # lips closed means closed
hop = SR // 60; e = np.sqrt(np.convolve(voice ** 2, np.ones(1600) / 1600, "same"))[::hop][:len(track)]
track[:len(e), 15] = np.clip(e / (e.max() + 1e-9) * 1.3, 0, 1)
track.astype("<f4").tofile(out + "/speech.bin")

rng = np.random.default_rng(4); T = np.arange(n) / SR
def band(lo, hi, seed):
    f = np.fft.rfftfreq(n, 1 / SR); g = np.random.default_rng(seed).normal(size=n); G = np.fft.rfft(g)
    G *= np.exp(-(np.log((f + 1) / np.sqrt(lo * hi)) / np.log(hi / lo) * 2) ** 2); o = np.fft.irfft(G, n); return o / o.std()
def env(*pts): return np.interp(T, [p[0] for p in pts], [p[1] for p in pts])
gust = .7 + .3 * np.sin(T * 2.1) * np.sin(T * .83 + 1)
wind = (band(250, 900, 1) * .6 + band(900, 2600, 2) * .25) * env((8.8,0),(10.6,1),(12.6,.8),(14.5,0),(36,0),(37,.8),(38.6,0)) * gust * .10
storm = (band(60, 300, 3) + band(300, 1200, 5) * .5) * env((17.2,0),(19.5,1),(22.6,.9),(24.4,.12),(26,0)) * gust * .11
water = (band(500, 3500, 6) * .5 + band(120, 500, 7)) * env((0,.35),(1.5,.4),(3.2,.9),(5.2,.0),(27.2,0),(28.8,1),(31,.4),(32.6,.8),(34.2,0)) * (.75 + .25 * np.sin(T * 1.3)) * .05
thunder = np.zeros(n)
for t0, a in ((19.2, .5), (20.7, .7), (22.35, 1.0)):
    d = np.clip(T - t0, 0, None); on = T >= t0
    thunder += on * a * (band(35, 160, int(t0 * 10)) * np.exp(-d * 1.5) * .3 + band(400, 4000, int(t0 * 7)) * np.exp(-d * 14) * .16)
pad = sum(np.sin(2 * np.pi * f * T + p) * (.6 + .4 * np.sin(T * w + p)) for f, p, w in ((55,0,.21),(82.4,1,.17),(110,2,.13),(164.8,3,.19),(246.9,4,.11))) * .012 * env((0,0),(3,1),(40.5,1),(43,0))
wet = np.zeros(n)
for d, g in ((.031,.25),(.047,.2),(.083,.16),(.127,.12),(.211,.08),(.317,.05)):
    k = int(d * SR); wet[k:] += voice[:-k] * g
mix = voice * .85 + wet + wind + storm + water + thunder + pad
mix = np.tanh(mix * 1.15) ; mix /= abs(mix).max() / .92
w = wave.open(out + "/film.wav", "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix * 32767).astype("<i2").tobytes())
print("frames", len(track), "peaks", track.max(0).round(2))
