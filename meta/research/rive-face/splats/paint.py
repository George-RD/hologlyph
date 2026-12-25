"""Pictures of the head to fit letters to: her form, light and features, with no
writing on it, from many sides and with many faces. Usage: paint.py <head dir> <out.npz>"""
import os, sys, numpy as np, trimesh
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'parts'))
from muscles import MUSCLES
A = {k: i for i, (k, _) in enumerate(MUSCLES)}; A['tongue'] = 32
ARCH = (.2285, .032, .030)   # her brow, u from 0 by her nose to 1 at its tail, is a + b u - c u^3: it comes down again at the end, or she looks stern
# LIPS: the contour of her lips as she rests, upper and lower, from the middle out to CORNER: a cupid's bow, and corners that taper.
from scipy.interpolate import PchipInterpolator
CORNER = .0800; _at = [0, .006, .016, .024, .040, .055, .068, CORNER]
CONTOUR = [PchipInterpolator(_at, y) for y in ([.0205, .0222, .0287, .0276, .0200, .0100, -.0008, -.0098], [-.0374, -.0373, -.0363, -.0351, -.0314, -.0256, -.0181, -.0098])]
def rounder(p, m, kind):
    """LIPS: her muscles alone pull a lower lip into a V as her jaw drops, and into a trapezoid as she smiles, and a smile
    thins the upper one. What to add to each of these shapes so that both stay round and full: name, then a move for each point."""
    ax = np.abs(p[:, 0]); y = p[:, 1]; down = m[A['jaw']][:, 1]; at = [0, .015, .025, .035, .045, .055, .065, .076, .2]
    lower = ss(-.0005, -.0070, down - np.interp(ax, [0, .03, .055, .07, .08, .09], [-.045, -.05, -.044, -.042, -.0385, -.036])) * ss(.16, .21, p[:, 2]) * (kind < 2)
    foot = CONTOUR[1](np.minimum(ax, CORNER)); low = lower * ss(foot - .040, foot - .002, y); top = CONTOUR[0](np.minimum(ax, CORNER))
    side = lambda v: PchipInterpolator(at, v)(ax) * .001; put = lambda v: np.stack([0 * v, v, 0 * v], 1)
    jaw = put(side([0, -4.5, -10., -16., -19.5, -17.5, -9.5, 0, 0]) * low); grin = side([0, -.6, -1.7, -3.4, -5.4, -6.4, -5.4, 0, 0]) * low
    grin += side([3., 3., 3.2, 3.2, 3.0, 2.6, 2.0, 0, 0]) * (1 - lower) * (kind == 0) * ss(.2, .24, p[:, 2]) * np.where(y > top, ss(top + .022, top, y), ss(top - .016, top, y))
    right = ss(-.02, .02, p[:, 0]); mine = 1 if m[A['smileL']][p[:, 0] < -.04, 1].sum() < m[A['smileL']][p[:, 0] > .04, 1].sum() else 0
    more = {'jaw': jaw, 'seal': -jaw / .9, 'smileL': put(grin * (right if mine else 1 - right)), 'smileR': put(grin * (1 - right if mine else right))}
    return flesh(p, m, kind, more)
def flesh(p, m, kind, more):
    """MOUTH: the scan's own smile draws a mouth out by a quarter and lifts the middle of it as much as its corners. Here it is
    drawn out by half as much, its corners lift and the cheek over them gathers. And what is round her mouth goes further with
    it than the scan's did: beside the corners with her jaw, in to a round mouth, out from a wide one. All of it is soft, nothing
    on her lips themselves, and gone by her cheekbones."""
    ax, y = np.abs(p[:, 0]), p[:, 1]; s = np.sign(p[:, 0]); here = (kind < 2) * ss(.02, .12, p[:, 2]); edge = np.minimum(ax, CORNER)
    out = np.where(ax < CORNER, np.maximum(np.maximum(y - CONTOUR[0](edge), CONTOUR[1](edge) - y), 0), np.hypot(ax - CORNER, y + .0098)); skin = here * ss(0, .024, out)
    bell = lambda x0, y0, rx, ry: np.exp(-((ax - x0) / rx) ** 2 - ((y - y0) / ry) ** 2); xyz = lambda a, b, c: np.stack([a, b, c], 1)
    for name in ('smileL', 'smileR'):
        by = m[A[name]] + more[name]; near = here * ss(.175, .080, ax) * np.exp(-((y + .005) / .070) ** 2)
        more[name] = more[name] + xyz(-SMILE[0] * by[:, 0] * near, by[:, 1] * (SMILE[1] * here * bell(.078, -.008, .026, .034) - SMILE[2] * here * bell(0, -.005, .040, .055)), 0 * y)
        mine = ss(.03, .07, s * ax * (1 if np.abs(by[p[:, 0] > .04]).sum() > np.abs(by[p[:, 0] < -.04]).sum() else -1))
        more[name] += xyz(0 * y, .0070 * bell(.112, .048, .034, .034), .0050 * bell(.112, .050, .032, .030)) * (skin * mine)[:, None]
    by = skin * bell(.108, -.035, .044, .055); more['jaw'] = more['jaw'] + xyz(-.012 * s * by, -.018 * by, -.008 * by)
    more['seal'] = more['seal'] + xyz(.004 * s * by, .006 * by, 0 * y)
    by = skin * bell(.116, -.012, .036, .055); more['pucker'] = xyz(-.012 * s * by, 0 * y, -.008 * by); more['funnel'] = xyz(-.006 * s * by, -.003 * by, -.004 * by)
    more.update(feeling(p, m, kind))
    more['stretch'] = xyz(.008 * s * skin * bell(.112, -.012, .034, .050), .005 * skin * bell(.112, .015, .036, .040), 0 * y)
    return more
def feeling(p, m, kind):
    """BROWS: what tells one feeling from another is which way a brow slopes, and the scan's own muscles hardly change that: each lifts
    or lowers all of it. Here the inner one lifts its inner end and leaves the tail alone, and a frown draws the inner ends down
    and together while the tail stays up. An upper lid goes a little with either: up at the inner corner, or down there."""
    ax = np.abs(p[:, 0]); s = np.sign(p[:, 0]); at = [0, .035, .06, .09, .12, .15, .30]; by = lambda *v: PchipInterpolator(at, v)(np.minimum(ax, .30))[:, None]
    up, down, out = m[A['browIn']], m[A['frownIn']], m[A['browL']] + m[A['browR']]; lid = np.clip(-(m[A['blinkL']] + m[A['blinkR']])[:, 1] / .030, 0, 1) * (kind == 0) * ss(.155, .175, p[:, 1])
    slant = -np.clip((ax - .0915) / .045, -1, 1) * lid; tilt = lambda k: np.stack([0 * ax, k * slant, -.4 * k * slant], 1)
    raise_ = up * (by(1.70, 2.00, 1.45, .55, .05, 0, 0) - 1) - out * by(0, 0, 0, .08, .30, .42, .42) + tilt(.0062)
    raise_[:, 0] -= s * .55 * up[:, 1] * np.exp(-((ax - .042) / .026) ** 2)   # and draws them a little together
    knit = down * (by(.8, .75, .70, .70, .70, .70, .70) - 1) - up * by(.34, .55, .36, .06, 0, 0, 0) + out * by(0, 0, 0, .08, .20, .30, .30) - tilt(.0045)
    knit[:, 0] -= s * .22 * up[:, 1] * np.exp(-((ax - .042) / .026) ** 2)
    return {'browIn': raise_, 'frownIn': knit}
SMILE = (.46, .16, .38)   # how much less wide, how much higher at its corners, how much less high in its middle
def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def load(d):
    b = np.fromfile(d + '/skin.bin', '<f4'); v, c, s = int(b[0]), int(b[1]), int(b[2])
    r = b[4:4 + v * 6].reshape(v, 6).astype(float); m = b[4 + v * 6:4 + v * 6 + s * v * 6].reshape(s, v, 6)[:, :, :3].astype(float)
    t = b[-c:].astype(int).reshape(-1, 3); h = np.fromfile(d + '/head.bin', '<f4')[:16]; shade = np.fromfile(d + '/shade.bin', '<f4').reshape(v, 4).astype(float)
    # Eyeballs: spheres, facing forward along +z.
    P, T, base = [r[:, :3]], [t], v; kind = [np.where(np.linalg.norm(r[:, 3:], axis=1) < .3, 2, np.where(np.linalg.norm(r[:, 3:], axis=1) < .7, 1, 0))]
    for k in (4, 8):
        n, m2 = 40, 28; th = np.linspace(0, 1.75, m2); ph = np.arange(n) / n * 2 * np.pi
        q = np.stack([np.outer(np.sin(th), np.cos(ph)), np.outer(np.sin(th), np.sin(ph)), np.outer(np.cos(th), np.ones(n))], -1).reshape(-1, 3)
        i = np.arange(m2 - 1)[:, None] * n + np.arange(n); j = np.arange(m2 - 1)[:, None] * n + (np.arange(n) + 1) % n
        P.append(h[k:k + 3] + q * h[k + 3] * .985); T.append(np.concatenate([np.stack([i, i + n, j + n], -1).reshape(-1, 3), np.stack([i, j + n, j], -1).reshape(-1, 3)]) + base); base += len(q); kind.append(np.full(len(q), 3))
    P = np.concatenate(P); T = np.concatenate(T); m = np.concatenate([m, np.zeros((s, base - v, 3))], 1)
    shade = np.concatenate([shade, np.zeros((base - v, 4))]); return P, T, m, np.concatenate(kind), shade, h, v
def normals(q, t):
    f = np.cross(q[t[:, 1]] - q[t[:, 0]], q[t[:, 2]] - q[t[:, 0]]); _, w = np.unique(REST.round(5), axis=0, return_inverse=True); w = w.ravel(); n = np.zeros((w.max() + 1, 3))
    for k in range(3): np.add.at(n, w[t[:, k]], f)
    # Soft where she is soft: the cheeks and brow lose their facets, the features keep their edges.
    i, j = np.concatenate([w[t[:, [0, 1]]], w[t[:, [1, 2]]], w[t[:, [2, 0]]]]).T; at = np.zeros((len(n), 3)); at[w] = REST; ax = np.abs(at[:, 0])
    keep = np.maximum(ss(.075, .045, np.linalg.norm(np.stack([ax, at[:, 1], at[:, 2]], 1) - [.09, .178, .22], axis=1)), ss(.085, .055, np.linalg.norm((at - [0, -.03, .28]) * [.8, 1.3, 1], axis=1)))
    keep = np.maximum(keep, ss(.050, .028, np.linalg.norm(np.stack([ax, at[:, 1], at[:, 2]], 1) - [.012, .075, .29], axis=1)))[:, None]; from ears import on_ear; keep = np.maximum(keep, on_ear(at[:, 0], at[:, 1], at[:, 2])[:, None])   # EARS: nor lose an ear its folds
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    for _ in range(10):
        s2 = n.copy(); np.add.at(s2, i, n[j]); np.add.at(s2, j, n[i]); s2 /= np.maximum(np.linalg.norm(s2, axis=1, keepdims=True), 1e-12); n = keep * n + (1 - keep) * s2
    n = n[w]; return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
def noise1(x): return .5 + .5 * np.sin(x)
def colour(p, n, kind, shade, h):
    """p is where a point is at rest, n which way it now faces."""
    L = np.array([-.55, .55, .62]); L /= np.linalg.norm(L); F = np.array([.85, .05, .45]); F /= np.linalg.norm(F)
    x, y, z = p.T; key = np.clip(n @ L, 0, 1); wrap = np.clip((n @ L + .45) / 1.45, 0, 1); fill = np.clip(n @ F, 0, 1); sky = shade[:, 0] ** 1.6; sun = shade[:, 1] ** 1.4
    l = .76 * wrap ** 2.7 * (.16 + .84 * sun) + .13 * fill * sky + .15 * sky * (.55 + .45 * n[:, 1])
    # Shadow is indigo, half light blue and violet, light a warm pearl. All of it follows the form.
    stops = np.array([0, .16, .36, .60, .95]); cols = np.array([[.004, .007, .026], [.012, .026, .095], [.050, .082, .235], [.200, .225, .400], [.560, .540, .600]])
    c = np.stack([np.interp(np.clip(l, 0, .95), stops, cols[:, k]) for k in range(3)], 1)
    c *= 1 + np.array([.16, -.05, .06]) * (ss(-.25, .25, n[:, 0])[:, None] - .5) * 2 * .7
    # Hair.
    ax = np.abs(x); line = .196 + .80 * z - .075 * ss(.07, .17, ax); hair = ss(-.015, .065, y - line) * ss(-.02, .10, y)
    c = c * (1 - hair[:, None]) + hair[:, None] * (np.array([.004, .010, .020]) + np.array([.035, .085, .125]) * (wrap ** 2 * .7 + .3 * fill)[:, None] * (.4 + .6 * sky[:, None]))
    # Lips, brows, the line of the lashes.
    red = ss(.485, .545, shade[:, 2])[:, None]; c = c * (1 - red) + red * (np.array([.088, .034, .074]) * (.25 + 1.5 * wrap ** 1.5)[:, None] * (.4 + .6 * sky[:, None]) + .10 * (key ** 6)[:, None])
    u = (ax - .036) / .112; arc = .2275 + .024 * u - .012 * u ** 3; wide = .0105 * (1 - .6 * np.clip(u, 0, 1))
    b = (ss(wide * 1.25, wide * .5, np.abs(y - arc)) * ss(-.06, .10, u) * ss(1.06, .86, u) * ss(.05, .12, z))[:, None]; c = c * (1 - .94 * b) + b * np.array([.002, .004, .010])
    lash = shade[:, 3]; c *= 1 - .62 * ss(.25, .85, lash)[:, None]; c = c * (1 - .95 * ss(.78, .92, lash))[:, None]
    nose = np.linalg.norm(np.stack([ax, y, z], 1) - [.015, .069, .295], axis=1); c *= (.08 + .92 * ss(.008, .024, nose))[:, None]
    # In the mouth, then teeth and tongue.
    c = np.where((kind == 1)[:, None], [.0022, .0030, .0060], c)
    lit = (shade[:, 0] * shade[:, 1])[:, None]; tooth = np.array([.200, .215, .245]) * (.15 + wrap ** 2)[:, None] * lit * (1 - .45 * shade[:, 3:4]); tongue = np.array([.060, .028, .046]) * (.2 + wrap)[:, None] * lit
    c = np.where((kind == 2)[:, None], .003 + np.where(shade[:, 2:3] > .5, tongue, tooth), c)
    e = kind == 3
    if e.any():
        cen = np.where(x[e, None] > 0, h[8:11], h[4:7]); g = p[e] - cen; g /= np.linalg.norm(g, axis=1, keepdims=True); r = np.hypot(g[:, 0], g[:, 1]); k = np.clip((r - .21) / .24, 0, 1)
        white = np.array([.215, .235, .275]) * (.35 + .65 * ss(.75, -.15, g[:, 1]))[:, None] * (1 - .55 * ss(.5, 1, r))[:, None] * (.5 + .5 * wrap[e])[:, None]
        iris = np.array([.030, .205, .260]) * (.45 + .55 * ss(.35, -.35, g[:, 1]))[:, None] * (1 - .85 * ss(.62, 1, k))[:, None] * ss(.0, .12, k)[:, None] + .002
        c[e] = np.where((g[:, 2:3] > 0), iris * (1 - ss(.43, .475, r))[:, None] + white * ss(.43, .475, r)[:, None], .003)
    return np.clip(c, 0, None)
FACES = {'rest': {}, 'blink': {'blinkL': 1, 'blinkR': 1}, 'half': {'blinkL': .5, 'blinkR': .5, 'arcL': 1, 'arcR': 1}, 'low': {'blinkL': .12, 'blinkR': .12, 'arcL': .42, 'arcR': .42},
         'aa': {'jaw': .45, 'upper': .4, 'lower': .55, 'stretch': .12, 'blinkL': .12, 'blinkR': .12, 'arcL': .42, 'arcR': .42}, 'ee': {'jaw': .15, 'smileL': .8, 'smileR': .8, 'stretch': .3, 'dimple': .3, 'upper': .35, 'lower': .8, 'cheekL': .3, 'cheekR': .3},
         'ou': {'jaw': .06, 'pucker': 1, 'funnel': .3}, 'smile': {'smileL': .7, 'smileR': .7, 'cheekL': .3, 'cheekR': .3, 'browL': .4, 'browR': .4}, 'up': {'browIn': .8, 'browL': .8, 'browR': .8, 'wide': .6}}
def camera(yaw, pitch, look, away, size, f):
    cy, sy, cx, sx = np.cos(yaw), np.sin(yaw), np.cos(pitch), np.sin(pitch); back = np.array([sy * cx, sx, cy * cx]); right = np.array([cy, 0, -sy]); up = np.cross(back, right)
    return np.array(look, float) + back * away, np.stack([right, up, back]), f * size
if __name__ == '__main__':
    P, T, M, kind, shade, h, v = load(sys.argv[1]); REST = P; rng = np.random.default_rng(1); SIZE = 224; SUP = 2
    SHOTS = [((0, -.03, 0), 2.6, 1.12), ((.09, .178, .2), 2.0, .21), ((-.09, .178, .2), 2.0, .21), ((0, -.03, .22), 2.0, .25), ((0, .07, .1), 2.2, .56), ((0, .30, 0), 2.4, .56), ((0, -.33, 0), 2.4, .72)]
    out = {k: [] for k in ('eye', 'axes', 'focal', 'face', 'image', 'alpha', 'depth', 'wide')}; names = list(FACES)
    for f, name in enumerate(names):
        w = np.zeros(33)
        for k, x in FACES[name].items(): w[A[k]] = x
        q = P + np.tensordot(w, M, 1); n = normals(q, T); mesh = trimesh.Trimesh(q, T, process=False)
        for s, (look, away, wide) in enumerate(SHOTS):
            for r in range(3 if s < 5 else 1):
                eye, R, focal = camera(rng.uniform(-.75, .75) if r else 0, rng.uniform(-.25, .25) if r else 0, look, away, SIZE, away / wide)
                S = SIZE * SUP; g = (np.arange(S) + .5) / SUP - SIZE / 2; X, Y = np.meshgrid(g, -g); d = np.stack([X, Y, np.full_like(X, -focal)], -1).reshape(-1, 3) @ R; d /= np.linalg.norm(d, axis=1, keepdims=True)
                loc, ray, hit = mesh.ray.intersects_location(np.repeat(eye[None], len(d), 0), d, multiple_hits=False)
                tri = T[hit]; bar = np.clip(trimesh.triangles.points_to_barycentric(q[tri], loc), 0, 1); mixd = lambda a: (a[tri] * bar[..., None]).sum(1)
                nn = mixd(n); nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-9); toward = (nn * -d[ray]).sum(1); nn[toward < 0] *= -1
                c = np.zeros((S * S, 3)); a = np.zeros(S * S); fade = ss(-.49, -.36, mixd(P)[:, 1]); c[ray] = colour(mixd(P), nn, kind[tri[:, 0]], mixd(shade), h) * fade[:, None]; a[ray] = fade; far = np.full(S * S, 99.); far[ray] = (eye - loc) @ R[2]
                box = lambda i: i.reshape(SIZE, SUP, SIZE, SUP, -1).mean((1, 3))
                for k, x in zip(out, (eye, R, focal, f, box(c), box(a)[..., 0], far.reshape(SIZE, SUP, SIZE, SUP).max((1, 3)), wide)): out[k].append(x)
    np.savez(sys.argv[2], **{k: np.array(x, 'f4') for k, x in out.items()}, weights=np.array([[FACES[n].get(k, 0) for k in A] for n in names]), P=P, T=T, kind=kind)
    from PIL import Image
    I = np.array(out['image']); print(I.shape); pick = [0, 3, 9, 12, 16 + 3, 16 + 6, 17 * 2 + 3, 17 * 4 + 9, 17 * 5 + 9, 17 * 6 + 9, 17 * 4 + 0, 15]
    tone = lambda i: (np.clip(1 - np.exp(-i * 2.2), 0, 1) ** (1 / 2.2) * 255).astype('u1')
    Image.fromarray(np.vstack([np.hstack([tone(I[k]) for k in pick[j:j + 4]]) for j in (0, 4, 8)])).resize((1344, 1008)).save('paint.png')
