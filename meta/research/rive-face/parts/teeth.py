"""Teeth and a tongue, written on like the rest of her. Usage: teeth.py <sculpted dir> <out dir>

Sized and placed from the scan. They are surfaces in the same mesh, with rows of
letters in the same list, so whatever takes the head takes them too. The upper
teeth belong to the skull, the lower ones to the jaw, and the tongue to the jaw
and to one muscle of its own, added last: its tip going up."""
import sys
import numpy as np
from muscles import MUSCLES
src, out = sys.argv[1:3]
JAW = [m[0] for m in MUSCLES].index('jaw')
h = np.fromfile(src + '/head.bin', '<f4'); n, skin, shapes = map(int, h[:3])
rest = h[16:16 + n * 8].reshape(n, 8); at = 16 + n * 8
moves = h[at:at + shapes * n * 3].reshape(shapes, n, 3); at += shapes * n * 3; rec = h[at:at + n * 8].reshape(n, 8)
b = np.fromfile(src + '/skin.bin', '<f4'); v, count = int(b[0]), int(b[1])
mesh = b[4:4 + v * 6].reshape(v, 6); meshMoves = b[4 + v * 6:4 + v * 6 + shapes * v * 6].reshape(shapes, v, 6); index = b[-count:]
shade = np.fromfile(src + '/shade.bin', '<f4').reshape(v, 4)

def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
# Widths, middle outwards: what tells a mouth of teeth from a white band.
UPPER = np.cumsum([0, .0238, .0190, .0215, .0190, .0190, .026]); LOWER = np.cumsum([0, .0150, .0165, .0195, .0190, .0190, .026])
def arch(s, back):
    """A point s along the bite from the middle, and which way is out."""
    a = np.linspace(-1.5, 1.5, 1201); x = (.088 - back) * np.sin(a); z = .146 + (.109 - back) * np.cos(a)
    d = np.concatenate([[0], np.cumsum(np.hypot(np.diff(x), np.diff(z)))]); d -= d[600]
    px, pz = np.interp(s, d, x), np.interp(s, d, z); e = 1e-3
    tx, tz = np.interp(s + e, d, x) - np.interp(s - e, d, x), np.interp(s + e, d, z) - np.interp(s - e, d, z); l = np.hypot(tx, tz)
    return px, pz, -tz / l, tx / l
def bite(s, t, upper):
    """s along, t 0 at the biting edge to 1 at the gum."""
    seams = UPPER if upper else LOWER; a = np.abs(s); k = np.clip(np.searchsorted(seams, a, 'right') - 1, 0, 5)
    u = (a - seams[k]) / (seams[k + 1] - seams[k]) * 2 - 1       # -1 to 1 across a tooth
    tall = np.array([.046, .043, .046, .040, .038, .036])[k] if upper else .036
    round_ = np.abs(u) ** 5
    x, z, nx, nz = arch(s, 0. if upper else .009)
    out_ = -.0026 * round_ * (1 - .3 * t) - .0045 * (1 - ss(0, .16, t)) + .0015 * np.sin(np.pi * np.clip(t, 0, 1))
    edge = (.0032 * round_ * (1 - t) + np.array([0, .0022, .0006, .0025, .003, .004])[k]) * (1 if upper else .5)
    y = (-.026 + .5 * x * x + edge + t * (tall - edge)) if upper else (-.0285 + 1.0 * x * x - edge - t * (tall - edge))
    return np.stack([x - nx * -out_, y, z - nz * -out_], -1)
def gap(s, name):
    if name == 'tongue': return np.zeros(len(s))
    seams = np.r_[UPPER if name == 'upper' else LOWER]; return 1 - ss(.0004, .0030, np.abs(np.abs(s)[:, None] - seams).min(1))
def tongue(s, t):
    """s -1 to 1 across, t 0 under the tip to 1 at the back."""
    a = -.6 + t * 2.0; w = .050 * np.sqrt(np.clip(1 - .35 * (1 - t) ** 2, 0, 1)); r = np.sqrt(np.clip(1 - s * s, 0, 1))
    return np.stack([w * s, -.060 + .024 * np.sin(a) * (.35 + .65 * r) - .003 * np.exp(-(s / .14) ** 2) * ss(.3, .6, t), .168 + .066 * np.cos(a) * (.45 + .55 * r)], -1)
def tip(p): return np.stack([0 * p[..., 0], .034 * ss(.15, .235, p[..., 2]), .008 * ss(.15, .235, p[..., 2])], -1)

SMALL = .0032
def sheet(f, S, T, kind):
    s, t = np.meshgrid(S, T, indexing='ij'); p = f(s, t); e = 1e-3
    q = lambda ds, dt: f(np.clip(s + ds, S[0], S[-1]), np.clip(t + dt, 0, 1))
    m = np.cross(q(e, 0) - q(-e, 0), q(0, e) - q(0, -e)); m /= np.maximum(np.linalg.norm(m, axis=-1, keepdims=True), 1e-12)
    out_ = p - [0, p[..., 1].mean(), .10]; m *= np.sign((m * out_).sum(-1, keepdims=True) + 1e-9)
    i = np.arange(len(S) - 1)[:, None] * len(T) + np.arange(len(T) - 1); a, b_, c, d = i, i + len(T), i + len(T) + 1, i + 1
    tri = np.stack([a, b_, c, a, c, d], -1).reshape(-1, 3); P = p.reshape(-1, 3); N = m.reshape(-1, 3)
    way = (np.cross(P[tri[:, 1]] - P[tri[:, 0]], P[tri[:, 2]] - P[tri[:, 0]]) * N[tri[:, 0]]).sum(1) < 0; tri[way] = tri[way][:, ::-1]
    return P, N, tri, s.ravel(), t.ravel()
def rows(f, spans):
    """Each span: t of the row, from s to s. Letters a pitch apart along it."""
    for t, s0, s1 in spans:
        s = np.linspace(s0, s1, 600); p = f(s, np.full(600, t)); d = np.linalg.norm(p[-1] - p[0]) if f is tongue else s1 - s0
        k = max(int(d / (SMALL * .62)), 4); yield np.linspace(s0, s1, k), t   # evenly, or they would crowd into the gaps

parts = [('upper', lambda s, t: bite(s, t, True), np.linspace(-.105, .105, 211), np.linspace(0, 1, 12) ** 1.4, -1.0),
         ('lower', lambda s, t: bite(s, t, False), np.linspace(-.098, .098, 197), np.linspace(0, 1, 10) ** 1.4, -1.0),
         ('tongue', tongue, np.linspace(-.985, .985, 25), np.linspace(0, 1, 18), -.5)]
words = rec[:skin, 6][rec[:skin, 0] == rec[np.flatnonzero(rec[:skin, 1] > 330)[0], 0]]
P, N, D, H, tris = [], [], [], [], []; L, LN, LD, LR, LT = [], [], [], [], []; base = v; seat = skin; far = 40
for name, f, S, T, tone in parts:
    p, m, tri, s, t = sheet(f, S, T, name)
    def moved(q):
        d = np.zeros((shapes + 1, len(q), 3))
        if name != 'upper': d[JAW] = [0, -.0894, -.0754]
        if name == 'tongue': d[-1] = tip(q); d[JAW] *= .9
        return d
    # A very short normal marks them for the shader; which of the two is in the third shade.
    P.append(p); N.append(m * .2); D.append(moved(p)); tris.append(tri + base); base += len(p)
    H.append(np.stack([ss(.095, .045, np.abs(p[:, 0])), ss(1.0, .1, t) if name != 'tongue' else ss(.9, .2, t), np.full(len(p), 0. if name != 'tongue' else 1.), gap(s, name)], 1))
    if name == 'tongue': spans = [(t, -.8, .8) for t in np.linspace(.20, .82, 15)]
    else: spans = [(t, S[0] * .93, S[-1] * .93) for t in np.linspace(.07, .95, 14 if name == 'upper' else 10)]
    for r, (s, t) in enumerate(rows(f, spans)):
        q = f(s, np.full(len(s), t)); e = 1e-3; m = np.cross(f(s + e, np.full(len(s), t)) - f(s - e, np.full(len(s), t)), f(s, np.full(len(s), min(t + e, 1))) - f(s, np.full(len(s), t - e)))
        m /= np.linalg.norm(m, axis=1, keepdims=True); m *= np.sign((m * (q - [0, q[:, 1].mean(), .10])).sum(1, keepdims=True))
        k = len(s); dark = ss(.095, .045, np.abs(q[:, 0])) * (ss(1.0, .1, t) if name != 'tongue' else ss(.9, .2, t)) * (1 - .65 * gap(s, name))
        L.append(np.concatenate([q, np.full((k, 1), tone)], 1)); LN.append(m); LD.append(moved(q)); LT.append(np.round(dark * 1000) + 0.)
        LR.append(np.stack([np.full(k, seat), np.full(k, k), np.arange(k), np.full(k, .28 + .07 * (r % 3)), np.full(k, SMALL * .62), np.zeros(k), np.take(words, (far + np.arange(k)) % len(words)), np.full(k, -1)], 1)); seat += k; far += 57
P, N, H, tris = map(np.concatenate, (P, N, H, tris)); D = np.concatenate(D, 1); L, LN, LT, LR = map(np.concatenate, (L, LN, LT, LR)); LD = np.concatenate(LD, 1)
k = len(L); new = np.concatenate([L, LN, LT[:, None]], 1)
rest2 = np.concatenate([rest[:skin], new, rest[skin:]]); rec2 = np.concatenate([rec[:skin], LR, rec[skin:]]); rec2[skin + k:, 7] = np.arange(skin + k, n + k)
moves = np.concatenate([moves, np.zeros((1, n, 3))]); moves2 = np.concatenate([moves[:, :skin], LD, moves[:, skin:]], 1)
head = h[:16].copy(); head[:3] = [n + k, skin + k, shapes + 1]
np.concatenate([head, rest2.ravel(), moves2.ravel(), rec2.ravel()]).astype('<f4').tofile(out + '/head.bin')
meshMoves = np.concatenate([meshMoves, np.zeros((1, v, 6))]); D = np.concatenate([D, np.zeros_like(D)], 2)
top = b[:4].copy(); top[:3] = [v + len(P), count + tris.size, shapes + 1]
np.concatenate([top, mesh.ravel(), np.concatenate([P, N], 1).ravel(), np.concatenate([meshMoves, D], 1).ravel(), index, tris.ravel()]).astype('<f4').tofile(out + '/skin.bin')
np.concatenate([shade, H]).astype('<f4').tofile(out + '/shade.bin')
print(k, 'letters and', len(P), 'points of teeth and tongue; the bite from', P.min(0).round(3), 'to', P.max(0).round(3))
