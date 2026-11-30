"""Builds the Grosse Scheidegg from both sides, each a course of its own:
  assets/scheidegg_grindelwald.js (and _osm.js): from Grindelwald station past the Hotel Wetterhorn, under the
      Wetterhorn's north face, to the top of the pass
  assets/scheidegg_meiringen.js (and _osm.js): from Willigen above Meiringen, up the hairpins by the Reichenbach Falls,
      past Rosenlaui and Schwarzwaldalp, to the top
The road is closed to cars (only the post bus uses it): one narrow lane with no lines, and the courses say so.

Route: the shortest way on the mapped roads alone (the bicycle router takes footpaths up the hairpins above Willigen and
steep lanes out of Grindelwald, where the post bus keeps to the road). The rest (heights, terrain, tunnels, surfaces, woods, glaciers and lakes) is
tools/swisspass.py.
Run from the project folder:  python3 tools/build_scheidegg.py [grindelwald|meiringen]   (Python 3.10 or later; terrain
tiles are cached in tools/.cache)
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from swisspass import build, road_router, to_lv95

TOP = (46.65588, 8.10187)              # Grosse Scheidegg, 1962 m
NARROW = {'roadHalf': 1.9, 'unmarked': True}
COURSES = {
    'grindelwald': dict(
        via=[(46.62407, 8.03436), (46.62451, 8.04367), (46.62518, 8.04619), (46.63218, 8.07141), TOP, (46.6585, 8.1080)],    # Grindelwald station, along the Dorfstrasse, up the Obere Gletscherstrasse past the Hotel Wetterhorn, the top, a little way down the far side
        begin=(46.62407, 8.03436), name='Grosse Scheidegg from Grindelwald',
        sun=(-80, 16),           # an evening sun low in the west: the Grindelwald side is open that way (under a fiftieth of the road in shadow), and it lights the Wetterhorn's north face
        houses=['Hotel Wetterhorn', 'Berghotel Grosse Scheidegg'],
        sounds=lambda at, s, t: {'bed': ['birds', 0.25], 'at': [['church', at(s + 150), -1, 180, 520, 0.8], ['cowbells', at(s + 2500), 1, 90, 360, 0.75],
                                 ['stream', at(s + 3300), 1, 60, 320, 0.8], ['cowbells', at(s + 6500), -1, 90, 360, 0.7], ['cowbells', at(s + 9200), 1, 90, 360, 0.6]]}),
    'meiringen': dict(
        via=[(46.72736, 8.18427), (46.71242, 8.18235), (46.68029, 8.15349), (46.67576, 8.13376), TOP, (46.6542, 8.0960)],     # Meiringen, Zwirgi, Rosenlaui, Schwarzwaldalp, the top, a little way down
        begin=(46.717839, 8.192148), name='Grosse Scheidegg from Meiringen',                  # Willigen, where the road leaves the Grimsel road
        sun=(-50, 30),           # the Reichenbach valley is deep: an afternoon sun in the south-west, high enough to leave only an eighth of the road in shadow
        houses=[[534837457, 'Hotel Rosenlaui'], [275383618, 'Schwarzwaldalp'], 'Berghotel Grosse Scheidegg'],
        sounds=lambda at, s, t: {'bed': ['birds', 0.25], 'at': [['church', at(s + 60), 1, 180, 520, 0.6], ['stream', at(s + 2600), 1, 80, 420, 1],
                                 ['pines', at(s + 5000), -1, 40, 200, 0.35], ['stream', at(s + 8400), -1, 60, 320, 0.9], ['cowbells', at(s + 11500), 1, 90, 360, 0.75],
                                 ['cowbells', at(s + 14500), -1, 90, 360, 0.6]]}),
}

for side in sys.argv[1:] or COURSES:
    c = COURSES[side]
    lat, lon = [p[0] for p in c['via']], [p[1] for p in c['via']]
    box = (round(min(lat) - 0.006, 3), round(min(lon) - 0.008, 3), round(max(lat) + 0.006, 3), round(max(lon) + 0.008, 3))
    latlon = road_router(c['via'], box, f'scheidegg_{side}_roads.json')
    E0, N0 = to_lv95(*c['begin'])
    build({'key': f'scheidegg_{side}', 'name': c['name'], 'latlon': latlon, 'runout': 500, 'bbox': box,
           'start': lambda line, hts, top: min(range(len(line)), key=lambda k: (line[k][0] - E0) ** 2 + (line[k][1] - N0) ** 2),
           'cell': 12.5 if side == 'meiringen' else 10, 'despike': True,
           'sunAz': c['sun'][0], 'sunElev': c['sun'][1],
           'snow': [2700, 3000], 'top': 'Grosse Scheidegg', 'glaciers': True, 'extra': NARROW,
           'houses': c['houses'], 'sounds': c['sounds']})
