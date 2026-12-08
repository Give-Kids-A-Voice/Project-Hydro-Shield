"""python3 sample_scan.py <out.jsonl> [--all] [--per-tile N]
Quick survey of where unmapped ponds are: for each Florida 0.05-degree tile with >= 100 county pool records (where
families live), scan the N 1-km chunks with the most pool records (default 1) with the pond model and count ponds
that no map has. Tiles that already have aerial ponds are skipped unless --all. Miami-Dade is never touched.
Resumable: tiles already in out.jsonl are skipped. The full scan (pond_run.py) then goes where the survey finds most.
"""
import sys, os, json, glob, math
from collections import Counter
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import pond_run as PR
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
out = sys.argv[1]; ALL = '--all' in sys.argv
N = int(sys.argv[sys.argv.index('--per-tile') + 1]) if '--per-tile' in sys.argv else 1
pond = {os.path.basename(f)[:-5] for f in glob.glob(f'{REPO}/docs/data/ponds/*.json')}
done = {json.loads(l)['tile'] for l in open(out)} if os.path.exists(out) else set()
tiles = []
for f in sorted(glob.glob(f'{REPO}/docs/data/pools/*.json')):
    k = os.path.basename(f)[:-5]; y, x = map(int, k.split('_')); la, lo = (y + .5) / 20, (x + .5) / 20
    if not (24.4 <= la <= 31 and -87.7 <= lo <= -80) or (25.13 <= la <= 25.98 and -80.88 <= lo <= -80.10): continue
    if k in done or (k in pond and not ALL): continue
    pts = [p for p in json.load(open(f)) if len(p) == 2]
    if len(pts) < 100: continue
    c = Counter((round(math.floor(p[1] * 100) / 100, 4), round(math.floor(p[0] * 100) / 100, 4)) for p in pts)
    tiles.append((k, len(pts), [ch for ch, _ in c.most_common(N)]))
print(len(tiles), 'tiles to survey', flush=True)
with open(out, 'a') as o:
    for i, (k, npools, chunks) in enumerate(tiles):
        y, x = map(int, k.split('_'))
        try:
            PR.setup(x / 20, y / 20, (x + 1) / 20, (y + 1) / 20, 2025)
            res = [PR.chunk(c) for c in chunks]
        except Exception as e:
            print('fail', k, e, flush=True); continue
        P = [p for r in res if r for p in r]
        o.write(json.dumps({'tile': k, 'pools': npools, 'chunks': chunks, 'failed': sum(r is None for r in res),
                            'n': len(P), 'ponds': [[p[0], p[1], p[2], p[3]] for p in P]}) + '\n'); o.flush()
        if i % 20 == 0: print(f'{i}/{len(tiles)}', flush=True)
print('DONE', flush=True)
