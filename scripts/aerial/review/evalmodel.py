# python3 evalmodel.py <model_dir> [thr]  -> precision/recall per test window, CA/AZ/TX and FL pooled separately
import os as _o, sys as _s
REPO = _o.path.abspath(_o.path.join(_o.path.dirname(_o.path.abspath(__file__)), '..', '..', '..'))
AER = _o.path.join(REPO, 'scripts', 'aerial')
if len(_s.argv) > 1 and _o.path.isdir(_s.argv[1]): _s.argv[1] = _o.path.abspath(_s.argv[1])  # model dir
WORK = _o.environ.get('HS_WORK', _o.path.expanduser('~/hs-aerial-work')); _o.makedirs(WORK, exist_ok=True)
import sys, os, json, pickle, numpy as np, torch
sys.path.insert(0, AER); sys.path.insert(0, _o.path.join(AER, 'train'))
os.chdir(_o.path.join(AER, 'train'))
import peval, detect, cnn
from train_merge import merge
from areas import AREAS
md = sys.argv[1]; thrs = [float(t) for t in (sys.argv[2] if len(sys.argv) > 2 else '0.7').split(',')]
SKIP = {'rv_corona', 'rv_palmdesert', 'pasadena', 'fl_capecoral_se23'}
gbm = pickle.load(open(f'{md}/gbm.pkl', 'rb')); nets = []
for k in range(3):
    m = cnn.Net(); m.load_state_dict(torch.load(f'{md}/cnn{k}.pt')); m.eval(); nets.append(m)
res = {t: {} for t in thrs}
for n, (s, bb, y, role) in AREAS.items():
    if role != 'test' or n in SKIP: continue
    D = peval.load(n); C = D[1]
    X = np.array([[f[k] for k in detect.FEATS] for f in C]); z = np.load(f'cand/{n}_patches.npz'); PX = cnn.prep(z['p'], z['s'])
    p = (gbm.predict_proba(X)[:, 1] + np.mean([cnn.predict(m, PX) for m in nets], 0)) / 2
    ll = [(f['lat'], f['lon']) for f in C]
    for t in thrs:
        idx = np.nonzero(p >= t)[0]; idx = idx[np.argsort(-p[idx])]
        res[t][n] = peval.evaluate(n, merge([ll[i] for i in idx], p[idx]), D)
import gt, evalm
for n, (s_, bb, y_, role) in AREAS.items():
    if role != 'ptest' or not os.path.exists(f'cand/{n}.json'): continue
    C = json.load(open(f'cand/{n}.json'))['cands']
    for f in C: detect.add_ratios(f)
    X = np.array([[f[k] for k in detect.FEATS] for f in C]); z = np.load(f'cand/{n}_patches.npz'); PX = cnn.prep(z['p'], z['s'])
    p = (gbm.predict_proba(X)[:, 1] + np.mean([cnn.predict(m, PX) for m in nets], 0)) / 2
    ll = [(f['lat'], f['lon']) for f in C]; pts = [(a, b) for a, b, k in gt.load(bb, ('county', 'spa'))]
    for t in thrs:
        idx = np.nonzero(p >= t)[0]; idx = idx[np.argsort(-p[idx])]; det = merge([ll[i] for i in idx], p[idx])
        r = evalm.score(det, pts, [], 35); ch = evalm.score(det, pts, [], 35, shift_m=250)
        print(f"{md.split('/')[-1]} thr{t} {n} (county points, 35 m): P {r['prec']:.3f} R {r['rec']:.3f} chance {ch['prec']:.2f} n{r['n_det']} gt{r['n_gt']}", flush=True)
for t in thrs:
    for grp in ('fl', 'other'):
        tot = [0, 0, 0, 0]; line = []
        for n, r in res[t].items():
            if (n.startswith('fl_')) != (grp == 'fl'): continue
            tot = [tot[0] + r['n_det'], tot[1] + r['tp'], tot[2] + r['n_gt'], tot[3] + r['found']]
            line.append(f"{n.replace('fl_','')[:10]} {r['prec']:.2f}/{r['rec']:.2f}(ch{r['chance']:.2f}) n{r['n_det']}")
        print(f"{md.split('/')[-1]} thr{t} {grp}: P {tot[1]/max(tot[0],1):.3f} R {tot[3]/max(tot[2],1):.3f} | " + '  '.join(line), flush=True)
