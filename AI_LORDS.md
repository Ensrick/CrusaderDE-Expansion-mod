# AI lords: configuration, controls and modded-unit integration

Research and design (2026-09-24). **Status:** design A (section 3.4) is built in 0.8.54, off by
default under `[AI]` in the cfg: `runtime/AiCarrierConversionRuntime.cs` (the 0x190CA0 detour, AI-05/06/09),
`runtime/AiRosterEdits.cs` (AI-08), `runtime/AiVariantPolicy.cs` + `AiVariantConfig.cs` (shares, cycles,
parsing); issues AI-05..AI-12 in `ISSUES.md`; how to enable in `QA_PLAN.md`. Scope: the author's question
"Can you modify how many archers and things the AI puts in their castles and what units they
produce and send in attack waves? How much they store/buy for units?", plus AI-02 / MVP-04
(AI lords hiring Rangers and Hobilars).

**Evidence base.** Installed `CrusaderDE.dll` SHA-256 `FBCB9319...2831E2` (verified this session
with `sha256sum`), which is exactly the Serpens66 semantic baseline
`vendor/runtime-research/Serpens66/_inspect/CrusaderDE-Native-Baseline/sem/FBCB9319/`. All RVAs below
are for that hash. "Decomp" means `.../sem/FBCB9319/exports/semantic-decompiled-functions.c`.
SE means `vendor/runtime-research/SHCDESE-2.8.0/src`. Native function names `FUN_...` are Ghidra
candidates, not Firefly symbols. Anything not traced to a reader is marked **[unverified]**.

## 0. Short answer

Yes, all of it is data the game reads live, per lord, from one native table:

| Question | Controlled by (AIC field) | Editable |
|---|---|---|
| How many troops man the castle | `defensive_trigger_level` (walls) and `defense_patrol_trigger_level` (walls + outer patrols) | runtime and file |
| Which troops man the castle | `defensive_troops1..8` (cycled) | runtime and file |
| Where they stand | the lord's AIV defensive positions, chosen per native unit type | AIV file (`AIV/<LORD>_<n>.aivjson`) |
| What attack waves contain | `siege_wall_troops1..24` + `siege_*_troop/_amount/_tribes` groups + engineers/ladders/tunnels/machines | runtime and file |
| Wave size and growth | `siege_trigger_level`, `siege_trigger_variance`, `siege_normal_wave_multiplier`, `siege_high_gold_wave_multiplier`, `siege_max_troops` | runtime and file |
| Raids | `harrasment_trigger_level/_variance`, `harrasment_troops1..8`, `harrasment_machines1..8` | runtime and file |
| Recruit speed | `troop_production_rate1..3` | runtime and file |
| Which weapons they make | `blacksmiths_make`, `fletchers_make`, `poleturners_make` | runtime and file |
| How much they buy when short | `buy_weapons` | runtime and file |
| Gold kept back | `base_gold_reserves` | runtime and file |

For the Ranger/Hobilar, the recommended design is **purchase-level conversion**: when an AI lord's
own recruit loop buys a native Archer (or Knight), a per-lord policy may turn that single purchase
into a Ranger (or Hobilar) by running the native purchase with the variant's price table, exactly
the way the player's Barracks card already does. The AI then assigns, places and sends that unit
with its native logic. Where a lord's roster has no carrier (Bullseye has no Archers), a per-lord
AIC roster edit adds one. The staged MVP-04 addon should be retired, not activated. Section 3 has
the reasoning and risks, section 4 the issues.

## 1. Where DE's AI lord configuration lives

### 1.1 Vanilla lords: compiled constants in `CrusaderDE.dll`, not files

There are no vanilla `.lordjson` files in the install. The 29 vanilla AICs are **code**:

- `FUN_180001320` (RVA `0x1320`) is a static initialiser (`atexit` pattern) that calls
  `FUN_180028610(&DAT_18404c950)`, which calls `FUN_180036270` (RVA `0x36270`). Decomp lines 273-282, 23736-23744.
- `FUN_180036270` calls one per-lord writer for slots 1..0x1D, e.g. `FUN_18003ac20(param_1,4)` (Wolf),
  `FUN_180037560(param_1,8)` (Richard), `FUN_180032170(param_1,0x1b)` (Bullseye), `FUN_1800370a0(param_1,1)` (Rat).
  Each writer stores literal ints at `slot * 0x5E4 + offset`. Decomp lines 31730-31765.
- The table is **gAILordManager**, VA `0x18404C950` (RVA `0x404C950`), 0x5E4 bytes per lord,
  indexed by `Enums.AILords` (`SK_NULL=0, SK_RAT=1 ... SK_BAIBARS=29, SK_X1..SK_X8=30..37, SK_TEMP`).
  SE finds it by signature `4D 8D 8E ? ? ? ? BA` inside `DLL_SetExtendedLordConfig`
  (`SE/SHCDESE.BepInEx/GameGlobals/GameGlobalsManager.cs:1045`).
- Because it is filled once at DLL load, **a runtime write persists for the whole game session**
  (every later match) until the game restarts. Any runtime editor must snapshot and restore.

The record layout is `SE/SHCDESE.BepInEx/Interop/InternalAIC.cs` (`Pack=1`, 0x5E4 bytes, offsets in
comments). The public `.lordjson` format is the same fields with arrays collapsed
(`SE/SHCDESE.AICDecoder/src/SHCDESE.AICDecoder/PublicAIC.cs`); values are raw ints, no enums.
Troop fields hold `eChimps` values (`SE/.../Interop/Enums.cs:72`, implicit from 0): Archer 22,
Crossbowman 23, Spearman 24, Pikeman 25, Maceman 26, Swordsman 27, Knight 28, Arabian Bow 70,
Horse Archer 74. Workshop-output fields hold `eGoods` values: bows 17, crossbows 18, spears 19,
pikes 20, maces 21, swords 22.

Readable equivalents of the embedded data exist in
`vendor/runtime-research/Serpens66/Helpers/ActiveAIVDetector/BepInEx/plugins/ActiveAIVDetector_Serp/VanillaAIC/*.lordjson`
(produced by Serpens66's `VanillaAICExporter` from the live table). **Caveat:** its `manifest.json`
names DLL `33aa3345...` (Steam build 24651686), not the installed `FBCB9319`. Wolf and Richard were
spot-checked field by field against the installed writers `FUN_18003ac20` / `FUN_180037560` and match
(DefWalls, DefTotal, patrols, defensive troops, harass, siege trigger/variance, wall troops, cover,
reserve, weapons, wave multipliers, max troops). Other lords' values below come from the export and
are **[unverified against FBCB9319]** until re-exported.

### 1.2 Custom lords: `.lordjson` in `CustomLords`

- Folder: `ConfigSettings.GetUserCustomLordsPath()` = `Application.persistentDataPath + "\CustomLords"`
  (`Serpens66/_inspect/AssemblyCSharp/ConfigSettings.cs:2629`), i.e.
  `%USERPROFILE%\AppData\LocalLow\Firefly Studios\Stronghold Crusader Definitive Edition\CustomLords`.
  On this machine it exists and is **empty**, which is why the earlier search found no lordjson.
  Workshop lords are enumerated too.
- `CustomisationFileManager` parses each `*.lordjson` as `LordRoot.lord` into
  `EngineInterface.AILordConfigTransferData` (decompiled `CustomisationFileManager.cs:690-716`).
- At game start `EngineInterface.setCustomLordConfig` calls `DLL_SetExtendedLordConfig(data, playerID)`
  (RVA `0x87350`, decomp line 78845). It copies 0x5E4 bytes into slot `playerID + 0x1D`
  (**SK_X1..SK_X8 are per player seat**), writes the player's previous lord id into
  `+0x4 opponent_type_for_speech` and `+0x450 extendedLordParent`, and re-points the player to that
  SK_X slot. So `GetAILord(player)` returns `SK_Xn` for a custom lord, and `extendedLordParent`
  recovers the base personality.
- SE adds package metadata (`info.json`, `lordmeta.json`, optional `init.lua`) via
  `GameAIManagerAPI` (`SE/.../API/GameAIManagerAPI.cs`, class remarks).
- Serpens66's ExtendedData defines the **modlord sidecar**: `name.modlord.json` beside
  `name.lordjson`, root keyed by mod GUID, read with `ExtendedDataModDataApi.ReadLordNamespace`
  (`Serpens66/Guides/ExtendedData/ModLordData.md`). It only exists for lords that have a lordjson
  on disk, so it cannot carry data for the 29 vanilla lords.

### 1.3 How SE / UCP-style tools edit AICs

| Mechanism | What it does | Source |
|---|---|---|
| `GameAIManagerAPI.Instance.GetAICArray()` | `SimpleNativeArray<InternalAIC>` over gAILordManager; read or write any field of any lord live | `GameAIManagerAPI.cs:93, 737` |
| `SetAICFromBytes(lord, span)` | Overwrite one whole 0x5E4 record | `GameAIManagerAPI.cs:815` |
| `AIC/<SK_LORD>.baic` asset override | When the lord's AIV is loaded, SE's `AIVLoader_GetAIVData` hook looks up `AIC/<lordEnum>.baic` through the asset manager and calls `SetAICFromBytes` | `SE/.../ManagedHooks/AIVLoader_Hooks.cs:28-35` |
| `AIV/<SK_LORD>_<n>.aivjson` override | Replaces that lord's embedded AIV castle plan | same file |
| `DumpEmbeddedAICs()` / AICDecoder CLI | Dump live table to `.baic`; convert `.baic` <-> `.aicjson` <-> `.lordjson` | `GameAIManagerAPI.cs:782`, `AICDecoder/AICConverter.cs` |
| Custom lord package | New personality in an SK_X slot, from `.lordjson` | section 1.2 |

Working precedent for runtime edits: Serpens66 `Testmods/AIAttackTest` writes
`siege_normal_wave_multiplier` / `siege_high_gold_wave_multiplier` per active AI through
`GetAICArray()` at map start and restores only fields it still owns ("cooperative restore",
`src/AIAttackTestRuntime.cs:310-345`). `Serpens66/UCP/UCP-features-AI-attacks-and-recruitment.md:20,42`
records the rules: write after custom-lord processing at map start (not in `OnAIProcessCustomLord`),
change only owned fields, recompute per map, never accumulate across sessions. The HD-era UCP AIC
loader itself is not in this tree; its DE equivalent is the `.baic` override plus `GetAICArray()`.

## 2. The parameters

Offsets are `InternalAIC` offsets. "Reader" is the DE function that consumes the field, where
traced. Values: W = Wolf, B = Bullseye, Ri = Richard, Ra = Rat, F = Frederick, M = Marshal
(export, see caveat 1.1; W and Ri verified). Every field below is **editable at runtime** through
`GetAICArray()` and **by file** through a `.baic` override (vanilla) or the `.lordjson` (custom).
Fields read once (starting troops) only matter before map start.

### 2.1 Castle defenders: how many, which, where

| Field (offset) | Meaning, with reader | W | B | Ri | Ra | F | M |
|---|---|---|---|---|---|---|---|
| `defensive_trigger_level` (0x184) | "DefWalls": wanted castle/wall defenders, AI role 1. Recruit loop `0x40740` compares it when routing a fresh defender. | 80 | 90 | 20 | 20 | 50 | 30 |
| `defense_patrol_trigger_level` (0x174) | "DefTotal": walls + outer patrols; `0x40740` stops defensive recruiting at this count. Scaled x4/3 under one global mode flag set `[meaning unverified]`, x4 while the per-player panic counter is positive. | 100 | 120 | 40 | 30 | 80 | 40 |
| `defense_patrols` (0x178), `defense_patrol_style` (0x17C), `defense_patrol_delay` (0x180) | Number of outer patrol groups (role 4) and their movement/gather behaviour; group picker `0x2BAE0`. Style/delay semantics `[unverified]`. | 4 | 3 | 2 | 1 | 2 | 1 |
| `defensive_troops1..8` (0x188-0x1A4) | Unit types for walls **and** patrols, cycled by a per-player index; a 0 entry wraps to slot 1. Decomp 37331-37345. | Xbow, Xbow, Archer, Archer | Xbow | Archer, Archer, Pike | Spear, Spear, Archer, Archer | Archer, Archer, Xbow | Archer |
| `economy_protection_number/_type` (0x150/0x154) | Separate reactive guard (role 6), `0x40430` "train_economy_protection_troops"; not the patrols. | 8 Arab Bow | 6 Xbow | 6 Archer | 5 Archer | 12 Archer | 4 Archer |
| `bodyguard_number/_type` (0x158/0x15C) | Lord's bodyguard (role 7), `0x40230`. | 6 Pike | 0 Mace | 6 Pike | 6 Spear | 4 Sword | 4 Knight |
| `moat_diggers`, `moat_digger_type` (0x160/0x164) | Moat digging crew, used by `0x40740`/`0x29360`. | 8 Pike | | | | | |
| `move_mobile_defenders`, `max_mobile_groups` (0x114/0x118) | Mobile defence groups `[reader unverified]`. | 4 / 3 | | | | | |
| `buy_defense_machines_at/_delay` (0x11C/0x120), `dog_release_timing`, `dog_points_count` | Defensive machines and war dogs `[reader unverified]`. | 250 / 2 | | | | | |

**Placement.** After a defender is bought, `0x40740` routes it: fewer than DefWalls in the shared
role-1+role-4 counter goes to `FUN_1800291F0` (castle post, role 1), else `FUN_180029430` (patrol,
role 4). Decomp 37472-37480; the known vanilla mis-routing after losses is documented in
`Serpens66/Findings/AIDefensePatrol.md` (fix candidate at RVA `0x40C97`). `0x291F0` gets the post
category from `FUN_18002D760` (RVA `0x2D760`): the index of the unit's **native type** in a 30-entry
table at RVA `0x2CEE00`, read from the DLL this session:
`[0, 30, 41, 61, 40, 77, 22, 23, 24, 25, 26, 27, 28, 71, 72, 73, 70, 74, 75, 76, 0, 0, 78, ...85]`
(Archer = category 6, Knight = 12). Ranged types (mask `0x1845000000000003` over type-22: Archer,
Crossbowman, Arabian Bow, Slinger, Grenadier, Ambusher, Skirmisher) can instead get category 13
when a per-player value is positive `[that value's meaning unverified]`. The categories index
per-player position lists that `0x55xxx` AIV preparation fills from the AIV
("copies miscellaneous defensive positions into per-player data",
`Serpens66/Findings/AICastlePlanner.md:433`).
**Consequence for AI-02:** a Ranger is a native Archer, so it takes Archer posts in every existing
AIV with no layout change; a Hobilar takes Knight posts. AIV edits are only needed to add *more*
posts, which is ordinary AIV authoring (`AIV/<LORD>_<n>.aivjson`).

An idle-unit adopter `FUN_180029520` (RVA `0x29520`, called from the AI scheduler `0x2AE40`) walks
the AI's own units and sends eligible combat units to `0x291F0` (or `0x29360`) while a per-player
counter is positive `[gate semantics unverified]`. It is the only other caller of `0x291F0`.

### 2.2 Recruitment mix, raids and attack waves

AI scheduler `FUN_18002AE40` (RVA `0x2AE40`) visits one AI player per pass and calls, in order,
`0x40430` (economy guard), `0x40230` (bodyguard), `0x40740` (main recruit), ..., `0x29520` (idle
adoption), then on its second rotation the siege state machine `0x3C2E0`. Decomp 25283-25305.
The main recruiter `0x40740` works in three modes (per-player mode 0 defend, 1 harass, 2 siege).

| Field (offset) | Meaning, with reader | W | B | Ri | Ra | F | M |
|---|---|---|---|---|---|---|---|
| `troop_production_rate1..3` (0x168-0x170) | Scheduler visits between recruit batches for the current mode (counter at player+`0xDECC` must reach it). Batch = 1 unit if rate is non-zero, 2 if zero, +1 under the mode flag set, 4 during panic. Decomp 37237-37256. Mapping of index to mode `[unverified]`. | 4,1,4 | 0,1,0 | 1,1,1 | 1,1,1 | 4,1,4 | 1,1,4 |
| `harrasment_trigger_level` (0x1A8), `_variance` (0x1AC) | Raid size target; `FUN_18002CC10` returns per-player value + level (x4/3 under the mode flag set). | 5 / 20 | 8 | 10 | 10 | 4 | 16 |
| `harrasment_troops1..8` (0x1B0) | Raid unit types, cycled like defenders (decomp 37347-37361). | Horse Archer x2 | Xbow, Xbow, Mace | Archer | Spear, Spear, Archer | Knight | Knight |
| `harrasment_machines1..8`, `max_harrasment_machines`, `harrass_delay` | Raid machines, cap, delay `[readers unverified]`. | | | | | | |
| `siege_trigger_level` (0x1F8), `siege_trigger_variance` (0x1FC) | First attack size and its random spread; read by `0x2FEF0`. | 40 +/-15 | 35 +/-15 | 20 +/-5 | 20 +/-10 | 30 +/-4 | 10 +/-20 |
| `siege_normal_wave_multiplier` (0x458), `siege_high_gold_wave_multiplier` (0x45C) | Growth step of each later attack, normal vs rich AI (AIAttackTest classifies rich as gold >= 10001). DE-only fields. | 5 / 7 | 4 / 12 | 5 / 7 | 5 / 7 | 5 / 7 | 5 / 7 |
| `siege_max_troops` (0x454) | Cap on the recruited attack force. DE-only. Observe via `GamePlayerResources.r_AITargetAttackForceSize` (+0x38A0). | 200 | 300 | 200 | 200 | 200 | 200 |
| `siege_troops_before_will_come_to_rescue`, `_on_site_percent`, `_at_home_percent` (0x200-0x208) | Rescue threshold and share of the army sent / kept `[readers unverified]`. | 30, 80, 100 | | | | | |
| `siege_wall_troops1..24` (0x288-0x2E4), `siege_wall_amount` (0x2E8), `siege_wall_tribes` (0x2EC) | Main wave: types cycled by `FUN_18002D120` code 0x14 (decomp 26915-26926) until the count reaches `amount`, split into `tribes` groups (max 8, role 192). | Sword, Pike, Pike; 200; 3 | Xbow x4, Mace x4; 200; 1 | Sword, Pike, Pike; 200; 3 | Spear; 200; 1 | Sword, Sword; 200; 4 | Sword; 200; 2 |
| `siege_cover_troop/_amount/_tribes` (0x268-0x270) | Ranged cover group (role 186, never sent at the Lord). | Xbow 30 x3 | Xbow 10 | Archer 20 | Archer 16 | Archer 30 | Archer 30 |
| `siege_reserve_troop/_amount/_tribes`, `siege_storm_*`, `siege_shock_*` | Reserve (190), storm (15), shock groups. | Sword 5 | Xbow 4; storm Xbow 4 | Sword 4 | | Xbow 10; storm Xbow 20 | |
| `siege_eng_amount`, `siege_ladder_amount`, `siege_tunnel_amount`, `siege_assasin_amount`, `siege_moat_troop/_amount`, `siege_herring_troop/_amount` | Specialist counts; `0x2CE40` chooses uniformly at random (game RNG) among categories still below their amount, `0x2D120` maps category to type (engineer 30, assassin 73, ladderman 29, tunneler 5, else the configured troop). Decomp 26960-27060. | eng 12, moat Pike 20 | eng 8 | eng 16 | 0 | eng 18 | eng 6 |
| `siege_machines1..8` (0x218) | Machines built for the siege (eChimps values: 39 catapult, 40 trebuchet, ...). | 39, 40, 77, 40 | | | | | |
| `chance_of_defensive/harrasment/seiging1..3` (0x12C-0x14C) | Mode weights `[reader unverified]`. | | | | | | |
| `who_to_pick_on` (0x2F0), `use_improved_sieging` (0x2F4) | Target choice; bit 0 Improved Siege, bit 1 Aggressive Siege (`Findings/AIAttacks/LordAttackChecks.md`). | 2 / 0 | | | | | |
| `siege_soften_up_delay`, `siege_victory_delay`, `percent_chance_waiting_for_joint_attack` | Timing `[readers unverified]`. | 12, 5, 50 | | | | | |
| `starting_troops_normal/_deathmatch/_crusader1..28` | Start-of-game army, read once at start. | | | | | | |

Timing not in the AIC: vanilla keeps AIs defence-only for the first 6 months (`6 * 800` ticks), an
immediate at RVA `0x2F2CB` (patched by `Testmods/AIAttackTest`, `AIAttackNativeContract.cs:11`).

### 2.3 Weapons and armour: making, stocking, buying

| Field (offset) | Meaning, with reader | W | B | Ri | Ra | F | M |
|---|---|---|---|---|---|---|---|
| `blacksmiths_make` (0xCC) | `FUN_180031000` (RVA `0x31000`, decomp 29404-29450): 22 = swords, any other value = maces, -999 = alternate via `0xBEC10`. | swords | maces | swords | swords | swords | swords |
| `fletchers_make` (0xD0) | 17 = bows, other = crossbows, -999 = alternate. | xbows | xbows | bows | bows | alternate | bows |
| `poleturners_make` (0xD4) | 19 = spears, other = pikes, -999 = alternate. | pikes | spears | pikes | spears | pikes | spears |
| `buy_weapons` (0x98) | Read only by `FUN_18002C9B0` (RVA `0x2C9B0`, decomp 26563). When a recruit in `0x40740` fails with native reason 2 (missing good, id in the unit manager's next field), the AI writes a market order for **that good** of this quantity (5 in panic). Decomp 37453-37466. `FUN_18003EC90` (RVA `0x3EC90`) later buys queued goods if gold covers `c_game_ai_get_buy_price`. | 4 | 4 | 2 | 2 | 2 | 3 |
| `trade_weapons_at` (0xB8), `trade_minimum` (0xC4), `trade_*_at`, `send_goods_margin`, `pester_for_goods_delay` | Ally goods requests; read in `FUN_18003EE10` (RVA `0x3EE10`). Exact threshold semantics `[unverified]`. | 10 / 5 | 10 | 10 | 20 | 20 | 10 |
| `sell_all1..15` (0xD8-0x110) | Goods the AI sells off (eGoods ids) `[reader unverified]`. | 9,16,19,21 | | | | | |

Relevant to AI-03: a Ranger costs 40 gold + 1 bow + 1 sword by default
(`runtime/RangerModdedUnitSettings.cs:127-129`), a Hobilar 15 gold + 1 spear + 1 leather armour, no
horse (`runtime-research/HobilarRecruitmentContract.cs:16-17`, `NativeHobilarRecruitment.cs:39-41`).
Wolf makes swords but crossbows, Bullseye makes neither bows nor swords, Richard/Rat/Marshal make
both. The `buy_weapons` feedback loop means an AI whose Ranger purchase fails for want of a sword
will queue sword purchases by itself, **provided the failure happens inside the native purchase**.

### 2.4 Gold reserve

| Field (offset) | Meaning, with reader | Values |
|---|---|---|
| `base_gold_reserves` (0xC8) | In the scheduler `0x2AE40` (decomp 25349-25353) the per-player flag `0x18379E744 + p*0x583C` becomes `base_gold_reserves < gold` (gold is `0x18379B2DC + p*0x583C`, the field the AI market buy `0x29650` debits), or 1 unconditionally when another per-player flag is set `[that flag unverified]`. The main recruiter `0x40740` only recruits while this flag is non-zero (decomp 37250), and the market buyer `0x3EC90` tests it too (decomp 36009); several other AI routines also gate on it (decomp 24645, 27983, 37034-37156). So: **the AI stops recruiting when its gold is at or below `base_gold_reserves`.** | 200 for most; Abbot 50 |

## 3. Adding a modded unit to AI recruitment and waves

### 3.1 Native facts the design rests on

1. **One purchase function for everyone.** European recruits go through `c_game_player_buy_eu_mercenary`
   (RVA `0x190CA0`). Its callers are `0x40230` (bodyguard), `0x40430` (economy guard), `0x40740`
   (defenders, raiders, siege troops), and `0xD5250` / `0xD5B40` (the player's MakeTroop chore path,
   `Serpens66/Testmods/VirtualUnitsPrototype/UnitOverrideSystemPlan.md:283-285`). It reads gold and up
   to four goods from type-indexed tables, checks a free peasant, charges, and returns the 1-based
   unit ID. The Ranger and Hobilar already buy through it with their own prices by swapping the
   carrier's live cost tables around the call (`NativeRangerRecruitment.WithRangerCosts`, lines 466-483).
2. **Exact identity inside the purchase.** SE raises `UnitR3EventHooks.OnUnitTransition`
   (`Source = EuropeanBarracks`, Pre) from a context hook inside `0x190CA0`
   (`SE/.../Detours/BulkUnitDetours.cs:767-781`). The project's scope capture already relies on it.
   The unit keeps its ID, owner and GlobalId through the 33-update transformation
   (`sem/FBCB9319/knowledge/RECRUIT_TRANSFORMATION.md`).
3. **Roles are assigned only by the caller.** After `0x40740` gets a unit ID back it assigns the
   role and tribe itself: `0x291F0` walls, `0x29430` patrol, `0x292F0` raid, `0x294B0` siege
   (decomp 37470-37484). A unit bought by anyone else gets none of these (only the gated adopter
   `0x29520` can later pull it into defence).
4. **AI rosters only name native types**, so a variant can only enter through a carrier purchase.

### 3.2 Candidates

| Design | How | Verdict |
|---|---|---|
| **A. Purchase-level conversion** (recommended) | Detour `0x190CA0`. For a configured AI lord, `queryOnly == 0`, carrier type, not the mod's own player purchase: if the per-lord policy wants a variant now, call the trampoline under that variant's cost tables and tag the unit from the transition event; on refusal, retry once with native costs. | Native AI keeps choosing, paying, placing, grouping and attacking. Real price and goods. Missing-good failure feeds the AI's own `buy_weapons` loop. Generic over `UnitVariants` (carrier + cost table + identity). |
| A'. Post-hoc conversion | No hook: tag AI Archer recruits from `OnUnitTransition` and deduct the price difference afterwards. | No new native hook, but the AI never sees the variant's cost, cannot plan for swords, and can overdraw; the VirtualUnits plan rejects post-hoc pricing for the same reason (`UnitOverrideSystemPlan.md`, 4.6 "Verbleibende Grenzen"). Fallback only. |
| B. Hook the recruit decision | Context hooks inside `0x40740` where the type is read from `defensive_troops` / `harrasment_troops` / `0x2D120`. | Still has to end in a carrier purchase plus a "next purchase is a variant" mark, i.e. A with more fragile mid-function hooks in a 1645-byte function. Rejected. |
| C. Extend AIC via the modlord sidecar | Per-AIC variant policy in `name.modlord.json`. | Only for custom lords with a lordjson on disk; vanilla lords have none (1.1). `InternalAIC` must not grow and invented fields in `.baic` are forbidden (`UCP-AI-behavior.md:57`). Good as a **policy source** for custom lords later, not a mechanism. |
| D. MVP-04 addon as staged | Tick timer buys extra Rangers at the AI's `r_EuroMercPostId` Barracks through `NativeRangerRecruitment`, up to `MaxRangers`, with gold reserve and cooldown. | See 3.3. Do not activate. |

### 3.3 MVP-04 against the current framework

`runtime/RangerAiAddon.cs` is careful (schema validation, name-based lord lookup, singleplayer gate,
exact receipts, in-flight counting), but:

- **Army adoption is unproven and structurally unlikely.** Its units are bought outside `0x40740`, so
  no role or tribe is assigned (3.1 fact 3). At best the gated adopter `0x29520` moves some to the
  walls; nothing puts them in raids or siege waves. Its own diagnostic says "native army adoption
  requires separate verification", and no `RANGER_AI_AUDIT_PASS/FAIL` result exists under
  `output/headless-tests/`.
- **Extras, not substitutes.** Role counters (`0x182B00`) do not count role-0 units, so Rangers
  are added on top of DefTotal and siege amounts instead of replacing Archers.
- **Not on the framework.** Hard-wired to the Ranger (`isRanger`, `RangerBalancePolicy`,
  `CHIMP_TYPE_ARCHER`, `NativeRangerRecruitment`); a Hobilar would be a second copy. `UnitVariants`
  (`runtime/UnitVariants.cs`) already carries key, carrier, identity and rally category.
- **Rejects custom lords** (`SK_X*`), while `extendedLordParent` (0x450) would give the base lord.
- **Bullseye**, one of its two default profiles, has no Archer in any roster field (2.1/2.2), so
  it would only ever get idle extras.

Salvage: the JSON validation and profile shape, `IsAllowedPlayer`, the in-flight quota counting,
and the receipt style move into the new policy. Retire the timer purchase path.

### 3.4 Recommended design (A) and its risks

**Components.**

1. `AiVariantPolicy` (data): per lord (`SK_WOLF` ... resolved through `extendedLordParent` for
   `SK_Xn`), per variant key (`shc2:ranger`, `sh2:hobilar`): `Enabled`, `Share` as an integer
   ratio (e.g. 1 of every 3 carrier purchases), `MaxAlive`, `MinimumGoldReserve`, and which callers
   count (defence / raid / siege / bodyguard / economy guard, identified by return address into
   `0x40740` / `0x40230` / `0x40430`). Deterministic counters only, no `System.Random`, so NET-01
   stays possible.
2. `AiCarrierPurchaseHook`: one `X64ManagedFunctionDetour` on `0x190CA0`, fingerprinted with the
   existing hash `8f397249...` over 0x3AA bytes. For an allowed AI player and a registered carrier,
   it asks the policy, runs the trampoline under that variant's cost scope, captures the unit from
   the transition event, validates owner/GlobalId/transform target, and hands it to the variant's
   existing identity registration (`onReserved` path). On refusal it retries once with native costs
   so the AI never loses a recruit to the mod.
3. `AiRosterProfile` (optional data edit): at confirmed map start, for configured lords only, write
   owned AIC fields through `GetAICArray()` (e.g. Bullseye `defensive_troops` slot to Archer,
   `blacksmiths_make` to swords for AI-03), snapshot originals, cooperative restore on map end and
   plugin dispose (AIAttackTest pattern).

**Risks.**

- **Shared entry point.** The project calls `0x190CA0` directly and both recruitment adapters throw if
  its prologue is hooked (`NativeRangerRecruitment.cs:125-131`). They must call the detour's
  trampoline instead and the guard must accept only the mod's own detour. Serpens66's
  `KnightArmorAIBuyFix` also targets `0x190CA0` (`KnightArmorAIBuyFixNativeDefinition.cs:9`); it is
  not installed here, but the hook must fail closed if the entry is foreign-hooked. SE's own
  transition hook is mid-function and does not overlap the entry.
- **Knight carrier.** The Hobilar's stable-free price relies on `cost4 != -1` skipping the horse gate
  (`HobilarRecruitmentContract.cs`). An AI that planned a Knight may have a horse ready that the
  Hobilar then does not use, which is harmless but changes its stable economy. Only Frederick and
  Marshal field Knights natively (raids; Marshal bodyguard).
- **Economy starvation.** A lord that cannot make swords may spam sword buy orders once Ranger
  purchases fail. The retry-with-native-costs rule keeps recruiting going; the Share/MaxAlive caps and
  AI-03 roster edits bound it.
- **Balance shift.** Conversions replace Archers one for one, so army size is unchanged, but a
  Ranger's price differs from an Archer's; waves may form slower.
- **Unverified pieces:** the three `troop_production_rate` mode indices, the ranged post category 13
  gate, and what `0x29520`'s gate means. None of these block design A; a diagnostic phase
  verifies them.
- **Scope rules.** AI code must stay out of GuiOnly builds (installer IL audit), stay singleplayer
  until NET-01, and honour the AI-04 open question on Arabic lords.

## 4. Implementation plan (proposed issues)

Each is one build per the CLAUDE.md loop. Numbers continue the existing AI-01..AI-04. Escalation
note: AI-05 adds a native hook, which the CLAUDE.md model table assigns to Fable.

| ID | Title | Content | Done when |
|---|---|---|---|
| AI-05 | AI purchase diagnostic hook (no behaviour change) | Detour `0x190CA0` in a dev-scope build; log player, lord (and `extendedLordParent`), type, queryOnly, caller (return address mapped to `0x40230/0x40430/0x40740/0xD5250`), result, failure reason/good. Refactor both recruitment adapters to call the trampoline; relax the prologue guard to "mod's own detour only". | Headless AI fixture shows AI Archer purchases attributed to `0x40740` with correct callers; Ranger and Hobilar player recruitment gates still PASS. |
| AI-06 | Ranger conversion at AI purchase | `AiVariantPolicy` + cost-scoped trampoline + exact capture + native-cost retry, Ranger only, profiles for the author's chosen lords (Wolf first; Bullseye after AI-08). Receipt log per conversion. | Headless: an AI Ranger is paid exactly (receipt), carries Ranger identity, and appears as role 1 in a castle tribe; ordinary Archers still recruited. |
| AI-07 | Ranger in raids and siege waves | Enable harass/siege callers in the policy; extend `HeadlessRangerAiAudit` to wait for a siege and record tribe role (192/186/15) and native attack orders on a converted Ranger. | Headless stamp showing a Ranger in a siege tribe receiving an attack order. |
| AI-08 | Per-lord AIC roster profile | Runtime `GetAICArray()` writer with snapshot and cooperative restore; first uses: give Bullseye an Archer carrier slot; set `blacksmiths_make`/`fletchers_make` where AI-03 needs bows and swords. Log before/after per field. | Two consecutive matches in one session show original values restored between them; the edited lord recruits the carrier. |
| AI-09 | Hobilar conversion (Knight carrier) | Same pipeline with Hobilar costs; decide with the author whether Hobilars replace Knights only or also a share of Spearmen purchases via AI-08 roster edits. | Headless receipt: stable-free AI Hobilar with exact identity, horse count unchanged. |
| AI-10 | Retire MVP-04 timer addon | Move validation/profile code into the policy, delete the timer purchase path by rename to `.bak`, update the installer IL audit, mark MVP-04 superseded. | Build and IL audit pass; no timer purchases in logs. |
| AI-11 | Custom-lord policy via modlord sidecar | Read a `RangerPrototype` namespace from `name.modlord.json` for `SK_Xn` lords; fall back to the parent lord's profile. Pairs with AI-01 SC2 lords. | A custom lord with a sidecar converts per its own share. |
| AI-12 | Re-export vanilla AIC values for FBCB9319 | Re-run the exporter (or `DumpEmbeddedAICs` + AICDecoder) against the installed DLL and replace the section 2 table values. | Values in this file cite the new export. |

**User decisions needed before AI-06:** which lords field Rangers (AI-04: presumably not the
Arabic lords), the share or cap per lord, whether AI units pay the full variant price, and whether
conversions include bodyguard and economy guards.
