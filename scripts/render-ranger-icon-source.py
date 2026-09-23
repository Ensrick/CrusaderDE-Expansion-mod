"""GUI-10: re-render the Barracks/editor icon source pose, neutral, with its team mask.

The icon (`ui-research/Assets/ranger-barracks-fullbody*.png`) was built from
`output/ranger-barracks-level/front_level0-red.png`: team red baked in, so it could never show another
player's colour, and rendered with the pre-ART-10 cloth, which is why its arms read light.

This renders the same pose (attack_front_01 at 0.3s, yaw 0, level camera) through the same portrait
setup, but with the ART-10 Archer-matched cloth and the current production bow, arrow and sheath.
The renderer writes a beauty image and a `_m` mask whose red channel is the team amount - exactly
what the runtime needs to tint the icon for any player: pixel = base x ((1-m) + m x teamColour).

  blender --background --factory-startup --threads 2 --python scripts/render-ranger-icon-source.py
Then: py -3.13 scripts/build-ranger-team-icons.py
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import make_ranger_recruitment_portrait_v2 as portrait

portrait.OUT = ROOT / 'output/ranger-icon-source-v2'
portrait.CANDIDATES = [dict(key='front_level0', seconds=0.3, yaw=0, cameraElevation=0,
                            description='GUI-10: front-facing raised sword at level camera, neutral + mask')]
portrait.COLOUR_TEXTURE = ROOT / 'output/team-color-audit/proposals/ranger-cloth-512-archer-matched.png'
portrait.EXTRA_ARGS = ('--bow-flex', '--bow-limb-length', '1.3', '--bow-limb-cross', '1.22',
                       '--arrow-readable', '--sheath', '--sheath-length', '1.2', '--sheath-cross', '1.22')
portrait.render()
