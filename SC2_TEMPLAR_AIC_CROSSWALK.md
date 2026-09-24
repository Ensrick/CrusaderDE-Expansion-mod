# SC2 Templar personality to Crusader DE AIC: first-pass crosswalk

Status: **offline design evidence**, 2026-09-24. No `.lordjson`, `.baic`,
AI package, castle or custom troop policy from this note has been installed or
tested. This complements `AI_LORD_CASTLE_PORT_HANDOFF.md` and
`SC2_TEMPLAR_LORD_DONOR_INVENTORY.md`; it is deliberately separate from the
one-issue-at-a-time unit QA loop.

## Reproduce the source reading

The user's installed Crusader 2 `assets/assets.v` was decoded as an
XOR-`0x55` ZIP into the git-ignored `output/shc2-assets.zip`. Run
`py -3.13 scripts/inspect-shc2-lord-ai.py --lord Templar` to print a normalized
JSON summary of its `definitions/ai.xml` entry. The script reads only and does
not export XML. The decoded archive SHA-256 is
`2da6d66f1d52a90c0e8050ce81a0bb5a84ab90b2cbcbb1085893b06141f91864`.
The source entry has code `TE`, Crusader faction, `TheTemplar` entity and five
castle names. The field names below are taken from that entry, not guessed
from the character's appearance.

The target is the Script Extender's `SHCDESE.AICDecoder` public `.lordjson`
format (`{"lord": {...}}`), which round-trips to native 1508-byte `.baic`.
`src/SHCDESE.AICDecoder/src/SHCDESE.AICDecoder/PublicAIC.cs` and
`src/SHCDESE.BepInEx/Interop/InternalAIC.cs` in the local SE checkout define
the fields. `AI_LORDS.md` traces the native readers and roles. Both
Crusader 2 and DE field names can look similar while using different units,
timers or AI states: **do not copy numbers merely because names match**.

## Actual Crusader 2 behavior

| Source area | Templar entry | DE intent |
| --- | --- | --- |
| Economy | Religion on, ale off; build rate `9`, rebuild delay `16`, gold reserve `200`; 32 ordered building preferences and 15 limits. | Religious, bread-based, metal-armoured Crusader economy; retain money for recruitment. |
| Production | Up to 8 wood camps, 2 quarries, 2 iron mines, 4 wheat farms, 7 bakeries, 2 artillator workshops, 3 blacksmiths, 5 armourers; church and candle workshops. | Produce swords, crossbows and armour before buying shortages. |
| Trade | 23 item-specific buy/sell thresholds. Buys armour below `5`, crossbows below `4`, swords below `3`, maces below `1`; buys bread below `30`. | Maintain stock for expensive heavy troops. |
| Training | Initial fast period `60`, normal interval `3`, fast interval `1`. | Ramp up troops early; exact clock conversion unknown. |
| Defense | `melee_defense`: Swordsman, max 12. `missile_defense`: Crossbowman, max 150. `response_force`: Swordsman/Crossbowman, max 18. | Crossbows on ranged posts, swords near the keep, mobile mixed response. |
| Raids | First `harass` class: Swordsman, max 60, up to 2 clans; second `harass2`: Swordsman/Crossbowman, max 80, up to 2 clans. Both frequency `240`, but activate at different times (`90` and `300`). | Early melee raid, later mixed raid. |
| Siege | Group weighting 4 Swordsmen : 1 Knight : 2 Crossbowmen, max 80. `siege_params`: min 6, max 60, increment 6. Machine list weights 8 Catapults : 2 Warwolf Catapults. | Heavy infantry assault with Knight support and crossbow cover. |
| Starting army | Level 0: 3 Swordsmen + 3 Crossbowmen. Level 1: 6 + 6. Level 2: 8 Swordsmen + 2 Knights + 10 Crossbowmen. | Keep source presets for design reference; source level is not proven equivalent to DE game mode. |

The original castle plans and DE AIV are a separate translation. The source
`building_types` order is a strategic preference list, not the turn-by-turn
castle XML; neither can simply be renamed to `.aivjson`.

## Field-level target map

Here `direct` means the DE field represents the same *kind* of choice, not
that the raw SC2 value has the same scale. `Approximate` requires a conscious
design choice and headless behavior proof.

| SC2 source | Candidate DE `.lordjson` fields | Fidelity and action |
| --- | --- | --- |
| `uses_religion=true`, `uses_ale=false` | `use_of_religion=1`, `use_of_ale=0` | Direct policy flags; still verify the custom lord's actual economy in DE. |
| `treasury.base_gold_reserves=200` | `base_gold_reserves` | Direct concept; `AI_LORDS.md` shows DE stops ordinary recruiting at or below this gold reserve. Start from the DE baseline value and test whether 200 gives the desired cadence. |
| `build_timing.build_rate=9`, `rebuild_delay=16` | `build_rate`, `crushed_building_delay` | Approximate: both engines pace construction differently. Tune against observed castle build times. |
| Wood/quarry/iron/wheat limits | `max_woodcutters`, `max_quarries`, `max_mines`, `max_farms` | Partial: categories and worker/building counts differ. Validate actual DE build limits; source hovel, well, mill, bakery, church, chandler, ox, artillator, blacksmith and armourer caps have no one-to-one AIC field. Some belong in AIV layout or a runtime planner. |
| Source swords/crossbows/armour workshops | `blacksmiths_make=22` (swords), `fletchers_make=18` (crossbows) | Direct product choices in DE (`eGoods` IDs); workshop count/order belongs in AIV. Metal-armour production has no analogous `*_make` selector in `PublicAIC`; use the DE baseline's armourer behavior. |
| Item-specific trade thresholds | `buy_weapons`, `buy_bread_at`, `buy_food_amount`, `trade_*_at`, `sell_all` | Partial. DE `buy_weapons` is the **quantity** ordered when a native troop purchase reports a missing good, not SC2's per-item low-stock threshold. Candles are absent from DE `eGoods`; do not map them to another commodity. Leave unrepresented thresholds at baseline or add a separate, tested policy. |
| `troop_params` fast/normal intervals | `troop_production_rate[3]` | Approximate only. DE fields gate recruit batches by scheduler visits, not SC2 time values. Tune through headless counts. |
| `missile_defense` Crossbowmen; `melee_defense` Swordsmen | `defensive_troops[8]`, `defensive_trigger_level`, `defense_patrol_trigger_level`, `bodyguard_number/type`, `economy_protection_number/type` | DE has one cyclical defense roster for wall posts **and** patrols. Put Crossbowmen in that roster first; use a Swordsman bodyguard/guard only as an approximation for the separate 12-unit SC2 melee group. Position needs suitable AIV defense markers. No automatic preservation of SC2's separate `max_troops`/`assign_percent` values. |
| `response_force` mixed Swordsmen/Crossbowmen | `economy_protection_*`, `defense_patrols`, `move_mobile_defenders`, `max_mobile_groups` | Approximate; each DE economy guard has one native type. A truly mixed, independently activated 18-unit force would need a separate policy/hook. |
| Two `harass` classes | `harrasment_troops[8]`, `harrasment_trigger_level/_variance`, `harrass_delay` | One DE raid roster and one trigger/delay set. A static baseline can choose Swordsmen or a Sword/Crossbow mix. The SC2 early/late phase requires a timed AIC edit with proper map-start/map-end restoration, if it is important after basic port. Do not force SC2 `90/300/240` into DE fields. |
| Main `siege` group | `siege_wall_troops[24]`, `siege_wall_amount/_tribes`, `siege_cover_troop/_amount/_tribes`, `siege_trigger_level/_variance`, `siege_max_troops`, `siege_normal_wave_multiplier`, `siege_high_gold_wave_multiplier` | The native DE IDs are Swordsman `27`, Crossbowman `23`, Knight `28`. A pilot can place Sword/Knight in wall assault and Crossbowmen in cover; the SC2 4:1:2 list does not dictate this split. Calibrate wave size: SC2's group cap 80 and siege cap 60 have different scopes, so neither is a verified DE `siege_max_troops` value. |
| Catapult/Warwolf machine weighting | `siege_machines[8]`, `siege_eng_amount` | DE Catapult is native type `39`; no verified DE Warwolf equivalent. Substitute DE Trebuchet `40` only as an explicit design choice, after checking purchase/placement. Source machine ratio and fractional `siege_equipment.initial/increment` do not map to DE integer counts. |
| `starting_troops_settings` levels 0/1/2 | `starting_troops_normal/deathmatch/crusader[28]` | Both contain startup rosters, but the three SC2 levels are **not proven** to correspond to the three DE game modes. Preserve level rosters as reference and choose DE mode rosters after mode-specific tests. |
| Target priorities `HUMAN,CLOSEST` and raid priorities `RANDOM,CLOSEST,WEAKEST` | `who_to_pick_on`, `use_improved_sieging` | No proven priority-order equivalence; do not copy enum/bitmask values. |
| Village capture and emergency forces | None proved in `PublicAIC` | Separate SC2 mechanics. Could require runtime AI logic or omission with a clear behavior change. |
| Source `mood`, `goods_cost_multipliers`, `extra_gold_multiplier` | None proved in `PublicAIC` | Keep as personality/balance notes; a direct translation would invent DE behavior. |

The named *new* Templar Knight variant is not an AIC unit ID. AIC only names
native Swordsman/Knight/etc. For later custom-unit waves, use the exact-ID,
cost-correct **purchase-level variant policy** in `AI_LORDS.md`: choose a
configured fraction of the Templar lord's native Knight purchases, let the
native AI assign its defense/raid/siege role, and verify the resulting global
unit ID and tribe order. The mounted/dismounted ability is a separate unit
mechanic; it cannot be encoded in `siege_wall_troops`. The same mechanism can
add Ranger/Hobilar/Men-at-Arms to existing lord waves without replacing all
native troops.

## First implementation proof for Claude

1. Export one native DE AIC baseline to `.lordjson` using the SE decoder.
   Use a swords/crossbows lord such as Wolf as a *starting template*, then
   change only the fields actually mapped above. Retain the exported unknown
   and reserved values. Do not author a complete AIC from an empty object.
2. Package one custom Templar lord with that AIC and a validated **tiny**
   castle AIV, following `AI_LORD_CASTLE_PORT_HANDOFF.md`. Record the actual
   `SK_Xn` slot at map start and confirm the matching AIC/AIV was loaded.
3. In a headless singleplayer match, count produced Swordsmen, Crossbowmen,
   Knights, their equipment costs, wall/guard placement, raid tribes, first
   siege wave and machine purchases. Compare to the intended mix, not to raw
   SC2 timings. Prove save/load and a second match without stale AIC edits.
4. Add one configured custom Knight purchase conversion only after the native
   lord baseline works. Assert exact global ID, correct equipment/gold and
   its native tribe/attack order. This is the first proof that a ported lord
   can use the mod's custom units in waves and defense.

No visible game launch or installation is needed to use this handoff. The
author's later in-game QA remains the visual acceptance gate.
