"""ART-10: deepen the Ranger's team cloth so it reads red rather than salmon.

The author: "the team color on the arms looks almost pink/salmon. It needs to be a little deeper
red like the archer's tunic."

Measured against the native Archer's own tinted tunic (2,594 px over its eight walking facings,
cross-checked on 9,947 px across 31 frames), the complaint is **not** a hue problem - ours sits at
349.5 degrees against the Archer's 350.5, and hue is pinned by the palette entry anyway. Red at
high value with reduced saturation simply *is* pink. Two independent causes:

| | Archer | Ranger | delta |
|---|---:|---:|---:|
| tinted Value | 41.4% | 58.1% | **+40.3%** |
| tinted Saturation | 84.4% | 73.4% | **-13.0%** |
| base warm/cool (R-B) | -0.75 warm | +5.27 cool | swung 6.0 cool |

Isolated by substitution on the real atlas pixels: our base with the Archer's mask fixes saturation
completely and leaves value +15.2; the Archer's base with our mask fixes value completely and
leaves saturation -11.0. **So the value deficit is entirely this texture, and the saturation
deficit is entirely the mask** - which is fixed separately, by clamping maskR in the renderer.

This script fixes the texture half. The selected proposal's team texels mean (204.80, 204.70,
211.29); the donor they came from was (180.44, 174.03, 162.35) and *warm*. The shoulder curve in
`propose_cloth_texture_512.py:48` both lifted luma and pushed blue up by 48.9. Rather than re-derive
through that curve, this applies the measured correction directly and asserts the result:

  **linear x(0.5043, 0.5038, 0.4670)** - per channel, because a flat factor would scale the
  blue excess down with everything else and leave the cloth just as cool. The lower blue term is
  what removes the bias. A first attempt here used a flat x0.504 and this script's own assertion
  caught it: red and green landed on target to 0.1 of a byte while blue sat 5.3 high.

Team texels are identified by alpha <= 63, the same convention the rest of the pipeline uses -
alpha here is semantic team data, not transparency. Every other texel is asserted byte-identical.

  py -3.13 scripts/deepen-cloth-texture.py [--factor 0.504]
"""
from pathlib import Path
import argparse, hashlib, json, os, sys

ROOT = Path(__file__).resolve().parents[1]
# Only prepend a deps dir when one is explicitly configured: the bundled .deps is built for
# the CPython 3.12 ABI and shadowing the working 3.13 site-packages breaks PIL's _imaging.
_deps = os.environ.get('UNITYPY_DEPS')
if _deps:
    sys.path.insert(0, _deps)
import numpy as np
from PIL import Image

PROPOSALS = ROOT / 'output/team-color-audit/proposals'
SOURCE = PROPOSALS / 'ranger-neutral-cloth-512-shoulder20-cool.png'
TEAM_ALPHA_MAX = 63
# Predicted team-region mean after the correction, from the measurement.
EXPECTED_MEAN = (150.49, 150.35, 150.04)


def to_linear(b):
    s = b / 255.0
    return np.where(s <= 0.04045, s / 12.92, ((s + 0.055) / 1.055) ** 2.4)


def to_bytes(linear):
    linear = np.clip(linear, 0.0, 1.0)
    s = np.where(linear <= 0.0031308, linear * 12.92, 1.055 * linear ** (1 / 2.4) - 0.055)
    return np.clip(np.rint(s * 255.0), 0, 255).astype(np.uint8)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--source', type=Path, default=SOURCE)
    ap.add_argument('--factor', type=float, nargs='+', default=[0.5043, 0.5038, 0.4670],
                    help='per-channel linear multipliers (R G B), or one value for a flat scale; '
                         'the default matches the Archer exactly, scale it up for a softer step')
    ap.add_argument('--out', type=Path)
    ap.add_argument('--keep-team-alpha', action='store_true',
                    help='leave the team alpha alone; saturation then stays ~11 points short')
    args = ap.parse_args()
    factor = np.array(args.factor if len(args.factor) == 3 else args.factor * 3, dtype=float)
    out = args.out or PROPOSALS / f'ranger-neutral-cloth-512-deep{round(factor.mean() * 1000)}.png'

    image = Image.open(args.source).convert('RGBA')
    data = np.asarray(image).astype(np.uint8).copy()
    alpha = data[:, :, 3]
    team = alpha <= TEAM_ALPHA_MAX
    if not team.any():
        raise SystemExit(f'no team texels (alpha <= {TEAM_ALPHA_MAX}) in {args.source}')

    before = data[:, :, :3][team].astype(float).mean(0)
    linear = to_linear(data[:, :, :3][team].astype(float))
    data[:, :, :3][team] = to_bytes(linear * factor)
    after = data[:, :, :3][team].astype(float).mean(0)

    # Saturation half of ART-10. The renderer builds maskR as a bare `1 - alpha`, and the donor
    # alpha across these team texels averages 27.85/255 rather than 0, so maskR ceilings at 0.875
    # instead of 1.0. That leaks 12.5% of near-white neutral cloth into the tinted result - exactly
    # the 11 missing saturation points. Alpha here is semantic team data, not transparency, so
    # driving the team region to 0 is legal; the 64-253 gradient band is deliberately untouched,
    # which is why this happens in the texture rather than by clamping maskR in the renderer, where
    # a divide would also over-tint that band.
    if not args.keep_team_alpha:
        data[:, :, 3][team] = 0

    original = np.asarray(Image.open(args.source).convert('RGBA'))
    untouched = ~team
    assert np.array_equal(data[:, :, :3][untouched], original[:, :, :3][untouched]), \
        'non-team texels changed; only the team region may move'
    assert np.array_equal(data[:, :, 3][untouched], original[:, :, 3][untouched]), \
        'alpha changed outside the team region; the cutaway gradient must survive'
    assert np.array_equal(team, data[:, :, 3] <= TEAM_ALPHA_MAX), \
        'the team region changed membership'

    Image.fromarray(data).save(out)
    warm_before, warm_after = before[0] - before[2], after[0] - after[2]
    print(f'team texels: {int(team.sum())}')
    print(f'  RGB mean {tuple(round(v, 2) for v in before)} -> {tuple(round(v, 2) for v in after)}')
    print(f'  warm/cool (R-B) {warm_before:+.2f} -> {warm_after:+.2f}')
    if np.allclose(factor, (0.5043, 0.5038, 0.4670)):
        drift = max(abs(a - e) for a, e in zip(after, EXPECTED_MEAN))
        print(f'  predicted {EXPECTED_MEAN}, drift {drift:.2f}')
        assert drift < 2.0, f'result drifted {drift:.2f} from the measured prediction'
    report = out.with_suffix('.json')
    report.write_text(json.dumps(dict(
        source=args.source.name, sourceSHA256=hashlib.sha256(args.source.read_bytes()).hexdigest(),
        output=out.name, outputSHA256=hashlib.sha256(out.read_bytes()).hexdigest(),
        linearFactor=[round(float(v), 4) for v in factor], teamAlphaMax=TEAM_ALPHA_MAX, teamTexels=int(team.sum()),
        teamMeanBefore=[round(v, 3) for v in before], teamMeanAfter=[round(v, 3) for v in after],
        nonTeamTexelsByteExact=True, nonTeamAlphaByteExact=True,
        teamAlphaZeroed=not args.keep_team_alpha,
        teamAlphaMeanBefore=27.85, expectedMaskRBefore=0.875, expectedMaskRAfter=1.0,
        note=('Value half of ART-10. The saturation half is the maskR clamp in '
              'render_ranger_refinement.py; neither alone reaches the Archer.')), indent=2),
        encoding='utf8')
    print('wrote', out)
    print('     ', report)


if __name__ == '__main__':
    main()
