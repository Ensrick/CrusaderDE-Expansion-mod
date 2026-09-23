"""GUI-10: team-colourable Ranger icons from the author's own icon art.

The author: "make sure the icon changes color in the editor and in the barracks where red is, there
must be the team color."

The installed Barracks/editor icon is `ranger-ai15` - an image-gen edit of the author's own portrait
(`output/ranger-user-icon/ranger-ai15-provenance.json`), not a render. Art is the author's, so this
never replaces it: the red player keeps the exact approved pixels, and every other colour is derived
from those pixels. A first attempt rebuilt the icon from a fresh render; it would have silently swapped
the author's artwork for a different picture and was abandoned before install.

Method, measured on the icon itself (7,355 opaque pixels):
  * **Mask by the icon's own red.** Saturated pixels fall in two clean hue clusters - team red peaking
    near -3 deg (355), and the bow wood / boots / skin peaking at 20-25 deg - with a valley at 5-10 deg
    (67 px). The mask is 1 across the red cluster and fades to 0 before the valley, gated by
    saturation, so browns, the white tabard, steel and skin stay untouched.
  * **A neutral base under the red.** Team pixels are replaced by the grey level that best explains
    them under the game's team-red tint (least squares against (0.8, 0.109, 0.219)), keeping the
    painted shading. The runtime then applies the game's own formula for any team colour:
        pixel = neutral x ((1 - m) + m x teamColour)
  * Red players get the original file, byte for byte.

Produces, next to the originals in `ui-research/Assets` (which stay untouched):
  ranger-barracks-fullbody[-hover]-neutral.png, ranger-barracks-fullbody-team.png
  ranger-troop-normal-neutral.png,              ranger-troop-team.png
  (the troop hover pair is made from these by build-troop-hover-glow.py - GUI-12)
The troop-bar shields are the same figure composited on the native plate
(`build-ranger-troop-shield.py`); that placement is reproduced here and proven byte-exact against the
installed shields before anything is written.

  py -3.13 scripts/build-ranger-team-icons.py [--dry-run]
"""
from pathlib import Path
import argparse, colorsys, hashlib, json, os, sys

ROOT = Path(__file__).resolve().parents[1]
_deps = os.environ.get('UNITYPY_DEPS')
if _deps:
    sys.path.insert(0, _deps)
import numpy as np
from PIL import Image

ASSETS = ROOT / 'ui-research/Assets'
SHIELD = ROOT / 'output/ranger-troop-shield'
OUT = ROOT / 'output/ranger-team-icons'
RED = np.array([.8, .109, .219])            # native Archer material team red, read in game
BLUE = np.array([.058, .572, .831])         # native Archer material team blue, read in game

# Hue window in degrees, centred on the icon's measured red peak.
RED_CENTRE, CORE, FADE = -2.5, 8.0, 13.0
SAT_LO, SAT_HI = 0.22, 0.38
VAL_LO, VAL_HI = 0.05, 0.15


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def ramp(x, lo, hi):
    return np.clip((x - lo) / (hi - lo), 0, 1)


def red_mask(image, centre=RED_CENTRE, core=CORE, fade=FADE):
    px = np.asarray(image).astype(float) / 255
    flat = px[:, :, :3].reshape(-1, 3)
    hsv = np.array([colorsys.rgb_to_hsv(*p) for p in flat]).reshape(px.shape[0], px.shape[1], 3)
    hue = ((hsv[:, :, 0] * 360 + 180) % 360) - 180
    m = ramp(fade - np.abs(hue - centre), 0, fade - core)
    m *= ramp(hsv[:, :, 1], SAT_LO, SAT_HI) * ramp(hsv[:, :, 2], VAL_LO, VAL_HI)
    m[px[:, :, 3] == 0] = 0
    return m


def neutral(image, m):
    """Grey base under the team pixels: the level g that best satisfies g x RED = pixel."""
    px = np.asarray(image).astype(float)
    g = np.clip((px[:, :, :3] @ RED) / (RED @ RED), 0, 255)
    out = px.copy()
    a = m[:, :, None]
    out[:, :, :3] = (1 - a) * px[:, :, :3] + a * g[:, :, None]
    return Image.fromarray(np.rint(out).clip(0, 255).astype('uint8'))


def tint(image, m, colour):
    px = np.asarray(image).astype(float).copy()
    a = m[:, :, None]
    px[:, :, :3] = np.rint(px[:, :, :3] * ((1 - a) + a * np.asarray(colour))).clip(0, 255)
    return Image.fromarray(px.astype('uint8'))


def team_png(image, m):
    out = np.zeros((image.height, image.width, 4), 'uint8')
    out[:, :, 0] = np.rint(np.clip(m, 0, 1) * 255)
    out[:, :, 3] = np.asarray(image.getchannel('A'))
    return Image.fromarray(out)


# ---- troop-shield placement, copied from build-ranger-troop-shield.py (it imports UnityPy) ----

def body_of_source(image, fraction=0.35):
    alpha = image.split()[3].point(lambda v: 255 if v > 40 else 0)
    w, h = alpha.size
    ap = alpha.load()
    widths = [sum(1 for x in range(w) if ap[x, y]) for y in range(h)]
    widest = max(widths) if widths else 0
    if widest <= 0:
        return (0, 0, w, h)
    rows = [y for y, v in enumerate(widths) if v >= widest * fraction]
    top, bottom = min(rows), max(rows) + 1
    cols = [x for x in range(w) if any(ap[x, y] for y in range(top, bottom))]
    return (min(cols), top, max(cols) + 1, bottom)


def shield(plate, figure, box, m=None, scale=1.0):
    left, top, right, bottom = box
    fb_left, fb_top, fb_right, fb_bottom = body_of_source(figure)
    fit = ((bottom - top) * scale) / max(1, fb_bottom - fb_top)
    fw, fh = figure.size
    size = (max(1, round(fw * fit)), max(1, round(fh * fit)))
    scaled = figure.resize(size, Image.Resampling.LANCZOS)
    x = round((left + right) / 2 - ((fb_left + fb_right) / 2) * fit)
    y = round(bottom - fb_bottom * fit)
    result = plate.copy()
    cx, cy = max(0, -x), max(0, -y)
    if cx or cy:
        scaled = scaled.crop((cx, cy, size[0], size[1]))
    result.alpha_composite(scaled, (max(0, x), max(0, y)))
    layer = None
    if m is not None:
        mimg = Image.fromarray(np.rint(m * 255).astype('uint8')).resize(size, Image.Resampling.LANCZOS)
        if cx or cy:
            mimg = mimg.crop((cx, cy, size[0], size[1]))
        layer = np.zeros((plate.height, plate.width))
        px, py = max(0, x), max(0, y)
        mm = np.asarray(mimg).astype(float) / 255
        h = min(mm.shape[0], plate.height - py); w = min(mm.shape[1], plate.width - px)
        fig_a = np.asarray(scaled.getchannel('A')).astype(float)[:h, :w] / 255
        final_a = np.maximum(np.asarray(result.getchannel('A')).astype(float)[py:py + h, px:px + w] / 255, 1e-6)
        # The figure's share of each composited pixel: plate showing through is never team colour.
        layer[py:py + h, px:px + w] = mm[:h, :w] * np.minimum(1, fig_a / final_a)
    return result, layer


def trim(image, m=None):
    box = image.split()[3].getbbox()
    return image.crop(box), (None if m is None else m[box[1]:box[3], box[0]:box[2]])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)

    icon_n = Image.open(ASSETS / 'ranger-barracks-fullbody.png').convert('RGBA')
    icon_h = Image.open(ASSETS / 'ranger-barracks-fullbody-hover.png').convert('RGBA')
    assert icon_n.getchannel('A').tobytes() == icon_h.getchannel('A').tobytes(), 'hover must share the normal silhouette'
    prov = json.loads((SHIELD / 'provenance.json').read_text())
    box = tuple(prov['nativeArcher']['bodyBoxNormal'])
    assert tuple(prov['nativeArcher']['bodyBoxUsedForHover']) == box
    plate_n = Image.open(SHIELD / 'plate-normal.png').convert('RGBA')
    plate_h = Image.open(SHIELD / 'plate-hover.png').convert('RGBA')

    # Proof the copied placement is the one that built the installed shields.
    fig_n, _ = trim(icon_n); fig_h, _ = trim(icon_h)
    s_n, _ = shield(plate_n, fig_n, box); s_h, _ = shield(plate_h, fig_h, box)
    inst_n = Image.open(ASSETS / 'ranger-troop-normal.png').convert('RGBA')
    # GUI-12: the troop HOVER shield is no longer this composite. build-troop-hover-glow.py derives
    # it from the normal shield plus the native hover glow, so only the normal is proven here.
    exact = s_n.tobytes() == inst_n.tobytes()
    print('shield reproduction from the installed icon:', 'EXACT' if exact else 'DIFFERS')
    if not exact:
        raise SystemExit('The copied shield placement does not rebuild the installed shields; nothing written.')

    m = red_mask(icon_n)
    neutral_n, neutral_h = neutral(icon_n, m), neutral(icon_h, m)
    # Round trip: the neutral base re-tinted red must come back close to the author's pixels.
    back = np.asarray(tint(neutral_n, m, RED)).astype(float)
    team = m > .5
    err = np.abs(back[:, :, :3] - np.asarray(icon_n).astype(float)[:, :, :3])[team]
    print(f'team pixels (>50%): {int(team.sum())} of {int((np.asarray(icon_n)[:, :, 3] > 0).sum())} opaque; '
          f'red round trip mean |error| {err.mean():.1f}, 95th pct {np.percentile(err, 95):.1f} (0-255)')

    fig_nn, fig_m = trim(neutral_n, m); fig_nh, _ = trim(neutral_h, m)
    tr_n, tr_m = shield(plate_n, fig_nn, box, fig_m)
    tr_h, tr_m_h = shield(plate_h, fig_nh, box, fig_m)
    assert np.array_equal(tr_m, tr_m_h)

    # The Barracks detail-panel portrait is a different image with a pinker red: measured peak near
    # -12 deg (-15..-10: 3,146 px), browns at 15-35 deg, valley -5..15. Its own window, not the icon's.
    detail = Image.open(ASSETS / 'ranger-recruitment-icon.png').convert('RGBA')
    m_detail = red_mask(detail, centre=-11.0, core=6.0, fade=12.0)
    neutral_detail = neutral(detail, m_detail)
    print(f'detail portrait team pixels (>50%): {int((m_detail > .5).sum())}')

    outputs = {
        'ranger-recruitment-icon-neutral.png': neutral_detail,
        'ranger-recruitment-icon-team.png': team_png(detail, m_detail),
        'ranger-barracks-fullbody-neutral.png': neutral_n,
        'ranger-barracks-fullbody-hover-neutral.png': neutral_h,
        'ranger-barracks-fullbody-team.png': team_png(icon_n, m),
        'ranger-troop-normal-neutral.png': tr_n,
        'ranger-troop-team.png': team_png(tr_n, tr_m),
    }
    for name, image in outputs.items():
        image.save(OUT / name)
    # Review sheet: original | red from neutral | blue | the mask, for the icon and the shield.
    rows = [(icon_n, neutral_n, m), (inst_n, tr_n, tr_m),
            (detail.resize((icon_n.width, round(detail.height * icon_n.width / detail.width))),
             neutral_detail.resize((icon_n.width, round(detail.height * icon_n.width / detail.width))),
             np.asarray(Image.fromarray(np.rint(m_detail * 255).astype('uint8')).resize(
                 (icon_n.width, round(detail.height * icon_n.width / detail.width)))).astype(float) / 255)]
    w = sum(max(r[0].width for r in rows) for _ in range(4)) + 50
    sheet = Image.new('RGBA', (4 * (icon_n.width + 10) + 10, sum(r[0].height for r in rows) + 45), (70, 66, 56, 255))
    y = 5
    for orig, neu, mm in rows:
        x = 5
        maskimg = Image.fromarray(np.rint(mm * 255).astype('uint8')).convert('RGBA')
        maskimg.putalpha(orig.getchannel('A'))
        for im in (orig, tint(neu, mm, RED), tint(neu, mm, BLUE), maskimg):
            sheet.alpha_composite(im, (x, y)); x += icon_n.width + 10
        y += orig.height + 15
    sheet.save(OUT / 'review-original-red-blue-mask.png')
    print('review sheet:', OUT / 'review-original-red-blue-mask.png')
    if args.dry_run:
        return
    for name in outputs:
        (ASSETS / name).write_bytes((OUT / name).read_bytes())
    (OUT / 'provenance.json').write_text(json.dumps({
        'artSource': 'author-approved ranger-ai15 icon, unchanged; red players get it byte for byte',
        'shieldReproductionExact': exact,
        'mask': {'hueCentreDeg': RED_CENTRE, 'coreDeg': CORE, 'fadeDeg': FADE,
                 'saturation': [SAT_LO, SAT_HI], 'value': [VAL_LO, VAL_HI],
                 'teamPixelsOver50pct': int(team.sum())},
        'redRoundTripMeanAbsError': round(float(err.mean()), 2),
        'formula': 'pixel = neutral * ((1 - m) + m * teamColour)',
        'outputs': {n: sha(ASSETS / n) for n in outputs},
    }, indent=2), encoding='utf8')
    print('written:', ', '.join(outputs))


if __name__ == '__main__':
    main()
