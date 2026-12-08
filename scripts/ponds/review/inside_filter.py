# Drop new ponds whose centre lies inside mapped water once clipped lake pieces are closed (a big lake is cut into
# per-tile pieces whose rings may not be closed; the scan then treated them as lines and kept dark patches inside).
import sys, json, math
sys.path.insert(0, __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), '..'))
from near import get, undelta, B
from shapely.geometry import Polygon, Point
from shapely.strtree import STRtree
wd = sys.argv[1]; P = [json.loads(l) for l in open(wd + '/ponds.jsonl')]
cache = {}
def polys(k):
    if k in cache: return cache[k]
    y, x = map(int, k.split('_')); out = []
    feats = [f['g'] for f in (get(B + f'water/{k}.json') or [])]
    j = get(B + f'water2/{math.floor(y / 4)}_{math.floor(x / 4)}.json.gz') or {}
    feats += [[undelta(r) for r in f['d']] for f in j.get(k, [])]
    for gg in feats:
        for r in gg:
            if len(r) >= 3:
                try:
                    pg = Polygon([(q[1], q[0]) for q in r]).buffer(0)
                    if pg.area > 0: out.append(pg)
                except Exception: pass
    cache[k] = (out, STRtree(out) if out else None); return cache[k]
keep, drop = [], []
for p in P:
    k = f'{math.floor(p[0] * 20)}_{math.floor(p[1] * 20)}'; ps, t = polys(k); pt = Point(p[1], p[0])
    hit = t is not None and any(ps[i].contains(pt) for i in t.query(pt))
    (drop if hit else keep).append(p)
with open(wd + '/ponds.jsonl', 'w') as o:
    for p in keep: o.write(json.dumps(p) + '\n')
json.dump(drop, open(wd + '/dropped_inside_mapped.json', 'w'))
print(len(P), 'ponds;', len(drop), 'dropped: inside mapped water')
