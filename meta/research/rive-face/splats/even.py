"""Lay level, even lines of writing over her. Usage: even.py <head dir in> <head dir out>

Every line is a slice through her at one height, taken with her eyes open, her brows up and a smile begun, so
lines are the same distance apart wherever she is looked at from, and never
meet. Near the lips a slice leans to follow them, and the place where they part
always falls between two lines, so opening them cannot tear a word. Lines run on
across her eyes, bowed a little round them: the shader stops each at the lids,
which have writing of their own (eyes.py). Teeth, tongue and the wisps off her crown are kept from the old
head. head.bin comes out in the same layout; hue.bin holds four numbers a seat
for rows.py: which seat lies under it, how dark (brow, nostril; below 0, how near
the edge of a lid; from 2 up, which way her nose faces there, 10 bits each way), how much hair, and which seat lies over it. Under and over are not the next lines but
the ones this line has to have room between: for an odd line the next, for
every second the second, for every fourth the fourth. So where skin folds up,
every other line goes first, then every other of those, and what is left is
always evenly spaced."""
import sys, shutil, os, numpy as np, trimesh
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter1d
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + '/../parts')
import paint, ears, shape, nose as nose_
from paint import A, ss
src, out = sys.argv[1:3]
STEEP, SLOW, REACH = .95, .45, 260   # how steeply a line may run in, and how far off to look
GAP, PITCH, SPEED, WISPS = .0080, .00435, .56, 1500
EAR_WIDE = .28   # EARS5: how much further apart letters stand down the sides of her
LAMP = np.array([-.62, .52, .59]); LAMP /= np.linalg.norm(LAMP)
P, T, M, kind, shade, h, v = paint.load(src); P = np.where((kind == 0)[:, None], nose_.turned(nose_.shaped(P)), P)   # NOSE: sculpted first of all
paint.REST = P; S = len(M)
more_ = paint.rounder(P, M, kind)   # LIPS: round ones, however she moves them
for name, by in more_.items(): M[A[name]] += by
w = np.zeros(33); w[A['blinkL']] = w[A['blinkR']] = 1; w[A['smileL']] = w[A['smileR']] = .58; w[A['cheekL']] = w[A['cheekR']] = .44; w[A['squintL']] = w[A['squintR']] = .24; w[A['browL']] = w[A['browR']] = .12; w[A['browIn']] = .10; w[A['frownIn']] = .2; N = paint.normals(P + np.tensordot(w, M, 1), T)
# LIDS: lit as they are shut, but laid as they are open, over the balls of her eyes.
lit_as = w.copy(); w[A['blinkL']] = w[A['blinkR']] = .08; w[A['arcL']] = w[A['arcR']] = .29; Q = P + np.tensordot(w, M, 1); shut_ = P + np.tensordot(lit_as, M, 1)
outer = T[np.isin(kind[T], (0, 3)).all(1)]; skin = trimesh.Trimesh(Q, outer, process=False)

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
# LIPS: they part half way between two lines, and there are no finer lines between: her lips and the rest of her are one even set of lines, drawn in a little about her mouth.
# Her features are written finer than the rest of her. As the words come near an
# eye, the tip of her nose or her lips they draw in to this much of their
# size, and there is room for a line between every two.
FINE_, EYES_, NOSE_ = .74, .76, .82
ARCH = paint.ARCH
def near_(p, mid, by): q = (np.stack([np.abs(p[:, 0]), p[:, 1], p[:, 2]], 1) - mid) / by; return np.linalg.norm(q, axis=1)
def brow_at(p):
    """How far above the arch of her brow, and how far off either end of it."""
    ax = np.abs(p[:, 0]); u = (ax - .036) / .112; v = np.clip(u, 0, 1); return p[:, 1] - (ARCH[0] + ARCH[1] * v - ARCH[2] * v ** 3), np.maximum(np.abs(u - .5) - .5, 0) * .112
def grain(p):
    """How large the writing is here, 1 on her cheeks and FINE_ on her features. p is at rest."""
    ax = np.abs(p[:, 0]); front = ss(.02, .10, p[:, 2])
    box = np.hypot(np.maximum(ax - .135, 0), np.maximum(np.abs(p[:, 1] - .196) - .050, 0))          # her brows, her eyes and what is between them
    lips_ = np.maximum(np.hypot(np.maximum(ax - .045, 0) / 1.2, p[:, 1] + .006) - .022, 0)
    nose_ = np.hypot(ax, np.maximum(np.abs(p[:, 1] - .11) - .05, 0)) - .030 + 1 * (p[:, 2] < .17)     # down her nose
    small = np.minimum.reduce([to + (1 - to) * ss(0., far, np.maximum(d, 0)) for d, to, far in ((box, EYES_, .060), (lips_, FINE_, .040), (nose_, NOSE_, .040))])
    return small * front + 1 - front
# Her brow, as the skin under it lies in the pose the lines are laid in.
def arc_(ax): u = (ax - .036) / .112; return ARCH[0] + ARCH[1] * u - ARCH[2] * u ** 3
at_ = (np.abs(P[:, 1] - arc_(np.abs(P[:, 0]))) < .012) & (np.abs(P[:, 0]) > .025) & (np.abs(P[:, 0]) < .15) & (P[:, 2] > .05) & (kind == 0); up_ = np.polyfit(np.abs(P[at_, 0]), (Q - P)[at_, 1], 2); print('brow raised', np.polyval(up_, [.03, .09, .14]).round(4))
# THROAT: under her chin her skin is so nearly level that slices of it lie far apart once she lifts it to us. stage.as shares the
# lines from her mouth to low on her neck out evenly as she is seen (`throat`), and slides them along this: a net of
# half lines from THROAT[0] down to THROAT[1], at so many places to either side of the front. Each knot is a triangle, a place in it, how far off
# it the writing lies, and which way it faces there.
THROAT, THROAT_COLS, THROAT_SPAN = (-10, -74), 61, 2.1
# LIPS: her lips have finer writing of their own (eyes.py), up to the contour. The lines about them make way: they run
# along it for as long as they can, and what would lie inside is not drawn.
bow_ = np.linspace(0, paint.CORNER, 60); round_lips = []
for c in paint.CONTOUR:
    q_, r_, t_ = trimesh.Trimesh(P, outer, process=False).ray.intersects_location(np.column_stack([bow_, c(bow_), np.full(60, .7)]), np.tile([0, 0, -1.], (60, 1)), multiple_hits=False)
    q_ = (Q[outer[t_]] * trimesh.triangles.points_to_barycentric(P[outer[t_]], q_)[..., None]).sum(1); round_lips.append(q_[np.argsort(q_[:, 0])])
round_lips[0][:, 1] = np.where(np.arange(60) < round_lips[0][:, 1].argmax(), round_lips[0][:, 1].max() * .7 + round_lips[0][:, 1] * .3, round_lips[0][:, 1])   # not down into the dip of the bow
first_ = [np.ceil(way * c[0, 1] / GAP + .60) - way * c[0, 1] / GAP for c, way in zip(round_lips, (1, -1))]; print('nearest line to her lips', first_)   # how far off it would lie, in lines
def make_way(ax, y):
    out = 0 * y
    # The nearest whole line above and below lies just clear of them, wherever the lines happen to fall.
    for c, way, least, far, from_ in ((round_lips[0], 1, .82, 4.4, first_[0]), (round_lips[1], -1, .90, 6., first_[1])):
        w = ss(c[-1, 0] * (1 if way > 0 else 1.25), c[-1, 0] * (.55 if way > 0 else .72), ax) * (.7 + .3 * ss(.012, .040, ax) if way > 0 else 1);   # less under her nose, where there is little room
        d = (y - np.interp(ax, c[:, 0], c[:, 1])) * way / GAP
        to = np.where(d < from_, least + (d - from_) * 1.4, least + (d - from_) * (far - least) / (far - from_)); out += np.where((d < far) & (d > -.2), (to - d) * w * way * GAP, 0)
    return out
def lean(x, y, y0):
    """How far the line through here has been moved to follow what it is on."""
    ax = np.abs(x); d = 0
    for (c, a, b), soft in ((lip, .045),):
        u = np.clip(ax, a, b); at = np.polyval(c, u); to = (np.round(np.polyval(c, 0.) / GAP - .5) + .5) * GAP; near = ss(b + (.06 if a < .01 else .13), b, ax)   # and from eye to eye it goes straight on
        d = d + (at - to) * np.exp(-((y - at) / soft) ** 2) * near
        # The lips stand a little apart, so that there is a mouth there when it is shut.
        if soft == .045: d = d + np.sign(y0 - to) * .12 * GAP * np.exp(-np.abs(y0 - to) / (1.6 * GAP)) * near
    # LIDS: over her eyes they bow up, under them down, and through the corners they go level.
    bow = np.minimum(np.abs(ax - .094) / .060, 1.) ** 2.4 * ss(0., .040, ax) * ss(.200, .148, ax) * np.where(ax < .094, .35, 1.)
    d = d - np.where(ax < .094, .0085, .0050) * bow * ss(.150, .212, y0) * ss(.285, .222, y0) + .0035 * bow * ss(.168, .148, y0) * ss(.085, .125, y0)
    # NOSE: under the tip they bow down, round it, and are taken up again over the lines to either side.
    d = d - .0028 * np.exp(-(x / .021) ** 2) * np.exp(-((y0 - .076) / np.where(y0 < .076, .026, .034)) ** 2)
    # BROWS: her brow is written along itself, not across, and takes the place of one line (eyes.py finds it): that runs up
    # to it from between them and goes on beyond it, and the next above and below are whole.
    u = np.clip(ax, .036, .148); at = arc_(u) + np.polyval(up_, u); to = np.round((arc_(.09) + np.polyval(up_, .09)) / GAP) * GAP; near = ss(.235, .150, ax)
    return d + (at - to) * np.exp(-((y - at) / np.where(y < at, .036 + .026 * ss(.095, .140, ax), .036 + .020 * ss(.110, .150, ax))) ** 2) * near   # beside her eyes it is taken up over more lines, or they bunch on the cheek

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
field = np.concatenate([P, N, shade, M.transpose(1, 0, 2).reshape(len(P), -1), (kind == 3)[:, None], Q], 1)   # everything a seat takes from its triangle
rows = []; sheets = []; hangs_ = {}; passed = []
for r in range(2 * int(np.ceil(-.56 / GAP)), 2 * int(.503 / GAP) + 1):   # odd ones are the finer lines between
    if r % 2 and not THROAT[1] < r < THROAT[0]: continue   # LIPS: only whole lines, but on her throat, where the ones between are only measured
    y0 = r * GAP / 2; y = np.full(FINE, y0); x = np.zeros(FINE)
    for again in range(5):
        o = MID + way * 1.2; o[:, 1] = y; p, ray, t = skin.ray.intersects_location(o, -way, multiple_hits=False)
        ok = ((p - MID)[:, [0, 2]] * way[ray][:, [0, 2]]).sum(1) > .004; p, ray, t = p[ok], ray[ok], t[ok]
        if len(ray) < FINE * .5: break
        x[:] = np.interp(np.arange(FINE), ray, p[:, 0]); y = y0 + lean(x, y, y0) * (np.cos(turn) > .2); y += make_way(np.abs(x), y) * (np.cos(turn) > .2)
    if len(ray) < FINE * .5: continue
    b = np.clip(trimesh.triangles.points_to_barycentric(Q[outer[t]], p), 0, 1); b /= b.sum(1, keepdims=True); f = (field[outer[t]] * b[..., None]).sum(1)
    i = np.argsort(ray); full = np.stack([np.interp(np.arange(FINE), ray[i], f[i, k], period=FINE) for k in range(f.shape[1])], 1)
    if THROAT[1] <= r <= THROAT[0]: k = i[np.clip(np.searchsorted(ray[i], np.interp(np.linspace(-1, 1, THROAT_COLS) * THROAT_SPAN, turn, np.arange(FINE))), 0, len(i) - 1)]; hangs_[r] = ray[k], outer[t[k]], b[k]
    # Writing is draped, not pasted: where the skin dives, as down the side of her
    # nose, the line goes over it at a slope that can still be read.
    q = full[:, -3:]; deep = ((q - MID) * way).sum(1); reach = np.arange(-REACH, REACH + 1); drop = np.abs(reach) * 2 * np.pi / FINE * STEEP * np.maximum(np.median(deep), .05)
    # TEMPLES: going back from her brow it may fall only half as fast, or from in front the line would seem to stand still there.
    back_ = lambda s: np.max([np.roll(deep, k) - d * (SLOW if k * s > 0 else 1) for k, d in zip(reach, drop)], 0); by = ss(.60, .40, np.abs(turn) / np.pi) * ss(.05, .20, np.abs(turn) / np.pi) * ss(.10, .14, y0) * ss(.34, .28, y0)
    cloth = by * np.where(turn > 0, back_(1), back_(-1)) + (1 - by) * np.max([np.roll(deep, k) - d for k, d in zip(reach, drop)], 0); sheets.append((r, full, np.minimum(cloth - deep, .045)))
# FINAL5: over the top of her head there are no more level slices to take, and with her chin down she was cut off flat there. The last
# line is drawn in towards a place at its back, a line's distance at a time, so that writing goes on across her crown until it is out of sight behind.
BACK, TOP = np.array([0, -.172]), []; last_, ring_ = sheets[-1][0], sheets[-1][1][:, [-3, -1]]; front_ = ring_[:, 1].max()
for k in range(1, 14):
    share = 1 - k * GAP / (front_ - BACK[1]); o = np.column_stack([BACK[0] + (ring_[:, 0] - BACK[0]) * share, np.full(FINE, 1.2), BACK[1] + (ring_[:, 1] - BACK[1]) * share])
    p, ray, t = skin.ray.intersects_location(o, np.tile([0, -1., 0], (FINE, 1)), multiple_hits=False); assert len(ray) == FINE
    b = np.clip(trimesh.triangles.points_to_barycentric(Q[outer[t]], p), 0, 1); b /= b.sum(1, keepdims=True); f = (field[outer[t]] * b[..., None]).sum(1)
    TOP.append(last_ + 2 * k); sheets.append((TOP[-1], f[np.argsort(ray)], np.zeros(FINE)))
# Neighbouring lines are lifted alike, or they would run together whenever she nods.
lift = np.array([s[2] for s in sheets]); level_ = np.array([s[0] for s in sheets]); lift = np.stack([(np.exp(-((level_ - r) / 5.) ** 2 / 2)[:, None] * lift).sum(0) / np.exp(-((level_ - r) / 5.) ** 2 / 2).sum() for r in level_])
# FINAL5: where that cloth comes down to her skin again, behind her temple, there was a crease, and with her head part turned every line had a step in it.
soft_by = (ss(.62, .50, np.abs(turn) / np.pi) * ss(.27, .34, np.abs(turn) / np.pi))[None] * (ss(.09, .13, level_ * GAP / 2) * ss(.36, .30, level_ * GAP / 2))[:, None]
lift = lift + (gaussian_filter1d(lift, 60, axis=1, mode='wrap') - lift) * soft_by
# NOSE: over the tip, the wings and the nostrils the lines lie on a veil that falls no
# steeper from one line to the next than VEIL, so each runs whole and level from cheek to
# cheek, and what is dark there is only darkness, never a hole in the writing.
VEIL, SIDE = 1.05, 1.9
deep_ = np.array([((s[1][:, -3:] - MID) * way).sum(1) for s in sheets]); at_nose = np.array([ss(.075, .050, np.abs(s[1][:, 0])) * ss(.016, .036, s[1][:, 1]) * ss(.150, .125, s[1][:, 1]) * (s[1][:, 2] > .1) for s in sheets])
reach_ = np.arange(-60, 61); cloth_ = np.array([np.max([np.roll(d, k) - abs(k) * 2 * np.pi / FINE * SIDE * np.median(d) for k in reach_], 0) if a.max() > 0 else d for d, a in zip(deep_, at_nose)]); near_nose = np.flatnonzero(at_nose.max(1) > 0); veil = cloth_.copy()
for i in near_nose: veil[i] = np.max([cloth_[j] - abs(level_[j] - level_[i]) * GAP / 2 * VEIL for j in range(max(i - 16, 0), min(i + 17, len(sheets)))], 0)
veil = gaussian_filter1d(gaussian_filter1d(veil, 1.6, axis=0), 6, axis=1, mode='wrap'); lift = lift * (1 - at_nose) + np.maximum(veil - deep_, -.0015) * at_nose
# LIDS: four of these lines run on across an upper lid when it is shut, and ride with it (eyes.py, stage.as).
# They are found by where they cross the middle of her eye, from the first that never moves downwards.
EYE_ = .0904; at_eye = np.array([np.interp(-EYE_, s[1][FINE // 4:FINE // 2, 0], s[1][FINE // 4:FINE // 2, 1]) for s in sheets]); ZED = level_[np.abs(at_eye - .2109).argmin()]
LANES = {ZED - 2: .97, ZED - 4: .92, ZED - 6: .85, ZED - 8: .77}; print('lid lines', ZED, at_eye[[list(level_).index(ZED - 2 * k) for k in range(5)]].round(4))
def fold(a): return np.gradient(a, axis=0) / (GAP / 2), np.gradient(a, axis=1) / (2 * np.pi / FINE)
down_, round_ = fold(veil); side_ = np.stack([np.cos(turn), 0 * turn, -np.sin(turn)], 1)   # which way the veil faces
faces = way - side_ * (round_ / np.maximum(veil, .02))[..., None] - down_[..., None] * np.array([0, 1., 0]); faces /= np.linalg.norm(faces, axis=2, keepdims=True)
def pieces(on, least=60):
    at = np.flatnonzero(on); cut = np.flatnonzero(np.diff(at) > 1); return [(a[0], a[-1] + 1) for a in np.split(at, cut + 1) if len(a) >= least]
for (r, full, _), up, face_, over_nose in zip(sheets, lift, faces, at_nose):
    if r in TOP: up = up * 0
    q = np.abs(full[:, :3]); off = (over_nose * np.exp(-((q[:, 0] - .018) / .013) ** 2 - ((q[:, 1] - .0745) / .009) ** 2) ** .5)[:, None]; full[:, 3:6] = full[:, 3:6] * (1 - off) + face_ * off   # not the inside of a nostril
    clear = ss(.002, .014, seen_from_open(full[:, :3])); up = way * (up * clear)[:, None]; full[:, :3] += up; full[:, -3:] += up
    full = gaussian_filter1d(full, 5, axis=0, mode='wrap'); q = full[:, -3:]; ahead = np.roll(q, -1, 0) - q; step = np.linalg.norm(ahead, axis=1)
    lane_ = 1 - (1 - LANES.get(r, 1.)) * ss(.052, .040, np.abs(np.abs(full[:, 0]) - .096)) * (full[:, 2] > .05)   # LIDS: a little finer line by line towards the lashes
    size_ = gaussian_filter1d(grain(full[:, :3]) * lane_, 14, mode='wrap')
    # PACE: letters are shared out as they are seen from in front, and how much narrower they get where her skin turns
    # away changes over many letters: at her temples and beside her nose it went to half and back within a word.
    flat = np.linalg.norm(ahead[:, :2], axis=1) / np.maximum(step, 1e-9); goal = np.exp(gaussian_filter1d(np.log(np.maximum(flat, .2)), 130, mode='wrap')); on = ss(.0, .06, q[:, 2]) * ss(-.40, -.30, q[:, 1])
    near2 = ss(.11, .08, np.abs(q[:, 0])) * ss(.03, .06, q[:, 1]) * ss(.20, .17, q[:, 1])   # NOSE: beside it only half as much, or from the side a word runs from wide to narrow
    near3 = ss(.165, .200, np.abs(q[:, 0])) * ss(.035, .075, q[:, 1]) * ss(.245, .205, q[:, 1])   # EARS: nor are words drawn together where her cheek turns away before an ear
    near4 = ss(.07, .11, np.abs(q[:, 0])) * ss(.05, .0, q[:, 1])   # JAW: nor where her jaw goes over into her neck: seen from the side a word ran from wide to narrow and back there
    near5 = ss(-.040, -.060, q[:, 1]) * ss(.105, .070, np.abs(q[:, 0])) * (q[:, 2] > .05)   # SHAPE: a rounder chin turns away sooner, and words on the front of it would be drawn together for that
    # EARS5: the sides of her, before her ears and down to her jaw, are never faced: letters stand further apart there, and look like the others when she turns.
    wide_ = 1 + EAR_WIDE * gaussian_filter1d(ss(.075, .010, full[:, 2]) * ss(-.13, -.11, full[:, 2]) * ss(-.13, -.07, full[:, 1]) * ss(.30, .24, full[:, 1]), 30, mode='wrap')
    pace_ = gaussian_filter1d(1 / size_ / wide_ * step * (1 + (np.clip(np.maximum(flat, .2) / goal, .94 - .14 * near2 - .49 * ss(.06, .10, np.abs(q[:, 0])) * (1 - near2) * (1 - .55 * near4), 1.40 - .24 * near2 - .16 * near5 - .40 * np.maximum(near3, near4)) - 1) * on), 26, mode='wrap'); far = np.concatenate([[0], np.cumsum(pace_)])
    slope_ = step / (2 * np.pi / FINE)
    if r in hangs_:
        ray_, tri_, bar_ = hangs_[r]; on_skin = (P[tri_] * bar_[..., None]).sum(1); net_n = full[ray_, 3:6]; hangs_[r] = np.column_stack([tri_, bar_[:, 1:], full[ray_, :3] - on_skin, net_n / np.linalg.norm(net_n, axis=1, keepdims=True)])
    if r % 2:   # what would be said there is passed over, or every line above it would say something else
        if -.185 < r * GAP / 2 < -.108: passed += [(len(rows), int(round((far[b] - far[a]) / PITCH))) for a, b in pieces((gaussian_filter1d(full[:, 4], 12, mode='wrap') < -.42) & (full[:, 2] > .03), 24)]
        continue
    for a, b in [(0, FINE)]:
        long = far[b] - far[a]; n = int(round(long / PITCH))
        if n < 24: continue
        at = far[a] + np.arange(n) * long / n; look = lambda k: np.interp(at, far, np.append(k, k[0])); g = np.stack([look(full[:, k]) for k in range(full.shape[1])], 1)
        slope = np.interp(at, far[:-1], slope_) / np.maximum(np.hypot(*(g[:, -3:] - (MID if r not in TOP else g[:, -3:].mean(0)))[:, [0, 2]].T), .02)   # how steeply the skin runs in or out here
        rows.append((r, g, long / n, slope, look(size_)))
print(len(rows), 'lines,', sum(len(g) for _, g, *_ in rows), 'letters')

# Neighbours: for telling when lines are being folded into each other.
start = np.cumsum([0] + [len(g) for _, g, *_ in rows]); lines_ = {r: (start[i], len(g)) for i, (r, g, *_) in enumerate(rows)}
os.makedirs(out, exist_ok=True); np.concatenate([np.array([lines_[r] for r in range(THROAT[0], THROAT[1] - 1, -2)]).ravel(), np.concatenate([hangs_[r] for r in range(THROAT[0], THROAT[1] - 1, -1)]).ravel()]).astype('<f4').tofile(out + '/throat.bin')
over = np.full(start[-1], -1.); under = over.copy()
# Told apart as they look from in front, where a fold brings lines together.
deep_ = np.array([1, 1, .4]); far_ = np.zeros(start[-1]); trees = [cKDTree(g[:, -3:] * deep_) for _, g, *_ in rows]
for i in range(len(rows)):
    r = rows[i][0]; far = 1 if r % 2 else next(2 * f for f in (1, 2, 4, 8) if f == 8 or (r // 2) % (2 * f))
    far_[start[i]:start[i + 1]] = np.log2(max(far / 2, 1))   # how many lines off that is: 1, 2, 4 or 8
    for near, to in ((over, r + far), (under, r - far)):
        q_ = rows[i][1]; y_ = shape.before(q_[:, :3])[:, 1]; flat_ = ss(.0, .03, q_[:, 2]) * ss(-.095, -.115, y_) * ss(-.24, -.20, y_)   # JAW: where her skin is nearly level the next line is a long way off along it, and is the next line all the same
        best = GAP / 2 * far * 1.8 * (1 + 3 * flat_)
        for j in [j for j in range(len(rows)) if rows[j][0] == to]: d, k = trees[j].query(rows[i][1][:, -3:] * deep_); ok = d < best; best[ok] = d[ok]; near[start[i]:start[i + 1]][ok] = start[j] + k[ok]
G = np.concatenate([g for _, g, *_ in rows]); slope = np.concatenate([s for *_, s, _ in rows]); size_ = np.concatenate([s for *_, s in rows]); n = len(G); p = G[:, :3]; nn = G[:, 3:6]; nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-9); sh = G[:, 6:10]; mv = G[:, 10:10 + S * 3].reshape(n, S, 3); shut = G[:, -3:]

# A raised brow slides over the forehead and is all taken up just above itself,
# where lines would run into each other. For the writing it is taken up over the
# whole forehead: this only slides it along the skin.
tree = cKDTree(p)
b = np.fromfile(src + '/skin.bin', '<f4'); bv, bs = int(b[0]), int(b[2]); mesh = b[4 + bv * 6:4 + bv * 6 + bs * bv * 6].reshape(bs, bv, 6); b[4:4 + bv * 6].reshape(bv, 6)[:, :3] = P[:bv]   # NOSE
for name, by in more_.items(): mesh[A[name], :, :3] += by[:bv]   # LIPS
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
# BROWS: and below it as well, down to the crease, or the lines there would each be thrown about by its own patch of skin.
spread(('browL', 'browR', 'browIn', 'frownIn'), lambda q: ss(.172, .206, q[:, 1]) * (q[:, 2] > -.05), .032)
# CHEEKS: out there the edge of what a smile moves is sharp, and it would open a gap inside a word.
for i in range(len(rows)):
    k = slice(start[i], start[i + 1]); a = (ss(.09, .12, np.abs(p[k, 0])) * ss(.15, .11, p[k, 1]) * ss(-.12, -.09, p[k, 1]) * (p[k, 2] > 0))[:, None, None]
    if a.max() > 0 and rows[i][0] % 2 == 0: mv[k] = (1 - a) * mv[k] + a * gaussian_filter1d(mv[k], 3., axis=0, mode='wrap')
# NECK: her throat stands still. What her jaw does fades out over the underside of her chin, and the chin comes
# down in front of the neck: the letters and the unseen skin alike.
def still_(q): q = shape.before(q); z0 = .070 - .070 * ss(.02, .10, np.abs(q[:, 0])); return 1 - ss(-.112, -.146, q[:, 1]) * ss(z0 + .078, z0, q[:, 2])
for name in ('jaw', 'funnel', 'pucker', 'smileL', 'smileR', 'stretch', 'upper', 'shrug', 'sway', 'cheekL', 'cheekR', 'sneer'): mv[:, A[name]] *= still_(p)[:, None]; mesh[A[name]] *= still_(P[:bv])[:, None]
# Light, worked out once on the shut face, and softened over the facets.
shut = p + np.einsum('s,nsk->nk', lit_as, mv); solid = trimesh.Trimesh(shut_[:v], T[(T < v).all(1)], process=False)
def visible(points, normals, directions):
    seen = np.zeros(len(points)); total = np.zeros(len(points)); start_ = points + normals * .006
    for d in directions:
        c = normals @ d; lit = np.flatnonzero(c > .02); hit = solid.ray.intersects_any(start_[lit], np.repeat(d[None], len(lit), 0)); seen[lit] += c[lit] * ~hit; total[lit] += c[lit]
    return np.where(total > .5, seen / np.maximum(total, 1e-6), 1.)
def around(axis, spread, count):
    i = np.arange(count) + .5; z = 1 - i / count * spread; a = i * 2.39996; r = np.sqrt(1 - z * z); t = np.cross(axis, [0, 1, .1]); t /= np.linalg.norm(t); u = np.cross(axis, t); return (r * np.cos(a))[:, None] * t + (r * np.sin(a))[:, None] * u + z[:, None] * axis
ball_ = G[:, -4]   # LIDS: a seat over an eye is inside her as she is lit, and says nothing about the light
sky = visible(shut, nn, around(np.array([0., 0, 1]), 2., 160)); sun = visible(shut, nn, around(LAMP, .05, 64))
tree = cKDTree(shut); d, k = tree.query(shut, 24); same = ((nn[k] * nn[:, None]).sum(2) > .5) * (ball_[k] < .02) * np.exp(-(d / .011) ** 2); soft = lambda a: (a[k] * (same if a.ndim == 1 else same[..., None])).sum(1) / np.maximum(same.sum(1) if a.ndim == 1 else same.sum(1)[:, None], 1e-6)
# EARS: but an ear keeps every fold, and its hollows are dark.
an_ear = ears.on_ear(*p.T); nn_ = nn; open_ = ears.form(p[:, 2], p[:, 1])[1]
sky = soft(sky); sun = soft(sun); nn = np.where(same.sum(1)[:, None] > 1e-6, soft(nn), nn); sky, sun = sky + (open_ * .97 - sky) * an_ear, sun + (open_ * .99 - sun) * an_ear; nn = nn + (nn_ - nn) * an_ear[:, None]; nn /= np.linalg.norm(nn, axis=1, keepdims=True)
# LIGHT6: down the middle of her chin the way she faces turned over from one letter to the next, and light stood against shade there in a straight upright edge:
# below her lips it is the mean of what is round it, over two or three lines to every side.
laid_ = shape.before(shut); chin_ = np.flatnonzero((ss(-.050, -.072, laid_[:, 1]) * ss(-.150, -.125, laid_[:, 1]) * ss(.120, .070, np.abs(laid_[:, 0])) * ss(.10, .16, shut[:, 2])) > 0); d_, k_ = tree.query(shut[chin_], 460)
by_ = (ss(-.050, -.072, laid_[chin_, 1]) * ss(-.150, -.125, laid_[chin_, 1]) * ss(.120, .070, np.abs(laid_[chin_, 0])) * ss(.10, .16, shut[chin_, 2]))[:, None]
mean_ = (nn[k_] * (((nn[k_] * nn[chin_][:, None]).sum(2) > .5) * np.exp(-(d_ / .034) ** 2))[..., None]).sum(1); mean_ /= np.linalg.norm(mean_, axis=1, keepdims=True)
nn[chin_] += (mean_ - nn[chin_]) * by_; nn /= np.linalg.norm(nn, axis=1, keepdims=True)
# NOSE: on her nose the light is asked of its form alone, not of the veil the lines lie on: the letters go on facing as that does.
relief = nose_.Relief(P, outer); on_ = relief.over(p[:, 0], p[:, 1]) * (p[:, 2] > .15); here_ = np.flatnonzero(on_ > 0); o_ = on_[here_]; put_ = lambda a: relief.at(a, p[here_, 0], p[here_, 1])
faces_ = np.round((relief.faces(p[here_, 0], p[here_, 1])[:, :2] * .5 + .5) * 1023); lit_from = np.full(n, -1.); lit_from[here_] = 2 + faces_[:, 0] + 1024 * faces_[:, 1]   # which way it faces, as one number for hue.bin
sky[here_] = sky[here_] * (1 - o_) + put_(relief.occluded()) * o_; sun[here_] = sun[here_] * (1 - o_) + put_(relief.lit(nose_.LAMP)) * o_

# LIDS: what lies over the crease of an eye stays where it is when the lid comes down
# from under it. The writing on the lid itself is laid by rule.
hold = 1 - .92 * ss(.155, .165, p[:, 1]) * (p[:, 2] > .05) * ss(.0, .02, .262 - p[:, 1])
for i in range(len(rows)): hold[start[i]:start[i + 1]] *= np.where((p[start[i]:start[i + 1], 2] > .05) & (rows[i][0] in LANES), 0, 1)
for name in ('blinkL', 'blinkR', 'arcL', 'arcR', 'wide', 'down', 'up'): mv[:, A[name]] *= hold[:, None]

ax = np.abs(p[:, 0]); red = ss(.44, .56, sh[:, 2])
u = (ax - .036) / .112; arc = ARCH[0] + ARCH[1] * u - ARCH[2] * u ** 3; wide = .0098 * (.60 + .40 * ss(-.08, .30, u)) * (1 - .62 * np.clip(u, 0, 1) ** 1.6); brow = ss(wide + .0075, wide - .0015, np.abs(p[:, 1] - arc)) * ss(-.10, .12, u) * ss(1.14, .80, u) * ss(.05, .12, p[:, 2])
brow = np.maximum(brow, .05 * ss(wide + .020, wide + .006, p[:, 1] - arc) * ss(-.002, .004, p[:, 1] - arc) * ss(-.20, .15, u) * ss(1.25, .85, u) * ss(.05, .12, p[:, 2]))   # LIFE: a little quiet above it, up to .05
lash = ss(.0100, .0070, seen_from_open(p))   # only while the eye is open: the shader knows
# NOSE: how dark it is here. The two nostrils, soft at their edges, and the fold round each wing.
def soft_(mid, by, tilt=0.): x_, y_ = ax - mid[0], p[:, 1] - mid[1]; return np.exp(-(((x_ + tilt * y_) / by[0]) ** 2 + ((y_ - tilt * x_) / by[1]) ** 2))
nose = 0 * ax   # her nostrils are dark by rule now, in glyphs.wgsl
line_ = .196 + .80 * p[:, 2] - .075 * ss(.07, .17, ax); hair = ss(-.012, .06, p[:, 1] - line_) * ss(-.02, .10, p[:, 1])
seat = np.concatenate([p, (1 + red)[:, None], nn * size_[:, None], (np.round(sky * 1000) + np.clip(sun, 0, 1) * .999)[:, None]], 1); seat[(slope > 5) & ~(np.concatenate([np.full(len(g), r in LANES) for r, g, *_ in rows]) & (p[:, 2] > .05) & (ax < .175)), 3] = 0   # LIDS: but those over an eye are moved, and are never too steep

rec = np.zeros((n, 8))
for i, (r, g, pitch, *_) in enumerate(rows):
    for m in [m for at_, m in passed if at_ == i and m >= 24]: text(m)
    k = slice(start[i], start[i + 1]); m = len(g); words = np.array(text(m)); pace = SPEED * (1 + .16 * np.sin(r * .45) + .10 * np.sin(r * 1.15 + 1)); rec[k] = np.column_stack([np.full((m, 6), [start[i], m, 0, round(pace, 3), pitch, 1 - r % 2]), words, np.full(m, -1)]); rec[k, 2] = np.arange(m)
# What is kept: the wisps. Teeth and tongue are written by eyes.py now.
H = np.fromfile(src + '/head.bin', '<f4'); hn, hs = int(H[0]), int(H[1]); old = H[16:16 + hn * 8].reshape(hn, 8); at = 16 + hn * 8; om = H[at:at + S * hn * 3].reshape(S, hn, 3); orec = H[at + S * hn * 3:].reshape(hn, 8)
bite = np.flatnonzero(old[:hs, 3] < -.02)[:0]; lead = np.unique(orec[bite, 0]).astype(int); assert all(orec[a, 1] <= (orec[bite, 0] == a).sum() for a in lead)
moved = {a: n + int(np.searchsorted(bite, a)) for a in lead}; br = orec[bite].copy(); br[:, 0] = [moved[int(a)] for a in br[:, 0]]; wi = np.arange(hs, hn)[:WISPS]; total = n + len(bite) + len(wi); wr = orec[wi].copy(); wr[:, 7] = np.arange(n + len(bite), total)
rest = np.concatenate([seat, old[bite], old[wi]]); moves = np.concatenate([mv.transpose(1, 0, 2), om[:, bite], om[:, wi]], 1); rec = np.concatenate([rec, br, wr]); head = H[:16].copy(); head[:4] = [total, n + len(bite), S, PITCH / .53 / 1.3]
os.makedirs(out, exist_ok=True); np.concatenate([head, rest.ravel(), moves.ravel(), rec.ravel()]).astype('<f4').tofile(out + '/head.bin')
hue = np.zeros((total, 4)); hue[:, [0, 3]] = -1; hue[:n] = np.stack([under, np.where(lit_from > 0, lit_from, np.where(lash > .02, -lash, np.maximum(brow, nose))), hair * .9 + far_, over], 1); hue.astype('<f4').tofile(out + '/hue.bin')
b.tofile(out + '/skin.bin')
for f in ('shade.bin', 'ear.bin'):
    if os.path.abspath(src) != os.path.abspath(out): shutil.copy(f'{src}/{f}', f'{out}/{f}')
print(total, 'letters in all, sun', np.quantile(sun, [.1, .5, .9]).round(2))
