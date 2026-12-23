"""Play the host's part for the live head.
Usage: drive.py <script.json> <commands.txt> <WxH> [frames dir] [every]

The script is a list of [seconds, {property: value}], in order, plus
[seconds, {"say": [from, to]}], which streams that stretch of speech.bin into
the mouth sixty times a second, as a voice agent's analyser would."""
import json, os, sys
import numpy as np
script, out, size = sys.argv[1:4]
frames = sys.argv[4] if len(sys.argv) > 4 else ''
every = int(sys.argv[5]) if len(sys.argv) > 5 else 1
FPS = int(os.environ.get('FPS', 30))
VISEMES = 'sil aa ee ih oh ou pp ff th dd kk ch ss nn rr'.split()
speech = np.fromfile(os.environ.get('SPEECH', 'v2/speech.bin'), '<f4').reshape(-1, 16)
plan = json.load(open(script)); end = plan[-1][0]
lines = [f'viewport={size}']; said = None; last = {}; at = 0
def put(path, value):
    if last.get(path) != value: lines.append(f'data {path}={value}'); last[path] = value
for f in range(int(end * FPS)):
    t = f / FPS
    while at < len(plan) and plan[at][0] <= t + 1e-6:
        for key, value in plan[at][1].items():
            if key == 'say': said = (t, *value)
            else: put(key, value)
        at += 1
    if said:
        i = int((said[1] + t - said[0]) * 60); over = i >= int(said[2] * 60) or i >= len(speech)
        now = np.zeros(16) if over else speech[i]
        for v, w in zip(VISEMES, now): put('mouth/' + v, round(float(w), 3))
        put('voice', round(float(now[15]), 3))
        if over: said = None
    lines.append(f'advance={1000 / FPS:.5f}ms')
    if frames and f % every == 0: lines.append(f'screenshot={frames}/f{f:04d}.png')
lines.append('quit'); open(out, 'w').write('\n'.join(lines) + '\n'); print(int(end * FPS), 'frames')
