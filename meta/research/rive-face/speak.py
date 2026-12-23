"""Give her a voice, with Kokoro (Apache 2.0, 82M, runs on a CPU or in a browser).
Usage: speak.py <model dir> <out> [voice] < lines.json   -> <out>.wav, <out>.bin
lines.json: [[seconds, "what to say"], ...]. <out>.bin: f32, 60 frames a second,
16 a frame: 15 viseme weights and the energy. See voice.py, which it replaces.

The model works out how long each sound lasts, but the export keeps that to
itself; expose() adds it to what the model returns, so lips and voice share one clock."""
import json, os, sys, wave
import numpy as np
SR = 24000
VIS = 'sil aa ee ih oh ou pp ff th dd kk ch ss nn rr'.split()
# IPA to mouth, and how strongly.
SOUND = {'p': ('pp', 1), 'b': ('pp', 1), 'm': ('pp', 1), 'f': ('ff', .9), 'v': ('ff', .85), 'θ': ('th', .75), 'ð': ('th', .6), 't': ('dd', .5), 'd': ('dd', .5), 'ɾ': ('dd', .4),
         'k': ('kk', .5), 'ɡ': ('kk', .5), 'g': ('kk', .5), 'ŋ': ('kk', .4), 's': ('ss', .6), 'z': ('ss', .6), 'ʃ': ('ch', .7), 'ʒ': ('ch', .7), 'ʧ': ('ch', .7), 'ʤ': ('ch', .7),
         'n': ('nn', .5), 'l': ('nn', .55), 'ɹ': ('rr', .6), 'r': ('rr', .6), 'w': ('ou', .75), 'j': ('ee', .45), 'h': ('ih', .25),
         'ɑ': ('aa', .62), 'a': ('aa', .55), 'æ': ('aa', .5), 'ʌ': ('aa', .42), 'ɐ': ('aa', .4), 'ɒ': ('oh', .5), 'ɔ': ('oh', .58), 'o': ('oh', .6), 'ʊ': ('ou', .5), 'u': ('ou', .7),
         'ə': ('ih', .38), 'ɚ': ('rr', .5), 'ɜ': ('rr', .55), 'ɛ': ('ee', .45), 'e': ('ee', .5), 'ɪ': ('ih', .5), 'i': ('ee', .6), 'ᵻ': ('ih', .45)}
def expose(d):
    out = d + '/kokoro-timed.onnx'
    if os.path.exists(out): return out
    import onnx
    m = onnx.load(d + '/kokoro-v1.0.fp16.onnx'); g = m.graph
    i = next(k for k, node in enumerate(g.node) if node.name == '/encoder/Clip')
    g.node.insert(i + 1, onnx.helper.make_node('Cast', [g.node[i].output[0]], ['duration'], to=onnx.TensorProto.FLOAT))
    g.output.append(onnx.helper.make_tensor_value_info('duration', onnx.TensorProto.FLOAT, None)); onnx.save(m, out); return out
def mouth(sounds, length, voice):
    """sounds: (ipa, start, end). The mouth leads the sound, and neighbours overlap."""
    n = int(length * 60); track = np.zeros((n, 16)); t = np.arange(n) / 60; held = None
    for ipa, a, b in sounds:
        if ipa in 'ˈˌ': held = a if held is None else held; continue          # a stress mark's time belongs to the vowel after it
        if ipa == 'ː' and last: ipa, a = last[0], last[1]                       # a long vowel is one vowel
        if ipa in SOUND:
            a = a if held is None else held; name, much = SOUND[ipa]; k = VIS.index(name); s = .028
            box = 1 / (1 + np.exp(np.clip(-(t - a + .045) / s * 1.7, -60, 60))) / (1 + np.exp(np.clip((t - b + .035) / s * 1.7, -60, 60)))
            track[:, k] = np.maximum(track[:, k], much * box); last = (ipa, a)
        else: last = None
        held = None
    track[:, 1:6] *= 1 - np.clip(track[:, 6:7] * 1.3, 0, 1) * .85               # lips closed means closed
    e = np.sqrt(np.convolve(voice ** 2, np.ones(800) / 800, 'same'))[::SR // 60][:n]
    track[:len(e), 15] = np.clip(e / np.percentile(e[e > e.max() * .05], 97), 0, 1); return track
if __name__ == '__main__':
    from kokoro_onnx import Kokoro
    d, out = sys.argv[1:3]; who = sys.argv[3] if len(sys.argv) > 3 else 'bf_emma'; lines = json.load(sys.stdin)
    k = Kokoro(expose(d), d + '/voices-v1.0.bin'); said, sounds, end = [], [], 0
    for at, text in lines:
        at = max(at, end + .35); x, _, times = k.create_timed(text, voice=who, lang='en-gb' if who[0] == 'b' else 'en-us')
        said.append((at, x)); sounds += [(s.phoneme, at + s.start, at + s.end) for s in times]; end = at + len(x) / SR
    voice = np.zeros(int((end + .8) * SR))
    for at, x in said: voice[int(at * SR):int(at * SR) + len(x)] += x
    print('no mouth for:', sorted({s for s, _, _ in sounds if s not in SOUND and s not in 'ˈˌː .,!?;:—…'}))
    mouth(sounds, len(voice) / SR, voice).astype('<f4').tofile(out + '.bin')
    w = wave.open(out + '.wav', 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((voice / abs(voice).max() * .9 * 32767).astype('<i2').tobytes())
    print(round(end, 2), 'seconds as', who, '; lines at', [round(a, 2) for a, _ in said])
