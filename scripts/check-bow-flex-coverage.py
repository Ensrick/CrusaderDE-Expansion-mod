"""Blender check: which bow poses actually bend, without doing a full bake.

The first bow bake rendered most of the draw and the whole volley set with an unbent bow,
because the flex was gated on a clip name and a timestamp copied from the preview. That only
surfaced by eye. This steps the real production poses through the real handler and reports
drawn-vs-total per clip, so the same class of miss is caught in about a minute.

  blender --background --threads 2 --python scripts/check-bow-flex-coverage.py
"""
import json, pathlib, sys
import bpy

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import ranger_bow_flex

SCENE = ROOT / 'output/ranger-sword-actions.blend'
FRAMES = ROOT / 'output/ranger-balanced-frames/frames.json'
BOW_JSON = ROOT / 'output/ranger-bow.json'
# Clips whose poses hold a nocked arrow; every one of these must bend.
MUST_BEND = {'draw_native', 'aim_native', 'volley_aim_feedback'}

bpy.ops.wm.open_mainfile(filepath=str(SCENE))
scene = bpy.context.scene
report = ranger_bow_flex.install(scene, str(BOW_JSON))

rig = bpy.data.objects['RangerRig']
arrow = bpy.data.objects.get('RangerArrow')
frames = json.loads(FRAMES.read_text())['frames']

actions = {a.name.split('.')[-1]: a for a in bpy.data.actions}
results = {}
for f in frames:
    if f['direction'] != 0:
        continue
    clip, src = f['clip'], f['sourceClip']
    action = actions.get(src)
    if action is None:
        continue
    rig.animation_data.action = action
    if arrow is not None:
        arrow.hide_render = not f.get('arrowVisible', True)
    before = report['runtime']['attachedPoses']
    total_before = report['runtime']['poses']
    frame = f['seconds'] * 30 + 1
    scene.frame_set(int(frame), subframe=frame - int(frame))
    drew = report['runtime']['attachedPoses'] - before
    counted = report['runtime']['poses'] - total_before
    r = results.setdefault(clip, [0, 0])
    r[0] += counted
    r[1] += drew

print('\n=== bow flex coverage, direction 0 ===')
problems = []
for clip in sorted(results):
    total, drawn = results[clip]
    flag = ''
    if clip in MUST_BEND and drawn < total:
        flag = '  <-- SHOULD ALL BEND'
        problems.append(clip)
    print(f'  {clip:26} {drawn}/{total} bend{flag}')
print(f"\nmax bend {report['runtime']['maxBendDegrees']:.2f} deg, "
      f"max string error {report['runtime']['maxStringError']:.4f}")
if problems:
    print('FAIL: unbent poses in ' + ', '.join(problems))
    sys.exit(1)
print('OK: every nocked-arrow clip bends in full')
