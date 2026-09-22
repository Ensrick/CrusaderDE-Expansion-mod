# Ranger overnight result — 2026-09-21

**Superseded by the selected lighting, sword and stab-recovery update:** see [FOLLOWUP_REVIEW.md](FOLLOWUP_REVIEW.md) for the current installed result. This document preserves the earlier overnight evidence.

The updated Ranger is installed in the private RangerPrototype plugin folder. Full asset validation, editor regression and gameplay/combat/motion checks passed. Your next normal launch will use the new version. No desktop input, visible game/application launch or audible playback was used.

## What changed

- Cleaner, brighter white cloth and sharper detail from the actual 512×512 SC2 texture, fuller frontal lighting and restrained interior sharpening. No outline. The cross and upper sleeves use the game's native team palette.
- Your approved camera, size and geometric ground shadow are preserved. The atlas now contains 1,392 entries / 1,232 poses.
- Both melee variants have 24 forward poses covering the complete swing and recovery. Walking has 16 poses per gait at the faster visual cadence, including the second native movement range that the previous selector missed.
- Death now plays an existing shared SC2 falling animation before the corpse. Both Ranger and ordinary Archer displayed all 24 death poses in the real native lifecycle. No ragdoll was created.
- Steel clashes now work for Ranger–Swordsman and Ranger–Ranger, including fresh editor combat. Actual native swish145 and both steel65/66 sound records were verified. Original Ranger voices and native bow/arrow effects remain in place.

## Preserved requests

Ranger and Ranger Barracks remain separate persistent variants alongside all original troops and buildings, with the compact custom editor/building/recruitment panels and an animation-frame icon. Map/game save and reload retain their exact identities and recruitment origin.

Recruitment still requires 24 gold, one bow, one sword and a peasant. The tested default balance is 15,000 HP versus Archer10,000, four times Archer melee damage and approximately90% of Archer movement speed. Bow damage/range/cadence remain native. The private voice pack contains65 original English Ranger clips. Your Tweaker project/configuration was not edited.

## Review material

![Native Swordsman and final Ranger, neutral/red/blue/yellow](output/ultra-cloth-review/swordsman-ultra-cloth20-team-strip.png)

The comparison's representative color/mask pixels exactly match the final installed export. White cloth is much closer to native Swordsman than the rejected yellow/soft version, although the darkest folds remain lighter. The full export's maximum fully-white body area is2.08% in an elevated volley pose; highlights were inspected and are not claimed universally unclipped.

- [Primary melee — slowed frame review](output/ranger-final-animation-review/melee_smooth_primary_d00_neutral.gif)
- [Alternate melee — slowed frame review](output/ranger-final-animation-review/melee_smooth_alternate_d03_neutral.gif)
- [Walking — slowed frame review](output/ranger-final-animation-review/walk_smooth_d00_neutral.gif)
- [Death — slowed frame review](output/ranger-final-animation-review/death_native_d00_neutral.gif)
- [Team colors across facings](output/ranger-final-facing-review/team-colors.png)

GIFs show100ms per sample for inspection; they are not recordings or measurements of gameplay timing. They keep a fixed world anchor and scale.

## Evidence and limits

[Final gameplay result](output/headless-tests/20260921-014818-result.json) passed recruitment/payment, balance, original voices, actual save/load, all four melee sound pairings,24+24 melee poses,16 gait poses with real travel, and24+24 death poses through both corpses.

[Final-art editor result](output/headless-tests/20260921-014457-result.json) passed96 Ranger and96 ordinary sprite cases,144 palette/transparency cases with eight native colors, fresh-editor steel sounds, building coexistence/deletion and map save/reload. Subsequent source changes were confined to the gameplay motion test's camera/path setup.

[Atlas checks](output/ranger-atlas-final/validation.json), [color/shadow checks](output/ranger-final-frames/colour-validation.json), [installed hashes](output/overnight-installed-manifest.json) and [complete request tracker](WORK_TRACKER.md) preserve the details. Earlier assets/runtime are backed up in `output/pre-overnight-install`.

Your visual judgment and audible mix still need normal gameplay review. The tests were silent and windowless. This remains a singleplayer prototype using exact Archer/Stone Barracks carrier identities, not extended native enum tables. Ranger Barracks retains Stone Barracks artwork; crouching, height-fall and some rare actions use documented approximations. Unverified normal maps were not used. Any future new ragdoll still requires your approval.
