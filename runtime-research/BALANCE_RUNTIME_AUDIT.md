# Ranger per-instance balance audit

Source target: installed native DLL SHA256 `FBCB93195FC7EFCA9BDAC5204852EFDD76F9818F59A6711750D77C9CEF2831E2`, Script Extender 1.44. The implementation audit and the separate native gameplay evidence are distinguished below.

`RangerUnitBalanceRuntime.cs` applies the policy in `ui-research/RangerBalancePolicy.cs`. Only a live Archer whose exact native global identity is recorded as a Ranger is eligible. Native IDs are one-based while `GetUnitsAsSpan()` is zero-based; the loop explicitly uses `id = index + 1` before checking identity. Ordinary Archer type tables are never changed by this helper. Multiplayer falls through unchanged.

## Health and persistence

The first application multiplies that unit's own maximum health by 3/2 and scales its current health proportionally. A wounded unit remains wounded. A separate `RangerPrototype.balance` ModSaveData record stores the application by global identity; loading that record never reapplies the multiplier or heals the unit. Existing unit/building identity serialization remains unchanged.

Native creation/transition function `19A240` initializes current/max health at unit-manager offsets `A20/A24`. The health display does not need the global Archer maximum: native melee `199110` and native damage `192400` calculate the health percentage from each unit's current `A20` divided by its own maximum `A24`, then update percentage `92C` and display frame `690`. Proportional application preserves the previous percentage apart from rounding.

## Melee

**Current update installed and accepted:** `RangerMeleeDamageRuntime` owns a managed hook on the installed extender's melee dispatcher, resolving exact Ranger default damage from the live Swordsman-to-defender entry before the extender publishes its mutable Pre event. This allows Tweaker's multiplier to operate once regardless of subscriber ordering. Positive explicit damage, ordinary units and multiplayer fall through unchanged. Native player modifiers and death handling remain in the original call. Nonpositive Swordsman rows are blocked with a diagnostic rather than silently resolving the Archer fallback; downstream zero-row event semantics are explicitly unsupported. Release compilation passed. Gameplay `20260921-144150` measured actual HP-loss equality against a real same-owner Swordsman for Archer/Swordsman/Pikeman, live/changed137/153/169 rows, downstream x1.75 exactly once, explicit23 and nonpositive protection. Natural native state106 logs independently show target-specific50/100 inputs before SE Pre. Editor `20260921-144341` passed. See RANGER_STATS.md and output/swordsman-melee-update-status.json.

The remaining paragraphs in this section and the recorded runs below describe the previous installed x4 policy.

SE's `OnUnitTakeMeleeDamage.Pre` receives the original input, which can be zero; it is not a callback after default damage has been resolved. Native `199110` resolves any nonpositive input from the attacker/defender matrix at RVA `323230`, then applies player modifiers through `180560`, health loss and normal death processing.

For a Ranger attacker, the helper resolves that same live matrix through `GetMeleeDamageFromTo(ARCHER, victimType)` when the input is nonpositive, multiplies the base value by four, and passes it to the original native function. Explicit positive damage is also multiplied by four. Native player modifiers and death processing remain in their original function. Projectile hooks are untouched. The headless regression should call native `DamageUnitMelee(..., damage: 0)` in both directions and compare actual health loss, then save and reload the wounded units.

## Movement

Native `182B00` advances the unit clock at manager offset `9AC`. A movement attempt becomes eligible when `9AC - 9A8` is greater than the signed sum of active speed `9A2`, speed bonus `916`, and path delay `74C`. It then writes `9A8 = 9AC` and invokes `1855A0`. Lower speed values mean faster movement. The default Archer base speed is read live through the SE API; it is not assumed to be a permanent numeric constant.

`19B260` derives the active speed from the unit's base `9A4` plus terrain/height effects. The helper preserves the active-minus-base difference and varies only that Ranger's base and active delay between adjacent integer tiers. On a flat base interval of two native updates, two extra update delays per nine intervals give `18 / 20 = 90%` of the ordinary movement-attempt rate. Setting the base directly from one to two would instead produce a much larger reduction.

Changes are restricted to native path states 2/4 and Archer FSM movement states 2, 101, 105, 123, 124, 125. Leaving those states removes this helper's extra delay. No position, animation counter, ranged cadence, melee cadence, or global speed table is changed. The doubled walk visual cadence is a separate atlas phase mapping (`phase % 8`).

Metrics count completed native movement-marker intervals and their actual elapsed native unit clocks, alongside the reconstructed baseline interval and inserted delay. The ratio is meaningful evidence of real native update timing; it is not a matched-distance race, and blocked movement attempts can exist. Physical arrival at the exact parent-linked barracks grounds is independently checked by the existing gameplay harness. Terrain and combat transition behavior still warrant broader play testing.

## Sound distinction

Swordsman type 27 uses FSM `1483F0`. Its melee state 106 emits swish SFX 145 at native counter 4 and target-dependent clang 65 or 66 at counter 5. Archer FSM `13F540` melee state 106 emits the target's pain voice via `196D30` at counter 4, but does not emit SFX 148. SFX 148 is an arrow-stab path in projectile damage `192750`; replacing it globally would change bow impact audio. Ranger sword sounds must be emitted with exact Ranger/melee context, independently of the Archer projectile sounds.

## Verified native gameplay result

`output/headless-tests/20260920-234631-result.json` reports a passing genuine singleplayer gameplay run, with detailed observations in the corresponding `-bepinex.log`. This test used native recruitment, live costs, actual movement, native damage, and an actual gameplay `.sav` roundtrip. It did not synthesize the expected health loss or directly place the recruits at their destination.

- The no-sword purchase was rejected without consuming gold, equipment or a peasant. A supplied Ranger then cost exactly 24 gold, one bow and one sword. Ordinary Archer recruitment retained its existing costs and the ordinary type tables stayed unchanged.
- The Ranger had 15000/15000 health while the ordinary Archer retained 10000/10000. The exact Ranger physically traveled into its selected custom barracks' parent-linked grounds, while the ordinary recruit traveled into its own ordinary barracks' grounds.
- At the first completed travel assertion, 163 completed native movement intervals measured a baseline/actual native clock ratio of 0.9006. This verifies the fractional movement delay on that route; it is not a claim that arbitrary terrain, obstruction or combat routes have been compared in a matched-distance race.
- Calling the original native default-damage melee path produced actual health losses of 10 for the ordinary Archer and 40 for the Ranger. The resulting wounded health, Ranger 14990 and Archer 9960, survived later native ticks and the gameplay save/load.
- On reload, the exact globals and classifications, three barracks, ordinary barracks registry, equipment/gold, Ranger origin 30, once-only health record and movement accounting survived. The post-load log reports 14990/15000 health and 183 retained movement intervals, ratio 0.9015.

Remaining balance acceptance concerns are broader terrain/formation/combat transition testing and subjective play balance. This test does not validate the timing or appearance of rendered sword animations or the audibility of the new voice and sword sound additions.

The later installed-880-atlas combined run `output/headless-tests/20260921-000107-result.json` passed these balance and save checks again, plus the silent native voice and combat audio audits. Real native Ranger selection queued its exact donor marker; Ranger-only, ordinary-only and mixed selected groups used their correct native speaker, and retaining a queued Ranger marker across ordinary selection still consumed the same donor clip. During natural native melee, Ranger animation counter 4 emitted stock Swordsman swish 145 and counter 5 emitted clash 65. The ordinary Archer entered seven melee animation steps and received no custom effects. The test used `-nosound`: it proves native dispatch/context and managed routing, not audible quality or animation/sound perception.
