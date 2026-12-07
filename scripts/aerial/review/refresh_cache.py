# Extract and cache candidates (features + patches) for the tarp-area chunks that hold 2023 air points, with
# WATER_SCENE on, so any model can re-score them in seconds. Output: cache/<chunk>.npz + .json
import os as _o, sys as _s
REPO = _o.path.abspath(_o.path.join(_o.path.dirname(_o.path.abspath(__file__)), '..', '..', '..'))
AER = _o.path.join(REPO, 'scripts', 'aerial')
if len(_s.argv) > 1 and _o.path.isdir(_s.argv[1]): _s.argv[1] = _o.path.abspath(_s.argv[1])  # model dir
WORK = _o.environ.get('HS_WORK', _o.path.expanduser('~/hs-aerial-work')); _o.makedirs(WORK, exist_ok=True)
import sys, os, json, glob, math, time
sys.path.insert(0, AER)
import numpy as np, run_region as R, naip, detect
from pyproj import Transformer
detect.WATER_SCENE = True
os.chdir(REPO)
# usage: python3 refresh_cache.py [areas.json] [--year 2025] [--all]
#   areas.json: {"name": [lon0, lat0, lon1, lat1], ...}; default = the Dec 2026 Florida tarp areas.
#   Without --all, only 1 km chunks that already hold "air" points are cached (re-checking old points);
#   with --all every chunk in the boxes is cached (finding new pools; much slower: ~20 s per km2 on 2 CPUs).
BOX = {'portcharlotte': (-82.26, 26.95, -82.05, 27.06), 'puntagorda': (-82.10, 26.85, -81.95, 26.95),
       'fmbeach': (-81.99, 26.38, -81.86, 26.47), 'sanibel': (-82.20, 26.40, -82.00, 26.55),
       'pineisland': (-82.17, 26.55, -82.03, 26.72)}
_args = [a for a in _s.argv[1:] if not a.startswith('--') and not a.isdigit()]
if _args: BOX = {k: tuple(v) for k, v in json.load(open(_args[0])).items()}
YEAR = int(_s.argv[_s.argv.index('--year') + 1]) if '--year' in _s.argv else 2025
ALL = '--all' in _s.argv
os.makedirs(WORK + '/cache', exist_ok=True)
want = []
for n, b in BOX.items():
    chunks = [(round(float(lo), 4), round(float(la), 4), round(float(min(lo + R.CHUNK, b[2])), 4), round(float(min(la + R.CHUNK, b[3])), 4))
              for la in np.arange(b[1], b[3] - 1e-9, R.CHUNK) for lo in np.arange(b[0], b[2] - 1e-9, R.CHUNK)]
    air = []
    for f in glob.glob('docs/data/pools/*.json'):
        y, x = map(int, os.path.basename(f)[:-5].split('_'))
        if b[1] * 20 - 1 <= y <= b[3] * 20 and b[0] * 20 - 1 <= x <= b[2] * 20:
            air += [p for p in json.load(open(f)) if len(p) > 2 and p[2] == 'air' and b[0] <= p[1] < b[2] and b[1] <= p[0] < b[3]]
    want += [(n, b, c) for c in chunks if ALL or any(c[0] <= p[1] < c[2] and c[1] <= p[0] < c[3] for p in air)]
json.dump(want, open(WORK + '/cache/want.json', 'w'))
items = {}
for n, b, c in want:
    key = WORK + '/cache/' + '_'.join('%.4f' % v for v in c)
    if os.path.exists(key + '.json'): continue
    items.setdefault(n, naip.items(b, YEAR))
    big = (c[0] - R.MARGIN, c[1] - R.MARGIN, c[2] + R.MARGIN, c[3] + R.MARGIN); F = []; P = []; S = []
    for t in range(3):
        try:
            for a, tr, crs in R.mosaic(big, YEAR, items[n]):
                if (a[:3].max(0) == 0).mean() > 0.5: continue
                T = Transformer.from_crs(crs, 'EPSG:4326', always_xy=True)
                for cy, cx, f in detect.candidates(a):
                    x, y = tr * (cx + 0.5, cy + 0.5); lon, lat = T.transform(x, y)
                    if c[0] <= lon < c[2] and c[1] <= lat < c[3]:
                        P.append(f.pop('_patch')); S.append(f.pop('_scene')); f.update(lat=lat, lon=lon)
                        F.append({k: float(v) for k, v in f.items()})
            break
        except Exception as e: print('retry', c, e, flush=True); time.sleep(5); F, P, S = [], [], []
    np.savez_compressed(key + '.npz', p=np.array(P, np.uint8).reshape(-1, 4, 40, 40), s=np.array(S, np.float32).reshape(-1, 4))
    json.dump(F, open(key + '.json', 'w'))
print('cached', len(want))
