"""Fit letters to pictures of her, the way Gaussian splats are fitted to photographs.
Usage: splat.py <head dir> <targets.npz> <atlas.png> <out.npz> [steps] [most]

After Kerbl and others (3D Gaussian Splatting, 2023) and Qian and others
(GaussianAvatars, 2024): each splat is an ellipse with a colour and an opacity,
drawn sorted by depth, tied to one triangle of the head and carried by it. All
of it is learnt by comparing renders with the pictures; where the error keeps
pulling at a splat it is cloned if small and split if large, and one that has
faded away is dropped. Two things differ: they lie flat in the skin, since there
is a skin to lie in, and each is a letter, not a blob. So the picture is judged
blurred, as from reading distance: matched pixel for pixel, the letters close up
into a smooth skin, which is the one thing this is meant not to be."""
import sys, time, numpy as np, numba as nb, paint
from PIL import Image
INK = 0.           # how much of a splat is there where its letter is not
G = 48
WIDE = 2.8          # how many of its own widths a letter fills
@nb.njit(fastmath=True, cache=True, nogil=True)
def blur(a, s):
    n = a.shape[0]; r = int(2.5 * s) + 1; k = np.exp(-.5 * (np.arange(-r, r + 1) / max(s, .3)) ** 2).astype(np.float32); k /= k.sum(); b = np.zeros_like(a); c = np.zeros_like(a)
    for y in range(n):
        for j in range(-r, r + 1):
            t = min(max(y + j, 0), n - 1); w = k[j + r]
            for x in range(n):
                for q in range(3): b[y, x, q] += a[t, x, q] * w
    for y in range(n):
        for x in range(n):
            for j in range(-r, r + 1):
                t = min(max(x + j, 0), n - 1); w = k[j + r]
                for q in range(3): c[y, x, q] += b[y, t, q] * w
    return c
def letters(path, count=26):
    a = np.array(Image.open(path))[..., 3].astype(float) / 255; c = a.shape[0] // 8; out = np.zeros((count, G, G), 'f4')
    for i in range(count):
        if i in (10, 20): i0, i = i, {10: 2, 20: 12}[i]          # a full stop makes a poor splat
        else: i0 = i
        cell = a[i // 8 * c:(i // 8 + 1) * c, i % 8 * c:(i % 8 + 1) * c]; ys, xs = np.nonzero(cell > .3)
        if len(xs) == 0: out[i0] = 1; continue
        # Fill the splat with the letter, whatever margin the atlas left it.
        im = Image.fromarray((cell * 255).astype('u1')).crop((xs.min() - 2, ys.min() - 2, xs.max() + 3, ys.max() + 3)).resize((G, G), Image.BILINEAR)
        from PIL import ImageFilter; out[i0] = np.array(im.filter(ImageFilter.GaussianBlur(.6))).astype(float) / 255
    return out
@nb.njit(fastmath=True, cache=True, nogil=True)
def draw(order, mx, my, S, Minv, op, col, let, mask, W, zbuf, z, target, soft, grad, gm, gS, gc, go, back):
    """One picture, and the slope of its error by every number that made it."""
    n = len(order); C = np.zeros((W, W, 3), np.float32); D = np.zeros((W, W, 3), np.float32); Tr = np.ones((W, W), np.float32)
    rx = np.zeros(n, np.int32); 
    for pas in range(2):
        if pas == 1:
            if not grad: break
            # Judged from reading distance: her face has to be right, the gaps
            # between the letters do not have to be filled in to make it so.
            for y in range(W):
                for x in range(W):
                    for k in range(3): D[y, x, k] = C[y, x, k] + Tr[y, x] * back[k] - target[y, x, k]
            D = blur(D, soft); err = 0.
            for y in range(W):
                for x in range(W):
                    for k in range(3): e = D[y, x, k]; err += abs(e); D[y, x, k] = e / (abs(e) + .01) / (W * W)
            D = blur(D, soft)
            B = np.zeros((W, W, 3), np.float32); B[:, :] = back
        for j in range(n):
            i = order[j] if pas == 0 else order[n - 1 - j]
            a00, a01, a11 = S[i, 0], S[i, 1], S[i, 2]; det = a00 * a11 - a01 * a01; i00, i01, i11 = a11 / det, -a01 / det, a00 / det
            hx, hy = 2.6 * np.sqrt(a00), 2.6 * np.sqrt(a11); x0, x1 = max(0, int(mx[i] - hx)), min(W - 1, int(mx[i] + hx) + 1); y0, y1 = max(0, int(my[i] - hy)), min(W - 1, int(my[i] + hy) + 1)
            s0 = s1 = s2 = gx = gy = g0 = c0 = c1 = c2 = 0.; m = mask[let[i]]
            for y in range(y0, y1 + 1):
                dy = y + .5 - my[i]
                for x in range(x0, x1 + 1):
                    dx = x + .5 - mx[i]; px, py = i00 * dx + i01 * dy, i01 * dx + i11 * dy; q = px * dx + py * dy
                    if q > 6.76 or z[i] - .010 > zbuf[y, x]: continue
                    u = (Minv[i, 0] * dx + Minv[i, 1] * dy) / WIDE + .5; v = .5 - (Minv[i, 2] * dx + Minv[i, 3] * dy) / WIDE
                    l = m[int(v * G), int(u * G)] if 0 <= u < 1 and 0 <= v < 1 else 0.
                    g = (np.exp(-.5 * q) - .034) / .966 * (INK + (1 - INK) * l); a = min(g * op[i], .985)
                    if pas == 0:
                        t = Tr[y, x]
                        for k in range(3): C[y, x, k] += t * a * col[i, k]
                        Tr[y, x] = t * (1 - a)
                    else:
                        t = Tr[y, x] / (1 - a); Tr[y, x] = t; e = 0.
                        for k in range(3): e += D[y, x, k] * (col[i, k] - B[y, x, k]); B[y, x, k] = a * col[i, k] + (1 - a) * B[y, x, k]
                        e *= t; c0 += D[y, x, 0] * t * a; c1 += D[y, x, 1] * t * a; c2 += D[y, x, 2] * t * a; g0 += e * g
                        ea = e * a; gx += ea * px; gy += ea * py; s0 += ea * px * px; s1 += ea * px * py; s2 += ea * py * py
            if pas == 1: gm[i, 0] = gx; gm[i, 1] = gy; gS[i, 0] = .5 * s0; gS[i, 1] = .5 * s1; gS[i, 2] = .5 * s2; gc[i, 0] = c0; gc[i, 1] = c1; gc[i, 2] = c2; go[i] = g0
    if not grad:
        for y in range(W):
            for x in range(W):
                for k in range(3): C[y, x, k] += Tr[y, x] * back[k]
        return C, 0.
    return C, err / (W * W * 3)

SEEN = [.0060, .0026, .0026, .0030, .0050, .0065, .0070]   # how fine each picture is judged, in heads
class Splats:
    """tri: triangle; o: place in it; ls: log sizes; a: angle; lo: logit opacity; c: log colour."""
    KEYS = ('o', 'ls', 'a', 'lo', 'c'); RATE = {'o': .02, 'ls': .008, 'a': .03, 'lo': .05, 'c': .02}
    def __init__(s, d, count, rng):
        s.P, s.T, s.kind = d['P'].astype(float), d['T'], d['kind']; q = s.P[s.T]; e1, e2 = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]; area = np.max([np.linalg.norm(np.cross(x[s.T[:, 1]] - x[s.T[:, 0]], x[s.T[:, 2]] - x[s.T[:, 0]]), axis=1) / 2 for x in d['posed']], 0)   # as large as it ever gets: a lid is mostly folded away
        mid = q.mean(1); k = s.kind[s.T[:, 0]]; near = 1 + 5 * np.exp(-(np.linalg.norm((mid - [0, -.03, .27]) * [.7, 1.2, 1], axis=1) / .07) ** 2) + 6 * np.exp(-(np.linalg.norm(np.abs(mid) * [1, 1, 1] - [.09, .178, .22], axis=1) / .06) ** 2)
        w = area * near * np.where(mid[:, 1] < -.47, 0, 1) * np.where(k == 1, .3, 1) * np.where(k == 2, 1.6, 1) * np.where(k == 3, 3., 1); s.size = np.sqrt(area)
        t = np.sort(rng.choice(len(w), count, p=w / w.sum())); s.tri = t; r = rng.random((count, 2)); r = np.where(r.sum(1, keepdims=True) > 1, 1 - r, r); s.o = r.copy()
        s.ls = np.log(np.clip(.55 * np.sqrt(w.sum() / count / near[t]), .0025, .03))[:, None].repeat(2, 1); s.a = np.where(rng.random(count) < .5, rng.normal(size=count) * .15, rng.uniform(-1.3, 1.3, count)); s.lo = np.full(count, .4); s.c = np.log(np.full((count, 3), .30)) + rng.normal(size=(count, 3)) * [.34, .24, .34] + rng.normal(size=(count, 1)) * .42; s.let = rng.integers(0, 26, count)
        s.m = {k: np.zeros_like(getattr(s, k)) for k in s.KEYS}; s.v = {k: np.zeros_like(getattr(s, k)) for k in s.KEYS}; s.n = 0; s.pull = np.zeros(count); s.seen = np.zeros(count)
        # The rest frame of each triangle, and how its corners make it.
        n = np.cross(e1, e2); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-15); up = np.array([0, 1., 0]) - n * n[:, 1:2]; bad = np.linalg.norm(up, axis=1) < .1; up[bad] = np.array([0, 0, 1.]) - n[bad] * n[bad, 2:3]
        up /= np.linalg.norm(up, axis=1, keepdims=True); right = np.cross(up, n); E = np.stack([e1, e2], 2); inv = np.linalg.pinv(E); s.R = inv @ right[..., None]; s.U = inv @ up[..., None]   # right and up as mixes of the edges
    def pose(s, q):
        """Where each is and its two axes, on the head as it is now."""
        c = q[s.T[s.tri]]; e = np.stack([c[:, 1] - c[:, 0], c[:, 2] - c[:, 0]], 2); right, up = (e @ s.R[s.tri])[..., 0], (e @ s.U[s.tri])[..., 0]
        n = np.cross(e[..., 0], e[..., 1]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-15); return c[:, 0] + (e @ s.o[..., None])[..., 0], right, up, n, e
def view(s, q, eye, R, focal, W):
    p, right, up, n, e = s.pose(q); ca, sa = np.cos(s.a)[:, None], np.sin(s.a)[:, None]; sz = np.exp(s.ls); d1, d2 = ca * right + sa * up, ca * up - sa * right; a1, a2 = d1 * sz[:, :1], d2 * sz[:, 1:]
    cam = (p - eye) @ R.T; z = -cam[:, 2]; mx = focal * cam[:, 0] / z + W / 2; my = W / 2 - focal * cam[:, 1] / z
    J = np.zeros((len(p), 2, 3)); J[:, 0, 0] = focal / z; J[:, 0, 2] = focal * cam[:, 0] / z ** 2; J[:, 1, 1] = -focal / z; J[:, 1, 2] = -focal * cam[:, 1] / z ** 2; J = J @ R
    M = np.stack([(J @ a1[..., None])[..., 0], (J @ a2[..., None])[..., 0]], 2); toward = (n * (eye - p)).sum(1) / np.linalg.norm(eye - p, axis=1); face = np.clip((toward - .02) / .16, 0, 1); face = face * face * (3 - 2 * face)
    S = np.stack([M[:, 0, 0] ** 2 + M[:, 0, 1] ** 2 + .18, M[:, 0, 0] * M[:, 1, 0] + M[:, 0, 1] * M[:, 1, 1], M[:, 1, 0] ** 2 + M[:, 1, 1] ** 2 + .18], 1)
    det = M[:, 0, 0] * M[:, 1, 1] - M[:, 0, 1] * M[:, 1, 0]; det = np.where(abs(det) < 1e-3, 1e-3, det); Minv = np.stack([M[:, 1, 1], -M[:, 0, 1], -M[:, 1, 0], M[:, 0, 0]], 1) / det[:, None]
    # A letter reads the right way up from outside: v on the page goes down.
    ok = np.flatnonzero((face > .004) & (mx > -40) & (mx < W + 40) & (my > -40) & (my < W + 40)); order = ok[np.argsort(z[ok] + .03 * (s.kind[s.T[s.tri[ok], 0]] == 3))]   # an eye is always behind its lids
    return dict(p=p, a1=a1, a2=a2, d1=d1, d2=d2, sz=sz, J=J, M=M, S=S, Minv=Minv, mx=mx, my=my, z=z, face=face, order=order, e=e)
def step(s, d, k, mask, grad=True):
    q = d['posed'][d['face'][k]]; W = d['image'].shape[1]; g = view(s, q, d['eye'][k], d['axes'][k], d['focal'][k], W); n = len(s.a); op = 1 / (1 + np.exp(-s.lo)); f = np.float32
    gm, gS, gc, go = np.zeros((n, 2), f), np.zeros((n, 3), f), np.zeros((n, 3), f), np.zeros(n, f); col = np.exp(s.c)
    # Behind her it is now one colour and now another, so she learns to hide it herself.
    back = d['back']; target = d['image'][k] + (1 - d['alpha'][k])[..., None] * back
    C, err = draw(g['order'], g['mx'].astype(f), g['my'].astype(f), g['S'].astype(f), g['Minv'].astype(f), (op * g['face']).astype(f), col.astype(f), s.let, mask, W, d['depth'][k], g['z'].astype(f), target.astype(f), SEEN[d['shot'][k]] * W / d['wide'][k], grad, gm, gS, gc, go, back.astype(f))
    if not grad: return C, None, None
    M = g['M']; GS = np.stack([gS[:, 0], gS[:, 1], gS[:, 1], gS[:, 2]], 1).reshape(n, 2, 2); GM = 2 * GS @ M; J = g['J']
    g1, g2 = (GM[:, None, :, 0] @ J)[:, 0], (GM[:, None, :, 1] @ J)[:, 0]; gp = (gm[:, None] @ J)[:, 0]
    out = {'o': (gp[:, None] @ g['e'])[:, 0] / 1.0, 'ls': np.stack([(g1 * g['a1']).sum(1), (g2 * g['a2']).sum(1)], 1), 'a': (g1 * g['d2'] * g['sz'][:, :1]).sum(1) - (g2 * g['d1'] * g['sz'][:, 1:]).sum(1), 'lo': go * g['face'] * op * (1 - op), 'c': gc * col}
    seen = np.zeros(n); seen[g['order']] = 1; return err, out, (np.hypot(gm[:, 0], gm[:, 1]) * W, seen)
def learn(s, grads, fade):
    s.n += 1
    for k in s.KEYS:
        g = grads[k]; s.m[k] = .9 * s.m[k] + .1 * g; s.v[k] = .99 * s.v[k] + .01 * g * g; at = getattr(s, k); at -= s.RATE[k] * fade * (s.m[k] / (1 - .9 ** s.n)) / (np.sqrt(s.v[k] / (1 - .99 ** s.n)) + 1e-9)
    s.lo -= .007 * (fade == 1)                           # ink costs: a letter that is not needed fades and goes
    s.o[:] = np.clip(s.o, -.6, 1.6)              # it stays by the triangle that carries it
    mid = s.P[s.T[s.tri]].mean(1); near = np.minimum(np.linalg.norm((np.abs(mid) - [.09, .178, .22]) * [1, 1, .6], axis=1), np.linalg.norm((mid - [0, -.03, .28]) * [.8, 1.1, .6], axis=1)); k = s.kind[s.T[s.tri, 0]]
    top = np.log(np.where(k == 3, .0030, np.where(k == 2, .0032, .0032 + .0055 * paint.ss(.045, .13, near))))[:, None]; s.ls[:] = np.clip(s.ls, np.log(.0011), top); wide = s.ls.max(1) - s.ls.min(1); over = np.clip(wide - .5, 0, None)[:, None]
    s.ls += np.where(s.ls == s.ls.min(1, keepdims=True), over * .5, -over * .5); s.c[:] = np.clip(s.c, -8, .35); s.lo[:] = np.clip(s.lo, -7, 4.5)
def crowd(s, most, rng):
    """Clone the small and split the large where the error still pulls; drop the faded."""
    pull = s.pull / np.maximum(s.seen, 1); op = 1 / (1 + np.exp(-s.lo)); keep = (op > .14) & (np.exp(s.ls).max(1) > .0009); room = most - int(keep.sum()); cut = max(np.quantile(pull[keep], .82), 1e-9)
    busy = np.flatnonzero(keep & (pull > cut)); busy = busy[np.argsort(-pull[busy])][:max(room, 0)]; big = np.exp(s.ls[busy]).max(1) > .0045; new = {}
    for k in s.KEYS + ('tri', 'let'): new[k] = getattr(s, k)[busy].copy()
    if len(busy):
        s.ls[busy[big]] -= np.log(1.6); new['ls'][big] -= np.log(1.6); shift = rng.normal(size=(len(busy), 2)) * np.exp(new['ls']).max(1, keepdims=True) / s.size[new['tri']][:, None] * .7; new['o'] = np.clip(new['o'] + shift, -.6, 1.6); s.o[busy[big]] = np.clip(s.o[busy[big]] - shift[big], -.6, 1.6); new['let'] = rng.integers(0, 26, len(busy))
    for k in s.KEYS:
        for h in (s.m, s.v): h[k] = np.concatenate([h[k][keep], np.zeros_like(new[k])])
    for k in s.KEYS + ('tri', 'let'): setattr(s, k, np.concatenate([getattr(s, k)[keep], new[k]]))
    s.pull = np.zeros(len(s.a)); s.seen = np.zeros(len(s.a)); return int((~keep).sum()), len(busy)
tone = lambda i: (np.clip(1 - np.exp(-np.clip(i, 0, None) * 2.2), 0, 1) ** (1 / 2.2) * 255).astype('u1')
def sheet(s, d, mask, picks, path):
    keep = d['back']; d['back'] = np.array([.004, .008, .016]); rows = []
    for j in range(0, len(picks), 4): rows.append(np.hstack([np.vstack([tone(d['image'][k]), tone(step(s, d, k, mask, False)[0])]) for k in picks[j:j + 4]]))
    d['back'] = keep; im = Image.fromarray(np.vstack(rows)); im.resize((im.width * 3 // 2, im.height * 3 // 2)).save(path)
if __name__ == '__main__':
    from concurrent.futures import ThreadPoolExecutor
    d = dict(np.load(sys.argv[2])); mask = letters(sys.argv[3]); steps = int(sys.argv[5]) if len(sys.argv) > 5 else 1000; most = int(sys.argv[6]) if len(sys.argv) > 6 else 36000; rng = np.random.default_rng(3)
    _, _, M, _, _, _, _ = paint.load(sys.argv[1]); d['posed'] = [d['P'] + np.tensordot(w, M, 1) for w in d['weights']]; d['face'] = d['face'].astype(int); s = Splats(d, most * 5 // 8, rng); t0 = time.time(); errs = []; n = len(d['image'])
    per = n // len(d['weights']); shot = np.array([0] * 3 + [1] * 3 + [2] * 3 + [3] * 3 + [4] * 3 + [5, 6]); names = list(paint.FACES); d['shot'] = np.tile(shot, len(d['weights'])); often = np.ones(n)
    for k in range(n):   # practise what is hard: lids closing, and what is behind the lips
        f = names[d['face'][k]]; often[k] = 3. if (shot[k % per] in (1, 2) and f in ('blink', 'half', 'low')) or (shot[k % per] == 3 and f in ('aa', 'ee', 'smile', 'ou')) else 1.
    often /= often.sum(); pool = ThreadPoolExecutor(4)
    for i in range(steps):
        d['back'] = np.array([.002, .004, .009]); got = list(pool.map(lambda k: step(s, d, int(k), mask), rng.choice(n, 4, p=often)))
        learn(s, {k: sum(g[1][k] for g in got) for k in s.KEYS}, .1 ** max(0, (i / steps - .55) / .45))
        for err, _, info in got: s.pull += info[0]; s.seen += info[1]; errs.append(err)
        if i % 100 == 99 and 200 <= i < steps * .65: gone, more = crowd(s, most, rng)
        if i % 100 == 99: print(i + 1, len(s.a), 'letters, error %.4f' % np.mean(errs[-400:]), '%.0f s' % (time.time() - t0), flush=True)
    print(crowd(s, 0, rng)[0], 'faint ones dropped')
    np.savez(sys.argv[4], **{k: getattr(s, k) for k in s.KEYS + ('tri', 'let')}); sheet(s, d, mask, [0, 3, 9, 12, per + 3, 2 * per + 3, 4 * per + 9, 5 * per + 12], 'fit.png')
