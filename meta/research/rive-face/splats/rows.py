"""Put the fitted letters of her eyes beside the lines. Usage: rows.py <head dir> <fit.npz> <atlas.png> <parts dir>
Only her eyes are kept from the fit. The rest of her, lids too, is the lines
even.py laid; what it knew of each seat goes in after the letters."""
import sys, subprocess, os, numpy as np
here = os.path.dirname(os.path.abspath(__file__)); out = sys.argv[4]; print(subprocess.run([sys.executable, here + '/dress.py', *sys.argv[1:5]], capture_output=True, text=True, check=True).stdout)
b = np.fromfile(out + '/splats.bin', '<f4'); S, _, E, balls = b[:4].astype(int); eyes = b[8:8 + E * 3]; d = b[8 + E * 3:].reshape(S, 4, 4); k = d[:, 0, 3] // 64; d = d[(k == 3) | (k == 4)]; b[0] = len(d)
np.concatenate([b[:8], eyes, d.ravel(), np.fromfile(sys.argv[1] + '/hue.bin', '<f4')]).astype('<f4').tofile(out + '/splats.bin'); print(len(d), 'letters of her eyes')
