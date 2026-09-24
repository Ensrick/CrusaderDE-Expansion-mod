"""Background-only donor rendering with measured native shadow/mask conventions.

Keeps the user-approved 30-degree camera and 192/366 pixel/world ratio.
Projected posed-mesh triangles are rasterized by finish_ranger_refinement.py.
Use Blender --background --threads 2 --python this_file -- [arguments].
"""
from pathlib import Path
import argparse
import hashlib
import json
import math
import os
import sys
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

ROOT = Path(__file__).resolve().parent
p = argparse.ArgumentParser()
p.add_argument('--scene', type=Path, default=ROOT/'output/ranger-sword-actions.blend')
p.add_argument('--mapping', type=Path, default=ROOT/'output/feedback-coverage/ranger-feedback-extended-mapping.json')
p.add_argument('--extra-plan', type=Path, default=ROOT/'output/feedback-coverage/ranger-feedback-extended-plan.json')
p.add_argument('--output', type=Path, default=ROOT/'output/ranger-refined-raw')
p.add_argument('--preview', action='store_true')
p.add_argument('--resume', action='store_true')
p.add_argument('--keys', nargs='+', help='Render only these semantic frames, for bounded padding corrections')
p.add_argument('--canvas-size', type=int, help='Larger transparent canvas, preserving pixel/world ratio')
p.add_argument('--lighting', choices=('refined-v1','bright-v2','contrast-v3','overhead-v4','overhead-v5','balanced-v6','native-v7'), default='bright-v2')
# ART-15: native-v7 = balanced-v6 energies with key/fill moved to match the light measured in native
# DE sprites (LIGHTING.md, scripts/measure-native-light.py). Both lights are RE-AIMED at the target.
p.add_argument('--key-location', type=lambda v: tuple(float(x) for x in v.split(',')))
p.add_argument('--fill-location', type=lambda v: tuple(float(x) for x in v.split(',')))
p.add_argument('--key-energy', type=float)
p.add_argument('--fill-energy', type=float)
p.add_argument('--ambient', type=float)
p.add_argument('--reuse-geometry', type=Path, help='Validated prior frames.json: reuse unchanged masks/shadows; blade-profile geometry changes still regenerate both passes')
p.add_argument('--reuse-shadows', type=Path, help='Reuse prior canvas/pivot/shadow geometry for matching keys, but render fresh color and mask data')
p.add_argument('--samples',type=int,default=16)
p.add_argument('--render-threads',type=int,default=2,choices=(1,2,3,4),help='Bounded background CPU workers (default2)')
p.add_argument('--no-denoise',action='store_true')
p.add_argument('--pixel-filter',type=float,default=1.5)
p.add_argument('--colour-texture',type=Path,help='Optional local material-source variant with identical UV layout and packed team alpha')
p.add_argument('--normal-texture',type=Path,help='Decoded donor tangent normal map (independent RGB data)')
p.add_argument('--normal-strength',type=float,default=.5)
p.add_argument('--bow-flex', action='store_true',
               help='ART-01: longer limbs, lighter wood, a real string, and limb bend solved per '
                    'frame while the shot is drawn. Off by default so the approved look is '
                    'reproducible; ranger_bow_flex.py holds the construction.')
p.add_argument('--bow-limb-length', type=float, default=1.12, help='limb length multiplier with --bow-flex')
p.add_argument('--bow-limb-cross', type=float, default=1.08, help='limb cross-section multiplier with --bow-flex')
# ART-14 bow readability; defaults reproduce every earlier bake exactly.
p.add_argument('--bow-brace-factor', type=float, help='string length as a fraction of the unstrung span (module default 0.93)')
p.add_argument('--bow-grip-cross', type=float, default=1.0, help='grip ring cross-section, thickened in place')
p.add_argument('--bow-draw-gain', type=float, default=1.0, help='multiplies the bend a draw adds above the brace')
p.add_argument('--bow-draw-axis-max', type=float, help='nock must sit within this cone behind the string to count as drawn')
p.add_argument('--bow-max-draw', type=float, help='deepest nock distance that counts as drawn (module default 120)')
p.add_argument('--bow-depth-ratio', type=float, default=1.0,
               help='ART-14: limb/grip DEPTH (draw axis) relative to the cross factor; width unchanged')
p.add_argument('--sword-seat', action='store_true',
               help='ART-16: centre the sheathed blade on the scabbard tube and seat the guard at the mouth')
p.add_argument('--bow-wood-gain', type=float, default=1.0, help='extra multiplier on the lightened wood colour')
p.add_argument('--gear-readable', action='store_true',
               help='ART-13: 15%% larger, brighter back quiver (bottom-anchored, clipping-audited) and '
                    'brighter sheathed-sword hilt and scabbard (ranger_gear_readability.py)')
p.add_argument('--arrow-readable', action='store_true',
               help='ART-01d: thicken and lighten the drawn arrow (ranger_arrow.py). Off by '
                    'default so an atlas without it can still be reproduced byte for byte.')
p.add_argument('--arrow-shaft-cross', type=float, default=2.00)
p.add_argument('--arrow-fletch-cross', type=float, default=1.55)
p.add_argument('--sheath', action='store_true',
               help='ART-02: enlarge the hip sheath (body component 10, Pelvis-weighted). Off by '
                    'default so the approved look stays reproducible.')
p.add_argument('--sheath-length', type=float, default=1.06)
p.add_argument('--sheath-cross', type=float, default=1.12)
p.add_argument('--sword-sheathed', action='store_true',
               help='ART-07: outside melee, place the sword IN the scabbard instead of hiding it. '
                    'Requires --sheath, because the donor scabbard is shorter than the blade.')
p.add_argument('--donor-inspection', type=Path,
               default=ROOT/'output/ranger-bow-preview/donor-inspection.json')
p.add_argument('--sword-profile', choices=('original','readable-v1','readable-v2','readable-v3','readable-v4'), default='original',
               help='Review-only blade cross-section and metal treatment; grip, length and body scale stay fixed')
args = p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
# Blender resolves plain relative render paths differently from pathlib on
# Windows. Freeze every supplied path before handing any of them to Blender.
for argument, value in vars(args).items():
    if isinstance(value, Path):
        setattr(args, argument, value.resolve())
args.output.mkdir(parents=True, exist_ok=True)
source = json.loads((ROOT/'output/ranger-death-expanded-frames/frames.json').read_text())
frames = {f['key']:dict(f) for f in source['frames']}
for track in json.loads(args.extra_plan.read_text())['tracks']:
    for direction in track.get('directions',range(8)):
        for ordinal,timing in enumerate(track['samples']):
            sample = timing.get('sampleIndex',ordinal)
            key = f"{track['key']}_d{direction:02d}_f{sample:02d}"
            # ART-14: a sample may name its own clip (the draw now continues into aim/release).
            frames[key] = dict(key=key,clip=track['key'],sourceClip=timing.get('sourceClip',track['sourceClip']),
                direction=direction,sample=sample,seconds=timing['seconds'],
                arrowVisible=timing.get('arrow',False))
wanted = set(json.loads(args.mapping.read_text())['frames'].values())
assert wanted <= frames.keys(), sorted(wanted-frames.keys())
frames = [f for k,f in frames.items() if k in wanted]
if args.keys:
    frames = [f for f in frames if f['key'] in args.keys]
    assert {f['key'] for f in frames}==set(args.keys), 'Unknown requested frame'
if args.preview:
    frames = [f for f in frames if
        (f['clip']=='walk_01' and f['sample']==0) or
        (f['clip']=='death_native' and f['direction']==3 and f['sample'] in (0,12,23)) or
        (f['clip']=='aim_native' and f['direction'] in (1,3,5,7)) or
        ('melee' in f['clip'] and f['direction']==3 and f['sample'] in (0,3)) or
        ('rest' in f['clip'] and f['sample']==0)]
reuse={}
reusable_pose_keys=set()
assert not(args.reuse_geometry and args.reuse_shadows)
reference_manifest=args.reuse_geometry or args.reuse_shadows
if reference_manifest:
    prior=json.loads(reference_manifest.read_text())
    assert prior['settings']['cameraElevation']==30 and prior['settings']['pixelsPerWorld']==192/366
    reuse={f['key']:f for f in prior['frames']}
    for record in frames:
        if args.reuse_shadows and record['key'] not in reuse:continue
        saved=reuse[record['key']]
        assert all(saved.get(field)==record.get(field) for field in
                   ('clip','direction','arrowVisible')),record['key']
        # ART-14 may move a draw slot to another source clip; that is a re-timed pose too.
        if saved.get('seconds') == record.get('seconds') and saved.get('sourceClip') == record.get('sourceClip'):
            reusable_pose_keys.add(record['key'])
        else:
            # A retimed pose keeps its camera/canvas but requires new beauty,
            # mask and projected shadow; old per-index geometry is invalid.
            assert args.reuse_geometry, 'Cannot reuse shadows for a changed source pose'
        assert saved['pixels_per_unit']==82
        for field in ('image','mask','shadowGeometry'):
            assert (reference_manifest.parent/saved[field]).is_file()

bpy.ops.wm.open_mainfile(filepath=str(args.scene))
scene = bpy.context.scene
rig = bpy.data.objects['RangerRig']
body = bpy.data.objects['Ranger']
bow = bpy.data.objects['RangerBow']
arrow = bpy.data.objects.get('RangerArrow')
sword = bpy.data.objects.get('RangerSword')
# ART-01. Installed before any frame is set, so the handler shapes the bow on every
# frame_set this renderer performs. Without it the baked bow is the rigid, string-less
# donor mesh, which is what every atlas so far has carried.
bow_flex_report = None
# ART-01d. Applied before the bow, because the bow's string solver reads the arrow's TRANSFORM
# and its recorded nock, neither of which this touches - only the arrow's cross section.
arrow_report = None
if args.arrow_readable:
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import ranger_arrow
    arrow_report = ranger_arrow.install(shaft_factor=args.arrow_shaft_cross,
                                        fletch_factor=args.arrow_fletch_cross)
if args.bow_flex:
    # Blender runs this file by path, so the repo root is not on sys.path by default.
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import ranger_bow_flex
    bow_flex_report = ranger_bow_flex.install(
        scene, ROOT/'output/ranger-bow.json',
        limb_length=args.bow_limb_length, limb_cross=args.bow_limb_cross,
        brace_factor=args.bow_brace_factor, grip_cross=args.bow_grip_cross,
        draw_gain=args.bow_draw_gain, draw_axis_max_degrees=args.bow_draw_axis_max,
        max_draw=args.bow_max_draw, wood_gain=args.bow_wood_gain, depth_ratio=args.bow_depth_ratio)
# ART-02. Applied to the rest pose before any frame is set, so the rig carries the enlarged
# scabbard through every clip. Only component 10 moves; the module asserts the rest is untouched.
sheath_report = None
if args.sheath:
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import ranger_sheath
    sheath_report = ranger_sheath.install(
        str(args.donor_inspection), length_factor=args.sheath_length, cross_factor=args.sheath_cross)
# ART-07. Solved once, after the sheath enlargement and before any frame is set, then re-applied
# per non-melee frame in pelvis-local space so it rides the hip through every clip.
sword_sheath = None
if args.sword_sheathed:
    assert args.sheath, '--sword-sheathed needs --sheath: the donor scabbard is shorter than the blade'
    assert sword is not None, 'Sheathing requires the donor sword prop in the scene'
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import ranger_sword_sheath
    # One source of truth for how big the scabbard has to be to take the blade.
    assert args.sheath_length >= ranger_sword_sheath.SCABBARD_LENGTH_FACTOR - 1e-9, (
        f'--sheath-length {args.sheath_length} is below the '
        f'{ranger_sword_sheath.SCABBARD_LENGTH_FACTOR} the blade needs')
    assert args.sheath_cross >= ranger_sword_sheath.SCABBARD_CROSS_FACTOR - 1e-9, (
        f'--sheath-cross {args.sheath_cross} is below the '
        f'{ranger_sword_sheath.SCABBARD_CROSS_FACTOR} the blade needs')
    sword_sheath_matrix, sword_sheath = ranger_sword_sheath.measure(rig, body, sword, seat=args.sword_seat)
sword_settings = dict(profile=args.sword_profile)
if args.sword_profile != 'original':
    assert sword is not None, 'Readable sword requires the donor sword scene'
    # The declared donor mesh has a separate faceted blade. Its guard and grip
    # vertices are not shared with these faces; retain their transforms exactly.
    blade_faces = list(sword.data.polygons)[156:168]
    blade_vertices = {index for face in blade_faces for index in face.vertices}
    assert blade_vertices == set(range(90, 99)) | set(range(161, 172))
    assert all(not (set(face.vertices) & blade_vertices) for face in list(sword.data.polygons)[:156])
    original_vertices = [tuple(vertex.co) for vertex in sword.data.vertices]
    center_x, center_y = -1.02580, .01763
    for index in blade_vertices:
        vertex = sword.data.vertices[index]
        vertex.co.x = center_x + (vertex.co.x-center_x)*1.20
        vertex.co.y = center_y + (vertex.co.y-center_y)*1.45
    assert all(tuple(vertex.co) == original_vertices[index] for index, vertex in enumerate(sword.data.vertices)
               if index not in blade_vertices)
    assert all(vertex.co.z == original_vertices[index][2] for index, vertex in enumerate(sword.data.vertices))
    sword.data.update()
    metal = sword.data.materials[0].copy()
    metal.name = 'Ranger blade readability '+args.sword_profile
    metal_texture = ROOT/'output/sword-readability-audit/crusader_swordsman-ultrahigh.colour.dds'
    image = bpy.data.images.load(str(metal_texture), check_existing=True)
    image.colorspace_settings.name='sRGB'
    image.alpha_mode='CHANNEL_PACKED'
    for node in metal.node_tree.nodes:
        if node.type == 'TEX_IMAGE': node.image=image
    shader = next(node for node in metal.node_tree.nodes if node.type == 'BSDF_PRINCIPLED')
    metallic, roughness = {'readable-v1':(.35,.32), 'readable-v2':(.50,.40),
                          'readable-v3':(0,.40), 'readable-v4':(.20,.26)}[args.sword_profile]
    shader.inputs['Metallic'].default_value=metallic
    shader.inputs['Roughness'].default_value=roughness
    grade_gain = 1.0
    if args.sword_profile in ('readable-v3','readable-v4'):
        # Keep the donor's longitudinal bright/dark texture, neutralize its
        # warm cast and lift only this blade's linear reflectance. No emission.
        grade_gain = 1.35 if args.sword_profile == 'readable-v3' else 1.65
        nodes, links = metal.node_tree.nodes, metal.node_tree.links
        texture = next(node for node in nodes if node.type == 'TEX_IMAGE')
        luminance = nodes.new('ShaderNodeRGBToBW')
        links.new(texture.outputs['Color'], luminance.inputs['Color'])
        gain = nodes.new('ShaderNodeMath');gain.operation='MULTIPLY'
        gain.inputs[1].default_value=grade_gain
        links.new(luminance.outputs[0],gain.inputs[0])
        cap = nodes.new('ShaderNodeMath');cap.operation='MINIMUM';cap.inputs[1].default_value=.90
        links.new(gain.outputs[0],cap.inputs[0])
        cool = nodes.new('ShaderNodeMath');cool.operation='MULTIPLY';cool.inputs[1].default_value=1.035
        links.new(cap.outputs[0],cool.inputs[0])
        combine = nodes.new('ShaderNodeCombineColor');combine.mode='RGB'
        links.new(cap.outputs[0],combine.inputs['Red']);links.new(cap.outputs[0],combine.inputs['Green'])
        links.new(cool.outputs[0],combine.inputs['Blue'])
        links.new(combine.outputs['Color'],shader.inputs['Base Color'])
        if args.sword_profile == 'readable-v4':
            shader.inputs['Specular IOR Level'].default_value=.7
    material_index = len(sword.data.materials)
    sword.data.materials.append(metal)
    for face in blade_faces: face.material_index=material_index
    sword_settings.update(widthFactor=1.45, thicknessFactor=1.20, lengthFactor=1,
                          centerline=[center_x,center_y], metallic=metallic, roughness=roughness,
                          neutralReflectanceGain=grade_gain, emission=False,
                          bladeVertices=sorted(blade_vertices), bladeFaces=[face.index for face in blade_faces],
                          sourceTexture=str(metal_texture), sourceTextureHash=hashlib.sha256(metal_texture.read_bytes()).hexdigest(),
                          gripAndGuardExact=True)
# ART-13. After the sword profile, so the blade keeps its own readable-v3 material and only the
# guard/grip faces take the brightened copy; before materials are captured for the two passes.
gear_report = None
if args.gear_readable:
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import ranger_gear_readability
    gear_report = ranger_gear_readability.install(
        str(args.donor_inspection),
        blade_faces=[face.index for face in list(sword.data.polygons)[156:168]] if sword else ())
objects = [o for o in (body,bow,arrow,sword) if o]
materials = {o.name:list(o.data.materials) for o in objects}
material_indices = {o.name:[face.material_index for face in o.data.polygons] for o in objects}

def assign_materials(obj, slots):
    # Clearing slots resets Blender polygon indices, even when the same slots
    # are appended again. Preserve the blade-only material across both passes.
    obj.data.materials.clear()
    for material in slots: obj.data.materials.append(material)
    for face, index in zip(obj.data.polygons, material_indices[obj.name]):
        face.material_index=index
    assert [face.material_index for face in obj.data.polygons] == material_indices[obj.name]
# Diffuse alpha encodes team ownership, not transparency. Blender must keep
# its independent RGB intact, including alpha-zero white cloth/cross texels.
for material_list in materials.values():
    for material in material_list:
        for node in material.node_tree.nodes:
            if node.type=='TEX_IMAGE' and node.image:
                if args.colour_texture and 'ranger.colour' in node.image.name.lower():
                    replacement=bpy.data.images.get('Ranger cloth source variant')
                    if replacement is None:
                        replacement=bpy.data.images.load(str(args.colour_texture.resolve()),check_existing=True)
                        replacement.name='Ranger cloth source variant'
                        replacement.colorspace_settings.name='sRGB'
                    node.image=replacement
                node.image.alpha_mode='CHANNEL_PACKED'
if args.normal_texture:
    normal_image=bpy.data.images.load(str(args.normal_texture.resolve()),check_existing=True)
    normal_image.colorspace_settings.name='Non-Color'
    normal_image.alpha_mode='CHANNEL_PACKED'
    for material in set(materials[body.name]+materials[bow.name]):
        nodes,links=material.node_tree.nodes,material.node_tree.links
        tex=nodes.new('ShaderNodeTexImage');tex.image=normal_image
        normal=nodes.new('ShaderNodeNormalMap');normal.space='TANGENT'
        normal.inputs['Strength'].default_value=args.normal_strength
        links.new(tex.outputs['Color'],normal.inputs['Color'])
        shader=next(n for n in nodes if n.type=='BSDF_PRINCIPLED')
        links.new(normal.outputs['Normal'],shader.inputs['Normal'])
scene.render.threads_mode = 'FIXED'
scene.render.threads = args.render_threads
scene.cycles.samples = args.samples
scene.cycles.device = 'CPU'
scene.cycles.use_denoising = not args.no_denoise
scene.cycles.filter_width = args.pixel_filter
scene.render.resolution_percentage = 100
scene.render.film_transparent = True
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGBA'
scene.view_settings.view_transform = 'Standard'
scene.view_settings.look = 'None'
scene.view_settings.exposure = 0
scene.view_settings.gamma = 1
# Near-overhead key agrees with the short measured vanilla shadow.
target = Vector((0,0,120))
key = bpy.data.objects['PreviewKey']
key.location = (-95,-75,650)
key.rotation_euler = (target-key.location).to_track_quat('-Z','Y').to_euler()
key.data.energy = 3600000
key.data.size = 95
fill = bpy.data.objects['PreviewFill']
fill.data.energy = 210000
fill.data.size = 350
scene.world.node_tree.nodes.get('Background').inputs['Strength'].default_value = .14
if args.lighting in ('bright-v2', 'contrast-v3', 'overhead-v4', 'overhead-v5', 'balanced-v6'):
    # Keep directional highlights but illuminate the face and inward-facing
    # cloth planes. The accepted projected ground shadow is independent.
    key.location=(-170,-360,480)
    key.rotation_euler=(target-key.location).to_track_quat('-Z','Y').to_euler()
    key.data.energy=2500000
    key.data.size=240
    fill.location=(260,-80,300)
    fill.rotation_euler=(target-fill.location).to_track_quat('-Z','Y').to_euler()
    fill.data.energy=850000
    fill.data.size=400
    scene.world.node_tree.nodes.get('Background').inputs['Strength'].default_value=.32
    if args.lighting == 'contrast-v3':
        # Bounded review rig: retain the frontal key's exposure while allowing
        # cloth folds and blade facets to show more directional form shading.
        key.data.size=180
        fill.data.energy=600000
        scene.world.node_tree.nodes.get('Background').inputs['Strength'].default_value=.22
    elif args.lighting in ('balanced-v6', 'native-v7'):
        # User-selected midpoint between the installed frontal rig and65-degree
        # overhead preview, with restrained fill for deeper outfit folds.
        key.location=(-195,-280,615);key.data.energy=3250000;key.data.size=160
        fill.data.energy=700000
        scene.world.node_tree.nodes.get('Background').inputs['Strength'].default_value=.18
        key.rotation_euler=(target-key.location).to_track_quat('-Z','Y').to_euler()
    elif args.lighting in ('overhead-v4','overhead-v5'):
        # Higher source elevation tests the user's request for visibly stronger
        # form shadows. The separate approved ground projection stays fixed.
        if args.lighting == 'overhead-v4':
            key.location=(-220,-200,750);key.data.energy=4000000;key.data.size=140
            fill.data.energy=650000
            scene.world.node_tree.nodes.get('Background').inputs['Strength'].default_value=.20
        else:
            key.location=(-120,-140,830);key.data.energy=4400000;key.data.size=100
            fill.data.energy=600000
            scene.world.node_tree.nodes.get('Background').inputs['Strength'].default_value=.14
        key.rotation_euler=(target-key.location).to_track_quat('-Z','Y').to_euler()
if args.lighting == 'native-v7':
    if args.key_location: key.location = args.key_location
    if args.fill_location: fill.location = args.fill_location
    if args.key_energy: key.data.energy = args.key_energy
    if args.fill_energy is not None: fill.data.energy = args.fill_energy
    if args.ambient is not None:
        scene.world.node_tree.nodes.get('Background').inputs['Strength'].default_value = args.ambient
    key.rotation_euler = (target-key.location).to_track_quat('-Z','Y').to_euler()
    fill.rotation_euler = (target-fill.location).to_track_quat('-Z','Y').to_euler()
scene.camera.location = target+Vector((0,-600,600*math.tan(math.radians(30))))
scene.camera.rotation_euler = (target-scene.camera.location).to_track_quat('-Z','Y').to_euler()

def mask_material(source, tinted):
    mat = bpy.data.materials.new('Refined team red '+source.name)
    mat.use_nodes = True
    nodes,links = mat.node_tree.nodes,mat.node_tree.links
    nodes.clear()
    emission = nodes.new('ShaderNodeEmission')
    emission.inputs['Color'].default_value = (0,0,0,1)
    if tinted:
        tex = nodes.new('ShaderNodeTexImage')
        tex.image = next(n.image for n in source.node_tree.nodes if n.type=='TEX_IMAGE')
        subtract = nodes.new('ShaderNodeMath');subtract.operation='SUBTRACT'
        subtract.inputs[0].default_value=1
        links.new(tex.outputs['Alpha'],subtract.inputs[1])
        combine = nodes.new('ShaderNodeCombineColor');combine.mode='RGB'
        links.new(subtract.outputs[0],combine.inputs['Red'])
        links.new(combine.outputs['Color'],emission.inputs['Color'])
    output = nodes.new('ShaderNodeOutputMaterial')
    links.new(emission.outputs[0],output.inputs['Surface'])
    return mat
masks = {o.name:[mask_material(m,o in (body,bow)) for m in materials[o.name]] for o in objects}
settings = dict(version=6,materialBinding='preserved-per-polygon',samples=args.samples,denoise=not args.no_denoise,pixelFilter=args.pixel_filter,
    sword=sword_settings,
    # None means the rigid donor bow, which is what every atlas before ART-01 carries.
    bowFlex=bow_flex_report,
    # None means the original donor scabbard (ART-02).
    sheath=sheath_report,
    # None means the thin, dark donor arrow (ART-01d).
    arrow=arrow_report,
    # None means the sword vanishes outside melee, leaving an empty scabbard (ART-07).
    swordSheath=sword_sheath,
    # None means the donor quiver and the unbrightened hilt/scabbard (ART-13).
    **({'gear': gear_report} if gear_report else {}),
    colourTexture=str(args.colour_texture.resolve()) if args.colour_texture else 'original DDS',
    colourTextureHash=hashlib.sha256(args.colour_texture.read_bytes()).hexdigest() if args.colour_texture else None,
    normalTexture=str(args.normal_texture.resolve()) if args.normal_texture else None,
    normalTextureHash=hashlib.sha256(args.normal_texture.read_bytes()).hexdigest() if args.normal_texture else None,
    normalStrength=args.normal_strength if args.normal_texture else 0,
    textureAlphaMode='CHANNEL_PACKED',lighting=args.lighting,cameraElevation=30,pixelsPerWorld=192/366,pixelsPerUnit=82,
    keyLocation=list(key.location),keyEnergy=key.data.energy,keySize=key.data.size,
    fillLocation=list(fill.location),fillEnergy=fill.data.energy,fillSize=fill.data.size,
    ambient=scene.world.node_tree.nodes.get('Background').inputs['Strength'].default_value,shadowSlope=[.035,-.09],
    shadowAlpha=149,maskGreenIntercept=189.84,maskGreenSlope=2.23457*64/82,
    outlineRadius=1,outlineAlpha=.62,outlineRGB=[20,16,11])
stamp = hashlib.sha256((json.dumps(settings,sort_keys=True)+str(args.scene.resolve())+
    str(args.scene.stat().st_mtime_ns)+
    (hashlib.sha256(reference_manifest.read_bytes()).hexdigest() if reference_manifest else '')+
    ('shadow-only' if args.reuse_shadows else 'all-geometry')).encode()).hexdigest()
result = dict(version=1,provisional=True,settings=settings,renderFingerprint=stamp,
    sourceScene=str(args.scene),renderThreads=args.render_threads,frames=[])
alternate_times={f['sample']:f['seconds'] for f in frames
                 if f['clip']=='melee_smooth_alternate' and f['direction']==0}
if len(alternate_times)==24:
    hit_samples=[sample for sample,seconds in alternate_times.items() if abs(seconds-.5)<1e-6]
    assert len(hit_samples)==1 and hit_samples[0] in (8,16), 'Unknown alternate timing contract'
    result['animationTiming']=dict(alternateMeleeHitSample=hit_samples[0],alternateMeleeSamples=24,
                                  alternateMeleeHitSeconds=.5,alternateCycleUpdates=48,alternateRecoveryUpdates=32)
old = {}
pose_cache = {}
manifest_path = args.output/'frames.json'
if args.resume and manifest_path.exists():
    previous = json.loads(manifest_path.read_text())
    if previous.get('renderFingerprint')==stamp:
        old = {f['key']:f for f in previous['frames']}

for ordinal,record in enumerate(frames):
    stem = record['key']
    expected_canvas = (reuse[stem]['renderSize'] if stem in reuse else args.canvas_size or
                       (384 if record['clip']=='death_native' or 'melee' in record['clip'] else 256))
    if stem in old and old[stem].get('renderSize')==expected_canvas and all(old[stem].get(field)==record.get(field) for field in
        ('sourceClip','clip','seconds','direction','arrowVisible')) and all(
            (args.output/old[stem][field]).exists() for field in ('image','mask','shadowGeometry')):
        result['frames'].append(old[stem]);continue
    clip = record.get('sourceClip',record['clip'])
    name = clip if clip.startswith('soldier.') else 'soldier.ranger.'+clip
    if name not in bpy.data.actions:
        raise ValueError('Missing donor action '+name)
    melee = 'attack_front' in name
    pose_key = (name,record['direction'],record['seconds'],record.get('arrowVisible',False),melee,expected_canvas)
    if pose_key in pose_cache:
        item = dict(pose_cache[pose_key])
        item.update(record)
        # Keep the already rendered asset paths and camera metadata.
        for field in ('image','mask','shadowGeometry','renderSize','orthographicScale','ground_pivot','pixels_per_unit','swordVisible'):
            item[field] = pose_cache[pose_key][field]
        result['frames'].append(item)
        continue
    if melee and sword is None:
        raise ValueError('Melee requires the actual donor sword prop in the scene')
    rig.animation_data.action = bpy.data.actions[name]
    rig.rotation_euler.z = math.pi*record['direction']/4
    # Bow is retained in the off hand; sword occupies the arrow/right-hand prop.
    bow.hide_render = False
    if arrow:arrow.hide_render=not record.get('arrowVisible',False) or melee
    # ART-07: the sword is always present when sheathing is on - in the hand for melee, in the
    # scabbard otherwise. There is one sword mesh, so a melee frame's scabbard is empty by
    # construction, which is the other half of what the author asked for.
    if sword:sword.hide_render = not melee and not args.sword_sheathed
    frame = 1+30*record['seconds']
    scene.frame_set(int(frame),subframe=frame-int(frame))
    if sword and args.sword_sheathed:
        # After frame_set, so the hip is where this pose puts it.
        if melee: ranger_sword_sheath.draw(sword)
        else: ranger_sword_sheath.sheathe(rig, sword, sword_sheath_matrix, sword_sheath['bone'])
        bpy.context.view_layer.update()
    size = expected_canvas
    scene.render.resolution_x=scene.render.resolution_y=size
    scene.camera.data.ortho_scale=size*366/192
    origin = world_to_camera_view(scene,scene.camera,Vector((0,0,0)))
    pivot = [origin.x,origin.y]
    for o in objects:
        assign_materials(o, materials[o.name])
    scene.view_settings.view_transform='Standard'
    scene.render.filepath=str(args.output/(stem+'.png'))
    bpy.ops.render.render(write_still=True)
    # --bow-flex changes the bow's silhouette in every pose that carries it, and the reused
    # fields are exactly the two that depend on silhouette: the team mask (the bow is a
    # team-coloured object) and the projected ground shadow (built from its triangles). Reusing
    # them would pair fresh colour with the old rigid bow's mask and shadow - a silent mismatch,
    # the same hazard the sword profile is already excluded for. So bow-flex bakes render both.
    if args.reuse_geometry and stem in reusable_pose_keys and not args.bow_flex \
            and not args.arrow_readable \
            and not (melee and args.sword_profile != 'original'):
        saved=reuse[stem]
        assert all(abs(a-b)<1e-7 for a,b in zip(pivot,saved['ground_pivot'])),stem
        item=dict(record,image=stem+'.png',renderSize=size,orthographicScale=scene.camera.data.ortho_scale,
                  ground_pivot=pivot,pixels_per_unit=82,swordVisible=melee or bool(args.sword_sheathed))
        for field in ('mask','shadowGeometry'):
            item[field]=Path(os.path.relpath((args.reuse_geometry.parent/saved[field]).resolve(),args.output.resolve())).as_posix()
        item['geometryReference']=str(args.reuse_geometry.resolve())
        result['frames'].append(item)
        pose_cache[pose_key]=item
        if ordinal%8==0:manifest_path.write_text(json.dumps(result,indent=2))
        print('REFINED_FRAME',ordinal+1,len(frames),stem,flush=True)
        continue
    # Collapse the real posed silhouette onto the ground. Rasterizing the union
    # later gives one opacity irrespective of overlapping limbs/triangles.
    triangles=[]
    graph=bpy.context.evaluated_depsgraph_get()
    for o in (() if args.reuse_shadows and stem in reuse else objects):
        if o.hide_render:continue
        evaluated=o.evaluated_get(graph)
        mesh=evaluated.to_mesh()
        mesh.calc_loop_triangles()
        points=[]
        for v in mesh.vertices:
            world=evaluated.matrix_world@v.co
            z=max(0,world.z)
            ground=Vector((world.x+z*settings['shadowSlope'][0],world.y+z*settings['shadowSlope'][1],0))
            point=world_to_camera_view(scene,scene.camera,ground)
            points.append([round(point.x*size,4),round((1-point.y)*size,4)])
        triangles.extend([[points[i] for i in tri.vertices] for tri in mesh.loop_triangles])
        evaluated.to_mesh_clear()
    shadow_name=stem+'.shadow.json'
    if args.reuse_shadows and stem in reuse:
        saved=reuse[stem]
        assert all(abs(a-b)<1e-7 for a,b in zip(pivot,saved['ground_pivot'])),stem
        shadow_name=Path(os.path.relpath((reference_manifest.parent/saved['shadowGeometry']).resolve(),args.output.resolve())).as_posix()
    else:
        (args.output/shadow_name).write_text(json.dumps(triangles,separators=(',',':')))
    for o in objects:
        assign_materials(o, masks[o.name])
    scene.view_settings.view_transform='Raw'
    scene.render.filepath=str(args.output/(stem+'_m.png'))
    bpy.ops.render.render(write_still=True)
    item=dict(record,image=stem+'.png',mask=stem+'_m.png',shadowGeometry=shadow_name,
        renderSize=size,orthographicScale=scene.camera.data.ortho_scale,
        ground_pivot=pivot,pixels_per_unit=82,swordVisible=melee or bool(args.sword_sheathed))
    result['frames'].append(item)
    pose_cache[pose_key] = item
    if ordinal%8==0:
        manifest_path.write_text(json.dumps(result,indent=2))
    print('REFINED_FRAME',ordinal+1,len(frames),stem,flush=True)
manifest_path.write_text(json.dumps(result,indent=2))
print('RANGER_REFINED_RENDERED',len(result['frames']),flush=True)
