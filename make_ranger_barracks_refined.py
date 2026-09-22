"""Isolated 35-degree Barracks portrait candidate with 3D weapon refinements.

Run hidden Blender --background --threads 2 --python this_file -- --render,
then bundled Python this_file --finish. This does not install game assets.
"""
from pathlib import Path
import argparse
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_ranger_recruitment_portrait_v2 as portrait

portrait.OUT = Path(__file__).resolve().parent / 'output/ranger-barracks-refined'
portrait.CANDIDATES = [
    dict(key='front_35_refined', seconds=0.3, yaw=0, cameraElevation=35,
         refinedWeaponGeometry=True,
         description='Front-facing raised sword, 35-degree camera and refined 3D weapons'),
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
