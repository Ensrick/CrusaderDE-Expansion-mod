"""Hobilar stage 1: where do the lance and the shield actually belong? (Blender script)

`HOBILAR_STATUS.md` records the blocker plainly: the lance and shield import, but their donor
origins sit away from the rider's hands, so `preview-hobilar.py` hides them. Nothing can be baked
until they are mounted, because a cavalryman without his lance is not the unit.

This probe answers the question with measurements instead of a guess. It imports the rider, the
lance and the shield, then reports:

  * every armature bone whose name suggests a hand, forearm or prop socket, with its rest-pose
    head and tail in world space;
  * each prop's world bounding box, its longest axis, and the two candidate grip points (the ends
    of that axis, and the centre);
  * for each prop, the bone whose head lands nearest a candidate grip point, and how far off it is.

If a prop's grip already sits on a hand bone, the answer is "parent to that bone, no offset" and
the previews were hiding them for some other reason. If it does not, this prints the exact offset
a mount would have to apply, which is what stage 2 needs.

Read-only: imports, measures, prints. Writes nothing and renders nothing.

  blender --background --factory-startup --threads 1 \
      --python scripts/probe-hobilar-attachment.py -- [--json <path>]
"""
import argparse, json, sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
ADDON_ROOT = ROOT / 'output' / 'hobilar-gr2-importer'
SH2 = Path(r'C:\Program Files (x86)\Steam\steamapps\common\Stronghold 2\meshes\units')

p = argparse.ArgumentParser(description=__doc__,
                            formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument('--json', type=Path, default=ROOT / 'output/sh2-hobilar/attachment-probe.json')
p.add_argument('--animation', default='lc_idle_1',
               help='rider clip to pose with, or "none" for the bind pose')
args = p.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])

if str(ADDON_ROOT) not in sys.path:
    sys.path.insert(0, str(ADDON_ROOT))
import io_scene_gr2  # noqa: E402
io_scene_gr2.register()

bpy.ops.wm.read_factory_settings(use_empty=True)


def import_gr2(path, animation=None):
    """Same call `scripts/preview-hobilar.py` uses; keep the two in step."""
    if not path.is_file():
        raise FileNotFoundError(path)
    before = set(bpy.data.objects)
    result = bpy.ops.import_scene.gr2_native(
        filepath=str(path),
        animation_filepath=str(animation) if animation else '',
        scale=1.0, max_meshes=64, load_textures=True, flip_uv_v=True)
    if 'FINISHED' not in result:
        raise RuntimeError(f'import failed: {path}: {result}')
    return [o for o in bpy.data.objects if o not in before]


models, anims = SH2 / 'models', SH2 / 'animations/soldier'
clip = None if args.animation == 'none' else anims / f'{args.animation}.GR2'
rider = import_gr2(models / 'light_cavalry.high.GR2', clip)
lance = import_gr2(models / 'light_cavalry_lance.GR2')
shield = import_gr2(models / 'light_cavalry_shield.GR2')
bpy.context.view_layer.update()

armatures = [o for o in rider if o.type == 'ARMATURE']
print(f'rider objects: {[o.name for o in rider]}')
print(f'armatures: {[o.name for o in armatures]}')
if not armatures:
    raise SystemExit('no armature imported with the rider; cannot locate hands')
rig = armatures[0]

bones = {}
for b in rig.pose.bones:
    head = rig.matrix_world @ b.head
    tail = rig.matrix_world @ b.tail
    bones[b.name] = (head, tail)
print(f'\n{len(bones)} bones. Hand / forearm / prop candidates:')
KEYS = ('hand', 'fore', 'prop', 'weapon', 'grip', 'finger', 'palm', 'r ', 'l ')
interesting = {n: v for n, v in bones.items() if any(k in n.lower() for k in KEYS[:6])}
for n, (h, t) in sorted(interesting.items()):
    print(f'  {n:34} head=({h.x:8.2f},{h.y:8.2f},{h.z:8.2f}) tail=({t.x:8.2f},{t.y:8.2f},{t.z:8.2f})')
if not interesting:
    print('  (none matched; full bone list follows)')
    for n in sorted(bones):
        print('   ', n)

report = {'animation': args.animation, 'bones': {n: [list(h), list(t)] for n, (h, t) in bones.items()},
          'props': {}}

for label, objects in (('lance', lance), ('shield', shield)):
    meshes = [o for o in objects if o.type == 'MESH']
    if not meshes:
        print(f'\n{label}: no mesh imported'); continue
    pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    lo = Vector((min(p_.x for p_ in pts), min(p_.y for p_ in pts), min(p_.z for p_ in pts)))
    hi = Vector((max(p_.x for p_ in pts), max(p_.y for p_ in pts), max(p_.z for p_ in pts)))
    extent = hi - lo
    axis = max(range(3), key=lambda i: extent[i])
    centre = (lo + hi) / 2
    ends = []
    for end in (lo[axis], hi[axis]):
        pt = centre.copy()
        pt[axis] = end
        ends.append(pt)
    print(f'\n{label}: meshes={[o.name for o in meshes]} verts={sum(len(o.data.vertices) for o in meshes)}')
    print(f'  bbox lo=({lo.x:8.2f},{lo.y:8.2f},{lo.z:8.2f}) hi=({hi.x:8.2f},{hi.y:8.2f},{hi.z:8.2f})')
    print(f'  extent=({extent.x:8.2f},{extent.y:8.2f},{extent.z:8.2f}) longest axis={"XYZ"[axis]}')
    candidates = {'minEnd': ends[0], 'centre': centre, 'maxEnd': ends[1]}
    entry = {'meshes': [o.name for o in meshes], 'bbox': [list(lo), list(hi)],
             'longestAxis': 'XYZ'[axis], 'nearest': {}}
    for cname, cpt in candidates.items():
        best = min(bones, key=lambda n: (bones[n][0] - cpt).length)
        d = (bones[best][0] - cpt).length
        print(f'  grip candidate {cname:7} ({cpt.x:8.2f},{cpt.y:8.2f},{cpt.z:8.2f}) '
              f'-> nearest bone {best!r} at {d:.2f}')
        entry['nearest'][cname] = {'point': list(cpt), 'bone': best, 'distance': d,
                                   'offsetToBoneHead': list(bones[best][0] - cpt)}
    report['props'][label] = entry

# Scale reference: how big is the rider, so a distance can be read as "near" or "far"?
rider_meshes = [o for o in rider if o.type == 'MESH']
if rider_meshes:
    pts = [o.matrix_world @ Vector(c) for o in rider_meshes for c in o.bound_box]
    height = max(p_.z for p_ in pts) - min(p_.z for p_ in pts)
    report['riderHeight'] = height
    print(f'\nrider height {height:.2f} world units - read the distances above against this')

args.json.parent.mkdir(parents=True, exist_ok=True)
args.json.write_text(json.dumps(report, indent=2), encoding='utf8')
print('wrote', args.json)
