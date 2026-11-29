"""Builds assets/gotthard.js and assets/gotthard_osm.js: the Tremola, the old cobbled road over the Gotthard Pass,
ridden from Airolo up its hairpins to the top of the pass.

Route: OpenStreetMap. Airolo to the foot of the Tremola from the OSM bicycle router; the Tremola itself (road 561)
  from its mapped ways, so the router can't send it up the new road instead.
Heights: swisstopo swissALTI3D (2 m), free geodata of the Swiss Confederation. Road profile sampled at 2 m;
  surrounding terrain at 10 m.
Woods, trees, walls, scree and lakes, and the road surface (asphalt, concrete or granite setts): OpenStreetMap (Overpass).
Run from the project folder:  python3 tools/build_gotthard.py   (about 120 MB of terrain tiles are cached in tools/.cache)
"""
import array, base64, json, math, os, struct, sys, time, urllib.request, urllib.parse, urllib.error
from concurrent.futures import ThreadPoolExecutor

CACHE = sys.argv[1] if len(sys.argv) > 1 else 'tools/.cache'
os.makedirs(CACHE, exist_ok=True)
UA = {'User-Agent': 'golden-hour-ride-poc'}
AIROLO = (46.52830, 8.61160)          # on the main street, a little before the station
STATION = (46.52857, 8.60850)         # Airolo station, 1142 m: the climb is measured from here
RIDE_SECONDS, RIDE_WATTS = 3600, 220  # the ride starts where the top is an hour away at the ride's default power
TREMOLA_FOOT = (46.5354331, 8.5849561)
RUNOUT = 700                          # road kept past the top, so the view ahead never runs out of road
STAC = 'https://data.geo.admin.ch/api/stac/v0.9/collections/ch.swisstopo.swissalti3d/items'
OVERPASS = 'https://overpass-api.de/api/interpreter'

def get(url, name, data=None):
    path = os.path.join(CACHE, name)
    if not os.path.exists(path):
        for attempt in range(6):
            try:
                req = urllib.request.Request(url, data=data, headers=UA)
                body = urllib.request.urlopen(req, timeout=240).read(); break
            except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as ex:
                if attempt == 5: raise
                print('  retry', name, ex); time.sleep(5 + attempt * 10)
        open(path, 'wb').write(body)
    return open(path, 'rb').read()

# ---- Swiss grid (LV95) from WGS84 and back: swisstopo's approximate formulas, good to about a metre
def to_lv95(lat, lon):
    p, l = (lat * 3600 - 169028.66) / 10000, (lon * 3600 - 26782.5) / 10000
    E = 2600072.37 + 211455.93 * l - 10938.51 * l * p - 0.36 * l * p * p - 44.54 * l ** 3
    N = 1200147.07 + 308807.95 * p + 3745.25 * l * l + 76.63 * p * p - 194.56 * l * l * p + 119.79 * p ** 3
    return E, N

def to_wgs(E, N):
    y, x = (E - 2600000) / 1e6, (N - 1200000) / 1e6
    lon = 2.6779094 + 4.728982 * y + 0.791484 * y * x + 0.1306 * y * x * x - 0.0436 * y ** 3
    lat = 16.9023892 + 3.238272 * x - 0.270978 * y * y - 0.002528 * x * x - 0.0447 * y * y * x - 0.0140 * x ** 3
    return lat * 100 / 36, lon * 100 / 36

# ---- swissALTI3D tiles: 1 km square GeoTIFFs, float32, tiled and LZW-compressed
def lzw(data):
    data = data + b'\0\0\0'; out = bytearray(); table = [bytes([i]) for i in range(256)] + [b'', b'']
    pos, width, prev, end = 0, 9, None, (len(data) - 3) * 8
    while pos + width <= end:
        b = pos >> 3; code = (int.from_bytes(data[b:b + 3], 'big') >> (24 - (pos & 7) - width)) & ((1 << width) - 1); pos += width
        if code == 256: del table[258:]; width = 9; prev = None; continue
        if code == 257: break
        if prev is None: entry = table[code]
        else:
            entry = table[code] if code < len(table) else prev + prev[:1]
            table.append(prev + entry[:1])
            if len(table) >= (1 << width) - 1 and width < 12: width += 1
        out += entry; prev = entry
    return bytes(out)

def read_tile(buf):
    f = '<' if buf[:2] == b'II' else '>'
    u16 = lambda o: struct.unpack_from(f + 'H', buf, o)[0]; u32 = lambda o: struct.unpack_from(f + 'I', buf, o)[0]
    ifd = u32(4); tags = {}
    for i in range(u16(ifd)):
        o = ifd + 2 + i * 12; tag, typ, count = u16(o), u16(o + 2), u32(o + 4); size = {3: 2, 4: 4, 16: 8}.get(typ, 4)
        at = o + 8 if count * size <= 4 else u32(o + 8)
        tags[tag] = [u16(at + k * 2) if size == 2 else u32(at + k * 4) for k in range(min(count, 4096))]
    w, h, tw, th = tags[256][0], tags[257][0], tags[322][0], tags[323][0]
    if tags[259][0] != 5 or tags[258][0] != 32 or tags.get(317, [1])[0] != 1: raise ValueError('unexpected tile format')
    out = array.array('f', bytes(w * h * 4)); across = math.ceil(w / tw)
    for t, (off, cnt) in enumerate(zip(tags[324], tags[325])):
        raw = array.array('f', lzw(buf[off:off + cnt])[:tw * th * 4])
        if f == '>': raw.byteswap()
        x0, y0 = (t % across) * tw, (t // across) * th
        for y in range(min(th, h - y0)):
            n = min(tw, w - x0); out[(y0 + y) * w + x0:(y0 + y) * w + x0 + n] = raw[y * tw:y * tw + n]
    return w, h, out

class Alti:
    """swissALTI3D at 2 m, a 1 km tile at a time, with bilinear lookup in LV95 metres."""
    def __init__(self, bbox):
        self.tiles, self.urls = {}, {}
        url = STAC + '?' + urllib.parse.urlencode({'bbox': ','.join(map(str, bbox)), 'limit': 100})
        page = 0
        while url:
            d = json.loads(get(url, f'stac_{bbox[0]:.3f}_{bbox[1]:.3f}_{bbox[2]:.3f}_{bbox[3]:.3f}_{page}.json')); page += 1
            for ft in d['features']:
                year, key = ft['id'].split('_')[1], ft['id'].split('_')[2]
                href = next(a['href'] for k, a in ft['assets'].items() if k.endswith('_2_2056_5728.tif'))
                if key not in self.urls or self.urls[key][0] < year: self.urls[key] = (year, href)
            url = next((l['href'] for l in d.get('links', []) if l.get('rel') == 'next'), None)
        print('swissALTI3D tiles available:', len(self.urls))
    def need(self, keys):
        keys = [k for k in keys if k not in self.tiles]
        def load(k):
            u = self.urls.get('%d-%d' % k)
            return read_tile(get(u[1], 'alti_%d-%d_%s.tif' % (k[0], k[1], u[0]))) if u else None
        with ThreadPoolExecutor(6) as ex:
            for k, r in zip(keys, ex.map(load, keys)): self.tiles[k] = r
    def at(self, E, N):
        i, j = math.floor(E / 1000), math.floor(N / 1000); t = self.tiles.get((i, j))
        if not t: return None
        w, h, d = t
        x = (E - i * 1000) / 2 - 0.5; y = ((j + 1) * 1000 - N) / 2 - 0.5
        x0 = max(0, min(w - 2, math.floor(x))); y0 = max(0, min(h - 2, math.floor(y)))
        u = min(1, max(0, x - x0)); v = min(1, max(0, y - y0))
        q = (d[y0 * w + x0], d[y0 * w + x0 + 1], d[(y0 + 1) * w + x0], d[(y0 + 1) * w + x0 + 1])
        if min(q) < 0: return None
        return (q[0] * (1 - u) + q[1] * u) * (1 - v) + (q[2] * (1 - u) + q[3] * u) * v

def hav(a, b):
    p1, p2 = math.radians(a[0]), math.radians(b[0]); dp = p2 - p1; dl = math.radians(b[1] - a[1])
    return 2 * 6371000 * math.asin(math.sqrt(math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2))

# ---- route: the bicycle router from Airolo to the foot of the Tremola, then the Tremola's own ways to the top and over
url = 'https://routing.openstreetmap.de/routed-bike/route/v1/driving/' + ';'.join(f'{lon},{lat}' for lat, lon in (AIROLO, TREMOLA_FOOT)) + '?overview=full&geometries=geojson'
latlon = [(lat, lon) for lon, lat in json.loads(get(url, 'gotthard_route.json'))['routes'][0]['geometry']['coordinates']]
q = '[out:json][timeout:120];way["highway"]["ref"="561"](46.52,8.54,46.57,8.60);out tags geom;'
ways = json.loads(get(OVERPASS, 'gotthard_tremola.json', urllib.parse.urlencode({'data': q}).encode()))['elements']
key = lambda p: (round(p['lat'], 7), round(p['lon'], 7))
ends = {}
for w in ways:
    g = [key(p) for p in w['geometry']]; ends.setdefault(g[0], []).append((w['id'], g)); ends.setdefault(g[-1], []).append((w['id'], g[::-1]))
cur, used = TREMOLA_FOOT, set()
while True:
    nxt = [(i, g) for i, g in ends.get(cur, []) if i not in used]
    if not nxt: break
    i, g = nxt[0]; used.add(i); latlon += g[1:]; cur = g[-1]
print('Tremola ways chained:', len(used), 'of', len(ways))
pts = [to_lv95(*p) for p in latlon]
clean = [pts[0]]
for p in pts[1:]:
    if math.hypot(p[0] - clean[-1][0], p[1] - clean[-1][1]) > 0.5: clean.append(p)
STEP = 2.5
def resample(pts):                             # a point every 2.5 m along the line, so a point's index times STEP is its distance
    out, carry = [pts[0]], 0
    for a, b in zip(pts, pts[1:]):
        L = math.hypot(b[0] - a[0], b[1] - a[1]); d = STEP - carry
        while d <= L: out.append((a[0] + (b[0] - a[0]) * d / L, a[1] + (b[1] - a[1]) * d / L)); d += STEP
        carry = L - (d - STEP)
    return out
line = resample(clean)
for _ in range(4):                             # round off the mapped corners a little, keeping both ends where they are
    line = [line[0]] + [((line[k - 1][0] + 2 * line[k][0] + line[k + 1][0]) / 4, (line[k - 1][1] + 2 * line[k][1] + line[k + 1][1]) / 4) for k in range(1, len(line) - 1)] + [line[-1]]
line = resample(line)                          # rounding the corners shortens the line: space it out again
print('route: %.0f m' % (len(line) * STEP))

# ---- terrain extent: the route with a wide margin of mountains round it
Es, Ns = [p[0] for p in line], [p[1] for p in line]
CELL, MARGIN = 10, 3200
size = math.ceil((max(max(Es) - min(Es), max(Ns) - min(Ns)) + 2 * MARGIN) / 200) * 200
cE, cN = round((min(Es) + max(Es)) / 2 / CELL) * CELL, round((min(Ns) + max(Ns)) / 2 / CELL) * CELL
cells = size // CELL
(la0, lo0), (la1, lo1) = to_wgs(cE - size / 2 - 200, cN - size / 2 - 200), to_wgs(cE + size / 2 + 200, cN + size / 2 + 200)
alti = Alti((round(lo0, 3), round(la0, 3), round(lo1, 3), round(la1, 3)))

# ---- road heights from the 2 m model: the flattest line across the road, so cuttings and walls don't count
alti.need(sorted({(math.floor((E + dE) / 1000), math.floor((N + dN) / 1000)) for E, N in line for dE in (-15, 15) for dN in (-15, 15)}))
hts = []
for k, (E, N) in enumerate(line):
    a, b = line[max(0, k - 2)], line[min(len(line) - 1, k + 2)]
    L = math.hypot(b[0] - a[0], b[1] - a[1]) or 1; pe, pn = -(b[1] - a[1]) / L, (b[0] - a[0]) / L
    best = None
    for off in range(-4, 5):
        h0, h1, h2 = (alti.at(E + pe * (off + s), N + pn * (off + s)) for s in (-1.5, 0, 1.5))
        if None in (h0, h1, h2): continue
        flat = abs(h2 - h0) + abs(off) * 0.05
        if best is None or flat < best[0]: best = (flat, h1)
    hts.append(best[1] if best else None)
miss = sum(h is None for h in hts)
for k in range(len(hts)):
    if hts[k] is None: hts[k] = hts[k - 1] if k and hts[k - 1] is not None else next(h for h in hts if h is not None)
# on a bridge the terrain model gives the gully underneath: carry the road straight across instead
q = '[out:json][timeout:120];way["highway"]["bridge"](46.52,8.54,46.57,8.62);out geom;'
spans = []
for w in json.loads(get(OVERPASS, 'gotthard_bridges.json', urllib.parse.urlencode({'data': q}).encode()))['elements']:
    g = [to_lv95(p['lat'], p['lon']) for p in w['geometry']]; spans += list(zip(g, g[1:]))
def on_bridge(k):
    (E, N), a, b = line[k], line[max(0, k - 2)], line[min(len(line) - 1, k + 2)]
    for (x1, y1), (x2, y2) in spans:
        L = math.hypot(x2 - x1, y2 - y1)
        if L < 0.1: continue
        t = max(0, min(1, ((E - x1) * (x2 - x1) + (N - y1) * (y2 - y1)) / L / L))
        if math.hypot(E - x1 - t * (x2 - x1), N - y1 - t * (y2 - y1)) < 5:
            dl = math.hypot(b[0] - a[0], b[1] - a[1]) or 1
            if abs(((b[0] - a[0]) * (x2 - x1) + (b[1] - a[1]) * (y2 - y1)) / dl / L) > 0.8: return True     # along our road, not one crossing it
    return False
flag = [on_bridge(k) for k in range(len(line))]
k, bridged = 0, 0
while k < len(line):
    if not flag[k]: k += 1; continue
    a = k
    while k < len(line) and flag[k]: k += 1
    a, b = max(0, a - 4), min(len(line) - 1, k + 3)
    for j in range(a + 1, b): hts[j] = hts[a] + (hts[b] - hts[a]) * (j - a) / (b - a)
    bridged += 1
print('bridges carried across:', bridged)
med = [sorted(hts[max(0, k - 4): k + 5])[len(hts[max(0, k - 4): k + 5]) // 2] for k in range(len(hts))]    # median over 22 m, then smooth over 35 m twice
for _ in range(2): med = [sum(med[max(0, k - 7): k + 8]) / len(med[max(0, k - 7): k + 8]) for k in range(len(med))]
hts = med

# where the ride starts and ends: an hour below the top of the pass, on the road up from Airolo station
sE, sN = to_lv95(*STATION)
station = min(range(len(line)), key=lambda k: (line[k][0] - sE) ** 2 + (line[k][1] - sN) ** 2)
top = max(range(len(line)), key=lambda k: hts[k])
cut = min(len(line), top + int(RUNOUT / STEP))
line, hts = line[:cut], hts[:cut]
def ride_time(a, watts):
    # the ride's own sums (index.html, levelTable): 80 kg, 0.004 rolling, 0.32 m2 drag, descents count half, 0.1 s steps
    sl = lambda k: (lambda g: g / math.sqrt(1 + g * g))((hts[min(len(hts) - 1, k + 1)] - hts[max(0, k - 1)]) / (2 * STEP))
    T = 0
    for _ in range(2):
        v, p, t = 6, 0, 0
        while p < (top - a) * STEP:
            y = sl(a + round(round(p / 25) * 25 / STEP)); y = y if y > 0 else y * 0.5; brake = 80 * 0.5 * (v - 15) if v > 15 else 0
            v = max(0.5, v + (watts / max(v, 2) - 80 * 9.81 * (y + 0.004) - 0.5 * 1.2 * 0.32 * v * v - brake) / 80 * 0.1); p += v * 0.1; t += 0.1
        T = t
    return T
start = station
while ride_time(start, RIDE_WATTS) > RIDE_SECONDS: start += 4
print('road heights: station %.0f m, start %.0f m (%.0f m up the road), top %.0f m, missing %d of %d' % (hts[station], hts[start], (start - station) * STEP, hts[top], miss, len(hts)))
grades = [(hts[k + 8] - hts[k]) / 20 * 100 for k in range(start, top - 8)]
print('climb %.2f km, %.0f m up, average %.1f%%, steepest %.1f%%' % ((top - start) * STEP / 1000, hts[top] - hts[start], (hts[top] - hts[start]) / ((top - start) * STEP) * 100, max(grades)))
for watts in (170, 220, 240): t = ride_time(start, watts); print('  at %d W: %d:%02d' % (watts, t // 60, t % 60))
curv = []
for k in range(4, len(line) - 4):
    a, b, c = line[k - 4], line[k], line[k + 4]
    ab, bc, ca = math.dist(a, b), math.dist(b, c), math.dist(c, a)
    cross = abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))
    curv.append(ab * bc * ca / (2 * cross) if cross > 1e-6 else 1e9)
print('tightest bend: radius %.1f m' % min(curv))

# ---- terrain at 10 m
alti.need(sorted({(i, j) for i in range(math.floor((cE - size / 2 - CELL) / 1000), math.floor((cE + size / 2 + CELL) / 1000) + 1)
                  for j in range(math.floor((cN - size / 2 - CELL) / 1000), math.floor((cN + size / 2 + CELL) / 1000) + 1)}))
print('terrain: %d m square, %d cells, tiles %d, missing %d' % (size, cells, len(alti.tiles), sum(1 for v in alti.tiles.values() if v is None)))
grid, holes = [], 0
for iz in range(cells + 1):                    # row 0 is the north edge (local z = -N)
    N = cN + size / 2 - iz * CELL
    for ix in range(cells + 1):
        E = cE - size / 2 + ix * CELL
        s = [alti.at(E + dx, N + dz) for dx, dz in ((0, 0), (-2.5, -2.5), (2.5, -2.5), (-2.5, 2.5), (2.5, 2.5))]
        s = [h for h in s if h is not None]
        if not s: holes += 1
        grid.append(sum(s) / len(s) if s else None)
for k in range(len(grid)):
    if grid[k] is None: grid[k] = grid[k - 1] if k % (cells + 1) and grid[k - 1] is not None else (grid[k - cells - 1] if k > cells and grid[k - cells - 1] is not None else None)
grid = [hts[start] if h is None else h for h in grid]
ALT = round(hts[start] - 40)                   # heights are kept above this level, so the ride starts about 40 m up like the others
grid = [h - ALT for h in grid]; hts = [h - ALT for h in hts]
lo, hi = min(grid), max(grid)
print('terrain heights: %.0f to %.0f m, no-data cells %d' % (lo + ALT, hi + ALT, holes))
dem = struct.pack('<%dH' % len(grid), *[round((h - lo) / (hi - lo) * 65535) for h in grid])

SAMPLE = 2                                     # a control point every 5 m: the hairpins are tight
road = [[round(line[k][0] - cE, 2), round(hts[k], 2), round(-(line[k][1] - cN), 2)] for k in range(0, len(line), SAMPLE)]

# ---- the road surface, from the surface tags of the OpenStreetMap ways the route follows
# The Tremola is granite setts for most of its hairpins, with asphalt and concrete lower down and asphalt by the hospice.
# Each control point takes the surface of the nearest way running the same way; paths and tracks only when no road is close.
q = '[out:json][timeout:120];way["highway"](46.525,8.55,46.575,8.62);out tags geom;'
SURF = {'sett': 'sett', 'cobblestone': 'sett', 'unhewn_cobblestone': 'sett', 'concrete': 'concrete', 'concrete:plates': 'concrete'}
segs, buckets = [], {}
for w in json.loads(get(OVERPASS, 'gotthard_highways_surface.json', urllib.parse.urlencode({'data': q}).encode()))['elements']:
    g, side = [to_lv95(p['lat'], p['lon']) for p in w['geometry']], 6 if w['tags'].get('highway') in ('footway', 'path', 'track', 'steps', 'service', 'cycleway') else 0
    for a, b in zip(g, g[1:]):
        if math.dist(a, b) < 0.05: continue
        segs.append((a, b, SURF.get(w['tags'].get('surface'), 'asphalt'), side))
        for i in range(math.floor(min(a[0], b[0]) / 50) - 1, math.floor(max(a[0], b[0]) / 50) + 2):
            for j in range(math.floor(min(a[1], b[1]) / 50) - 1, math.floor(max(a[1], b[1]) / 50) + 2): buckets.setdefault((i, j), []).append(len(segs) - 1)
def surface_at(k):
    (E, N), a0, b0 = line[k], line[max(0, k - 2)], line[min(len(line) - 1, k + 2)]
    dl, best = math.dist(a0, b0) or 1, (1e9, 'asphalt')
    for s in buckets.get((math.floor(E / 50), math.floor(N / 50)), []):
        (x1, y1), (x2, y2), kind, side = segs[s]; L = math.hypot(x2 - x1, y2 - y1)
        t = max(0, min(1, ((E - x1) * (x2 - x1) + (N - y1) * (y2 - y1)) / L / L))
        d = math.hypot(E - x1 - t * (x2 - x1), N - y1 - t * (y2 - y1)) + side
        if abs(((b0[0] - a0[0]) * (x2 - x1) + (b0[1] - a0[1]) * (y2 - y1)) / dl / L) < 0.6: d += 20      # a way crossing ours
        if d < best[0]: best = (d, kind)
    return best[1]
kinds = [surface_at(k) for k in range(0, len(line), SAMPLE)]
surface = []                                   # runs: [first control point, surface]; a run under 15 m is noise at a junction
for i, s in enumerate(kinds):
    if not surface or surface[-1][1] != s: surface.append([i, s])
surface = [r for n, r in enumerate(surface) if (surface[n + 1][0] if n + 1 < len(surface) else len(kinds)) - r[0] >= 3]
surface = [r for n, r in enumerate(surface) if n == 0 or r[1] != surface[n - 1][1]]
surface[0][0] = 0
ride = lambda i: max(0, min(top, i * SAMPLE) - start) * STEP
for s in ('sett', 'concrete'):
    print('%s: %.1f km of the climb' % (s, sum(ride(surface[n + 1][0] if n + 1 < len(surface) else len(kinds)) - ride(r[0]) for n, r in enumerate(surface) if r[1] == s) / 1000))
total = (len(line) - 1) * STEP
at = lambda m: round(m / total, 4)             # world sounds sit at a fraction of the road
sounds = {'bed': ['birds', 0.3], 'at': [['church', at(start * STEP + 150), -1, 260, 620, 1], ['pines', at(2300), 1, 30, 160, 0.35],
          ['cowbells', at(4600), 1, 80, 320, 0.75], ['stream', at(9200), -1, 35, 200, 0.55]]}
course = {'name': 'Gotthard Pass by the Tremola', 'size': size, 'cells': cells, 'origin': [cE, cN], 'proj': 'lv95', 'alt': ALT,
          'demMin': lo, 'demMax': hi, 'road': road, 'start': round(start * STEP), 'finish': round(top * STEP), 'look': 'alps', 'drive': 'right',
          'sunAz': -5, 'sunElev': 18, 'snow': [2480 - ALT, 2760 - ALT], 'top': ['Passo del San Gottardo', '%d m' % round(hts[top] + ALT)], 'sounds': sounds, 'surface': surface,
          'credit': 'Route © OpenStreetMap contributors. Heights: swisstopo swissALTI3D.',
          'dem': base64.b64encode(dem).decode()}
open('assets/gotthard.js', 'w').write('window.RIDE_COURSES = window.RIDE_COURSES || {};\nwindow.RIDE_COURSES.gotthard = ' + json.dumps(course) + ';\n')
print('wrote assets/gotthard.js', os.path.getsize('assets/gotthard.js') // 1024, 'KB;', len(road), 'road points')

# ---- OpenStreetMap: woods, single trees, walls, scree and bare rock, lakes
def local(lat, lon):
    E, N = to_lv95(lat, lon); return (E - cE, -(N - cN))
bb = f'({la0:.5f},{lo0:.5f},{la1:.5f},{lo1:.5f})'                              # the terrain square, in WGS84
q = f'''[out:json][timeout:240];(
  way["natural"~"^(wood|scree|bare_rock|water)$"]{bb}; way["landuse"="forest"]{bb};
  relation["natural"~"^(wood|scree|bare_rock|water)$"]{bb}; relation["landuse"="forest"]{bb};
  node["natural"="tree"]{bb}; way["barrier"~"^(wall|retaining_wall)$"]{bb}; way["building"]{bb};
);out tags geom;'''
els = json.loads(get(OVERPASS, 'gotthard_osm.json', urllib.parse.urlencode({'data': q}).encode()))['elements']
print('OSM elements:', len(els))
HALF = size / 2; rxz = [(p[0], p[2]) for p in road]
def road_dist(x, z): return math.sqrt(min((px - x) ** 2 + (pz - z) ** 2 for px, pz in rxz))
inside = lambda x, z, m=0: abs(x) < HALF - m and abs(z) < HALF - m
ring = lambda geom: [local(p['lat'], p['lon']) for p in geom]
polys = {'wood': ([], []), 'rock': ([], []), 'water': ([], [])}
trees, lines, buildings = [], [], []
def kind(t):
    if t.get('natural') == 'wood' or t.get('landuse') == 'forest': return 'wood'
    if t.get('natural') in ('scree', 'bare_rock'): return 'rock'
    if t.get('natural') == 'water': return 'water'
for e in els:
    t = e.get('tags', {})
    if e['type'] == 'node':
        x, z = local(e['lat'], e['lon'])
        if inside(x, z, 20) and road_dist(x, z) > 4.5: trees.append([round(x, 1), round(z, 1)])
        continue
    k = kind(t)
    if e['type'] == 'way' and 'geometry' in e:
        pts = ring(e['geometry'])
        if k and len(pts) >= 4: polys[k][0].append(pts)
        elif t.get('building') and len(pts) >= 4:
            x, z = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
            buildings.append([round(x, 1), round(z, 1), round(max(math.dist(a, b) for a in pts for b in pts), 1)])
        elif t.get('barrier'):
            for (x1, z1), (x2, z2) in zip(pts, pts[1:]):
                L = math.hypot(x2 - x1, z2 - z1); n = max(1, math.ceil(L / 6))
                for j in range(n):
                    ax, az = x1 + (x2 - x1) * j / n, z1 + (z2 - z1) * j / n; bx, bz = x1 + (x2 - x1) * (j + 1) / n, z1 + (z2 - z1) * (j + 1) / n
                    if inside((ax + bx) / 2, (az + bz) / 2, 20) and 5 < road_dist((ax + bx) / 2, (az + bz) / 2) < 400: lines.append([round(ax, 1), round(az, 1), round(bx, 1), round(bz, 1), 1])
    elif e['type'] == 'relation' and k:
        outer = []
        for m in e.get('members', []):
            if m.get('type') == 'way' and 'geometry' in m and len(m['geometry']) >= 2:
                (polys[k][1] if m.get('role') == 'inner' else outer).append(ring(m['geometry']))
        # outer rings of a multipolygon often come in pieces: join them end to end
        while outer:
            r = outer.pop(0)
            while math.dist(r[0], r[-1]) > 0.5:
                nxt = next((o for o in outer if math.dist(o[0], r[-1]) < 0.5 or math.dist(o[-1], r[-1]) < 0.5), None)
                if not nxt: break
                outer.remove(nxt); r = r + (nxt[1:] if math.dist(nxt[0], r[-1]) < 0.5 else nxt[::-1][1:])
            if len(r) >= 4: polys[k][0].append(r)

W = cells + 1
def mask(outers, holes):
    m = bytearray(W * W)
    def fill(poly, val):
        if poly[0] != poly[-1]: poly = poly + [poly[0]]
        zs = [p[1] for p in poly]
        for iz in range(max(0, math.ceil((min(zs) + HALF) / CELL)), min(cells, math.floor((max(zs) + HALF) / CELL)) + 1):
            z = -HALF + iz * CELL; xs = []
            for (x1, z1), (x2, z2) in zip(poly, poly[1:]):
                if (z1 <= z < z2) or (z2 <= z < z1): xs.append(x1 + (z - z1) / (z2 - z1) * (x2 - x1))
            xs.sort()
            for a, b in zip(xs[::2], xs[1::2]):
                for ix in range(max(0, math.ceil((a + HALF) / CELL)), min(cells, math.floor((b + HALF) / CELL)) + 1): m[iz * W + ix] = val
    for p in outers: fill(p, 1)
    for p in holes: fill(p, 0)
    bits = bytearray((len(m) + 7) // 8)
    for i, v in enumerate(m):
        if v: bits[i >> 3] |= 1 << (i & 7)
    return m, base64.b64encode(bytes(bits)).decode()
wood_m, woods = mask(*polys['wood']); rock_m, rock = mask(*polys['rock'])
lakes = []                                     # each lake: its shore, and the level of its water from the terrain model
for p in polys['water'][0]:
    xs, zs = [q[0] for q in p], [q[1] for q in p]
    if max(xs) - min(xs) < 40 or max(zs) - min(zs) < 40 or not inside(sum(xs) / len(xs), sum(zs) / len(zs), 100): continue
    if p[0] != p[-1]: p = p + [p[0]]
    level = sorted(alti.at(x + cE, cN - z) or 1e9 for x, z in p[::max(1, len(p) // 60)])
    lakes.append({'y': round(level[len(level) // 4] - ALT - 0.3, 2), 'pts': [[round(x, 1), round(z, 1)] for x, z in p]})
print('woods %.2f km2, scree and rock %.2f km2, lakes %d, single trees %d, wall pieces %d, buildings %d' % (
    sum(wood_m) * CELL * CELL / 1e6, sum(rock_m) * CELL * CELL / 1e6, len(lakes), len(trees), len(lines), len(buildings)))
out = {'buildings': buildings, 'trees': trees, 'lines': lines, 'woods': woods, 'rock': rock, 'lakes': lakes,
       'credit': 'Woods, walls and lakes © OpenStreetMap contributors.'}
open('assets/gotthard_osm.js', 'w').write('window.RIDE_COURSES.gotthard.osm = ' + json.dumps(out, separators=(',', ':')) + ';\n')
print('wrote assets/gotthard_osm.js', os.path.getsize('assets/gotthard_osm.js') // 1024, 'KB')
