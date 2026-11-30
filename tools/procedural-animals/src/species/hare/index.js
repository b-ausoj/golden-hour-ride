// Hares (Lepus), for golden-hour-ride: the rabbit's body, rig and motion at hare size and build (a larger, leaner body
// on long legs, long black-tipped ears). Variants: the brown hare (Lepus europaeus) of the valleys, and the mountain
// hare (Lepus timidus) of the high Alps in its grey-brown summer coat or its white winter coat.
import rabbit from '../rabbit/index.js';

export default {
  ...rabbit,
  id: 'hare',
  name: 'Hare',
  latin: 'Lepus',
  variants: ['brown', 'mountain', 'mountainwinter'],
  variation(R, o) {
    const p = rabbit.variation(R, { ...o, variant: 'wild' });
    const v = ['brown', 'mountain', 'mountainwinter'].includes(o.variant) ? o.variant : 'brown';
    p.variant = v;
    p.colour = v === 'brown' ? 'brownhare' : v === 'mountain' ? 'mtnharesummer' : 'mtnharewinter';
    p.coatWarmth *= 0.4; p.coatLightness *= 0.4;
    p.earLen *= v === 'brown' ? 1.35 : 1.05;
    p.size *= v === 'brown' ? 1.4 : 1.3;
    p.warps = p.warps.map((w) => w.type === 'legs' ? { ...w, k: w.k * 1.22 } : w.type === 'length' ? { ...w, k: w.k * 1.06 } : w.type === 'girth' ? { ...w, k: w.k * 0.92 } : w);
    return p;
  },
};
