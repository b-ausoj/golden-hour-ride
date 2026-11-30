# Golden Hour Ride

A proof-of-concept indoor cycling ride that runs in the browser (Three.js, one `index.html`).

Live: https://golden-hour-ride.space.fast/ · Leckhampton loop: https://golden-hour-ride.space.fast/?course=leckhampton · The Four Seasons: https://golden-hour-ride.space.fast/?season=autumn

## What's in it

- The Four Seasons: a 5.2 km country lane through an avenue of trees, past a lake, a wheat field, a flower meadow, a field of rape and a lone tree on a hill. Each lap moves on one season: the leaves turn and fall, snow settles, blossom comes, then summer. The weather follows the year (a spring shower, autumn mist, the first snow), and so does the sound. Choose it under the course button; the season buttons in Settings choose where in the year the ride begins. It keeps its own lap times, ghost and ride log.
- Eight more courses: an invented mountain valley, a real 11.9 km Leckhampton loop built from Environment Agency lidar, dressed as the 19th-century hill (sheep, hay stooks, quarry smoke), and the Gotthard Pass: the Tremola's hairpins from just above Airolo to the top of the pass, 12.4 km and 917 m up, built from swisstopo's 2 m terrain model and coloured from its aerial photographs, with the lakes at the top, scree, old snow on the peaks, pines low down and tussocks of scanned mountain grass along the verges. The road is paved as OpenStreetMap maps it: granite setts laid in arcs for most of the hairpins (7.1 km of the climb), tarmac lower down and by the hospice. It takes about an hour at 220 W. You ride on the right, and the pass is ridden one way: over the top, the lap ends and the ride begins again at the foot. And the Furka Pass from Gletsch: 10.5 km and 672 m up its hairpins to the top at 2429 m, past the Hotel Belvédère on its bend above the Rhône Glacier, built the same way, with the glaciers as OpenStreetMap maps them and three historic hotels (the Belvédère, the Hôtel Glacier du Rhône at Gletsch and the Hotel Furkablick at the top), each modelled from photographs of it on its mapped footprint, with its stonework, shutters, lettering and roof; no other buildings are drawn. It takes about 45 minutes at 220 W. And the Grimsel Pass from Guttannen: 18 km and 1110 m up the Haslital, past Handegg, the Räterichsboden and Grimsel lakes and their dams to the top by the Totensee at 2164 m, through five lamp-lit tunnels (round the long one, which is closed to bicycles, on the old road), with the Hotel Handeck, the Grimsel Hospiz on its rock above the lake, and the hotels at the top. It takes about 77 minutes at 220 W. And the Grosse Scheidegg from both sides, on its one narrow lane closed to cars: from Grindelwald (10.8 km and 928 m up, about an hour at 220 W) past the Hotel Wetterhorn under the Wetterhorn's north face, in a low evening sun; and from Willigen above Meiringen (16 km and 1342 m up, about 87 minutes) up through the spruce forest by the Reichenbach Falls, past the Hotel Rosenlaui and Schwarzwaldalp under the Engelhörner. Both end at the Berghotel on the top at 1962 m. And a lap of the Ironman 70.3 Switzerland bike course at Rapperswil-Jona (41.8 km and 550 m up, about 82 minutes at 220 W; the race rides it twice): out along the Obersee to Schmerikon, up the Witches' Hill and "The Beast" to Goldingen, down to Laupen and back by Ermenswil and Eschenbach, then along the lake again to the turning point, in a low evening sun. The lake road is ridden out and back on the same road, the woods are beech and spruce, and as on the passes no houses are drawn.
- Four looks: Golden, Overcast, Rain and Mist. Buttons at the top, keys 1–4, or by voice.
- Skip forward and back 250 m with the arrow keys. A small map in the bottom-right corner shows the course from above, north up, with where you are (and the pacer and ghost); click anywhere on its road to ride from there.
- Hide everything on screen for a clean view: the Hide info button, the H key, or say "hide". Press H, click, or say "show" to bring it back.
- Power from a slider, or from a Bluetooth trainer (Chrome or Edge). If the trainer supports resistance control (FTMS), the ride also sends it the road gradient, so climbs feel harder; the button shows "Trainer: power and gradient" or "Trainer: power only". The trainer feels half the road gradient by default; the − and + buttons beside the trainer button change that in steps of 10 %, from off to the full gradient, and the choice is kept in the browser (`?hills=` sets it for one visit). With voice on, say "easier" or "harder" to move it by 20 %, "flat" for off, or "full" for all of it. The last trainer is remembered: the button reads "Reconnect trainer" and rejoins it without the browser's device list where Chrome allows that, and a dropped connection is retried automatically.
- Your speed comes from your power against gravity, rolling resistance and air drag, for your weight plus an 8 kg bike: set the rider's weight in Settings (`?weight=` sets it for one visit). Steep climbs at low power settle at the walking pace they would outside, descents count in full, and the rider brakes above 54 km/h, so downhill speed stays sensible.
- Christmas sounds on the Christmas ride, all made in the browser: snow crunching under the tyres, a sleigh going by now and then (its bells shake faster the faster you ride), a church far down the valley ringing rounds, and a crackling fire and a music box playing Silent Night as you pass each chalet.
- On the Christmas ride, three girls build a snowman in the meadow below the first chalet, by lantern light: one lifts the head on, one rolls the next ball in, and the smallest waves the carrot.
- Also on the Christmas ride, every few minutes Father Christmas crosses the sky far off over the mountains: a spark with glitter falling behind it, and the sleigh and four reindeer just visible if you look. Faint sleigh bells cross the sky with him.
- And one Christmas star stands over the mountains, with a long ray reaching down toward the valley. It is in view as the ride begins.
- Wildlife in the Alps, now and then: an animal by the road, or one crossing it ahead of you. What you meet depends on how high the road is. Low down there are roe deer, red deer, foxes and brown hares; higher up, chamois, mountain hares and marmots (which sit up, whistle and dive into their burrows); and up on the pass, ibex and rock ptarmigan. At Christmas the mountain hares and ptarmigan are white, the chamois dark, and the marmots asleep. They are rare, roughly one every few kilometres; `?wildlife=often` brings them every hundred metres or so.
- When a new course arrives, a rider who has been before sees one small card near the course button, once: Ride it, or Later. After that a dot stays on the course button until they open it. Christmas is announced each year from 1 December to 6 January. Someone visiting for the first time is told nothing.
- Lap times, and a quiet lap target: choose Easy, Steady or Strong under Lap target in Settings (or My best, once you have finished a lap). At each quarter of the lap one line of text says how you are doing against that lap time, gold when you are ahead and plain when you are behind, then fades. Your best lap on each course is kept in the browser. A lap you skip part of does not count.
- World sounds and music, made in ElevenLabs: birds, a stream, cowbells and a far church bell (sheep and a skylark on Leckhampton), each in its own place on the road, and a slow piece of music that loops with its end faded into its start. Switches and volumes are under Sound in Settings; by voice, "music on" and "music off". `tools/make-sounds.mjs` makes the sounds and `tools/finish-sounds.sh` trims them into `assets/sound/`.
- Race your ghost: ride a course for five minutes or more and stop, and your fastest ride there is kept in the browser. Turn on Ghost in Settings (or say "ghost") and a see-through rider rides it again beside you.
- Use your phone as a gear shifter: open Connect bike, choose Pair phone and scan the code. Tap Weather, Pacer or Sound on the phone for their choices. When you stop, the phone shows what the ride came to, with your lap times, and can fetch the ride file from the laptop to save or share. This needs the small relay in `remote/`, so it works on the hosted site but not when the ride is run locally.

## Run it locally

```bash
python3 -m http.server 8791
```

Then open http://localhost:8791/.

## Layout

- `index.html` – the whole ride.
- `assets/` – textures, course data, and the sounds in `assets/sound/`. `textures.js` is an embedded copy of the textures, used only when the page is opened straight from disk (it leaves out the Swiss passes' setts, aerial photos and grass, so opened that way the Tremola is tarmac throughout and the passes' ground is drawn, not photographed).
- `tools/` – scripts that build the Leckhampton course data and the Swiss passes' (`build_gotthard.py`, `build_furka.py`, `build_grimsel.py`, `build_scheidegg.py` and `build_rapperswil.py`, which share `swisspass.py`, run with Python 3.10 or later and cache their downloads in `tools/.cache/`), a pass's ground from aerial photos (`build_pass_ortho.py <course>`, run after it), the tussock of mountain grass (`build_alpine_grass.py`) and the spruce bough the pines are made of (`build_fir_bough.py`); each script's header gives the command to run it.
- `remote/` – the phone gear shifter: the phone page, the laptop script and a small relay on Spacefast's Zero runtime. See `remote/README.md`.
- `deploy.sh` – builds the published site from the ride plus `remote/`, and publishes it to Spacefast.

## Credits

- Textures: Poly Haven (CC0).
- Terrain: Environment Agency LiDAR Composite DTM, Open Government Licence v3.0. The Swiss passes and Rapperswil: swisstopo swissALTI3D and SWISSIMAGE, free geodata of the Swiss Confederation. The Rapperswil route: the IRONMAN 70.3 Switzerland bike course as IRONMAN publishes it.
- Roads, woodland, field boundaries, scree and lakes: © OpenStreetMap contributors, ODbL.
- 3D engine: Three.js (MIT), loaded from jsDelivr.

## Licence

The code is released under the MIT licence: see `LICENSE`. Use it, change it, build your own ride.

The MIT licence covers the code only. The course data in `assets/leckhampton.js`, `assets/leckhampton_osm.js`, `assets/gotthard.js`, `assets/gotthard_osm.js`, `assets/gotthard_ortho.jpg`, `assets/gotthard_relief.jpg` and the same four files for each of the other Swiss passes and for Rapperswil is derived from the sources credited above and stays under their terms: the Open Government Licence v3.0 for the Leckhampton terrain, swisstopo's terms for free geodata (name the source) for the Swiss terrain and photos, and the ODbL for the OpenStreetMap data. If you share or adapt that data, keep those credits.
