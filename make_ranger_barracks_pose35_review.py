"""Preview nearby donor attack poses at a true 35-degree portrait camera."""
from pathlib import Path
import argparse
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_ranger_recruitment_portrait_v2 as portrait

portrait.OUT = Path(__file__).resolve().parent / 'output/ranger-barracks-pose35-review'
portrait.CANDIDATES = [
    dict(key=f'attack_{int(t * 100):02d}', seconds=t, yaw=0, cameraElevation=35,
         description=f'Attack front at {t:.2f} seconds, camera 35 degrees')
    for t in (0.0, 0.1, 0.2, 0.35, 0.4)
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
