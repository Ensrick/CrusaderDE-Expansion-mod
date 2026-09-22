"""Bounded donor-material contrast candidates; keep installed assets untouched.

Reconstruct the existing cloth-only treatment exactly, then lower middle/shadow
cloth tones with a monotone curve that fades out toward highlights. Original
donor team alpha and zero-weight material regions remain byte-identical.
"""
from pathlib import Path
import hashlib
import json
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'output/cloth-contrast-review'
OUT.mkdir(parents=True, exist_ok=True)
SOURCE = ROOT / 'output/normal-map-audit/ranger.colour.dds'
BASE = ROOT / 'output/team-color-audit/proposals'
src = np.asarray(Image.open(SOURCE).convert('RGBA'))
rgb = src[:, :, :3].astype(float) / 255
mx, mn = rgb.max(2), rgb.min(2)
sat = (mx - mn) / np.maximum(mx, 1 / 255)

def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)

report = json.loads((BASE / 'cloth-proposal-metrics-512.json').read_text())
support_image = Image.new('L', (512, 512))
draw = ImageDraw.Draw(support_image)
for poly in report['supportPolygons256ScaledExactly2']:
    draw.polygon([(2*x, 2*y) for x, y in poly], fill=255)
support = np.asarray(support_image) > 0
weight = support * (1 - smooth(.20, .34, sat)) * smooth(.22, .45, mx)
linear = np.where(rgb <= .04045, rgb / 12.92, ((rgb + .055) / 1.055)**2.4)
lum = linear @ np.array([.2126, .7152, .0722])

def cloth_curve(y, strength):
    lifted = y + .20 * np.sin(np.pi*y)
    return lifted - strength*lifted*np.maximum(1-lifted/.75, 0)**2

def encode(a):
    return np.where(a <= .0031308, a*12.92, 1.055*np.maximum(a, 0)**(1/2.4)-.055)

def variant(strength):
    y = cloth_curve(lum, strength)
    target = np.repeat(y[:, :, None], 3, axis=2)
    target[:, :, 2] = y * (1 + .09*np.sin(np.pi*y))
    adjusted = linear*(1-weight[:, :, None]) + target*weight[:, :, None]
    out = src.copy()
    out[:, :, :3] = np.clip(np.rint(encode(adjusted)*255), 0, 255).astype('uint8')
    return out

baseline = np.asarray(Image.open(BASE / 'ranger-neutral-cloth-512-shoulder20-cool.png'))
assert np.array_equal(variant(0), baseline), 'Baseline reconstruction must be exact'
results = []
for label, strength in [('gentle', .40), ('moderate', .55)]:
    probe = cloth_curve(np.linspace(0, 1, 10001), strength)
    assert np.all(np.diff(probe) > 0) and abs(probe[0]) < 1e-12 and abs(probe[-1]-1) < 1e-12
    out = variant(strength)
    assert np.array_equal(out[:, :, 3], src[:, :, 3])
    assert np.array_equal(out[weight == 0], baseline[weight == 0])
    assert np.all(out[:, :, :3] <= baseline[:, :, :3])
    highlight = (lum + .20*np.sin(np.pi*lum)) >= .75
    assert np.array_equal(out[highlight], baseline[highlight])
    path = OUT / f'ranger-cloth-{label}.png'
    Image.fromarray(out).save(path)
    delta = out[:, :, :3].astype(int) - baseline[:, :, :3].astype(int)
    results.append(dict(label=label, strength=strength, texture=str(path),
                        sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                        originalAlphaExact=True, zeroWeightPixelsExact=True, upperClothTonesExact=True,
                        monotone=True, maximumChannelReduction=int(-delta.min()),
                        strongClothMeanReduction=(-delta[weight > .9]).mean(0).tolist()))
(OUT / 'source-validation.json').write_text(json.dumps(dict(
    method='Cloth material only, before lighting. Ylift=Y+.20*sin(piY); target=Ylift-strength*Ylift*max(1-Ylift/.75,0)^2; same neutral/cool hue treatment. Upper tones >=.75 exactly unchanged.',
    baselineReconstructedExactly=True, installedAssetsChanged=False, candidates=results), indent=2))
print(json.dumps(results, indent=2))
