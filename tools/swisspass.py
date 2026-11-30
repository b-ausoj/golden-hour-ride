"""What every Swiss pass course shares: swisstopo's 2 m heights, the road's profile, the terrain square round it and the
OpenStreetMap layers on it. Each pass has a short script (build_gotthard.py, build_furka.py) that finds its road and
says where the ride starts, then calls build().

Heights: swisstopo swissALTI3D (2 m), free geodata of the Swiss Confederation. Road profile sampled at 2 m; surrounding
terrain at 10 m. Woods, trees, walls, scree, glaciers, lakes, buildings and the road surface: OpenStreetMap (Overpass).
"""
import array, base64, json, math, os, struct, sys, time, urllib.request, urllib.parse, urllib.error
from concurrent.futures import ThreadPoolExecutor

CACHE = 'tools/.cache'
os.makedirs(CACHE, exist_ok=True)
UA = {'User-Agent': 'golden-hour-ride-poc'}
STAC = 'https://data.geo.admin.ch/api/stac/v0.9/collections/ch.swisstopo.swissalti3d/items'
OVERPASS = 'https://overpass-api.de/api/interpreter'
STEP = 2.5                                     # metres between the points of the road line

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

def overpass(q, name):
    return json.loads(get(OVERPASS, name, urllib.parse.urlencode({'data': q}).encode()))['elements']

def router(points, name):
    """The OpenStreetMap bicycle router's line through these (lat, lon) points."""
    url = 'https://routing.openstreetmap.de/routed-bike/route/v1/driving/' + ';'.join(f'{lon},{lat}' for lat, lon in points) + '?overview=full&geometries=geojson'
    return [(lat, lon) for lon, lat in json.loads(get(url, name))['routes'][0]['geometry']['coordinates']]

ROADS = ('primary', 'secondary', 'tertiary', 'unclassified', 'residential', 'service', 'primary_link', 'secondary_link', 'tertiary_link')

def road_router(points, bbox, name):
    """The shortest way through these (lat, lon) points on the mapped roads alone: no paths, tracks or steps, which the
    bicycle router takes as short cuts up a pass's hairpins. bbox: (lat0, lon0, lat1, lon1) to fetch the roads in."""
    import heapq
    ways = overpass('[out:json][timeout:180];way["highway"~"^(%s)$"](%s);out geom;' % ('|'.join(ROADS), ','.join(map(str, bbox))), name)
    key = lambda p: (round(p['lat'], 7), round(p['lon'], 7))
    nbr = {}
    for w in ways:
        g = [key(p) for p in w['geometry']]
        for a, b in zip(g, g[1:]):
            d = math.dist(to_lv95(*a), to_lv95(*b)); nbr.setdefault(a, []).append((b, d)); nbr.setdefault(b, []).append((a, d))
    nodes = list(nbr)
    snap = lambda q: min(nodes, key=lambda n: (n[0] - q[0]) ** 2 + ((n[1] - q[1]) * 0.69) ** 2)
    out = []
    for a, b in zip(points, points[1:]):
        a, b = snap(a), snap(b); dist, prev, heap = {a: 0}, {}, [(0, a)]
        while heap:
            d, n = heapq.heappop(heap)
            if n == b: break
            if d > dist[n]: continue
            for m, w in nbr[n]:
                if d + w < dist.get(m, 1e18): dist[m] = d + w; prev[m] = n; heapq.heappush(heap, (d + w, m))
        path = [b]
        while path[-1] != a: path.append(prev[path[-1]])
        out += path[::-1][1 if out else 0:]
    return out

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

def chain_ways(ways, start, latlon):
    """Follow mapped ways end to end from start, adding their points to latlon (OSM ways, with geometry)."""
    key = lambda p: (round(p['lat'], 7), round(p['lon'], 7))
    ends = {}
    for w in ways:
        g = [key(p) for p in w['geometry']]; ends.setdefault(g[0], []).append((w['id'], g)); ends.setdefault(g[-1], []).append((w['id'], g[::-1]))
    cur, used = start, set()
    while True:
        nxt = [(i, g) for i, g in ends.get(cur, []) if i not in used]
        if not nxt: break
        i, g = nxt[0]; used.add(i); latlon += g[1:]; cur = g[-1]
    return used

def resample(pts):                             # a point every 2.5 m along the line, so a point's index times STEP is its distance
    out, carry = [pts[0]], 0
    for a, b in zip(pts, pts[1:]):
        L = math.hypot(b[0] - a[0], b[1] - a[1]); d = STEP - carry
        while d <= L: out.append((a[0] + (b[0] - a[0]) * d / L, a[1] + (b[1] - a[1]) * d / L)); d += STEP
        carry = L - (d - STEP)
    return out

def ride_time(hts, a, top, watts):
    # the ride's own sums (index.html, rideForce): 80 kg, 0.004 rolling, 0.32 m2 drag, push counted down to 0.5 m/s, 0.1 s steps
    sl = lambda k: (lambda g: g / math.sqrt(1 + g * g))((hts[min(len(hts) - 1, k + 1)] - hts[max(0, k - 1)]) / (2 * STEP))
    T = 0
    for _ in range(2):
        v, p, t = 6, 0, 0
        while p < (top - a) * STEP:
            y = sl(a + round(round(p / 25) * 25 / STEP)); brake = 80 * 0.5 * (v - 15) if v > 15 else 0
            v = max(0.5, v + (watts / max(v, 0.5) - 80 * 9.81 * (y + 0.004) - 0.5 * 1.2 * 0.32 * v * v - brake) / 80 * 0.1); p += v * 0.1; t += 0.1
        T = t
    return T

def build(c):
    """c: the course. key, houses (the iconic buildings to draw, by name or as [OSM way id, name]; no others are), latlon (the road as (lat, lon), ridden in order), start(line, hts, top) -> index, runout (m past
    the top), bbox (lat0, lon0, lat1, lon1: where to look for bridges and surfaces), sounds(at, start, top), and what the
    ride reads as it is: name, sunAz, sunElev, snow, top, drive."""
    K = c['key']
    pts = [to_lv95(*p) for p in c['latlon']]
    clean = [pts[0]]
    for p in pts[1:]:
        if math.hypot(p[0] - clean[-1][0], p[1] - clean[-1][1]) > 0.5: clean.append(p)
    line = resample(clean)
    for _ in range(4):                         # round off the mapped corners a little, keeping both ends where they are
        line = [line[0]] + [((line[k - 1][0] + 2 * line[k][0] + line[k + 1][0]) / 4, (line[k - 1][1] + 2 * line[k][1] + line[k + 1][1]) / 4) for k in range(1, len(line) - 1)] + [line[-1]]
    line = resample(line)                      # rounding the corners shortens the line: space it out again
    print('route: %.0f m' % (len(line) * STEP))

    # ---- terrain extent: the route with a wide margin of mountains round it
    Es, Ns = [p[0] for p in line], [p[1] for p in line]
    CELL, MARGIN = c.get('cell', 10), c.get('margin', 3200)            # a long climb can take a coarser grid, so its ground loads as fast
    size = math.ceil((max(max(Es) - min(Es), max(Ns) - min(Ns)) + 2 * MARGIN) / 200) * 200
    cE, cN = round((min(Es) + max(Es)) / 2 / CELL) * CELL, round((min(Ns) + max(Ns)) / 2 / CELL) * CELL
    cells = int(size // CELL)
    (la0, lo0), (la1, lo1) = to_wgs(cE - size / 2 - 200, cN - size / 2 - 200), to_wgs(cE + size / 2 + 200, cN + size / 2 + 200)
    alti = Alti((round(lo0, 3), round(la0, 3), round(lo1, 3), round(la1, 3)))
    rb = c['bbox']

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
    # on a bridge the terrain model gives the gully underneath, and in a tunnel the mountain above: carry the road straight through instead
    def spans_of(ws):
        out = []
        for w in ws: g = [to_lv95(p['lat'], p['lon']) for p in w['geometry']]; out += list(zip(g, g[1:]))
        return out
    bb = ','.join(map(str, c.get('bridge_bbox', rb)))
    bridges = spans_of(overpass('[out:json][timeout:120];way["highway"]["bridge"](%s);out geom;' % bb, f'{K}_bridges.json'))
    tunnels = spans_of(overpass('[out:json][timeout:120];way["highway"]["tunnel"="yes"](%s);out geom;' % bb, f'{K}_tunnels.json'))
    def on_span(k, spans):
        (E, N), a, b = line[k], line[max(0, k - 2)], line[min(len(line) - 1, k + 2)]
        for (x1, y1), (x2, y2) in spans:
            L = math.hypot(x2 - x1, y2 - y1)
            if L < 0.1: continue
            t = max(0, min(1, ((E - x1) * (x2 - x1) + (N - y1) * (y2 - y1)) / L / L))
            if math.hypot(E - x1 - t * (x2 - x1), N - y1 - t * (y2 - y1)) < 5:
                dl = math.hypot(b[0] - a[0], b[1] - a[1]) or 1
                if abs(((b[0] - a[0]) * (x2 - x1) + (b[1] - a[1]) * (y2 - y1)) / dl / L) > 0.8: return True     # along our road, not one crossing it
        return False
    def runs(flag):
        k, out = 0, []
        while k < len(line):
            if not flag[k]: k += 1; continue
            a = k
            while k < len(line) and flag[k]: k += 1
            out.append((a, k - 1))
        return out
    bruns, truns = runs([on_span(k, bridges) for k in range(len(line))]), [r for r in runs([on_span(k, tunnels) for k in range(len(line))]) if (r[1] - r[0]) * STEP > 15]
    for a, b in bruns + truns:
        a, b = max(0, a - 4), min(len(line) - 1, b + 4)
        for j in range(a + 1, b): hts[j] = hts[a] + (hts[b] - hts[a]) * (j - a) / (b - a)
    print('bridges carried across:', len(bruns), ' tunnels:', ', '.join('%.0f m' % ((b - a) * STEP) for a, b in truns) or 'none')
    if c.get('despike'):                       # where the road crosses a cutting's lip or a portal the model can give a hump no road has: level it
        W, bumps = 24, 0
        bad = [abs(hts[k] - (hts[k - W] + hts[k + W]) / 2) > 5 if W <= k < len(hts) - W else False for k in range(len(hts))]
        for a, b in runs(bad):
            a, b = max(0, a - W), min(len(hts) - 1, b + W)
            for j in range(a + 1, b): hts[j] = hts[a] + (hts[b] - hts[a]) * (j - a) / (b - a)
            bumps += 1
        print('humps levelled:', bumps)
    med = [sorted(hts[max(0, k - 4): k + 5])[len(hts[max(0, k - 4): k + 5]) // 2] for k in range(len(hts))]    # median over 22 m, then smooth over 35 m twice
    for _ in range(2): med = [sum(med[max(0, k - 7): k + 8]) / len(med[max(0, k - 7): k + 8]) for k in range(len(med))]
    hts = med

    # ---- where the ride starts and ends: at the top of the pass, and wherever the course says below it; a loop (c['loop'])
    # is ridden round and round from its first point, its last joining its first
    LOOP = c.get('loop', False)
    if LOOP:
        start, top = 0, len(line) - 1
        up = sum(max(0, b - a) for a, b in zip(hts[::4], hts[4::4]))
        print('road heights: %.0f to %.0f m, missing %d of %d' % (min(hts), max(hts), miss, len(hts)))
        print('lap %.2f km, %.0f m up, steepest %.1f%%' % (len(line) * STEP / 1000, up, max((hts[k + 8] - hts[k]) / 20 * 100 for k in range(len(hts) - 8))))
        for watts in (170, 220, 240): t = ride_time(hts, 0, top, watts); print('  at %d W: %d:%02d a lap' % (watts, t // 60, t % 60))
    else:
        top = max(range(len(line)), key=lambda k: hts[k])
        cut = min(len(line), top + int(c['runout'] / STEP))
        line, hts = line[:cut], hts[:cut]
        start = c['start'](line, hts, top)
        print('road heights: start %.0f m, top %.0f m, missing %d of %d' % (hts[start], hts[top], miss, len(hts)))
        grades = [(hts[k + 8] - hts[k]) / 20 * 100 for k in range(start, top - 8)]
        print('climb %.2f km, %.0f m up, average %.1f%%, steepest %.1f%%' % ((top - start) * STEP / 1000, hts[top] - hts[start], (hts[top] - hts[start]) / ((top - start) * STEP) * 100, max(grades)))
        for watts in (170, 220, 240): t = ride_time(hts, start, top, watts); print('  at %d W: %d:%02d' % (watts, t // 60, t % 60))
    # A stretch ridden out and back (c['twoway']): where the road comes back along itself the other way, the later pass draws
    # nothing of its own and rides on the earlier one's road. (Its points must lie on the earlier ones: the course snaps them.)
    dup = []
    if c.get('twoway'):
        cellk = lambda p: (int(p[0] // 8), int(p[1] // 8)); hb = {}
        for k, p in enumerate(line): hb.setdefault(cellk(p), []).append(k)
        dirn = lambda k: (lambda a, b: ((b[0] - a[0]) / (math.dist(a, b) or 1), (b[1] - a[1]) / (math.dist(a, b) or 1)))(line[max(0, k - 2)], line[min(len(line) - 1, k + 2)])
        flag = [False] * len(line)
        for k, p in enumerate(line):
            dk, (ci, cj) = dirn(k), cellk(p)
            for di in (-1, 0, 1):
                for dj in (-1, 0, 1):
                    for j in hb.get((ci + di, cj + dj), ()):
                        if j < k - 120 and math.dist(p, line[j]) < 2.5 and (lambda dj_: dj_[0] * dk[0] + dj_[1] * dk[1])(dirn(j)) < -0.8: flag[k] = True
        dup = [[round(a * STEP), round(b * STEP)] for a, b in runs(flag) if (b - a) * STEP > 20]
        print('ridden both ways: %.1f km of the lap, in %d stretches' % (sum(b - a for a, b in dup) / 1000, len(dup)))
    curv = []
    for k in range(4, len(line) - 4):
        a, b, cc = line[k - 4], line[k], line[k + 4]
        ab, bc, ca = math.dist(a, b), math.dist(b, cc), math.dist(cc, a)
        cross = abs((b[0] - a[0]) * (cc[1] - a[1]) - (b[1] - a[1]) * (cc[0] - a[0]))
        curv.append(ab * bc * ca / (2 * cross) if cross > 1e-6 else 1e9)
    print('tightest bend: radius %.1f m' % min(curv))

    # ---- terrain at 10 m
    alti.need(sorted({(i, j) for i in range(math.floor((cE - size / 2 - CELL) / 1000), math.floor((cE + size / 2 + CELL) / 1000) + 1)
                      for j in range(math.floor((cN - size / 2 - CELL) / 1000), math.floor((cN + size / 2 + CELL) / 1000) + 1)}))
    print('terrain: %d m square, %d cells, tiles %d, missing %d' % (size, cells, len(alti.tiles), sum(1 for v in alti.tiles.values() if v is None)))
    grid, holes = [], 0
    for iz in range(cells + 1):                # row 0 is the north edge (local z = -N)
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
    ALT = round(hts[start] - 40)               # heights are kept above this level, so the ride starts about 40 m up like the others
    grid = [h - ALT for h in grid]; hts = [h - ALT for h in hts]
    lo, hi = min(grid), max(grid)
    print('terrain heights: %.0f to %.0f m, no-data cells %d' % (lo + ALT, hi + ALT, holes))
    dem = struct.pack('<%dH' % len(grid), *[round((h - lo) / (hi - lo) * 65535) for h in grid])

    SAMPLE = 2                                 # a control point every 5 m: the hairpins are tight
    road = [[round(line[k][0] - cE, 2), round(hts[k], 2), round(-(line[k][1] - cN), 2)] for k in range(0, len(line), SAMPLE)]

    # ---- the road surface, from the surface tags of the OpenStreetMap ways the route follows
    # Each control point takes the surface of the nearest way running the same way; paths and tracks only when no road is close.
    SURF = {'sett': 'sett', 'cobblestone': 'sett', 'unhewn_cobblestone': 'sett', 'concrete': 'concrete', 'concrete:plates': 'concrete'}
    segs, buckets = [], {}
    for w in overpass('[out:json][timeout:120];way["highway"](%s);out tags geom;' % ','.join(map(str, c.get('surface_bbox', rb))), f'{K}_highways_surface.json'):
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
    surface = []                               # runs: [first control point, surface]; a run under 15 m is noise at a junction
    for i, s in enumerate(kinds):
        if not surface or surface[-1][1] != s: surface.append([i, s])
    surface = [r for n, r in enumerate(surface) if (surface[n + 1][0] if n + 1 < len(surface) else len(kinds)) - r[0] >= 3]
    surface = [r for n, r in enumerate(surface) if n == 0 or r[1] != surface[n - 1][1]]
    surface[0][0] = 0
    ride = lambda i: max(0, min(top, i * SAMPLE) - start) * STEP
    for s in ('sett', 'concrete'):
        print('%s: %.1f km of the climb' % (s, sum(ride(surface[n + 1][0] if n + 1 < len(surface) else len(kinds)) - ride(r[0]) for n, r in enumerate(surface) if r[1] == s) / 1000))
    total = (len(line) - 1) * STEP
    at = lambda m: round(m / total, 4)         # world sounds sit at a fraction of the road
    course = {'name': c['name'], 'size': size, 'cells': cells, 'origin': [cE, cN], 'proj': 'lv95', 'alt': ALT,
              'demMin': lo, 'demMax': hi, 'road': road, 'start': round(start * STEP), **({} if LOOP else {'finish': round(top * STEP), 'top': [c['top'], '%d m' % round(hts[top] + ALT)]}),
              'look': 'alps', 'drive': 'right', 'sunAz': c['sunAz'], 'sunElev': c['sunElev'], 'snow': [c['snow'][0] - ALT, c['snow'][1] - ALT], **({'dup': dup} if dup else {}),
              'sounds': c['sounds'](at, start * STEP, top * STEP), 'surface': surface, **c.get('extra', {}),
              **({'tunnels': [[round(a * STEP), round(b * STEP)] for a, b in truns if a < cut]} if truns else {}),
              'credit': c.get('route_credit', 'Route © OpenStreetMap contributors.') + ' Heights: swisstopo swissALTI3D.',
              'dem': base64.b64encode(dem).decode()}
    open(f'assets/{K}.js', 'w').write(f'window.RIDE_COURSES = window.RIDE_COURSES || {{}};\nwindow.RIDE_COURSES.{K} = ' + json.dumps(course) + ';\n')
    print(f'wrote assets/{K}.js', os.path.getsize(f'assets/{K}.js') // 1024, 'KB;', len(road), 'road points')
    osm_layers(c, size, cells, cE, cN, CELL, ALT, road, alti, (la0, lo0, la1, lo1))

# ---- OpenStreetMap: woods, single trees, walls, scree and bare rock, glaciers, lakes, buildings
def osm_layers(c, size, cells, cE, cN, CELL, ALT, road, alti, box):
    K = c['key']
    def local(lat, lon):
        E, N = to_lv95(lat, lon); return (E - cE, -(N - cN))
    la0, lo0, la1, lo1 = box
    bb = f'({la0:.5f},{lo0:.5f},{la1:.5f},{lo1:.5f})'                          # the terrain square, in WGS84
    glacier = c.get('glaciers', False)
    q = f'''[out:json][timeout:240];(
  way["natural"~"^(wood|scree|bare_rock|water{'|glacier' if glacier else ''})$"]{bb}; way["landuse"="forest"]{bb};
  relation["natural"~"^(wood|scree|bare_rock|water{'|glacier' if glacier else ''})$"]{bb}; relation["landuse"="forest"]{bb};
  node["natural"="tree"]{bb}; way["barrier"~"^(wall|retaining_wall)$"]{bb}; way["building"]{bb};
);out geom;'''                                # out geom, not out tags geom: a multipolygon's members (and so its shape) come only with body
    els = json.loads(get(OVERPASS, f'{K}_osm_body.json', urllib.parse.urlencode({'data': q}).encode()))['elements']
    print('OSM elements:', len(els))
    HALF = size / 2; rxz = [(p[0], p[2]) for p in road]
    def road_dist(x, z): return math.sqrt(min((px - x) ** 2 + (pz - z) ** 2 for px, pz in rxz))
    inside = lambda x, z, m=0: abs(x) < HALF - m and abs(z) < HALF - m
    ring = lambda geom: [local(p['lat'], p['lon']) for p in geom]
    polys = {'wood': ([], []), 'rock': ([], []), 'water': ([], []), 'ice': ([], [])}
    trees, lines, buildings, houses = [], [], [], []
    want = {h if isinstance(h, str) else h[0]: h if isinstance(h, str) else h[1] for h in c.get('houses', ())}      # a name, or [OSM way id, name] for one mapped without
    def kind(t):
        if t.get('natural') == 'wood' or t.get('landuse') == 'forest': return 'wood'
        if t.get('natural') in ('scree', 'bare_rock'): return 'rock'
        if t.get('natural') == 'water' and t.get('water') not in ('river', 'stream', 'canal', 'rapids', 'ditch', 'drain'): return 'water'     # running water is not level: the photos show it
        if t.get('natural') == 'glacier': return 'ice'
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
                label = want.get(t.get('name')) or want.get(e['id'])
                if label and inside(x, z, 40) and t.get('building') != 'roof' and t.get('layer', '0') == '0' and not over_road(pts, rxz):
                    houses.append(house(pts, {**t, 'name': label}))           # not a roof over the road (a gallery), and not one the road runs through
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
    lakes, sloped = [], 0                      # each lake: its shore, and the level of its water from the terrain model
    for p in polys['water'][0]:
        xs, zs = [q[0] for q in p], [q[1] for q in p]
        if max(xs) - min(xs) < 40 or max(zs) - min(zs) < 40 or not inside(sum(xs) / len(xs), sum(zs) / len(zs), 100): continue
        if p[0] != p[-1]: p = p + [p[0]]
        level = sorted(h for h in (alti.at(x + cE, cN - z) for x, z in p[::max(1, len(p) // 60)]) if h is not None)
        if not level: continue
        if level[int(len(level) * 0.9)] - level[int(len(level) * 0.1)] > 8: sloped += 1; continue     # its shore not level: a river mapped as an area, not a lake
        lakes.append({'y': round(level[len(level) // 4] - ALT - 0.3, 2), 'pts': [[round(x, 1), round(z, 1)] for x, z in p]})
    if sloped: print('water with no level shore, left to the photos:', sloped)
    out = {'buildings': buildings, 'trees': trees, 'lines': lines, 'woods': woods, 'rock': rock, 'lakes': lakes,
           'credit': ('Woods, glaciers, buildings, walls and lakes' if glacier or c.get('houses') else 'Woods, walls and lakes') + ' © OpenStreetMap contributors.'}
    if glacier:
        ice_m, out['ice'] = mask(*polys['ice'])
        print('glaciers %.2f km2' % (sum(ice_m) * CELL * CELL / 1e6))
    if c.get('houses'):
        out['houses'] = houses
        print('houses drawn in full:', len(houses))
    print('woods %.2f km2, scree and rock %.2f km2, lakes %d, single trees %d, wall pieces %d, buildings %d' % (
        sum(wood_m) * CELL * CELL / 1e6, sum(rock_m) * CELL * CELL / 1e6, len(lakes), len(trees), len(lines), len(buildings)))
    open(f'assets/{K}_osm.js', 'w').write(f'window.RIDE_COURSES.{K}.osm = ' + json.dumps(out, separators=(',', ':')) + ';\n')
    print(f'wrote assets/{K}_osm.js', os.path.getsize(f'assets/{K}_osm.js') // 1024, 'KB')

def over_road(pts, rxz):
    """Does the road run through this footprint? (A road point more than a metre inside it: a mapped outline that only
    touches the road, as the Belvedere's does on its hairpin, still counts as beside it.)"""
    xs, zs = [p[0] for p in pts], [p[1] for p in pts]
    for x, z in rxz:
        if not (min(xs) < x < max(xs) and min(zs) < z < max(zs)): continue
        c = False
        for (x1, z1), (x2, z2) in zip(pts, pts[1:] + pts[:1]):
            if (z1 > z) != (z2 > z) and x < x1 + (z - z1) / (z2 - z1) * (x2 - x1): c = not c
        if c and min(math.hypot(x - (x1 + (x2 - x1) * t), z - (z1 + (z2 - z1) * t)) for (x1, z1), (x2, z2) in zip(pts, pts[1:] + pts[:1])
                     for t in (max(0, min(1, ((x - x1) * (x2 - x1) + (z - z1) * (z2 - z1)) / ((x2 - x1) ** 2 + (z2 - z1) ** 2 or 1))),)) > 1: return True
    return False

def house(pts, t):
    """A building as the ride draws one in full: its footprint as an oriented rectangle, its height and its roof."""
    if pts[0] == pts[-1]: pts = pts[:-1]
    best = None                                # the rectangle round the footprint, at the angle of its longest side, that fits it tightest
    for (x1, z1), (x2, z2) in zip(pts, pts[1:] + pts[:1]):
        a = math.atan2(z2 - z1, x2 - x1); ca, sa = math.cos(a), math.sin(a)
        us, vs = [x * ca + z * sa for x, z in pts], [-x * sa + z * ca for x, z in pts]
        area = (max(us) - min(us)) * (max(vs) - min(vs))
        if best is None or area < best[0]: best = (area, a, min(us), max(us), min(vs), max(vs))
    _, a, u0, u1, v0, v1 = best
    if u1 - u0 < v1 - v0: a += math.pi / 2; u0, u1, v0, v1 = v0, v1, -u1, -u0      # the long side along x: the ridge runs that way
    ca, sa = math.cos(a), math.sin(a); um, vm = (u0 + u1) / 2, (v0 + v1) / 2
    lv = t.get('building:levels'); h = t.get('height')
    try: H = float(h) if h else (float(lv) * 3.1 + 0.6 if lv else None)
    except ValueError: H = None
    kind = t.get('building', 'yes')
    if H is None: H = {'hotel': 3.1 * 3 + 0.6, 'church': 10.0, 'chapel': 6.0, 'hut': 3.2, 'shed': 3.0, 'garage': 3.0, 'roof': 4.0}.get(kind, 6.5 if (u1 - u0) * (v1 - v0) > 60 else 3.5)     # an old pass hotel: three storeys
    roof = t.get('roof:shape', 'gabled' if kind not in ('roof',) else 'flat')
    if roof == 'mansard': roof = 'hipped'
    return [round(um * ca - vm * sa, 2), round(um * sa + vm * ca, 2), round(u1 - u0, 2), round(v1 - v0, 2), round(a, 4), round(H, 1),
            {'flat': 0, 'gabled': 1, 'hipped': 2}.get(roof, 1), {'hotel': 1, 'church': 2, 'chapel': 2}.get(kind, 1 if (u1 - u0) * (v1 - v0) > 200 else 0), t.get('name', '')]
