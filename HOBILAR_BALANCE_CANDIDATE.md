# Hobilar balance candidate (research only)

**Latest user design, 2026-09-23:** **15 gold + one spear + one leather armour; no Stable or
horse-slot requirement.** The Hobilar spawns mounted. Give him a little **more health than a
Maceman** and just a little **more melee damage than a Spearman**, at Knight movement speed.
This supersedes the earlier Camel-Lancer-damage and narrow-Maceman-win proposal. No combat or
cost change is installed: 0.8.12 still charges 30 gold, consumes a Stables horse and inherits
Knight health, armour and damage. `UNIT-05f` is a later single-change QA build, after the idle
spear and attack are addressed.

The author's **current local Tweaker configuration**, not universal vanilla DE, has Spearman
10,000 base HP/8 gold + spear, Maceman 15,000 base HP/20 gold + mace + leather, Knight 20,000
base HP/40 gold + sword + heavy armour + horse, and Camel Lancer 12,000 base HP/50 gold
(`CrusaderDETweaker_Units.toml`). The live melee matrix gives Spearman **20** against a Maceman.
The current global `UnitHealthMultiplier = 5` is in
`CrusaderDETweaker_GlobalMultipliers.cfg` line 35.

| Proposed Hobilar rule | Reason and provisional value |
| --- | --- |
| Cost | **15 gold + one spear + one leather armour**, no Stable and no horse slot/receipt. Keep exact `sh2:hobilar` identity. |
| Speed | Keep the Knight carrier's native movement and run bonus. |
| Health | Provisional **16,000 base**, 6.7% over current Maceman 15,000. Under the author's current 5× multiplier this should be **80,000 in-game** versus 75,000 Maceman. Apply once per exact Hobilar after global scaling; do not hard-code 16,000 final HP. |
| Outgoing melee | Start at about **1.15× the live Spearman attacker column** for each defender, preserving zero entries and testing integer rounding. Current Spearman→Maceman is 20, so Hobilar→Maceman would be about **23**, versus inherited Knight **240**. |
| Incoming melee/ranged | A leather-armoured light cavalry unit must not retain Knight-class damage resistance. Start from the live Maceman/leather incoming rows, then test natural combat and projectile hook order against Tweaker. The user's explicit target is health above Maceman, not a promise of Knight-like armour. |

At equal attack cadence, a 23-damage Hobilar would need `ceil(15,000/23) = 653` hits against
the current Maceman, while a 75-damage Maceman would need `ceil(16,000/75) = 214` hits if the
Hobilar uses the current Maceman/leather incoming value. That illustrative mismatch shows the old
"barely beats a Maceman" goal is **not compatible** with the user's latest low-damage target;
it is no longer an acceptance criterion. Actual Spearman-style damage, attack cadence, armour
row and 5× health interaction must be measured in natural combat before freezing numbers.

Without a Stable, four first-wave Hobilars cost **60 gold plus four spears and four leather
armour**. The previous design needed a 400-gold/20-wood Stable and four horse slots (460 gold
plus equipment initially). This is a substantial economic change intentionally authorized by
the user; the high mobility and low melee damage need real-game balance QA.

Implementation should extend the existing exact-ID balance and single managed melee dispatcher
(`runtime-research/RangerUnitBalanceRuntime.cs`, `RangerMeleeDamageRuntime.cs`), preserving ordinary
Knights. Recruitment currently sets `_SE_REQUIRE_HORSE` in equipment slot four
(`NativeHobilarRecruitment.cs`) and the contract and UI require/show it
(`HobilarRecruitmentContract.cs`, `HobilarUiPolicy.cs`, `RangerHudAdapter.cs`). All must change
together. The **Tweaker StableTracking auto-link** also links any Knight carrier after a type
transition if Knight `RequiresHorse=true` (`ConfigLoader.cs:149`, `StableTracking.cs:86` in
`crusader-de-tweaker`); add an exact-Hobilar exemption/provider callback there so an available
Stable cannot silently consume a slot. Prove recruitment both with **no Stable** and **with a
Stable present**, while ordinary Knights still require horses. The Script Extender's mutable
`OnUnitTakeProjectileDamageEx` can remap incoming ranged damage, but order against Tweaker's
handler must be proven. Do not change the native carrier class solely for balance.

`UNIT-05g` tracks a later optional charge bonus. No local donor-help or DE API evidence showed a
Hobilar-specific charge rule in Stronghold 2. Treat any first-hit bonus after sustained movement
as a new adapted mechanic, with distance/cooldown and save/load isolation tests, not as a proven
port of the donor's statistics.
