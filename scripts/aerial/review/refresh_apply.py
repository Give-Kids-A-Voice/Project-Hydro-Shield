# Update policy for re-checked areas (model_fl5 scores from cache):
#   keep a 2023 air point if a 2025 candidate within 12 m scores >= KEEP (the pool is still there);
#   drop it otherwise (tarp gone, house demolished, no water seen in 2025);
#   add new 2025 detections scoring >= ADD that are > 15 m from kept points (and pass the usual county/OSM checks).
# Writes into docs/data/pools when --write. Prints counts.
import os as _o, sys as _s
REPO = _o.path.abspath(_o.path.join(_o.path.dirname(_o.path.abspath(__file__)), '..', '..', '..'))
AER = _o.path.join(REPO, 'scripts', 'aerial')
if len(_s.argv) > 1 and _o.path.isdir(_s.argv[1]): _s.argv[1] = _o.path.abspath(_s.argv[1])  # model dir
WORK = _o.environ.get('HS_WORK', _o.path.expanduser('~/hs-aerial-work')); _o.makedirs(WORK, exist_ok=True)
import sys, os, json, pickle, math, glob, numpy as np
sys.path.insert(0, AER)
import run_region as R
os.chdir(REPO)
md, KEEP, ADD = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]); write = '--write' in sys.argv
SC = pickle.load(open(WORK + '/scores_' + os.path.basename(md.rstrip('/')) + '.pkl', 'rb'))
want = json.load(open(WORK + '/cache/want.json'))
HAND = json.load(open(WORK + '/hand.json')) if os.path.exists(WORK + '/hand.json') else {'keep': [], 'drop': [], 'reject_add': []}
near = lambda a, b, r: math.hypot((a[0] - b[0]) * 110574, (a[1] - b[1]) * 99000) < r
stats = dict(kept=0, dropped=0, added=0)
for n, b, c in want:
    key = WORK + '/cache/' + '_'.join('%.4f' % v for v in c); c = tuple(c)
    F = json.load(open(key + '.json')); p = SC.get(key, np.zeros(0))
    cand = [(f['lat'], f['lon'], float(s)) for f, s in zip(F, p)]
    old = []
    for t in glob.glob('docs/data/pools/*.json'):
        y, x = map(int, os.path.basename(t)[:-5].split('_'))
        if math.floor(c[1] * 20) <= y <= math.floor(c[3] * 20) and math.floor(c[0] * 20) <= x <= math.floor(c[2] * 20):
            old += [e for e in json.load(open(t)) if len(e) > 2 and e[2] == 'air' and c[0] <= e[1] < c[2] and c[1] <= e[0] < c[3]]
    kept = []
    for e in old:
        ok = any(near(e, q, 12) and q[2] >= KEEP for q in cand)
        if any(near(e, h, 3) for h in HAND['keep']): ok = True
        if any(near(e, h, 3) for h in HAND['drop']): ok = False
        if ok: kept.append([e[0], e[1], 1.0])
    stats['kept'] += len(kept); stats['dropped'] += len(old) - len(kept)
    new = R.merge([list(q) for q in cand if q[2] >= ADD])
    new = [q for q in new if not any(near(q, k, 15) for k in kept) and not any(near(q, h, 6) for h in HAND['reject_add'])]
    if write:
        r = R.write_tiles('docs/data/pools', c, kept + new); stats['added'] += r[0] - len(kept)
print(stats)
