"""Second isolated 15-degree Ranger portrait: longer bow, restrained sheath.

Blender --background --threads 2 --python this_file -- --render
Bundled Python this_file --finish
All geometry changes are in memory for this portrait render only.
"""
from pathlib import Path
import argparse
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_ranger_recruitment_portrait_v2 as portrait

portrait.OUT = Path(__file__).resolve().parent / 'output/ranger-barracks-source15-bow120'
portrait.RENDER_SIZE = 2048
portrait.CANDIDATES = [
    dict(key='ranger-front-15-bow120', seconds=.28, yaw=0,
         cameraElevation=15, portraitFaceFillEnergy=250000,
         refinedWeaponGeometry=True,
         description='15-degree donor portrait, bow 1.20, sheath 1.06, polished narrow sword')
]

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--render', action='store_true')
    parser.add_argument('--finish', action='store_true')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else None)
    if args.render:
        import ranger_weapon_geometry as geometry

        def apply_candidate(bow, body, sword):
            return {
                'bow': geometry.lengthen_bow(bow, limb_factor=1.20),
                'sheath': geometry.lengthen_and_clear_sheath(
                    body, length_factor=1.06, cross_section_factor=1.02,
                    outward_at_tip=8.0),
                'sword': geometry.slim_and_polish_sword(sword),
            }

        geometry.apply = apply_candidate
        portrait.render()
    if args.finish:
        portrait.finish()
