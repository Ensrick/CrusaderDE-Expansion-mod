# Hobilar native Knight target render

The SH2 Hobilar donor can now be evaluated at the **exact frame times requested
by SHCDE's Knight sprite atlas**. This is a headless offline art pipeline. It
does not launch the game, pack or install an atlas, or change runtime unit
behavior. See `HOBILAR_KNIGHT_TARGET_PLAN.md` for the plan format and
`HOBILAR_KNIGHT_ATLAS_PACKING.md` for the later strict packer.

## Why the target plan differs from the early donor batch

The early semantic plan samples 1,960 frames at 16 fps for motion review. The
native Knight atlas has **2,080 named slots**: 1,568 ordinary and 512 `x`
midpoint slots. It includes 18-phase stationary attacks and 24-phase deaths.
For direct native replacement, render each distinct `(donor clip, rational
phase, facing)` at its exact source-rig time. The corrected target plan has
**944 unique `renderKey` poses**; 1,136 other native names alias those exact
same poses. A semantic 16-fps PNG is never substituted for a target phase.

The corrected plan is
`output/sh2-hobilar/knight-target-plan-20260922-camera-orbit-corrected.json`
(SHA-256 `540F8618E6C9EFB053AE0F157AC3B5E2EE557132CCF368D31A2BDB3350D2C074`).
Older `knight-target-plan-20260922.json` variants used reversed headings.
Production co-orbits the camera, key and fill lights around the fixed donor;
the native-facing-to-donor map is `[5,6,7,0,1,2,3,4]`. The eight-heading
equal-world-scale comparison is
`output/sh2-hobilar/knight-direction-proof-20260922-corrected/native-direction-comparison-ppu64.png`.

## First-pass art and animation rules

- Fixed 30° orthographic elevation, PPU82, 512-pixel canvas, 64 Cycles
  samples, `Medium High Contrast`, native-size pennant 1.0.
- Import the real rider, horse, action-specific flag, lance and shield GR2s.
  Evaluate all three animated rigs at the exact rational target phase. Idle
  repeats rider twice; stationary attack holds a horse idle pose.
- The lance spearhead points toward the horse front. The flag's **rig and
  mesh** both move; translation-only `FlagRegistration.align_current_frame`
  attaches its root to the lance per pose. Rotating the cloth to trail the
  lance produced bad attack spikes and was rejected.
- The rider's neutral diffuse has a front-only cross UV team selection. The
  pennant's 18 fabric faces contribute to team mask R. The shield uses the
  audited neutral face diffuse and a UV mask selecting painted face only;
  rim and boss remain metal. Mask B is zero, G uses measured native cutaway.
- The finished frame keeps color and mask alpha identical, builds a compact
  rider+horse+shield shadow (no long lance or flag shadow), and crops while
  preserving the ground pivot. The finisher validates each pair and its hash.

The frozen first-pass art review is
`runtime-research/hobilar-knight-target-art-qa-20260922.json`. It records
hashes for the shield red/blue proof, corrected two-slot target smoke, the
eight-facing comparison, and an exact-phase death/attack strip. The corrected
smoke validation is
`output/sh2-hobilar/candidates/hobilar-knight-target-corrected-shield-smoke-20260922/target-smoke-validation.json`
(2 direct renders, 4 native aliases, PASS). The action strip is
`output/sh2-hobilar/knight-action-strip-20260922-corrected/death-attack-exact-phase-strip-ppu64.png`
(two death facings, phases 0/8/16/22/23; flank stationary attack phases
0/4/8/12/17). Its final corpse is stable across phases 22/23. These are
bounded first-pass reviews, not user in-game approval.

## Reproduce a safe smoke or resume the full offline job

Use **PowerShell 7 `pwsh`** from the repository root. Windows PowerShell 5
returned a null worker exit code on this host even after Blender exited,
interrupting the driver before finishing. The script now rejects PS5 early.
Every Blender launch is `--background --factory-startup --threads 2`, hidden,
BelowNormal, and the driver stops its worker if SHCDE starts. Use a fresh
named directory under `output/sh2-hobilar/candidates/` for a new job.

```powershell
pwsh -NoProfile -File scripts\run-hobilar-knight-target.ps1 `
  -Candidate output\sh2-hobilar\candidates\hobilar-target-smoke-NEW `
  -Plan output\sh2-hobilar\knight-target-plan-20260922-camera-orbit-corrected.json `
  -Smoke -Execute
```

The validated first-pass full job is frozen at
`output/sh2-hobilar/candidates/hobilar-knight-target-full-corrected-20260922/job.json`
(SHA-256 `4896168812246CE4383CF44CF61E6DB1F67227D290B331FC9436F32307B84BB7`).
Resume the same job with:

```powershell
pwsh -NoProfile -File scripts\run-hobilar-knight-target.ps1 `
  -Candidate output\sh2-hobilar\candidates\hobilar-knight-target-full-corrected-20260922 `
  -Plan output\sh2-hobilar\knight-target-plan-20260922-camera-orbit-corrected.json `
  -ArtQaFile runtime-research\hobilar-knight-target-art-qa-20260922.json `
  -Samples 64 -PennantScale 1.0 -Full -Execute -Resume
```

Do not run two resumptions concurrently. Each pose writes hashed raw beauty,
Raw team mask, compact-shadow geometry and metadata, then a hashed finished
color/mask pair and crop pivot. `scripts/build-hobilar-knight-aliases.py`
emits `native-aliases.json` **only** when all 944 unique poses have finished;
it then names all 2,080 native slots with explicit source hash and pivot.
The independent `scripts/validate-hobilar-knight-target.py` requires exact
alpha, mask channel, shadow, pivot, source and alias invariants. A partial
job has `aliases.partial.json` with `packable:false`. The strict packer
refuses that file.

## Runtime issue found at the state-3 boundary

SHCDE's Knight state 3 requests the next atlas index throughout its 96
continuation frames, including 481–576 and 1201–1296. At facing 7 the
request crosses to an authored facing-0 sprite; the bounded proof at
`output/sh2-hobilar/knight-boundary-proof-20260922-corrected/state3-guard-attack-boundary-ppu64.png`
shows the resulting turn. A static atlas cannot make shared index 576/1296
mean both attack-facing0 and guard-facing7. The planned fix is a **Hobilar-only
runtime remap of state-3 requests to index minus one**, preserving all
authored atlas slots and stock Knights. The full offline donor bake is valid
without this hook; packaging and in-game testing are gated on it.
