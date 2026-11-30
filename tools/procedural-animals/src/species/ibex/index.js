// Alpine ibex (Capra ibex), for golden-hour-ride: the goat's body, rig and motion, heavier and shorter in the leg, grey-
// brown with a pale belly; the male's great back-sweeping horns with their knotted fronts and a short beard; the
// female's short slender horns.
import goat from '../goat/index.js';

export default {
  ...goat,
  id: 'ibex',
  name: 'Alpine ibex',
  latin: 'Capra ibex',
  variants: ['summer', 'winter'],
  variation(R, o) {
    const p = goat.variation(R, { ...o, variant: 'alpine' });
    const winter = o.variant === 'winter';
    const kid = p.age === 'juvenile', male = p.sex === 'male';
    p.variant = winter ? 'winter' : 'summer';
    p.coat = winter ? 'ibexwinter' : 'ibex';
    p.horns = kid ? { len: 0.05, base: 0.012, curve: 0.4, spread: 0.06, upright: 0.4 }
      : male ? { len: 0.6 + 0.14 * R(), base: 0.046 + 0.006 * R(), curve: 2.6 + 0.2 * R(), spread: 0.09 + 0.04 * R(), upright: 0 }
      : { len: 0.22 + 0.06 * R(), base: 0.017, curve: 1.2, spread: 0.06, upright: 0.4 };
    p.hornColor = 0x6e6050;
    p.beard = male && !kid ? 0.06 + 0.03 * R() : 0;
    p.wattles = false; p.mane = 0; p.shaggy = winter ? 0.35 : 0; p.roman = 0.2;
    p.udder = 0;
    p.size *= male ? 1.22 : 1.0;
    p.warps = p.warps.map((w) => w.type === 'legs' ? { ...w, k: w.k * 0.93 } : w.type === 'girth' ? { ...w, k: w.k * (male ? 1.14 : 1.04) } : w);
    return p;
  },
};
