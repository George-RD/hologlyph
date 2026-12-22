"""Fetch the scan the head was built from. Usage: fetch-scan.py <repo root> <dir>
Every file is checked against tools/asset-pipeline/ict-source-manifest.json."""
import concurrent.futures, hashlib, json, os, sys, urllib.request
root, out = sys.argv[1:3]; os.makedirs(out, exist_ok=True)
pinned = json.load(open(root + '/tools/asset-pipeline/ict-source-manifest.json'))
def have(name): return os.path.exists(f'{out}/{name}') and hashlib.sha256(open(f'{out}/{name}', 'rb').read()).hexdigest() == pinned['files'][name]
def fetch(name):
    for _ in range(4):
        if have(name): return True
        try: data = urllib.request.urlopen(pinned['raw_base'] + '/' + name, timeout=60).read()
        except OSError: continue
        with open(f'{out}/{name}', 'wb') as file: file.write(data)
    return have(name)
with concurrent.futures.ThreadPoolExecutor(4) as pool: got = list(pool.map(fetch, pinned['files']))
print(sum(got), 'of', len(got), 'verified'); sys.exit(not all(got))
