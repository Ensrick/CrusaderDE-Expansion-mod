"""ART-13/14 review aid: flat part-ID masks for the bow, back quiver and sheathed sword (Blender).

The review sheet reports each part's brightness old vs new. Reading that from the finished
sprites needs to know which pixels ARE the part, with the body in front of it occluding it
correctly, so this renders the same pose as the bake with flat emission colours instead of
materials: bow + string = red, quiver + its arrows = green, scabbard + sword guard/grip = blue,
everything else black (it still occludes). Same camera, canvas and frame convention as
`render_ranger_refinement.py`. Masks only - nothing here is packed or installed.

  blender --background --factory-startup --threads 2 --python scripts/render-part-masks.py -- \
      --manifest output/candidates/<c>/raw/frames.json --keys idle_native_d00_f01 ... --out <dir>

The bow/gear construction is read back from the manifest's own recorded settings, so the old
and the new candidate are each measured with the geometry they were baked with.
"""
import argparse, json, math, sys
from pathlib import Path
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
p = argparse.ArgumentParser()
p.add_argument('--scene', type=Path, default=ROOT / 'output/ranger-sword-actions.blend')
p.add_argument('--manifest', type=Path, required=True)
p.add_argument('--keys', nargs='+', help='explicit keys; or --all-sheathed')
p.add_argument('--all-sheathed', action='store_true',
               help='ART-16: non-melee poses; blade drawn yellow; count visible blade pixels afterwards')
p.add_argument('--per-clip', type=int, default=4, help='with --all-sheathed: samples per clip and facing (0 = all)')
p.add_argument('--out', type=Path, required=True)
args = p.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
args.out = args.out.resolve()
args.out.mkdir(parents=True, exist_ok=True)
man = json.loads(args.manifest.read_text())
cfg = man['settings']
frames = {f['key']: f for f in man['frames']}
inspection = str(ROOT / 'output/ranger-bow-preview/donor-inspection.json')

bpy.ops.wm.open_mainfile(filepath=str(args.scene))
scene = bpy.context.scene
rig, body = bpy.data.objects['RangerRig'], bpy.data.objects['Ranger']
bow, arrow, sword = bpy.data.objects['RangerBow'], bpy.data.objects.get('RangerArrow'), bpy.data.objects.get('RangerSword')
import ranger_arrow, ranger_bow_flex, ranger_sheath, ranger_sword_sheath, ranger_gear_readability
a = cfg.get('arrow') or {}
if a:
    ranger_arrow.install(shaft_factor=a['shaftCrossFactor'], fletch_factor=a['fletchCrossFactor'], log=lambda *x: None)
b = cfg['bowFlex']
ranger_bow_flex.install(scene, str(ROOT / 'output/ranger-bow.json'), limb_length=b['limbLengthFactor'],
                        limb_cross=b['limbCrossSectionFactor'], brace_factor=b['braceFactor'],
                        grip_cross=b.get('gripCrossSectionFactor', 1.0), draw_gain=b.get('drawGain', 1.0),
                        draw_axis_max_degrees=b.get('drawAxisMaxDegrees'), max_draw=b.get('maxDraw'),
                        depth_ratio=b.get('depthRatio', 1.0),
                        log=lambda *x: None)
sh = cfg['sheath']
ranger_sheath.install(inspection, length_factor=sh['lengthFactor'], cross_factor=sh['crossSectionFactor'],
                      log=lambda *x: None)
sheath_matrix, sheath_info = ranger_sword_sheath.measure(rig, body, sword, log=lambda *x: None,
                                                         seat=bool(cfg['swordSheath'].get('seated')),
                                                         standoff=cfg['swordSheath'].get('guardStandoff'))
blade = set(range(156, 168))
gear = cfg.get('gear')
if gear:
    ranger_gear_readability.install(inspection, quiver_scale=gear['quiverScale'],
                                    quiver_outward=gear.get('quiverOutward', 0.0),
                                    quiver_anchor_along=gear.get('quiverAnchorAlong', 0.5),
                                    blade_faces=sorted(blade), log=lambda *x: None)
comps = json.loads(Path(inspection).read_text())['components']
quiver = set(comps[9]['vertices']) | {v for c in range(11, 26) for v in comps[c]['vertices']}
scabbard = set(comps[10]['vertices'])


def flat(name, rgb):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    e = nt.nodes.new('ShaderNodeEmission')
    e.inputs['Color'].default_value = (*rgb, 1)
    o = nt.nodes.new('ShaderNodeOutputMaterial')
    nt.links.new(e.outputs[0], o.inputs['Surface'])
    return m


black, red, green, blue = (flat('id-black', (0, 0, 0)), flat('id-bow', (1, 0, 0)),
                           flat('id-quiver', (0, 1, 0)), flat('id-sword', (0, 0, 1)))
yellow = flat('id-blade', (1, 1, 0))


def paint(obj, choose):
    obj.data.materials.clear()
    for m in (black, red, green, blue, yellow):
        obj.data.materials.append(m)
    for poly in obj.data.polygons:
        poly.material_index = choose(poly)


paint(body, lambda p: 2 if set(p.vertices) <= quiver else 3 if set(p.vertices) <= scabbard else 0)
paint(bow, lambda p: 1)
if arrow:
    paint(arrow, lambda p: 0)
# A sheathed blade inside the scabbard is hidden by it; any yellow pixel is blade showing outside.
paint(sword, lambda p: (4 if args.all_sheathed else 0) if p.index in blade else 3)
if args.all_sheathed:
    groups = {}
    for k, f in frames.items():
        if 'attack_front' not in f.get('sourceClip', f['clip']):
            groups.setdefault((f['clip'], f['direction']), []).append(k)
    args.keys = []
    for ks in groups.values():
        ks.sort()
        n = args.per_clip
        args.keys += ks if not n or len(ks) <= n else [ks[round(i * (len(ks) - 1) / (n - 1))] for i in range(n)]
report = {}
scene.render.engine = 'CYCLES'
scene.cycles.samples = 1
scene.cycles.use_denoising = False
scene.cycles.filter_width = 0.01
scene.render.film_transparent = True
scene.view_settings.view_transform = 'Raw'
scene.render.image_settings.color_mode = 'RGBA'
target = Vector((0, 0, 120))
scene.camera.location = target + Vector((0, -600, 600 * math.tan(math.radians(30))))
scene.camera.rotation_euler = (target - scene.camera.location).to_track_quat('-Z', 'Y').to_euler()
for key in args.keys:
    f = frames[key]
    src = f.get('sourceClip', f['clip'])
    clip = src if src.startswith('soldier.') else 'soldier.ranger.' + src
    rig.animation_data.action = bpy.data.actions[clip]
    rig.rotation_euler.z = math.pi * f['direction'] / 4
    melee = 'attack_front' in clip
    if arrow:
        arrow.hide_render = not f.get('arrowVisible', False) or melee
    sword.hide_render = False
    frame = 1 + 30 * f['seconds']
    scene.frame_set(int(frame), subframe=frame - int(frame))
    if melee:
        ranger_sword_sheath.draw(sword)
    else:
        ranger_sword_sheath.sheathe(rig, sword, sheath_matrix, sheath_info['bone'])
    bpy.context.view_layer.update()
    scene.render.resolution_x = scene.render.resolution_y = f['renderSize']
    scene.camera.data.ortho_scale = f['orthographicScale']
    scene.render.filepath = str(args.out / (key + '_id.png'))
    bpy.ops.render.render(write_still=True)
    print('PART_MASK', key, flush=True)
# Visible-blade counting is done outside Blender (scripts/count-visible-blade.py): reading every
# render back into bpy.data.images crashed a 776-pose sweep silently after 322 poses.
