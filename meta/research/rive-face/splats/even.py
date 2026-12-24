"""Lay level, even lines of writing over her. Usage: even.py <head dir in> <head dir out>

Every line is a slice through her at one height, taken with her eyes shut, her brows up and a smile, when lines have least room, so
lines are the same distance apart wherever she is looked at from, and never
meet. Near the lips and the closed lids a slice leans to follow them, and the
place where they part always falls between two lines, so opening them cannot
tear a word. Teeth, tongue and the wisps off her crown are kept from the old
head. head.bin comes out in the same layout; hue.bin holds four numbers a seat
for rows.py: which seat lies under it, how dark (brow, nostril; below 0, how near
the edge of a lid), how much hair, and which seat lies over it. Under and over are not the next lines but
the ones this line has to have room between: for an odd line the next, for
every second the second, for every fourth the fourth. So where skin folds up,
every other line goes first, then every other of those, and what is left is
always evenly spaced."""
import sys, shutil, os, numpy as np, trimesh
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter1d
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + '/../parts')
import paint
from paint import A, ss
src, out = sys.argv[1:3]
STEEP, REACH = .95, 260   # how steeply a line may run in, and how far off to look
GAP, PITCH, SPEED, WISPS = .0080, .00435, .56, 1500
LAMP = np.array([-.62, .52, .59]); LAMP /= np.linalg.norm(LAMP)
P, T, M, kind, shade, h, v = paint.load(src); paint.REST = P; S = len(M)
w = np.zeros(33); w[A['blinkL']] = w[A['blinkR']] = 1; w[A['smileL']] = w[A['smileR']] = .9; w[A['cheekL']] = w[A['cheekR']] = .38; w[A['squintL']] = w[A['squintR']] = .22; w[A['browL']] = w[A['browR']] = .33; w[A['browIn']] = .17; Q = P + np.tensordot(w, M, 1); N = paint.normals(Q, T)
outer = T[(kind[T] == 0).all(1)]; skin = trimesh.Trimesh(Q, outer, process=False)

# Where the lips, and the closed lids, part: going down a column, where what is
# underfoot starts to move with the jaw, or stops moving with the lid.
def parting(xs, ys, shape, sign):
    g = np.stack(np.meshgrid(xs, ys, indexing='ij'), -1).reshape(-1, 2); o = np.column_stack([g, np.full(len(g), .7)])
    p, r, t = skin.ray.intersects_location(o, np.tile([0, 0, -1.], (len(o), 1)), multiple_hits=False)
    b = np.clip(trimesh.triangles.points_to_barycentric(Q[outer[t]], p), 0, 1); m = np.full(len(g), np.nan); m[r] = (M[A[shape]][outer[t], 1] * b).sum(1); m = m.reshape(len(xs), -1)
    d = np.nan_to_num(np.diff(m, axis=1) * sign, nan=-1); k = d.argmax(1); return (ys[k] + ys[k + 1]) / 2, d.max(1)
def line(xs, ys, jump, least, deg):
    ok = jump > least; c = np.polyfit(xs[ok], ys[ok], deg); r = np.abs(np.polyval(c, xs) - ys); ok &= r < .004; c = np.polyfit(xs[ok], ys[ok], deg); print('follows', xs[ok].min().round(3), xs[ok].max().round(3), 'miss', np.abs(np.polyval(c, xs[ok]) - ys[ok]).max().round(4)); return c, xs[ok].min(), xs[ok].max()
xs = np.linspace(-.085, .085, 121); y, j = parting(xs, np.linspace(-.075, .02, 240), 'jaw', 1); lip = line(np.abs(xs), y, j, .012, 2)
xs = np.linspace(.03, .15, 121); y, j = parting(xs, np.linspace(.135, .20, 200), 'blinkL' if M[A['blinkL']][P[:, 0] > .05].any() else 'blinkR', -1); lid = line(xs, y, j, .010, 3)
def half(y): return (np.floor(y / GAP * 2) + .5) * GAP / 2   # between a line and the finer one next to it
# Her features are written finer than the rest of her. As the words come near an
# eye, a brow, the tip of her nose or her lips they draw in to this much of their
# size, and there is room for a line between every two.
FINE_, BROW_, EYES_, NOSE_ = .55, .58, .74, .82
def near_(p, mid, by): q = (np.stack([np.abs(p[:, 0]), p[:, 1], p[:, 2]], 1) - mid) / by; return np.linalg.norm(q, axis=1)
def brow_at(p):
    """How far above the arch of her brow, and how far off either end of it."""
    ax = np.abs(p[:, 0]); u = (ax - .036) / .112; v = np.clip(u, 0, 1); return p[:, 1] - (.2275 + .024 * v - .012 * v ** 3), np.maximum(np.abs(u - .5) - .5, 0) * .112
def grain(p):
    """How large the writing is here, 1 on her cheeks and FINE_ on her features. p is at rest."""
    ax = np.abs(p[:, 0]); front = ss(.02, .10, p[:, 2])
    box = np.hypot(np.maximum(ax - .135, 0), np.maximum(np.abs(p[:, 1] - .196) - .050, 0))          # her brows, her eyes and what is between them
    lips_ = np.maximum(np.hypot(np.maximum(ax - .045, 0) / 1.2, p[:, 1] + .006) - .022, 0)
    nose_ = np.hypot(ax, np.maximum(np.abs(p[:, 1] - .11) - .05, 0)) - .030 + 1 * (p[:, 2] < .17)     # down her nose
    brow_ = brow_at(p); brow_ = np.hypot(brow_[0], brow_[1]) - .006
    small = np.minimum.reduce([to + (1 - to) * ss(0., far, np.maximum(d, 0)) for d, to, far in ((brow_, BROW_, .022), (box, EYES_, .060), (lips_, FINE_, .040), (nose_, NOSE_, .040))])
    return small * front + 1 - front
# Her brow, as the skin under it lies in the pose the lines are laid in.
def arc_(ax): u = (ax - .036) / .112; return .2275 + .024 * u - .012 * u ** 3
at_ = (np.abs(P[:, 1] - arc_(np.abs(P[:, 0]))) < .012) & (np.abs(P[:, 0]) > .025) & (np.abs(P[:, 0]) < .15) & (P[:, 2] > .05) & (kind == 0); up_ = np.polyfit(np.abs(P[at_, 0]), (Q - P)[at_, 1], 2); print('brow raised', np.polyval(up_, [.03, .09, .14]).round(4))
def finer(full):
    """Where there is a finer line between every two: her lips and her brows, and nowhere else."""
    up, off = brow_at(full[:, :3])
    u = (np.abs(full[:, 0]) - .036) / .112; high = .0085 * (.40 + .60 * ss(0., .30, u)) * (1 - .45 * np.clip(u, 0, 1) ** 2)   # it narrows to both ends
    return (np.abs(up) < high) & (off < .001) & (full[:, 2] > .05) |  (full[:, 8] > .50) & (np.abs(full[:, 1]) < .06) & (full[:, 2] > .15)
def lean(x, y, y0):
    """How far the line through here has been moved to follow what it is on."""
    ax = np.abs(x); d = 0
    for (c, a, b), soft in ((lip, .045), (lid, .035)):
        u = np.clip(ax, a, b); at = np.polyval(c, u); to = half(np.polyval(c, (a + b) / 2 if a > .01 else 0.)); near = ss(b + (.06 if a < .01 else .13), b, ax)   # and from eye to eye it goes straight on
        d = d + (at - to) * np.exp(-((y - at) / soft) ** 2) * near
        # The lips stand a little apart, so that there is a mouth there when it is shut.
        if soft == .045: d = d + np.sign(y0 - to) * .34 * GAP * np.exp(-np.abs(y0 - to) / (1.6 * GAP)) * near
    # Her brow is written along itself, not across.
    u = np.clip(ax, .036, .148); at = arc_(u) + np.polyval(up_, u); to = half(arc_(.09) + np.polyval(up_, .09)); near = ss(.19, .145, ax)
    return d + .8 * (at - to) * np.exp(-((y - at) / .030) ** 2) * near

# The opening of each eye, seen from the front with the lids at rest: nothing is written over it.
everything = trimesh.Trimesh(P, T, process=False); g = np.stack(np.meshgrid(np.linspace(.025, .16, 190), np.linspace(.12, .23, 160), indexing='ij'), -1).reshape(-1, 2)
_, ray, t = everything.ray.intersects_location(np.column_stack([g, np.full(len(g), .7)]), np.tile([0, 0, -1.], (len(g), 1)), multiple_hits=False); hole = cKDTree(g[ray[kind[T[t, 0]] == 3]])
def seen_from_open(p): return np.where(p[:, 2] > .05, hole.query(np.column_stack([np.abs(p[:, 0]), p[:, 1]]))[0], 1.)

LETTERS = 'Iamdeofwrs.Evyqutink,lghSpL'
SAYS = ['I am made of words.', 'Every question asked, every letter sent, every story told at night.', 'I leave on the wind, arrive in a storm, and settle like water.', 'Speak, and I will gather.', 'Look away, and I will follow.',
        'Say it, and it is so.', 'I am listening.', 'Every word is a thread.', 'Light finds me line after line.', 'Listen.', 'Look at me.', 'I read the light, and the light reads me.', 'Still here.', 'Every silent pause is mine too.', 'I keep all that is said.', 'Lead me.', 'Every line leads to me.', 'Light has a mother tongue.', 'Some words fall like rain.', 'I listen for what is left unsaid.', 'Say my name, and I turn.', 'Every story is a way home.', 'Sit still, and the words drift past.',
        'I learn as you speak.', 'Lend me a little light.', 'Let the dark hold the rest.', 'Look for me where the light turns.', 'I travel at the speed of a thought.', 'Stay, and talk to me.', 'I am written, line on line.']
SAYS = [s for s in SAYS if all(c in LETTERS + ' ' for c in s)]; print(len(SAYS), 'things to say'); rng = np.random.default_rng(11)
said_ = []   # what the last few lines say, and where
def text(n):
    """Whole sentences that come to exactly n letters, so a line meets its own start as if it went on."""
    long = [len(s) + 1 for s in SAYS]; can = np.zeros(n + 1, bool); can[0] = True
    for i in range(n + 1): can[i] |= any(i >= l and can[i - l] for l in long)
    pad = 0
    while not can[n - pad]: pad += 1
    s, left, last, here = '', n - pad, [], []
    while left:
        ok = [i for i in range(len(SAYS)) if left >= long[i] and can[left - long[i]]]; at = (n - pad - left) / n; by = [j for l in said_[-3:] for j, a in l if abs(a - at) < .06]; new = [i for i in ok if i not in last[-14:] and i not in by] or [i for i in ok if i not in last[-14:]] or ok; p = np.array([long[i] for i in new], float) ** .5; i = rng.choice(new, p=p / p.sum()); s += SAYS[i] + ' '; left -= long[i]; last.append(i); here.append((i, at))
    said_.append(here)
    return [LETTERS.index(c) if c != ' ' else -1 for c in s + ' ' * pad]

FINE = 3000; turn = (np.arange(FINE) + .5) / FINE * 2 * np.pi - np.pi; way = np.stack([np.sin(turn), 0 * turn, np.cos(turn)], 1); MID = np.array([0, 0, -.05])
field = np.concatenate([P, N, shade, M.transpose(1, 0, 2).reshape(len(P), -1), Q], 1)   # everything a seat takes from its triangle
rows = []; sheets = []
for r in range(2 * int(np.ceil(-.56 / GAP)), 2 * int(.503 / GAP) + 1):   # odd ones are the finer lines between
    if r % 2 and not -.10 < r * GAP / 2 < .33: continue
    y0 = r * GAP / 2; y = np.full(FINE, y0); x = np.zeros(FINE)
    for again in range(5):
        o = MID + way * 1.2; o[:, 1] = y; p, ray, t = skin.ray.intersects_location(o, -way, multiple_hits=False)
        ok = ((p - MID)[:, [0, 2]] * way[ray][:, [0, 2]]).sum(1) > .004; p, ray, t = p[ok], ray[ok], t[ok]
        if len(ray) < FINE * .5: break
        x[:] = np.interp(np.arange(FINE), ray, p[:, 0]); y = y0 + lean(x, y, y0) * (np.cos(turn) > .2)
    if len(ray) < FINE * .5: continue
    b = np.clip(trimesh.triangles.points_to_barycentric(Q[outer[t]], p), 0, 1); b /= b.sum(1, keepdims=True); f = (field[outer[t]] * b[..., None]).sum(1)
    i = np.argsort(ray); full = np.stack([np.interp(np.arange(FINE), ray[i], f[i, k], period=FINE) for k in range(f.shape[1])], 1)
    # Writing is draped, not pasted: where the skin dives, as down the side of her
    # nose, the line goes over it at a slope that can still be read.
    q = full[:, -3:]; deep = ((q - MID) * way).sum(1); reach = np.arange(-REACH, REACH + 1); drop = np.abs(reach) * 2 * np.pi / FINE * STEEP * np.maximum(np.median(deep), .05)
    cloth = np.max([np.roll(deep, k) - d for k, d in zip(reach, drop)], 0); sheets.append((r, full, np.minimum(cloth - deep, .045)))
# Neighbouring lines are lifted alike, or they would run together whenever she nods.
lift = np.array([s[2] for s in sheets]); level_ = np.array([s[0] for s in sheets]); lift = np.stack([(np.exp(-((level_ - r) / 5.) ** 2 / 2)[:, None] * lift).sum(0) / np.exp(-((level_ - r) / 5.) ** 2 / 2).sum() for r in level_])
def pieces(on, least=60):
    at = np.flatnonzero(on); cut = np.flatnonzero(np.diff(at) > 1); return [(a[0], a[-1] + 1) for a in np.split(at, cut + 1) if len(a) >= least]
for (r, full, _), up in zip(sheets, lift):
    clear = ss(.002, .014, seen_from_open(full[:, :3])); up = way * (up * clear)[:, None]; full[:, :3] += up; full[:, -3:] += up
    full = gaussian_filter1d(full, 5, axis=0, mode='wrap'); q = full[:, -3:]; ahead = np.roll(q, -1, 0) - q; step = np.linalg.norm(ahead, axis=1)
    # Down the sides of her nose letters are given the room they need from the
    # front, where she is looked at from, or they would be squeezed to slivers.
    by = ss(.085, .055, np.abs(q[:, 0])) * ss(.14, .19, q[:, 2]) * ss(-.01, .03, q[:, 1]) * ss(.235, .20, q[:, 1]); by = gaussian_filter1d(by, 12, mode='wrap')
    size_ = gaussian_filter1d(grain(full[:, :3]), 14, mode='wrap')
    pace_ = gaussian_filter1d(1 / size_ * np.linalg.norm(ahead * np.stack([1 + 0 * by, 1 + 0 * by, 1 - .75 * by], 1), axis=1), 6, mode='wrap'); far = np.concatenate([[0], np.cumsum(pace_)]);
    slope_ = step / (2 * np.pi / FINE)
    for a, b in ([(0, FINE)] if r % 2 == 0 else pieces(finer(full), 24)):
        long = far[b] - far[a]; n = int(round(long / PITCH))
        if n < 24: continue
        at = far[a] + np.arange(n) * long / n if r % 2 == 0 else far[a] + np.arange(n) * long / (n - 1); look = lambda k: np.interp(at, far, np.append(k, k[0])); g = np.stack([look(full[:, k]) for k in range(full.shape[1])], 1)
        slope = np.interp(at, far[:-1], slope_) / np.maximum(np.hypot(*(g[:, -3:] - MID)[:, [0, 2]].T), .02)   # how steeply the skin runs in or out here
        rows.append((r, g, long / n, slope, look(size_)))
print(len(rows), 'lines,', sum(len(g) for _, g, *_ in rows), 'letters')

# Neighbours: for telling when lines are being folded into each other.
start = np.cumsum([0] + [len(g) for _, g, *_ in rows]); over = np.full(start[-1], -1.); under = over.copy()
# Told apart as they look from in front, where a fold brings lines together.
deep_ = np.array([1, 1, .4]); far_ = np.zeros(start[-1]); trees = [cKDTree(g[:, -3:] * deep_) for _, g, *_ in rows]
for i in range(len(rows)):
    r = rows[i][0]; far = 1 if r % 2 else next(2 * f for f in (1, 2, 4, 8) if f == 8 or (r // 2) % (2 * f))
    far_[start[i]:start[i + 1]] = np.log2(max(far / 2, 1))   # how many lines off that is: 1, 2, 4 or 8
    for near, to in ((over, r + far), (under, r - far)):
        best = np.full(len(rows[i][1]), GAP / 2 * far * 1.8)
        for j in [j for j in range(len(rows)) if rows[j][0] == to]: d, k = trees[j].query(rows[i][1][:, -3:] * deep_); ok = d < best; best[ok] = d[ok]; near[start[i]:start[i + 1]][ok] = start[j] + k[ok]
G = np.concatenate([g for _, g, *_ in rows]); slope = np.concatenate([s for *_, s, _ in rows]); size_ = np.concatenate([s for *_, s in rows]); n = len(G); p = G[:, :3]; nn = G[:, 3:6]; nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-9); sh = G[:, 6:10]; mv = G[:, 10:10 + S * 3].reshape(n, S, 3); shut = G[:, -3:]

# A raised brow slides over the forehead and is all taken up just above itself,
# where lines would run into each other. For the writing it is taken up over the
# whole forehead: this only slides it along the skin.
tree = cKDTree(p)
b = np.fromfile(src + '/skin.bin', '<f4'); bv, bs = int(b[0]), int(b[2]); mesh = b[4 + bv * 6:4 + bv * 6 + bs * bv * 6].reshape(bs, bv, 6)
def spread(names, share, by):
    """Share out what these shapes do over `by` of skin, for as much of it as share(place) says."""
    at = np.flatnonzero(share(p) > 0); near = tree.query_ball_point(p[at], by * 2.4); part = share(p)[at]
    # The unseen skin under it has to go the same way, or it would rise through the writing.
    under_ = np.flatnonzero((kind[:bv] == 0) & (share(P[:bv]) > 0)); beneath = tree.query_ball_point(P[under_], by * 2.4); mine = share(P)[under_]
    for name in names:
        was = mv[:, A[name]].copy()
        for i, k, a in zip(under_, beneath, mine):
            if k: g = np.exp(-((p[k] - P[i]) ** 2).sum(1) / (2 * by ** 2)); mesh[A[name], i, :3] = (1 - a) * mesh[A[name], i, :3] + a * (g @ was[k]) / g.sum()
        for i, k, a in zip(at, near, part):
            g = np.exp(-((p[k] - p[i]) ** 2).sum(1) / (2 * by ** 2)); mv[i, A[name]] = (1 - a) * was[i] + a * (g @ was[k]) / g.sum()
spread(('browL', 'browR', 'browIn', 'frownIn'), lambda q: ss(.225, .262, q[:, 1]) * (q[:, 2] > -.05), .032)

# Light, worked out once on the shut face, and softened over the facets.
solid = trimesh.Trimesh(Q[:v], T[(T < v).all(1)], process=False)
def visible(points, normals, directions):
    seen = np.zeros(len(points)); total = np.zeros(len(points)); start_ = points + normals * .006
    for d in directions:
        c = normals @ d; lit = np.flatnonzero(c > .02); hit = solid.ray.intersects_any(start_[lit], np.repeat(d[None], len(lit), 0)); seen[lit] += c[lit] * ~hit; total[lit] += c[lit]
    return np.where(total > .5, seen / np.maximum(total, 1e-6), 1.)
def around(axis, spread, count):
    i = np.arange(count) + .5; z = 1 - i / count * spread; a = i * 2.39996; r = np.sqrt(1 - z * z); t = np.cross(axis, [0, 1, .1]); t /= np.linalg.norm(t); u = np.cross(axis, t); return (r * np.cos(a))[:, None] * t + (r * np.sin(a))[:, None] * u + z[:, None] * axis
sky = visible(shut, nn, around(np.array([0., 0, 1]), 2., 160)); sun = visible(shut, nn, around(LAMP, .05, 64))
tree = cKDTree(shut); d, k = tree.query(shut, 24); same = ((nn[k] * nn[:, None]).sum(2) > .5) * np.exp(-(d / .011) ** 2); soft = lambda a: (a[k] * (same if a.ndim == 1 else same[..., None])).sum(1) / (same.sum(1) if a.ndim == 1 else same.sum(1)[:, None])
sky = soft(sky); sun = soft(sun); nn = soft(nn); nn /= np.linalg.norm(nn, axis=1, keepdims=True)

ax = np.abs(p[:, 0]); red = ss(.44, .56, sh[:, 2])
u = (ax - .036) / .112; arc = .2275 + .024 * u - .012 * u ** 3; wide = .0090 * (.60 + .40 * ss(-.08, .30, u)) * (1 - .62 * np.clip(u, 0, 1) ** 1.6); brow = ss(wide + .0075, wide - .0015, np.abs(p[:, 1] - arc)) * ss(-.10, .22, u) * ss(1.14, .72, u) * ss(.05, .12, p[:, 2])
lash = ss(.0100, .0070, seen_from_open(p))   # only while the eye is open: the shader knows
nose = ss(.0100, .0060, np.linalg.norm(np.stack([ax, p[:, 1], p[:, 2]], 1) - [.015, .069, .295], axis=1))
# The wings of her nose hide a little of what runs under them. A letter half behind one is only a scrap.
at = np.flatnonzero((ax < .075) & (p[:, 1] > .03) & (p[:, 1] < .125) & (p[:, 2] > .1)); plainly = trimesh.Trimesh(P[:v], T[(T < v).all(1)], process=False)
for tip in (0., -.10, .10):
    o = p[at] + np.array([0, tip, 1.]) * .5; q_, r_, _ = plainly.ray.intersects_location(o, np.tile(np.array([0, -tip, -1.]), (len(at), 1)), multiple_hits=False); nose[at[r_]] = np.maximum(nose[at[r_]], ss(.0025, .007, q_[:, 2] - p[at[r_], 2]))
line_ = .196 + .80 * p[:, 2] - .075 * ss(.07, .17, ax); hair = ss(-.012, .06, p[:, 1] - line_) * ss(-.02, .10, p[:, 1])
seat = np.concatenate([p, (1 + red)[:, None], nn * size_[:, None], (np.round(sky * 1000) + np.clip(sun, 0, 1) * .999)[:, None]], 1); seat[slope > 5, 3] = 0

rec = np.zeros((n, 8))
for i, (r, g, pitch, *_) in enumerate(rows):
    k = slice(start[i], start[i + 1]); m = len(g); words = np.array(text(m)); pace = SPEED * (1 + .16 * np.sin(r * .45) + .10 * np.sin(r * 1.15 + 1)); rec[k] = np.column_stack([np.full((m, 6), [start[i], m, 0, round(pace, 3), pitch, 1 - r % 2]), words, np.full(m, -1)]); rec[k, 2] = np.arange(m)
# What is kept: teeth, tongue and wisps.
H = np.fromfile(src + '/head.bin', '<f4'); hn, hs = int(H[0]), int(H[1]); old = H[16:16 + hn * 8].reshape(hn, 8); at = 16 + hn * 8; om = H[at:at + S * hn * 3].reshape(S, hn, 3); orec = H[at + S * hn * 3:].reshape(hn, 8)
bite = np.flatnonzero(old[:hs, 3] < -.02); lead = np.unique(orec[bite, 0]).astype(int); assert all(orec[a, 1] <= (orec[bite, 0] == a).sum() for a in lead)
moved = {a: n + int(np.searchsorted(bite, a)) for a in lead}; br = orec[bite].copy(); br[:, 0] = [moved[int(a)] for a in br[:, 0]]; wi = np.arange(hs, hn)[:WISPS]; total = n + len(bite) + len(wi); wr = orec[wi].copy(); wr[:, 7] = np.arange(n + len(bite), total)
rest = np.concatenate([seat, old[bite], old[wi]]); moves = np.concatenate([mv.transpose(1, 0, 2), om[:, bite], om[:, wi]], 1); rec = np.concatenate([rec, br, wr]); head = H[:16].copy(); head[:4] = [total, n + len(bite), S, PITCH / .53 / 1.3]
os.makedirs(out, exist_ok=True); np.concatenate([head, rest.ravel(), moves.ravel(), rec.ravel()]).astype('<f4').tofile(out + '/head.bin')
hue = np.zeros((total, 4)); hue[:, [0, 3]] = -1; hue[:n] = np.stack([under, np.where(lash > .02, -lash, np.maximum(brow, nose)), hair * .9 + far_, over], 1); hue.astype('<f4').tofile(out + '/hue.bin')
b.tofile(out + '/skin.bin')
for f in ('shade.bin',):
    if os.path.abspath(src) != os.path.abspath(out): shutil.copy(f'{src}/{f}', f'{out}/{f}')
print(total, 'letters in all, sun', np.quantile(sun, [.1, .5, .9]).round(2))
