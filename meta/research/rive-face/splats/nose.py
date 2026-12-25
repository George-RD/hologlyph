"""NOSE: the form of her nose. `shaped` is the sculpting, one smooth map for the skin and what lies on it; `Relief` is what
comes of it as light sees it: a smooth height over her face with the nostrils closed, from which even.py takes the way
each letter of it faces, how open it is to the sky and whether the lamp reaches it."""
import numpy as np, trimesh
from scipy.ndimage import gaussian_filter, grey_closing, map_coordinates
LAMP = (-.28, .50, .82)   # as noseLit in glyphs.wgsl
def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def bump(x, c, w): return np.exp(-((x - c) / w) ** 2)
def shaped(p):
    x, y, z = p.T.astype(float); ax = np.abs(x); q = p.astype(float).copy()
    on = ss(.075, .035, ax) * ss(.045, .062, y) * ss(.235, .20, y) * ss(.215, .245, z) * np.where(y > .13, 1 - ss(.13, .15, y) * ss(.040, .052, ax), 1)   # not her eyes
    # A narrow bridge that opens softly into a small round tip and its wings.
    wide = 1 - .15 * bump(y, .080, .024) - .06 * bump(y, .150, .030)
    q[:, 0] = x * (1 + (wide - 1) * on)
    # The line of it from the side: a little lower half way down, and a tip that is lifted.
    q[:, 2] -= (.0045 * bump(y, .150, .026) + .0030 * bump(y, .176, .02)) * on * ss(.030, .008, ax)
    q[:, 1] += .0035 * bump(y, .082, .018) * ss(.290, .315, z) * on
    return q
def turned(p):
    """CHEEKS: the far side of her face as she turns. Beyond the eye the bone of the brow and the temple come out a little, so that there is
    skin outside it, and the cheek under it goes in and back, or it stood out like a ball: one long line from temple to jaw."""
    x, y, z = p.T.astype(float); ax = np.abs(x); q = p.astype(float).copy(); front = ss(.04, .11, z)
    by = .0100 * bump(y, .160, .026) * ss(.146, .170, ax) - .0085 * bump(y, .094, .032) * ss(.110, .150, ax)
    q[:, 0] += np.sign(x) * .77 * by * front; q[:, 2] += .64 * by * front
    return q
class Relief:
    FLAT = .56; G = .001; X = .11; Y0, Y1 = .02, .27
    def __init__(s, P, T, soft=.0034):
        xs = np.arange(-s.X, s.X + 1e-9, s.G); ys = np.arange(s.Y0, s.Y1 + 1e-9, s.G); g = np.stack(np.meshgrid(ys, xs, indexing='ij'), -1)
        o = np.stack([g[..., 1].ravel(), g[..., 0].ravel(), np.full(g[..., 0].size, .7)], 1); m = trimesh.Trimesh(P, T, process=False)
        p, r, t = m.ray.intersects_location(o, np.tile([0, 0, -1.], (len(o), 1)), multiple_hits=False); z = np.full(len(o), .2); z[r] = p[:, 2]; z = z.reshape(g.shape[:2]); z = .5 * (z + z[:, ::-1])
        s.x, s.y = g[..., 1], g[..., 0]; ax = np.abs(s.x)
        closed = grey_closing(z, (15, 21)); k = ss(.060, .045, ax) * ss(.050, .058, s.y) * ss(.115, .100, s.y); z = z + (closed - z) * k
        z = gaussian_filter(z, soft / s.G)
        s.z = s.sculpt(z, ax, s.y); gy, gx = np.gradient(s.z, s.G); n = np.stack([-gx, -gy, 1 + 0 * gx], -1); s.n = n / np.linalg.norm(n, axis=-1, keepdims=True)
    def sculpt(s, z, ax, y):
        # What writing this coarse cannot carry unless it is cut a little deeper: the ball of the tip, a wing to either side, the crease round it.
        q = lambda cx, cy, wx, wy: np.exp(-((ax - cx) / wx) ** 2 - ((y - cy) / wy) ** 2)
        z = z * s.FLAT + .0100 * q(0, .0775, .0205, .0145) + .0120 * q(.0290, .0775, .0120, .0120)
        z = z - .0012 * q(.0200, .0915, .0060, .0110) - .0040 * q(.0415, .0880, .0065, .0190)
        return z
    def at(s, a, x, y): c = [(np.clip(y, s.Y0, s.Y1) - s.Y0) / s.G, (np.clip(x, -s.X, s.X) + s.X) / s.G]; return map_coordinates(a, c, order=1, mode='nearest')
    def over(s, x, y):
        """Where all of this holds: her nose, and a little of what is beside and under it."""
        ax = np.abs(x); return ss(.070, .050, ax - .014 * bump(y, .095, .030)) * ss(.036, .052, y) * ss(.245, .215, y) * (1 - ss(.150, .172, y) * ss(.030, .046, ax))
    def faces(s, x, y):
        """The way it faces, as it is lit; its under side a little shallower still."""
        n = np.stack([s.at(s.n[..., k], x, y) for k in range(3)], 1); n[:, 1] *= np.where(n[:, 1] < 0, .55, 1); return n / np.linalg.norm(n, axis=1, keepdims=True)
    def off(s, down, over): return np.indices(s.z.shape) + np.array([down, over])[:, None, None]
    def occluded(s, reach=.05, n=24):
        """How open it is to the sky, over the height itself."""
        out = np.zeros_like(s.z); d = np.arange(2, int(reach / s.G), 2)
        for a in np.arange(n) / n * 2 * np.pi:
            h = np.zeros_like(s.z)
            for k in d:
                zz = map_coordinates(s.z, s.off(np.sin(a) * k, np.cos(a) * k), order=1, mode='nearest'); h = np.maximum(h, (zz - s.z) / (k * s.G))
            out += 1 - h / np.sqrt(1 + h * h)
        return out / n
    def lit(s, lamp, spread=.16, n=9, reach=.09):
        """How much of a soft lamp each place can see."""
        out = np.zeros_like(s.z); w = 0
        for i in range(-n // 2 + 1, n // 2 + 1):
            for j in (-1, 0, 1):
                l = np.asarray(lamp) + np.array([i / n * 2 * spread, j * spread * .7, 0]); l = l / np.linalg.norm(l); c = np.ones_like(s.z)
                for k in np.arange(3, int(reach / s.G), 2.):
                    zz = map_coordinates(s.z, s.off(l[1] * k / np.hypot(l[0], l[1]), l[0] * k / np.hypot(l[0], l[1])), order=1, mode='nearest')
                    c = np.minimum(c, 1 - ss(.0005, .0030, zz - (s.z + k * s.G * l[2] / np.hypot(l[0], l[1]))))
                out += c; w += 1
        return gaussian_filter(out / w, 1.5)
