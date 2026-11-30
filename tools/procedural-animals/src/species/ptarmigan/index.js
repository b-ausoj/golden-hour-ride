// Rock ptarmigan (Lagopus muta), for golden-hour-ride: the chicken's body, rig, feathers and motion made into a small
// plump grouse of the high Alps (short feathered legs, a short neck and tail, only a little red comb over the eye),
// mottled grey-brown with white wings and belly in summer, white with a black tail in winter. Like a hen it walks,
// and when flushed it whirrs off low over the ground.
import chicken from '../chicken/index.js';
import { chickenJoints } from '../chicken/rig.js';

export default {
  ...chicken,
  id: 'ptarmigan',
  name: 'Rock ptarmigan',
  latin: 'Lagopus muta',
  variants: ['summer', 'winter'],
  variation(R, o) {
    const p = chicken.variation(R, { ...o, variant: 'leghorn', age: o.age === 'juvenile' ? 'adult' : o.age });
    const winter = o.variant === 'winter';
    p.breed = winter ? 'ptarmiganwinter' : 'ptarmigan';
    p.variant = winter ? 'winter' : 'summer';
    Object.assign(p.form, { comb: 0.32, combH: 0.3, combFlop: 0, wattle: 0, earlobe: 0.3, spur: 0, sickles: 0, up: -4, tailUp: 6,
      legK: 0.72, femurK: 0.85, tarK: 0.62, hipK: 0.95, neckK: 0.78, headK: 1.05, recK: 0.62, fluff: 1.18 });
    p.size = 0.62 * (0.95 + 0.1 * R());
    const HO = chickenJoints(p.form)._headO;
    p.warps = [{ type: 'girth', k: 1.08, cy: 0.18, z0: -0.12, z1: 0.1, fade: 0.04 }, { type: 'scaleAbout', c: HO, k: 1, r0: 0.03, r1: 0.06 }];
    return p;
  },
};
