# Ranger stats and Swordsman melee update

The user approved the Ranger's appearance and behavior on 2026-09-21. Art, lighting, camera, body scale, shadows and animation timing are retained. The requested change replaces the old four-times-Archer melee policy with the live Swordsman damage row against each defender.

The new runtime is installed. Release build passed with zero warnings/errors; silent gameplay acceptance `20260921-144150` and editor acceptance `20260921-144341` both passed after the user's game had closed. The native-damage audit measured equal HP loss against a real same-owner Swordsman for Archer/Swordsman/Pikeman targets, changed live rows, a downstream multiplier, explicit inputs and nonpositive fallback protection. Natural combat also logged the Swordsman row being resolved in native melee state106. Approved atlas and icon hashes remain unchanged.

## Unit stats

All HP and damage values are raw engine units, not normalized UI bars.

| Property | Ranger | Unmodified Archer | Unmodified Swordsman |
|---|---:|---:|---:|
| Gold | 24 | 12 | 40 |
| Equipment | 1 bow + 1 sword | 1 bow | 1 sword + 1 metal armour |
| Peasants | 1 | 1 | 1 |
| Base maximum HP | 15,000 | 10,000 | 25,000 |
| Movement | 90% of live Archer movement rate | Archer movement | Slower native Swordsman movement |
| Bow range | 54 native tiles, with Archer terrain/LOS rules | Same | None |
| Bow firing rate | Native Archer schedule | Native Archer schedule | None |
| Incoming damage classification | Archer | Archer | Swordsman |

Ranger maximum health is 1.5 times that individual unit's maximum at first balance application. Current health scales proportionally, preserving wounds; the saved balance record prevents repeated multiplication on load. The user's current log records six editor Rangers changing from 50,000 to 75,000 HP, consistent with the configured five-times health setting. Earlier recruited test units had 15,000 HP: creation/transition paths and other-mod timing matter, so a disk multiplier alone does not prove every saved or newly recruited unit's maximum.

## Outgoing damage

The current configured column below is a read-only snapshot of the installed Tweaker damage matrices. Runtime player/global modifiers can further change actual loss.

| Target | Arrow: vanilla | Arrow: configured | Previous Ranger melee | New Swordsman-based melee |
|---|---:|---:|---:|---:|
| Archer / Ranger | 2,000 | 650 | 40 | 100 |
| Crossbowman | 1,500 | 500 | 40 | 100 |
| Spearman | 3,500 | 2,500 | 40 | 100 |
| Pikeman | 1,000 | 1,000 | 40 | 100 |
| Maceman | 1,000 | 1,000 | 40 | 100 |
| Swordsman / Knight | 150 | 150 | 40 | 50 |
| Arabian Archer | 2,000 | 650 | 40 | 100 |
| Slave | 7,000 | 17,000 | 80 | 200 |
| Assassin | 1,500 | 12,000 | 40 | 100 |
| Arabian Swordsman | 300 | 300 | 40 | 100 |
| Eunuch | 600 | 600 | 40 | 150 |

The new melee values are not hardcoded: the Ranger reads the current Swordsman-to-target entry for every default melee application. A later positive matrix change to Swordsman damage therefore also changes Ranger damage against that target. These are native damage applications, not damage per visible sword swing; native melee damage runs every eligible unit update independently of animation. Simulation speed affects damage per real second. Both Ranger melee animations keep their approved 48-update cycles and complete recovery. Bow damage, firing schedule and projectile effects are unchanged.

This update covers melee against units. Structure attacks use a separate native state and remain Archer behavior: raw ordinary-building / fortified-building / wall damage arguments are 4 / 1 / 2 for the Archer carrier, versus 70 / 6 / 10 for Swordsman, applied at their building-animation cycle ends. Tweaker's separate building-damage modifiers still apply. Those values are not comparable to the per-update unit-damage numbers above, and the Ranger does not yet inherit Swordsman structure damage.

## Defenses

Ranger gains extra HP but retains Archer incoming-damage classification. Swordsman outgoing melee does not grant Swordsman armour.

| Incoming projectile | Ranger/Archer vanilla damage taken | Current configured damage taken | Swordsman damage taken |
|---|---:|---:|---:|
| Arrow | 2,000 | 650 | 150 |
| Bolt | 15,000 | 2,500 | 2,200 |
| Sling | 1,000 | 350 | 150 |
| Javelin | 4,000 | 1,350 | 200 |

There is no single armour percentage: melee and projectile tables encode different resistance for each target. Fire table values are 100 for Archer/Ranger and Swordsman before other modifiers; the current fire multiplier is two.

## Integration and verification

The old Ranger event subscriber multiplied the Archer damage by four. The new helper resolves default damage before Script Extender publishes its shared melee event, allowing Tweaker's ordinary multiplier to apply once. Explicit positive scripted damage remains explicit, and ordinary units, native player bonuses, health/death handling and cancellation keep their existing paths. No native Archer table is changed.

A nonpositive Swordsman matrix entry is an explicit edge-case limitation: native and SE use nonpositive input to request a carrier-table lookup. The helper blocks that Ranger hit with a diagnostic rather than accidentally falling back to Archer damage. It does not publish downstream damage events for that blocked hit, so exotic zero-row modifier semantics are not claimed equivalent. Normal combat Swordsman rows in the installed matrix are positive.

Native reference: CrusaderDE.dll SHA256 FBCB93195FC7EFCA9BDAC5204852EFDD76F9818F59A6711750D77C9CEF2831E2. Sources: `ui-research/RangerBalancePolicy.cs`, `runtime-research/RangerUnitBalanceRuntime.cs`, `runtime-research/RangerMeleeDamageRuntime.cs`, the installed Tweaker melee/ranged CSVs, native HP/speed/melee/projectile arrays, and native range routine 19B630. The previous runtime is backed up in `output/pre-swordsman-melee-install`.
