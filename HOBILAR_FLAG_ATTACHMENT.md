# Hobilar pennant and spear attachment: measured prototype

This is an **offline sprite-rendering aid**, not a functioning in-game Hobilar. It uses the installed Stronghold 2 GR2 files and requires visual review of the full action set. All outputs mentioned here are ignored local files under `output/sh2-hobilar/`.

## What is in the donor

`models/lc_idle_1_flag.GR2` imports one `LC_lance02` mesh with 22 vertices and 18 triangles. **All 18 triangles use material slot 1, `LIGHT CAVALRY SUB`; none use slot 0.** It is a double-sided, skinned cloth sheet, with no metal or wooden shaft. The misleading mesh name does not mean it contains the spear. `models/light_cavalry_lance.GR2` is the separate spear. The flag's material has a blue diffuse value but no image texture in the importer. `scripts/probe-hobilar-all-flags.py` verified the same 22-vertex/18-face, slot-1-only layout in **all 13 action-specific flag files**; see `output/sh2-hobilar/gr2-smoke/all-flag-topologies.json`. For a DE sprite bake, use a neutral shaded cloth beauty material and select the visible flag pixels in the red channel of the separate team-color mask. Keep the lance, shield, horse, ordinary white tabard and back torso out of that mask.

The flag mesh has an Armature modifier referencing `Dummy01`, but it is **not parented to its armature** in this importer. A transform on the armature alone leaves the rendered cloth where it was. The initial pale spike preview is superseded by `output/sh2-hobilar/candidates/hobilar-flag-side-proof-45-flipped-registered-neutral.png`, which moves both imported flag objects together. The spearhead points toward the horse's front in that proof.

## Renderer API

After importing the rider with its action, the separate lance, and the matching `lc_*_flag.GR2`, at the action's first frame:

```python
from hobilar_flag_mount import FlagRegistration, mount_lance_forward

mount_lance_forward(rider_rig, lance_objects)  # spear tip +Z -> horse forward
registration = FlagRegistration(flag_objects, lance_objects)

for frame in frames_to_render:
    scene.frame_set(frame)
    metrics = registration.align_current_frame()
    # Now render beauty, team-selection mask and shadow at this same pose.
```

Use a camera orbit around the fixed donor scene for eight facings. If rotating objects with a turntable, construct a new registration after applying each facing rotation; do not add parents to the flag objects after construction. `align_current_frame()` resets the imported rig and mesh to their original matrices before each pose, then places the cloth's root-edge midpoint onto a measured point on the moving spear. It preserves the donor's action-specific orientation and skin deformation by default. The optional `rotate_trailing=True` forces the cloth's length along the pole, but first attack proofs showed an unnatural vertical spike, so do **not** enable it in the initial sprite bake. The function returns contact error, trailing-axis alignment, and the rotation applied.

The lance's `+Z` tip has to point **opposite** the rider's `Bip01 Prop1` head-to-tail vector: the donor horse faces `-Y` in the tested scene. A previous direct `+Prop1` mount placed the spearhead behind the horse. The cloth anchor is `(-2.7856, -1.4728, -34.3194)` in the lance's local space, measured at idle frame 12 from the actual shaft triangle cross-section. See `output/sh2-hobilar/gr2-smoke/flag-attach-frame12.json` and `scripts/probe-hobilar-flag-attach.py`.

## Current evidence and remaining visual gate

- `scripts/probe-hobilar-flag.py` and `output/sh2-hobilar/gr2-smoke/lc_idle_1_flag-geometry.json` record the face/UV/weight layout of the idle flag. `scripts/probe-hobilar-all-flags.py` checked all 13 files: each has 22 vertices, 18 faces and material counts `{0: 0, 1: 18}`.
- The corrected 45° side proof uses the real rider, horse, spear, and cloth at 30° elevation. It checks the spear direction and an idle attachment only.
- `scripts/probe-hobilar-registered-motion.py` sampled idle, walk, stationary attack, and death at five phases each, deliberately out of order. The **translation-only** report at `output/sh2-hobilar/gr2-smoke/flag-registered-motion-translation-only.json` records cloth-root contact error of at most **0.00002 donor units** across those 20 samples. Its first report (`flag-registered-motion.json`) used the optional forced trailing orientation and recorded at most 0.00006 donor units. Contact is geometric registration by construction; it does not prove the cloth looks natural in motion.
- Forced trailing rotation needed up to **172°** in stationary attack and **103°** in death. A 14-frame Workbench sheet at `output/sh2-hobilar/batch-sample-20260922-224141/sample-sheet.png` showed a tall, unnatural attack spike. A translation-only comparison at `output/sh2-hobilar/batch-sample-20260922-224356/` removed the spike in both sampled attack frames, though the cloth is mostly edge-on at that facing. This is why translation-only became the default. Inspect more phases/facings before export.
- The translated assembly was reviewed at **all eight idle facings** (`d00` through `d07`, frame 10) and at `d01` walk, canter attack, stationary attack, and death start/middle/end in the 14-frame sheet. A second, translation-only sheet at `output/sh2-hobilar/batch-sample-20260922-224537/sample-sheet.png` shows **five phases each** of canter attack, stationary attack, and death from `d02`. The cloth streams behind the rider in the early attack poses and becomes edge-on during the swing; death ends with the flag beside the fallen horse. The first in-game candidate still needs the full 13-action/eight-facing visual review and DE atlas/mask validation.

`HOBILAR_CLAUDE_HANDOFF.md` remains the complete unit checklist: 13 flag actions, eight facings, team masks, shadow, atlas, and an isolated dev build with user QA. No visible game or desktop application was launched for this research: all Blender runs used `--background --factory-startup --threads 2`, a hidden process window and BelowNormal priority.
