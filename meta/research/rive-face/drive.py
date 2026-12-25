"""Write the player's commands for a scene. Usage: drive.py <script.json> <commands.txt> <WxH> [frames dir] [every]
The scene itself is played from inside: see standin.py. FPS sets the rate, 30 if not given."""
import json, os, sys
script, out, size = sys.argv[1:4]
frames = sys.argv[4] if len(sys.argv) > 4 else ''
every = int(sys.argv[5]) if len(sys.argv) > 5 else 1
FPS = int(os.environ.get('FPS', 30)); plan = json.load(open(script)); count = int(plan[-1][0] * FPS)
lines = [f'viewport={size}'] + [f'data {k}={v}' for k, v in (plan[0][1].items() if plan[0][0] == 0 else ()) if k != 'say']
for f in range(count):
    lines.append(f"advance={250 if str(f) in os.environ.get('LONG', '').split(',') else 1000 / FPS:.5f}ms")   # LONG: pictures that take a quarter of a second
    if frames and f % every == 0 and f >= int(os.environ.get('FROM', 0)): lines.append(f'screenshot={frames}/f{f:04d}.png')
open(out, 'w').write('\n'.join(lines + ['quit']) + '\n'); print(count, 'frames')
