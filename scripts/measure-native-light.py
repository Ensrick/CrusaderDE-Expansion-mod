"""ART-15: measure the light direction baked into native DE unit sprites (and ours, for calibration).

The installed DE shader is Unlit/TeamColour (output/vanilla-style-reference/VANILLA_STYLE_FINDINGS.md):
all shading is baked into the sprite pixels, so the authoring light can only be read back from them.

Method (silhouette shape-from-shading, Pentland / Lee-Rosenfeld style):
  * body pixels = alpha >= 250 and not the black ground shadow;
  * the outward contour normal at each rim pixel comes from the gradient of the Gaussian-smoothed
    alpha. On an occluding contour the surface normal lies in the image plane (nz = 0), so a
    Lambertian rim pixel's brightness is  I = ambient + k * (Lx*nx + Ly*ny);
  * albedo varies (white tunic, dark boots, brown leather), so only low-saturation pixels
    (cloth, mail, horse coat) with luminance >= 35 are used, and the fit is robust (two passes,
    outliers beyond 2.5 sigma dropped);
  * least squares for (ambient, kx, ky) gives the image-plane light azimuth atan2(ky, kx),
    0 deg = screen right, 90 deg = screen up.
  * a coarse elevation cue: rim modulation k relative to the mean interior brightness. It is
    calibrated against our own Ranger sprites, whose Blender key light is known exactly.

Also reports the cast-shadow direction: the vector from the opaque body's bottom-centre to the
centroid of shadow-only pixels (alpha 0<a<230, RGB <= 2).

  py -3.13 scripts/measure-native-light.py [--out output/lighting/native-light.json]
"""
from pathlib import Path
import argparse, json, math
import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser()
p.add_argument('--native', type=Path, default=ROOT / 'output/color-detail-review/native-military')
p.add_argument('--families', nargs='+', default=['archer', 'swordsman', 'knight', 'spearman', 'maceman', 'pikeman'])
p.add_argument('--ranger', type=Path, nargs='*', default=[ROOT / 'output/candidates/ranger-archercolour-01/frames'])
p.add_argument('--out', type=Path, default=ROOT / 'output/lighting/native-light.json')
args = p.parse_args()


def estimate(path):
    im = np.asarray(Image.open(path).convert('RGBA')).astype(float)
    a = im[..., 3]
    rgb = im[..., :3]
    body = (a >= 250) & (rgb.max(2) > 8)
    shadow = (a > 0) & (a < 230) & (rgb.max(2) <= 2)
    alpha_img = Image.fromarray((body * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.5))
    s = np.asarray(alpha_img).astype(float) / 255
    gy, gx = np.gradient(s)
    mag = np.hypot(gx, gy)
    nx, ny = -gx / np.maximum(mag, 1e-9), gy / np.maximum(mag, 1e-9)  # outward, image y up
    lum = rgb @ np.array([.2126, .7152, .0722])
    mx, mn = rgb.max(2), rgb.min(2)
    sat = (mx - mn) / np.maximum(mx, 1)
    grey = body & (sat < 0.22) & (lum >= 35)
    rim = grey & (s > 0.25) & (s < 0.9) & (mag > 0.05)
    interior = grey & (s >= 0.999)
    if rim.sum() < 40:
        return None
    X = np.stack([np.ones(rim.sum()), nx[rim], ny[rim]], 1)
    y = lum[rim]
    keep = np.ones(len(y), bool)
    for _ in range(2):
        coef, *_ = np.linalg.lstsq(X[keep], y[keep], rcond=None)
        res = y - X @ coef
        keep = np.abs(res) < 2.5 * res[keep].std()
    amb, kx, ky = coef
    out = dict(rimPixels=int(keep.sum()), ambient=round(float(amb), 2), kx=round(float(kx), 2),
               ky=round(float(ky), 2), azimuthDeg=round(math.degrees(math.atan2(ky, kx)) % 360, 1),
               rimModulation=round(float(math.hypot(kx, ky)), 2),
               interiorMean=round(float(lum[interior].mean()), 2) if interior.any() else None)
    # Head/helmet cue: left third vs right third of the top 12 body rows (the head is roughly a
    # vertical cylinder, so the lit side is the brighter third).
    ys_, xs_ = np.nonzero(body)
    thirds = []
    for yy in range(ys_.min() + 2, ys_.min() + 14):
        row = np.nonzero(body[yy])[0]
        if len(row) >= 6:
            n = len(row) // 3
            thirds.append((lum[yy, row[:n]].mean(), lum[yy, row[-n:]].mean()))
    if thirds:
        t = np.array(thirds).mean(0)
        out['headLeftThird'], out['headRightThird'] = round(float(t[0]), 1), round(float(t[1]), 1)
    if shadow.sum() > 20 and body.any():
        ys, xs = np.nonzero(body)
        foot = np.array([xs[ys >= ys.max() - 3].mean(), ys.max()])
        sy, sx = np.nonzero(shadow)
        v = np.array([sx.mean() - foot[0], foot[1] - sy.mean()])  # image y up
        out['shadowVector'] = [round(float(v[0]), 2), round(float(v[1]), 2)]
        out['shadowAzimuthDeg'] = round(math.degrees(math.atan2(v[1], v[0])) % 360, 1)
    return out


def circ_mean(deg, w):
    r = np.radians(deg)
    c, s = np.sum(w * np.cos(r)), np.sum(w * np.sin(r))
    return round(math.degrees(math.atan2(s, c)) % 360, 1), round(float(math.hypot(c, s) / np.sum(w)), 3)


result = {'method': __doc__.split('\n\n')[1:3], 'families': {}, 'ranger': {}}
all_az, all_w, all_sh = [], [], []
for fam in args.families:
    rows = {}
    for i in range(8):
        f = args.native / f'body_{fam}-{i}.png'
        if f.exists():
            e = estimate(f)
            if e:
                rows[i] = e
    if not rows:
        continue
    az = np.array([r['azimuthDeg'] for r in rows.values()])
    w = np.array([r['rimModulation'] for r in rows.values()])
    m, R = circ_mean(az, w)
    sh = [r['shadowAzimuthDeg'] for r in rows.values() if 'shadowAzimuthDeg' in r]
    left_brighter = sum(1 for r in rows.values() if r.get('headLeftThird', 0) > r.get('headRightThird', 0))
    result['families'][fam] = dict(perFacing=rows, meanAzimuthDeg=m, resultantLength=R,
                                   headLeftThirdBrighterFacings=f'{left_brighter}/{len(rows)}',
                                   meanShadowAzimuthDeg=circ_mean(np.array(sh), np.ones(len(sh)))[0] if sh else None)
    all_az += list(az); all_w += list(w); all_sh += sh
    print(f'{fam:10} light azimuth {m:6.1f} deg (R={R})  head left third brighter {left_brighter}/{len(rows)}  shadow azimuth {result["families"][fam]["meanShadowAzimuthDeg"]}')
m, R = circ_mean(np.array(all_az), np.array(all_w))
result['nativeMeanAzimuthDeg'], result['nativeResultant'] = m, R
result['nativeMeanShadowAzimuthDeg'] = circ_mean(np.array(all_sh), np.ones(len(all_sh)))[0]
result['nativeMeanRimOverInterior'] = round(float(np.mean([r['rimModulation'] / r['interiorMean']
    for f in result['families'].values() for r in f['perFacing'].values() if r['interiorMean']])), 3)
print(f'NATIVE light azimuth {m} deg (R={R}), shadow azimuth {result["nativeMeanShadowAzimuthDeg"]}, '
      f'rim/interior {result["nativeMeanRimOverInterior"]}')
for d in args.ranger:
    rows = {}
    for i in range(8):
        f = d / f'walk_01_d{i:02d}_f00.png'
        if f.exists():
            e = estimate(f)
            if e:
                rows[i] = e
    if rows:
        az = np.array([r['azimuthDeg'] for r in rows.values()])
        w = np.array([r['rimModulation'] for r in rows.values()])
        mm, RR = circ_mean(az, w)
        ratio = round(float(np.mean([r['rimModulation'] / r['interiorMean'] for r in rows.values() if r['interiorMean']])), 3)
        sh = [r['shadowAzimuthDeg'] for r in rows.values() if 'shadowAzimuthDeg' in r]
        result['ranger'][str(d)] = dict(perFacing=rows, meanAzimuthDeg=mm, resultantLength=RR, rimOverInterior=ratio,
                                        meanShadowAzimuthDeg=circ_mean(np.array(sh), np.ones(len(sh)))[0] if sh else None)
        lb = sum(1 for r in rows.values() if r.get('headLeftThird', 0) > r.get('headRightThird', 0))
        result['ranger'][str(d)]['headLeftThirdBrighterFacings'] = f'{lb}/{len(rows)}'
        print(f'RANGER {d.parent.name}: light azimuth {mm} deg (R={RR}), head left brighter {lb}/{len(rows)}, rim/interior {ratio}, '
              f'shadow azimuth {result["ranger"][str(d)]["meanShadowAzimuthDeg"]}')
args.out.parent.mkdir(parents=True, exist_ok=True)
args.out.write_text(json.dumps(result, indent=1), encoding='utf8')
print('wrote', args.out)
