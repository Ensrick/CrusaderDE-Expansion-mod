"""ART-13 check: does the enlarged back quiver clip into the body in any pose? (Blender script)

Steps every Ranger clip the atlas bakes through --poses (16) evenly spaced poses and counts quiver/arrow
vertices that sit inside the rest of the posed body (`ranger_gear_readability.clipping_audit`),
once for the donor quiver and once scaled. The quiver is rigid on Bip01 Spine1, so facing does
not matter; the arms, head and cloth moving around it do. The scaled quiver must not add
penetration anywhere the donor quiver had none.

  blender --background --factory-startup --threads 2 --python scripts/probe-quiver-clipping.py -- \
      [--scale 1.15] [--out output/quiver-clipping.json]
"""
import argparse, importlib, json, sys
from pathlib import Path
import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
p = argparse.ArgumentParser()
p.add_argument('--scene', type=Path, default=ROOT / 'output/ranger-sword-actions.blend')
p.add_argument('--inspection', type=Path, default=ROOT / 'output/ranger-bow-preview/donor-inspection.json')
p.add_argument('--scale', type=float, default=1.15)
p.add_argument('--outward', type=float, default=0.6)
p.add_argument('--anchor-along', type=float, default=0.0)
p.add_argument('--poses', type=int, default=16)
p.add_argument('--out', type=Path, default=ROOT / 'output/quiver-clipping.json')
args = p.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])

CLIPS = ['idle_01', 'idle_02', 'walk_01', 'run_01', 'shoot_bow_01', 'shoot_bow_end_01',
         'volley_pullback_01', 'volley_release_01', 'attack_front_01', 'attack_front_02']
results = {}
for scale in (1.0, args.scale):
    bpy.ops.wm.open_mainfile(filepath=str(args.scene))
    import ranger_gear_readability as g
    importlib.reload(g)
    report = g.install(str(args.inspection), quiver_scale=scale, log=lambda *a: None,
                       quiver_outward=0.0 if scale == 1.0 else args.outward,
                       quiver_anchor_along=0.5 if scale == 1.0 else args.anchor_along)
    rig = bpy.data.objects['RangerRig']
    rows = {}
    names = ['soldier.ranger.' + c for c in CLIPS] + [a.name for a in bpy.data.actions
                                                      if a.name.startswith('soldier.generic.death')]
    for name in names:
        action = bpy.data.actions.get(name)
        if action is None:
            continue
        rig.animation_data.action = action
        first, last = action.frame_range
        worst = (0, 0.0)
        for i in range(args.poses):
            frame = first + (last - first) * i / (args.poses - 1)
            bpy.context.scene.frame_set(int(frame), subframe=frame - int(frame))
            inside, depth = g.clipping_audit(report['quiverVertexIds'])
            worst = max(worst, (inside, round(depth, 3)))
        rows[name] = worst
    results[str(scale)] = rows
    print(scale, rows, flush=True)
worse = {n: (results['1.0'][n], results[str(args.scale)][n]) for n in results['1.0']
         if results[str(args.scale)][n][0] > results['1.0'][n][0]}
out = dict(scale=args.scale, outward=args.outward, anchorAlong=args.anchor_along, perClipWorst=results, clipsWithAddedPenetration=worse,
           passStatus=not worse)
args.out.write_text(json.dumps(out, indent=2), encoding='utf8')
print('added penetration:', worse or 'none')
print('wrote', args.out)
