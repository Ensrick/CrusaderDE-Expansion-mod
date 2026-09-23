# Hobilar balance candidate (research only)

**Status:** no combat or cost change is installed. `UNIT-05f` follows the isolated world-scale QA
(`UNIT-05h`). The current 0.8.12 Hobilar charges a provisional 30 gold and still inherits Knight
health, armour and damage. All numbers below are a testable starting point, not final balance.

The user's target is 15 gold, one spear, one leather armour and one real Stables horse; Knight
movement speed; roughly Bedouin Camel Lancer attack strength; a little more durability; and a
close 1v1 win against a Maceman through staying power. Current local
`CrusaderDETweaker_Units.toml` has Maceman 15,000 base HP, 20 gold + mace + leather (lines 181–186),
Knight 20,000 base HP, 40 gold + sword + heavy armour + horse (197–205), and Camel Lancer 12,000
base HP, 50 gold (425–429). These are the author's current configuration, **not universal vanilla
DE defaults**. The current global `UnitHealthMultiplier = 5` is in
`CrusaderDETweaker_GlobalMultipliers.cfg` line 35.

| Proposed Hobilar rule | Reason and provisional value |
| --- | --- |
| Cost | **15 gold + one spear + one leather armour + one Stables horse.** Keep the existing native horse receipt and exact `sh2:hobilar` identity. |
| Speed | Keep the Knight carrier's native movement and run bonus. |
| Health | **14,000 base**, applied once per exact Hobilar instance. Under the user's current 5× multiplier this should be **70,000 in-game**, versus a 75,000 Maceman. Do not hard-code 14,000 final HP after the global multiplier. |
| Outgoing melee | Use the live Camel Lancer attacker column for each defender. In the current melee matrix this is **70 against a Maceman**, far below the inherited Knight's **240**. |
| Incoming melee | Use the live Camel Lancer defender row except Maceman-to-Hobilar **60** in the current configuration, instead of the Camel Lancer's 75. This is a narrow armour benefit, not Knight armour. |
| Incoming ranged | Remap from Knight to Camel Lancer-like resistance for the exact Hobilar. Current arrow damage is **150** to Knight versus **1,250** to Camel Lancer; leaving Knight projectile armour would make the unit far too strong. Preserve global Tweaker modifiers and prove hook order. |

At equal attack cadence with the current matrix, the Hobilar needs
`ceil(15,000 / 70) = 215` hits to defeat a Maceman. A Maceman needs
`ceil(14,000 / 60) = 234` hits to defeat the Hobilar. If each lands 215 swings, the Hobilar has
about **1,100 base HP** left. Actual animation cadence, target acquisition, first strike and the
author's 5× health setting must be tested in a natural headless duel before fixing these numbers.

The installed Stable costs 400 gold + 20 wood and holds four horses
(`CrusaderDETweaker_Structures.toml` lines 192–195; gameplay setting `StablesHorsesCap = 4`).
That is 100 gold and five wood of **initial capital per occupied slot**, not an extra recurring
purchase price: the infrastructure remains and horses regenerate. Four first-wave Hobilars would
need 460 gold plus four spears and four leather armour. Replacements later cost the marginal 15
gold plus equipment, a peasant and horse waiting time. Check that economy before a separate
Stable-price change.

Implementation should extend the existing exact-ID balance and single managed melee dispatcher
(`runtime-research/RangerUnitBalanceRuntime.cs`, `RangerMeleeDamageRuntime.cs`), preserving ordinary
Knights. The Script Extender's mutable `OnUnitTakeProjectileDamageEx` can potentially remap
projectile damage, but its order against Tweaker's ranged handler must be proven. Do not alter the
carrier's native class: its animation, death and horse logic may depend on it.

`UNIT-05g` tracks a later optional charge bonus. No local donor-help or DE API evidence showed a
Hobilar-specific charge rule in Stronghold 2. Treat any first-hit bonus after sustained movement
as a new adapted mechanic, with distance/cooldown and save/load isolation tests, not as a proven
port of the donor's statistics.
