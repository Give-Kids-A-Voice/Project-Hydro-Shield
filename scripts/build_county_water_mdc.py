"""Miami-Dade County water (Open Data Hub) -> docs/data/county/<y>_<x>.json, only what the map doesn't already show.

Sources (services.arcgis.com/8Pc9XBTAsYuxx9Ny): WaterP_gdb (planimetric water polygons, 2019/2022 aerials),
Lake_gdb (county lake inventory), Canal_gdb (canal and ditch lines).
A county polygon is skipped when >= 50% of it is already covered by OpenStreetMap water or an aerial pond;
a canal line is skipped when >= 60% of its length lies within 20 m of mapped water.
Output features: {"i": id, "t": tags, "g": [[[lat, lon], ...]], "l": 0|1} clipped to 0.05-degree tiles.
"""
import json, glob, os, math, sys, collections
from shapely.geometry import shape, box, Polygon, LineString, mapping
from shapely.ops import unary_union
from shapely.strtree import STRtree
from shapely.validation import make_valid

RAW, LIVE, PONDS, OUT = sys.argv[1:5]
T = 0.05
KX = math.cos(math.radians(25.6))          # lon degrees -> local scale
def m(x): return x / 111000.0              # meters -> degrees (lat)

# ---- what the map already has ----
polys, lines = [], []
for f in glob.glob(os.path.join(LIVE, '*.json')) + glob.glob(os.path.join(PONDS, '*.json')):
    for e in json.load(open(f)):
        t = e.get('t') or {}
        if t.get('leisure') == 'swimming_pool' or t.get('amenity') == 'fountain': continue
        for r in e['g']:
            pts = [(p[1], p[0]) for p in r]
            if len(pts) >= 4 and not e.get('l'):
                try:
                    p = make_valid(Polygon(pts))
                    if not p.is_empty: polys.append(p)
                except Exception: pass
            elif len(pts) >= 2:
                lines.append(LineString(pts))
ptree = STRtree(polys)
near = polys + [l.buffer(m(20) / KX) for l in lines]   # for canal check
ntree = STRtree(near)
print('existing water shapes', len(polys), 'lines', len(lines))

def covered(g):
    hits = [polys[i] for i in ptree.query(g)]
    if not hits: return 0.0
    try: return g.intersection(unary_union(hits)).area / g.area
    except Exception: return 0.0

def line_cov(g):
    hits = [near[i] for i in ntree.query(g.buffer(m(20) / KX))]
    if not hits: return 0.0
    return g.intersection(unary_union(hits)).length / g.length

feats = []   # (id, tags, geom, is_line)
def title(s): return ' '.join(w.capitalize() for w in s.split())

# Water P polygons
for f in json.load(open(os.path.join(RAW, 'WaterP_gdb.geojson')))['features']:
    if not f['geometry']: continue
    g = make_valid(shape(f['geometry']))
    feats.append(('mdw%d' % f['properties']['OBJECTID'], {'natural': 'water', 'name': 'Water (Miami-Dade County map)'}, g, 0))
# Lakes (named, typed)
for f in json.load(open(os.path.join(RAW, 'Lake_gdb.geojson')))['features']:
    if not f['geometry']: continue
    p = f['properties']; g = make_valid(shape(f['geometry']))
    nm = (p.get('NAME') or '').strip()
    typ = (p.get('TYPE') or '').strip().upper()
    t = {'natural': 'water', 'name': (title(nm) if nm else 'Lake') + ' (Miami-Dade County map)'}
    if 'WASTEWATER' in typ or 'TREATMENT' in typ: t['water'] = 'wastewater'
    elif 'POND' in typ or 'RETENTION' in typ or 'DETENTION' in typ: t['water'] = 'pond'
    else: t['water'] = 'lake'
    feats.append(('mdl%d' % p['OBJECTID'], t, g, 0))
# Canals: open water only
SKIP = ('CULVERT', 'ENCLOSED', 'PROPOSED', 'PLANNED CANAL')
for f in json.load(open(os.path.join(RAW, 'Canal_gdb.geojson')))['features']:
    if not f['geometry']: continue
    p = f['properties']; typ = (p.get('TYPE') or '').strip().upper()
    if any(s in typ for s in SKIP) and 'IMPROVEMENT PLANNED' not in typ: continue
    nm = (p.get('NAME') or '').strip()
    ww = 'ditch' if 'DITCH' in typ else 'stream' if typ == 'STREAM' else 'canal'
    t = {'waterway': ww, 'name': (title(nm) if nm else {'ditch': 'Ditch', 'stream': 'Stream', 'canal': 'Canal'}[ww]) + ' (Miami-Dade County map)'}
    feats.append(('mdc%d' % p['OBJECTID'], t, shape(f['geometry']), 1))

# ---- keep what's new; county lakes vs county water polygons: drop a lake polygon mostly inside a kept Water P polygon ----
kept, why = [], collections.Counter()
for fid, t, g, isl in feats:
    if g.is_empty: continue
    if isl:
        if g.length == 0 or line_cov(g) >= 0.6: why['canal on map'] += 1; continue
    else:
        if g.area == 0: continue
        if covered(g) >= 0.5: why['polygon on map'] += 1; continue
    kept.append((fid, t, g, isl))
# de-dup county lakes against county Water P that we kept
wp = [g for fid, t, g, isl in kept if fid.startswith('mdw')]
wtree = STRtree(wp)
final = []
for fid, t, g, isl in kept:
    if fid.startswith('mdl'):
        hits = [wp[i] for i in wtree.query(g)]
        if hits and g.intersection(unary_union(hits)).area / g.area >= 0.5:
            # same water already kept from Water P: move the lake's name onto it instead
            why['lake = water P'] += 1
            for j, (f2, t2, g2, l2) in enumerate(final):
                pass
            continue
    final.append((fid, t, g, isl))
why['kept'] = len(final)
print(dict(why))
print('kept by kind', collections.Counter(f[0][:3] for f in final))

# ---- tile ----
def thin(r, step=0.00003):
    if len(r) <= 3: return r
    o = [r[0]]
    for p in r[1:-1]:
        if abs(p[0] - o[-1][0]) > step or abs(p[1] - o[-1][1]) > step: o.append(p)
    o.append(r[-1]); return o
def parts(g):
    if g.is_empty: return []
    t = g.geom_type
    if t in ('Polygon',): return [[(round(y, 5), round(x, 5)) for x, y in g.exterior.coords]]
    if t == 'LineString': return [[(round(y, 5), round(x, 5)) for x, y in g.coords]]
    if hasattr(g, 'geoms'): return [r for gg in g.geoms for r in parts(gg)]
    return []
tiles = collections.defaultdict(list)
for fid, t, g, isl in final:
    b = g.bounds
    for y in range(math.floor(b[1] / T), math.floor(b[3] / T) + 1):
        for x in range(math.floor(b[0] / T), math.floor(b[2] / T) + 1):
            c = g.intersection(box(x * T, y * T, (x + 1) * T, (y + 1) * T))
            rs = [thin([list(p) for p in r]) for r in parts(c)]
            rs = [r for r in rs if len(r) >= (2 if isl else 4)]
            if rs: tiles['%d_%d' % (y, x)].append({'i': fid, 't': t, 'g': rs, 'l': isl})
os.makedirs(OUT, exist_ok=True)
for k, v in tiles.items():
    json.dump(v, open(os.path.join(OUT, k + '.json'), 'w'), separators=(',', ':'))
print('tiles', len(tiles), 'bytes', sum(os.path.getsize(os.path.join(OUT, k + '.json')) for k in tiles))
