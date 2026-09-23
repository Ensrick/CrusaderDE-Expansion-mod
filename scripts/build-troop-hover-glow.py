"""GUI-12: troop-bar hover art for mod variants, derived from the native hover glow.

The author: "When I mouse over the Ranger or the Hobilar on the unit selection bar, it doesn't glow
outline them like it does for native units, instead I see some weirdly dirty effect behind them."

How native does it (read from the game, not guessed):
  * HUD_Troops.xaml gives every *Selected button Style BTN_Image with PropEx.Sprite1 = UI-Buttons
    K<odd> and Sprite2/Sprite3 = K<odd+1> (Archer K023/K024, Knight K027/K028).
  * BTN_Image (BTN_Image.xaml) is four stacked Images - SpriteInactive/SpriteMouseOver/
    SpriteMousePressed/SpriteLocked - swapped by IsMouseOver/IsPressed triggers. No Effect, no
    overlay element: the glow is BAKED into the K<even> sprite.
  * Differencing K<even> against K<odd> shows the figure and plate are unchanged; the only change is
    a ~4 px cream outline (~RGB 210,197,152) hugging the outside of the figure silhouette, and
    extending the sprite's alpha where the figure sticks out past the plate.

What ours did: the hover sprite was the figure brightened 1.19x, composited on `plate-hover.png`,
a plate recovered from all 34 native HOVER sprites. Every one of those carries its own glow, so the
recovered hover plate is full of scattered cream glow fragments around the torso - the "dirty
effect" - and no outline around our figure.

This builds hover = the approved NORMAL sprite + the native glow profile fitted from the native
pairs, drawn only outside our figure's silhouette (which is exact: the normal sprite is our figure
alpha-composited over `plate-normal.png`, so the silhouette is wherever it differs from the plate).
The figure pixels, the red Ranger original and the team masks are untouched, so team tinting can
never reach the glow.

  py -3 scripts/build-troop-hover-glow.py [--write]

Without --write only output/gui12-hover-glow/ (review sheet, fit report) is written.
"""
from pathlib import Path
import argparse, hashlib, json
import numpy as np
from PIL import Image
from scipy import ndimage as nd

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'ui-research/Assets'
NATIVE = ROOT / 'output/native-troop-shields'
PLATE = ROOT / 'output/ranger-troop-shield/plate-normal.png'
OUT = ROOT / 'output/gui12-hover-glow'
FIT_UNITS = ('archer', 'knight', 'spearman', 'crossbowman', 'pikeman', 'maceman', 'swordsman')
SILHOUETTE_TOL = 12    # max per-channel difference from the plate still counted as bare plate
BINS = np.arange(1.0, 8.01, 0.5)   # distance bins (px, Euclidean) outside the silhouette
BLUE = (15, 146, 212)


def load(path):
    return np.asarray(Image.open(path).convert('RGBA')).astype(float)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest().upper()


def silhouette(sprite, plate):
    """Figure coverage of a plate+figure sprite, against the plate it was composited on."""
    return np.abs(sprite - plate).max(2) > SILHOUETTE_TOL


def native_figure(normal, plate):
    """Native figure = where the native normal sprite departs from the recovered bare plate.

    The same definition the mod's own silhouette uses, so the fitted profile transfers exactly.
    Opening plus a size filter drops the plate-estimate residue specks around the torso.
    """
    fig = nd.binary_opening(silhouette(normal, plate), iterations=1)
    lab, k = nd.label(fig)
    sizes = nd.sum(fig, lab, range(1, k + 1))
    return np.isin(lab, 1 + np.where(sizes > 150)[0])


def fit_profile(plate):
    """Glow colour and alpha per distance bin from the native normal/hover pairs.

    Per pair: hover - normal = a * (G - normal) in premultiplied colour, solved per pixel, averaged
    per distance bin outside the figure. The per-bin MEDIAN over the seven European units is used,
    so one pair whose figure touches the plate edge cannot skew it.
    """
    colours, pairs = [], []
    for unit in FIT_UNITS:
        n, h = load(NATIVE / f'{unit}-normal.png'), load(NATIVE / f'{unit}-hover.png')
        pn, ph = n[:, :, :3] * n[:, :, 3:] / 255, h[:, :, :3] * h[:, :, 3:] / 255
        colours.append(ph[(ph - pn).sum(2) > 150])
        pairs.append((unit, n, h, pn, ph))
    # The glow's own colour is its saturated core: the brightest decile of strongly brightened
    # pixels (the mean of all of them mixes in partial-coverage pixels and reads grey).
    brightened = np.concatenate(colours)
    level = brightened.sum(1)
    glow = brightened[level >= np.percentile(level, 90)].mean(0)
    profiles = []
    for unit, n, h, pn, ph in pairs:
        dist = nd.distance_transform_edt(~native_figure(n, plate))
        tgt = glow[None, None, :] - pn
        a = np.clip(((ph - pn) * tgt).sum(2) / np.maximum((tgt * tgt).sum(2), 1), 0, 1)
        usable = np.abs(tgt).sum(2) > 60      # the glow colour is distinguishable from the plate here
        profiles.append([a[(dist > b - 0.5) & (dist <= b) & usable].mean() for b in BINS])
    alpha = np.median(np.array(profiles), 0)
    alpha[alpha < 0.03] = 0
    cut = np.argmax(alpha == 0) if (alpha == 0).any() else len(alpha)
    alpha[cut:] = 0                            # the glow ends; no faint tail past the first zero bin
    return glow, alpha, list(FIT_UNITS)


def clean_plate(plate):
    """The recovered bare plate with its torso residue inpainted.

    `plate-normal.png` keeps a speckled blob of native figure colours at the torso, where almost every
    native unit paints something (build-ranger-troop-shield.py documents why). Where our figure does
    not cover it, it shows as dirt around the figure. Find the blob as pixels far from a 9 px median of
    the stone, close and fill it into one region, and replace it by diffusion from the clean stone
    around it. Only the hover sprite uses this; the approved normal sprites are not changed.
    """
    inside = nd.binary_erosion(plate[:, :, 3] > 250, iterations=9)     # keep the frame and rivets
    med = np.stack([nd.median_filter(plate[:, :, c], size=9) for c in range(3)], 2)
    seed = (np.abs(plate[:, :, :3] - med).max(2) > 25) & inside
    lab, k = nd.label(nd.binary_closing(seed, iterations=3))
    sizes = nd.sum(np.ones_like(lab), lab, range(1, k + 1))
    region = np.isin(lab, 1 + np.where(sizes > 200)[0])
    region = nd.binary_dilation(nd.binary_fill_holes(region), iterations=2)
    # Loose specks scattered around the blob belong to it too.
    near = nd.binary_dilation(region, iterations=10)
    region = (region | nd.binary_dilation(seed & near, iterations=1)) & inside
    rgb = plate[:, :, :3].copy()
    rgb[region] = 0
    for _ in range(600):
        avg = sum(np.roll(rgb, shift, axis) for shift in (1, -1) for axis in (0, 1)) / 4
        rgb = np.where(region[:, :, None], avg, plate[:, :, :3])
    out = plate.copy()
    out[:, :, :3] = rgb
    return out, region


def apply_glow(normal, cover, glow, alpha):
    """Composite the fitted glow under nothing and over the plate, outside the silhouette only."""
    dist = nd.distance_transform_edt(~cover)
    a = np.interp(dist, BINS - 0.25, alpha, left=alpha[0], right=0)
    a[cover] = 0
    a = a[:, :, None]
    out = normal.copy()
    an = normal[:, :, 3:] / 255
    prem = normal[:, :, :3] * an
    prem = a * glow + (1 - a) * prem
    alpha_out = a + (1 - a) * an
    out[:, :, :3] = np.where(alpha_out > 0, prem / np.maximum(alpha_out, 1e-6), 0)
    out[:, :, 3:] = alpha_out * 255
    out = np.where(a > 0, out, normal)          # untouched pixels stay bit-identical
    return out, a[:, :, 0]


def to_img(a):
    return Image.fromarray(np.rint(np.clip(a, 0, 255)).astype('uint8'))


def tint(neutral, mask, colour):
    m = mask[:, :, 0:1] / 255
    out = neutral.copy()
    out[:, :, :3] = neutral[:, :, :3] * ((1 - m) + m * np.asarray(colour) / 255)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--write', action='store_true', help='replace the four hover PNGs in ui-research/Assets')
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    plate = load(PLATE)
    glow, alpha, used = fit_profile(plate)
    clean, region = clean_plate(plate)
    print('plate residue region inpainted for hover:', int(region.sum()), 'px')
    print('fitted on', used, 'glow RGB', glow.round(1), 'alpha by distance', dict(zip(BINS.tolist(), alpha.round(3).tolist())))

    # Self-check: the fitted glow rebuilds each native hover from its normal.
    errs = {}
    for unit in used:
        n, h = load(NATIVE / f'{unit}-normal.png'), load(NATIVE / f'{unit}-hover.png')
        fig = native_figure(n, plate)
        rebuilt, a = apply_glow(n, fig, glow, alpha)
        band = a > 0.02
        errs[unit] = round(float(np.abs(rebuilt - h)[band][:, :3].mean()), 2)
    print('native rebuild mean |error| in glow band (0-255):', errs)

    targets = {
        # name: (normal, normal team mask or None, hover out, hover mask out)
        'ranger-red': ('ranger-troop-normal.png', 'ranger-troop-team.png', 'ranger-troop-hover.png', None),
        'ranger-neutral': ('ranger-troop-normal-neutral.png', 'ranger-troop-team.png', 'ranger-troop-hover-neutral.png', None),
        'hobilar-neutral': ('hobilar-troop-normal-neutral.png', 'hobilar-troop-normal-mask.png',
                            'hobilar-troop-hover-neutral.png', 'hobilar-troop-hover-mask.png'),
    }
    built, report = {}, {}
    for name, (src, mask_name, dst, mask_dst) in targets.items():
        normal = load(ASSETS / src)
        mask = load(ASSETS / mask_name)
        # The glow is drawn only outside the figure, and every team pixel counts as figure (a faint
        # anti-aliased edge can be within SILHOUETTE_TOL of the plate): a tint never reaches the glow.
        cover = silhouette(normal, plate) | (mask[:, :, 0] > 0)
        base = normal.copy()
        dirt = region & ~cover
        base[dirt] = clean[dirt]
        # Figure edge pixels over the residue are figure-over-dirt. Estimate the figure's coverage f
        # from the nearest solid figure colour F, then swap only the plate share: N + (1-f)(clean-P).
        # Team pixels (mask > 0) are never touched.
        solid = nd.distance_transform_edt(cover) >= 2.5
        _, (iy, ix) = nd.distance_transform_edt(~solid, return_indices=True)
        edge = region & cover & ~solid & (mask[:, :, 0] == 0)
        F = normal[iy, ix, :3]
        d_fp, d_np = F - plate[:, :, :3], normal[:, :, :3] - plate[:, :, :3]
        f = np.clip((d_np * d_fp).sum(2) / np.maximum((d_fp ** 2).sum(2), 1), 0, 1)
        f[(d_fp ** 2).sum(2) < 900] = 1          # figure too close to the stone colour to separate
        base[edge, :3] += ((1 - f)[:, :, None] * (clean[:, :, :3] - plate[:, :, :3]))[edge]
        hover, a = apply_glow(base, cover, glow, alpha)
        assert np.array_equal(hover[cover & ~region], normal[cover & ~region]), 'figure pixels must be unchanged'
        assert np.array_equal(hover[mask[:, :, 0] > 0], normal[mask[:, :, 0] > 0]), 'team pixels must be unchanged'
        built[name] = (normal, hover, mask, dst, mask_dst)
        report[name] = {'source': src, 'sourceSha256': sha(ASSETS / src), 'silhouettePx': int(cover.sum()),
                        'glowPx': int((a > 0.02).sum()), 'residuePxCleaned': int(dirt.sum()), 'edgePxUnmixed': int(edge.sum())}
        hover = np.rint(np.clip(hover, 0, 255))
        to_img(hover).save(OUT / dst)
        if mask_dst:
            # HobilarTeamIconComposer.Compose rejects a mask whose alpha differs from the neutral's,
            # or with any G/B: the mask keeps the normal R selection and takes the hover alpha.
            out_mask = mask.copy()
            out_mask[:, :, 3] = hover[:, :, 3]
            assert not out_mask[:, :, 1:3].any(), 'mask G/B must be zero'
            assert np.array_equal(out_mask[hover[:, :, 3] != mask[:, :, 3], 0], np.zeros(int((hover[:, :, 3] != mask[:, :, 3]).sum()))),                 'glow-only alpha must not carry team selection'
            to_img(out_mask).save(OUT / mask_dst)
            chk_n, chk_m = np.asarray(Image.open(OUT / dst)), np.asarray(Image.open(OUT / mask_dst))
            assert np.array_equal(chk_n[:, :, 3], chk_m[:, :, 3]), 'saved neutral/mask alpha differ'

    # Review sheet, 3x nearest. Mod rows: normal | old hover | new hover (red) | new hover (blue).
    old = {n: load(ASSETS / t[2]) for n, t in targets.items()}
    # Native rows: normal | native hover | the same glow rebuilt by this script from the normal.
    rows = []
    for unit in ('archer', 'knight'):
        n = load(NATIVE / f'{unit}-normal.png')
        rows.append(('native ' + unit, n, load(NATIVE / f'{unit}-hover.png'),
                     apply_glow(n, native_figure(n, plate), glow, alpha)[0], None, None))
    for name in ('ranger-red', 'hobilar-neutral'):
        normal, hover, mask, _, _ = built[name]
        blue = tint(hover, mask, BLUE)
        red_src = hover if name == 'ranger-red' else tint(hover, mask, (255, 255, 255))
        rows.append((name, normal, old[name], red_src, blue, None))
    S, W, H = 3, 100, 190
    sheet = Image.new('RGBA', (5 * (W * S + 8) + 8, len(rows) * (H * S + 8) + 8), (38, 56, 88, 255))
    for r, row in enumerate(rows):
        for c, im in enumerate(row[1:]):
            if im is None:
                continue
            sheet.alpha_composite(to_img(im).resize((W * S, H * S), Image.NEAREST), (8 + c * (W * S + 8), 8 + r * (H * S + 8)))
    sheet.save(OUT / 'before-after.png')
    # Crops of the torso area where the dirt was, 6x.
    crop = (10, 20, 90, 170)
    strip = []
    for name in ('ranger-red', 'hobilar-neutral'):
        strip += [old[name], built[name][1]]
    cs = Image.new('RGBA', (len(strip) * (80 * 5 + 6), 150 * 5), (38, 56, 88, 255))
    for i, im in enumerate(strip):
        cs.alpha_composite(to_img(im).crop(crop).resize((80 * 5, 150 * 5), Image.NEAREST), (i * (80 * 5 + 6), 0))
    cs.save(OUT / 'before-after-crops.png')

    record = {'issue': 'GUI-12', 'glowRgb': glow.round(2).tolist(),
              'alphaByDistancePx': dict(zip(BINS.tolist(), alpha.round(4).tolist())),
              'fittedOn': used, 'nativeRebuildMeanAbsError': errs, 'targets': report,
              'plateNormalSha256': sha(PLATE),
              'method': 'hover = approved normal sprite, plate torso residue inpainted outside the figure, + native K<even>-K<odd> glow profile outside the silhouette only'}
    if args.write:
        for name, (_, hover, mask, dst, mask_dst) in built.items():
            (ASSETS / dst).write_bytes((OUT / dst).read_bytes())
            if mask_dst:
                (ASSETS / mask_dst).write_bytes((OUT / mask_dst).read_bytes())
        record['written'] = {p: sha(ASSETS / p) for p in
                             ('ranger-troop-hover.png', 'ranger-troop-hover-neutral.png',
                              'hobilar-troop-hover-neutral.png', 'hobilar-troop-hover-mask.png')}
    (OUT / 'provenance.json').write_text(json.dumps(record, indent=2), encoding='utf8')
    print('review:', OUT / 'before-after.png', 'and', OUT / 'before-after-crops.png')


if __name__ == '__main__':
    main()
