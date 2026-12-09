"""python3 pond_shard.py <shard> <nshards> <outdir> [--min-pools 50] [--year 2025]
Full pond scan of one shard of Florida's residential tiles (0.05-degree tiles with >= min-pools county pool records,
Miami-Dade excluded), every 1 km chunk. Writes <outdir>/<tile>.jsonl lines [lat, lon, area_m2, score, outline, rgb]
plus <outdir>/<tile>.done. Resumable. Run by .github/workflows/pond-scan.yml; nothing is published from here:
the results are reviewed by eye and written with pond_write.py.
"""
import sys, os, json, glob, math
import numpy as np
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import pond_run as PR
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
shard, nsh, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
MINP = int(sys.argv[sys.argv.index('--min-pools') + 1]) if '--min-pools' in sys.argv else 50
YEAR = int(sys.argv[sys.argv.index('--year') + 1]) if '--year' in sys.argv else 2025
# tiles already scanned cleanly in an earlier run (one per line)
SKIP = set(open(sys.argv[sys.argv.index('--skip') + 1]).read().split()) if '--skip' in sys.argv else set()
os.makedirs(out, exist_ok=True)

def tiles():
    t = []
    for f in sorted(glob.glob(f'{REPO}/docs/data/pools/*.json')):
        k = os.path.basename(f)[:-5]; y, x = map(int, k.split('_')); la, lo = (y + .5) / 20, (x + .5) / 20
        if not (24.4 <= la <= 31 and -87.7 <= lo <= -80) or (25.13 <= la <= 25.98 and -80.88 <= lo <= -80.10): continue
        n = sum(1 for p in json.load(open(f)) if len(p) == 2)
        if n >= MINP: t.append((n, k))
    # --busiest-first: most homes first (for a partial run); otherwise sorted by tile name
    if '--busiest-first' in sys.argv: t.sort(key=lambda x: -x[0])
    return [k for _, k in t]

T = [k for k in tiles() if k not in SKIP]; mine = [k for i, k in enumerate(T) if i % nsh == shard]
print(f'shard {shard}/{nsh}: {len(mine)} of {len(T)} tiles', flush=True)
for j, k in enumerate(mine):
    if os.path.exists(f'{out}/{k}.done'): continue
    y, x = map(int, k.split('_')); x0, y0 = x / 20, y / 20
    PR.setup(x0, y0, x0 + 0.05, y0 + 0.05, YEAR)
    cs = [(round(a, 4), round(b, 4)) for b in np.arange(y0, y0 + 0.05 - 1e-9, 0.01) for a in np.arange(x0, x0 + 0.05 - 1e-9, 0.01)]
    with ThreadPoolExecutor(int(os.environ.get('POND_THREADS', '4'))) as ex: res = list(ex.map(PR.chunk, cs))
    with open(f'{out}/{k}.jsonl', 'w') as o:
        for r in res:
            for p in (r or []): o.write(json.dumps(p) + '\n')
    nf = sum(r is None for r in res)
    # only a clean tile counts as done; a tile with failed chunks is scanned again next run
    open(f'{out}/{k}.done' if nf == 0 else f'{out}/{k}.partial', 'w').write(json.dumps({'chunks': len(cs), 'failed': nf}))
    print(f'{j + 1}/{len(mine)} {k}: {sum(len(r or []) for r in res)} unmapped ponds', flush=True)
print('SHARD DONE', flush=True)
