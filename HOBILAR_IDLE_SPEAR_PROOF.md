# Hobilar upright idle spear — offline proof

The installed `0.8.12 GuiOnly` Hobilar has a nearly horizontal idle lance: the frozen v2 raw metadata for `lc_idle_1_d06_q000-001` records grip Z 222.34 and spear-tip Z 227.62, about 1.06° above horizontal. The author asked for the standing spear to point up. This proof changes only the rigid lance orientation about its hand grip and then re-registers the pennant. It does **not** alter the rider or horse animation, camera, lighting, PPU82 world scale, shadow, frozen atlas, or installed game.

Run a new bounded proof from the repository root only when SHCDE is closed:

```powershell
pwsh -NoProfile -File scripts/run-hobilar-idle-spear-proof.ps1 `
  -Name my-edge-proof -Angle 62 -Samples 16 -EdgeAttached `
  -FlagGravityBlend 0.7 -ClothDrape 0.55 -FlagRollDegrees 20
```

The runner starts Blender `--background --factory-startup --threads 2` in a hidden BelowNormal process, checks that SHCDE is closed before starting, and stops only its own process if SHCDE starts. The Blender script independently checks before each pose. Use a fresh `-Name` for another proof; existing output is never overwritten. The source job SHA-256 is pinned to `59B3065B72016EF3E30CCA91484535C5575577BF7598AE4F22E657F9BA8DE8F8`.

The first proof at `output/sh2-hobilar/idle-spear-proof-angle62-v1/` made the shaft upright but exposed a **bad pennant attachment**: its root *midpoint* touched the spear, while its short edge stayed vertical. The author rejected that hanging appearance. A full 96-source render based on it was stopped after a partial run; that incomplete folder is retained only as an incomplete checkpoint. Do not finish, pack or install it.

The early edge-alignment proof at local Z204 also became obsolete after an independent topology check: donor spear vertices 0→4 were **not** connected by a mesh edge. `output/sh2-hobilar/lance-surface-topology-v1.json` identifies the real visible wood-shaft edge as **17→4**, spanning donor Z −153.42 to +216.90. The current proof interpolates a surface tie at local Z200 so that *both* scaled ends of the cloth root edge stay within the finite wooden edge, beneath the metal spearhead. It checks front root vertices 0/4 and their backface duplicates 20/19 against those two actual shaft points.

Rigidly rolling the donor fabric around the spear kept the edge attached but left the flag streaming sideways. The bounded idle-only candidate bakes the donor's skinned flutter at each exact phase, then smoothly bends the free cloth toward gravity while keeping all four root vertices fixed. Its other vertices, topology, UV coordinates, material selection, team mask, horse, rider, spear grip, 30° world camera, PPU82 scale, ground pivot, and compact shadow remain under explicit checks. This is a geometry candidate, **not yet approved in-game**.

The most complete offline review is `output/sh2-hobilar/idle-spear-grid-angle62-edge17-drape055-rollp20-grid/`. Its `idle-eight-facing.png` covers all eight world directions at phase 0; `idle-d06-twelve-phase.png` and `idle-d07-twelve-phase.png` cover every exact native idle phase for both key viewing directions; `flag-team-closeup.png` magnifies neutral plus *approximate* red/blue team tint from the real mask; `flag-edge-contact-closeup.png` marks the two cloth/wood attachment points; and `flag-silhouette-closeup.png` leaves the shape unmarked. The red/blue composites are diagnostics, not the DE shader.

For the 30 reviewed poses, the worst four-root-vertex/wood contact error is 0.000065 donor unit and pinned-vertex drift 0.000045. Each of the 18 pennant triangles retains at least 69.8% of its original area; no face flips (minimum before/after normal dot 0.962). The free tip's 11/12→0 loop step is 5.0 donor units, within the ordinary 0→11/12 step range (maximum 12.6). Every reviewed flag retains team-mask selection; at d06 it ranges from 40 to 103 selected pixels, and d07 from 68 to 81. These checks support visual continuity but cannot substitute for the author's game test.

Reproduce that review with the command above plus `-ReviewGrid`. The next **offline** candidate uses the tied-along-real-shaft assumption; the author may clarify that a sideways crossbar was intended, in which case this candidate needs a new pennant design before installation. The current white pennant and short cross remain the separate flag-art issue. Never edit the frozen v2 job or installed atlas in place. Attack-lance correction is a separate change.

The full-run handoff, for a fresh name only after the bounded review, is:

```powershell
$overlay = 'output\sh2-hobilar\idle-spear-overlay-shaft-drape055-v1'
$atlas = 'output\sh2-hobilar\candidates\hobilar-knight-idle-shaft-drape055-v1'
pwsh -NoProfile -File scripts/run-hobilar-idle-spear-proof.ps1 `
  -Name shaft-drape055-v1 -Angle 62 -Samples 64 -EdgeAttached `
  -FlagGravityBlend 0.7 -ClothDrape 0.55 -FlagRollDegrees 20 -AllIdle
py -3.13 scripts/finish-hobilar-idle-spear-overlay.py --overlay $overlay
py -3.13 scripts/pack-hobilar-idle-overlay.py --overlay $overlay --output $atlas --audit-only
py -3.13 scripts/pack-hobilar-idle-overlay.py --overlay $overlay --output $atlas
```

The guarded Blender step must write exactly **96** new raw idle keys (12 rational phases × 8 facings) at the frozen 64 Cycles samples; each raw metadata record must retain the exact pivot, visible team mask, attached four-vertex root, and byte-identical 1,807-triangle rider/horse/shield shadow. The finisher independently checks the 96-key/384-alias source contract, front/back pin/contact metrics and frozen per-key shadow SHA, then writes cropped beauty/mask pairs with DE cutaway G. The packer's audit reads all 96 finished sources and the base atlas without writing; the pack then checks all 2,080 native frame names, preserves all **848 non-idle source images and 1,696 non-idle aliases** pixel-for-pixel, and keeps PPU82. Treat a failed check as a reason to stop and inspect; never modify the frozen v2 candidate to make it pass. Even a valid packed atlas is only an offline asset until a separately scoped install and author game QA.
