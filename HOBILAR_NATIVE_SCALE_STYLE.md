# Hobilar native scale, light, and pennant audit

**Later visible QA (2026-09-23) supersedes this page's PPU82 recommendation.** The user saw the
installed horse as too small. A frame-by-frame equal-world audit found its torso width about
92.9 px at native PPU64 display versus Knight 107.5. `UNIT-05h` now has an isolated PPU70
candidate, with mask G terrain cutaway recalibrated, for the next in-game QA pass. See
`HOBILAR_STATUS.md`; do not treat the provisional conclusion below as current approval.

This is an **offline art gate**, not a game install or completed atlas. The comparable image sheets and measurements are under ignored `output/sh2-hobilar/` folders. No visible app or game was launched; the two bounded Blender proofs used `--background --factory-startup --threads 2`, a hidden process window, and BelowNormal priority.

## Scale against extracted DE cavalry

`scripts/audit-hobilar-native-scale.py` compares the existing three-frame compact Hobilar proof at provisional **PPU82** with extracted DE `body_knight-0..7` and `body_horse_archer-0..7` at **PPU64**. The sheet `output/sh2-hobilar/native-scale-audit-20260922/equal-world-scale.png` resizes Hobilar by 64/82 and aligns all sprites at their stored ground pivots. The raw measurements are in the adjacent `measurements.json`.

At equal world scale, the two standing Hobilar attack poses have robust opaque heights **107 and 123 px**; native Horse Archer frames span **96–136 px**, and Knights **140–167 px**. A 45-degree Hobilar idle sample is approximately **118 px high, 98 px wide**, beside native Horse Archer examples 4/5 at **96/102 px high, 101/140 px wide**. These are not matched action frames; galloping, standing, spear angle, and horse breed change the silhouette. The Hobilar is in the light-cavalry scale band and should **remain PPU82 for the first candidate**. Do not enlarge it to Knight height based on the armored reference.

The compact projected black shadow on the standing attack samples occupies **23–28%** as many pixels as the solid sprite; sampled native Horse Archers occupy **15–27%**. Its 149 alpha and under-horse placement are plausible. One canter pose is at the upper end, so inspect the full motion before committing the shadow crop. The available native frames are pose/facing references, not a recovered camera or exact material match.

## Identical-light Look comparison

`scripts/render-hobilar-lighting-ab.py` renders one donor idle pose at 45-degree turntable and 30-degree camera elevation, fixed PPU82 and ground pivot. Both variants use the same neutral diffuse, key/fill/world lights, Standard view transform, exposure **0**, gamma **1**, 16 Cycles samples, and no projected shadow. Only the Standard **Look** changes: Medium High Contrast versus None. `scripts/audit-hobilar-lighting-ab.py` makes `output/sh2-hobilar/lighting-ab-20260922/equal-scale-lighting-ab.png` and `metrics.json`, with extracted DE Horse Archer 4/5 at PPU64 beside the resized Hobilar. Alpha is identical between looks.

Look **None** raises the Hobilar solid-pixel luma median **56.8 → 63.0** and reduces dark pixels (`luma < 50`) **43.2% → 35.8%**. It also lowers the upper neutral-light p90 **201 → 186**, closer to the two native Horse Archer examples (**188/192**), with fewer clipped white pixels (**0.59% → 0.43%**). In this audit, I would try Look None if the in-game Hobilar reads too dark; its cost is softer white-metal glints. **The current Medium High Contrast remains the provisional art baseline** because it retains brighter specular detail, pending user QA. The horse remains darker than native gray Horse Archers under both looks because its donor coat is brown; this global luma difference cannot be attributed to light alone. A later material/fill test may be warranted after an in-game preview. The A/B uses the current Hobilar light rig (key `(-195,-280,615)`, 3.25M, size 160; fill `(260,-80,300)`, 0.7M, size 400; world 0.18) and does not validate a Ranger lighting change.

## Large team-color attack pennant

The large diagonal team mask in attack is the actual Stronghold 2 cloth. Each action flag GR2 has one **22-vertex/18-face fabric-only** mesh; registration translates it to the spear root but does not resize or rotate it. In the sampled facing, the donor flag root-to-tip length grows from **126.4 world units at idle** to **179.8 in canter attack** and **165.6 in stationary attack**. Contact error remains **≤0.00002 world units**, so the oversized diagonal is source action geometry/motion, not a detached mask or registration scale error.

`scripts/render-hobilar-flag-size-ab.py` renders bounded 100% versus 70% donor cloth at identical poses. The red-cloth sheet `output/sh2-hobilar/flag-size-red-ab-20260922/review-sheet.png` shows **70% attack cloth** is less dominant; root contact remains unchanged. At 70%, canter/stationary attack lengths become **125.9/115.9 units**, near the donor idle flag's original 126.4. I would consider action-specific reduction if the source-size fabric obscures nearby units in game, but 70% weakens its team-color readability at DE pixel size. **Keep donor 100% for the provisional art baseline** and reserve this A/B for user QA. Any later reduction requires review of intervening frames/action transitions and a proper color plus team-mask pair to confirm the pennant stays selected.
