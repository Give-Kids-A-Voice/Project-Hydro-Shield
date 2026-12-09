"""python3 pond_write.py <workdir> [sheet indices to drop...]
Drops the given ponds (indices on psheet.py's sheet: random.seed(7) sample), then writes the rest into
docs/data/ponds/<y>_<x>.json (0.05-degree tiles keyed by the pond centre) as {"i": id, "g": [ring]} with ring
[[lat, lon], ...]. A pond already in a tile (same id) is replaced, so re-running an area doesn't duplicate."""
import sys, os, json, math, random
wd = sys.argv[1]; ALL = '--all' in sys.argv; drop = {int(x) for x in sys.argv[2:] if x != '--all'}  # --all: indices are file order (psheet.py --all)
P = [json.loads(l) for l in open(wd + '/ponds.jsonl')]
random.seed(7); pick = list(P) if ALL else random.sample(P, min(48, len(P)))
bad = {(pick[i][0], pick[i][1]) for i in drop}
P = [p for p in P if (p[0], p[1]) not in bad]
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'docs', 'data', 'ponds'); os.makedirs(D, exist_ok=True)
# Skip ponds already in the layer from an earlier run (possibly another photo year: the centre shifts a little).
def _near_existing(p):
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            f = f'{D}/{math.floor(p[0] * 20) + dy}_{math.floor(p[1] * 20) + dx}.json'
            if not os.path.exists(f): continue
            for x in json.load(open(f)):
                r = x['g'][0]; cy = sum(q[0] for q in r) / len(r); cx = sum(q[1] for q in r) / len(r)
                if x['i'] != f'ap{round(p[0] * 1e5)}_{round(p[1] * 1e5)}' and math.hypot((cy - p[0]) * 110574, (cx - p[1]) * 99000) < 25: return True
    return False
dup = [p for p in P if _near_existing(p)]; P = [p for p in P if not _near_existing(p)]
print(f'{len(dup)} already in the layer from an earlier run')
by = {}
for p in P:
    k = f'{math.floor(p[0] * 20)}_{math.floor(p[1] * 20)}'
    by.setdefault(k, []).append({'i': f'ap{round(p[0] * 1e5)}_{round(p[1] * 1e5)}', 'g': [p[4]]})
n = 0
for k, fs in by.items():
    f = f'{D}/{k}.json'; old = json.load(open(f)) if os.path.exists(f) else []
    ids = {x['i'] for x in fs}; old = [x for x in old if x['i'] not in ids]
    json.dump(old + fs, open(f, 'w'), separators=(',', ':')); n += len(fs)
open(wd + '/WRITTEN', 'w').write(str(n))
print(f'{wd}: wrote {n} ponds into {len(by)} tiles ({len(bad)} dropped in review)')
