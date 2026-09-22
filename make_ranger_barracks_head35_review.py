"""Preview portrait-only Ranger head pitch at a true 35-degree camera."""
from pathlib import Path
import argparse
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_ranger_recruitment_portrait_v2 as portrait

portrait.OUT = Path(__file__).resolve().parent / 'output/ranger-barracks-head35-review'
portrait.CANDIDATES = [
    dict(key=f'head_{angle:+03d}'.replace('+', 'p').replace('-', 'm'),
         seconds=0.35, yaw=0, cameraElevation=35,
         portraitHeadPitchDegrees=angle,
         description=f'35 degree camera, donor attack at 0.35 s, head local X {angle} degrees')
    for angle in (-20, -10, 10, 20)
]

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--render', action='store_true')
    parser.add_argument('--finish', action='store_true')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else None)
    if args.render:
        portrait.render()
    if args.finish:
        portrait.finish()
