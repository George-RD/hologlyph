"""Give the exported head its muscles. Usage: muscles.py <exported dir> <ICT dir> <out dir>

The export carries finished poses: a whole mouth for each sound, with the jaw
built in, and both sides of the face at once. This replaces them with the
movements they were made of, straight from the scan (ICT-FaceKit, the sources
pinned in tools/asset-pipeline/ict-source-manifest.json), at the size they were
measured. The order here is the order of the names in face.as."""
import sys
import numpy as np
from scipy.spatial import cKDTree

BOTH = lambda name, w=1.: {name + '_L': w, name + '_R': w}
MUSCLES = [
    ('jaw', {'jawOpen': 1}),
    ('seal', {'mouthClose': 1}),          # closes the lips over an open jaw: used in step with it
    ('press', {}), ('tuck', {}),          # made in sculpt.py
    ('funnel', {'mouthFunnel': 1}), ('pucker', {'mouthPucker': 1, **BOTH('mouthLowerDown', .18)}),   # alone, it folds the lips past each other
    ('smileL', {'mouthSmile_L': 1}), ('smileR', {'mouthSmile_R': 1}),
    ('stretch', BOTH('mouthStretch')), ('dimple', BOTH('mouthDimple')),
    ('frown', BOTH('mouthFrown')),
    ('upper', BOTH('mouthUpperUp')), ('lower', BOTH('mouthLowerDown')),
    ('shrug', {'mouthShrugLower': 1, 'mouthShrugUpper': .6}),
    ('zip', {'mouthClose': 1}),           # the same as seal, but only at the corners
    ('sway', {'mouthLeft': 1, 'jawLeft': .4}),   # the one that also runs backwards
    ('blinkL', {'eyeBlink_L': 1.18}), ('blinkR', {'eyeBlink_R': 1.18}),   # her eyes are larger than the scan's
    ('arcL', {}), ('arcR', {}),           # keeps a lid outside the eye half way down
    ('squintL', {'eyeSquint_L': 1}), ('squintR', {'eyeSquint_R': 1}),
    ('wide', BOTH('eyeWide')), ('down', BOTH('eyeLookDown')), ('up', BOTH('eyeLookUp')),
    ('cheekL', {'cheekSquint_L': 1, 'cheekRaiser_L': .4}), ('cheekR', {'cheekSquint_R': 1, 'cheekRaiser_R': .4}),
    ('frownIn', BOTH('browDown')), ('browIn', BOTH('browInnerUp')),
    ('browL', {'browOuterUp_L': 1}), ('browR', {'browOuterUp_R': 1}),
    ('sneer', BOTH('noseSneer')),
]
if __name__ == '__main__':
    src, ict, out = sys.argv[1:4]
    def points(name): return np.array([l.split()[1:4] for l in open(f'{ict}/{name}.obj') if l.startswith('v ')], float)
    plain = points('generic_neutral_mesh'); lo, hi = plain.min(0), plain.max(0); scale = 1 / (hi[1] - lo[1]); plain = (plain - (lo + hi) / 2) * scale
    cache = {}
    def moved(name):
        if name not in cache: cache[name] = (points(name) - (lo + hi) / 2) * scale - plain
        return cache[name]
    b = np.fromfile(src + '/skin.bin', '<f4'); v, count, old = int(b[0]), int(b[1]), int(b[2])
    mesh = b[4:4 + v * 6].reshape(v, 6); was = b[4 + v * 6:4 + v * 6 + old * v * 6].reshape(old, v, 6)[:, :, :3]; tri = b[-count:].astype(int).reshape(-1, 3)
    p = mesh[:, :3].astype(float)
    far, which = cKDTree(plain).query(p); assert far.max() < 1e-5, far.max()

    # Which triangle each letter rides, told apart by how it moved before: the two
    # sides of a lid lie together and go different ways.
    h = np.fromfile(src + '/head.bin', '<f4'); n = int(h[0]); at = 16 + n * 8
    rest = h[16:at].reshape(n, 8)[:, :3].astype(float); did = h[at:at + old * n * 3].reshape(old, n, 3); record = h[at + old * n * 3:]
    A, B, C = p[tri[:, 0]], p[tri[:, 1]], p[tri[:, 2]]
    _, near = cKDTree((A + B + C) / 3).query(rest, 24)
    e0, e1, e2 = (B - A)[near], (C - A)[near], rest[:, None] - A[near]
    d00, d01, d11, d20, d21 = (e0 * e0).sum(-1), (e0 * e1).sum(-1), (e1 * e1).sum(-1), (e2 * e0).sum(-1), (e2 * e1).sum(-1)
    den = np.maximum(d00 * d11 - d01 * d01, 1e-18)
    bar = np.stack([1 - (d11 * d20 - d01 * d21 + d00 * d21 - d01 * d20) / den, (d11 * d20 - d01 * d21) / den, (d00 * d21 - d01 * d20) / den], -1)
    bar = np.clip(bar, 0, None); bar /= bar.sum(-1, keepdims=True)
    corner = tri[near]
    miss = np.linalg.norm((p[corner] * bar[..., None]).sum(2) - rest[:, None], axis=-1)
    for s in range(1, old): miss += .3 * np.linalg.norm((was[s][corner] * bar[..., None]).sum(2) - did[s][:, None], axis=-1)
    best = miss.argmin(1); every = np.arange(n); corner = corner[every, best]; bar = bar[every, best]
    off = miss[every, best][:int(h[1])]; print('skin letters more than 0.002 from where the export had them:', int((off > .002).sum()), 'of', len(off))

    # Normals from the welded surface, so no seam shows when it moves.
    _, weld = np.unique(which, return_inverse=True)
    def normals(q):
        f = np.cross(q[tri[:, 1]] - q[tri[:, 0]], q[tri[:, 2]] - q[tri[:, 0]]); t = np.zeros((weld.max() + 1, 3))
        for k in range(3): np.add.at(t, weld[tri[:, k]], f)
        return (t / np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-12))[weld]
    N = normals(p); shapes = len(MUSCLES)
    letters = np.zeros((shapes, n, 3), '<f4'); skin = np.zeros((shapes, v, 6), '<f4')
    for s, (name, recipe) in enumerate(MUSCLES):
        if not recipe: continue
        d = sum(moved(k)[which] * w for k, w in recipe.items())
        if name == 'zip':
            x = np.abs(p[:, 0]); d = d * (lambda k: k * k * (3 - 2 * k))(np.clip((x - .012) / .075, 0, 1))[:, None]
        skin[s, :, :3] = d; skin[s, :, 3:] = normals(p + d) - N
        letters[s] = (d[corner] * bar[..., None]).sum(1)
        letters[s, int(h[1]):] = 0            # those on the eyes stay on them
    h[2] = shapes; np.concatenate([h[:at], letters.ravel(), record]).astype('<f4').tofile(out + '/head.bin')
    b[2] = shapes; np.concatenate([b[:4 + v * 6], skin.ravel(), b[-count:]]).astype('<f4').tofile(out + '/skin.bin')
    print(shapes, 'muscles;', {name: float(np.abs(skin[s, :, :3]).max().round(3)) for s, (name, _) in enumerate(MUSCLES)})
