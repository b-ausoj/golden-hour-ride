"""Builds assets/fir_bough.png: one spruce bough, for the needle cards of the pines.

Made from the photo-scanned sprigs of Poly Haven's "Fir Tree 01" (CC0): each sprig is cut out of the scan's
atlas and laid along a branch running from the trunk (left) to the tip (right), angled forward as a spruce's
side shoots grow, longest a little way out from the trunk and short at the tip. The inner part is darker,
where the crown shades itself, and the tips are the lighter green of the year's new growth.
Run from the project folder:
  uv run --no-project --python 3.12 --with numpy --with pillow --with scipy python tools/build_fir_bough.py
(the scans, about 10 MB, are cached in tools/.cache)
"""
import json, math, os, random, urllib.request
import numpy as np
from PIL import Image
from scipy import ndimage

CACHE, OUT, W, H = 'tools/.cache', 'assets/fir_bough.png', 1024, 640
API = 'https://api.polyhaven.com/files/fir_tree_01'

def get(url, name):
    path = os.path.join(CACHE, name)
    if not os.path.exists(path):
        os.makedirs(CACHE, exist_ok=True)
        open(path, 'wb').write(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'golden-hour-ride-poc'}), timeout=240).read())
    return path

files = json.load(open(get(API, 'polyhaven_fir_tree_01.json')))
diff = np.asarray(Image.open(get(files['twig_diff']['2k']['jpg']['url'], 'fir_tree_01_twig_diff_2k.jpg')).convert('RGB'), np.float32) / 255
alpha = np.asarray(Image.open(get(files['twig_alpha']['2k']['png']['url'], 'fir_tree_01_twig_alpha_2k.png')).convert('L'), np.float32) / 255
S = alpha.shape[0]

# ---- the sprigs: the needled pieces of the atlas (not the trunk strip down the left, nor the twigs along the foot), tip up
lab, n = ndimage.label(alpha > 0.3)
sprigs = []
for k, sl in enumerate(ndimage.find_objects(lab), 1):
    y0, y1, x0, x1 = sl[0].start, sl[0].stop, sl[1].start, sl[1].stop
    if x0 < S * 0.17 or y1 > S * 0.86 or y1 - y0 < S * 0.06: continue
    m = (lab[sl] == k) * alpha[sl]
    base = int(np.argmax(m[-1] > 0.3))                                         # where the stem leaves the foot of the sprig
    sprigs.append((m, diff[sl], base / m.shape[1]))
print('sprigs cut out:', len(sprigs))

def place(acc, cov, sprig, x, y, length, angle, shade, fresh):
    """Lay one sprig with its stem end at (x, y), pointing at angle (radians, 0 = along the branch, toward the tip)."""
    m, c, bx = sprig
    s = length / m.shape[0]
    rgba = np.dstack([c, m])
    t = np.linspace(0, 1, m.shape[0])[:, None, None]                            # 0 at the sprig's tip, 1 at its stem
    rgba[..., :3] *= shade
    rgba[..., :3] = rgba[..., :3] * (1 - fresh * (1 - t) ** 3) + fresh * (1 - t) ** 3 * np.array([0.42, 0.55, 0.16])     # the young needles at the tip, lighter and yellower
    im = Image.fromarray((rgba.clip(0, 1) * 255).astype(np.uint8), 'RGBA').resize((max(2, round(m.shape[1] * s)), max(2, round(m.shape[0] * s))), Image.LANCZOS)
    D = int(math.hypot(im.width, im.height)) * 2 + 4
    pad = Image.new('RGBA', (D, D), (0, 0, 0, 0)); sx, sy = D // 2 - round(bx * im.width), D // 2 - im.height
    pad.paste(im, (sx, sy))                                                    # the stem end at the centre of the pad
    pad = pad.rotate(math.degrees(angle) - 90, resample=Image.BICUBIC)        # tip up, turned to point along angle (up the image is -y)
    a = np.asarray(pad, np.float32) / 255
    X0, Y0 = round(x) - D // 2, round(y) - D // 2
    xs, ys = slice(max(0, X0), min(W, X0 + D)), slice(max(0, Y0), min(H, Y0 + D))
    if xs.stop <= xs.start or ys.stop <= ys.start: return
    src = a[ys.start - Y0:ys.stop - Y0, xs.start - X0:xs.stop - X0]
    al = src[..., 3]
    acc[ys, xs] = acc[ys, xs] * (1 - al[..., None]) + src[..., :3] * al[..., None]
    cov[ys, xs] = cov[ys, xs] * (1 - al) + al

rnd = random.Random(11)
acc, cov = np.zeros((H, W, 3), np.float32), np.zeros((H, W), np.float32)
X0, X1, CY = 10, W * 0.97, H / 2
reach = lambda u: math.sin(math.pi * min(1, u ** 0.75 * 1.02)) ** 0.7 * 0.42 * H        # how far the side shoots reach, at a point along the branch
# the branch itself, tapering from the trunk to the tip
yy, xx = np.ogrid[:H, :W]
for i in range(300):
    u = i / 299; x = X0 + (X1 - X0) * u; r = 5 * (1 - u) + 1
    sel = (xx - x) ** 2 + (yy - CY) ** 2 <= r * r
    acc[sel] = np.array([0.16, 0.11, 0.07]) * (0.6 + 0.4 * u); cov[sel] = 1
# side shoots in pairs, then a second, shorter layer between them, then the leading shoot at the tip
shoots = [(u, side, 1.0) for u in np.arange(0.05, 0.93, 0.045) for side in (-1, 1)] + [(u + 0.022, side, 0.7) for u in np.arange(0.08, 0.86, 0.045) for side in (-1, 1) if rnd.random() < 0.6]
rnd.shuffle(shoots)
for u, side, size in shoots:
    u += rnd.uniform(-0.012, 0.012)
    x = X0 + (X1 - X0) * u
    ang = side * math.radians(rnd.uniform(38, 62))
    length = min(reach(u) / math.sin(abs(ang)) * size * rnd.uniform(0.75, 1.05), H * 0.46 / math.sin(abs(ang)))     # inside the card
    shade = (0.42 + 0.58 * u ** 0.5) * rnd.uniform(0.85, 1.1)                    # darker in, by the trunk
    place(acc, cov, sprigs[rnd.randrange(len(sprigs))], x, CY, length, ang, shade, 0.35 * u ** 1.5 * rnd.uniform(0.5, 1))
for k in range(3):
    place(acc, cov, sprigs[rnd.randrange(len(sprigs))], X0 + (X1 - X0) * (0.86 + 0.03 * k), CY, H * 0.3, rnd.uniform(-0.12, 0.12), 1.0, 0.45)

rgb = acc / np.maximum(cov, 1e-4)[..., None]
cov *= np.clip(np.minimum(np.arange(H), H - 1 - np.arange(H)) / 40, 0, 1)[:, None] ** 0.7     # no hard edge where a shoot runs off the card
grow = ndimage.grey_dilation(rgb * (cov > 0.05)[..., None], size=(7, 7, 1))     # bleed the colour past the edges, so mipmaps don't fringe dark
rgb = np.where((cov > 0.05)[..., None], rgb, grow)
out = np.dstack([rgb, cov]).clip(0, 1)
Image.fromarray((out * 255 + 0.5).astype(np.uint8), 'RGBA').save(OUT, optimize=True)
print('wrote', OUT, os.path.getsize(OUT) // 1024, 'KB; covered %.0f%%' % (100 * (cov > 0.4).mean()), 'mean colour', np.round((rgb * cov[..., None]).sum((0, 1)) / cov.sum(), 3))
