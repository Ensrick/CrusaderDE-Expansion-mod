"""15-degree Ranger portrait using portrait-only 3D weapon refinements.

Blender --background --threads 2 --python this_file -- --render
Bundled Python this_file --finish
The donor scene, world sprites, and installed Barracks icon stay unchanged.
"""
from pathlib import Path
import argparse
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_ranger_recruitment_portrait_v2 as portrait

portrait.OUT = Path(__file__).resolve().parent / 'output/ranger-barracks-source15-refined'
portrait.RENDER_SIZE = 2048
portrait.CANDIDATES = [
    dict(key='ranger-front-15-refined', seconds=.28, yaw=0,
         cameraElevation=15, portraitFaceFillEnergy=250000,
         refinedWeaponGeometry=True,
         description='15-degree donor attack portrait with portrait-only bow, sheath, and sword refinements')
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
