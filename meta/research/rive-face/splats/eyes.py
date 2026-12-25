"""Write her eyes. Usage: eyes.py <head dir> <parts dir>    (run after rows.py)
Takes whatever eyes splats.bin has out of it and puts in thousands of very small
letters: words running down the fibres of the iris into the pupil, quiet level
lines over the whites, and round full stops for the pupil and the lights on it.
Then the writing round it: fine lines that ride down with the upper lid, two
under the eye, and four along each brow; and which seats of her own lines run on
across the lid when it is shut (`lids`, at the very end). Nothing here says where a letter is, only
which line it is on and how far along; `eyeLetter` in letters.wgsl works out the
rest from where she is looking and where her lids are, and from a few curves on
her skin (FOLDS below) that stage.as follows. The lines of the head stop at them. The edges of the skin
round each eye go in at the end, for stage.as to find the opening from.
Safe to run again over its own output."""
import os, sys
import numpy as np
here = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [here, here + '/../parts']
import paint
src, out = sys.argv[1:3]
P, T, M, kind, shade, h, v = paint.load(src); rng = np.random.default_rng(11)
head = np.fromfile(src + '/head.bin', '<f4'); n, skin = int(head[0]), int(head[1])
b = np.fromfile(out + '/splats.bin', '<f4'); S, _, E, balls = b[:4].astype(int); at = 8 + E * 3
eyes = b[8:at]; d = b[at:at + S * 16].reshape(S, 4, 4); hue = np.fromfile(src + '/hue.bin', '<f4').reshape(n, 4)
d = d[~np.isin(d[:, 0, 3] // 64, (3, 4, 6))]

# What the eyes say: the same words as the rest of her, a letter to a number.
rec = head[16 + n * 8 + int(head[2]) * n * 3:][:n * 8].reshape(n, 8); words = rec[:skin, 6]
full = rec[:skin, 5] == 1; text = words[full][:6000].astype(int); text = text[:np.flatnonzero(text == 10)[-1] + 1]   # whole sentences, one after another
IRIS, WHITE, FOLD, PUPIL, LIGHT = range(5)
FIBRES, INSIDE, LIMBUS = 100, .20, .452      # lines in the iris; pupil and rim, in eye radii
TALL = 1.10                                   # a letter's square against the space between lines
WHITES = 25                                   # lines over the white
# The lines round an eye: how far each is from the edge it is measured from, and how
# tall it is, both in heads. Fine at the lashes, nearly the size of her skin at the last.
def graded(first, pitch, grow, count): p = pitch * grow ** np.arange(count); return list(zip(first + np.cumsum(p) - p[0], p * 1.12))
DEEP = .0255   # the finer writing of a lid in the middle, up to the lowest line of her skin on it, as in letters.wgsl
LID, UNDER = [(.0012, .0031), (.0049, .0036), (.0081, .0037), (.0115, .0040), (.0152, .0044), (.0192, .0049)], [(.0014, .0029), (.0046, .0036)]     # the lashes are the first
BROW = [(o, .0031) for o in (-1., -1 / 3, 1 / 3, 1.)]
WIDTH, PACE, BROWS = .140, .545, .118     # how long a line is, a letter against its height, and a brow
rows = []
def words_(line):
    # For each letter how many of its word come before it and after, in one number: a word is seen whole or not at all.
    out = [0] * len(line); i = 0
    while i < len(line):
        j = i
        while j < len(line) and line[j] >= 0: j += 1
        for k in range(i, j): out[k] = k - i + 32 * (j - 1 - k)
        i = j + 1
    return out
stops = np.flatnonzero(text == 10); start = np.concatenate([[0], stops[:-1] + 1]); said = [list(text[a:b + 1]) for a, b in zip(start, stops)]
said = [s[next(i for i, c in enumerate(s) if c >= 0):] for s in said]; said = [list(s) for s in sorted({tuple(s) for s in said if len(s) < 60})]
def ring(count, loose=3):
    # Whole sentences that fill a line which joins its own end, the slack shared out between them.
    while True:
        pick = [said[i] for i in rng.permutation(len(said))[:rng.integers(2, 9)]]; slack = count - sum(map(len, pick))
        if len(pick) <= slack <= loose * len(pick): break
    gap = [slack // len(pick) + (i < slack % len(pick)) for i in range(len(pick))]
    return sum((s + [-1] * k for s, k in zip(pick, gap)), [])
spoken = []
def about(count):
    # Whole sentences a space apart, about this many letters, and none that the last few lines had.
    best = None
    for tries in range(3000):
        pick = []; n = 0
        for i in rng.permutation(len(said)):
            if n + len(said[i]) + 1 <= count * 1.05 and i not in spoken[-6:]: pick.append(i); n += len(said[i]) + 1
            if n >= count * .97: break
        if best is None or abs(n - count) < abs(best[0] - count): best = n, pick
        if abs(best[0] - count) <= count * .03: break
    spoken.extend(best[1]); return sum((said[i] + [-1] for i in best[1]), [])
def put(eye, what, lane, place, count, letter, seed, colour):
    pole = v + eye * balls                    # the middle of the front of the eye, to sort by
    rows.append([[pole, pole, pole, letter + 64 * 6], [0, 0, place, count], [lane, eye, what, seed], [*colour, 0]])
lane_ = 0
for eye in (0, 1):
    put(eye, PUPIL, 0, 0, 1, 26, 0, (.05, .2, .25))
    count = round(np.log(LIMBUS / INSIDE) / (.545 * TALL * 2 * np.pi / FIBRES)); at = eye * 61
    for lane in range(FIBRES):
        a = (lane + .5) / FIBRES * 2 * np.pi; seed = rng.random(); at += rng.integers(7, 60)
        line = text[(at + np.arange(count)) % len(text)]
        for i, g in enumerate(line):
            if g >= 0: put(eye, IRIS, a, i, count, g, seed, (.05, .34, .40))
    for lane in range(WHITES):
        count = 162; at += 53; seed = rng.random()
        for i, g in enumerate(ring(count)):
            if g >= 0: put(eye, WHITE, lane, i, count, g, seed, (.30, .33, .42))
    for group, lines in enumerate((LID, UNDER, BROW)):
        for off, size in lines:
            count = round((WIDTH if group < 2 else 1.) / (PACE * size) * (1 if group < 2 else BROWS)); at += 53; seed = rng.random()
            line = about(count); count = len(line); k = (lane_ := lane_ + 1) * 37 % count; line = line[k:] + line[:k]; reach = words_(line)   # not all begun at one place, or their gaps would stand under each other
            for i, g in enumerate(line):
                if g >= 0: put(eye, FOLD, group, i, count, g, seed, (off, size, reach[i]))
    put(eye, LIGHT, 0, 0, 1, 26, 0, (.75, .8, .95)); put(eye, LIGHT, 1, 0, 1, 26, 0, (.42, .55, .62))
    for r in range(7):                      # the window in her eye, in lines from the top
        at += 31
        for i, g in enumerate(text[(at + np.arange(11)) % len(text)]):
            if g >= 0: put(eye, LIGHT, 2 + r, i, 11, g, 0, (7.5, 7.6, 8.0))
def close(count):
    # Teeth: words one space apart with no stops between them, for so small a gap is lost and a larger one is a hole in a tooth.
    while True:
        out = []
        while len(out) < count - 1:
            for w in ''.join(' ' if c in (-1, 10, 20) else chr(c + 100) for c in said[rng.integers(len(said))]).split(): out += [ord(c) - 100 for c in w] + [-1]
            if len(out) == count: return out
# Her teeth and her tongue: `toothLetter` places them. Lines count from the bite, or from under the tip.
which = np.fromfile(src + '/shade.bin', '<f4').reshape(-1, 4)[:, 2]; bite_ = np.flatnonzero(kind[:v] == 2)
for what, lanes, count, x, z in ((5, 18, 160, 0, .25), (6, 11, 150, 0, .24), (7, 23, 85, 0, .23)):
    pole = bite_[np.linalg.norm(P[bite_] - [x, {5: 0., 6: -.04, 7: -.05}[what], z], axis=1).argmin()]
    for lane in range(lanes):
        seed = rng.random()
        for i, g in enumerate(close(count)):
            if g >= 0: rows.append([[pole, pole, pole, g + 64 * 6], [0, 0, i, count], [lane, 2, what, seed], [.7, .64, .58, 0] if what < 7 else [.42, .12, .2, 0]])
# LIPS: her lips, in finer writing than her skin. `lipLetter` places it: lines count from the contour in to where they
# part, the upper lip first. Whole sentences go round and round, a little longer than her widest smile.
LIP_ROWS, LIP_COUNT = (6, 8), 100
for lip, lanes in enumerate(LIP_ROWS):
    pole = np.flatnonzero((kind[:v] == 0) & (P[:v, 2] > .25)); pole = pole[np.linalg.norm(P[pole] - [0, .010 - .032 * lip, .30], axis=1).argmin()]
    for lane in range(lanes):
        seed = rng.random(); line = ring(LIP_COUNT, 1.5); reach = words_(line)
        for i, g in enumerate(line):
            if g >= 0: rows.append([[pole, pole, pole, g + 64 * 6], [0, 0, i, LIP_COUNT], [lane, lip, 8, seed], [reach[i], 0, 0, 0]])
# EARS: writing that curves along each ear, in lines from the rim in to the hollow, and a few dim ones round inside it.
# `earLetter` places it. A line is kept as EAR_AT places along it, in rows of its own that are never drawn: where it
# is, how tall it is there, and how much is seen of it, for the ear on her right. The other is its mirror image.
EAR_AT, EAR_STEP = 32, .0029
import trimesh
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter1d
RIM_ = np.array([(-.036, .1490), (-.046, .1565), (-.062, .1610), (-.080, .1585), (-.096, .1490), (-.105, .1365), (-.107, .1220), (-.102, .1060), (-.092, .0890), (-.080, .0710), (-.068, .0550), (-.054, .0435), (-.036, .0335), (-.018, .0300), (-.004, .0370)])
HOLLOW = np.array([(-.040, .1360), (-.047, .1400), (-.056, .1400), (-.064, .1360), (-.070, .1280), (-.073, .1190), (-.073, .1100), (-.070, .0990), (-.064, .0880), (-.057, .0800), (-.049, .0765), (-.040, .0745), (-.031, .0720), (-.021, .0660), (-.011, .0550)])
DEEPEST = np.array([-.043, .1060]); u_ = np.linspace(0, 1, len(RIM_)); fine_ = np.linspace(0, 1, 400); rim_, hollow_ = CubicSpline(u_, RIM_)(fine_), CubicSpline(u_, HOLLOW)(fine_)
side = trimesh.Trimesh(P, T[(kind[T] == 0).all(1)], process=False); base = len(d) + len(rows)
LANES_ = [(.10, 0., 1.), (.37, 0., 1.), (.64, 0., 1.), (.91, 0., 1.), (1., .32, .6), (1., .62, .5)]
place = []; pole = np.flatnonzero((kind[:v] == 0) & (P[:v, 0] < -.22)); poles = [pole[np.linalg.norm(P[pole] * [s, 1, 1] - [-.245, .12, -.09], axis=1).argmin()] for s in (1, 1)]
poles[1] = np.flatnonzero(kind[:v] == 0)[np.linalg.norm(P[:v][kind[:v] == 0] - [.245, .12, -.09], axis=1).argmin()]
for t_, in_, seen_ in LANES_:
    c = rim_ + (hollow_ - rim_) * t_; c = c + (DEEPEST - c) * in_; far = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
    wide = np.linalg.norm(hollow_ - rim_, axis=1) * .27; at_ = np.linspace(0, far[-1], EAR_AT); c, wide = (np.column_stack([np.interp(at_, far, c[:, k]) for k in (0, 1)]), np.interp(at_, far, wide)); L_ = far[-1]
    q, r, _ = side.ray.intersects_location(np.column_stack([np.full(EAR_AT, -.7), c[:, 1], c[:, 0]]), np.tile([1., 0, 0], (EAR_AT, 1)), multiple_hits=False); x = np.interp(np.arange(EAR_AT), np.sort(r), q[np.argsort(r), 0]); x = gaussian_filter1d(x, 1.2, mode='nearest')
    if in_ > 0: wide = wide * 0 + .0055; x = place[3][1] + .020 * in_   # on a veil over the hollow, or her cheek would hide them
    place.append((c, x, np.minimum(wide * 1.16, .0062), L_, seen_)); print('ear line', round(L_, 3), 'letters', round(L_ / EAR_STEP), 'apart', wide.min().round(4), wide.max().round(4))
for lane, (c, x, tall_, L_, seen_) in enumerate(place):
    ends = np.minimum(np.arange(EAR_AT), np.arange(EAR_AT)[::-1]) / (EAR_AT - 1)
    for k in range(EAR_AT): rows.append([[poles[0]] * 3 + [64 * 6], [x[k], c[k, 1], c[k, 0], tall_[k]], [lane, 0, 10, 0], [seen_ * paint.ss(-.01, .07, ends[k]), 0, 0, 0]])
for eye in (0, 1):
    for lane, (c, x, tall_, L_, seen_) in enumerate(place):
        count = round(L_ / EAR_STEP); seed = rng.random()
        for i, g in enumerate(ring(count, 4)):
            if g >= 0: rows.append([[poles[eye]] * 3 + [g + 64 * 6], [0, 0, i, count], [lane, eye, 9, seed], [base + lane * EAR_AT, 0, 0, 0]])
rows = np.array(rows, float); d = np.concatenate([d, rows])

# Every edge of skin that could be the edge of the opening: near the ball, by the lashes.
edges = []
for eye, c in enumerate((h[4:8], h[8:12])):
    t = T[(T < v).all(1) & (kind[T[:, 0]] == 0)]
    near = (np.linalg.norm(P[:v] - c[:3], axis=1) < c[3] * 1.3) & (P[:v, 2] > c[2] + .1 * c[3]) & (shade[:, 3] > .93)[:v]
    e = np.unique(np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), 1), axis=0); e = e[near[e].all(1)]
    q = P[np.unique(e)]; i, o = q[q[:, 0].argmin()], q[q[:, 0].argmax()]      # her corners
    line = lambda p: i[1] + (o[1] - i[1]) * (p[:, 0] - i[0]) / (o[0] - i[0])
    above = P[:v, 1] > line(P[:v]); same = above[e[:, 0]] == above[e[:, 1]]; e = e[same]
    edges.append(np.concatenate([e, (eye * 2 + above[e[:, 0]])[:, None]], 1))
# And round her mouth, inside of the lips too, told apart by which side goes with the jaw.
ax = np.abs(P[:v, 0]); down = M[paint.A['jaw']][:v, 1]; t = T[(T < v).all(1)]; t = t[kind[t[:, 0]] < 2]
near = (ax < .095) & (np.abs(P[:v, 1] + .01) < .05) & (P[:v, 2] > .258 - .4 * np.maximum(ax - .02, 0)) & (kind[:v] < 2)
above = down > np.interp(ax, [0, .03, .055, .07, .08, .09], [-.045, -.05, -.044, -.042, -.0385, -.036])
e = np.unique(np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), 1), axis=0); e = e[near[e].all(1) & (above[e[:, 0]] == above[e[:, 1]])]
edges.append(np.concatenate([e, (4 + above[e[:, 0]])[:, None]], 1))
edges = np.concatenate(edges)
# The two seats that face each other where her lips part, for telling when there is anything to see between them.
seats = head[16:16 + n * 8].reshape(n, 8)[:skin]; jaw = head[16 + n * 8:][:n * 3].reshape(n, 3)[:skin, 1]; mid = []
for r in np.unique(rec[:skin][full, 0]).astype(int):
    k = np.arange(r, r + int(rec[r, 1])); k = k[(seats[k, 2] > .2) & (np.abs(seats[k, 1] + .03) < .06)]
    if len(k): mid.append(k[np.abs(seats[k, 0]).argmin()])
mid = np.array(sorted(mid, key=lambda k: seats[k, 1])); drop = np.diff(jaw[mid]); lowest = drop.argmax(); print('lips part between', seats[mid[lowest], 1].round(4), seats[mid[lowest + 1], 1].round(4), 'jaw', jaw[mid].round(3))

# FOLDS: curves on her skin that the writing round an eye keeps to. At each of COLS
# places: three points and a place between them, the way it faces and the light there, and one
# number more. First the line of her skin over the crease and the first one clear under the
# eye, which are seats; then the brow, on the mesh, with half its height; then the lowest line of the lid.
COLS, SPAN = 48, 1.5
ss = paint.ss; A = paint.A; outer = T[(kind[T] == 0).all(1)]
def arc(ax): u = (ax - .036) / .112; return paint.ARCH[0] + paint.ARCH[1] * u - paint.ARCH[2] * np.clip(u, -.5, 1.3) ** 3
INNER, OUTER = .033, .150                  # where it begins and ends
def thick(ax): g = np.clip((ax - INNER) / (OUTER - INNER), 0, 1); return .0066 * (.90 + .10 * ss(0, .16, g)) * (1 - .36 * g ** 1.5)
import trimesh
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter1d
seats = head[16:16 + n * 8].reshape(n, 8)[:skin]; tree = cKDTree(seats[:, :3]); front = trimesh.Trimesh(P, outer, process=False)
# LIDS: the lines of her skin by where they cross the middle of an eye. The first above it that never moves is ZED; the
# next four ride with the lid; of the rest, FOOT is the first below it to run clear across.
every = np.unique(rec[:skin, 0]).astype(int); seats_of = lambda r: (lambda k: k[seats[k, 2] > .03])(np.arange(r, r + int(rec[r, 1])))
def crossing(r): k = seats_of(r); return np.interp(-.0904, seats[k, 0], seats[k, 1]) if len(k) and seats[k, 0].min() < -.12 else 9.
heights = np.array([crossing(r) for r in every]); down_ = every[np.argsort(-heights)]; zed = int(np.flatnonzero(down_ == every[np.abs(heights - .2109).argmin()])[0]); ZED, FOOT, LANES = down_[zed], down_[zed + 7], down_[zed + 1:zed + 5]
moves = head[16 + n * 8:16 + n * 8 + int(head[2]) * n * 3].reshape(-1, n, 3)[:, :skin]
def pose(blink):                # calm, with her lids this far down
    w = np.zeros(len(M)); s = lambda k, a: [w.__setitem__(A[k + e], a) for e in 'LR']
    s('smile', .68); s('cheek', .28); s('squint', .08 * (1 - blink)); s('brow', .23); s('blink', blink); s('arc', 4 * blink * (1 - blink)); w[A['browIn']] = .39; w[A['wide']] = .1 * (1 - blink); return w
shut_ = P + np.tensordot(pose(1.), M, 1); calm = seats[:, :3] + np.tensordot(pose(.09), moves, 1)
def lashOf(eye, at):            # the closed lash line, as `openings` in stage.as finds it
    c = h[4 + eye * 4:8 + eye * 4]; xs = c[0] + np.linspace(-1, 1, 48) * c[3] * .95; up, lo = np.full(48, 9.), np.full(48, -9.)
    for p, q, w in edges.astype(int):
        if w >> 1 != eye: continue
        a, b_ = (shut_[p], shut_[q]) if shut_[p, 0] < shut_[q, 0] else (shut_[q], shut_[p]); k = (xs >= a[0]) & (xs <= b_[0]); y = a[1] + (b_[1] - a[1]) * (xs[k] - a[0]) / max(b_[0] - a[0], 1e-7)
        if w & 1: up[k] = np.minimum(up[k], y)
        else: lo[k] = np.maximum(lo[k], y)
    ok = np.flatnonzero((up < 8) & (lo > -8)); y = np.maximum(up, lo); y[:ok[0]] = (up[ok[0]] + lo[ok[0]]) / 2; y[ok[-1] + 1:] = (up[ok[-1]] + lo[ok[-1]]) / 2
    return np.interp(at, xs, y)
# How far below the uppermost each lies in the middle of an eye, drawing together to the lashes; to either side it goes over to where it lies on her skin.
BELOW, MID, WIDE = (0., .0074, .0143, .0205), .0963, .0493
lids = []; lowest_ = {}
closed = trimesh.Trimesh(shut_, outer, process=False)
def rise(x, y, z):               # how far a closed lid stands before the seats that lie on the ball of an eye, evenly from place to place
    q, r, _ = closed.ray.intersects_location(np.column_stack([x, y, np.full(len(x), .7)]), np.tile([0, 0, -1.], (len(x), 1)), multiple_hits=False); d = np.zeros(len(x)); d[r] = q[:, 2] - z[r]; return d
for eye in (0, 1):
    first_ = seats_of(ZED); first_ = first_[np.sign(seats[first_, 0]) == eye * 2 - 1]; up_ = rise(*calm[first_].T); up_ = lambda x, a=calm[first_, 0], d=up_: np.interp(x, a, d)
    upper = seats_of(LANES[0]); line_ = lambda x: np.interp(x, calm[upper, 0], calm[upper, 1])
    for r, low in zip(LANES, BELOW):
        k = seats_of(r); k = k[(np.sign(seats[k, 0]) == eye * 2 - 1) & (np.abs(np.abs(seats[k, 0]) - MID) < .080)]; x = calm[k, 0]; m = (np.abs(x) - MID) / WIDE
        lie = line_(x) - calm[k, 1]; at_ = np.argsort(m); end = lambda s: np.interp(s, m[at_], lie[at_]); g = ss(1.30, 1.0, np.abs(m))
        by = np.maximum(1 - np.abs(m) ** 2.2, 0); to = (end(-1.12) + (end(1.12) - end(-1.12)) * ss(-1, 1, m)) * (1 - by) + low * by
        out_ = np.maximum(rise(x, calm[k, 1] + g * (lie - to), calm[k, 2]) - up_(x), 0) * ss(1.45, .95, np.abs(m)); away_ = calm[k, 2] + out_ - np.interp(x, calm[first_, 0], calm[first_, 2]); out_ += (gaussian_filter1d(away_, 8., mode='nearest') - away_) * ss(1.60, 1.30, np.abs(m))   # and never steps back sharply at the edge of the socket
        lids.append(np.column_stack([k, g * (lie - to), g * 0, ss(1.06, 1.02, np.abs(m)), out_])); lowest_[eye] = x, line_(x) - lie + g * (lie - to)
        print('lid line, from side to side', np.interp(np.linspace(-1.2, 1.2, 9), m[at_], (lowest_[eye][1])[at_]).round(4))
    x, y = lowest_[eye]; at_ = np.argsort(x); lowest_[eye] = lambda q, x=x[at_], y=y[at_], eye=eye: np.interp(q, x, y) - lashOf(eye, q)   # how deep the finer writing under it is
    for i in range(-4, 0): lids[i][:, 2] = lowest_[eye](calm[lids[i][:, 0].astype(int), 0])
    print('and the finer writing under them', lowest_[eye]((eye * 2 - 1) * (MID + WIDE * np.linspace(-1, 1, 9))).round(4))
lids = np.concatenate(lids)
folds = []
for eye, c in enumerate((h[4:8], h[8:12])):
    xs = c[0] + np.linspace(-1, 1, COLS) * SPAN * c[3]; side = np.sign(c[0])
    long = side * np.linspace(INNER, OUTER, COLS)[::int(side)]
    for which in range(4):
        if which == 2:
            o = np.column_stack([long, arc(np.abs(long)), np.full(COLS, .7)]); q, r, t = front.ray.intersects_location(o, np.tile([0, 0, -1.], (COLS, 1)), multiple_hits=False)
            assert len(r) == COLS; i = np.argsort(r); q, t = q[i], outer[t[i]]; bar = trimesh.triangles.points_to_barycentric(P[t], q)[:, 1:]; more = thick(np.abs(long))
        else:                     # a line of her skin itself, from seat to seat
            k = seats_of((ZED, FOOT, 0, LANES[-1])[which]); j = np.clip(np.searchsorted(seats[k, 0], xs), 1, len(k) - 1); a, b_ = k[j - 1], k[j]; f = np.clip((xs - seats[a, 0]) / (seats[b_, 0] - seats[a, 0]), 0, 1)
            t = np.column_stack([a, b_, b_]); bar = np.column_stack([f, 0 * f]); q = seats[a, :3] * (1 - f[:, None]) + seats[b_, :3] * f[:, None]; more = lowest_[eye](xs)
        far, k = tree.query(q, 24); by = np.exp(-(far / .008) ** 2); by /= by.sum(1, keepdims=True); nn = (seats[k, 4:7] * by[..., None]).sum(1); nn /= np.linalg.norm(nn, axis=1, keepdims=True)
        sky = (np.floor(seats[k, 7]) * by).sum(1); sun = (seats[k, 7] % 1 * by).sum(1)
        folds.append(np.column_stack([t, bar, nn, np.round(sky) + sun, more]))
folds = np.concatenate(folds)
# LIPS: the skin of each lip as a net, LIP_COLS across and LIP_DEEP from the contour in over the lip to its inside,
# for stage.as to follow and lay lines on. The first of them (LIP_OUT) lie outside it, on her skin.
LIP_COLS, LIP_DEEP, LIP_OUT, CORNER, CONTOUR = 41, 12, (.012, .006), paint.CORNER, paint.CONTOUR   # her cupid's bow is drawn in paint.py
from scipy.interpolate import PchipInterpolator
MEET = PchipInterpolator([0, .03, .055, CORNER], [-.0010, -.0012, -.0062, -.0098])
near = T[(T < v).all(1) & (kind[T] < 2).all(1)]; near = near[(np.abs(P[near, 0]).max(1) < .10) & (np.abs(P[near, 1] + .01).max(1) < .075) & (P[near, 2].min(1) > .16)]
def slice_(X):
    """Where her skin is cut at this distance across: each piece as its triangle and its two ends."""
    q = P[near]; o = q[:, :, 0] - X; out = []
    for i in np.flatnonzero((o.min(1) < 0) & (o.max(1) > 0)):
        ends = [q[i, a] + (q[i, b] - q[i, a]) * o[i, a] / (o[i, a] - o[i, b]) for a, b in ((0, 1), (1, 2), (2, 0)) if o[i, a] * o[i, b] < 0]
        if len(ends) == 2: out.append((i, *ends))
    return out
lipTies = []
for lip in (0, 1):
    way = 1 if lip else -1
    for X in np.linspace(-1, 1, LIP_COLS) * (CORNER - 1e-4) + 1.3e-5:
        cut = slice_(X); y0 = CONTOUR[lip](abs(X)); stop = MEET(min(abs(X), CORNER)); line = []
        i, a, c = max((s for s in cut if (s[1][1] - y0) * (s[2][1] - y0) <= 0 and kind[near[s[0]]].max() == 0), key=lambda s: s[1][2])
        here = a + (c - a) * (y0 - a[1]) / (c[1] - a[1]); line = [(i, here)]; on = c if (c[1] - a[1]) * way > 0 else a; left = {s[0] for s in cut} - {i}; line.append((i, on)); long = np.linalg.norm(on - here); past = 0.
        # Along the skin, in over the lip, and a little way up behind it.
        while past < .009 and long < .09:
            to = [s for s in cut if s[0] in left]; s, e = min(((s, e) for s in to for e in (1, 2)), key=lambda k: np.linalg.norm(k[0][k[1]] - on)); 
            if np.linalg.norm(s[e] - on) > 2e-4: break
            new = s[3 - e]; left.discard(s[0])
            if abs(X) > .055 and (new[1] - stop) * way > .0012: break     # past the corner there is no inside
            step_ = np.linalg.norm(new - on); long += step_; past = past + step_ if (new[1] - on[1]) * way < 0 or past > 0 else 0.; line.append((s[0], on)); line.append((s[0], new)); on = new
        far = np.concatenate([[0], np.cumsum([np.linalg.norm(line[k + 1][1] - line[k][1]) for k in range(len(line) - 1)])])
        bend = (CONTOUR[lip](min(abs(X) + .002, CORNER)) - CONTOUR[lip](max(abs(X) - .002, 0))) / .004; steep = min(np.hypot(1, bend), 1.7)
        q, _, t = front.ray.intersects_location([[X, y0 - way * o * steep, .7] for o in LIP_OUT], np.tile([0, 0, -1.], (2, 1)), multiple_hits=False); assert len(q) == 2
        for p, t in sorted(zip(q, outer[t]), key=lambda k: k[0][1] * way): bar = trimesh.triangles.points_to_barycentric(P[t][None], p[None])[0]; lipTies.append([*t, bar[1], bar[2]])
        for f in np.linspace(0, far[-1] - max(past - .009, 0), LIP_DEEP - len(LIP_OUT)):
            k = min(max(np.searchsorted(far, f) - 1, 0), len(line) - 2)
            while far[k + 1] - far[k] < 1e-9 and k > 0: k -= 1
            p = line[k][1] + (line[k + 1][1] - line[k][1]) * np.clip((f - far[k]) / max(far[k + 1] - far[k], 1e-9), 0, 1); t = near[line[k + 1][0]]
            bar = trimesh.triangles.points_to_barycentric(P[t][None], p[None])[0]; assert np.abs(P[t].T @ bar - p).max() < 1e-4; lipTies.append([*t, bar[1], bar[2]])
        if abs(X) < .001 or abs(abs(X) - .06) < .002: print('lip', lip, 'at', round(X, 3), 'long', round(far[-1], 4), 'inside', round(past, 4))
lipTies = np.array(lipTies)

# What the lines of the head leave to these: her brows. Round her eyes the shader stops them.
ax = np.abs(seats[:, 0]); y = seats[:, 1]; 
# The brow test in vsGlyph (`browAt`) does that now, a word at a time and as it is seen.
hue[:skin, 1] = np.where(y > .15, 0, np.maximum(hue[:skin, 1], 0))
# LIDS: the four are marked, and neither they nor those beside them ask each other for room.
lane = np.isin(rec[:skin, 0], LANES) & (seats[:, 2] > .05) & (np.abs(np.abs(seats[:, 0]) - MID) < .080)
for at_ in (0, 3): k = hue[:skin, at_].astype(int); near = (k >= 0) & (seats[:, 2] > .05) & (np.abs(np.abs(seats[:, 0]) - MID) < .080); hue[:skin, at_] = np.where(near & (lane | lane[np.clip(k, 0, skin - 1)]), -2, hue[:skin, at_])
hue[:skin, 1] = np.where(lane, -.25, hue[:skin, 1])
# LIPS: the last line of the upper lip is marked, for the shader to take it away while the lips are pressed.
last = np.arange(skin)[rec[:skin, 0] == rec[mid[lowest + 1], 0]]; last = last[:0]   # LIPS: no longer marked: her lips have writing of their own
top = np.zeros(8); top[:8] = [len(d), v, E, balls, len(edges), mid[lowest + 1], mid[lowest], len(folds)]
np.concatenate([top, eyes, d.ravel(), hue.ravel(), edges.ravel(), folds.ravel(), lipTies.ravel(), lids.ravel()]).astype('<f4').tofile(out + '/splats.bin')
print(len(rows), 'letters in her eyes,', len(edges), 'edges round them')
