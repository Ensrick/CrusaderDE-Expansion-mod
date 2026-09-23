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

## First-pass semantic smoke: two real frames validated

`scripts/run-hobilar-production.ps1` freezes the 13-action donor plan, 48 art/donor
source hashes and pipeline code. Without `-Execute`, it prints the intended settings
and creates no output. The donor plan contains **1,960 semantic frames**, but the
driver currently allows only the bounded **two-facing idle smoke**:

```powershell
.\scripts\run-hobilar-production.ps1 `
  -Plan output\sh2-hobilar\batch-plan-20260922-v3.json `
  -Candidate output\sh2-hobilar\candidates\hobilar-first-pass-smoke-NEW `
  -Smoke -Execute
```

The selected first-pass settings are **30° elevation, PPU82, 64 Cycles samples,
Medium High Contrast, native-size pennant 1.0, translation-only flag registration,
and compact rider+horse+shield shadow**. `runtime-research/hobilar-semantic-first-pass-evidence.json`
records these settings and hashes the 13-action motion proof, attachment sample,
mask/shadow validations, native cavalry scale comparison, and light/pennant A/Bs.
`scripts/prepare-hobilar-production.py` checks every referenced file hash before it
creates a job. It does not claim that the native Knight slot map or game QA is done;
those are gates for the later atlas and install, not for a donor-sprite smoke.

`-Resume` accepts only the same plan, art/code hashes, sample count, pennant scale,
PPU and evidence hash. Raw and finished frames have individual SHA-checked JSON
checkpoints, so an interrupted smoke resumes at its first incomplete frame. The
driver accepts output only under `output/sh2-hobilar/candidates/<name>/` and never
writes Downloads, packs an atlas, installs a mod, or starts the game. It refuses a
full 1,960-frame run while the exact **2,080-slot native Knight target plan** is being
prepared; the semantic count is not atlas slot coverage.

The driver checks for an existing SHCDE process before starting and during rendering. It
checks every five seconds while a worker runs and stops **only its own** hidden Blender
or Python worker if the user starts the game. Blender uses `--background
--factory-startup --threads 2 --python-exit-code 1`, `-WindowStyle Hidden`, and BelowNormal priority. The
renderer checks the game process again before Blender setup. Partial `.part` files are
not checkpoints; an interrupted frame rerenders on resume.

The verified first-pass smoke is at
`output/sh2-hobilar/candidates/hobilar-first-pass-smoke-20260922-v2/`.
It rendered `lc_idle_1_d00_f010` and `lc_idle_1_d02_f010` from the real donor GR2s,
each with 64-sample neutral color, a Raw front-cross+pennant mask, and the posed
compact shadow. `smoke-validation.json` reports **PASS: 2 checked, 1,958 deliberately
missing**. Both finished color/mask pairs have identical alpha, B=0, measured cutaway
G, untinted shadow, selected team fabric, and preserved ground pivots. The first failed
smoke candidate (`.../hobilar-first-pass-smoke-20260922/`) exposed an unevaluated
camera-matrix cache; no raw PNG was written there. The renderer now updates Blender's
view layer before caching camera/light matrices and verifies the pivot per frame.

The smoke candidate layout is deliberately semantic rather than a native DE atlas:

```text
output/sh2-hobilar/candidates/<name>/
  job.json                    # exact plan/art/code hashes and render settings
  raw/color/<key>.png          # neutral donor beauty, 512 px canvas
  raw/mask/<key>_m.png         # Raw red team selection; G=B=0
  raw/shadow/<key>.json        # compact posed rider+horse+shield triangles
  raw/meta/<key>.json          # source frames, projected pivot, output hashes
  finished/color/<key>.png     # cropped beauty with native-style shadow
  finished/mask/<key>_m.png    # identical alpha, native G cutaway, B=0
  finished/meta/<key>.json     # exact crop, translated pivot, checks, hashes
  smoke-validation.json        # independent partial audit, 2 real frames
```

The per-frame finisher validates raw/finished color-mask alpha, raw G/B zero, exact
native-style cutaway G and B=0, team selection, shadow-only pixels with R=0, compact
shadow groups, non-clipped canvas, and a pivot inside the preserved crop. Opaque donor
pixels are not regraded. The shadow excludes lance and pennant in accordance with the
native Knight reference described above. The smoke has two validated semantic frame
metadata files; it is **not** a declaration that native Knight slots are filled.

### Facings and lighting equivalence gate

The bounded Workbench proof moved only the camera, which was sufficient for attachment
diagnosis but changed the light relation. The production renderer keeps the donor rider,
horse, shield, spear and registered pennant in donor world space. For facing `d`, it
rotates the camera **and both key/fill lights** about world Z by `d × 45°`, and rotates the
projected ground-shadow vector by the same amount. This is a rigid change of world
coordinates, equivalent to rotating the assembled unit by `-d × 45°` with camera,
lights and shadow vector held fixed. The shared ground anchor `(0,0,0)` and 30° camera
elevation are unchanged. The runtime direction index is still provisional.

Before a target-specific atlas batch, compare **two** bounded color/mask frames,
one at d00 and one broadside d02, by both methods at the same pose. For the fixed-camera
reference, register the pennant first, then rotate all rider/horse/lance/shield/flag
objects together around `(0,0,0)` without changing their relative transforms; use the
same material and light settings. Composite both images on the same gray background and
compare coat highlights, horse-side shading, spear glint, ground shadow and projected
pivot. The images should agree within anti-aliasing/noise variation; a different bright
side, shifted pivot or detached flag needs a camera/light correction. The real smoke
checks two facings under the co-orbit recipe; it does not itself establish byte-level
equivalence to the fixed-camera construction.

### Native Knight atlas mapping is separate

The runtime audit found **2,080 authored Knight names** (1,568 normal plus 512 `x`),
while the current donor plan has 1,960 semantic samples. These counts are not intended
to match. The native target needs its own phase times, including 18-phase attacks,
24-phase deaths and 512 `x` movement midpoints; duplicating or dropping 16 fps donor
samples would make animation choppy. Native Knight sword/banner-lance family choice
depends on unit-array index
parity, so Hobilar may ask for either family, including offsets `384–719` and
`1104–1439`. Both families need appropriate Hobilar spear/pennant art rather than
labeling one as a sword family. State 3 can request cross-block ranges `481–576` and
`1201–1296`; a mapper must reproduce those exact lookups and timings. Do not infer or
invent absent target slots from the 1,960 semantic samples. Resolve native Knight scale,
direction mapping, pivot, action/impact times and complete slot coverage before packing
or installing any atlas. The author handles visible game QA; `scripts/test-headless.ps1`
is the only permitted game launch route.
