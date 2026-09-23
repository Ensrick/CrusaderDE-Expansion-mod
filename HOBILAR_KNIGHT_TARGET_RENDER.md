# Hobilar exact Knight target render

This records the offline, headless art pipeline for the **completed v2 Hobilar atlas**. The SH2 rider, horse, shield, lance and animated pennant were evaluated at the exact times demanded by SHCDE's Knight atlas. The 944-pose bake, both full validators, and strict atlas pack passed; `installed.json` records the separately installed dev build. Live game timing and visual behaviour still need the user's check. Read `HOBILAR_KNIGHT_TARGET_PLAN.md` for source-to-native timing, `HOBILAR_KNIGHT_ATLAS_PACKING.md` for strict packing, and `HOBILAR_CLAUDE_HANDOFF.md` for runtime/GUI status.

## Target-time and facing contract

The native Knight atlas has **2,080 names**: 1,568 normal `body_knight-N` and 512 managed `body_knight-Nx` midpoints. The corrected plan resolves them to **944 distinct `(clip, rational phase, facing)` renders**; 1,136 names alias exact identical results. The five donor clips in this target are `lc_walk`, `lc_canter`, `lc_idle_1`, `lc_stationary_attack`, and `lc_death`. The separate 1,960-frame/16 fps semantic plan is for motion inspection only; nearest sampling from it would duplicate or mistime native `x` frames, 18-phase attacks and 24-phase deaths.

Use `output/sh2-hobilar/knight-target-plan-20260922-camera-orbit-corrected.json` (SHA-256 `540F8618E6C9EFB053AE0F157AC3B5E2EE557132CCF368D31A2BDB3350D2C074`). Camera, key and fill co-orbit the fixed donor; native-facing-to-donor direction is `[5,6,7,0,1,2,3,4]`. The earlier model-turn/reversed production map must not be used. The corrected eight-facing reference is `output/sh2-hobilar/knight-direction-proof-20260922-corrected/native-direction-comparison-ppu64.png`. The source action mapping and live facing parity remain subject to in-game visual QA.

## Versioned v2 art contract and evidence

The **old** candidate `output/sh2-hobilar/candidates/hobilar-knight-target-full-corrected-20260922/` was intentionally stopped when the user requested a smaller white spear pennant with a team-coloured cross, smoother mesh, and narrower boots. It is a historical comparison only. **Never resume or pack it.** The completed v2 job is frozen at `output/sh2-hobilar/candidates/hobilar-knight-target-v2-20260923/job.json` (SHA-256 `59B3065B72016EF3E30CCA91484535C5575577BF7598AE4F22E657F9BA8DE8F8`). Its two-key raw smoke passed (`logs/v2-raw-smoke-blender.log`), followed by the complete 944-pose headless bake and offline pack.

The bounded v2 C proof is `output/sh2-hobilar/v2-art-proof-20260923-c/` (`validation.json` PASS; `v2-team-review-1x.png` is a synthetic tint diagnostic, not game output). The 7-phase stationary attack continuity strip is in `output/sh2-hobilar/v2-art-continuity-20260923-c/`; the final 7-phase death strip with death-only Z60 is in `output/sh2-hobilar/v2-death-final-tip60-20260923/`. The frozen art QA manifest `runtime-research/hobilar-knight-target-v2-art-qa-20260923.json` pins these proofs and their hashes. Full-candidate validation now covers all 944 exact poses; the bounded proofs remain useful for seeing the art decision. The v2 team pennant UV-mask manifest is `output/sh2-hobilar/v2-pennant-cross-uvmask-20260923-v3/manifest.json` and pins a neutral white beauty texture with an R-only cross selection on both sides of its shared UV island. The rider's white tabard has a front-only team cross; the back stays plain. The shield's painted face is neutral/team-selectable while rim and boss stay metallic.

The frozen production geometry/settings are:

| Part | Frozen v2 setting | Purpose |
| --- | --- | --- |
| Camera/light | 30° orthographic elevation, co-orbiting fixed key/fill, PPU82, `Medium High Contrast`, 64 Cycles samples for production | Preserve size, facing and native-style directional shading. |
| Pennant | White, 0.65 of donor size; root on lance-local `(7.6, 0.6, 235)`; cross-only team mask | Attach below the spearhead; avoid a solid team-coloured flag. |
| Cloth motion | SH2 donor animated flag, per-frame deformation preserved and reoriented, plus gravity-biased blend 0.65, death 0.25 | Bake plausible trailing/falling motion into 2.5D frames. DE runs no live cloth physics on the sprite. |
| Spear clearance | Target minimum tip world Z 135 in stationary attack, 60 in death, 45 in other mapped actions | Keep the adjusted lance/pennant clear of ground across exact target phases. |
| Boots | Toe/foot geometry at 85% width, smoothly returning to 100% at local Z12 calf seam | About 15% smaller boots with original topology and skin weights. |
| Geometry | Topology-aware smooth factor 0.08; retain sharp silhouette/features | Ease visible facets without softening the unit. |
| Shadow | Compact rider + horse + shield projection, excluding lance/pennant; native pivot retained | Match mounted native shadow size without a long weapon shadow. |

The **exact** five-clip sweep passed: `output/sh2-hobilar/v2-knight-exact-coverage-deathtip60-20260923.json` (SHA-256 `793F0FB7F2E0CAE80CBD6104C83E0032DB0751AF4F2F644A56353E5C6635C1D7`) covers all **118 distinct target fractions and 944 render keys**. Its worst pennant point is +3.1228 world Z at `lc_death` 14/23; maximum attachment-root error is 0.00007. The first exact sweep had found that death frame at −6.8069 under the general Z45 floor, so the correction is **death-only Z60**; live-action C settings stay as reviewed. Seven other imported action pairings failed an earlier broader 13-action diagnostic but are not used by the 2,080-slot Knight target. Their future motion still needs its own QA. The completed v2 job pins the settings and source/code hashes.

Every finished frame preserves exact colour/team-mask alpha; mask R selects only front tabard cross, pennant cross and shield face; G follows measured native height/cutaway; B=0. Horse, back tabard, spear shaft/metal, shield rim/boss and shadow-only pixels have R=0. The finisher crops around the common ground pivot and projects the compact shadow. The full art validator measured positive pennant ground clearance (minimum +3.12276 world Z) and maximum root-to-lance error 0.00006 over all 944 poses. Two native death families intentionally share the donor `lc_death` fall in this first atlas; do not claim cause-specific death animations.

## Completed validation, visual review and atlas

The frozen candidate's `target-validation.json` reports **PASS**: all 944 unique renders and 2,080 native aliases checked, with 882,021 team-selection pixels and 2,847,557 shadow-only pixels. Its independent `v2-art-validation.json` reports **PASS** on all 944 poses: minimum pennant Z +3.12276, maximum attachment-root error 0.00006, and per-action clearance for the five mapped clips. `native-aliases.json` is complete and packable. The strict packer audit passed, followed by a successful offline atlas write at `output/sh2-hobilar/candidates/hobilar-knight-atlas-v2-20260923/`:

| File | SHA-256 |
| --- | --- |
| `atlas.png` | `E057A1B8EBC7622BBEC96C07202DBC8C821C89D7E728FFA7221D08296606279D` |
| `atlas_m.png` | `0D42E2F2FF01ABC01CF4B7E5208E0A430309C062FEA9BDA44E47A5309354DEFD` |
| `atlas.json` | `AFECB6241C0483DE67EB63DFC63E0EF8D864887880ABABB9054F939A7E67CB41` |

`validation.json` records a **4096×8192** atlas, PPU82, 944 unique rectangles and 2,080 native names. The colour/mask atlases are packed offline; the files' presence does **not** mean the game has loaded them. The packed metadata remains marked provisional until integration and in-game QA.

These finished, pivot-aligned review sheets were inspected at native PPU64 unless marked PPU82. Walk and canter gait, idle loop seam, full attack recovery, 24-phase mounted death, compact shadow and attached pennant were approved for a first in-game test:

| Review | Candidate-relative path under `review/` |
| --- | --- |
| Walk, eight facings | `walk-eight-facings-v2-raw-1x.png` |
| Walk, final shadow/team | `walk-d06-finished-team-ppu82.png` and `walk-d00-d01-finished-team-ppu82.png` (red/blue shader approximations) |
| Canter, eight phases | `canter-d06-eight-phase-finished-ppu64.png` |
| Idle and loop seam | `idle-d07-eight-phase-finished-ppu64.png`, `idle-d07-loop-seam-finished-ppu64.png` |
| Stationary attack, every phase | `attack-d06-all-18-phases-finished-ppu64.png` |
| Mounted death, every phase | `death-d06-all-24-phases-finished-ppu64.png`, `death-d07-all-24-phases-finished-ppu64.png` |

The diagnostic red/blue sheets approximate DE's team shader; they are **not** screenshots from the game. Live facing parity, frame cadence, state transitions, visual scale and selected-unit UI still need in-game QA.

## Reproducing the frozen build

Use PowerShell 7 (`pwsh`) from the repository root. `scripts/run-hobilar-knight-target-v2.ps1` launches Blender with `--background --factory-startup --threads 2`, hidden and BelowNormal, one worker at a time. It refuses an altered frozen job, checks for SHCDE every five seconds and stops **only its own** worker if the game starts. The preparer pins source, plan and code hashes and requires `runtime-research/hobilar-knight-target-v2-art-qa-20260923.json`. Never use the regular game launcher or resume the old v1 candidate.

The completed candidate was run with this command. **It has finished; do not rerun it just to validate the output.** Use it with `-Resume` only if a future interrupted run needs continuation:

```powershell
pwsh -NoProfile -File scripts\run-hobilar-knight-target-v2.ps1 `
  -Candidate output\sh2-hobilar\candidates\hobilar-knight-target-v2-20260923 `
  -ArtQaFile runtime-research\hobilar-knight-target-v2-art-qa-20260923.json `
  -Samples 64 -Execute -Resume
```

For an independent rerender, choose a **new** candidate directory, retain the reviewed QA manifest and `-Samples 64`, then run the same script with `-Execute` and no `-Resume`. A new job path changes its job hash even if the source bytes and art settings match. After it completes, require both validators to report `status: "pass"` and 944 checked renders; require `target-validation.json` to check 2,080 native aliases and `native-aliases.json` to say `packable:true`.

The strict packer was run in this order against the completed v2 candidate; its audit and write results agree. For a repeat, replace `$hobilarPack` with a fresh directory because the writer refuses an existing output:

```powershell
$hobilarCandidate = 'output\sh2-hobilar\candidates\hobilar-knight-target-v2-20260923'
$hobilarPack = 'output\sh2-hobilar\candidates\hobilar-knight-atlas-v2-20260923'
py -3.13 scripts\pack-hobilar-knight-atlas.py $hobilarCandidate `
  --output $hobilarPack --audit-only
py -3.13 scripts\pack-hobilar-knight-atlas.py $hobilarCandidate `
  --output $hobilarPack
```

The packer is offline and refuses partial aliases, changed hashes, bad pivots or mismatched colour/mask alpha. Installation and live QA use a separate staged installer and runtime route; `installed.json`, not the presence of candidate files, decides what the user has in game.

## Runtime boundary that the atlas cannot solve alone

Knight state 3 asks for atlas `index+1` through its 96 continuation frames, crossing facing boundaries at 576 and 1296. Static sprite aliases cannot make a shared index simultaneously mean continuation-facing 7 and attack-facing 0. The isolated integration worktree contains a **Hobilar-only** remap to `index-1` on this route; ordinary Knights remain native. The bounded offline boundary image is `output/sh2-hobilar/knight-boundary-proof-20260922-corrected/state3-guard-attack-boundary-ppu64.png`. Recheck that patch after merge and in-game: the art plan alone cannot prove live state cadence, direction parity or action timing.
