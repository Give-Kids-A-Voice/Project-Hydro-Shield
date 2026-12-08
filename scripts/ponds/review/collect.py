# python3 collect.py <out_dir> [artifact_dir]: merge pond-scan artifacts (gh run download), drop ponds already published.
# Merge scan artifacts, drop ponds already in the published layer (centre within 25 m), write <out>/ponds.jsonl
import sys, os, json, glob, math
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
D = __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), '..', '..', '..', 'docs', 'data', 'ponds')
ex = {}
for f in glob.glob(D + '/*.json'):
    for x in json.load(open(f)):
        r = x['g'][0]; cy = sum(q[0] for q in r) / len(r); cx = sum(q[1] for q in r) / len(r)
        ex.setdefault((math.floor(cy * 200), math.floor(cx * 200)), []).append((cy, cx))
def dup(p):
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            for cy, cx in ex.get((math.floor(p[0] * 200) + dy, math.floor(p[1] * 200) + dx), []):
                if math.hypot((cy - p[0]) * 110574, (cx - p[1]) * 99000) < 25: return True
    return False
P = [json.loads(l) for f in sorted(glob.glob(sys.argv[2] + '/pond-scan-*/*.jsonl' if len(sys.argv) > 2 else 'scan/pond-scan-*/*.jsonl')) for l in open(f)]
seen = set(); new = []
for p in P:
    k = (round(p[0], 4), round(p[1], 4))
    if k in seen or dup(p): continue
    seen.add(k); new.append(p)
with open(out + '/ponds.jsonl', 'w') as o:
    for p in new: o.write(json.dumps(p) + '\n')
print(len(P), 'found;', len(P) - len(new), 'already published or duplicate;', len(new), 'new')
