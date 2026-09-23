# Hobilar exact Knight target render

This is an offline, headless art pipeline for a **candidate**, not an installed unit. The SH2 rider, horse, shield, lance and animated pennant are evaluated at the exact times demanded by SHCDE's Knight atlas. Read `HOBILAR_KNIGHT_TARGET_PLAN.md` for source-to-native timing, `HOBILAR_KNIGHT_ATLAS_PACKING.md` for strict packing, and `HOBILAR_CLAUDE_HANDOFF.md` for runtime/GUI status.

## Target-time and facing contract

The native Knight atlas has **2,080 names**: 1,568 normal `body_knight-N` and 512 managed `body_knight-Nx` midpoints. The corrected plan resolves them to **944 distinct `(clip, rational phase, facing)` renders**; 1,136 names alias exact identical results. The five donor clips in this target are `lc_walk`, `lc_canter`, `lc_idle_1`, `lc_stationary_attack`, and `lc_death`. The separate 1,960-frame/16 fps semantic plan is for motion inspection only; nearest sampling from it would duplicate or mistime native `x` frames, 18-phase attacks and 24-phase deaths.

Use `output/sh2-hobilar/knight-target-plan-20260922-camera-orbit-corrected.json` (SHA-256 `540F8618E6C9EFB053AE0F157AC3B5E2EE557132CCF368D31A2BDB3350D2C074`). Camera, key and fill co-orbit the fixed donor; native-facing-to-donor direction is `[5,6,7,0,1,2,3,4]`. The earlier model-turn/reversed production map must not be used. The corrected eight-facing reference is `output/sh2-hobilar/knight-direction-proof-20260922-corrected/native-direction-comparison-ppu64.png`. The source action mapping and live facing parity remain subject to in-game visual QA.

## Versioned v2 art contract and evidence

The **old** candidate `output/sh2-hobilar/candidates/hobilar-knight-target-full-corrected-20260922/` was intentionally stopped when the user requested a smaller white spear pennant with a team-coloured cross, smoother mesh, and narrower boots. It is a historical comparison only. **Never resume or pack it.** The new v2 job is frozen at `output/sh2-hobilar/candidates/hobilar-knight-target-v2-20260923/job.json` (SHA-256 `59B3065B72016EF3E30CCA91484535C5575577BF7598AE4F22E657F9BA8DE8F8`). Its two-key raw smoke passed (`logs/v2-raw-smoke-blender.log`); the hidden full bake is running and the atlas is not complete at this checkpoint.

The bounded v2 C proof is `output/sh2-hobilar/v2-art-proof-20260923-c/` (`validation.json` PASS; `v2-team-review-1x.png` is a synthetic tint diagnostic, not game output). The 7-phase stationary attack continuity strip is in `output/sh2-hobilar/v2-art-continuity-20260923-c/`; the final 7-phase death strip with death-only Z60 is in `output/sh2-hobilar/v2-death-final-tip60-20260923/`. The frozen art QA manifest `runtime-research/hobilar-knight-target-v2-art-qa-20260923.json` pins these proofs and their hashes. They support the visual direction but do not validate all 944 rendered poses. The v2 team pennant UV-mask manifest is `output/sh2-hobilar/v2-pennant-cross-uvmask-20260923-v3/manifest.json` and pins a neutral white beauty texture with an R-only cross selection on both sides of its shared UV island. The rider's white tabard has a front-only team cross; the back stays plain. The shield's painted face is neutral/team-selectable while rim and boss stay metallic.

The proof's current geometry/settings are:

| Part | Bounded v2 C proof setting | Purpose |
| --- | --- | --- |
| Camera/light | 30° orthographic elevation, co-orbiting fixed key/fill, PPU82, `Medium High Contrast`, 64 Cycles samples for production | Preserve size, facing and native-style directional shading. |
| Pennant | White, 0.65 of donor size; root on lance-local `(7.6, 0.6, 235)`; cross-only team mask | Attach below the spearhead; avoid a solid team-coloured flag. |
| Cloth motion | SH2 donor animated flag, per-frame deformation preserved and reoriented, plus gravity-biased blend 0.65, death 0.25 | Bake plausible trailing/falling motion into 2.5D frames. DE runs no live cloth physics on the sprite. |
| Spear clearance | Target minimum tip world Z 135 in stationary attack, 60 in death, 45 in other mapped actions | Keep the adjusted lance/pennant clear of ground across exact target phases. |
| Boots | Toe/foot geometry at 85% width, smoothly returning to 100% at local Z12 calf seam | About 15% smaller boots with original topology and skin weights. |
| Geometry | Topology-aware smooth factor 0.08; retain sharp silhouette/features | Ease visible facets without softening the unit. |
| Shadow | Compact rider + horse + shield projection, excluding lance/pennant; native pivot retained | Match mounted native shadow size without a long weapon shadow. |

The **exact** five-clip sweep now passes: `output/sh2-hobilar/v2-knight-exact-coverage-deathtip60-20260923.json` (SHA-256 `793F0FB7F2E0CAE80CBD6104C83E0032DB0751AF4F2F644A56353E5C6635C1D7`) covers all **118 distinct target fractions and 944 render keys**. Its worst pennant point is +3.1228 world Z at `lc_death` 14/23; maximum attachment-root error is 0.00007. The first exact sweep had found that death frame at −6.8069 under the general Z45 floor, so the correction is **death-only Z60**; live-action C settings stay as reviewed. Seven other imported action pairings failed an earlier broader 13-action diagnostic but are not used by the 2,080-slot Knight target. Their future motion still needs its own QA. The settings and source/code hashes are now pinned by the frozen v2 job; no complete v2 bake or atlas exists yet.

Every finished frame must preserve exact colour/team-mask alpha; mask R selects only front tabard cross, pennant cross and shield face; G follows measured native height/cutaway; B=0. Horse, back tabard, spear shaft/metal, shield rim/boss and shadow-only pixels have R=0. The finisher crops around the common ground pivot and projects the compact shadow. Validate root-to-lance attachment, positive pennant ground clearance, colour/mask pairs, stable attack recoil and final death/corpse across all eight facings. Two native death families intentionally share the donor `lc_death` fall in this first atlas; do not claim cause-specific death animations.

## Safe reproduction and packing gate

Use PowerShell 7 (`pwsh`) from the repository root. `scripts/run-hobilar-knight-target-v2.ps1` launches Blender only with `--background --factory-startup --threads 2`, hidden and BelowNormal, runs one worker at a time, refuses a changed frozen job on resume, polls for SHCDE every five seconds, and stops **only its own** worker if the game starts. The v2 preparer pins source, plan and code hashes; its full mode requires `runtime-research/hobilar-knight-target-v2-art-qa-20260923.json`, including the five-clip exact geometry gate. Do not run a second driver on this candidate or start another Blender bake concurrently. Never use the regular game launcher or resume the old v1 candidate. The two-key raw smoke has passed and the full bake is running; **only if that bake stops**, resume the frozen v2 job with:

```powershell
pwsh -NoProfile -File scripts\run-hobilar-knight-target-v2.ps1 `
  -Candidate output\sh2-hobilar\candidates\hobilar-knight-target-v2-20260923 `
  -ArtQaFile runtime-research\hobilar-knight-target-v2-art-qa-20260923.json `
  -Samples 64 -Execute -Resume
```

After a complete v2 run, require `target-validation.json` **and** `v2-art-validation.json` with `status: "pass"`, `uniqueRendersChecked: 944`, and the target validator's `nativeAliasesChecked: 2080`; require a packable `native-aliases.json`. A partial job has `aliases.partial.json` with `packable:false`; the strict packer must reject it. The packer is offline and never starts the game:

```powershell
$hobilarCandidate = 'output\sh2-hobilar\candidates\hobilar-knight-target-v2-20260923'
$hobilarPack = 'output\sh2-hobilar\candidates\hobilar-knight-v2-packed-NEW'
py -3.13 scripts\pack-hobilar-knight-atlas.py $hobilarCandidate `
  --output $hobilarPack --audit-only
py -3.13 scripts\pack-hobilar-knight-atlas.py $hobilarCandidate `
  --output $hobilarPack
```

The audit and write commands are **conditional on full validation**. Choose a fresh pack directory under `output/sh2-hobilar/candidates/`; the packer refuses an existing output. Inspect the new packer's `validation.json`, atlas dimensions, name count, pair hashes, native-scale contact sheets and selected animations before copying or installing art. The staged installer then accepts `-HobilarAtlasDirectory <validated-pack>` together with twelve final neutral/mask UI PNGs, but only after merging/retesting integration and bumping the dev version. `installed.json`, not the presence of candidate files, decides what the user has in game.

## Runtime boundary that the atlas cannot solve alone

Knight state 3 asks for atlas `index+1` through its 96 continuation frames, crossing facing boundaries at 576 and 1296. Static sprite aliases cannot make a shared index simultaneously mean continuation-facing 7 and attack-facing 0. The isolated integration worktree contains a **Hobilar-only** remap to `index-1` on this route; ordinary Knights remain native. The bounded offline boundary image is `output/sh2-hobilar/knight-boundary-proof-20260922-corrected/state3-guard-attack-boundary-ppu64.png`. Recheck that patch after merge and in-game: the art plan alone cannot prove live state cadence, direction parity or action timing.
