# Hobilar batch render candidate: timing and assembly gate

The donor action inventory now has a complete **offline frame plan** and bounded headless
assembly render. It is not an atlas and is not installed in the game. Read
`HOBILAR_CLAUDE_HANDOFF.md`, `HOBILAR_MOTION_PROOF.md`, and `WORLD_GRAPHICS_PIPELINE.md`
for the remaining color/mask/shadow and runtime work.

## Reproduce the plan and a small visual sample

From the repository root in PowerShell, with Stronghold 2, Blender 5.2 and the pinned local
GR2 importer already present:

```powershell
py -3.13 scripts\plan-hobilar-batch.py `
  --proof output\sh2-hobilar\motion-proof-20260922-222322\motion-proof.json `
  --out output\sh2-hobilar\batch-plan-yourname.json
.\scripts\run-hobilar-batch-sample.ps1 `
  -Plan output\sh2-hobilar\batch-plan-yourname.json `
  -NoFlagRotation
```

Choose fresh output names; both commands refuse to overwrite prior results. The sample wrapper
launches Blender **hidden**, `--background --factory-startup --threads 2`, at BelowNormal
priority. It never starts the game. The generated plan and sample images belong under ignored
`output/sh2-hobilar/`; source donor files and intermediate renders do not enter git.

For an attack/death continuity strip from the broadside d02 camera:

```powershell
.\scripts\run-hobilar-batch-sample.ps1 `
  -Plan output\sh2-hobilar\batch-plan-yourname.json `
  -Only 'lc_canter_attack,lc_stationary_attack,lc_death' `
  -Direction 2 -PhaseReview -NoFlagRotation
```

The first command records **13 actions × 8 facings = 1,960 planned candidate frames** at
16 frames/second. Each entry names its donor rider, horse and pennant source frame, source
time, facing, output filename, 30° orthographic camera, 512 px canvas, fixed world anchor
`(0,0,0)`, and projected bottom-origin pivot near `(0.5,0.287)`. It keeps the Ranger's
192/366 render-pixel density as a starting point; Hobilar PPU 82, anchor placement and final
direction index need a native DE Knight comparison. The plan records the missing hit times
as unmeasured. It marks the full atlas gates false deliberately.

For idle, the pennant source lasts 1.3000 seconds while the rider lasts 0.6333 seconds.
The candidate repeats the rider twice, stretched about 2.6% to fit one pennant cycle; the
horse idle is also stretched provisionally. All other rider/pennant donor pairs have matching
durations. Stationary attacks hold a horse idle pose because no dedicated horse attack clip
was found. Non-loop actions include their exact final pose; loop samples omit the duplicate
endpoint. Those timing choices are exposed in `batch-plan-*.json`, so they can be changed
without changing the donor files.

## What the bounded render checks

`scripts/render-hobilar-batch-sample.py` imports the real rider, horse, action-specific
pennant, lance and shield GR2s. It uses `hobilar_flag_mount.FlagRegistration` on every
sampled frame, mounts the lance with its spearhead toward the horse front, and mounts the
shield on the left forearm. It checks the pennant root against the spear anchor, shield
position in rider-local X, geometry clipping and projected ground pivot. The sample uses
Workbench object colors for fast geometry review; its camera orbits the donor because the
pennant registration stays in donor world space. Production beauty sprites must rotate the
assembled unit against the fixed light rig, or otherwise prove equivalent lighting.

Evidence from 2026-09-22:

- `output/sh2-hobilar/batch-plan-20260922-v3.json`: 1,960 planned frames.
- `output/sh2-hobilar/batch-sample-20260922-224141/`: 14 diagnostic frames, including
  eight idle facings, walk, canter attack, stationary attack and death. All have the same
  projected pivot, no clipping and the shield on the rider's left. **Forced pennant rotation
  bunched cloth above the helmet in attacks**, despite near-zero root error.
- `output/sh2-hobilar/batch-sample-20260922-224537/`: 15 broadside d02 frames for canter
  attack, stationary attack and death, using translation-only registration. The cloth
  follows the spear and the attack spikes disappear. It becomes edge-on or partly hidden
  during some swing phases. Maximum measured root error is 0.00002 donor units; no sampled
  frame clips the canvas. The shield remains on the left, although it approaches the rider's
  center during the fall. This is a plausible first motion candidate, not final QA.

## Next production work

### Bounded neutral color, mask and projected-shadow proof

Three action frames now have a neutral beauty pass, a Raw mask pass, posed
projected-shadow geometry and a cropped DE-style finish. Reproduce with fresh output paths:

```powershell
.\scripts\run-hobilar-color-mask-proof.ps1 `
  -Plan output\sh2-hobilar\batch-plan-20260922-v3.json -Direction 7
py -3.13 scripts\finish-hobilar-proof.py `
  --input output\sh2-hobilar\color-mask-proof-20260922-225743 `
  --output output\sh2-hobilar\finished-proof-yourname
py -3.13 scripts\validate-hobilar-finished-proof.py `
  output\sh2-hobilar\finished-proof-yourname
py -3.13 scripts\compose-hobilar-finished-proof.py `
  output\sh2-hobilar\finished-proof-yourname
```

The `--input` example names the verified 2026-09-22 raw proof. For a new run, use the fresh
directory printed by the wrapper. The wrapper always runs hidden Blender with two threads at
BelowNormal priority. Blender dithering is disabled so the raw team mask has **G=B=0 exactly**;
the later finisher constructs measured native G. The raw proof validator requires identical
color/mask alpha and all 18 pennant fabric faces selected. The finisher builds one union of
evaluated rider/horse/shield triangles projected with shadow slope
`(+0.035,-0.09)`, rasterizes at 3×, sets alpha at most 149/255, and places it under the
ungraded color render. It weights mask R by body alpha over final alpha, writes measured
cutaway G `189.84 + (2.23457×64/82)×(row-groundPivotRow)`, forces B=0, crops on final
alpha and translates the pivot into the crop. The independent validator checks those rules.

Verified evidence is `output/sh2-hobilar/finished-proof-compact-20260922-225743/` with
`validation.json` PASS and `review-sheet.png`. Three finished frames are canter attack mid,
stationary attack mid and final death at d07. Every color/mask alpha matches; shadow-only
pixels have zero team tint; blue is zero; green follows the measured row fit; and the fixed
ground pivot remains inside all three crops. The native DE Knight reference at
`output/sh2-hobilar/candidates/native-knight-0-7-gray-local.png` shows a compact shadow
under the horse and no long weapon silhouette. The initial Hobilar proof projected the
full lance/pennant and made a distracting long shadow. The **revised proof excludes lance
and pennant** while retaining rider, horse and nearby shield. **Rider + horse + shield is
the selected Hobilar shadow candidate; the full-weapon shadow is rejected.** This is a
native-reference art choice; the finished look remains a candidate until user visual QA.

## Remaining production work

The full 1,960-frame render is **not enabled** by the sample script. Build a production
renderer that retains this timing and anchor plan, uses the approved neutral diffuse and
front-only cross mask, selects all 18 pennant fabric faces for team mask R, keeps horse,
spear shaft and shield mask R=0, and emits matching beauty/mask/shadow images at every
required action/facing frame. Match DE mask G/cutaway and alpha as described in
`WORLD_GRAPHICS_PIPELINE.md`. Compare the mounted sprite at equal in-game scale with a native
Knight, settle PPU and ground anchor, verify no mid-animation canvas clipping, and map the
native mounted carrier's required action slots before atlas packing. The author handles
visible game QA; `scripts/test-headless.ps1` is the only permitted game launch route.
