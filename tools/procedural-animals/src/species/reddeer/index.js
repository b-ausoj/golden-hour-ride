// Red deer (Cervus elaphus), for golden-hour-ride: the deer's body, rig and motion at red deer size and build (large,
// a long neck, a heavy stag with a mane), red-brown in summer and grey-brown in winter, the buff rump patch and short
// tail, no white bib or eye ring, and the stag's long antlers sweeping up and back with brow, bez and trez tines and a
// crown at the top.
import deer from '../deer/index.js';

export default {
  ...deer,
  id: 'reddeer',
  name: 'Red deer',
  latin: 'Cervus elaphus',
  variants: ['summer', 'winter'],
  variation(R, o) {
    const winter = o.variant === 'winter';
    const p = deer.variation(R, { ...o, variant: winter ? 'winter' : 'summer' });
    const calf = p.age === 'juvenile', stag = p.sex === 'male' && !calf;
    p.variant = winter ? 'winter' : 'summer';
    p.coat = winter ? 'redwinter' : 'redsummer';
    if (stag) {
      const big = 0.75 + 0.25 * R();
      const tines = [[0.06, 0.2 * big, 0.1], [0.13, 0.17 * big, 0.1], [0.42, 0.2 * big, 0.25], [0.85, 0.14 * big, 0.3], [0.94, 0.12 * big, -0.2]];
      p.antlers = { spike: false, beam: 0.75 + 0.2 * big, base: 0.03, spread: 1.0, rise: 1, curl: 1, burr: [0.026, 0.045, -0.025],
        path: [[0, 0, 0], [0.14, 0.25, -0.12], [0.28, 0.5, -0.22], [0.34, 0.74, -0.24], [0.3, 0.95, -0.12]],
        tines, seed: Math.floor(R() * 1e6), points: 2 * (tines.length + 1), velvet: false };
      p.neck = winter ? 1 : 0.6;
    } else p.antlers = null;
    p.rump = 0.07; p.rumpTop = 0.78; p.tailScale = 0.55; p.throat = 0; p.eyeRing = 0;
    p.size *= stag ? 1.38 : 1.22;
    p.warps = p.warps.map((w) => w.type === 'length' ? { ...w, k: w.k * 1.04 } : w);
    return p;
  },
};
