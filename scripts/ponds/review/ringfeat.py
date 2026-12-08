# Context around each pond: share of vegetation (NDVI > 0.15) in a 6-25 m ring around the outline, plus ring NIR.
import sys, json, math, numpy as np
sys.path.insert(0, __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), '..', '..', 'aerial')); sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import naip
from pyproj import Transformer
from rasterio.features import rasterize
from shapely.geometry import Polygon
from scipy import ndimage
def ring(p, year=2025):
    o = p[4]; las = [q[0] for q in o]; los = [q[1] for q in o]; m = 30 / 111000
    bb = (min(los) - m, min(las) - m, max(los) + m, max(las) + m)
    fs = naip.items(bb, year)
    if not fs: return None
    a, tr, crs, res = naip.read(fs[0], bb)
    if a.shape[0] < 4 or a.size == 0: return None
    T = Transformer.from_crs(4326, crs, always_xy=True)
    pg = Polygon([T.transform(q[1], q[0]) for q in o])
    inside = rasterize([pg], out_shape=a.shape[1:], transform=tr).astype(bool)
    if not inside.any(): return None
    px = abs(tr.a); d1 = ndimage.binary_dilation(inside, iterations=max(1, int(6 / px))); d2 = ndimage.binary_dilation(inside, iterations=max(2, int(25 / px)))
    rg = d2 & ~d1
    R, N = a[0].astype(float), a[3].astype(float)
    nd = (N - R) / (N + R + 1e-6)
    return dict(veg=float((nd[rg] > 0.15).mean()), nir=float(N[rg].mean()), ndvi=float(nd[rg].mean()))
if __name__ == '__main__':
    import random
    P = [json.loads(l) for l in open(sys.argv[1])]; random.seed(7); pick = random.sample(P, min(48, len(P)))
    for i, p in enumerate(pick):
        r = ring(p); print(i, {k: round(v, 2) for k, v in r.items()} if r else None, flush=True)
