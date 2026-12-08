"""Small helpers for reading the live site's water tiles (used by build_ds.mapped_polys)."""
import json, gzip, time, urllib.request, functools
B = 'https://hydroshield.givekidsavoice.org/data/'

@functools.lru_cache(maxsize=4096)
def get(url):
    """JSON from url (gzip handled); None on 404."""
    for t in range(3):
        try:
            with urllib.request.urlopen(url, timeout=60) as r: b = r.read()
            if b[:2] == b'\x1f\x8b': b = gzip.decompress(b)
            return json.loads(b)
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            if t == 2: raise
        except Exception:
            if t == 2: raise
        time.sleep(2 * (t + 1))

def undelta(d):
    o, y, x = [], 0, 0
    for i in range(0, len(d), 2):
        y += d[i]; x += d[i + 1]; o.append([y / 1e5, x / 1e5])
    return o
