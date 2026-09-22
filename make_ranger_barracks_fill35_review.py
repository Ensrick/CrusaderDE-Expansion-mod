"""Preview restrained face fill on the unaltered donor pose at 35 degrees."""
from pathlib import Path
import argparse
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_ranger_recruitment_portrait_v2 as portrait

portrait.OUT = Path(__file__).resolve().parent / 'output/ranger-barracks-fill35-review'
portrait.CANDIDATES = [
    dict(key=f'fill_{energy//1000:03d}k', seconds=.28, yaw=0,
         cameraElevation=35, portraitFaceFillEnergy=energy,
         description=f'35 degree camera; original attack-front pose at .28 s; front fill {energy} W')
    for energy in (0, 250000, 500000, 800000)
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
