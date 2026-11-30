"""Builds assets/rapperswil.js and assets/rapperswil_osm.js: a lap of the Ironman 70.3 Switzerland bike course at
Rapperswil-Jona. Out along the Obersee to Schmerikon, up the Witches' Hill, through the woods and up "The Beast" to
Goldingen, down to Laupen, back over Ermenswil and Eschenbach to the lake, and along it to Rapperswil, where the race
turns round the roundabout at Oberseestrasse and Busskirchstrasse for its second lap. The road by the lake is ridden out
and back: on the way home the ride keeps to the road it came out on.

Route: the race's own GPX of the 2025 course (ironman.com, drawn on SchweizMobil), one lap of its two, closed by the
roundabout as OpenStreetMap maps it. The rest (heights, terrain, surfaces, woods and lakes) is tools/swisspass.py; no
buildings are drawn.
Run from the project folder:  python3 tools/build_rapperswil.py   (Python 3.10 or later; downloads are cached in tools/.cache)
"""
import math, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from swisspass import build, get, overpass, to_lv95, to_wgs

GPX = 'https://www.ironman.com/sites/default/files/2025-03/IRONMAN%2070.3%20Switzerland%20Bike%20Course%202025%20start%20to%20finish.gpx'
TURN = (47.22233, 8.83272)                       # the race's turning point: the roundabout at Oberseestrasse, Busskirchstrasse and Helvetiastrasse

pts = [(float(a), float(b)) for a, b in re.findall(r'lat="([\d.]+)"\s+lon="([\d.]+)"', get(GPX, 'rapperswil_bike_2025.gpx').decode())]
L = [to_lv95(*p) for p in pts]
cum = [0]
for a, b in zip(L, L[1:]): cum.append(cum[-1] + math.dist(a, b))
T = to_lv95(*TURN)
# the lap: from where the course first passes the turning point to where it turns there, about 42 km on
i0 = min(range(len(L)), key=lambda i: math.dist(L[i], T) + (1e9 if cum[i] > 5000 else 0))
i1 = min(range(len(L)), key=lambda i: math.dist(L[i], T) + (1e9 if not 38000 < cum[i] < 46000 else 0))
lap = L[i0:i1 + 1]
lc = [c - cum[i0] for c in cum[i0:i1 + 1]]
total = lc[-1]
print('lap from the GPX: %.1f km' % (total / 1000))

# on the way home along the lake, keep to the line the course came out on, so the two are one road
out = [k for k in range(len(lap)) if lc[k] < total / 3]
def snap(p):
    best = None
    for a, b in zip(out, out[1:]):
        (x1, y1), (x2, y2) = lap[a], lap[b]; l2 = (x2 - x1) ** 2 + (y2 - y1) ** 2 or 1
        t = max(0, min(1, ((p[0] - x1) * (x2 - x1) + (p[1] - y1) * (y2 - y1)) / l2)); q = (x1 + t * (x2 - x1), y1 + t * (y2 - y1))
        d = math.dist(p, q)
        if best is None or d < best[0]: best = (d, q)
    return best[1] if best[0] < 15 else p
lap = [snap(p) if lc[k] > total * 2 / 3 else p for k, p in enumerate(lap)]

# round the roundabout, anticlockwise as the traffic goes, from where the course comes in back to where it leaves
ring = next(w for w in sorted(overpass('[out:json][timeout:60];way["junction"="roundabout"](around:60,%f,%f);out geom;' % TURN, 'rapperswil_roundabout.json'),
                              key=lambda w: min(math.dist(to_lv95(q['lat'], q['lon']), T) for q in w['geometry'])))
R = [to_lv95(q['lat'], q['lon']) for q in ring['geometry']]
if R[0] == R[-1]: R = R[:-1]
k = min(range(len(R)), key=lambda j: math.dist(R[j], lap[-1]))
lap += R[k:] + R[:k + 1]
latlon = [to_wgs(E, N) for E, N in lap]

lat, lon = [p[0] for p in latlon], [p[1] for p in latlon]
box = (round(min(lat) - 0.006, 3), round(min(lon) - 0.008, 3), round(max(lat) + 0.006, 3), round(max(lon) + 0.008, 3))
build({'key': 'rapperswil', 'name': 'Ironman 70.3 Rapperswil', 'route_credit': 'Route: the IRONMAN 70.3 Switzerland bike course (ironman.com), its turning point © OpenStreetMap contributors.', 'latlon': latlon, 'loop': True, 'twoway': True, 'bbox': box,
       'cell': 12.5, 'despike': True,
       'sunAz': -75, 'sunElev': 12,              # a real golden hour: the land is open to the west, and so low a sun leaves only a thirtieth of the lap in shadow
       'snow': [2600, 2900], 'glaciers': False, 'houses': [], 'extra': {'lowland': True},
       'sounds': lambda at, s, t: {'bed': ['birds', 0.3], 'at': [['church', at(1500), 1, 180, 520, 0.6], ['cowbells', at(12500), 1, 90, 360, 0.7],
                                   ['stream', at(14500), -1, 60, 320, 0.7], ['pines', at(17000), 1, 40, 200, 0.35], ['cowbells', at(22000), -1, 90, 360, 0.7],
                                   ['church', at(27500), 1, 180, 520, 0.6], ['cowbells', at(30500), 1, 90, 360, 0.6]]}})
