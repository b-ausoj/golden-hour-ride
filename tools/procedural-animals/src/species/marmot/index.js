// Alpine marmot (Marmota marmota), for golden-hour-ride: the rat's body, rig and motion scaled up to a marmot and
// rebuilt in proportion (a heavy round body on short legs, a broad blunt head with small ears, short whiskers, a
// short bushy tail), grizzled grey-brown with a dark head and a pale muzzle. The rat's rear action is the marmot
// sitting up to watch.
import rat from './../rat/index.js';

export default {
  ...rat,
  id: 'marmot',
  name: 'Alpine marmot',
  latin: 'Marmota marmota',
  variants: ['summer'],
  variation(R, o) {
    const p = rat.variation(R, { ...o, variant: 'wild' });
    p.variant = 'summer';
    p.colour = 'marmot';
    p.size *= 2.3;
    p.tail *= 0.42; p.tailThick *= 2.6; p.furryTail = true;
    p.ear *= 0.42; p.earWidth *= 1.1;
    p.headWidth *= 1.22; p.muzzle *= 0.72; p.whisker *= 0.5;
    p.blaze = 0; p.coatWarmth *= 0.4;
    p.warps = p.warps.map((w) => w.type === 'legs' ? { ...w, k: w.k * 0.88 } : w.type === 'girth' ? { ...w, k: w.k * 1.32 } : w.type === 'length' ? { ...w, k: w.k * 0.96 } : w);
    return p;
  },
};
