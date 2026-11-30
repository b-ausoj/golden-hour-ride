# Procedural animals (vendored)

A trimmed copy of [three.js procedural animals](https://github.com/majidmanzarpour/threejs-procedural-animals) by Majid Manzarpour (MIT, see `LICENSE`), taken at upstream commit `c95ae49`. The ride uses it for its wildlife and alp-farm herds.

Only the core and the species the ride builds on are kept. Changes for the ride:

- New species, each built on an upstream one:

  | Species | Built on | Variants |
  |---|---|---|
  | `chamois` | goat | summer, winter |
  | `ibex` | goat | summer, winter |
  | `roedeer` | deer | summer, winter |
  | `reddeer` | deer | summer, winter |
  | `hare` | rabbit | brown, mountain, mountain in winter |
  | `marmot` | rat | summer |
  | `ptarmigan` | chicken | summer, winter |

- New breeds on upstream species:
  - Cattle: Braunvieh, Simmental, Eringer.
  - Goat: Valais Blackneck.
  - Sheep: Valais Blacknose, Brown-headed.
- New optional settings on upstream species, used by the new ones:
  - Goat horns: `upright` and `pow`.
  - Deer: antler `path`, `rump`, `tailScale`, `throat` and `eyeRing`.
  - Rat: a furred tail.
- `src/core/render/compat.js` adapts the shaders to older three.js releases. The ride runs three r160.
- `src/registry.js` lists only the species kept here.

`tools/build-animals.sh` bundles this into `assets/animals.js` and `assets/animals-worker.js`. Run it after changing anything here.
