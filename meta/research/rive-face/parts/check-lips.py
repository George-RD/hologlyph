"""Do the lips ever cross, or fail to meet? Usage: check-lips.py <sculpted dir> <out.bin of perform.mjs> ...

Measures the gap between the lips in columns across the mouth, with the muscles
as face.as really moved them. Fails if speech takes the lips past each other or
an M or P leaves a gap."""
import sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from muscles import MUSCLES
out, plays = sys.argv[1], sys.argv[2:]
AT = {name: i for i, (name, _) in enumerate(MUSCLES)}
b = np.fromfile(out + '/skin.bin', '<f4'); v, s = int(b[0]), int(b[2])
p = b[4:4 + v * 6].reshape(v, 6)[:, :3]; m = b[4 + v * 6:4 + v * 6 + s * v * 6].reshape(s, v, 6)[:, :, :3]

x, y, z = p.T; jaw = m[AT['jaw'], :, 1] / m[AT['jaw'], :, 1].min()
lips = (z > .2) & (abs(x) < .075) & (y > -.11) & (y < .02); bad = False
for path in plays:
    W = np.fromfile(path, '<f4').reshape(-1, 39)[:, :s]; shut = W[:, AT['press']] > .97
    for column in np.arange(-.04, .041, .02):
        near = lips & (abs(x - column) < .006); up = np.flatnonzero(near & (jaw < .35)); low = np.flatnonzero(near & (jaw > .65))
        up = up[y[up].argmin()]; low = low[y[low].argmax()]; rest = p[up, 1] - p[low, 1]
        gap = rest + W @ (m[:, up, 1] - m[:, low, 1]); bad |= gap.min() < min(rest, 0) - .003 or (shut.any() and gap[shut].max() > rest + .004)
        print('%s %+.2f  at rest %.4f  least %.4f  most %.3f  closed %.4f' % (os.path.basename(path), column, rest, gap.min(), gap.max(), gap[shut].max() if shut.any() else 0))
sys.exit('the lips cross, or do not meet' if bad else 0)
