// Chamois (Rupicapra rupicapra), for golden-hour-ride: the goat's body, rig and motion at chamois proportions (long
// legs, a slim barrel, a short tail), the white face with its black eye bands, and the short hooked horns that rise
// straight from the brow and bend back at the tip. Summer: tawny with a dark dorsal line; winter: near-black.
import goat from '../goat/index.js';

export default {
  ...goat,
  id: 'chamois',
  name: 'Chamois',
  latin: 'Rupicapra rupicapra',
  variants: ['summer', 'winter'],
  variation(R, o) {
    const p = goat.variation(R, { ...o, variant: 'alpine' });
    const winter = o.variant === 'winter';
    const kid = p.age === 'juvenile', male = p.sex === 'male';
    p.variant = winter ? 'winter' : 'summer';
    p.coat = winter ? 'chamoiswinter' : 'chamois';
    p.horns = kid ? { len: 0.03, base: 0.008, curve: 0.4, spread: 0.02, upright: 4 } : { len: (male ? 0.2 : 0.17) + 0.04 * R(), base: male ? 0.014 : 0.011, curve: 2.7, pow: 4.5, spread: 0.025, upright: 5 };
    p.hornColor = 0x161210;
    p.beard = 0; p.wattles = false; p.mane = 0; p.heavy = 0; p.roman = 0;
    p.udder = 0;
    p.shaggy = winter ? 0.45 : 0;
    p.size *= 0.98;
    p.warps = p.warps.map((w) => w.type === 'legs' ? { ...w, k: w.k * 1.1 } : w.type === 'girth' ? { ...w, k: w.k * 0.88 } : w.type === 'length' ? { ...w, k: w.k * 0.96 } : w);
    return p;
  },
};
