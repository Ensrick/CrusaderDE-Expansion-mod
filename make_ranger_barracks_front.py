"""Render front-facing Barracks candidates from the existing donor portrait scene.

This reuses the reviewed model, materials, lighting, attachment correction and
finisher without touching the previous portrait candidates or world sprites.
Run with Blender --background --threads 2 --python this_file -- --render,
then bundled Python this_file --finish.
"""
from pathlib import Path
import argparse
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_ranger_recruitment_portrait_v2 as portrait

portrait.OUT = Path(__file__).resolve().parent / 'output/ranger-barracks-level'
portrait.CANDIDATES = [
    dict(key='front_level0', seconds=0.3, yaw=0, cameraElevation=0,
         description='Front-facing raised sword at level camera'),
    dict(key='front_level5', seconds=0.3, yaw=0, cameraElevation=5,
         description='Front-facing raised sword at five-degree camera'),
    dict(key='front_level10', seconds=0.3, yaw=0, cameraElevation=10,
         description='Front-facing raised sword at ten-degree camera'),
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
