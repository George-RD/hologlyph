"""Pack fitted splats for the renderer. Usage: dress.py <head dir> <fit.npz> <atlas.png> <parts dir>
Writes splats.bin, and the soft letters into the empty half of the atlas."""
import sys, numpy as np
from PIL import Image
sys.path.insert(0, __file__.rsplit('/', 1)[0] if '/' in __file__ else '.')
import paint, splat
P, T, M, kind, shade, h, v = paint.load(sys.argv[1]); s = dict(np.load(sys.argv[2])); out = sys.argv[4]; rng = np.random.default_rng(5)
paint.REST = P; mask = splat.letters(sys.argv[3])
q = P[T]; e1, e2 = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]; n = np.cross(e1, e2); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-15); up = np.array([0, 1., 0]) - n * n[:, 1:2]; bad = np.linalg.norm(up, axis=1) < .1; up[bad] = np.array([0, 0, 1.]) - n[bad] * n[bad, 2:3]
up /= np.linalg.norm(up, axis=1, keepdims=True); right = np.cross(up, n); inv = np.linalg.pinv(np.stack([e1, e2], 2)); R, U = (inv @ right[..., None])[..., 0], (inv @ up[..., None])[..., 0]
t = s['tri']; op = 1 / (1 + np.exp(-s['lo'])); ok = op > .03; t = t[ok]; op = op[ok]; o, ls, a, c, let = [s[k][ok] for k in ('o', 'ls', 'a', 'c', 'let')]
sz = np.exp(ls); ca, sa = np.cos(a)[:, None], np.sin(a)[:, None]; a1 = (ca * R[t] + sa * U[t]) * sz[:, :1]; a2 = (ca * U[t] - sa * R[t]) * sz[:, 1:]
# The pictures were judged through one tone curve and are shown through another: undo the second.
x = np.concatenate([[0], np.geomspace(1e-5, 40, 6000)]); g = np.clip((x * (2.51 * x + .03)) / (x * (2.43 * x + .59) + .14), 0, 1) ** (1 / 2.2); g = g + (g * g * (3 - 2 * g) - g) * .45
want = np.clip(1 - np.exp(-np.exp(c) * 2.2), 0, 1) ** (1 / 2.2); light = np.interp(np.minimum(want, .985), g, x); light += (light @ [[.25], [.6], [.15]] - light) * .34
k = kind[T[t, 0]]
# The pupil is where nothing is written.
at = P[T[t, 0]] + e1[t] * o[:, :1] + e2[t] * o[:, 1:]
for eye in (h[4:8], h[8:12]): op[(k == 3) & (np.hypot(at[:, 0] - eye[0], at[:, 1] - eye[1]) < .205 * eye[3]) & (at[:, 2] > eye[2])] = 0
# A deeper layer: large dim letters, seen only between the ones in front.
area = np.linalg.norm(np.cross(e1, e2), axis=1); area[(kind[T[:, 0]] != 0) | (q.mean(1)[:, 1] < -.47)] = 0; m = 6500; dt = rng.choice(len(area), m, p=area / area.sum()); r = rng.random((m, 2)); r = np.where(r.sum(1, keepdims=True) > 1, 1 - r, r)
nn = paint.normals(P, T); base_ = paint.colour(P, nn, kind, shade, h)[T[dt]].mean(1); lum = base_ @ [.3, .5, .2]; hue = rng.random((m, 1)); tint_ = hue * np.array([.42, .20, .95]) + (1 - hue) * np.array([.08, .42, .85])
hem = paint.ss(-.47, -.38, (P[T[dt, 0]])[:, 1]); da = rng.uniform(-1.2, 1.2, m)[:, None]; ds = np.exp(rng.normal(size=(m, 1)) * .2) * .0085 * np.where(np.linalg.norm((np.abs(q.mean(1)[dt]) - [.09, .178, .22]), axis=1) < .07, .45, 1)[:, None]
deep1 = (np.cos(da) * R[dt] + np.sin(da) * U[dt]) * ds; deep2 = (np.cos(da) * U[dt] - np.sin(da) * R[dt]) * ds
deep = np.stack([np.concatenate([T[dt], (rng.choice([i for i in range(26) if i not in (10, 20)], m) + 64 * 5)[:, None]], 1), np.concatenate([r, (.75 * hem)[:, None], ds], 1), np.concatenate([deep1, deep2], 1), np.concatenate([tint_ * (.018 + .16 * lum[:, None]), 0 * hem[:, None]], 1)], 1)
# Two lights on each cornea. They stay where the lamp puts them while the eye turns under them.
base = len(P); extra = []; rows = []
for eye in (h[4:8], h[8:12]):
    for d, size, bright in (((-.17, .20), .0042, 3.2), ((.17, -.13), .0030, .5)):
        z = np.sqrt(1 - d[0] ** 2 - d[1] ** 2); p = eye[:3] + np.array([d[0], d[1], z]) * eye[3] * 1.01; i = base + len(extra); extra += [p, p + [.01, 0, 0], p + [0, .01, 0]]
        rows.append([[i, i + 1, i + 2, 26 + 64 * 4], [0, 0, .95, size], [size / .01, 0, 0, size / .01], [bright, bright, bright * 1.06, 0]])
# Lids. Skin that is folded away while the eye is open has its own letters, laid
# out on the lid as it is shut: they lie squashed in the fold and open out with
# it, so a blink brings up more writing instead of stretching what was there.
w = np.zeros(33); w[paint.A['blinkL']] = w[paint.A['blinkR']] = 1; shut = P + np.tensordot(w, M, 1); qs = shut[T]; f1, f2 = qs[:, 1] - qs[:, 0], qs[:, 2] - qs[:, 0]; was = np.linalg.norm(np.cross(e1, e2), axis=1); now = np.linalg.norm(np.cross(f1, f2), axis=1)
lid = (now > 1.25 * was) & (kind[T[:, 0]] == 0) & (qs[:, :, 2].mean(1) > .1); print('lid triangles', lid.sum(), 'grow', round(now[lid].sum() / was[lid].sum(), 1), 'times')
cap = np.where(lid[t], sz.max(1) * .62, sz.max(1)); m = 1500; lt = rng.choice(len(now), m, p=np.where(lid, now - was, 0) / np.where(lid, now - was, 0).sum()); r = rng.random((m, 2)); r = np.where(r.sum(1, keepdims=True) > 1, 1 - r, r)
fn = np.cross(f1, f2)[lt]; fn /= np.linalg.norm(fn, axis=1, keepdims=True); fu = np.array([0, 1., 0]) - fn * fn[:, 1:2]; fu /= np.linalg.norm(fu, axis=1, keepdims=True); fr = np.cross(fu, fn); back = np.linalg.pinv(np.stack([f1, f2], 2)[lt]); la = rng.normal(size=m)[:, None] * .35; ls_ = np.exp(rng.normal(size=(m, 1)) * .18) * .0027
l1 = (back @ ((np.cos(la) * fr + np.sin(la) * fu) * ls_)[..., None])[..., 0]; l2 = (back @ ((np.cos(la) * fu - np.sin(la) * fr) * ls_)[..., None])[..., 0]
ln = paint.normals(shut, T); lc = paint.colour(P, ln, kind, shade, h)[T[lt]]; lc = lc[:, 0] * (1 - r.sum(1, keepdims=True)) + lc[:, 1] * r[:, :1] + lc[:, 2] * r[:, 1:]; lc *= np.exp(rng.normal(size=(m, 3)) * [.25, .18, .25] + rng.normal(size=(m, 1)) * .4) * 1.7
lw = np.clip(1 - np.exp(-lc * 2.2), 0, 1) ** (1 / 2.2); lids = np.stack([np.concatenate([T[lt], rng.choice([i for i in range(26) if i not in (10, 20)], m)[:, None]], 1), np.concatenate([r, np.full((m, 1), .85), ls_ / 1.4], 1), np.concatenate([l1, l2], 1), np.concatenate([np.interp(np.minimum(lw, .97), g, x), np.zeros((m, 1))], 1)], 1)
data = np.stack([np.concatenate([T[t], (let + 64 * k)[:, None]], 1), np.concatenate([o, op[:, None], cap[:, None]], 1), np.concatenate([a1, a2], 1), np.concatenate([light, 0 * op[:, None]], 1)], 1)
data = np.concatenate([deep, data, lids, np.array(rows)]); eyes = np.concatenate([P[v:], np.array(extra)]); balls = (len(P) - v) // 2
head = np.zeros(8); head[:5] = [len(data), v, len(eyes), balls, 0]
np.concatenate([head, eyes.ravel(), data.ravel()]).astype('<f4').tofile(out + '/splats.bin')
im = np.array(Image.open(sys.argv[3])); c_ = im.shape[0] // 8
for i in range(26):
    y, x_ = (4 + i // 8) * c_, i % 8 * c_; im[y:y + c_, x_:x_ + c_] = 255; im[y:y + c_, x_:x_ + c_, 3] = np.array(Image.fromarray((mask[i] * 255).clip(0, 255).astype('u1')).resize((c_, c_), Image.BICUBIC))
y, x_ = 7 * c_, 2 * c_; g = np.hypot(*np.meshgrid(*[(np.arange(c_) + .5) / c_ * 2 - 1] * 2)); im[y:y + c_, x_:x_ + c_] = 255; im[y:y + c_, x_:x_ + c_, 3] = 255 * paint.ss(.75, .55, g)   # a full stop, for the light in her eyes
Image.fromarray(im).save(out + '/atlas.png'); print(len(data), 'splats', np.bincount(k), 'size', np.quantile(sz, [.05, .5, .95]).round(4), 'opacity', np.quantile(op, [.1, .5, .9]).round(2))
