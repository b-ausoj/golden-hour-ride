// Roe deer (Capreolus capreolus), for golden-hour-ride: the deer's body, rig and motion at roe size and build (small,
// a short body on slim legs), foxy red in summer and grey-brown in winter, the pale rump patch with the tail hidden in
// it, no white throat bib or eye ring, and the buck's short upright three-pointed antlers.
import deer from '../deer/index.js';

export default {
  ...deer,
  id: 'roedeer',
  name: 'Roe deer',
  latin: 'Capreolus capreolus',
  variants: ['summer', 'winter'],
  variation(R, o) {
    const winter = o.variant === 'winter';
    const p = deer.variation(R, { ...o, variant: winter ? 'winter' : 'summer' });
    const fawn = p.age === 'juvenile', buck = p.sex === 'male' && !fawn;
    p.variant = winter ? 'winter' : 'summer';
    p.coat = winter ? 'roewinter' : 'roesummer';
    // bucks cast their antlers in late autumn and grow them in velvet over the winter
    p.antlers = buck ? {
      spike: false, beam: 0.2 + 0.04 * R(), base: 0.012, spread: 0.5, rise: 1, curl: 1, burr: [0.022, 0.045, -0.02],
      path: [[0, 0, 0], [0.12, 0.35, -0.02], [0.2, 0.7, 0.0], [0.22, 1, 0.04]],
      tines: [[0.5, 0.06 + 0.02 * R(), 0.2], [0.75, 0.05 + 0.02 * R(), -0.3]], seed: Math.floor(R() * 1e6), points: 6, velvet: winter,
    } : null;
    p.neck = 0;
    p.rump = 0.075; p.rumpTop = 0.8; p.tailScale = 0.25; p.throat = 0; p.eyeRing = 0;
    p.size *= 0.74;
    p.warps = p.warps.map((w) => w.type === 'length' ? { ...w, k: w.k * 0.94 } : w.type === 'legs' ? { ...w, k: w.k * 0.97 } : w);
    return p;
  },
};
