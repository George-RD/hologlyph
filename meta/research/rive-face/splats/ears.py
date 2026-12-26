"""Give her ears. Usage: ears.py <head dir in> <head dir out>    (before even.py, which then writes on them as on the rest of her)

The scan's own ears are cut out, the side of her head is closed over smoothly where they stood, and a pair is
modelled on it: a height over the side of her head, one number for every place (z, y), so that a level line of writing can
run from her cheek over the ear and on behind it without a break. `form` is the whole of the modelling; even.py
asks it for the light too."""
import os, sys, shutil, numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator, RBFInterpolator, RegularGridInterpolator
here = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [here, here + '/../parts']
from paint import ss
from scipy.ndimage import gaussian_filter1d, gaussian_filter
# EARS5. Seen from the side: how far back (0 where it leaves her cheek, 1 at its back) and how far up (0 the lobe, 1 the top). RIM is its
# outline, from where the rim comes up out of the hollow, over the top, down behind and round the lobe to her jaw. CORE is where the
# hollow in the middle of it begins, the same way round. Between them its lines of writing run (`net`).
# EARS7: joined to her head all down its front, from the top root to the lobe; its writing runs in crescents that fill all of it, from the rim to where it
# leaves her cheek, so nothing in it is left bare. CORE is that line in front, with the small flap (the tragus) as a soft swell in it.
WIDE, HIGH, LEAN = .0830, .1340, .12                    # how large, and how far its top leans back
RIM = np.array([(.070, .700), (.085, .850), (.165, .955), (.34, .993), (.60, .968), (.835, .875), (.962, .742), (.988, .605), (.945, .480), (.865, .360), (.790, .250), (.710, .145), (.585, .052), (.42, .004), (.22, .012), (.085, .080)])   # EARS8: a broad round top and a small round lobe. EARS10: highest near the front and lower behind, so that it is as round from in front and as she bows, when what is behind comes up
# CORE says, for how far along the rim (first number), which place of that front line lies over against it: its writing is swept from the one to the other,
# so that a line in the middle of it stands as upright as she is seen, whichever way she is turned, and none is squeezed where the rim turns over at the top.
CORE = np.array([(.0, .050, .690), (.10, .047, .722), (.20, .046, .732), (.30, .043, .690), (.42, .035, .590), (.55, .030, .465), (.68, .040, .345), (.80, .055, .235), (.90, .060, .165), (1.0, .055, .125)])
ON = .0200   # KIN18: how much further forward it sits: turned 20 to 50 degrees it stood off behind her outline, and no head was seen behind it. As EAR_ON in letters.wgsl
def _placed(q): b, u = q[..., 0] * WIDE, (q[..., 1] - .5) * HIGH; return np.stack([ON - .0010 - b * np.cos(LEAN) - u * np.sin(LEAN), .1395 + u * np.cos(LEAN) - b * np.sin(LEAN) * .55], -1)
def _even(p, n):
    """n places at even steps along a smooth curve through these."""
    t = np.append(0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))); c = CubicSpline(t, p)(np.linspace(0, t[-1], 2000)); s = np.append(0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1)))
    return np.stack([np.interp(np.linspace(0, s[-1], n), s, c[:, k]) for k in (0, 1)], 1)
ROWS, COLS = 12, 44                                      # the net of its writing: from the rim in to the hollow, and along; as in stage.as and letters.wgsl
_over = lambda n: _placed(PchipInterpolator(CORE[:, 0], CORE[:, 1:])(np.linspace(0, 1, n)))
_rim, _core = _even(_placed(RIM), COLS), _over(COLS)
HUB = _placed(np.array([.47, .49]))
# All that belongs to it, as one closed line: the rim, and in front the edge of the hollow with the small flap before it.
_a = lambda q: np.arctan2(q[:, 1] - HUB[1], -(q[:, 0] - HUB[0]))
_front = _placed(np.array([(.045, .140), (.045, .220), (.035, .300), (.020, .370), (.010, .450), (.020, .530), (.035, .620)])); EDGE = np.concatenate([_rim[1:-1], _front])
TURNS = 128                                              # how far out its edge is each way round, 0 straight back; the shader has the same table
_t = np.arange(TURNS) / TURNS * 2 * np.pi; _k = _a(_even(np.concatenate([EDGE, EDGE[:1]]), 2000)); _r = np.hypot(*(_even(np.concatenate([EDGE, EDGE[:1]]), 2000) - HUB).T); _o = np.argsort(_k)
FAR = gaussian_filter1d(np.interp((_t + np.pi) % (2 * np.pi) - np.pi, _k[_o], _r[_o], period=2 * np.pi), 1.2, mode='wrap')
_front2 = _placed(np.array([(.045, .140), (.045, .220), (.035, .300), (.020, .370), (.010, .450), (.020, .530), (.035, .620)])); _e2 = _even(np.concatenate([_rim[1:-1], _front2, _rim[1:2]]), 2000); _k2 = _a(_e2); _r2 = np.hypot(*(_e2 - HUB).T); _o2 = np.argsort(_k2)   # FINAL8: and as far forward as its writing goes when it is seen from the side
FAR2 = np.maximum(FAR, gaussian_filter1d(np.interp((_t + np.pi) % (2 * np.pi) - np.pi, _k2[_o2], _r2[_o2], period=2 * np.pi), 1.2, mode='wrap'))
def _far(a): return np.interp(a, _t, FAR, period=2 * np.pi)
def polar(z, y):
    """How far out from the middle of the ear, 1 at its edge, and which way: 0 straight back, a quarter turn up."""
    a = np.arctan2(y - HUB[1], -(z - HUB[0])); return np.hypot(y - HUB[1], z - HUB[0]) / _far(a), a
def local(z, y):
    """How far back and how far up it is, as RIM has it."""
    p = np.stack([np.broadcast_to(z, np.broadcast(z, y).shape), np.broadcast_to(y, np.broadcast(z, y).shape)], -1).astype(float); o = _placed(np.zeros(2)); m = np.stack([_placed(np.array([1., 0])) - o, _placed(np.array([0, 1.])) - o], 1)
    return np.moveaxis((p - o) @ np.linalg.inv(m).T, -1, 0)
SWELL = .0055   # KIN18: how far her cheek comes up to the root of it. It was edge on there as she turned, and what is written on it went out: a black line stood between cheek and ear
LIFT = .0305                                             # how far its back stands off her head
def form(z, y):
    """How far she stands out here past the side of her head, and how open to the light it is. The folds are finer than her
    writing, and are in the light alone (`folds`)."""
    b, u = local(z, y); r, a = polar(z, y); lobe = ss(.30, .10, u)
    lift = LIFT * (1 - .16 * lobe) * (1 - .10 * ss(.75, 1., u)) * np.clip(b, 0, 1.3) ** (.95 - .15 * lobe)
    bowl = .0012 * np.exp(-((b - .42) / .15) ** 2 - ((u - .48) / .19) ** 2)
    # It leaves her cheek without a step, and behind it turns over and falls to her head.
    behind = ss(.10, .30, b + .6 * np.maximum(u - .8, 0) + .5 * np.maximum(.15 - u, 0)); fall = ss(1.10, 1.00, r) * behind + (1 - behind) * ss(1.35, .95, r)
    return np.where(r < 1.4, (lift - bowl) * fall, 0.), np.ones(np.shape(b))

def on_ear(x, y, z):
    """1 on an ear, 0 off it, soft over the last of her cheek."""
    return ss(1.30, 1.05, polar(z, y)[0]) * (np.abs(x) > .17)
def net():
    """Where its writing runs, seen from the side: ROWS from just inside the rim to the hollow, each COLS along."""
    t = np.linspace(0, 1, ROWS)[:, None, None]; q = _rim + (_core - _rim) * t; return q
from scipy.interpolate import LinearNDInterpolator, NearestNDInterpolator
_k = np.linspace(0, 1, 41); _q = np.stack([_even(_placed(RIM), 200) * (1 - t) + _over(200) * t for t in _k]); _v = np.stack(np.broadcast_arrays(_k[:, None], np.linspace(0, 1, 200)), -1); _in = LinearNDInterpolator(_q.reshape(-1, 2), _v.reshape(-1, 2)); _near = NearestNDInterpolator(_q.reshape(-1, 2), _v.reshape(-1, 2))
def across(z, y):
    """How far in from the rim, 0 to 1 at the hollow, and how far along it: its folds go the way of its lines."""
    q = np.stack([z, y], -1); v = _in(q); return np.moveaxis(np.where(np.isnan(v), _near(q), v), -1, 0)
def _ridge(t, m, w): return np.exp(-((t - m) / w) ** 2)
def _in_ear(z, y):
    t, k = across(z, y); b, u = local(z, y); return t, b, u, ss(.30, .16, u), ss(.0, .10, k), np.exp(-((b - .40) / .20) ** 2 - ((u - .46 - .25 * (b - .40)) / .17) ** 2)   # ..., how much lobe, not where the rim begins, and the hollow in the middle
def folds(z, y):
    """The folds of it, as a height, only for the light: the rim rolled over, a furrow inside it, the fold inside that, the hollow, the flap before it and the lobe."""
    t, b, u, lobe, front, bowl = _in_ear(z, y)
    return (.0022 * _ridge(t, .06, .10) - .0014 * _ridge(t, .22, .08) + .0024 * _ridge(t, .40, .10)) * (1 - lobe) * front - .0060 * bowl + .0024 * np.exp(-((b - .07) / .08) ** 2 - ((u - .42) / .10) ** 2) + .0040 * np.exp(-((b - .42) / .26) ** 2 - ((u - .12) / .10) ** 2)
def shade_(z, y):
    """How open it is, 1 all: a little less in the furrow, least in the hollow, never dark. And how much of the rim's own light is on it."""
    t, b, u, lobe, front, bowl = _in_ear(z, y)
    return np.clip(1 - .55 * _ridge(t, .27, .09) * front * (1 - lobe) - .62 * bowl, .34, 1), _ridge(t, .05, .11) + .35 * _ridge(t, .46, .08) * (1 - lobe) * front

FULL = .0130   # KIN18: how much fuller her skull is behind them
NECK = (.012, .018)   # JAW: how far up and down, and how far back and forth, it is evened out
MIDDLE, HALF = np.array([-.050, .132]), np.array([.088, .138])   # what is taken out and closed over
if __name__ == '__main__':
    import trimesh
    src, out = sys.argv[1:3]; os.makedirs(out, exist_ok=True)
    b = np.fromfile(src + '/skin.bin', '<f4'); v, c, s = int(b[0]), int(b[1]), int(b[2]); mesh = b[4:4 + v * 6].reshape(v, 6); moves = b[4 + v * 6:4 + v * 6 + s * v * 6].reshape(s, v, 6); T = b[-c:].astype(int).reshape(-1, 3); shade = np.fromfile(src + '/shade.bin', '<f4').reshape(v, 4)
    P = mesh[:, :3].astype(float); off = np.hypot((P[:, 2] - MIDDLE[0]) / HALF[0], (P[:, 1] - MIDDLE[1]) / HALF[1]); side = (np.abs(P[:, 0]) > .12) & (np.linalg.norm(mesh[:, 3:], axis=1) > .85)
    # EARS7: what touched the old ears goes as before; of the wider round only what does not reach past what closes it, or a wide triangle of her skull went with it and left a hole.
    old = side & (np.hypot((P[:, 2] + .050) / .088, (P[:, 1] - .120) / .122) < .90); ear = side & (off < .90); T = T[~(old[T].any(1) | (ear[T].any(1) & (off[T].max(1) < 1.12)))]; skin = trimesh.Trimesh(P, T, process=False)
    # Rings from the middle of the ear to its edge, close together where it turns over, then out to under her own skin.
    A = 72; turn = np.arange(A) / A * 2 * np.pi; near = np.concatenate([np.linspace(0, .90, 16)[1:], np.linspace(.93, 1.14, 11)]); more = [np.zeros((0, 6))]; add_m = []; add_t = []; at = v; nets = []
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
        # The net of its writing: where it is and how open to the light; which way it faces, and how much of it is rim; and which way with its folds.
        z_, y_ = np.moveaxis(net(), -1, 0); shell_ = RBFInterpolator(P[around][:, [2, 1]] * 10, np.abs(P[around, 0]), neighbors=None, smoothing=1e-4, kernel='thin_plate_spline')
        high = lambda z, y, fold: shell_(np.stack([z, y], -1).reshape(-1, 2) * 10).reshape(z.shape) + form(z, y)[0] + fold * folds(z, y); e = 8e-4
        faces_ = lambda fold: (lambda n: n / np.linalg.norm(n, axis=-1, keepdims=True))(np.stack([w * np.ones(z_.shape), -(high(z_, y_ + e, fold) - high(z_, y_ - e, fold)) / (2 * e), -(high(z_ + e, y_, fold) - high(z_ - e, y_, fold)) / (2 * e)], -1))
        open_, rim_light = shade_(z_, y_); nets.append(np.stack([np.concatenate([np.stack([w * high(z_, y_, 0), y_, z_], -1), open_[..., None]], -1), np.concatenate([faces_(0), rim_light[..., None]], -1), np.concatenate([faces_(1), 0 * open_[..., None]], -1)], 2))
        i = np.arange(A); j = (i + 1) % A; t = [np.stack([0 * i, 1 + i, 1 + j], 1)]
        for r in range(rings - 1): a_, b_ = 1 + r * A, 1 + (r + 1) * A; t += [np.stack([a_ + i, b_ + i, b_ + j], 1), np.stack([a_ + i, b_ + j, a_ + j], 1)]
        t = np.concatenate(t); m = trimesh.Trimesh(p, t, process=False); nn = np.array(m.vertex_normals)
        if (nn[:, 0] * w).mean() < 0: t = t[:, ::-1]; nn = -nn
        # What her muscles do there comes in from all round, and the ear itself hardly takes part.
        near_ = 1 - .85 * ss(1.35, .85, polar(q[:, 0], q[:, 1])[0]) * ss(.035 + ON, -.03 + ON, q[:, 0])
        d = fit(moves[:, around, :3].transpose(1, 0, 2).reshape(len(around), -1).astype(float), 1e-2).reshape(n, s, 3) * near_[:, None, None]
        more.append(np.hstack([p, nn])); add_m.append(np.concatenate([d, 0 * d], 2).transpose(1, 0, 2)); add_t.append(t + at); at += n
    more = np.concatenate(more); mesh = np.concatenate([mesh, more]); moves = np.concatenate([moves] + add_m, 1); last_ = A * (1 + 2 * (len(near) - 1)); T = np.concatenate([T] + [t[last_:] for t in add_t] + [t[:last_] for t in add_t]); shade = np.concatenate([shade, np.tile([1, 1, 0, 0], (len(more), 1))])
    # JAW: behind the corner of her jaw her skin went in and out again on its way to her neck, and her lines with it. Between her ear and
    # the foot of her neck it is one long smooth curve now; from in front, and from the corner of her jaw on, nothing changes.
    ys, zs = np.arange(-.30, .12, .004), np.arange(-.20, .16, .004); gy, gz = np.meshgrid(ys, zs, indexing='ij'); solid = trimesh.Trimesh(mesh[:, :3].astype(float), T, process=False); q_ = mesh[:, :3]; edge_ = []
    for w in (-1, 1):
        o = np.stack([np.full(gy.size, w * .7), gy.ravel(), gz.ravel()], 1); hit, ray, _ = solid.ray.intersects_location(o, np.tile([-w, 0, 0.], (len(o), 1)), multiple_hits=False); x = np.zeros(len(o)); x[ray] = hit[:, 0] * w; x = x.reshape(gy.shape)
        full = x.copy(); near_ = np.flatnonzero((zs > -.135) & (zs < .098))   # the hollow filled: straight across from whatever stands out before it to whatever stands out behind
        for r in range(len(ys)):
            k = [];
            for j in near_:
                while len(k) > 1 and (x[r, k[-1]] - x[r, k[-2]]) * (zs[j] - zs[k[-2]]) <= (x[r, j] - x[r, k[-2]]) * (zs[k[-1]] - zs[k[-2]]): k.pop()
                k.append(j)
            full[r, near_] = np.interp(zs[near_], zs[k], x[r, k])
        full = x + np.minimum(full - x, .016)
        on = ss(.060, .020, gy) * ss(-.215, -.160, gy) * ss(.095, .035, gz + .6 * np.maximum(-.10 - gy, 0)) * ss(-.150, -.105, gz); by = (gaussian_filter(full, (NECK[0] / .004, NECK[1] / .004), mode='nearest') - x) * on
        at_ = lambda a, k: RegularGridInterpolator((ys, zs), a, bounds_error=False, fill_value=0.)(k); k = np.flatnonzero(q_[:, 0] * w > .03); yz = q_[k][:, [1, 2]]; outer = at_(x, yz)
        mesh[k, 0] += w * at_(by, yz) * ss(.020, .006, np.abs(outer - q_[k, 0] * w)); edge_.append(np.abs(by).max())
    print('jaw to neck, moved at most', np.round(edge_, 4))
    q_ = mesh[:, :3]; mesh[:, 0] += np.sign(q_[:, 0]) * SWELL * ss(.085, .020, q_[:, 2]) * ss(-.130, -.050, q_[:, 2]) * ss(.020, .090, q_[:, 1]) * ss(.270, .190, q_[:, 1]) * (np.abs(q_[:, 0]) > .14)
    for w, net_ in zip((-1, 1), nets): net_[..., 0, 0] += w * SWELL * (ss(.085, .020, z_) * ss(-.130, -.050, z_) * ss(.020, .090, y_) * ss(.270, .190, y_))
    # KIN18: her skull was drawn in too soon behind her ears. It is fuller there, no wider than she is above them, so that head is seen behind an ear before she shows it from the side.
    q_ = mesh[:, :3]; full_ = FULL * ss(-.075, -.175, q_[:, 2]) * ss(-.325, -.235, q_[:, 2]) * ss(-.005, .130, q_[:, 1]) * ss(.500, .220, q_[:, 1]) * ss(.02, .10, np.abs(q_[:, 0])); mesh[:, 0] += np.sign(q_[:, 0]) * full_
    # Points nothing is made of any more are left out.
    used = np.zeros(len(mesh), bool); used[T] = True; new = np.cumsum(used) - 1; mesh, moves, shade, T = mesh[used], moves[:, used], shade[used], new[T]
    head = b[:4].copy(); head[:2] = [len(mesh), T.size]
    np.concatenate([head, mesh.ravel(), moves.ravel(), T.ravel()]).astype('<f4').tofile(out + '/skin.bin'); shade.astype('<f4').tofile(out + '/shade.bin'); shutil.copy(src + '/head.bin', out + '/head.bin')
    print('the ears alone are the last', 2 * last_ * 3, 'corners: EAR_SKIN in stage.as')
    print(v, 'points were', len(mesh), 'are; triangles', c // 3, len(T))
    np.concatenate([np.array(nets).ravel(), np.column_stack([FAR, FAR2, np.zeros((TURNS, 2))]).ravel()]).astype('<f4').tofile(out + '/ear.bin')   # side, row, place along, which of the three, four numbers; then how far out its edge is all round
    print('HUB', HUB.round(5).tolist(), 'as in letters.wgsl')
