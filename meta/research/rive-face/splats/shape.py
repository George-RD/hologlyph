"""A softer lower face. Usage: shape.py <head dir>    (after ears.py, before even.py; the head is changed where it lies)

One smooth map of space, `shaped`: from her lower lip down to her chin she is SHORT times shorter, and from under her cheekbones
down to her chin she is drawn in, a little more all the way down, to a soft oval. Her lips, her teeth and all above stay as they
are; her throat goes with her chin and is itself again at the foot of her neck. What her muscles do is scaled by the same map, so
no shape folds that did not before. Her jaw is bone: it still drops as far, or her lips would part from it.
`before` is the way back, for what is told by where on her it was: common.wgsl has the same numbers."""
import os, sys, numpy as np
from scipy.interpolate import PchipInterpolator
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.dirname(os.path.abspath(__file__)) + '/../parts']
RISE, CHIN_IN = .0140, .085                              # her chin comes up by RISE, and what is between it and her lower lip evenly less; and how much more her chin itself is drawn in, in front of her throat
IN = np.array([(-.60, 0), (-.40, 0), (-.34, .008), (-.27, .034), (-.21, .058), (-.165, .080), (-.13, .092), (-.10, .092), (-.06, .084), (-.04, .079), (-.02, .070), (.0, .058), (.02, .040), (.053, .016), (.080, .002), (.095, 0), (.60, 0)])
UP = np.array([(-.60, 0), (-.40, 0), (-.36, .02), (-.27, .46), (-.20, .88), (-.165, .985), (-.140, 1), (-.133, .985), (-.115, .84), (-.060, .205), (-.046, .055), (-.036, 0), (.60, 0)])
_wide = PchipInterpolator(*np.array([(-.60, 0), (-.40, 0), (-.36, .02), (-.27, .46), (-.20, .88), (-.165, .985), (-.140, 1), (-.115, .93), (-.03, .37), (.02, .06), (.045, 0), (.60, 0)]).T)
_in, _up = PchipInterpolator(*IN.T), PchipInterpolator(*UP.T)
def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def drawn(x, y, z):
    """How much of her width is taken here: none of it about her mouth, however she moves it."""
    ax = np.abs(x); mouth = ss(-.085, -.045, y) * ss(.08, .13, z); return _in(y) * (1 - mouth * (1 - ss(.078, .185, ax))) + CHIN_IN * ss(-.015, -.135, y) * ss(-.250, -.160, y) * ss(-.10, .09, z)
def risen(x, y):
    """How far up it goes. At the corners of her jaw that is taken from more of her cheek, or what is under them would lie flat and her lines run away from us there."""
    side = ss(.085, .135, np.abs(x)); return RISE * (_up(y) * (1 - side) + side * _wide(y))
def shaped(p): x, y, z = np.moveaxis(np.asarray(p, float), -1, 0); return np.stack([x * (1 - drawn(x, y, z)), y + risen(x, y), z], -1)
def before(p):
    """Where on her this was. A few steps are enough: she is not moved far."""
    p = np.asarray(p, float); q = p.copy()
    for _ in range(12): q = q + p - shaped(q)
    return q
def spared(name, p):
    """FINAL14: how much is kept of what a smile does to the side of her cheek: outwards, up and forwards. The scan pushes it out there by a tenth of her width, and as she
    turned it stood out from her outline like a knob, with a dent over it where the muscle under her eye draws in. It still rises as far; it is only not stuffed."""
    ax, y = np.abs(p[:, 0]), p[:, 1]; by = ss(.085, .145, ax) * ss(-.100, -.010, y) * ss(.185, .125, y); o = 0 * by + 1
    if name.startswith('smile'): return np.stack([1 - .82 * by, 1 - .16 * by, 1 - .60 * by], -1)
    if name.startswith('cheek'): return np.stack([1 - .90 * by, 1 - .16 * by, 1 - .50 * by], -1)
    return np.stack([o, o, o], -1)
def slopes(p, e=1e-4): return np.stack([(shaped(p + e * d) - shaped(p - e * d)) / (2 * e) for d in np.eye(3)], -1)   # how the map turns and scales a small step, point by point
def softened(P, N, on, T, turns=7):
    """The scan has a shelf along the corners of her jaw, where her cheek turns under. It is what made her look heavy, and lines broke at it once her
    chin was lifted. It is evened out here, from her chin to below her ears and nowhere else."""
    new = np.cumsum(on) - 1; T = new[T[on[T].all(1)]]; _, first, w = np.unique(P.round(5), axis=0, return_index=True, return_inverse=True); w = w.ravel(); q = P[first]; n = len(q)
    e = np.unique(np.sort(np.concatenate([w[T[:, [0, 1]]], w[T[:, [1, 2]]], w[T[:, [2, 0]]]]), 1), axis=0); e = e[e[:, 0] != e[:, 1]]; deg = np.bincount(e.ravel(), minlength=n)[:, None]
    ax, y, z = np.abs(q[:, 0]), q[:, 1], q[:, 2]; by = (ss(.085, .115, ax) * ss(.0, -.045, y) * ss(-.165, -.125, y) * ss(-.09, -.03, z) * ss(.190, .140, z))[:, None]
    def faces(q): f = np.cross(q[w[T[:, 1]]] - q[w[T[:, 0]]], q[w[T[:, 2]]] - q[w[T[:, 0]]]); m = np.zeros((n, 3)); [np.add.at(m, w[T[:, k]], f) for k in range(3)]; return m
    was = faces(q); at = q.copy()
    for _ in range(turns): m = np.zeros((n, 3)); np.add.at(m, e[:, 0], at[e[:, 1]]); np.add.at(m, e[:, 1], at[e[:, 0]]); at += (m / np.maximum(deg, 1) - at) * .6 * by
    m = was / np.maximum(np.linalg.norm(was, axis=1, keepdims=True), 1e-12); move = ((at - q) * m).sum(1, keepdims=True) * m; at = q + move; now = faces(at); on_ = (by[w, 0] > 0) & (np.linalg.norm(N, axis=1) > .7); N = N.copy(); m = now[w[on_]] / np.maximum(np.linalg.norm(now[w[on_]], axis=1, keepdims=True), 1e-12); N[on_] = m * np.sign((m * N[on_]).sum(1, keepdims=True))
    print('shelf along her jaw, moved at most', np.abs(move).max(0).round(4)); return P + move[w] * (np.linalg.norm(N, axis=1) > .7)[:, None], N
if __name__ == '__main__':
    from muscles import MUSCLES
    d = sys.argv[1]; b = np.fromfile(d + '/skin.bin', '<f4'); v, s = int(b[0]), int(b[2]); mesh = b[4:4 + v * 6].reshape(v, 6); moves = b[4 + v * 6:4 + v * 6 + s * v * 6].reshape(s, v, 6)
    size = np.linalg.norm(mesh[:, 3:], axis=1); on = size > .3; P = mesh[on, :3].astype(float); N = mesh[on, 3:].astype(float)   # but not her teeth, which are told apart by how short their normals are
    P, N = softened(P, N, on, b[-int(b[1]):].astype(int).reshape(-1, 3)); mesh[on, :3] = P
    J = slopes(P); assert (np.linalg.det(J) > .5).all(); back = np.linalg.inv(J)
    def faces(n): m = np.einsum('nji,nj->ni', back, n); return m * (np.linalg.norm(n, axis=1) / np.maximum(np.linalg.norm(m, axis=1), 1e-9))[:, None]
    N2 = faces(N); BONE = {i for i, (k, _) in enumerate(MUSCLES) if k in ('jaw', 'seal', 'zip')}; thin = 1 - drawn(*P.T)
    for i in range(s):
        m = moves[i][on].astype(float)
        if not np.abs(m).any(): continue
        m[:, 3:] = faces(N + m[:, 3:]) - N2; m[:, :3] = m[:, :3] * np.stack([thin, 0 * thin + 1, 0 * thin + 1], 1) if i in BONE else np.einsum('nij,nj->ni', J, m[:, :3])
        k = spared(MUSCLES[i][0], P); m[:, 3:] *= k.mean(1, keepdims=True); m[:, :3] *= k; moves[i][on] = m
    q = shaped(P); print('reshaped: moved at most', np.abs(q - P).max(0).round(4), 'squeezed at most', np.linalg.det(J).min().round(3)); mesh[on, :3] = q; mesh[on, 3:] = N2; b.tofile(d + '/skin.bin')
    # The writing on her ears stands where her skin does.
    e = np.fromfile(d + '/ear.bin', '<f4'); net = e[:2 * 12 * 44 * 12].reshape(-1, 3, 4); net[:, 0, :3] = shaped(net[:, 0, :3]); e.tofile(d + '/ear.bin')
