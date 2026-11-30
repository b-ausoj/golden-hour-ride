#!/bin/sh
# Bundles the procedural animals (tools/procedural-animals, MIT, with the Swiss species added) into assets/:
#   assets/animals.js         the library as one ES module; it imports 'three' from the page's import map
#   assets/animals-worker.js  the Web Worker that builds the animals off the main thread (carries its own copy of three)
# Needs Node and npm; esbuild and three are fetched into tools/procedural-animals/node_modules (not committed).
set -e
cd "$(dirname "$0")/procedural-animals"
[ -x node_modules/.bin/esbuild ] || npm install --no-save --no-package-lock --silent esbuild@0.28.2 three@0.160.0
B="/*! procedural animals for three.js, (c) Majid Manzarpour, MIT licence (tools/procedural-animals/LICENSE); Swiss species added for Golden Hour Ride */"
node_modules/.bin/esbuild src/index.js --banner:js="$B" --bundle --format=esm --external:three --minify --target=es2022 --outfile=../../assets/animals.js
node_modules/.bin/esbuild src/worker.js --banner:js="$B" --bundle --format=iife --minify --target=es2022 --outfile=../../assets/animals-worker.js
