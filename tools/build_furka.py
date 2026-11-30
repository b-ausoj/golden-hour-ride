"""Builds assets/furka.js and assets/furka_osm.js: the Furka Pass from Gletsch, up the hairpins past the Rhône Glacier
and the Hotel Belvédère to the top of the pass.

Route: the OpenStreetMap bicycle router, from Gletsch post office by the Belvédère to the top and a little way down the
far side. The rest (heights, terrain, surfaces, woods, glaciers and lakes) is tools/swisspass.py.
Run from the project folder:  python3 tools/build_furka.py   (Python 3.10 or later; terrain tiles are cached in tools/.cache)
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from swisspass import build, router, to_lv95

GLETSCH = (46.56199, 8.36108)          # Gletsch post office, 1758 m, where the Grimsel and Furka roads part
BELVEDERE = (46.57672, 8.38844)        # the Hotel Belvédère's bus stop, on the hairpin by the glacier
TOP = (46.57269, 8.41518)              # Furkapass, 2429 m
FURKABLICK = (46.5762, 8.4215)         # Hotel Furkablick, just over the top: the road runs on past it

latlon = router((GLETSCH, BELVEDERE, TOP, FURKABLICK), 'furka_route.json')
lat, lon = [p[0] for p in latlon], [p[1] for p in latlon]
box = (round(min(lat) - 0.006, 3), round(min(lon) - 0.008, 3), round(max(lat) + 0.006, 3), round(max(lon) + 0.008, 3))

def start(line, hts, top):
    E, N = to_lv95(*GLETSCH)
    return min(range(len(line)), key=lambda k: (line[k][0] - E) ** 2 + (line[k][1] - N) ** 2)

# The sun of a late summer afternoon in the west-south-west, high enough (22 degrees) to clear the ridge over Gletsch,
# which stands 17 degrees high that way from the first hairpins (and 38 to the south): so the climb starts in the light.
build({'key': 'furka', 'name': 'Furka Pass from Gletsch', 'latlon': latlon, 'start': start, 'runout': 700, 'bbox': box,
       'sunAz': -70, 'sunElev': 22, 'snow': [2650, 2950], 'top': 'Furkapass', 'glaciers': True,
       'houses': ['Belvedere', 'Hôtel Glacier du Rhône', 'Hotel Furkablick'],      # only the pass's iconic hotels: the land is otherwise left bare
       'sounds': lambda at, s, t: {'bed': ['birds', 0.25], 'at': [['stream', at(s + 120), -1, 40, 260, 0.7], ['church', at(s + 60), -1, 180, 520, 0.8],
                                   ['cowbells', at(s + 2600), 1, 90, 360, 0.75], ['stream', at(s + 5300), -1, 60, 320, 0.8], ['cowbells', at(s + 8200), -1, 90, 360, 0.6]]}})
