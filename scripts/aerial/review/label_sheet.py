# Score hand-label windows with a model; crop sheets of detections (p>=0.5) that are NOT within 60 m of a county record
import os as _o, sys as _s
REPO = _o.path.abspath(_o.path.join(_o.path.dirname(_o.path.abspath(__file__)), '..', '..', '..'))
AER = _o.path.join(REPO, 'scripts', 'aerial')
if len(_s.argv) > 1 and _o.path.isdir(_s.argv[1]): _s.argv[1] = _o.path.abspath(_s.argv[1])  # model dir
WORK = _o.environ.get('HS_WORK', _o.path.expanduser('~/hs-aerial-work')); _o.makedirs(WORK, exist_ok=True)
import sys, os, json, pickle, numpy as np, torch, math
sys.path.insert(0, AER); sys.path.insert(0, _o.path.join(AER, 'train'))
os.chdir(_o.path.join(AER, 'train'))
import detect, cnn, gt, sheet, evalm
from train_merge import merge
from areas import AREAS
md = sys.argv[1]; gbm = pickle.load(open(f'{md}/gbm.pkl', 'rb')); nets = []
for k in range(3):
    m = cnn.Net(); m.load_state_dict(torch.load(f'{md}/cnn{k}.pt')); m.eval(); nets.append(m)
todo = []
ONLY_SKIP = set(os.environ.get('SKIPW', '').split(','))
for n, v in AREAS.items():
    if v[3] != 'label' or n in ONLY_SKIP: continue
    C = json.load(open(f'cand/{n}.json'))['cands']
    for f in C: detect.add_ratios(f)
    X = np.array([[f[k] for k in detect.FEATS] for f in C]); z = np.load(f'cand/{n}_patches.npz')
    p = (gbm.predict_proba(X)[:, 1] + np.mean([cnn.predict(q, cnn.prep(z['p'], z['s'])) for q in nets], 0)) / 2
    ll = [(f['lat'], f['lon']) for f in C]; county = [(a, b) for a, b, k in gt.load(v[1], ('county', 'spa'))]
    nearc = evalm.near(ll, county, 60) if county else np.zeros(len(ll), bool)
    idx = [i for i in np.argsort(-p) if p[i] >= 0.5 and not nearc[i]]
    keep = merge([ll[i] for i in idx], p[idx]); ks = set(keep)
    for i in idx:
        if ll[i] in ks: todo.append((n, ll[i][0], ll[i][1], float(p[i])))
print(len(todo), 'to label')
json.dump(todo, open(WORK + '/tolabel.json', 'w'))
for s in range(0, len(todo), 30):
    part = todo[s:s + 30]
    sheet.crops([(a, b) for _, a, b, _ in part], 2025, labels=[f'{s + k} {q:.2f}' for k, (_, _, _, q) in enumerate(part)]).save(f'{WORK}/lab_{s // 30}.png')
