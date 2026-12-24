"""Write her eyes. Usage: eyes.py <head dir> <parts dir>    (run after rows.py)
Takes whatever eyes splats.bin has out of it and puts in thousands of very small
letters: words running down the fibres of the iris into the pupil, quiet level
lines over the whites, a line of writing along each lid, and round full stops
for the pupil and the lights on it. Nothing here says where a letter is, only
which line it is on and how far along; `eyeLetter` in letters.wgsl works out the
rest from where she is looking and where her lids are. The edges of the skin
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
eyes = b[8:at]; d = b[at:at + S * 16].reshape(S, 4, 4); at += S * 16; hue = b[at:at + n * 4]
d = d[~np.isin(d[:, 0, 3] // 64, (3, 4, 6))]

# What the eyes say: the same words as the rest of her, a letter to a number.
rec = head[16 + n * 8 + int(head[2]) * n * 3:][:n * 8].reshape(n, 8); words = rec[:skin, 6]
full = rec[:skin, 5] == 1; text = words[full][:6000].astype(int); text = text[:np.flatnonzero(text == 10)[-1] + 1]   # whole sentences, one after another
IRIS, WHITE, LASH, PUPIL, LIGHT = range(5)
FIBRES, INSIDE, LIMBUS = 100, .20, .452      # lines in the iris; pupil and rim, in eye radii
TALL = 1.10                                   # a letter's square against the space between lines
WHITES = 25                                   # lines over the white
rows = []
stops = np.flatnonzero(text == 10); start = np.concatenate([[0], stops[:-1] + 1]); said = [list(text[a:b + 1]) for a, b in zip(start, stops)]
said = [s[next(i for i, c in enumerate(s) if c >= 0):] for s in said]; said = [list(s) for s in sorted({tuple(s) for s in said if len(s) < 60})]
def ring(count):
    # Whole sentences that fill a line which joins its own end, the slack shared out between them.
    while True:
        pick = [said[i] for i in rng.permutation(len(said))[:rng.integers(2, 9)]]; slack = count - sum(map(len, pick))
        if len(pick) <= slack <= 3 * len(pick): break
    gap = [slack // len(pick) + (i < slack % len(pick)) for i in range(len(pick))]
    return sum((s + [-1] * k for s, k in zip(pick, gap)), [])
def put(eye, what, lane, place, count, letter, seed, colour):
    pole = v + eye * balls                    # the middle of the front of the eye, to sort by
    rows.append([[pole, pole, pole, letter + 64 * 6], [0, 0, place, count], [lane, eye, what, seed], [*colour, 0]])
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
    for upper in (1, 2, 3, 0, -1, -2):      # from each lash line outwards
        count = round(74 / 1.36 ** (upper - 1 if upper > 0 else -upper)); at += 53; seed = rng.random()
        for i, g in enumerate(text[(at + np.arange(count)) % len(text)]):
            if g >= 0: put(eye, LASH, upper, i, count, g, seed, (.16, .20, .42))
    put(eye, LIGHT, 0, 0, 1, 26, 0, (.75, .8, .95)); put(eye, LIGHT, 1, 0, 1, 26, 0, (.42, .55, .62))
    for r in range(7):                      # the window in her eye, in lines from the top
        at += 31
        for i, g in enumerate(text[(at + np.arange(11)) % len(text)]):
            if g >= 0: put(eye, LIGHT, 2 + r, i, 11, g, 0, (7.5, 7.6, 8.0))
rows = np.array(rows); d = np.concatenate([d, rows])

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
edges = np.concatenate(edges)
# The two seats that face each other where her lips part, for telling when there is anything to see between them.
seats = head[16:16 + n * 8].reshape(n, 8)[:skin]; jaw = head[16 + n * 8:][:n * 3].reshape(n, 3)[:skin, 1]; mid = []
for r in np.unique(rec[:skin][full, 0]).astype(int):
    k = np.arange(r, r + int(rec[r, 1])); k = k[(seats[k, 2] > .2) & (np.abs(seats[k, 1] + .03) < .06)]
    if len(k): mid.append(k[np.abs(seats[k, 0]).argmin()])
mid = np.array(sorted(mid, key=lambda k: seats[k, 1])); drop = np.diff(jaw[mid]); low = drop.argmax(); print('lips part between', seats[mid[low], 1].round(4), seats[mid[low + 1], 1].round(4), 'jaw', jaw[mid].round(3))
top = np.zeros(8); top[:7] = [len(d), v, E, balls, len(edges), mid[low + 1], mid[low]]
np.concatenate([top, eyes, d.ravel(), hue, edges.ravel()]).astype('<f4').tofile(out + '/splats.bin')
print(len(rows), 'letters in her eyes,', len(edges), 'edges round them')
