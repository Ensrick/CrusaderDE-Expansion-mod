# Hobilar idle pennant: 6-o'clock shaft-side proof

The author judged the installed `0.8.13` pennant attachment “much better” but asked for the **opposite side of the spear: 6 o'clock, not 12**. This scoped `UNIT-05a` follow-up is installed in `0.8.14`; visible QA is pending. Its idle spear retains the approved 62° elevation, PPU82 scale, gravity blend `0.7`, cloth drape `0.55`, extra flag roll `+20°`, donor flutter, real two-end edge tie, UVs and team mask. The only art change is which *real wooden shaft face* receives the root edge.

The donor lance topology in `output/sh2-hobilar/lance-surface-topology-v1.json` shows four long wood edges. Prior `0.8.13` pinned flag root vertices `0/4` and their backface duplicates `20/19` to the **positive-Y edge 17→4**. The `0.8.14` proof pins those same four vertices to the **opposite, negative-Y edge 15→6** at the same local shaft Z200. These are both actual mesh edges with finite wood above and below the cloth tie; the spearhead is not used as a tie point. For every reviewed pose, the free cloth projects outward from the chosen negative-Y shaft face rather than crossing through its center.

Run the 30-frame bounded proof from the repository root while SHCDE is closed:

```powershell
pwsh -NoProfile -File scripts/run-hobilar-idle-spear-proof.ps1 `
  -Name opposite-wood-6oclock-grid-v2 -Angle 62 -Samples 8 -ReviewGrid `
  -EdgeAttached -FlagGravityBlend 0.7 -ClothDrape 0.55 `
  -FlagRollDegrees 20 -FlagSide opposite-surface
```

Use a new `-Name` when rerunning; proof output is immutable. The guarded runner launches only hidden, two-thread, BelowNormal Blender and stops its own worker if SHCDE starts. It does not launch the game. Omit `-FlagSide` to reproduce the `0.8.13` +Y baseline recipe. The user's clarification was: “It can hang whichever way, but it should be attached at the back. Physics is fine.” Therefore the selected candidate moves the root to the opposite −Y wood edge with the same cloth roll/drape; the exploratory silhouette rolls below are not part of it.

Proof output: `output/sh2-hobilar/idle-spear-grid-opposite-wood-6oclock-grid-v2/`. `idle-eight-facing.png` covers every direction at exact idle phase 0. `idle-d06-twelve-phase.png` and `idle-d07-twelve-phase.png` cover the full 12-phase loops. `flag-edge-contact-closeup.png` marks both cloth/wood ties; `flag-silhouette-closeup.png` and `flag-team-closeup.png` show unmarked and approximate team-color views. `flag-side-baseline-vs-6oclock.png` magnifies the same source-frame crop from installed `0.8.13` and the offline −Y candidate for both key facings. Recreate that comparison with:

```powershell
py -3.13 scripts/compare-hobilar-idle-flag-side.py `
  --baseline output/sh2-hobilar/idle-spear-grid-angle62-edge17-drape055-rollp20-grid `
  --candidate output/sh2-hobilar/idle-spear-grid-opposite-wood-6oclock-grid-v2
```

The 30-frame manifest records 8 facings and 12 exact phases for d06/d07. Maximum four-root contact error is **0.000093 donor units**; the free-cloth outward radial dot is **positive in every pose**, minimum **53.04 donor units**. The smallest triangle area ratio is **0.697** and smallest before/after face-normal dot **0.958**; no fold or face flip. The d06/d07 loop's largest adjacent free-tip move is **12.566 donor units**. Every pivot matches the `0.8.13` source grid exactly; 1,807 rider/horse/shield shadow triangles match the frozen raw frames on every pose. PPU remains **82**. The flag silhouette changes only subtly at sprite scale because the wooden shaft is narrow; this proof establishes physical placement and attachment, not an author-approved in-game appearance. It does not change attack, movement, GUI, stats, audio or any other action.

Exploratory shaft-axis rolls of −90° and +90° were rendered only in six-pose proofs. They make the flag overlap the rider or turn edge-on. A 180° roll failed the outward-side check: the cloth folded back across the shaft. Those variants are rejected; the existing +20° roll and gravity drape remain in the leading candidate.

The −Y tie is the literal 6-o'clock opposite of the +Y tie in the lance's local cross-section. It shifts the root by about 6.38 donor units toward the **front** of the horse, which faces world −Y, and projects about 3 pixels right/down in the d06/d07 review. Thus “back” here means the back/lower shaft face, **not** the rear of the horse. If the author means horse-rump side, that would conflict with the supplied 6-o'clock description and needs a different wood face.

The same frozen 0.8.13 render settings explicitly baked the selected −Y face to `output/sh2-hobilar/idle-spear-overlay-opposite-back-wood-6oclock-v1/`: 96 exact idle sources, 64 Cycles samples, 8 facings × 12 phases. `-FlagSide baseline` remains the default and reproduces 0.8.13; `-FlagSide opposite-silhouette` is rejected in full mode. The full render's maximum four-root wood contact error was **0.000093 donor units** and minimum free-cloth outward radial dot **53.04**; PPU82, 1,807 shadow triangles, camera and pivot stayed fixed. Finish the raw sources, then derive the installable flag-only overlay:

```powershell
py -3.13 scripts/finish-hobilar-idle-spear-overlay.py `
  --overlay output/sh2-hobilar/idle-spear-overlay-opposite-back-wood-6oclock-v1
py -3.13 scripts/compose-hobilar-idle-flag-only-overlay.py `
  --baseline output/sh2-hobilar/idle-spear-overlay-shaft-drape055-v1 `
  --candidate output/sh2-hobilar/idle-spear-overlay-opposite-back-wood-6oclock-v1 `
  --output output/sh2-hobilar/idle-spear-overlay-opposite-back-wood-flagonly-v1
py -3.13 scripts/audit-hobilar-idle-side-scope.py `
  --baseline output/sh2-hobilar/idle-spear-overlay-shaft-drape055-v1 `
  --candidate output/sh2-hobilar/idle-spear-overlay-opposite-back-wood-flagonly-v1 `
  --summary-only
py -3.13 scripts/pack-hobilar-idle-overlay.py `
  --overlay output/sh2-hobilar/idle-spear-overlay-opposite-back-wood-flagonly-v1 `
  --output output/sh2-hobilar/candidates/hobilar-knight-idle-opposite-back-flagonly-v1 `
  --audit-only
py -3.13 scripts/pack-hobilar-idle-overlay.py `
  --overlay output/sh2-hobilar/idle-spear-overlay-opposite-back-wood-flagonly-v1 `
  --output output/sh2-hobilar/candidates/hobilar-knight-idle-opposite-back-flagonly-v1
```

Use fresh directory names for reruns; each command refuses an existing output. The raw opposite-side render is intentionally preserved unchanged. Six selected baseline poses were rerendered with 64 samples and decoded **pixel-identically** to the approved 0.8.13 raw color and mask PNGs; their PNG file hashes differed because of encoding, not pixels. Moving the cloth affected Cycles lighting on the rider/horse/shaft: 23,500 RGB pixels outside the projected pennant bounds changed across 96 raw candidate frames, although alpha, team mask, pivots and shadow hashes remained exact. The median outside-flag maximum channel change was 1/255, but a few opaque pixels changed as much as 20/255. `scope-audit-d06-q000-001.png` in the raw candidate folder visualizes those sparse changes.

The composer reconstructs both finished sources on the same 512px canvas, takes the new RGBA inside the union of both projected pennant bounds plus four antialias pixels, and keeps approved 0.8.13 RGBA outside. It copies the candidate team mask and raw checkpoints, recrops to the validated candidate bounds, recalculates the pivot and all SHA-256 metadata, and writes a fresh self-contained overlay. It never modifies either input. The strict derived-overlay audit **passes all 96 sources** with **42,159 changed color pixels inside the flag region, zero color or mask pixels changed outside**, and identical original pivots and raw shadow hashes. `scope-d06.png` and `scope-d07.png` in the derived overlay show no visible rectangular seam at source resolution or magnified nearest-neighbor view.

The packed atlas is `output/sh2-hobilar/candidates/hobilar-knight-idle-opposite-back-flagonly-v1/` (atlas SHA-256 `cae9b7fb1e121fc4eb25155601907702ed90f93321c77a19e78892abf18d4ecf`). Its audit confirms **96 changed idle sources / 384 native idle aliases**, all **848 other sources / 1,696 non-idle aliases** preserved, PPU82 and 94,025 idle team-mask pixels. The `0.8.14` `installed.json` receipt records this atlas and its mask/metadata hashes. Hidden editor `20260923-134734` and native recruitment `20260923-134915` passed. The author's visible-game verdict remains pending; these checks cannot establish how the pennant looks in-game.
