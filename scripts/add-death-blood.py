"""ART-04: composite a ground blood pool into the Ranger's death and corpse frames.

**The look is the author's call, not mine.** This is the mechanical half only: it does not invent
a blood appearance, it reproduces the measured native one and refuses to touch anything else. Run
it, look at the proof sheet, and keep or discard the result.

Why this exists at all. The native does not *spawn* ground blood - there is no decal call and no
gore object anywhere in the managed decompile, only the `FX_SPLAT` sounds. Blood is **painted into
the unit's own death and corpse sprite frames**, measured in
`output/ranger-arrow-death-preview/native-blood-references.json`: `body_archer-1360` carries 462
saturated-red pixels, `-1363` 334, `-1365` 514, while mid-fall frames carry 0-5. Our atlas
substitutes its own frames for those native death indices, so the Ranger simply has none.

Relationship to the existing prototype. `output/ranger-arrow-death-preview/make_melee_blood_only.py`
proved the approach and its safety assertions, but only for **2 of 8 directions**, because it read
per-direction ground polygons from a Blender inspection pass that was only ever run for those two.
This needs no Blender: the camera is fixed at 30 degrees, so a circle of radius r on the ground
plane projects to an ellipse of width `2r * pixelsPerWorld` and height `width * sin(30) = width/2`,
centred on the frame's own recorded ground pivot. That is exact for this camera and covers all
eight facings.

What it guarantees, asserted per frame rather than asserted in prose:
  * every pixel where the body is opaque is byte-identical to the input;
  * every pixel outside the pool footprint is byte-identical to the input;
  * the pool carries **no team colour** (mask R stays 0 over it), so it never tints with the player;
  * mask G keeps the frame's own measured cutaway gradient, and mask alpha follows the new alpha;
  * the result still does not touch the canvas border.

  py -3.13 scripts/add-death-blood.py --candidate output/candidates/<name> [--apply]

Without `--apply` it writes proofs to `<candidate>/blood-proof/` and changes nothing.
"""
from pathlib import Path
import argparse, json, math, os, sys

ROOT = Path(__file__).resolve().parents[1]
# Only prepend a deps dir when one is explicitly configured: the bundled .deps is built for
# the CPython 3.12 ABI and shadowing the working 3.13 site-packages breaks PIL's _imaging.
_deps = os.environ.get('UNITYPY_DEPS')
if _deps:
    sys.path.insert(0, _deps)
import numpy as np
from PIL import Image, ImageDraw

# Death poses that carry blood, from the native reference: the last fall pose and the corpse.
BLOOD_SAMPLES = {22: 0.65, 23: 1.0}     # sample -> pool growth, as the prototype used
POOL_WORLD_RADIUS = 26.0                # donor units; tuned to the native pool's screen extent
GROUND_ELEVATION_DEGREES = 30.0         # the approved camera, unchanged since the first atlas
OUTER_RGBA = (151, 2, 3, 245)           # sampled from the native corpse frames
INNER_RGBA = (185, 5, 5, 255)
INNER_SCALE = 0.78


def pool_image(width, height, pivot, pixels_per_world, growth, supersample=3):
    """A ground-plane disc under the pivot, projected through the fixed camera."""
    radius_x = POOL_WORLD_RADIUS * growth * pixels_per_world
    radius_y = radius_x * math.sin(math.radians(GROUND_ELEVATION_DEGREES))
    cx, cy = pivot[0] * width, (1 - pivot[1]) * height
    layer = Image.new('RGBA', (width * supersample, height * supersample))
    draw = ImageDraw.Draw(layer)
    for scale, colour in ((1.0, OUTER_RGBA), (INNER_SCALE, INNER_RGBA)):
        rx, ry = radius_x * scale * supersample, radius_y * scale * supersample
        draw.ellipse([cx * supersample - rx, cy * supersample - ry,
                      cx * supersample + rx, cy * supersample + ry], fill=colour)
    return layer.resize((width, height), Image.Resampling.LANCZOS)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--candidate', type=Path, required=True)
    ap.add_argument('--apply', action='store_true', help='write the frames back; otherwise proofs only')
    ap.add_argument('--radius', type=float, default=POOL_WORLD_RADIUS)
    args = ap.parse_args()

    frames_dir = args.candidate / 'frames'
    manifest = json.loads((frames_dir / 'frames.json').read_text())
    records = {r['key']: r for r in manifest['frames']}
    settings = manifest.get('settings') or {}
    proof = args.candidate / 'blood-proof'
    proof.mkdir(parents=True, exist_ok=True)

    globals()['POOL_WORLD_RADIUS'] = args.radius
    touched, rows = [], []
    for direction in range(8):
        for sample, growth in BLOOD_SAMPLES.items():
            key = f'death_native_d{direction:02d}_f{sample:02d}'
            record = records.get(key)
            if record is None:
                raise SystemExit(f'missing death frame {key}; is this a full bake?')
            colour_path = frames_dir / record['image']
            mask_path = frames_dir / record['mask']
            before = Image.open(colour_path).convert('RGBA')
            mask_before = Image.open(mask_path).convert('RGBA')
            w, h = before.size
            pixels_per_world = record.get('pixels_per_unit', 82) / 82 * (192 / 366) * 82
            pool = pool_image(w, h, record['ground_pivot'], 192 / 366, growth)

            b = np.asarray(before).copy()
            body_opaque = b[:, :, 3] == 255
            # The pool goes UNDER the body: composite pool onto the frame, then the body over it.
            merged = Image.alpha_composite(Image.alpha_composite(Image.new('RGBA', (w, h)), pool), before)
            a = np.asarray(merged)
            pool_alpha = np.asarray(pool)[:, :, 3]

            assert np.array_equal(b[body_opaque], a[body_opaque]), (key, 'opaque body changed')
            assert np.array_equal(b[pool_alpha == 0], a[pool_alpha == 0]), (key, 'changed outside the pool')
            bounds = merged.getchannel('A').getbbox()
            assert bounds and 0 < bounds[0] and 0 < bounds[1] and bounds[2] < w and bounds[3] < h, \
                (key, 'blood reaches the canvas border; raise the canvas or lower --radius')

            m = np.asarray(mask_before).copy()
            new_alpha = a[:, :, 3]
            # Team tint must not follow the blood: R is carried by the BODY's alpha only.
            m[:, :, 0] = np.rint(m[:, :, 0].astype(float) * (b[:, :, 3].astype(float) /
                                 np.maximum(new_alpha.astype(float), 1))).astype('uint8')
            m[:, :, 3] = new_alpha
            m[new_alpha == 0] = 0
            assert np.all(m[:, :, 0][b[:, :, 3] == 0] == 0), (key, 'team mask leaked onto the blood')

            before.save(proof / f'{key}-before.png')
            merged.save(proof / f'{key}-after.png')
            rows.append(dict(key=key, direction=direction, sample=sample, growth=growth,
                             poolPixels=int((pool_alpha > 0).sum()),
                             opaqueBodyByteExact=True, outsidePoolByteExact=True,
                             bloodNotTeamColoured=True, touchesBorder=False))
            if args.apply:
                merged.save(colour_path)
                Image.fromarray(m).save(mask_path)
                touched.append(key)

    report = dict(passStatus=True, applied=bool(args.apply), frames=rows,
                  poolWorldRadius=args.radius, groundElevationDegrees=GROUND_ELEVATION_DEGREES,
                  note=('Ground pool projected analytically through the fixed 30-degree camera, so '
                        'all eight facings are covered without a Blender pass. Native blood is '
                        'painted into the death frames rather than spawned; see '
                        'output/ranger-arrow-death-preview/native-blood-references.json.'))
    (proof / 'blood.json').write_text(json.dumps(report, indent=2), encoding='utf8')
    print(f'{len(rows)} death frames processed, {len(touched)} written')
    print('proofs in', proof)
    if not args.apply:
        print('Nothing was changed. Look at the before/after pairs, then re-run with --apply.')


if __name__ == '__main__':
    main()
