"""Reshape the exported head. Usage: sculpt.py <exported dir> <project dir>

One smooth map of space moves everything at once: the rows of letters, the
glass, the eyes, and each mouth shape's movement, so speech still fits the
face it is given. The bust is 1.0 tall, y from -0.5 to 0.5, with the chin at -0.165."""
import sys
import numpy as np
src, out = sys.argv[1:3]

def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)
def bump(x, c, w): return np.exp(-((x - c) / w) ** 2)

EYE = np.array([.0915, .1779, .1837]); EYE_R = .04442; EYE_BIG = 1.13
WIDTH = np.array([(-.52, .84), (-.40, .84), (-.32, .80), (-.25, .76), (-.20, .77), (-.165, .76), (-.12, .80), (-.07, .85), (-.02, .895),
                  (.04, .945), (.10, .985), (.16, .975), (.22, .97), (.30, .97), (.40, .97), (.52, .97)])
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
    ax2 *= 1 - .27 * nose
    zz = z - .009 * nose * bump(y, .08, .04)
    yy += .007 * nose * bump(y, .06, .035)
    # Brow: less of a shelf, and lifted at its outer end.
    brow = bump(y, .238, .032) * front
    zz -= .015 * brow
    yy += .007 * bump(y, .235, .045) * front
    zz += .007 * bump(y, .212, .022) * ss(.17, .1, ax) * front
    # Lips: fuller, a little further forward, their width kept from the taper.
    lips = ss(.115, .06, ax) * bump(y, -.030, .042) * ss(.15, .22, z)
    ax2 *= 1 + .07 * lips
    yy += (y + .030) * .30 * lips
    # A shorter upper lip, so the mouth sits closer under the nose.
    yy += .007 * bump(y, -.03, .045) * ss(.14, .08, ax) * front
    zz += .007 * lips * ss(.09, .0, ax)
    # Cheeks: high, with a soft hollow under them.
    zz += .006 * bump(y, .085, .035) * bump(ax, .125, .035) * ss(.05, .15, z)
    ax2 -= .006 * bump(y, -.005, .045) * bump(ax, .15, .045) * ss(-.05, .1, z)
    # Chin: small, and forward.
    zz += .008 * bump(y, -.135, .035) * ss(.07, .02, ax) * front
    yy += .010 * ss(-.09, -.16, y) * ss(.05, .2, z)
    # Crown: a longer line, swept back.
    up = ss(.27, .5, y)
    zz -= .035 * up + .012 * ss(-.05, -.3, z) * ss(.0, .25, y)
    yy -= .018 * up * ss(-.05, .2, z)
    # Neck: slim and long, the shoulders falling away from it.
    neck = ss(-.36, -.27, y) * ss(-.12, -.19, y) * ss(.17, .08, z)
    zz = zz + (-.075 - zz) * .20 * neck
    yy -= .045 * ss(-.2, -.34, y) + .07 * ss(.12, .36, ax) * ss(-.24, -.36, y)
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
size = np.linalg.norm(rest[:, 4:7], axis=1, keepdims=True); m = turn(frame(p0), rest[:, 4:7].astype(np.float64))
rest[:, 4:7] = m / np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9) * size; rest[:, :3] = p1
d = h[16 + n * 8:16 + n * 8 + shapes * n * 3].reshape(shapes, n, 3)
for s in range(shapes): d[s] = shape(p0 + d[s]) - p1
c = shape(EYE[None], False)[0]; c[2] -= .0045
h[4:12] = [-c[0], c[1], c[2], EYE_R * EYE_BIG, c[0], c[1], c[2], EYE_R * EYE_BIG]
h.tofile(out + '/head.bin')

b = np.fromfile(src + '/skin.bin', '<f4'); v, count = int(b[0]), int(b[1])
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
N = frame(p0); p1 = shape(p0); m = turn(N, r[:, 3:].astype(np.float64)); l = np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9)
# A short normal marks the inside of the mouth for the shader.
mark = np.where(inside > 0, .4, 1.)[:, None]
r[:, :3] = p1; r[:, 3:] = m / l * mark
d = b[4 + v * 6:4 + v * 6 + shapes * v * 6].reshape(shapes, v, 6)
for s in range(shapes):
    move = shape(p0 + d[s, :, :3]) - p1
    d[s, :, 3:] = turn(N, d[s, :, 3:].astype(np.float64)) / l * mark
    d[s, :, :3] = move
b.tofile(out + '/skin.bin')
print('inside the mouth:', int(inside.sum()), 'of', v, '| eye', c.round(4), '| largest move', np.abs(p1 - p0).max().round(3))
