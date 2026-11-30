"""Builds assets/alpine_grass.png: one tussock of mountain grass, for the tufts along a real pass's verges.

Made from the photo-scanned blades of Poly Haven's "Grass Medium 02" (CC0): each blade is cut out
of the scan's atlas and stood up in a clump, thinned to the narrow blades of mountain turf, leaning out from the middle, some green and some dried to straw as in late summer,
darker toward the root where the clump shades itself. Run from the project folder:
  uv run --no-project --python 3.12 --with numpy --with pillow --with scipy python tools/build_alpine_grass.py
(the scans, about 15 MB, are cached in tools/.cache)
"""
import json, math, os, random, urllib.request
import numpy as np
from PIL import Image
from scipy import ndimage

CACHE, OUT, W = 'tools/.cache', 'assets/alpine_grass.png', 1024
API = 'https://api.polyhaven.com/files/grass_medium_02'

def get(url, name):
    path = os.path.join(CACHE, name)
    if not os.path.exists(path):
        os.makedirs(CACHE, exist_ok=True)
        open(path, 'wb').write(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'golden-hour-ride-poc'}), timeout=240).read())
    return path

files = json.load(open(get(API, 'polyhaven_grass_medium_02.json')))
img = lambda m: Image.open(get(files[m]['2k']['png']['url'], 'grass_medium_02_%s_2k.png' % m.lower()))
green, dry = (np.asarray(img(m).convert('RGB'), np.float32) / 255 for m in ('Diffuse', 'dry_diff'))
alpha = np.asarray(img('Alpha'), np.float32); alpha /= alpha.max()

# ---- the blades: the long, upright pieces of the atlas, each stood root down (the atlas has them tip up)
lab, n = ndimage.label(alpha > 0.3)
blades = []
for k, sl in enumerate(ndimage.find_objects(lab), 1):
    h, w = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
    if h < 300 or w > h / 3: continue
    blades.append((ndimage.binary_erosion(lab[sl] == k) * alpha[sl], green[sl], dry[sl]))      # less the edge, where the colour bleeds
print('blades cut out:', len(blades))

# ---- the clump
rnd = random.Random(7)
acc, cov = np.zeros((W, W, 3), np.float32), np.zeros((W, W), np.float32)
for i in range(320):
    m, g_, d_ = blades[rnd.randrange(len(blades))]
    dried = rnd.random() < 0.3
    col = d_ if dried else g_
    tall = (0.35 + 0.65 * rnd.random() ** 0.7) * W * 0.95
    s = tall / m.shape[0]
    lean = rnd.gauss(0, 22)
    rgba = np.dstack([col, m]).clip(0, 1)
    y = np.linspace(0, 1, m.shape[0])[:, None]                                   # 0 at the tip, 1 at the root
    rgba[..., :3] *= (1 - 0.6 * np.clip((y - 0.45) / 0.55, 0, 1) ** 1.5)[..., None] * (0.7 + 0.3 * rnd.random())
    rgba = rgba.clip(0, 1)
    im = Image.fromarray((rgba * 255).astype(np.uint8), 'RGBA').resize((max(2, round(m.shape[1] * s * (0.18 + 0.2 * rnd.random()))), round(m.shape[0] * s)), Image.LANCZOS)
    pad = Image.new('RGBA', (im.width * 2 + im.height, im.height * 2), (0, 0, 0, 0)); pad.paste(im, ((pad.width - im.width) // 2, 0))
    im = pad.rotate(lean, resample=Image.BICUBIC, center=(pad.width / 2, im.height))          # about the root
    a = np.asarray(im, np.float32) / 255
    rx = W / 2 + rnd.gauss(0, W * 0.09) + lean * 2 - pad.width / 2
    x0, y0 = round(rx), W - 6 - im.height // 2                                   # the root, half way down the padded blade, at the foot
    xs, ys = slice(max(0, x0), min(W, x0 + a.shape[1])), slice(max(0, y0), min(W, y0 + a.shape[0]))
    src = a[ys.start - y0:ys.stop - y0, xs.start - x0:xs.stop - x0]
    al = src[..., 3]
    acc[ys, xs] = acc[ys, xs] * (1 - al[..., None]) + src[..., :3] * al[..., None]
    cov[ys, xs] = cov[ys, xs] * (1 - al) + al
rgb = acc / np.maximum(cov, 1e-4)[..., None]
grow = ndimage.grey_dilation(rgb * (cov > 0.05)[..., None], size=(5, 5, 1))     # bleed the colour past the edges, so mipmaps don't fringe dark
rgb = np.where((cov > 0.05)[..., None], rgb, grow)
out = np.dstack([rgb, cov]).clip(0, 1)
Image.fromarray((out * 255 + 0.5).astype(np.uint8), 'RGBA').save(OUT, optimize=True)
print('wrote', OUT, os.path.getsize(OUT) // 1024, 'KB; mean colour', np.round((rgb * cov[..., None]).sum((0, 1)) / cov.sum(), 3))
