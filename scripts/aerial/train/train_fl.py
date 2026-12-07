# Florida model (model_fl/). usage: python3 train_fl.py <out_dir>   (candidates in cand/ from run_area.py with WATER_SCENE=1)
# Train GBM + 3 CNNs on the CA training windows plus the Florida 2025 (Lee) training windows.
# Labels: strongest candidate in each pool-flagged parcel = pool, other candidates outside pool parcels = not pool,
# then hand corrections from overrides.json ({"area:index": 0|1}) made by looking at the image crops.
import sys, os, json, pickle, numpy as np, torch
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..')); sys.path.insert(0, HERE); os.chdir(HERE)
from sklearn.ensemble import HistGradientBoostingClassifier
from shapely.strtree import STRtree
import peval, detect, evalm, cnn
from areas import AREAS
out = sys.argv[1]; FE = detect.FEATS
OV = json.load(open('hand_labels.json')) if os.path.exists('hand_labels.json') else {}
detect.WATER_SCENE = True
def load_label(n):
    d = json.load(open(f'cand/{n}.json'))
    for f in d['cands']: detect.add_ratios(f)
    return [], d['cands'], [], None
SEED = None
def seed_scores(X, PX):
    global SEED
    if SEED is None:
        import pickle as pk
        g = pk.load(open(os.environ.get('SEED_MODEL', '../model_fl') + '/gbm.pkl', 'rb')); ns = []
        for k in range(3):
            q = cnn.Net(); q.load_state_dict(torch.load(os.environ.get('SEED_MODEL', '../model_fl') + f'/cnn{k}.pt')); q.eval(); ns.append(q)
        SEED = (g, ns)
    g, ns = SEED
    return (g.predict_proba(X)[:, 1] + np.mean([cnn.predict(q, PX) for q in ns], 0)) / 2
def point_labels(n, C, X, PX, ll):
    """County pool points are parcel centroids: the best-scoring candidate (seed model) within 35 m of one is the pool;
    candidates more than 60 m from every county point are not pools; the rest are left out."""
    import gt
    pts = [(a, b) for a, b, k in gt.load(AREAS[n][1], ('county', 'spa'))]
    p0 = seed_scores(X, PX); y = np.zeros(len(C), int); use = np.ones(len(C), bool)
    if not pts: return y, use
    from scipy.spatial import cKDTree
    lat0 = pts[0][0]; T = cKDTree(evalm.xy(pts, lat0)); Q = evalm.xy(ll, lat0)
    d, _ = T.query(Q); use[d <= 60] = False
    for nb in cKDTree(Q).query_ball_point(evalm.xy(pts, lat0), 35):
        if nb:
            i = max(nb, key=lambda j: p0[j])
            if p0[i] >= 0.3: y[i] = 1; use[i] = True
    return y, use
def labels(n):
    if AREAS[n][3] == 'ptrain':
        d = json.load(open(f'cand/{n}.json')); C = d['cands']
        for f in C: detect.add_ratios(f)
        X = np.array([[f[k] for k in FE] for f in C]); ll = [(f['lat'], f['lon']) for f in C]
        z = np.load(f'cand/{n}_patches.npz'); PX = cnn.prep(z['p'], z['s'])
        y, use = point_labels(n, C, X, PX, ll); hand = np.zeros(len(C), bool)
        A = X[:, FE.index('area_m2')]; cf = X[:, FE.index('core_frac')]; use[(y == 0) & (A >= 100) & (cf >= 0.4)] = False
        for la, lo, v in OV.get(n, []):
            dd = [abs(a - la) * 110574 + abs(b - lo) * 99000 for a, b in ll]; i = int(np.argmin(dd))
            if dd[i] < 4: y[i] = v; use[i] = True; hand[i] = True
        return X, PX, y, ll, use, hand
    P, C, osm, inner = load_label(n) if AREAS[n][3] == 'label' else peval.load(n); tree = STRtree(P)
    X = np.array([[f[k] for k in FE] for f in C]); ll = [(f['lat'], f['lon']) for f in C]
    z = np.load(f'cand/{n}_patches.npz'); PX = cnn.prep(z['p'], z['s'])
    w = [peval.which_pool(P, tree, la, lo) for la, lo in ll]
    nosm = evalm.near(ll, osm, 15) if osm else np.zeros(len(C), bool)
    strength = X[:, FE.index('core_frac')] * X[:, FE.index('area_m2')]; best = {}
    for i, q in enumerate(w):
        if q is not None and (q not in best or strength[i] > strength[best[q]]): best[q] = i
    y = np.zeros(len(C), int); use = np.ones(len(C), bool)
    for i, q in enumerate(w):
        if q is not None: y[i] = int(best[q] == i); use[i] = best[q] == i
    y[nosm] = 1; use[nosm] = True
    if AREAS[n][3] == 'label': use[:] = False  # only hand labels count here
    if n.startswith('fl_'):  # large pool-coloured blobs outside pool parcels are often unflagged condo/HOA pools: not trusted as negatives
        A = X[:, FE.index('area_m2')]; cf = X[:, FE.index('core_frac')]
        use[(y == 0) & (A >= 100) & (cf >= 0.4)] = False
    hand = np.zeros(len(C), bool)
    for la, lo, v in OV.get(n, []):  # hand labels: nearest candidate within 4 m
        d = [abs(a - la) * 110574 + abs(b - lo) * 99000 for a, b in ll]; i = int(np.argmin(d))
        if d[i] < 4: y[i] = v; use[i] = True; hand[i] = True
    return X, PX, y, ll, use, hand
train = [n for n, v in AREAS.items() if v[3] in ('train', 'ptrain') or (v[3] == 'label' and n in OV)]
L = {n: labels(n) for n in train}
# hand labels (checked by eye) count 8x
REP = {n: np.where(L[n][5], 8, 1)[L[n][4]] for n in train}
cat = lambda k: np.concatenate([np.repeat(L[n][k][L[n][4]], REP[n], axis=0) for n in train])
Xtr, Ptr, ytr = cat(0), cat(1), cat(2)
print('train', len(ytr), 'pos', ytr.sum(), flush=True)
gbm = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=20, l2_regularization=1.0, random_state=0).fit(Xtr, ytr)
pickle.dump(gbm, open(f'{out}/gbm.pkl', 'wb'))
for sd in (0, 1, 2): torch.save(cnn.fit(Ptr, ytr, seed=sd).state_dict(), f'{out}/cnn{sd}.pt')
# out-of-sample check on training windows is not meaningful; scores for review of label noise:
S = {}
m = [cnn.Net() for _ in range(3)]
for k in range(3): m[k].load_state_dict(torch.load(f'{out}/cnn{k}.pt')); m[k].eval()
for n in train:
    X, PX, y, ll, use, hand = L[n]
    S[n] = dict(p=(gbm.predict_proba(X)[:, 1] + np.mean([cnn.predict(q, PX) for q in m], 0)) / 2, y=y, use=use, ll=ll)
pickle.dump(S, open(f'{out}/trainscores.pkl', 'wb'))
print('done')
