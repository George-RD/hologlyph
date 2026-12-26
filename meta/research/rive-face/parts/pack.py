"""Pack the sculpted head for shipping. Usage: pack.py <dir with head.bin, skin.bin, shade.bin> <face.bin>

Floats become 16 bit integers, a row's numbers are stored once instead of
once a letter, and a mouth shape keeps only the points it moves."""
import sys
import numpy as np
src, out = sys.argv[1:3]
FLOOR = 7e-5   # less than a tenth of a pixel on a head 1000 pixels tall; high enough to keep the film under 10 MB
h = np.fromfile(src + '/head.bin', '<f4'); n, skin, shapes = int(h[0]), int(h[1]), int(h[2])
rest = h[16:16 + n * 8].reshape(n, 8); at = 16 + n * 8
moves = h[at:at + shapes * n * 3].reshape(shapes, n, 3); at += shapes * n * 3
rec = h[at:at + n * 8].reshape(n, 8)
b = np.fromfile(src + '/skin.bin', '<f4'); v, count = int(b[0]), int(b[1])
mesh = b[4:4 + v * 6].reshape(v, 6); meshMoves = b[4 + v * 6:4 + v * 6 + shapes * v * 6].reshape(shapes, v, 6); index = b[-count:]
shade = np.fromfile(src + '/shade.bin', '<f4')

# A letter's row, and its place in the row, follow from its index.
first = np.unique(rec[:skin, 0]).astype(int); lines = rec[first][:, [0, 1, 3, 4, 5]]
row = np.searchsorted(first, np.arange(skin), 'right') - 1
assert (rec[:skin][:, [0, 1, 3, 4, 5]] == lines[row]).all() and (rec[:skin, 2] == np.arange(skin) - first[row]).all()
assert (rec[skin:, 7] == np.arange(skin, n)).all() and v < 65536

parts = []; size = {}
def put(name, a, kind):
    raw = np.ascontiguousarray(a).astype(kind).tobytes(); raw += b'\0' * (-len(raw) % 4)
    parts.append(raw); size[name] = size.get(name, 0) + len(raw)
def short(a, scale):
    assert np.abs(a).max(initial=0) <= scale * 1.0001, np.abs(a).max()
    return np.clip(np.round(a / scale * 32767), -32767, 32767)
header = np.zeros(16); header[:12] = h[:12]; header[12:15] = [len(lines), v, count]
put('rows', header, '<f4'); put('rows', lines, '<f4')
put('letters', short(rest[:, :7], 2.), '<i2')
put('letters', np.stack([np.floor(rest[:, 7]) / 1000 * 255, np.minimum(rest[:, 7] % 1, 1) * 255], 1).round(), '<u1')
put('letters', rec[:, 6], '<i1')
put('mesh', short(mesh, 2.), '<i2'); put('mesh', (shade * 255).round(), '<u1'); put('mesh', index, '<u2')
worst = 0
for name, moved in (('letter shapes', moves), ('mesh shapes', meshMoves)):
    for m in moved:
        keep = np.flatnonzero(np.abs(m[:, :3]).max(1) > FLOOR); scale = max(np.abs(m[keep]).max(initial=0), 1e-6)
        put(name, [len(keep), scale], '<f4'); put(name, keep, '<u2'); put(name, short(m[keep], scale), '<i2')
        back = np.zeros_like(m); back[keep] = short(m[keep], scale) / 32767 * scale
        worst = max(worst, np.abs(back - m)[:, :3].max())
data = b''.join(parts); open(out, 'wb').write(data)
print(f'{len(data) / 1e6:.2f} MB from {(h.nbytes + b.nbytes + shade.nbytes) / 1e6:.2f} MB, worst shape error {worst:.6f} of a head;', {k: round(x / 1e6, 2) for k, x in size.items()})
