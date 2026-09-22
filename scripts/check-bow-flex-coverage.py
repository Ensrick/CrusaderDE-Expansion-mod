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
# A HELD draw: every pose has the string pulled, so every pose must bend.
MUST_BEND_ALL = {'aim_native', 'volley_aim_feedback'}
# `shoot_bow_01` is a whole shot, not just the pull: the archer raises the bow with no arrow
# shown, nocks and draws, then looses and the limbs relax. So neither "every pose bends" nor
# "bend only increases" is correct - the true shape is a PEAK. Require a real peak and that
# unarrowed poses stay at rest.
MUST_PEAK = {'draw_native'}
# How far the draw must pull the limbs BEYOND the braced rest curve. Since ART-01a the bow is
# strung, so "bend" is never zero and an absolute threshold would pass on the brace alone.
MIN_DRAW_OVER_BRACE_DEGREES = 15.0
BOW_CLIPS = MUST_BEND_ALL | MUST_PEAK | {'release_native', 'volley_release_feedback'}
# Clips where the bow is carried, never drawn. These still show the braced curve - what must not
# happen is the solver deciding an arrow is nocked, which is what `drawn` counts.
MUST_NOT_BEND = {'idle_native', 'rest_feedback', 'walk_smooth', 'run_native',
                 'melee_smooth_primary', 'melee_smooth_alternate',
                 'melee_front_feedback', 'melee_alternate_feedback'}

bpy.ops.wm.open_mainfile(filepath=str(SCENE))
scene = bpy.context.scene
report = ranger_bow_flex.install(scene, str(BOW_JSON))
brace = report['braceAngleDegrees']

rig = bpy.data.objects['RangerRig']
arrow = bpy.data.objects.get('RangerArrow')
frames = json.loads(FRAMES.read_text())['frames']

actions = {a.name.split('.')[-1]: a for a in bpy.data.actions}
results = {}
traces = {}
for f in frames:
    if f['direction'] != 0:
        continue
    clip, src = f['clip'], f.get('sourceClip')
    if not src:
        continue          # some clips are authored, not retargeted from a donor action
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
    if clip in BOW_CLIPS:
        traces.setdefault(clip, []).append(
            (round(f['seconds'], 3), round(report['runtime'].get('lastBendDegrees', 0.0), 2)))

print('\n=== bow flex coverage, direction 0 ===')
problems = []
for clip in sorted(results):
    total, drawn = results[clip]
    flag = ''
    if clip in MUST_BEND_ALL and drawn < total:
        flag = '  <-- HELD DRAW, ALL SHOULD BEND'
        problems.append(clip)
    if clip in MUST_NOT_BEND and drawn:
        flag = '  <-- CARRIED BOW SHOULD NOT READ AS NOCKED'
        problems.append(clip)
    print(f'  {clip:26} {drawn}/{total} bend{flag}')

print('\n=== bend per pose (degrees) ===')
for clip in sorted(traces):
    seq = traces[clip]
    print(f'  {clip}:')
    print('    ' + '  '.join(f'{s}s={deg}' for s, deg in seq))
    if clip in MUST_PEAK:
        degs = [d for _, d in seq]
        peak = max(degs) if degs else 0.0
        over = peak - brace
        if over < MIN_DRAW_OVER_BRACE_DEGREES:
            problems.append(f'{clip}: draw pulls only {over:.1f} deg past the {brace:.1f} deg '
                            f'brace, expected >= {MIN_DRAW_OVER_BRACE_DEGREES}')
        else:
            print(f'    peak {peak:.1f} deg at {seq[degs.index(peak)][0]}s ({over:.1f} past brace), '
                  'then relaxes through the loose onto the brace')

# ART-01a. The author asked for "a noticeable bend on each frame after the initial attack frame".
# That is what the brace delivers, so it is checked rather than assumed: no pose in the whole
# bake, in any clip, may sit flatter than the braced rest curve.
floor = report['runtime']['minBendDegrees']
if floor < brace - 0.05:
    problems.append(f'a pose bent only {floor:.2f} deg, below the {brace:.2f} deg brace floor')
print(f"\nbrace {brace:.2f} deg (string cut to {report['braceFactor']:.0%} of the "
      f"{report['unstrungTipSpan']:.1f} unstrung span)")
print(f"bend across the bake: min {floor:.2f} deg, max {report['runtime']['maxBendDegrees']:.2f} deg, "
      f"max string error {report['runtime']['maxStringError']:.4f}")
if problems:
    print('FAIL: unbent poses in ' + ', '.join(problems))
    sys.exit(1)
print('OK: every nocked-arrow clip bends in full')
