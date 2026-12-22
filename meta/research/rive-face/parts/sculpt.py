"""Reshape the exported head. Usage: sculpt.py <exported dir> <project dir>

One smooth map of space moves everything at once: the rows of letters, the
glass, the eyes, and each mouth shape's movement, so speech still fits the
face it is given. The bust is 1.0 tall, y from -0.5 to 0.5, with the chin at -0.165."""
import sys
import numpy as np
import trimesh
from muscles import MUSCLES
AT = {name: i for i, (name, _) in enumerate(MUSCLES)}
src, out = sys.argv[1:3]

def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)
def bump(x, c, w): return np.exp(-((x - c) / w) ** 2)

EYE = np.array([.0915, .1779, .1837]); EYE_R = .04442; EYE_BIG = 1.28
WIDTH = np.array([(-.52, .84), (-.40, .84), (-.32, .78), (-.25, .73), (-.20, .75), (-.165, .74), (-.12, .87), (-.07, .935), (-.02, .935),
                  (.04, .965), (.10, 1.015), (.16, .995), (.22, .97), (.30, .97), (.40, .97), (.52, .97)])
ys = np.linspace(-.6, .6, 1201); k = np.interp(ys, WIDTH[:, 0], WIDTH[:, 1])
g = np.exp(-(np.linspace(-.06, .06, 121) / .022) ** 2); k = np.convolve(np.pad(k, 60, 'edge'), g / g.sum(), 'valid')

def shape(p, eyes=True):
    q = p.astype(np.float64).copy()
    x, y, z = p.T.astype(np.float64); side = np.sign(x); ax = np.abs(x)
    front = ss(.12, .24, z)
    # Ears: smaller, and closer to the head.
    ear = ss(.232, .242, ax) * ss(-.03, .01, y) * ss(.27, .23, y)
    ax2 = np.where(ear > 0, ax - (ax - .232) * .68 * ear, ax)
    yy = y + (.11 - y) * .22 * ear
    # The mask of the face: broad at the cheekbones, tapering to a fine chin.
    ax2 = ax2 * np.interp(y, ys, k)
    # Nose: a slimmer bridge and wings, a lighter tip.
    nose = ss(.0, .03, y) * ss(.235, .17, y) * ss(.235, .28, z) * ss(.085, .045, ax)
    ax2 *= 1 - (.27 + .10 * bump(y, .075, .025)) * nose
    zz = z - .009 * nose * bump(y, .08, .04) - .004 * bump(y, .15, .03) * bump(ax, .035, .014) * front
    yy += .007 * nose * bump(y, .06, .035)
    # Brow: less of a shelf, and lifted at its outer end.
    brow = bump(y, .238, .032) * front
    zz -= .017 * brow
    yy += .007 * bump(y, .235, .045) * front
    zz += .007 * bump(y, .212, .022) * ss(.17, .1, ax) * front
    # Lips: fuller, a little further forward, their width kept from the taper.
    lips = ss(.115, .06, ax) * bump(y, -.030, .042) * ss(.15, .22, z)
    ax2 *= 1 - .01 * lips
    yy += (y + .030) * np.where(y > -.030, .62, .34) * lips
    # A dip in the middle of the upper lip, and a shadow under the lower one.
    zz -= .0035 * bump(y, .004, .009) * bump(ax, 0, .008) * front
    zz -= .006 * bump(y, -.092, .016) * bump(ax, 0, .05) * front
    # A shorter upper lip, so the mouth sits closer under the nose.
    yy += .007 * bump(y, -.03, .045) * ss(.14, .08, ax) * front
    zz += .007 * lips * ss(.09, .0, ax)
    # Cheeks: high, with a soft hollow under them.
    zz += .012 * bump(y, .092, .030) * bump(ax, .128, .036) * ss(.05, .15, z)
    ax2 += .005 * bump(y, .095, .030) * bump(ax, .175, .04) * ss(.0, .1, z)
    hollow = bump(y, .005, .040) * bump(ax, .135, .036) * ss(-.02, .12, z)
    ax2 -= .006 * hollow
    zz -= .004 * hollow
    # Jaw: keeps its width past the mouth, then turns a clear corner.
    corner = bump(y, -.085, .040) * ss(.07, .125, ax) * ss(-.10, .0, z) * ss(.24, .12, z)
    ax2 += .008 * corner
    yy -= .003 * corner
    # Chin: small, a little flat, and forward.
    zz += .007 * bump(y, -.135, .035) * ss(.07, .02, ax) * front
    yy += .004 * ss(-.12, -.16, y) * ss(.035, .0, ax) * ss(.05, .2, z)
    # Crown: a longer line, swept back.
    up = ss(.27, .5, y)
    zz -= .035 * up + .012 * ss(-.05, -.3, z) * ss(.0, .25, y)
    yy -= .046 * up * ss(-.05, .2, z)
    # Neck: slim and long, the shoulders falling away from it.
    neck = ss(-.36, -.27, y) * ss(-.12, -.19, y) * ss(.17, .08, z)
    zz = zz + (-.075 - zz) * .20 * neck
    yy -= .045 * ss(-.2, -.34, y) + .07 * ss(.12, .36, ax) * ss(-.24, -.36, y)
    # Hair cropped close: barely proud of the skull.
    line = .200 + .80 * z - .055 * ss(.05, .16, ax)
    hair = ss(-.005, .075, y - line) * ss(-.12, .04, y)
    lift = hair * .006
    out = np.stack([ax2, yy - .16, zz + .05], 1); out /= np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-6)
    ax2 = ax2 + out[:, 0] * lift * .6; yy = yy + out[:, 1] * lift; zz = zz + out[:, 2] * lift * .9
    # A shorter lower face, taken back again down the neck.
    yy += .092 * np.clip(.1779 - y, 0, .343) * ss(-.46, -.20, y)
    q = np.stack([side * ax2, yy, zz], 1)
    if eyes:
        # Round each eye the map is a plain enlargement, so lids and ball agree.
        c2 = shape(EYE[None], False)[0]; c2[2] -= .0045
        local = np.stack([ax, y, z], 1) - EYE
        near = ss(.098, .05, np.sqrt(local[:, 0] ** 2 + (local[:, 1] * 1.25) ** 2)) * ss(.1, .16, z)
        to = c2 + local * EYE_BIG
        to[:, 1] += local[:, 0] * .13 * near        # the outer corner lifts
        to[:, 0] *= side
        q += (to - q) * near[:, None]
    return q

def lips_at(p):
    """How far inside the red of the lips a point of the original head is, negative outside."""
    x, y, z = p.T.astype(np.float64); u = np.abs(x) / .081; seam = -.030
    in_ = np.maximum(1 - u ** 1.9, 0)
    top = seam + .025 * in_ * (1 - .20 * bump(u, 0, .13)) - .02 * np.maximum(u - 1, 0)
    low = seam - .032 * np.maximum(1 - u ** 2.3, 0) + .02 * np.maximum(u - 1, 0)
    return np.where(z > .15, np.minimum(top - y, y - low), -1.)

# Closed lips, made afresh. The export's P lifts the lower lip as if the jaw hung
# open beneath it; with the jaw shut that carried it up over the upper one. Here
# both lips move towards the line between them, by a map that keeps the order of
# things, so they can meet and press but never pass.
SEAM = -.028
def press(p):
    q = p.astype(np.float64).copy(); x, y, z = p.T.astype(np.float64)
    near = ss(.115, .055, np.abs(x)) * ss(.15, .22, z); d = y - SEAM
    q[:, 1] -= d * .34 * np.exp(-(d / .034) ** 2) * near
    q[:, 2] += (.0035 * bump(np.abs(d), .036, .016) - .0055 * bump(d, 0, .013)) * near
    q[:, 0] *= 1 - .035 * near * bump(d, 0, .03)
    return q
def tuck(p, low):
    """F: the lower lip slips in under the teeth, the upper one lifts off it."""
    q = p.astype(np.float64).copy(); x, y, z = p.T.astype(np.float64)
    near = ss(.105, .04, np.abs(x)) * ss(.15, .22, z)
    q[:, 1] += near * (low * .004 * bump(y, -.045, .03) + (1 - low) * .012 * bump(y, -.014, .026))
    q[:, 2] -= near * low * .015 * bump(y, -.040, .026)
    return q
def remake(p, d):
    """Make P and F in a set of muscles: d is muscles x points x (3 or 6)."""
    jaw = d[AT['jaw'], :, 1]; low = np.clip(jaw / jaw.min() * 1.15, 0, 1)
    d[AT['press'], :, :3] = press(p) - p; d[AT['tuck'], :, :3] = tuck(p, low) - p
def arch(p, d, c):
    """A lid goes round the eye, and a straight line from open to shut goes
    through it. This is what to add half way: p and d after sculpting, c its eyes."""
    for side in 'LR':
        half = p + .5 * d[AT['blink' + side], :, :3]; moves = np.linalg.norm(d[AT['blink' + side], :, :3], axis=1) > 1e-4
        x = c[0] if p[moves, 0].mean() > 0 else -c[0]; away = half - [x, c[1], c[2]]; r = np.linalg.norm(away, axis=1)
        need = np.where(moves & (half[:, 2] > c[2]), np.maximum(EYE_R * EYE_BIG * 1.02 - r, 0), 0)
        d[AT['arc' + side], :, :3] = away / np.maximum(r, 1e-6)[:, None] * np.minimum(need, .02)[:, None]

def lashes_at(p, mesh):
    """1 on the edge of the lids, falling away from it: seen from the front, how
    near a point is to the opening the eye looks out of. Fainter underneath."""
    g = np.linspace(-.075, .075, 221); gx, gy = np.meshgrid(g, g * .6, indexing='ij')
    o = np.stack([EYE[0] + gx.ravel(), EYE[1] + gy.ravel(), np.full(gx.size, .6)], 1)
    at, ray, _ = mesh.ray.intersects_location(o, np.tile([0., 0, -1], (len(o), 1)), multiple_hits=False)
    z = np.full(len(o), -1.); z[ray] = at[:, 2]
    r2 = EYE_R ** 2 - (o[:, 0] - EYE[0]) ** 2 - (o[:, 1] - EYE[1]) ** 2
    open_ = (r2 > 0) & (z < EYE[2] + np.sqrt(np.maximum(r2, 0)))
    hole = o[open_][:, :2]; mid = np.array([hole[:, 0].mean(), hole[:, 1].mean()])
    x, y = np.abs(p[:, 0]), p[:, 1]
    near = np.flatnonzero((np.abs(x - EYE[0]) < .09) & (np.abs(y - EYE[1]) < .06) & (p[:, 2] > .1))
    d = np.full(len(p), 1.)
    for i in near: d[i] = np.sqrt(((hole - [x[i], y[i]]) ** 2).sum(1).min())
    # The corners tilt, so above and below are judged from the line between them.
    left, right = hole[hole[:, 0].argmin()], hole[hole[:, 0].argmax()]
    line = left[1] + (right[1] - left[1]) * (x - left[0]) / (right[0] - left[0])
    print('eye opening', left.round(4), right.round(4), 'height', np.ptp(hole[:, 1]).round(4))
    return np.clip(1 - d * np.where(y > line - .002, 1., 2.) / .03, 0, 1)

def frame(p):
    """How the map turns normals here: the inverse transpose of its gradient."""
    e = 1e-4; J = np.zeros((len(p), 3, 3))
    for a in range(3):
        d = np.zeros(3); d[a] = e
        J[:, :, a] = (shape(p + d) - shape(p - d)) / (2 * e)
    return np.transpose(np.linalg.inv(J), (0, 2, 1))
def turn(N, n): return np.einsum('nij,nj->ni', N, n)

h = np.fromfile(src + '/head.bin', '<f4'); n, shapes = int(h[0]), int(h[2])
rest = h[16:16 + n * 8].reshape(n, 8); p0 = rest[:, :3].astype(np.float64).copy(); p1 = shape(p0)
b = np.fromfile(src + '/skin.bin', '<f4'); v, count = int(b[0]), int(b[1])
face = trimesh.Trimesh(b[4:4 + v * 6].reshape(v, 6)[:, :3].astype(np.float64), b[-count:].astype(int).reshape(-1, 3), process=False)
# Words fade out towards the lashes.
size = np.linalg.norm(rest[:, 4:7], axis=1, keepdims=True) * (1 - .75 * ss(.55, .9, lashes_at(p0, face)))[:, None]; m = turn(frame(p0), rest[:, 4:7].astype(np.float64))
skin = int(h[1]); rest[:skin, 3] = np.minimum(rest[:skin, 3], 1) + ss(-.001, .003, lips_at(p0[:skin])) * (rest[:skin, 3] > .5)
rest[:, 4:7] = m / np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9) * size; rest[:, :3] = p1
d = h[16 + n * 8:16 + n * 8 + shapes * n * 3].reshape(shapes, n, 3)
remake(p0, d)
for s in range(shapes): d[s] = shape(p0 + d[s]) - p1
c = shape(EYE[None], False)[0]; c[2] -= .0045
arch(p1, d, c); d[AT['arcL'], skin:] = 0; d[AT['arcR'], skin:] = 0
h[4:12] = [-c[0], c[1], c[2], EYE_R * EYE_BIG, c[0], c[1], c[2], EYE_R * EYE_BIG]

r = b[4:4 + v * 6].reshape(v, 6); p0 = r[:, :3].astype(np.float64).copy()
tri = b[-count:].astype(int).reshape(-1, 3)
# Which of the skin is inside the mouth: whatever has lips in front of it.
A, B, C = (p0[tri[:, i]] for i in range(3)); inside = np.zeros(v)
where = np.flatnonzero((abs(p0[:, 0]) < .1) & (p0[:, 1] > -.13) & (p0[:, 1] < .035) & (p0[:, 2] > -.15))
near = (np.abs(A[:, 0]) < .13) & (A[:, 1] > -.18) & (A[:, 1] < .06) & (A[:, 2] > .1); A, B, C = A[near], B[near], C[near]
den = (B[:, 1] - C[:, 1]) * (A[:, 0] - C[:, 0]) + (C[:, 0] - B[:, 0]) * (A[:, 1] - C[:, 1]); den = np.where(abs(den) < 1e-12, 1e-12, den)
for i in where:
    x, y, z = p0[i]
    u = ((B[:, 1] - C[:, 1]) * (x - C[:, 0]) + (C[:, 0] - B[:, 0]) * (y - C[:, 1])) / den
    w = ((C[:, 1] - A[:, 1]) * (x - C[:, 0]) + (A[:, 0] - C[:, 0]) * (y - C[:, 1])) / den; t = 1 - u - w
    hit = (u >= 0) & (w >= 0) & (t >= 0); zz = u * A[:, 2] + w * B[:, 2] + t * C[:, 2]
    if (hit & (zz > z + .006)).any(): inside[i] = 1
red = np.clip(lips_at(p0) / .04 + .5, 0, 1)   # sharp once interpolated: a distance, not a mask
lash = lashes_at(p0, face)
N = frame(p0); p1 = shape(p0); m = turn(N, r[:, 3:].astype(np.float64)); l = np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9)
# A short normal marks the inside of the mouth for the shader.
mark = np.where(inside > 0, .4, 1.)[:, None]
r[:, :3] = p1; r[:, 3:] = m / l * mark
d = b[4 + v * 6:4 + v * 6 + shapes * v * 6].reshape(shapes, v, 6); remake(p0, d)
for s in range(shapes):
    move = shape(p0 + d[s, :, :3]) - p1
    d[s, :, 3:] = turn(N, d[s, :, 3:].astype(np.float64)) / l * mark
    d[s, :, :3] = move
arch(p1, d, c)
b.tofile(out + '/skin.bin')

# Light, worked out once: how open each point is to the sky, and how much of
# a large soft lamp up to the left it can see. The lamp stays with the head,
# which turns too little for anyone to notice.
solid = trimesh.Trimesh(p1, tri, process=False)
def visible(points, normals, directions):
    seen = np.zeros(len(points)); total = np.zeros(len(points)); start = points + normals * .004
    for w in directions:
        c = normals @ w; lit = np.flatnonzero(c > .02)
        hit = solid.ray.intersects_any(start[lit], np.repeat(w[None], len(lit), 0))
        seen[lit] += c[lit] * ~hit; total[lit] += c[lit]
    return np.where(total > .5, seen / np.maximum(total, 1e-6), 1.)   # facing away is shade enough
def around(axis, spread, count):
    i = np.arange(count) + .5; z = 1 - i / count * spread; a = i * 2.39996; r = np.sqrt(1 - z * z)
    t = np.cross(axis, [0, 1, .1]); t /= np.linalg.norm(t); u = np.cross(axis, t)
    return (r * np.cos(a))[:, None] * t + (r * np.sin(a))[:, None] * u + z[:, None] * axis
KEY = np.array([-.52, .62, .59]); KEY /= np.linalg.norm(KEY)
def light(points, normals):
    unit = normals / np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-9)
    ao = visible(points, unit, around(np.array([0., 0, 1]), 2., 160)); key = visible(points, unit, around(KEY, .07, 48))
    return np.round(ao, 3), np.round(key, 3)
ao, key = light(p1, r[:, 3:].astype(np.float64)); np.stack([ao, key, red, lash], 1).astype('<f4').tofile(out + '/shade.bin')
ao, key = light(rest[:, :3].astype(np.float64), rest[:, 4:7].astype(np.float64))
rest[:, 7] = np.round(ao * 1000) + key * .999          # two numbers in one
h.tofile(out + '/head.bin')
print('open to the sky: mean %.2f, least %.2f' % (ao.mean(), ao.min()))
print('inside the mouth:', int(inside.sum()), 'of', v, '| eye', c.round(4), '| largest move', np.abs(p1 - p0).max().round(3))
