# Hobilar stats (BAL-03)

**Status:** built in 0.8.25 on 2026-09-23 and revised in 0.8.26 (per-type projectile values, Ranger interactions) and 0.8.27 (30 arrows, 8 bolts). It is not installed, not headless-tested and not played.

The Hobilar is an ordinary `CHIMP_TYPE_KNIGHT` (28) carrier that the mod identifies by its exact global ID. Every value below applies to exact Hobilars only. Ordinary Knights and the native Knight tables are untouched, and the rules only run in singleplayer. The price is unchanged at 15 gold, one spear and one leather armour (UNIT-05f).

The author's goals (2026-09-23):
- "good anti-horse-archer and anti-archer units ... a fairly big health pool, durability ... against arrows, though not as much as knights."
- "faster than horse archers."
- "1v1 they should struggle against macemen and arabian swordsmen ... close but they still lose that encounter, and easily die to a swordsman or knight."
- "just a bit stronger than the camel lancers."
- "good at killing Heavy Camels."
- Speed: "about 20% faster than a Knight."
- Revision: "more resistant to bows, crossbows and arrows than macemen. About the same weakness to crossbows as arabian swordsmen, and a bit weaker to arrows than arabian swordsmen. We must include the ranger in these calcs too."
- Revision: in 1v1 melee the Hobilar must beat the Ranger, as the closest of its matchups against ranged units.

## Values (`[Hobilar]` in `BepInEx/config/RangerPrototype.cfg`)

| Key | Default | Meaning |
|---|---|---|
| `HealthPercentOfKnight` | 80 | Maximum HP is 80% of the Knight carrier's own maximum. Knight 20,000 gives 16,000. It is applied once per global ID, preserving wounds, and is saved (`RangerPrototype.hobilarbalance`). |
| `MeleeDamageMultiplier` | 1.0 | Multiplies the Knight's live melee row, which is 80 against light units and 50 against Swordsman and Knight. |
| `MeleeDefenderMultipliers` | `CHIMP_TYPE_ARAB_SWORDSMAN=1.75` | Extra per-defender scale. This makes the Arabian Swordsman loss as close as the Maceman loss (see the duel notes). |
| `IncomingMeleeAs` | `CHIMP_TYPE_BEDOUIN_CAMEL_LANCER` | Melee damage taken is read from the Camel Lancer's defender column instead of the Knight's heavy-armour column. |
| `IncomingMeleeMultiplier` | 1.25 | The Hobilar takes 1.25x the damage a Camel Lancer would take. |
| `IncomingArrowDamage` | 534 | Arrow damage taken, native table scale: Maceman 1,000, Arabian Swordsman 300. 30 arrows to kill (the author asked for "about 30"; 533 would need 31). Covers Archer, Arabian Archer and Horse Archer shots. |
| `IncomingBoltDamage` | 2,000 | Bolt damage taken: Arabian Swordsman 8,000, Maceman 5,000. 8 bolts to kill, versus 3 for both references ("a good bit more durable to crossbows than macemen"). |
| `IncomingSlingDamage` | 300 | Sling damage taken: Maceman 500, Arabian Swordsman 200. |
| `IncomingJavelinDamage` | 400 | Javelin damage taken: Maceman 2,000, Arabian Swordsman 300. |
| `IncomingMeleeMultiplierFromRanger` | 0.46 (0.83 before 0.8.35; an old-default cfg value is migrated) | Extra scale on melee an exact Ranger deals to a Hobilar. This makes the Hobilar narrowly beat the BAL-02 final Ranger: 58 per hit, 276 updates vs 250, ratio 1.10. |
| `[Balance] HeavyArmourExcludesHobilar` | true | Ranger arrows use 1.5x, not the heavy-armour 2.0x, against a Hobilar (a leather-wearing Knight carrier). |
| `SpeedPercentOfKnight` | **120** (was 112) | A cfg value that still equals the old default 112 is migrated to 120 at startup. |

Other damage is not rebalanced and stays at the Knight carrier's native value: fire, siege and ballista projectiles, and explicit scripted melee.

## Unit tables (native CrusaderDE.dll = installed Tweaker CSVs)

The installed `CrusaderDETweaker_Units.toml` has every relevant `Health = -1` (unchanged). The installed `CrusaderDETweaker_MeleeDamage.csv` and `CrusaderDETweaker_RangedDamage.csv` equal the native tables for every pair below. `UnitHealthMultiplier = 1` (`CrusaderDETweaker_GlobalMultipliers.cfg` line 35). Native table RVAs:
- HP: `0x322820`
- Melee `[attacker*90 + defender]`: `0x323230`
- Arrow: `0x322990`
- Speed tier: `0x3230C0`
- Per-type FSM pointer table: `0x321CB0`

| Unit (`eChimps` id) | HP | Arrow taken | Arrows to kill | Tier | FSM run bonus (+916) | Steps / update |
|---|---:|---:|---:|---:|---|---:|
| Archer (22) | 10,000 | 2,000 | 5 | 1 | 1 (`0x13FD0A`) | 0.667 |
| Arabian Archer `ARAB_BOW` (70) | 12,000 | 2,000 | 6 | 1 | - | - |
| Horse Archer `ARAB_HORSEMAN` (74) | 10,000 | 1,250 | 8 | 1 | **2** (`mov esi,2` `0x16E6B8`/`0x16E7E1`, FSM `0x16E440`) | **0.75** |
| Maceman (26) | 15,000 | 1,000 | 15 | 1 | - | - |
| Arabian Swordsman (75) | 20,000 | 300 | 67 | 3 | - | - |
| Swordsman (27) | 25,000 | 150 | 167 | 4 | - | - |
| Knight (28) | 20,000 | 150 | 134 | 1 | **2** (`0x1496B5`, FSM `0x1493E0`) | **0.75** |
| Camel Lancer `BEDOUIN_CAMEL_LANCER` (78) | 12,000 | 1,250 | 10 | 1 | 2 (`0x1734B1`, FSM `0x1731F0`) | 0.75 |
| Heavy Camel `BEDOUIN_HEAVY_CAMEL` (83) | 11,000 | 250 | 44 | 2 | from a register (`0x17A79D`) [unverified] | - |
| **Hobilar** | **16,000** | **534** | **30** | 1 (Knight) | 2 (Knight) | **0.90** at 120% |

"-" means not computed; those units are not movement comparators.

**Steps per update.** The native unit loop (`0x182B00`) moves when the elapsed time exceeds tier + run bonus + path delay, and `0x1855A0` then takes run bonus + 1 sub-steps. On flat ground that is (bonus + 1) / (tier + bonus + 1).
- The Knight and the Horse Archer are **identical**: tier 1, run bonus 2, so 3 steps every 4 updates = 0.75.
- The author's belief that they are the same is correct, so 120% of the Knight is also 120% of the Horse Archer: 0.90 steps per update, 20% faster than both.
- The Hobilar at 112% would already have beaten the Horse Archer (0.84).

**Projectiles (0.8.26).** Native rows (arrow / bolt / sling / javelin, table RVAs `0x322990` / `0x322C70` / `0x322B00` / `0x322DE0`), with the number of hits to kill in brackets:

| Unit | Arrow | Bolt | Sling | Javelin |
|---|---|---|---|---|
| Maceman | 1,000 (15) | 5,000 (3) | 500 | 2,000 |
| Arabian Swordsman | 300 (67) | 8,000 (3) | 200 | 300 |
| **Hobilar** | **534 (30)** | **2,000 (8)** | **300** | **400** |

- **Arrows.** Arrow damage taken is below the Maceman's and above the Arabian Swordsman's. The Hobilar takes 30 arrows to kill, versus Archer 5, Horse Archer 8 and Knight 134.
- **Bolts.** The earlier conflict is resolved in favour of the Maceman reading (0.8.27): 2,000 per bolt, 8 bolts to kill, where the Maceman and Arabian Swordsman both need 3.
- **Arabian Archer and Horse Archer.** Both fire through native's shared helper `0x1883B0` (Archer calls at `0x140E9A`/`0x14105D`/`0x142CCD`; Arabian Archer at `0x168E65`/`0x168FEF`). Its projectile-type argument is computed per call and was **not resolved** from source. The damage routine uses the arrow table only for type 1 and the bolt table for any unlisted type (`0x192C94`). So the override matches their shots by **shooter type** (Archer, Arabian Archer, Horse Archer), whatever the projectile type. Each (shooter, type) pair is logged once as `HOBILAR_PROJECTILE_TYPE`, so the first play session settles it. No Horse Archer call to `0x1883B0` was found inside its FSM range, so its firing path is [unverified]. Arrows to kill a Hobilar, owner modifiers aside: **30** each for Archer, Arabian Archer and Horse Archer.

**Ranger arrows against the Hobilar:**

| Shooter | Per arrow | Arrows to kill |
|---|---:|---:|
| Archer, Arabian Archer, Horse Archer | 534 | 30 |
| Ranger, heavy bonus excluded (default) | 801 (1.5x) | 20 |
| Ranger with heavy 2.0x (`HeavyArmourExcludesHobilar=false`) | 1,068 | 15 |

## Melee duel table

Method, the same as the BAL-02 duel: each unit applies its native per-update melee damage every update, and updates-to-kill = ceil(HP / damage). **Assumption: equal melee cadence for every unit type.** Per-type attack timing was not measured. Damage values are rounded half away from zero, as the runtime does.

| Opponent | Hobilar hits for | Hobilar kills in | Opponent hits for | Opponent kills in | Result |
|---|---:|---:|---:|---:|---|
| Archer | 80 | 125 | 13 (10 x 1.25) | 1,231 | Hobilar wins easily |
| Arabian Archer | 80 | 150 | 25 | 640 | Hobilar wins easily |
| Horse Archer | 80 | 125 | 25 | 640 | Hobilar wins easily |
| Maceman | 80 | 188 | 94 (75 x 1.25) | 171 | **Close loss** (Hobilar gets 91% of the way) |
| Arabian Swordsman | 140 (80 x 1.75) | 143 | 125 | 128 | **Close loss** (90%) |
| Swordsman | 50 | 500 | 125 | 128 | Easy loss (26%) |
| Knight | 50 | 400 | 100 | 160 | Easy loss (40%) |
| Camel Lancer | 80 | 150 | 100 | 160 | **Narrow Hobilar win** (7% margin) |
| Heavy Camel | 80 | 138 | 50 | 320 | Clear Hobilar win (2.3x); no bonus needed |

### Hobilar vs Ranger (melee, same method)

**BAL-02 final (0.8.35):** Ranger 31,000 HP, melee taken 1.55x. The Hobilar hits for 124 (80 x 1.55) and kills in 250 updates. The Ranger hits for 58 (100 x 1.25 x 0.46) and kills in 276. **The Hobilar wins, 1.10.** This is its closest ranged matchup (next: Arabian Archer 4.27). The option table below is historical (0.8.26, factor 0.83).

- The Ranger hits the Hobilar for its Swordsman row against the Camel Lancer column: 100 x 1.25 x 0.83 = 104, times option B's 0.36 where it applies.
- The Hobilar hits the Ranger for its Knight row against the Archer: 80 x the Ranger's melee damage-taken multiplier.
- The 3.1x rows assume 31,000 HP. Options A, B and C are the three pending BAL-02 fixes for "must not beat a Maceman". C (Ranger HP 1.12x) is this document's reading of the third option.

| Ranger values | Hobilar hits for | Hobilar kills in | Ranger hits for | Ranger kills in | Result |
|---|---:|---:|---:|---:|---|
| 0.8.18 on dev (2.5x HP, melee taken 0.35) | 28 | 893 | 104 | 154 | Ranger wins |
| 3.1x HP, damage taken 1.0 (user's BAL-02 spec) | 80 | 388 | 104 | 154 | Ranger wins |
| A: 3.1x HP, melee taken 2.8 | 224 | 139 | 104 | 154 | **Hobilar wins narrowly (1.11)** |
| B: 3.1x HP, Ranger melee dealt 0.36 | 80 | 388 | 37 | 433 | **Hobilar wins narrowly (1.12)** |
| C: 1.12x HP (11,200), damage taken 1.0 | 80 | 140 | 104 | 154 | **Hobilar wins narrowly (1.10)** |

- Under A, B and C this is the closest Hobilar matchup against a ranged unit: 1.10-1.12, versus Arabian Archer 4.27, Horse Archer 5.12 and Archer 9.85.
- The target cannot hold at 0.8.18 or at plain 3.1x without also breaking the Maceman rule. Under those values the Ranger beats a Maceman, and the Hobilar is tuned to lose closely to a Maceman.

Duel notes:
- **Arabian Swordsman bonus.** The Arabian Swordsman has more HP (20,000 vs 15,000) and more damage (100 vs 75) than the Maceman. No single damage or armour row makes both of those losses close, so the Arabian Swordsman needs its own `MeleeDefenderMultipliers` entry. Set it to 1.0 to make that loss clear rather than close.
- **Camel Lancer comparison.** Against the Camel Lancer, the Hobilar has 16,000 HP versus 12,000, the same 80 damage against light units, and takes 1.25x the Lancer's damage. Its effective melee durability is 12,800 versus 12,000, slightly better overall.
- **Closing under fire.** Against archers, the extra margin comes from the 30-arrow durability plus 0.90 steps per update. Archer rate of fire was not measured.

## BAL-04 pennant Hobilars (0.8.42)

The author: "we should have the ones with pennants do 25% more damage and have 25% more health to make it more interesting."

Exact Hobilars whose saved appearance has a pennant (`VariantIdentities.TryGetHobilarAppearance` + `HobilarAppearance.HasPennant`) get the following; plain Hobilars are unchanged:
- **Max HP x1.25** (`[Hobilar] PennantHealthMultiplier`): 16,000 becomes 20,000. It is applied once and proportionally, preserving wounds, in a separate saved record (payload v2, and v1 saves still load).
- **Melee dealt x1.25** (`PennantDamageMultiplier`).

Duel method as above (updates-to-kill, equal-cadence assumption). The Ranger is at its 0.8.39 values.

| Opponent | Plain: Hobilar kills in | Plain: opponent kills in | Plain result | Pennant: Hobilar kills in | Pennant: opponent kills in | Pennant result |
|---|---:|---:|---|---:|---:|---|
| Maceman | 188 | 171 | Close loss (0.91) | 150 | 213 | **FLIPS to a win (1.42)** |
| Arabian Swordsman | 143 | 128 | Close loss (0.90) | 115 | 160 | **FLIPS to a win (1.39)** |
| Swordsman | 500 | 128 | Easy loss (0.26) | 397 | 160 | Loss (0.40) |
| Knight | 400 | 160 | Easy loss (0.40) | 318 | 200 | Loss (0.63) |
| Camel Lancer | 150 | 160 | Narrow win (1.07) | 120 | 200 | Clear win (1.67) |
| Heavy Camel | 138 | 320 | Clear win (2.32) | 110 | 400 | Clear win (3.64) |
| Ranger | 250 | 276 | Narrow win (1.10) | 200 | 345 | Clear win (1.73); no longer the closest ranged matchup |
| Archer | 125 | 1,231 | Easy win (9.85) | 100 | 1,539 | Easy win (15.39) |

Pennant hits: 100 (Knight row x1.25), 175 against the Arabian Swordsman, 63 against the Swordsman and Knight, and 155 against the Ranger. No other value was retuned; the author decides.

## Gold cost suggestion (not implemented; 15 gold stays until the author decides)

Native defaults, from the installed `CrusaderDETweaker_Units.toml` `# Default` values:

| Unit | Gold | Goods |
|---|---:|---|
| Spearman | 8 | spear |
| Archer | 12 | bow |
| Maceman | 20 | mace + leather armour |
| Knight | 40 | sword + metal armour + horse |
| Ranger | 40 | bow + sword |
| Camel Lancer | 50 | none (mercenary) |
| Horse Archer | 80 | none (mercenary) |
| Arabian Swordsman | 80 | none (mercenary) |
| Heavy Camel | 100 | none (mercenary) |

Default market prices (table RVA `0x310EB0`, buy / sell; lot size not verified):

| Good | Buy | Sell |
|---|---:|---:|
| Spear | 100 | 50 |
| Leather armour | 125 | 60 |
| Bow | 155 | 75 |
| Sword, mace or metal armour | 290 | 150 |

**Suggestion: 30 gold** plus spear and leather.
- The Hobilar is slightly stronger than the 50-gold Camel Lancer, and it is faster and better against archers. Its goods (spear + leather, buy 225) cost about half a Maceman's (mace + leather, buy 415).
- 30 gold + goods sits above the Camel Lancer's all-in value, below the 80-gold Horse Archer and Arabian Swordsman it counters or loses to, and under the Ranger (40 + bow + sword).

## Interactions and limits

- Ranger arrows exclude Hobilars from the heavy-armour set by default (`[Balance] HeavyArmourExcludesHobilar = true`, 0.8.26), because they wear leather. This is the coordinator's recommendation pending the author's answer.
- The Hobilar's projectile rule scales native's final Knight damage by the live table ratio (as-row / Knight row), so the owner modifier and Tweaker's ranged multiplier still apply once.
- Melee is resolved in the single managed melee dispatcher before SE's Pre event. Tweaker's melee multiplier applies once.
- Hobilars saved before 0.8.25 have no balance record, so they get the 80% HP on their first tick after load.

**Author decision, 2026-09-23:** pennant Hobilars beating Macemen and Arabian Swordsmen 1v1 is accepted ("Yes" to elite pennant variants). Plain Hobilars still lose narrowly to both.
