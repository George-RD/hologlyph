"""Give her ears. Usage: ears.py <head dir in> <head dir out>    (before even.py, which then writes on them as on the rest of her)

The scan's own ears are cut out, the side of her head is closed over smoothly where they stood, and a pair is
modelled on it: a height over the side of her head, one number for every place (z, y), so that a level line of writing can
run from her cheek over the ear and on behind it without a break. `form` is the whole of the modelling; even.py
asks it for the light too."""
import os, sys, shutil, numpy as np
from scipy.interpolate import CubicSpline, RBFInterpolator
here = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [here, here + '/../parts']
from paint import ss
# The outline from the side, (z, y), from where the rim leaves her temple, over the top, down behind and round the lobe to her jaw.
EDGE = np.array([(-.016, .158), (-.019, .182), (-.030, .203), (-.050, .2145), (-.071, .211), (-.087, .195), (-.0935, .173), (-.091, .150), (-.083, .127), (-.0715, .108), (-.0620, .094), (-.0565, .082), (-.0480, .0725), (-.0365, .0695), (-.0265, .0750), (-.0205, .0870), (-.0150, .104), (-.011, .122), (-.012, .140)])
HUB = np.array([-.042, .134])
_a = np.unwrap(np.arctan2(EDGE[:, 1] - HUB[1], -(EDGE[:, 0] - HUB[0]))); _r = np.hypot(*(EDGE - HUB).T); _o = np.argsort(_a)
_t = np.linspace(-np.pi, np.pi, 400, endpoint=False); _s = CubicSpline(np.append(_a[_o], _a[_o][0] + 2 * np.pi), np.append(_r[_o], _r[_o][0]), bc_type='periodic')(_t)
FAR = np.array([_s.mean()] + [f for k in range(1, 8) for f in (2 * (_s * np.cos(k * _t)).mean(), 2 * (_s * np.sin(k * _t)).mean())])   # the same fifteen numbers are in letters.wgsl (EAR_FAR)
def _far(a): return FAR[0] + sum(FAR[2 * k - 1] * np.cos(k * a) + FAR[2 * k] * np.sin(k * a) for k in range(1, 8))
def polar(z, y):
    """How far out from the middle of the ear, 1 at its edge, and which way: 0 straight back, a quarter turn up."""
    a = np.arctan2(y - HUB[1], -(z - HUB[0])); return np.hypot(y - HUB[1], z - HUB[0]) / _far(a), a
def bell(x, m, w): return np.exp(-((x - m) / w) ** 2)
def form(z, y):
    """How far she stands out here past the side of her head, and how open to the light it is (1 all, 0 none). Only the
    broad form: the folds are finer than her writing and are in the light alone (`earFold` in letters.wgsl)."""
    r, a = polar(z, y); front = .002 - .10 * (y - .12); s = np.clip((front - z) / .092, 0, 1.2)
    lobe = ss(.122, .092, y); behind = ss(-1.9, -1.2, a) * ss(2.55, 1.9, a)         # behind: where there is a rim, not where she joins her cheek
    lift = (.0390 - .0105 * lobe) * s ** (1.45 - .4 * lobe) * (1 - .06 * ss(.190, .216, y))   # close to her head in front, and standing off it further back, where it faces us
    bowl = ss(.50, .15, r) * (1 - lobe)
    h = lift + .0020 * bell(r, .90, .12) * behind * (1 - lobe) - .0040 * bowl + .0025 * np.exp(-((z + .0165) / .010) ** 2 - ((y - .126) / .014) ** 2)
    # Round the back it turns over and falls to her head; in front it is one with her cheek.
    fall = np.where(behind > 0, ss(1.055, .985, r) , 1.) * behind + (1 - behind) * ss(1.15, .75, r)
    return np.where(r < 1.3, h * fall, 0.), 1 - np.clip(.75 * bowl + .35 * bell(r, .73, .08) * behind * (1 - lobe), 0, 1)

def on_ear(x, y, z):
    """1 on an ear, 0 off it, soft over the last of her cheek."""
    return ss(1.30, 1.05, polar(z, y)[0]) * (np.abs(x) > .17)

MIDDLE, HALF = np.array([-.050, .120]), np.array([.088, .122])   # what is taken out and closed over
if __name__ == '__main__':
    import trimesh
    src, out = sys.argv[1:3]; os.makedirs(out, exist_ok=True)
    b = np.fromfile(src + '/skin.bin', '<f4'); v, c, s = int(b[0]), int(b[1]), int(b[2]); mesh = b[4:4 + v * 6].reshape(v, 6); moves = b[4 + v * 6:4 + v * 6 + s * v * 6].reshape(s, v, 6); T = b[-c:].astype(int).reshape(-1, 3); shade = np.fromfile(src + '/shade.bin', '<f4').reshape(v, 4)
    P = mesh[:, :3].astype(float); off = np.hypot((P[:, 2] - MIDDLE[0]) / HALF[0], (P[:, 1] - MIDDLE[1]) / HALF[1]); side = (np.abs(P[:, 0]) > .12) & (np.linalg.norm(mesh[:, 3:], axis=1) > .85)
    ear = side & (off < .90); T = T[~ear[T].any(1)]; skin = trimesh.Trimesh(P, T, process=False)
    # Rings from the middle of the ear to its edge, close together where it turns over, then out to under her own skin.
    A = 72; turn = np.arange(A) / A * 2 * np.pi; near = np.concatenate([np.linspace(0, .84, 15)[1:], np.linspace(.87, 1.07, 11)]); more = [np.zeros((0, 6))]; add_m = []; add_t = []; at = v
    for w in (-1, 1):
        q = [HUB[None]]
        for r in near: q.append(HUB + np.column_stack([-np.cos(turn), np.sin(turn)]) * (r * _far(turn))[:, None])
        edge = q[-1]; rim_ = MIDDLE + np.column_stack([-np.cos(turn), np.sin(turn)]) * HALF * 1.22
        for k in np.linspace(0, 1, 7)[1:]: q.append(edge + (rim_ - edge) * k)
        q = np.concatenate(q); n = len(q); rings = (n - 1) // A
        around = np.flatnonzero(side & (P[:, 0] * w > 0) & (off > .92) & (off < 1.35)); _, u = np.unique(P[around][:, [2, 1]].round(4), axis=0, return_index=True); around = around[u]
        fit = lambda val, sm: RBFInterpolator(P[around][:, [2, 1]] * 10, val, neighbors=None, smoothing=sm, kernel='thin_plate_spline')(q * 10)
        shell = fit(np.abs(P[around, 0]), 1e-4); far = np.hypot((q[:, 0] - MIDDLE[0]) / HALF[0], (q[:, 1] - MIDDLE[1]) / HALF[1]); x = shell + form(q[:, 0], q[:, 1])[0] - .0012 * ss(.95, 1.02, far)
        p = np.column_stack([w * x, q[:, 1], q[:, 0]])
        i = np.arange(A); j = (i + 1) % A; t = [np.stack([0 * i, 1 + i, 1 + j], 1)]
        for r in range(rings - 1): a_, b_ = 1 + r * A, 1 + (r + 1) * A; t += [np.stack([a_ + i, b_ + i, b_ + j], 1), np.stack([a_ + i, b_ + j, a_ + j], 1)]
        t = np.concatenate(t); m = trimesh.Trimesh(p, t, process=False); nn = np.array(m.vertex_normals)
        if (nn[:, 0] * w).mean() < 0: t = t[:, ::-1]; nn = -nn
        # What her muscles do there comes in from all round, and the ear itself hardly takes part.
        near_ = 1 - .85 * ss(1.35, .85, polar(q[:, 0], q[:, 1])[0]) * ss(.035, -.03, q[:, 0])
        d = fit(moves[:, around, :3].transpose(1, 0, 2).reshape(len(around), -1).astype(float), 1e-2).reshape(n, s, 3) * near_[:, None, None]
        more.append(np.hstack([p, nn])); add_m.append(np.concatenate([d, 0 * d], 2).transpose(1, 0, 2)); add_t.append(t + at); at += n
    more = np.concatenate(more); mesh = np.concatenate([mesh, more]); moves = np.concatenate([moves] + add_m, 1); T = np.concatenate([T] + add_t); shade = np.concatenate([shade, np.tile([1, 1, 0, 0], (len(more), 1))])
    # Points nothing is made of any more are left out.
    used = np.zeros(len(mesh), bool); used[T] = True; new = np.cumsum(used) - 1; mesh, moves, shade, T = mesh[used], moves[:, used], shade[used], new[T]
    head = b[:4].copy(); head[:2] = [len(mesh), T.size]
    np.concatenate([head, mesh.ravel(), moves.ravel(), T.ravel()]).astype('<f4').tofile(out + '/skin.bin'); shade.astype('<f4').tofile(out + '/shade.bin'); shutil.copy(src + '/head.bin', out + '/head.bin')
    print(v, 'points were', len(mesh), 'are; triangles', c // 3, len(T))
    print('EAR_FAR', FAR.round(5).tolist())
