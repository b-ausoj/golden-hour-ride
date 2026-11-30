"""Builds assets/gotthard.js and assets/gotthard_osm.js: the Tremola, the old cobbled road over the Gotthard Pass,
ridden from Airolo up its hairpins to the top of the pass.

Route: OpenStreetMap. Airolo to the foot of the Tremola from the OSM bicycle router; the Tremola itself (road 561)
  from its mapped ways, so the router can't send it up the new road instead.
The rest (heights, terrain, surfaces, woods and lakes) is tools/swisspass.py.
Run from the project folder:  python3 tools/build_gotthard.py   (Python 3.10 or later; about 120 MB of terrain tiles are cached in tools/.cache)
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from swisspass import build, router, overpass, chain_ways, to_lv95, ride_time, STEP

AIROLO = (46.52830, 8.61160)          # on the main street, a little before the station
STATION = (46.52857, 8.60850)         # Airolo station, 1142 m: the climb is measured from here
RIDE_SECONDS, RIDE_WATTS = 3600, 220  # the ride starts where the top is an hour away at the ride's default power
TREMOLA_FOOT = (46.5354331, 8.5849561)

latlon = router((AIROLO, TREMOLA_FOOT), 'gotthard_route.json')
ways = overpass('[out:json][timeout:120];way["highway"]["ref"="561"](46.52,8.54,46.57,8.60);out tags geom;', 'gotthard_tremola.json')
print('Tremola ways chained:', len(chain_ways(ways, TREMOLA_FOOT, latlon)), 'of', len(ways))

def start(line, hts, top):            # an hour below the top of the pass, on the road up from Airolo station
    sE, sN = to_lv95(*STATION)
    k = min(range(len(line)), key=lambda k: (line[k][0] - sE) ** 2 + (line[k][1] - sN) ** 2)
    print('Airolo station at %.0f m' % hts[k])
    while ride_time(hts, k, top, RIDE_WATTS) > RIDE_SECONDS: k += 4
    return k

build({'key': 'gotthard', 'name': 'Gotthard Pass by the Tremola', 'latlon': latlon, 'start': start, 'runout': 700,
       'bridge_bbox': (46.52, 8.54, 46.57, 8.62), 'bbox': (46.525, 8.55, 46.575, 8.62),
       'sunAz': -5, 'sunElev': 18, 'snow': [2480, 2760], 'top': 'Passo del San Gottardo',
       'sounds': lambda at, s, t: {'bed': ['birds', 0.3], 'at': [['church', at(s + 150), -1, 260, 620, 1], ['pines', at(2300), 1, 30, 160, 0.35],
                                   ['cowbells', at(4600), 1, 80, 320, 0.75], ['stream', at(9200), -1, 35, 200, 0.55]]}})
