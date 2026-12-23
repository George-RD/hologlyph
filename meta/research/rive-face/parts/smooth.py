"""How smoothly does she move? Usage: smooth.py <out.bin of perform.mjs> ...
Snap is the largest change of speed in one frame, as a share of the usual speed
of that part. Weight on a spring keeps it small; anything that starts at once does not."""
import sys
import numpy as np
ROWS = dict(jaw=0, press=2, smile=6, cheek=25, browL=29, squint=20, yaw=32, pitch=33, roll=34, light=35)
for path in sys.argv[1:]:
    a = np.fromfile(path, '<f4').reshape(-1, 39); print(path, len(a), 'frames'); print(f"{'':8}{'range':>8}{'speed':>8}{'worst snap':>12}{'turns/s':>9}")
    for name, i in ROWS.items():
        x = a[30:, i] * (57.3 if 32 <= i <= 34 else 1); v = np.diff(x) * 60; s = np.diff(v); usual = np.sqrt((v ** 2).mean()) + 1e-9
        big = np.abs(v) > usual * .25; sign = np.sign(v[big]); turns = (np.diff(sign) != 0).sum() / (len(x) / 60)
        print(f'{name:8}{np.ptp(x):8.2f}{usual:8.2f}{np.abs(s).max() / usual:12.2f}{turns:9.1f}')
