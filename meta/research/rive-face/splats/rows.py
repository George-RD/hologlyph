"""Colour the travelling rows of writing. Usage: rows.py <head dir> <fit.npz> <atlas.png> <parts dir>
The rows are the skin: each seat a letter passes over gets the light and hue of
that part of her, so words change colour as they cross her face. From the fit
only her eyes are kept, and her lids get lines that unfold as they close."""
import sys, subprocess, os, numpy as np, trimesh, paint, splat
here = os.path.dirname(os.path.abspath(__file__)); out = sys.argv[4]; print(subprocess.run([sys.executable, here + '/dress.py', *sys.argv[1:5]], capture_output=True, text=True, check=True).stdout)
P, T, M, kind, shade, h, v = paint.load(sys.argv[1]); paint.REST = P; n_ = paint.normals(P, T)
b = np.fromfile(out + '/splats.bin', '<f4'); S, _, E, balls = b[:4].astype(int); eyes = b[8:8 + E * 3]; d = b[8 + E * 3:].reshape(S, 4, 4); k = d[:, 0, 3] // 64; d = d[(k == 3) | (k == 4)]
x = np.concatenate([[0], np.geomspace(1e-5, 40, 6000)]); g = np.clip((x * (2.51 * x + .03)) / (x * (2.43 * x + .59) + .14), 0, 1) ** (1 / 2.2); g = g + (g * g * (3 - 2 * g) - g) * .45
def light(c, most=.99):
    y = np.interp(np.minimum(np.clip(1 - np.exp(-c * 2.2), 0, 1) ** (1 / 2.2), most), g, x); return y + (y @ np.array([[.25], [.6], [.15]]) - y) * .22
# Lines on the lids, laid out level on the lid as it is shut.
A = paint.A; w = np.zeros(33); w[A['blinkL']] = w[A['blinkR']] = 1; q = P + np.tensordot(w, M, 1); c0 = P[T]; c1 = q[T]; ar = lambda c: np.linalg.norm(np.cross(c[:, 1] - c[:, 0], c[:, 2] - c[:, 0]), axis=1)
lid = np.flatnonzero((ar(c1) > 1.25 * ar(c0)) & (kind[T[:, 0]] == 0) & (c1[:, :, 2].mean(1) > .1)); m = trimesh.Trimesh(q, T, process=False); head = np.fromfile(sys.argv[1] + '/head.bin', '<f4'); n, skin = int(head[0]), int(head[1])
rec = head[16 + n * 8 + int(head[2]) * n * 3:][:n * 8].reshape(n, 8); words = rec[:skin, 6]; size = .0066; rows = []; far = 0; ln = paint.colour(P, paint.normals(q, T), kind, shade, h)
for side in (-1, 1):
    for r, y in enumerate(np.arange(.150, .222, size * .98)):
        xs = side * np.arange(.030, .155, size * .60) if side > 0 else -np.arange(.030, .155, size * .60)[::-1]; o = np.stack([xs, np.full(len(xs), y), np.full(len(xs), .6)], 1); p, ray, tri = m.ray.intersects_location(o, np.tile([0, 0, -1.], (len(xs), 1)), multiple_hits=False)
        for a, i, t in zip(p, ray, tri):
            glyph = words[(far + i) % skin]
            if t not in lid or glyph < 0: continue
            f = np.stack([c1[t, 1] - c1[t, 0], c1[t, 2] - c1[t, 0]], 1); inv = np.linalg.pinv(f); nn = np.cross(f[:, 0], f[:, 1]); nn /= np.linalg.norm(nn); right = np.array([1., 0, 0]); right -= nn * right @ nn; right /= np.linalg.norm(right); up = np.cross(nn, right); st = inv @ (a - c1[t, 0])
            s1 = size * .30; c = (ln[T[t]] * np.array([1 - st.sum(), *st])[:, None]).sum(0); rows.append([[*T[t], glyph], [*st, .95, s1 / 1.25], [*(inv @ right * s1 * .72), *(inv @ up * s1)], [*light(c * 5.0 + .02), 0]])
        far += 431
rows = np.array(rows); d = np.concatenate([d, rows]); b[0] = len(d)
# A colour for every seat.
seat = head[16:16 + n * 8].reshape(n, 8)[:, :3]; rm = trimesh.Trimesh(P, T, process=False); hue = np.zeros((n, 4), 'f4'); at, _, tri = trimesh.proximity.closest_point(rm, seat[:skin]); bar = np.clip(trimesh.triangles.points_to_barycentric(P[T[tri]], at), 0, 1); mix = lambda a: (a[T[tri]] * bar[..., None]).sum(1)
nn = mix(n_); nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-9); hue[:skin, :3] = light(paint.colour(mix(P), nn, kind[T[tri, 0]], mix(shade), h) * 2.5, .995)
np.concatenate([b[:8], eyes, d.ravel(), hue.ravel()]).astype('<f4').tofile(out + '/splats.bin'); print(len(d), 'of her eyes and lids,', len(rows), 'on the lids,', skin, 'in rows')
