"""Render portrait-only 30/35-degree camera comparisons from the real donor scene.

Use Blender --background --threads 2 --python this_file -- --render, then
bundled Python this_file --finish. Does not alter world sprites or live GUI art.
"""
from pathlib import Path
import argparse
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_ranger_recruitment_portrait_v2 as portrait

portrait.OUT = Path(__file__).resolve().parent / 'output/ranger-barracks-angle-review'
portrait.CANDIDATES = [
    dict(key='front_elevation30', seconds=0.3, yaw=0, cameraElevation=30,
         description='Front-facing attack pose, camera 30 degrees above ground'),
    dict(key='front_elevation35', seconds=0.3, yaw=0, cameraElevation=35,
         description='Front-facing attack pose, camera 35 degrees above ground'),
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
