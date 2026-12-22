"""Do the lips ever cross, or fail to meet? Usage: check-lips.py <sculpted dir> <speech file>

Plays the speech through the same muscles, tables and timing as face.as, reading
the tables out of it, and measures the gap between the lips in columns across
the mouth. Fails if speech takes them past each other or an M or P leaves a gap."""
import re, sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from muscles import MUSCLES
out, speech = sys.argv[1:3]
AT = {name: i for i, (name, _) in enumerate(MUSCLES)}
code = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'face.as')).read()
def table(name): return np.array([float(x) for x in re.findall(r'-?\d+\.\d+', re.sub(r'/\*.*?\*/', '', re.search(name + r'[^=]*= \[(.*?)\];', code, re.S)[1]))])
ASKS = table('ASKS').reshape(15, 11); TAKES = table('TAKES')
b = np.fromfile(out + '/skin.bin', '<f4'); v, s = int(b[0]), int(b[2])
p = b[4:4 + v * 6].reshape(v, 6)[:, :3]; m = b[4 + v * 6:4 + v * 6 + s * v * 6].reshape(s, v, 6)[:, :, :3]
said = np.fromfile(speech, '<f4').reshape(-1, 16); dt = 1 / 60
def ramp(a, b, x): k = min(1, max(0, (x - a) / (b - a))); return k * k * (3 - 2 * k)
def play(smile):
    q = np.zeros(11); by_ = 0.; stick = 1.; loud = 0.; W = np.zeros((len(said), s))
    for f, row in enumerate(said):
        for k in range(11):
            to = min(1.3, row[:15] @ ASKS[:, k]); by = 1 - np.exp(-dt / (.034 if k == 1 and to < q[1] else TAKES[k]))
            if k == 0: by_ += (to - by_) * by; to = by_
            q[k] += (to - q[k]) * by
        jaw = q[0] * (.88 + .24 * loud); loud += (row[15] - loud) * (1 - np.exp(-dt * 22))
        press = min(1, q[1] * 1.15); tuck = q[2] * (1 - press); free = 1 - press; apart = ramp(.03, .10, jaw + (q[8] + q[9]) * .10) * free
        stick += ((0 if apart > .5 else 1) - stick) * (1 - np.exp(-dt / (.085 if apart > .5 else .03))); seal = max(1 - apart, tuck * .55)
        w = dict(jaw=jaw, seal=jaw * seal, zip=jaw * (1 - seal) * stick * .8, press=press, tuck=tuck * .7, funnel=q[3] * (1 - press * .6), pucker=q[4] * (1 - press * .4),
                 stretch=q[6] * free, dimple=q[7] * (1 - press * .5), upper=q[8] * apart, lower=q[9] * apart * (1 - tuck), shrug=q[10])
        r = min(1, (q[3] + q[4]) * .8); w['smileL'] = w['smileR'] = min(1.45, smile * (1 - .8 * r) * (1 - .4 * ramp(.05, .4, jaw)) * (1 - .25 * press) + q[5] * free * (1 - smile * .5))
        for k, x in w.items(): W[f, AT[k]] = x
    return W
x, y, z = p.T; jaw = m[AT['jaw'], :, 1] / m[AT['jaw'], :, 1].min()
lips = (z > .2) & (abs(x) < .075) & (y > -.11) & (y < .02); bad = False
for smile in (0, 1.05):
    W = play(smile); shut = W[:, AT['press']] > .97
    for column in np.arange(-.04, .041, .02):
        near = lips & (abs(x - column) < .006); up = np.flatnonzero(near & (jaw < .35)); low = np.flatnonzero(near & (jaw > .65))
        up = up[y[up].argmin()]; low = low[y[low].argmax()]; rest = p[up, 1] - p[low, 1]
        gap = rest + W @ (m[:, up, 1] - m[:, low, 1]); bad |= gap.min() < min(rest, 0) - .003 or (shut.any() and gap[shut].max() > rest + .004)
        print('smile %.1f %+.2f  at rest %.4f  least %.4f  most %.3f  closed %.4f' % (smile, column, rest, gap.min(), gap.max(), gap[shut].max() if shut.any() else 0))
sys.exit('the lips cross, or do not meet' if bad else 0)
