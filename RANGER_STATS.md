# Ranger stats

The user approved the Ranger's appearance and behavior on 2026-09-21. Art, lighting, camera, body scale, shadows and animation timing are retained. Melee uses the live Swordsman damage row against each defender (installed 2026-09-21). **BAL-02 (0.8.18, built 2026-09-23, not yet installed or played)** sets the price, HP, arrow damage and incoming damage below.

The author's BAL-02 words, 2026-09-23: "Let's make Rangers 40 gold by default and make their ranged attack do 1.5x the archers damage, with a little bigger bonus against armored units than normal arrows. So against any heavy armored unit like Arabian Swordsmen, Knights, and Swordsmen, they do 2x the Archers damage." Then: "give them 2.5x the archer's health", and "at a minimum make it as durable and strong as it is in Stronghold Crusader 2".

**BAL-02 final (0.8.35, built 2026-09-23, not installed).** The author: "The rangers are a bit too durable. Let's make it 3.1x against ranged, but only 2x the archer in melee." Also: "A ranger shouldn't be able to beat a maceman or pikeman in melee 1v1."
- HP 3.1x (31,000). Projectile, fire and siege damage taken at the Archer's rate (1.0), so durability against ranged is 3.1x the Archer's.
- Melee taken 1.55x the Archer's, so melee durability is 2.0x the Archer's.
- Gold 40; arrows 1.5x, and 2.0x against heavy armour (Hobilars excluded); Swordsman melee everywhere except `[Balance] MeleeDamageVsMaceman` 0.51 and `MeleeDamageVsPikeman` 0.45.
- A cfg value still at the 0.8.18 defaults (0.70 / 0.35) is migrated at startup.

The SC2 claims below (0.8.18) no longer hold for melee: SC2's Ranger has 6.2x the Archer's melee durability; this build has 2.0x.

### BAL-02 final melee duels

Method: native per-update melee damage every update, updates-to-kill = ceil(HP / damage). **Assumption: equal melee cadence.** Values are from the native tables (HP RVA `0x322820`, melee RVA `0x323230`), equal to the installed Tweaker CSVs.

| Opponent (HP) | Ranger hits for | Ranger kills in | Opponent hits Ranger for | Opponent kills in | Result |
|---|---:|---:|---:|---:|---|
| Maceman (15,000) | 51 (100 x 0.51) | 295 | 116 (75 x 1.55) | 268 | **Maceman wins, 1.10** |
| Pikeman (50,000) | 45 (100 x 0.45) | 1,112 | 31 (20 x 1.55) | 1,000 | **Pikeman wins, 1.11** |
| Spearman (10,000) | 100 | 100 | 31 (20 x 1.55) | 1,000 | Ranger wins easily |
| Swordsman (25,000) | 50 | 500 | 155 (100 x 1.55) | 200 | Swordsman wins easily |
| Arabian Swordsman (20,000) | 50 (100 x 0.5, 0.8.37) | 400 | 155 (native 100 vs Archer x 1.55) | 200 | **Arabian Swordsman wins, 2.0** |
| Assassin (15,000) | 46 (100 x 0.46, 0.8.39) | 327 | 124 (native 80 vs Archer x 1.55) | 250 | **Assassin wins, 1.31** |
| Archer (10,000) | 100 | 100 | 16 (10 x 1.55) | 1,938 | Ranger wins easily |
| Hobilar (16,000) | 58 (100 x 1.25 x 0.46) | 276 | 124 (80 x 1.55) | 250 | **Hobilar wins narrowly, 1.10** |

Without the Maceman scale, the Ranger would have beaten the Maceman (150 vs 268 updates). Without `MeleeDamageVsArabianSwordsman` 0.5 the Arabian Swordsman duel was a 200-200 tie. Pikeman melee against an Archer is 20.

## Unit stats

All HP and damage values are raw engine units, not normalized UI bars.

| Property | Ranger | Unmodified Archer | Unmodified Swordsman |
|---|---:|---:|---:|
| Gold | **40** | 12 | 40 |
| Equipment | 1 bow + 1 sword | 1 bow | 1 sword + 1 metal armour |
| Peasants | 1 | 1 | 1 |
| Base maximum HP | **31,000** (3.1x) | 10,000 | 25,000 |
| Movement | Native speed tier 2 (Crossbowman/Pikeman) | Tier 1 | Tier 4 |
| Bow range | 54 native tiles, with Archer terrain/LOS rules | Same | None |
| Bow firing rate | Native Archer schedule | Native Archer schedule | None |
| Arrow damage | **1.5x** the Archer's per hit; **2.0x** against heavy armour | 1x | None |
| Projectile damage taken | **1.0x** what an Archer takes (0.8.35) | 1x | Swordsman table |
| Default melee damage taken | **1.55x** what an Archer takes (0.8.35) | 1x | Swordsman table |
| Fire damage taken | Archer's (fire table 100) | 100 | 100 |

HP sources: native health table RVA `0x322820` (Archer 10,000, Swordsman 25,000; read from CrusaderDE.dll, SHA256 below). The multiplier applies to that individual unit's maximum at first balance application, so other mods that change the Archer's HP scale too (the author's earlier log showed 50,000 -> 75,000 under Tweaker's HP settings at 1.5x). Current health scales proportionally, preserving wounds; the saved balance record prevents repeated multiplication on load, so **Rangers already balanced in a save keep their recorded HP** and only newly balanced Rangers get 2.5x.

Configuration: gold and HP are code defaults (`runtime/RangerModdedUnitSettings.cs`; the inactive Tweaker bridge's provider defaults match). The live `BepInEx/config/RangerPrototype.cfg` (created by 0.8.14) holds only `[Balance] Speed = 2`, `[Hobilar] GoldCost` and `[Visual] GaitStridesPerNativeCycle`, so no old gold or HP value was persisted and nothing needed migrating. A `CrusaderDETweaker_ModdedUnits.toml` with `GoldCost = 24` / `HealthMultiplier = 1.5` exists only in `BepInEx/config/CrusaderDETweaker.bak.20260923-1429/`; it is read only when the MVP-05 bridge is active (it is not in GuiOnly builds) and was left untouched.

New `[Balance]` keys, all read at startup: `ArrowDamageMultiplier` (1.5), `ArrowHeavyArmourMultiplier` (2.0), `HeavyArmourTypes` (list below), `IncomingMissileMultiplier` (0.70), `IncomingMeleeMultiplier` (0.35). Each multiplier accepts 0.001-100. Tweaker's schema-1 modded-unit registry rejects unknown keys and has no ranged or incoming properties, so there is no Tweaker bridge key for them.

## SC2 comparison

Source: SC2 `rules.xml` (`source-assets/sc2-data/assets/rules.xml`, git-ignored), line 1410 (Archer) and line 1601 (Ranger). `*_arm` values are damage-taken multipliers.

| Stat | SC2 Archer | SC2 Ranger | SC2 Ranger vs Archer | DE Ranger vs Archer (BAL-02) |
|---|---:|---:|---:|---:|
| Hitpoints | 3000 | 7000 | 2.33x | **2.5x** |
| Arrow damage taken (`miss_arm`) | 1 | 0.75 | 0.75x | **0.70x** |
| Melee damage taken (`blade_arm`/`imp_arm`) | 2 | 0.75 | 0.375x | **0.35x** |
| Effective HP vs arrows | | | 3.1x | **3.6x** (2.5 / 0.70) |
| Effective HP vs melee | | | 6.2x | **7.1x** (2.5 / 0.35) |
| Missile damage | 750 | 750 | 1x | **1.5x**, 2.0x vs heavy |
| Melee damage | (2) | 20 = SC2 Swordsman | Swordsman level | Swordsman row (live) |
| Walk | 2 | 2 | same | tier 2 vs Archer tier 1 (slower; author's choice) |
| Gold | | 8 + bow + sword | | 40 + bow + sword |

## Heavy-armour set

Native has **no heavy-armour class**. Projectile damage is a plain per-defender table (arrow table RVA `0x322990`, read with `GameUnitManagerAPI.GetRangedArrowDamageTo`), and the only native "armoured" test found near the damage code is a per-unit flag (unit+`0x9DC` bit 0, read at RVA `0x199456`) used for the melee death sound, not a type class. So the set is the author's three examples, as instructed:

| Native type | Vanilla arrow damage | In set |
|---|---:|---|
| `CHIMP_TYPE_SWORDSMAN` | 150 | Yes (author) |
| `CHIMP_TYPE_KNIGHT` | 150 | Yes (author; identical arrow value to Swordsman) |
| `CHIMP_TYPE_ARAB_SWORDSMAN` | 300 | Yes (author) |
| `CHIMP_TYPE_BEDOUIN_HEAVY_CAMEL` | 250 | **No - flagged**: armoured by its arrow value, between the author's examples |
| `CHIMP_TYPE_LORD` | 100 | **No - flagged** |
| `CHIMP_TYPE_CATAPULT` | 300 | No: shares the Arabian Swordsman's arrow value but is a siege engine |

No other unit shares an arrow value with the three; no unit matches them across all four projectile tables (Swordsman bolt 2,200 vs Knight 2,500). To add the Heavy Camel or Lord, append their names to `HeavyArmourTypes`. Values are CrusaderDE.dll's static tables (SHA256 below), identical to the vanilla column the Tweaker matrices were generated from.

## Outgoing damage per defender

Per arrow hit, before native's owner-player modifier and special cases, which apply identically to Archer and Ranger because the Ranger factor multiplies native's final value. Ranger = round(Archer x factor), never below 1. "Configured" is the read-only snapshot of the Tweaker ranged matrix recorded 2026-09-21; Tweaker's global ranged multiplier, if not 1.0, multiplies both columns once more.

| Target | Archer arrow: vanilla | **Ranger arrow: vanilla** | Archer arrow: configured | **Ranger arrow: configured** | Ranger melee (Swordsman row) |
|---|---:|---:|---:|---:|---:|
| Archer | 2,000 | 3,000 | 650 | 975 | 100 |
| Ranger (takes 0.70x) | 1,400 | 2,100 | 455 | 683 | 35 |
| Crossbowman | 1,500 | 2,250 | 500 | 750 | 100 |
| Spearman | 3,500 | 5,250 | 2,500 | 3,750 | 100 |
| Pikeman | 1,000 | 1,500 | 1,000 | 1,500 | 100 |
| Maceman | 1,000 | 1,500 | 1,000 | 1,500 | 100 |
| **Swordsman** (heavy) | 150 | **300** | 150 | **300** | 50 |
| **Knight** (heavy) | 150 | **300** | 150 | **300** | 50 |
| Arabian Archer | 2,000 | 3,000 | 650 | 975 | 100 |
| Horse Archer | 1,250 | 1,875 | - | - | - |
| Slave | 7,000 | 10,500 | 17,000 | 25,500 | 200 |
| Assassin | 1,500 | 2,250 | 12,000 | 18,000 | 100 |
| **Arabian Swordsman** (heavy) | 300 | **600** | 300 | **600** | 100 |
| Eunuch | 600 | 900 | 600 | 900 | 150 |
| Heavy Camel (not heavy by default) | 250 | 375 | - | - | - |

"-" = not in the 2026-09-21 snapshot. The Ranger-vs-Ranger row is 1.5 x 0.70 = 1.05x an Archer-vs-Archer arrow.

### How the arrow is attributed to its exact shooter

All RVAs are CrusaderDE.dll offsets, disassembled from the installed DLL; module base from the SE log (`gAILordManager` RVA `0x404C950` at VA `0x7FFF290EC950`).

1. Native `c_game_projectile_spawn` (RVA `0x9B2B0`) takes `sourceUnitId`, writes it to projectile+`0xB6` (`r_SourceUnitId`, RVA `0x9B742`) and returns the slot index as the projectile id (`mov eax, ebx` at RVA `0x9BA14`). SE detours it and publishes `OnProjectileSpawn` Post with that id as `ReturnValue`.
2. On every Post, the runtime clears that slot's record, then records it only if the type is `ArcherArrow` and `sourceUnitId` is an exact Ranger (typed identity by global ID), storing the shooter's global ID. Every projectile creation goes through this function, so a reused slot never keeps a Ranger record.
3. Native `c_game_unit_takedamage_projectile` (RVA `0x192750`) loads projectile+`0xB6` into its stack slot (RVA `0x1927B2`/`0x1927BB`), looks up the arrow table (RVA `0x192BDA`), applies the owner modifier (call `0x180560`) and special cases, and reaches SE's context hook at RVA `0x19307E` with the final damage in RBX. SE raises `OnUnitTakeProjectileDamageEx` Pre there (`AttackingUnitId` = that stack slot, `Damage` writable, written back to RBX) before native subtracts health (RVA `0x19311B`).
4. The runtime multiplies `Damage` when the projectile id has a record whose source slot matches `AttackingUnitId`. CrusaderDETweaker's `RangedDamageMultiplierHandler` multiplies the same field in the same event (`[DBG-RangedDmg-*]`); multiplication commutes, so each factor applies once in either subscriber order (integer truncation can differ by 1).

No new native hook was added: the runtime only subscribes to two existing SE events. Limitations: arrows in flight across a save/load lose the bonus; flaming or other projectile types are not Ranger arrows.

## Defenses

> Superseded for 0.8.35: the Ranger now takes projectile damage at 1.0x and melee at 1.55x an Archer. The table below shows the 0.8.18 values.

The Ranger is a native `CHIMP_TYPE_ARCHER` carrier, so every native defence lookup uses the Archer's row: projectile tables index the victim's type (RVA `0x192BAD`), melee reads `table[attacker][defender]` (RVA `0x199187`), and fire damage is read from the victim's type by SE's fire hook. BAL-02 then scales two of these for an exact Ranger victim:

| Incoming | Archer: vanilla | **Ranger: vanilla** | Archer: configured | **Ranger: configured** | Swordsman: vanilla |
|---|---:|---:|---:|---:|---:|
| Arrow | 2,000 | **1,400** | 650 | **455** | 150 |
| Bolt | 15,000 | **10,500** | 2,500 | **1,750** | 2,200 |
| Sling | 1,000 | **700** | 350 | **245** | 150 |
| Javelin | 4,000 | **2,800** | 1,350 | **945** | 200 |
| Melee from Swordsman | 100 | **35** | | | |
| Melee from Maceman | 75 | **26** | | | |
| Melee from Knight / Assassin / Camel Lancer | 80 | **28** | | | |
| Melee from Spearman / Pikeman | 20 | **7** | | | |
| Melee from Archer / Crossbowman / Slave / Eunuch | 10 | **4** | | | |
| Fire | 100 (x2 fire multiplier) | same as Archer | | | |

Melee against the Archer from the native melee table RVA `0x323230`. Small melee values round away from zero (10 x 0.35 = 3.5 -> 4). The projectile multiplier covers every hit that reaches the Ex site `0x19307E`; whether siege rocks or other special projectiles pass that site was not traced [unverified]. Melee scaling applies to default hits only: native uses a positive input verbatim (RVA `0x199153`), so explicit scripted melee stays explicit. Both default and explicit melee still go through the owner modifier call `0x180560` and Tweaker's melee multiplier once.

## Melee

The Ranger reads the current Swordsman-to-target entry for every default melee application, resolved before SE publishes its mutable Pre event so Tweaker's ordinary multiplier applies once. A later positive matrix change to Swordsman damage therefore also changes Ranger damage against that target. These are native damage applications, not damage per visible sword swing; native melee damage runs every eligible unit update independently of animation. Both Ranger melee animations keep their approved 48-update cycles and complete recovery.

Structure attacks use a separate native state and remain Archer behavior: raw ordinary-building / fortified-building / wall damage arguments are 4 / 1 / 2 for the Archer carrier, versus 70 / 6 / 10 for Swordsman. Tweaker's separate building-damage modifiers still apply.

A nonpositive Swordsman matrix entry is an explicit edge-case limitation: native and SE use nonpositive input to request a carrier-table lookup. The helper blocks that Ranger hit with a diagnostic rather than falling back to Archer damage.

## Against the Hobilar (BAL-03, 0.8.26)

The Hobilar (a Knight carrier, exact ID) takes 400 per arrow, so an Archer needs 40 arrows. A Ranger
deals 600 (1.5x), 27 arrows: `[Balance] HeavyArmourExcludesHobilar = true` keeps it out of the
heavy-armour 2.0x (800, 20 arrows). In melee the Ranger hits a Hobilar for 104 (Swordsman row vs
the Hobilar's Camel Lancer column, x1.25 x0.83). The Ranger wins that 1v1 at 0.8.18 values and at
plain 3.1x HP; the Hobilar wins narrowly under BAL-02 options A, B and C. Table in `HOBILAR_STATS.md`.

## Stealth (STEALTH-01, 0.8.46, built, not installed; 0.8.45 reopened)

The author, 2026-09-23: "I'd like to give Rangers a stealth mechanic like assassins, but not nearly as
effective, they should also be visible when attacking/shooting. Their visibility should fade at about
double the assassin range." Mechanism and RVAs in `runtime-research/STEALTH_NATIVE_AUDIT.md`; lever
`runtime/RangerStealthRuntime.cs`.

| An enemy viewer sees an exact Ranger | Native Assassin | Ranger (x2.0 default) |
|---|---|---|
| Fully | nearest enemy <= 120 | <= 240 |
| Half transparent ("ghostly") | 121-160, or attacking beyond 160 | 241-320, or revealed beyond 240 |
| Not drawn, not targeted | > 160 and not attacking | > 320 and not revealed |
| Own team, or reveal-all global `0x3666080` | always fully | always fully |

- "Nearest enemy" is the target scorer `0x18C160`'s distance: for the nearest unit of another team,
  `max(dx,dy) + ((2*min/5)*min)/max` on the world positions `+0x70E/+0x710` (`r_CurrentWorldPositionX/Y`),
  candidates filtered as the scorer does (+0x2A0 nonzero; healer-type units only while +0x3B0 >= 1). The
  scorer stores that value into +0x434 only for Assassin/Ambusher scanners (0.8.45 read 100000 for every
  Ranger), so the mod computes it itself each tick. The native constants 160/120 are the draw-pass
  immediates at `0x43C7B`/`0x43CB9`, read live every tick, so `[Stealth] RevealRadiusMultiplier` scales
  whatever SE's `gAssassinDetectionRange` or CrusaderDETweaker's `[Stealth] StealthDetectionRange` holds.
  Units are world-position steps [not calibrated to map tiles; `RANGER_STEALTH distance` logs every
  Ranger's value every 512 ticks].
- "Attacking" = the Archer melee states 106/107 (the native rule) or an arrow spawned by the exact Ranger
  (`OnProjectileSpawn`), then `[Stealth] RevealGraceTicks` (60) game updates of grace. Native Assassins have
  no grace: they hide again the moment they leave the melee state.
- Fade: native visibility is three-state, not a gradient - one half-alpha band (transparency
  `32 - (32 - t) / 2`, on the body and its overlays, not the health bar) and then no draw entry at all.
  Mirrored as-is at the scaled radii.
- Targeting: the unit target search `0x18E9A0` (Archer FSM x6, every other combat FSM) and the AI-lord
  predicate `0xEE640` / detector `0x7B060` skip a hidden Ranger the way they skip a far Assassin. The melee
  target scorer `0x18C160` never filters Assassins natively and is left alone.
- Not mirrored: the Assassin's "visible after 2400 passive ticks" rule; the minimap (`0xF4DF0`) and hover
  (`0xF5A40`) scans (local viewer only; matters only for AI-owned Rangers, which nothing recruits yet).
- Cost: one field swap per hidden Ranger around each detoured call; visible Rangers are never touched.

## Verification

- 2026-09-21 Swordsman melee: silent gameplay acceptance `20260921-144150` and editor acceptance `20260921-144341` passed; the native-damage audit measured equal HP loss against a real Swordsman.
- BAL-02 (0.8.18): Release build, zero warnings, offline runtime tests pass. **Not installed, not headless-tested, not played.** No headless fixture fires a Ranger arrow, so the arrow multiplier, attribution and incoming scaling are untested; the recruitment fixture's HP and gold assertions read the policy values and will exercise 2.5x and 40 gold on its next run. Batch-mode runs log the first four `RANGER_ARROW_HIT` lines.

Native reference: CrusaderDE.dll SHA256 FBCB93195FC7EFCA9BDAC5204852EFDD76F9818F59A6711750D77C9CEF2831E2. Sources: `ui-research/RangerBalancePolicy.cs`, `runtime/RangerModdedUnitSettings.cs`, `runtime-research/RangerUnitBalanceRuntime.cs`, `runtime-research/RangerMeleeDamageRuntime.cs`, `runtime-research/RangerRangedDamageRuntime.cs`, SHCDE-SE 2.8.0 `Detours/BulkUnitDetours.cs` and `Detours/BulkProjectileDetours.cs`, the installed Tweaker melee/ranged CSV snapshot, and the native tables at the RVAs cited above.
