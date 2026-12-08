# Drop shade-cloth / nursery-cover false hits: no vegetation in the 6-25 m ring (< 3%) and dark ring NIR (< 75).
import sys, json
from concurrent.futures import ThreadPoolExecutor
from ringfeat import ring
wd = sys.argv[1]
P = [json.loads(l) for l in open(wd + '/ponds.jsonl')]
def f(p):
    for t in range(3):
        try: return ring(p)
        except Exception: pass
    return None
with ThreadPoolExecutor(8) as ex: R = list(ex.map(f, P))
keep, drop = [], []
for p, r in zip(P, R):
    (drop if r and r['veg'] < 0.03 and r['nir'] < 75 else keep).append(p)
import shutil; shutil.copy(wd + '/ponds.jsonl', wd + '/ponds_unfiltered.jsonl')
with open(wd + '/ponds.jsonl', 'w') as o:
    for p in keep: o.write(json.dumps(p) + '\n')
json.dump(drop, open(wd + '/dropped_shadecloth.json', 'w'))
print(len(P), 'ponds;', len(drop), 'dropped as shade cloth;', sum(r is None for r in R), 'could not be read (kept)')
