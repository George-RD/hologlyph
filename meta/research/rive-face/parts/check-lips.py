"""Do the lips ever cross? Usage: check-lips.py <exported dir> <sculpted dir>

Plays every moment of the speech track through the mouth shapes, as the live
head weighs them, and measures the gap between the lips in columns across the
mouth. Fails if speech takes them past each other."""
import sys
import numpy as np
src, out = sys.argv[1:3]
def load(d):
    b = np.fromfile(d + '/skin.bin', '<f4'); v, s = int(b[0]), int(b[2])
    return b[4:4 + v * 6].reshape(v, 6), b[4 + v * 6:4 + v * 6 + s * v * 6].reshape(s, v, 6)
(a, before), (p, moves) = load(src), load(out)
w = np.fromfile(src + '/speech.bin', '<f4').reshape(-1, 16)[:, :15] * np.array([.9, .48, .56, .56, .56, .56, .9, .6] + [.9] * 7)
others = [i for i in range(15) if i not in (6, 7)]
w[:, others] *= 1 - np.minimum(1, w[:, 6:7] * 1.1)
x, y, z = a[:, :3].T
jaw = (before[1] - .3 * before[3])[:, 1]; jaw = jaw / jaw[(z > .2) & (abs(x) < .02) & (y > -.06) & (y < -.03)].min()
lips = (z > .2) & (abs(x) < .075) & (y > -.07) & (y < 0); bad = 0
for column in np.arange(-.05, .051, .01):
    near = lips & (abs(x - column) < .006); up = np.flatnonzero(near & (jaw < .35)); low = np.flatnonzero(near & (jaw > .65))
    up = up[y[up].argmin()]; low = low[y[low].argmax()]; rest = p[up, 1] - p[low, 1]
    gap = rest + w @ (moves[:15, up, 1] - moves[:15, low, 1]); bad += gap.min() < min(rest, 0) - .002
    print('%+.2f  at rest %.4f  least %.4f  most %.3f' % (column, rest, gap.min(), gap.max()))
sys.exit('the lips cross' if bad else 0)
