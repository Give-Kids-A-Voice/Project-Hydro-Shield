# Re-score cached candidates (refresh_cache.py) with a model and (with --write) replace air points in those chunks.
# usage: python3 tarp_score.py <model_dir> <thr> [--write]
import os as _o, sys as _s
REPO = _o.path.abspath(_o.path.join(_o.path.dirname(_o.path.abspath(__file__)), '..', '..', '..'))
AER = _o.path.join(REPO, 'scripts', 'aerial')
if len(_s.argv) > 1 and _o.path.isdir(_s.argv[1]): _s.argv[1] = _o.path.abspath(_s.argv[1])  # model dir
WORK = _o.environ.get('HS_WORK', _o.path.expanduser('~/hs-aerial-work')); _o.makedirs(WORK, exist_ok=True)
import sys, os, json, pickle, numpy as np, torch
sys.path.insert(0, AER)
import run_region as R, detect, cnn
os.chdir(REPO)
md, thr = sys.argv[1], float(sys.argv[2]); write = '--write' in sys.argv
gbm = pickle.load(open(md + '/gbm.pkl', 'rb')); nets = []
for k in range(3):
    m = cnn.Net(); m.load_state_dict(torch.load(f'{md}/cnn{k}.pt')); m.eval(); nets.append(m)
want = json.load(open(WORK + '/cache/want.json')); by = {}
sc_path = WORK + '/scores_' + os.path.basename(md.rstrip('/')) + '.pkl'; SC = pickle.load(open(sc_path, 'rb')) if os.path.exists(sc_path) else {}
for n, b, c in want:
    key = WORK + '/cache/' + '_'.join('%.4f' % v for v in c)
    F = json.load(open(key + '.json')); z = np.load(key + '.npz'); det = []
    if F:
        for f in F: detect.add_ratios(f)
        X = np.array([[f[k] for k in detect.FEATS] for f in F])
        if key not in SC: SC[key] = (gbm.predict_proba(X)[:, 1] + np.mean([cnn.predict(q, cnn.prep(z['p'], z['s'])) for q in nets], 0)) / 2
        p = SC[key]
        det = [[round(f['lat'], 6), round(f['lon'], 6), round(float(s), 3)] for f, s in zip(F, p) if s >= thr]
    by.setdefault(n, []).append((tuple(c), det))
pickle.dump(SC, open(sc_path, 'wb'))
tot = [0, 0, 0]
for n, L in by.items():
    allm = R.merge([d for _, ds in L for d in ds])
    if write:
        for c, _ in L:
            r = R.write_tiles('docs/data/pools', c, [d for d in allm if c[0] <= d[1] < c[2] and c[1] <= d[0] < c[3]])
            tot = [x + y for x, y in zip(tot, r)]
    print(n, len(allm), 'detections', flush=True)
print('wrote', tot[0], 'air; near county skipped', tot[2])
