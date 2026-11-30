"""Builds assets/grimsel.js and assets/grimsel_osm.js: the Grimsel Pass from Guttannen, up the Haslital past Handegg,
the Räterichsboden and Grimsel lakes and their dams to the top of the pass by the Totensee.

Route: the main road (route 6) as OpenStreetMap maps it, followed way by way from Guttannen over the top and a little
way down the far side, except where a tunnel is closed to bicycles: round that, the way the bicycle router goes (the old
road). (The router alone would also leave the road at Handegg for a steep lane through the hotel's grounds, where the
road itself runs through a short tunnel that bicycles may use.) The rest (heights, terrain, tunnels, surfaces, woods, glaciers and
lakes) is tools/swisspass.py.
Run from the project folder:  python3 tools/build_grimsel.py   (Python 3.10 or later; terrain tiles are cached in tools/.cache)
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import math
from swisspass import build, overpass, chain_ways, router, to_lv95

GUTTANNEN = (46.65531, 8.28836)        # Guttannen post office, 1057 m
ways = overpass('[out:json][timeout:120];way["highway"~"^(primary|primary_link)$"]["ref"="6"](46.555,8.27,46.66,8.35);out tags geom;', 'grimsel_main.json')
ends = [(round(p['lat'], 7), round(p['lon'], 7)) for w in ways for p in (w['geometry'][0], w['geometry'][-1])]
first = min(ends, key=lambda q: (q[0] - GUTTANNEN[0]) ** 2 + (q[1] - GUTTANNEN[1]) ** 2)      # the village's end of the road: it runs on over the top
latlon = [first]; chain_ways(ways, first, latlon)
for w in ways:
    if w['tags'].get('tunnel') and w['tags'].get('bicycle') == 'no':
        g = [(p['lat'], p['lon']) for p in w['geometry']]
        near = lambda q: min(range(len(latlon)), key=lambda k: (latlon[k][0] - q[0]) ** 2 + (latlon[k][1] - q[1]) ** 2)
        a, b = sorted((near(g[0]), near(g[-1])))
        a, b = max(0, a - 3), min(len(latlon) - 1, b + 3)         # a little before and after, on the open road
        latlon = latlon[:a] + router((latlon[a], latlon[b]), f'grimsel_bypass_{w["id"]}.json') + latlon[b + 1:]
lat, lon = [p[0] for p in latlon], [p[1] for p in latlon]
box = (round(min(lat) - 0.006, 3), round(min(lon) - 0.008, 3), round(max(lat) + 0.006, 3), round(max(lon) + 0.008, 3))

def start(line, hts, top):
    E, N = to_lv95(*GUTTANNEN)
    return min(range(len(line)), key=lambda k: (line[k][0] - E) ** 2 + (line[k][1] - N) ** 2)

# A late morning sun a little east of south: the Haslital is deep and runs north and south, and lower or further west
# the ridges above it leave a third of the climb in shadow; from here, under a sixth.
build({'key': 'grimsel', 'name': 'Grimsel Pass from Guttannen', 'latlon': latlon, 'start': start, 'runout': 600, 'bbox': box,
       'cell': 12.5,                                  # 17 km of ground: a coarser grid than the other passes', so it loads as fast
       'sunAz': 15, 'sunElev': 32,
       'snow': [2700, 3000], 'top': 'Grimselpass', 'glaciers': True, 'despike': True,
       'houses': ['Handegg', [78395474, 'Grimsel Hospiz'], 'Hotel Grimselpasshöhe', 'Hotel Alpenrösli', 'Hôtel Grimselblick'],      # only the pass's iconic hotels
       'sounds': lambda at, s, t: {'bed': ['birds', 0.25], 'at': [['church', at(s + 80), -1, 180, 520, 0.8], ['stream', at(s + 900), 1, 60, 320, 0.8],
                                   ['stream', at(s + 6800), 1, 80, 420, 1], ['pines', at(s + 4000), -1, 40, 200, 0.35], ['cowbells', at(s + 15200), -1, 90, 360, 0.6]]}})
