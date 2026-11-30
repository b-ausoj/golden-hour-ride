"""Builds a Swiss pass course's ground from survey data, over its whole terrain square:
  assets/<course>_ortho.jpg   the colour of the ground, from aerial photographs
  assets/<course>_relief.jpg  the fine relief the 10 m terrain mesh can't carry (R, G: slope east and south, from the 2 m
                              heights) and where the ground is grown over or bare (B: 1 grass, 0 rock and scree)

Source: swisstopo SWISSIMAGE (10 cm orthophotos, here their 2 m versions), free geodata of the Swiss Confederation.
The photos were taken with the sun high in the south and carry its light and shadow. The ride lights the land itself, from a
low evening sun, so that light is taken out again: the sun of the flight is found from how brightness follows the slope of the
terrain, and each pixel is divided by the light the terrain model says it had (sunlit or in a ridge's shadow).
The road itself is painted out of the photos, and the buildings: the ride draws its own road, and a photographed one beside it
would show as a pale double; a roof or a farmyard would show as bare brown ground. Run from the project folder, after the course's own script (e.g. tools/build_gotthard.py, which caches the
2 m heights in tools/.cache), with the course's name and, if you like, the year of the flight to use:
  uv run --no-project --python 3.12 --with numpy --with pillow --with scipy python tools/build_pass_ortho.py gotthard
(about 30 MB of photos are cached in tools/.cache too)
"""
import base64, json, math, os, sys, time, urllib.request, urllib.parse, urllib.error
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

CACHE = 'tools/.cache'
KEY = sys.argv[1]
# Each course's flights, best first: late summer with the sun high in the south, little old snow, short shadows. A tile
# takes the first of them that covers it. Gotthard: 2018; the later flights (2021, 2025) were flown with snow still on the
# peaks and the sun low enough to leave the north slopes in deep shadow. Furka: the square spans three cantons, flown in
# different years; 2023 (no old snow, the glacier as it is now) covers the road and most of the rest, 2018 the corners.
# Grimsel: 2023, flown with the sun highest, covers the top and the Valais side; 2018 the Haslital below; 2021 anything left.
# Grosse Scheidegg, both sides: 2024, under the Wetterhorn's shadow least and free of cloud; 2018 the corners.
FLIGHT = {'gotthard': ['2018'], 'furka': ['2023', '2018'], 'grimsel': ['2023', '2018', '2021'],
          'scheidegg_grindelwald': ['2024', '2018'], 'scheidegg_meiringen': ['2024', '2018'],
          'rapperswil': ['2019', '2022', '2023']}                 # Rapperswil: 2019, the greenest, with the fewest fields fresh cut
YEARS = sys.argv[2].split(',') if len(sys.argv) > 2 else FLIGHT.get(KEY, [])
OUT, RELIEF, PX = f'assets/{KEY}_ortho.jpg', f'assets/{KEY}_relief.jpg', 4096      # 11.2 km in 4096 pixels: 2.7 m a pixel
STAC = 'https://data.geo.admin.ch/api/stac/v0.9/collections/ch.swisstopo.swissimage-dop10/items'
UA = {'User-Agent': 'golden-hour-ride-poc'}

def get(url, name):
    path = os.path.join(CACHE, name)
    if not os.path.exists(path):
        for attempt in range(6):
            try: body = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=240).read(); break
            except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as ex:
                if attempt == 5: raise
                print('  retry', name, ex); time.sleep(5 + attempt * 10)
        open(path, 'wb').write(body)
    return path

def to_wgs(E, N):
    y, x = (E - 2600000) / 1e6, (N - 1200000) / 1e6
    lon = 2.6779094 + 4.728982 * y + 0.791484 * y * x + 0.1306 * y * x * x - 0.0436 * y ** 3
    lat = 16.9023892 + 3.238272 * x - 0.270978 * y * y - 0.002528 * x * x - 0.0447 * y * y * x - 0.0140 * x ** 3
    return lat * 100 / 36, lon * 100 / 36

src = open(f'assets/{KEY}.js').read()
course = json.loads(src[src.index(f'{KEY} = ') + len(f'{KEY} = '):].rstrip().rstrip(';'))
size, cells, (cE, cN) = course['size'], course['cells'], course['origin']
W0, S0, E1, N1 = cE - size / 2, cN - size / 2, cE + size / 2, cN + size / 2

# ---- the photos: one 1 km tile each, from as few flights as cover the square, so the light and season match
(la0, lo0), (la1, lo1) = to_wgs(W0, S0), to_wgs(E1, N1)
url, urls, page = STAC + '?' + urllib.parse.urlencode({'bbox': f'{lo0:.4f},{la0:.4f},{lo1:.4f},{la1:.4f}', 'limit': 100}), {}, 0
while url:
    d = json.load(open(get(url, f'swissimage_stac_{cE}_{cN}_{page}.json'))); page += 1
    for ft in d['features']:
        year, key = ft['id'].split('_')[1], ft['id'].split('_')[2]
        href = next(a['href'] for k, a in ft['assets'].items() if k.endswith('_2_2056.tif'))
        urls.setdefault(year, {})[key] = href
    url = next((l['href'] for l in d.get('links', []) if l.get('rel') == 'next'), None)
keys = [(i, j) for i in range(math.floor(W0 / 1000), math.ceil(E1 / 1000)) for j in range(math.floor(S0 / 1000), math.ceil(N1 / 1000))]
full = sorted(y for y, t in urls.items() if all('%d-%d' % k in t for k in keys))
which = {k: next((y for y in YEARS if '%d-%d' % k in urls.get(y, {})), None) for k in keys}
print('SWISSIMAGE tiles:', len(keys), '; flights covering them all:', full, '; using', {y: sum(v == y for v in which.values()) for y in YEARS})
gaps = [k for k in keys if which[k] is None]          # no flight has them (a square's far corner can stray off the survey): filled with the land's colour
if len(gaps) > len(keys) // 20 or any(abs((i + 0.5) * 1000 - cE) < size / 4 and abs((j + 0.5) * 1000 - cN) < size / 4 for i, j in gaps):
    sys.exit('flights %s leave %d tiles uncovered' % (YEARS, len(gaps)))
if gaps: print('tiles no flight covers, filled in:', len(gaps))
def load(ky):
    (k, y) = ky
    return k, y, np.asarray(Image.open(get(urls[y]['%d-%d' % k], 'swissimage_%d-%d_%s.tif' % (k[0], k[1], y))).convert('RGB'))
i0, j1 = math.floor(W0 / 1000), math.ceil(N1 / 1000)
mos = np.zeros(((j1 - math.floor(S0 / 1000)) * 500, (math.ceil(E1 / 1000) - i0) * 500, 3), np.uint8)
fy = np.zeros(mos.shape[:2], np.uint8)                                                     # which flight each pixel is from: its place in YEARS
both = [k for k in keys if which[k] == YEARS[0] and all('%d-%d' % k in urls.get(y, {}) for y in YEARS[1:])]
gains = {}
with ThreadPoolExecutor(6) as ex:
    for (i, j), y, im in ex.map(load, [(k, which[k]) for k in keys if which[k]]):
        mos[(j1 - 1 - j) * 500:(j1 - j) * 500, (i - i0) * 500:(i - i0 + 1) * 500] = im      # row 0 is the north edge
        fy[(j1 - 1 - j) * 500:(j1 - j) * 500, (i - i0) * 500:(i - i0 + 1) * 500] = YEARS.index(y)
    for i, j in gaps: mos[(j1 - 1 - j) * 500:(j1 - j) * 500, (i - i0) * 500:(i - i0 + 1) * 500] = np.median(mos[::50, ::50].reshape(-1, 3), 0)
    # a later flight's colour, matched to the first's over the tiles both cover (another summer, another camera)
    def lin_(a): f = a.astype(np.float32) / 255; return np.where(f <= 0.04045, f / 12.92, ((f + 0.055) / 1.055) ** 2.4)
    for y in YEARS[1:]:
        if not any(v == y for v in which.values()): continue
        pairs = [(k, YEARS[0]) for k in both] + [(k, y) for k in both]
        got = {}
        for k, yy, im in ex.map(load, pairs): got.setdefault(yy, []).append(lin_(im[::4, ::4]).reshape(-1, 3))
        a, b = np.concatenate(got[YEARS[0]]), np.concatenate(got[y])
        gains[YEARS.index(y)] = np.median(a, 0) / np.median(b, 0)
        print('flight %s matched to %s over %d tiles: gains %s' % (y, YEARS[0], len(both), np.round(gains[YEARS.index(y)], 3)))
    # Where a later flight's tiles meet the first's, a snowfield or a shadow would end in a straight line. So each later
    # flight is also loaded on the ring of tiles round its own, to fade it out across them (FEATHER below).
    ring = {}
    for f, y in enumerate(YEARS[1:], 1):
        own = {k for k in keys if which[k] == y}
        band = [k for k in keys if k not in own and '%d-%d' % k in urls.get(y, {}) and any((k[0] + a, k[1] + b) in own for a in (-1, 0, 1) for b in (-1, 0, 1))]
        if not own: continue
        m, have = np.zeros_like(mos), np.zeros(mos.shape[:2], bool)
        for (i, j), yy, im in ex.map(load, [(k, y) for k in sorted(own) + band]):
            m[(j1 - 1 - j) * 500:(j1 - j) * 500, (i - i0) * 500:(i - i0 + 1) * 500] = im; have[(j1 - 1 - j) * 500:(j1 - j) * 500, (i - i0) * 500:(i - i0 + 1) * 500] = True
        ring[f] = (m, have)
ox, oy = round((W0 - i0 * 1000) / 2), round((j1 * 1000 - N1) / 2)
photo = mos[oy:oy + round(size / 2), ox:ox + round(size / 2)].astype(np.float32) / 255     # the terrain square at 2 m, sRGB
fy = fy[oy:oy + round(size / 2), ox:ox + round(size / 2)]
lin = np.where(photo <= 0.04045, photo / 12.92, ((photo + 0.055) / 1.055) ** 2.4)        # linear light
for f, gn in gains.items(): lin = np.where((fy == f)[..., None], np.clip(lin * gn, 0, 1), lin)
if gains: photo = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - 0.055)
print('photo mosaic: %d x %d px at 2 m' % lin.shape[1::-1])

# ---- the terrain at 10 m (from the course file), and its normals
g = cells + 1
dem = np.frombuffer(base64.b64decode(course['dem']), '<u2').astype(np.float32).reshape(g, g) / 65535 * (course['demMax'] - course['demMin']) + course['demMin']
CELL = size / cells
gy, gx = np.gradient(dem, CELL)                       # rows run south (z), columns east (x)
nE, nN, nU = -gx, gy, np.ones_like(dem)               # normal in east, north, up
nl = np.sqrt(nE ** 2 + nN ** 2 + 1); nE, nN, nU = nE / nl, nN / nl, nU / nl
def sun(az, el):                                      # azimuth from north, clockwise
    a, e = math.radians(az), math.radians(el); return math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)
def lit(az, el):                                      # sunlit (1) or in a ridge's shadow (0), marching toward the sun over the 10 m grid
    sE, sN, sU = sun(az, el); vis = np.ones_like(dem); h = math.hypot(sE, sN)
    yy, xx = np.mgrid[0:g, 0:g].astype(np.float32)
    for t in np.arange(15, 3000, 15):
        px, py = xx + sE / h * t / CELL, yy - sN / h * t / CELL
        ok = (px >= 0) & (px < g - 1) & (py >= 0) & (py < g - 1)
        hz = dem[np.clip(py.round().astype(int), 0, g - 1), np.clip(px.round().astype(int), 0, g - 1)]
        vis = np.where(ok & (hz > dem + t * sU / h + 2), 0, vis)
    return vis

# ---- the sun of each flight: the direction whose light best explains the photos' brightness where that flight was used
lum10 = np.asarray(Image.fromarray((photo.mean(2) * 255).astype(np.uint8)).resize((g, g), Image.BOX), np.float32) / 255
lum10 = lum10 ** 2.2
fy10 = np.asarray(Image.fromarray(fy).resize((g, g), Image.NEAREST))
lam_all, sU_all, suns = np.zeros_like(dem), np.zeros_like(dem), {}
for f in sorted(set(np.unique(fy10))):
    sel = (fy10 == f)[::3, ::3]
    def fit(az, el):
        sE, sN, sU = sun(az, el); lam = np.clip(nE * sE + nN * sN + nU * sU, 0, 1)
        return np.corrcoef(lam[::3, ::3][sel], lum10[::3, ::3][sel])[0, 1]
    best = None
    for az in range(100, 261, 10):
        for el in range(30, 71, 5):
            r = fit(az, el)
            if best is None or r > best[0]: best = (r, az, el)
    r, az, el = best
    for daz, de in [(da, dd) for da in (-6, -3, 0, 3, 6) for dd in (-4, -2, 0, 2, 4)]:        # and a little finer
        rr = fit(az + daz, el + de)
        if rr > best[0]: best = (rr, az + daz, el + de)
    r, az, el = best
    sE, sN, sU = sun(az, el)
    on10, lam_f = fy10 == f, np.clip(nE * sE + nN * sN + nU * sU, 0, 1) * lit(az, el)
    lam_all = np.where(on10, lam_f, lam_all); sU_all = np.where(on10, sU, sU_all); suns[f] = (lam_f, sU)
    print('flight %s sun: azimuth %d, elevation %d (fit r = %.2f)' % (YEARS[f], az, el, r))
lam, sU = lam_all, sU_all

# ---- take the light out: divide by sky + sun as the terrain received it, relative to flat open ground
# (brightness alone can't give the split between sky and sun, since rock is both pale and steep: take a clear day's)
SKY = 0.3
def up(a):                                                             # the 10 m grid onto the 2 m pixels: node k is at 10k m, pixel c's centre at 2c + 1 m
    rr = (np.arange(lin.shape[0]) + 0.5) / (CELL / 2)
    return ndimage.map_coordinates(a.astype(np.float32), np.meshgrid(rr, rr, indexing='ij'), order=1, mode='nearest')
def albedo(lin, lam, sU, level=None):
    light = (SKY + (1 - SKY) * lam) / (SKY + (1 - SKY) * sU)
    light = up(light)[..., None]
    alb = lin / np.clip(light, 0.3, 1.6) ** 0.8                   # softened, so deep shadow doesn't turn to noise
    shade = np.clip(1 - light / 0.6, 0, 1)                        # in the shadows the sky's light is blue: take that back out
    grey = alb.mean(2, keepdims=True); alb = alb + (grey * np.array([1.05, 1.0, 0.92], np.float32) - alb) * shade * 0.6
    if level is None: level = np.median(lin) / np.median(alb)     # keep the overall level of the photos
    alb *= level
    return np.clip(alb, 0, 1), level
alb, level = albedo(lin, lam, sU)
FEATHER = 150                                                     # metres over which a later flight fades into the first
for f, (m, have) in ring.items():
    m, have = m[oy:oy + round(size / 2), ox:ox + round(size / 2)].astype(np.float32) / 255, have[oy:oy + round(size / 2), ox:ox + round(size / 2)]
    lf = np.clip(np.where(m <= 0.04045, m / 12.92, ((m + 0.055) / 1.055) ** 2.4) * gains[f], 0, 1)
    af, _ = albedo(lf, *suns[f], level)
    w = (np.clip(1 - ndimage.distance_transform_edt(fy != f) * 2 / FEATHER, 0, 1) * have)[..., None].astype(np.float32)
    alb = alb * (1 - w) + af * w
    print('flight %s faded in over %d m round its tiles' % (YEARS[f], FEATHER))
    del m, lf, af

# grown over or bare: the granite is pale, the turf and the woods darker and green (lichen on the rock reads as turf too);
# rock in deep shadow is blue with the sky's light, so not green
def grown(alb):
    lum = alb.mean(2) + 1e-4
    exg = (2 * alb[..., 1] - alb[..., 0] - alb[..., 2]) / (3 * lum)
    t0 = 0.02 + 0.06 * np.clip(lum / 0.12, 0, 1)                           # in shadow the colour is faint: a little green is enough
    return np.clip((exg - t0) / 0.1, 0, 1) * np.clip((0.38 - lum) / 0.12, 0, 1)

# ---- paint the road out, and the buildings: the ride draws its own road and none of the houses (but a pass's landmarks),
# and a photographed road beside it would show as a pale double, a roof or a farmyard as a patch of bare brown ground.
# Each pixel painted out takes the colour of the nearest green ground (or, with none close, of any ground), softened.
P2 = lambda x, z: ((x + size / 2) / 2, (z + size / 2) / 2)              # course metres to the 2 m pixel grid
road = Image.new('L', lin.shape[1::-1], 0); ImageDraw.Draw(road).line([P2(p[0], p[2]) for p in course['road']], fill=255, width=7, joint='curve')
on = np.asarray(road) > 0
far = ndimage.distance_transform_edt(~on) * 2                            # metres from the road's edge
lum = alb.mean(2) + 1e-4
on |= (far < 9) & (lum > 0.2) & ((2 * alb[..., 1] - alb[..., 0] - alb[..., 2]) / (3 * lum) < 0.1)     # and its pale grey edges, where the map's line is a little off
on = ndimage.binary_dilation(on, iterations=1)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from swisspass import to_lv95
roofs, nb = Image.new('L', lin.shape[1::-1], 0), 0
body = os.path.join(CACHE, f'{KEY}_osm_body.json')                      # the course's own OpenStreetMap download (its script made it)
for e in json.load(open(body))['elements'] if os.path.exists(body) else []:
    if e.get('type') == 'way' and e.get('tags', {}).get('building') and len(e.get('geometry', ())) >= 3:
        ImageDraw.Draw(roofs).polygon([P2(E - cE, cN - N) for E, N in (to_lv95(q['lat'], q['lon']) for q in e['geometry'])], fill=255); nb += 1
on |= ndimage.binary_dilation(np.asarray(roofs) > 0, iterations=2)       # with their eaves, and the yard and shadow round them
print('buildings painted out:', nb)
green = ~on & (grown(alb) > 0.5)
dg, (gy, gx) = ndimage.distance_transform_edt(~green, return_indices=True)
_, (iy, ix) = ndimage.distance_transform_edt(on, return_indices=True)
near_green = (dg * 2 < 15)[..., None]
fill = np.where(near_green, alb[gy, gx], alb[iy, ix]); del dg, gy, gx, iy, ix
fill = np.stack([ndimage.gaussian_filter(fill[..., c], 2) for c in range(3)], -1)
alb = np.where(on[..., None], fill, alb)
print('road painted out: %.0f%% of the square' % (on.mean() * 100))
srgb = np.where(alb <= 0.0031308, alb * 12.92, 1.055 * alb ** (1 / 2.4) - 0.055)
Image.fromarray((srgb * 255 + 0.5).astype(np.uint8)).resize((PX, PX), Image.LANCZOS).save(OUT, quality=86, optimize=True, progressive=True)
print('wrote', OUT, os.path.getsize(OUT) // 1024, 'KB')

# ---- the fine relief: the 2 m heights' slope, less the slope of the 10 m mesh drawn from them
def alti(k):
    f = next((n for n in sorted(os.listdir(CACHE), reverse=True) if n.startswith('alti_%d-%d_' % k)), None)
    return k, np.asarray(Image.open(os.path.join(CACHE, f)), np.float32) if f else np.full((500, 500), -9999, np.float32)     # off the survey: no data
h2 = np.zeros(mos.shape[:2], np.float32)
with ThreadPoolExecutor(6) as ex:
    for (i, j), a in ex.map(alti, keys): h2[(j1 - 1 - j) * 500:(j1 - j) * 500, (i - i0) * 500:(i - i0 + 1) * 500] = a
h2 = h2[oy:oy + round(size / 2), ox:ox + round(size / 2)]
h2 = np.where(h2 < -1000, np.nan, h2); h2 = np.where(np.isnan(h2), np.nanmedian(h2), h2)
gz2, gx2 = np.gradient(h2, 2.0)
gz1, gx1 = np.gradient(up(dem), 2.0)
fade = np.clip((far - 6) / 24, 0, 1)                                    # none by the road, where the mesh is shaped to it and not to the survey
dx, dz = (gx2 - gx1) * fade, (gz2 - gz1) * fade
print('fine relief: slope difference p50 %.2f, p95 %.2f' % tuple(np.percentile(np.hypot(dx, dz), [50, 95])))
veg = grown(alb)
veg = ndimage.gaussian_filter(np.where(far < 10, ndimage.gaussian_filter(veg, 6), veg), 0.8)     # on and by the road: like the ground around it
SL = 0.3                                                               # slope units per step of 1/255 x 2/SL: a difference of 1 (45 degrees) at the clip
rel = np.stack([0.5 + np.clip(dx * SL, -0.5, 0.5), 0.5 + np.clip(dz * SL, -0.5, 0.5), veg], -1)
Image.fromarray((rel * 255 + 0.5).astype(np.uint8)).resize((PX, PX), Image.BILINEAR).save(RELIEF, quality=90, subsampling=0, optimize=True)     # 4:4:4: the channels are separate data, not a colour
print('wrote', RELIEF, os.path.getsize(RELIEF) // 1024, 'KB; grown over: %.0f%%' % (veg.mean() * 100))
