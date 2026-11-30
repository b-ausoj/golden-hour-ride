// golden-hour-ride: the shaders are written against three r170+. On an older three (the ride runs r160) the shadow
// lookups take no intensity argument, there are no sun lights, and the physical material's blended specular colour and
// diffuse contribution are plain specularColor and diffuseColor, and shadow depth is packed into RGBA. compatGLSL rewrites a shader for the three it runs under (by looking at three's own chunks).
import * as THREE from 'three';

const chunks = Object.values(THREE.ShaderChunk);
const HAS_INTENSITY = THREE.ShaderChunk.shadowmap_pars_fragment.includes('shadowIntensity');
const has = (name) => chunks.some((c) => typeof c === 'string' && c.includes(name));
const HAS_BLENDED = has('specularColorBlended'), HAS_CONTRIB = has('diffuseContribution');
// (older three reads its shadow maps as depth packed into RGBA; a custom depth material must write it that way)
export const SHADOW_PACKING = THREE.ShaderChunk.shadowmap_pars_fragment.includes('unpackRGBAToDepth') ? THREE.RGBADepthPacking : THREE.BasicDepthPacking;
const NO_SUN = '#ifndef NUM_SUN_LIGHTS\n#define NUM_SUN_LIGHTS 0\n#endif\n#ifndef NUM_SUN_LIGHT_SHADOWS\n#define NUM_SUN_LIGHT_SHADOWS 0\n#endif\n';

export function compatGLSL(src) {
  if (!HAS_INTENSITY) src = src.replace(/\w+\.shadowIntensity,\s*/g, '');
  // (where a shader scales both colours, the older three has only the one: scaled once)
  if (!HAS_BLENDED) src = src.replace(/[ \t]*material\.specularColorBlended \*= [^;]+;\n?/g, '').replace(/specularColorBlended/g, 'specularColor');
  if (!HAS_CONTRIB) src = src.replace(/diffuseContribution/g, 'diffuseColor');
  return NO_SUN + src;
}
