"""Preview broad-blade attack timing and modest head pitch at 35 degrees."""
from pathlib import Path
import argparse
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_ranger_recruitment_portrait_v2 as portrait

portrait.OUT = Path(__file__).resolve().parent / 'output/ranger-barracks-finalpose35-review'
portrait.CANDIDATES = [
    dict(key='attack_028_head_m15', seconds=.28, yaw=0, cameraElevation=35,
         portraitHeadPitchDegrees=-15, description='0.28 s, head local X -15 degrees'),
    dict(key='attack_030_head_m15', seconds=.30, yaw=0, cameraElevation=35,
         portraitHeadPitchDegrees=-15, description='0.30 s, head local X -15 degrees'),
    dict(key='attack_030_head_p15', seconds=.30, yaw=0, cameraElevation=35,
         portraitHeadPitchDegrees=15, description='0.30 s, head local X +15 degrees'),
    dict(key='attack_032_head_m15', seconds=.32, yaw=0, cameraElevation=35,
         portraitHeadPitchDegrees=-15, description='0.32 s, head local X -15 degrees'),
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
