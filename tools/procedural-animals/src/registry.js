// Species registry. String ids resolve through loaders (dynamic imports), so a bundler only pulls in
// the species a game actually asks for. Species modules can also be imported and registered
// directly: `import wolf from 'procedural-animals/species/wolf'; createAnimal(wolf, ...)`.
const loaders = {
  chamois: () => import('./species/chamois/index.js'),
  chicken: () => import('./species/chicken/index.js'),
  cow: () => import('./species/cow/index.js'),
  deer: () => import('./species/deer/index.js'),
  fox: () => import('./species/fox/index.js'),
  goat: () => import('./species/goat/index.js'),
  hare: () => import('./species/hare/index.js'),
  ibex: () => import('./species/ibex/index.js'),
  marmot: () => import('./species/marmot/index.js'),
  ptarmigan: () => import('./species/ptarmigan/index.js'),
  rabbit: () => import('./species/rabbit/index.js'),
  rat: () => import('./species/rat/index.js'),
  reddeer: () => import('./species/reddeer/index.js'),
  roedeer: () => import('./species/roedeer/index.js'),
  sheep: () => import('./species/sheep/index.js'),
};
const loaded = new Map();

export function registerSpecies(mod) {
  const s = mod.default || mod;
  loaded.set(s.id, s);
  return s;
}

export async function loadSpecies(id) {
  if (typeof id === 'object' && id) return registerSpecies(id);
  if (loaded.has(id)) return loaded.get(id);
  const l = loaders[id];
  if (!l) throw new Error(`procedural-animals: unknown species "${id}". Known: ${listSpecies().join(', ')}`);
  return registerSpecies(await l());
}

export function getLoadedSpecies(id) { return loaded.get(id); }
export function listSpecies() { return [...new Set([...Object.keys(loaders), ...loaded.keys()])]; }
export function addLoader(id, fn) { loaders[id] = fn; }
