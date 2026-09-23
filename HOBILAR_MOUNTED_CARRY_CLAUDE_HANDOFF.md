# Hobilar mounted-carry handoff for Claude

Updated 2026-09-23. Read `HOBILAR_ART_COORDINATION.md` for the two-agent request/delivery
protocol, then `AGENTS.md`, `CLAUDE.md`, `installed.json`, `ISSUES.md`
(`UNIT-05a`, `UNIT-05j`, `UNIT-05l`), `HOBILAR_KNIGHT_TARGET_RENDER.md`,
`HOBILAR_FLAG_SIDE_PROOF.md`, and `HOBILAR_KNIGHT_ATLAS_PACKING.md` before changing art.
`installed.json` is authoritative: **0.8.14 GuiOnly** is installed on `dev`. The user's
visible judgement of that build is pending. Do not install another build or call the current
pennant placement verified until the user reports its result.

## Ownership from this handoff onward

| Owner | Work |
| --- | --- |
| Claude | Implementation, 3D donor import and rig/model changes, pose and cloth motion, Blender renders, 3D-to-2D sprite bake/atlas, runtime integration and headless tests. |
| Codex/Astra | 2D source texture and mask edits, horse-coat colors, team-color clothing art, pennant/cross art, icon/portrait finishing and image-assisted 2D work when useful. Supply versioned neutral/mask files and visual previews to Claude. |
| Author | In-game visual QA and priorities. One installed change at a time; only the author's displayed-game verdict closes an art issue. |

Claude should request a 2D source in `HOBILAR_CLAUDE_REQUESTS_FOR_2D.md` with its UV layout,
source dimensions, color-space/alpha requirements and intended team-mask regions before baking
that art. Codex/Astra
will respond in `HOBILAR_CODEX_2D_DELIVERIES.md` with a new versioned **local, ignored** asset,
neutral PNG, matching mask where needed, a preview and source/hash notes. Do not regenerate an
accepted 2D asset during a 3D-only change, or overwrite either agent's frozen candidate.
Donor originals stay local/ignored per `ASSETS.md`. Image generation
may assist **textures or 2D finishing**, but the final asset must fit the real donor UVs and preserve
weapon/horse geometry; no invented unit pose or replacement 3D render.

## Claude's current 3D task: `UNIT-05l`

The user wants the Hobilar's **only weapon, the spear**, carried steeply upright while walking
and cantering, as native Knights carry their banner lance. It must not jump in one frame from
the upright idle pose into a forward-pointed riding pose. The pennant must extend toward the
**horse's rear** as if a headwind comes from the front, including while stationary, and maintain
that horse-relative direction for all eight world facings. Keep the root physically tied to the
wooden shaft below the spearhead and preserve natural phase-to-phase flutter. The current horse
coat, rider size, PPU82 scale, lighting and team-cross treatment are the baseline. No sword
variant for Hobilar.

The 0.8.14 atlas changed **idle only**: its 96 unique idle sources have a 62° spear, while all
1,696 non-idle aliases remain from v2. Metadata measures the installed walk spear at about
**-9° to -6°** and canter at **-22° to -7°**. The d06 idle→first-walk and idle→first-canter
sprite changes therefore rotate the lance about **69.5°** and **73.3°** instantly. The idle
cloth tip also lies **28.6–34.4 donor units toward the horse's front** from its root. The
previous 6-o'clock change moved the cloth root to the opposite *shaft face*; it did not make
the free cloth trail behind the horse. Do not confuse those two axes.

Use these measured references:

- Current idle: `output/sh2-hobilar/idle-spear-overlay-opposite-back-wood-6oclock-v1/raw/meta/lc_idle_1_d06_q000-001.json` and the finished d06/d07 sheets under `output/sh2-hobilar/idle-spear-grid-opposite-wood-6oclock-grid-v2/`.
- Current walk/canter: `output/sh2-hobilar/candidates/hobilar-knight-target-v2-20260923/raw/meta/lc_walk_d06_q000-001.json` and `lc_canter_d06_q000-001.json`, plus `review/walk-d06-finished-team-ppu82.png` and `review/canter-d06-eight-phase-finished-ppu64.png` in that candidate.
- Native Knight: `output/native-knight-probe/knight-facing-0720.png`, `knight-facing-0848.png`, `knight-facing-1104.png`, `knight-facing-1200.png`. These show upright lance and rearward cloth across movement and stationary facing slots. The sword/lance displays are native art variants; Hobilar always uses the spear.
- Frozen SH2 render job: `output/sh2-hobilar/candidates/hobilar-knight-target-v2-20260923/job.json`; exact mapping: `output/sh2-hobilar/knight-target-plan-20260922-camera-orbit-corrected.json`. The 13-action donor plan is `output/sh2-hobilar/batch-plan-20260922-v3.json`.

The donor horse faces **model-world -Y**, so **+Y is horse-rear** in this frozen scene before
camera orbit. Evidence: the current `lc_walk_d06_q000-001` raw metadata puts the forward lance
tip at Y -330.04 and its grip at Y -50.51. Some older `hobilar_mount.py` comments call +Y
"forward" for the rider socket; that conflicts with the rendered horse/lance and must not drive
the wind target. Measure the horse-relative front/rear again in any new scene, then assert the
cloth's free edge projects rearward for every phase and facing. Never hardcode screen left/right.

No sampled donor rider action already holds an upright spear while the horse moves:
`lc_walk`/`lc_canter` couch it; `lc_canter_raise_lance` returns a lowered spear to ordinary
canter, not to upright. Preserve the donor walk/canter horse and leg gait, pitch the rigid spear
about its actual hand grip as `scripts/render-hobilar-idle-spear-proof.py` does, and inspect
the rider's right arm/upper body in the preview. Adjust that 3D pose if the hand looks like it
is still couching the weapon. Keep the grip in contact. `hobilar_flag_mount.py` and the idle
proof already have real-wood edge, root-vertex and contact checks; preserve the installed
6-o'clock attachment unless visual geometry requires a separately explained correction.

The managed engine interpolates **position** and selects `body_knight-Nx` midway through a
movement tick. It does **not** blend idle into walk/canter. Thus matching the upright weapon and
rearward cloth in all sets is the first solution. A timed transition would require authored
frames plus a Hobilar-only runtime state/timer; do not add that until an in-game test shows a
remaining discontinuity.

## Bake and acceptance sequence

1. Make a **fresh bounded offline proof**, not an install: sample idle, walk and canter from all
   eight facings, including start, middle and last midpoint phases. The moving last phase
   `31/32` may have only an `x` alias, so select by exact `renderKey`, not by a non-`x` name.
   Compare d06/d07 idle→walk, idle→canter, walk/canter loops and native Knight silhouettes.
2. Measure each preview frame: spear elevation near the accepted 62° carry pose, tip clearance,
   grip displacement, pennant root contact on the real wood edge, free-cloth rearward projection
   toward +Y, phase continuity, geometry/UV integrity and team-cross mask. The 0.8.13/0.8.14
   proof used a ≤0.05 donor-unit root-contact tolerance; retain or tighten it. Inspect rider
   hand, horse clipping and flag shape visually; numerical passes alone are insufficient.
3. When the bounded proof passes and its preview is reviewable, bake the exact native mapping:
   **96 unique idle + 256 walk + 256 canter = 608 sources**, covering
   **384 idle + 512 walk + 512 canter = 1,408
   atlas aliases**, including managed `x` midpoint sprites. Preserve the remaining 672 attack/
   death aliases and their masks/pivots byte- or decoded-pixel-identically. Pack to a new
   candidate folder, run strict atlas/scope validation, and never modify the frozen v2 or
   installed 0.8.14 atlas in place.
4. Install only after the current visible QA is recorded, with one version bump/changelog entry
   and an explicit `-AtlasDirectory output/ranger-atlas-approved-0.8.4` so Ranger art stays
   untouched. Run hidden `-HobilarEditor` and `-HobilarRecruitment` gates only if no game is
   running. Leave displayed-game acceptance to the author.

The attack **motion** remains `UNIT-05j`; keep its current sprite block unchanged in this
carry build. When that issue is worked, retain the same horse-rear wind rule for any live
attack pennant. Death cloth should follow the fall rather than an artificial standing wind.

## 2D requests to route to Codex/Astra later

- `UNIT-05m`: current horse coat plus black, grey and white coats, with black mane and tail on
  every variant. Stronghold 2 already has matching base, `_2` black, `_3` grey and `_5` white
  256×256 DDS art. Codex/Astra owns UV-correct texture variants and previews; Claude owns
  stable per-unit variant selection, complete 3D sprite bakes and save/load continuity.
  Codex needs a verified **tail/mane face/UV selection** from Claude: the tail's small UV
  triangle overlaps cloth artwork, and the neck armor hides much of the mane. The native
  source set is recorded as `ART-HOB-001` in `HOBILAR_CODEX_2D_DELIVERIES.md`; it is not yet
  black-haired on all coats. A per-face hair material sampled from the black `_2` texture
  may avoid recoloring the shared UV area on tack.
- `UNIT-05n`: darker team-colored sleeves/pants; brown boots and gloves stay neutral.
  Codex/Astra owns neutral clothing texture and selected mask regions; Claude owns the UV
  integration, bake and owner-color validation. Codex needs a **semantic sleeve/pants face-ID
  and UV guide** from the high GR2: current exported UV components mix cloth with boots,
  gloves and skin. The current mask code selects torso faces only, so Claude must extend
  face selection as part of this later bake. Preserve the front tabard cross, shield face
  and pennant cross masks already in use.
- `UNIT-05b`/portrait art: Codex/Astra owns pennant cross texture and 2D GUI finishing; Claude
  supplies exact UV guides and 3D source renders at the agreed pose/camera. Do not substitute
  an image-generated pose for the real model.

These are tracked future items, not permission to combine them with `UNIT-05l`. The user may
test other Ranger behavior and controls the desktop; do not start the visible game, touch
its process, or run Blender while it is active. Automated game launches use only
`scripts/test-headless.ps1`, and Blender runs only hidden/background with two threads and
BelowNormal priority.

## UNIT-05l offline candidate, 2026-09-23 (not installed; awaiting author review)

Lead decision: spear stays **upright in idle, walk and canter** at the idle's 62° carry; only
the attack clip (`UNIT-05j`, unchanged) lowers it. Pennant trails toward the **horse rear in
horse-local space** for every facing; root stays on the installed 0.8.14 wood edge 15->6.

Pipeline (all scripts new; frozen v2 job, sources and renderer untouched):

| Step | Command |
| --- | --- |
| Hidden render (proof or full; resumable) | `pwsh -NoProfile -File scripts/run-hobilar-mounted-carry.ps1 -Name <n> -Mode full -Samples 64` |
| Finish (v2 shadow/crop/team/cutaway) | `py -3.13 scripts/finish-hobilar-mounted-carry.py --carry output/sh2-hobilar/mounted-carry-<n>` |
| Review + transition audit | `py -3.13 scripts/compose-hobilar-carry-review.py --carry output/sh2-hobilar/mounted-carry-<n>` |
| Pack (audit, then write to a fresh dir) | `py -3.13 scripts/pack-hobilar-carry-overlay.py --overlay <carry> --output <fresh> [--audit-only]` |

Recipe (`scripts/render-hobilar-mounted-carry.py`): the rigid spear is yawed then pitched about
its measured hand grip to one fixed direction, 62° elevation and the installed idle azimuth
-1.66654°, for every phase (hand error <= 0.000016). Horse front is measured per frame from the
horse rig (`Bip01 Head`/`HeadNub` vs `Bip01 Pelvis`); it is exactly model -Y. The cloth edge is
aligned to the shaft, rolled about the shaft so the free edge aims at the horse rear, scaled
0.65, then bent toward gravity by **0.3**. The idle's 0.55 bend was tried first and rejected:
on a forward-leaning spear "rear + down" lies along the shaft's own backward line, so the cloth
folded onto the shaft and rendered edge-on (`mounted-carry-smoke-v1`); 0.3 and 0.4 were compared
in `mounted-carry-drape0p3-smoke-v1`/`drape0p4-smoke-v1`, and 0.3 reads as a wind-streamed flag
with the best mesh integrity (triangle area ratio >= 0.89 vs 0.75). Note the 6-o'clock tie
face points toward the horse **front** on this spear (see `HOBILAR_FLAG_SIDE_PROOF.md`), so the
rear-trailing cloth leaves the shaft on the opposite side from its tie strip; at sprite scale
the shaft covers that crossing. Moving the tie to the 12-o'clock wood edge would be a separate,
explained change if the author wants it.

Evidence:

- Bounded proof `output/sh2-hobilar/mounted-carry-proof-v1/` (88 keys, 16 samples: all 8
  facings x idle 0, 1/2, 11/12 and walk/canter 0, 1/32x, 1/2, 31/32x by exact renderKey).
- Full bake `output/sh2-hobilar/mounted-carry-full-v1/`: 96 idle + 256 walk + 256 canter = 608
  sources, 64 samples, PPU82. Every source: spear 62.0°, root contact <= 0.0000968 donor units
  (tolerance 0.05), free cloth rear projection >= 67 donor units (normalized 0.98-1.00; old idle
  -0.43 to -0.39, i.e. toward the horse front), cloth-to-rider gap >= 58, 1,807 shadow triangles
  byte-identical to frozen v2, pivots identical.
- Transition audit `review/transition-audit.json`: spear rotation idle->walk 69.5° -> **0°**,
  idle->canter 73.3° -> **0°**, walk->canter 7.3° -> 0°. Remaining tip moves come from the donor
  hand/body gait only (worst idle->walk 11.0 px, idle->canter 17.7 px, walk->canter 8.5 px).
  Loop seams: walk 1.1 px, canter 3.8 px, idle 0 px (tip); largest adjacent-phase spear/cloth tip
  move idle 6.5, walk 3.3, canter 3.8 px.
- Review sheets: `review/carry-old-vs-new-idle-walk-canter.png` (old installed 0.8.14 vs new,
  every facing) and `review/pennant-direction.png` (measured horse-rear vs cloth arrows).
- Candidate atlas `output/sh2-hobilar/candidates/hobilar-knight-atlas-carry-upright-rear-v1/`:
  atlas `e929f7173f98aecb6982c9055391d09d8ffa99681056d7616a6b76e7b347015d`, mask
  `868cc65dae82d42f661be71da35ebcc97bedc85eddee89f77694b9cd36f3385a`, json
  `3ea286e80dc45021d62488116ca9685561f5839229267c6e114fd0d223d4cbaa`. 608 sources / 1,408
  aliases replaced (512 `x` midpoints); 336 attack/death sources / 672 aliases decoded-pixel
  and pivot identical. Installed 0.8.14 atlas (`cae9b7fb...`) untouched.

Visible caveats for the author: the rider's right arm keeps the donor gait pose with the shaft
passing through the hand, as in the accepted idle; in d00/d04 the pennant is naturally edge-on.
Not installed; install needs the author's review, a version bump and
`-AtlasDirectory output/ranger-atlas-approved-0.8.4`.
