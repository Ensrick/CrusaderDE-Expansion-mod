# Hobilar stats (BAL-03)

**Status:** built in 0.8.25 on 2026-09-23. It is not installed, not headless-tested and not played.

The Hobilar is an ordinary `CHIMP_TYPE_KNIGHT` (28) carrier that the mod identifies by its exact global ID. Every value below applies to exact Hobilars only. Ordinary Knights and the native Knight tables are untouched, and the rules only run in singleplayer. The price is unchanged at 15 gold, one spear and one leather armour (UNIT-05f).

The author's goals (2026-09-23):
- "good anti-horse-archer and anti-archer units ... a fairly big health pool, durability ... against arrows, though not as much as knights."
- "faster than horse archers."
- "1v1 they should struggle against macemen and arabian swordsmen ... close but they still lose that encounter, and easily die to a swordsman or knight."
- "just a bit stronger than the camel lancers."
- "good at killing Heavy Camels."
- Speed: "about 20% faster than a Knight."

## Values (`[Hobilar]` in `BepInEx/config/RangerPrototype.cfg`)

| Key | Default | Meaning |
|---|---|---|
| `HealthPercentOfKnight` | 80 | Maximum HP is 80% of the Knight carrier's own maximum. Knight 20,000 gives 16,000. It is applied once per global ID, preserving wounds, and is saved (`RangerPrototype.hobilarbalance`). |
| `MeleeDamageMultiplier` | 1.0 | Multiplies the Knight's live melee row, which is 80 against light units and 50 against Swordsman and Knight. |
| `MeleeDefenderMultipliers` | `CHIMP_TYPE_ARAB_SWORDSMAN=1.75` | Extra per-defender scale. This makes the Arabian Swordsman loss as close as the Maceman loss (see the duel notes). |
| `IncomingMeleeAs` | `CHIMP_TYPE_BEDOUIN_CAMEL_LANCER` | Melee damage taken is read from the Camel Lancer's defender column instead of the Knight's heavy-armour column. |
| `IncomingMeleeMultiplier` | 1.25 | The Hobilar takes 1.25x the damage a Camel Lancer would take. |
| `IncomingMissileAs` | `CHIMP_TYPE_ARAB_HORSEMAN` | Arrow, bolt, sling and javelin damage taken is read from the Horse Archer's row. |
| `IncomingMissileMultiplier` | 0.6 | The Hobilar takes 0.6x the Horse Archer's missile damage. |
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
| **Hobilar** | **16,000** | **750** | **22** | 1 (Knight) | 2 (Knight) | **0.90** at 120% |

"-" means not computed; those units are not movement comparators.

**Steps per update.** The native unit loop (`0x182B00`) moves when the elapsed time exceeds tier + run bonus + path delay, and `0x1855A0` then takes run bonus + 1 sub-steps. On flat ground that is (bonus + 1) / (tier + bonus + 1).
- The Knight and the Horse Archer are **identical**: tier 1, run bonus 2, so 3 steps every 4 updates = 0.75.
- The author's belief that they are the same is correct, so 120% of the Knight is also 120% of the Horse Archer: 0.90 steps per update, 20% faster than both.
- The Hobilar at 112% would already have beaten the Horse Archer (0.84).

**Arrows.** The Hobilar takes 750 per arrow, 22 arrows to kill.
- Archer 5 and Horse Archer 8, so the Hobilar is tougher.
- Knight 134, so it stays far below Knight durability.
- Bolt 4,800 (Knight 2,500, Horse Archer 8,000), sling 300, javelin 1,800.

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

Duel notes:
- **Arabian Swordsman bonus.** The Arabian Swordsman has more HP (20,000 vs 15,000) and more damage (100 vs 75) than the Maceman. No single damage or armour row makes both of those losses close, so the Arabian Swordsman needs its own `MeleeDefenderMultipliers` entry. Set it to 1.0 to make that loss clear rather than close.
- **Camel Lancer comparison.** Against the Camel Lancer, the Hobilar has 16,000 HP versus 12,000, the same 80 damage against light units, and takes 1.25x the Lancer's damage. Its effective melee durability is 12,800 versus 12,000, slightly better overall.
- **Closing under fire.** Against archers, the extra margin comes from the 22-arrow durability plus 0.90 steps per update. Archer rate of fire was not measured.

## Interactions and limits

- Ranger arrows that hit a Hobilar are still multiplied by BAL-02's heavy-armour 2.0x, because the Hobilar's carrier type is Knight. BAL-02 is parked, so this was not changed; flagged for the author.
- The Hobilar's projectile rule scales native's final Knight damage by the live table ratio (as-row / Knight row), so the owner modifier and Tweaker's ranged multiplier still apply once.
- Melee is resolved in the single managed melee dispatcher before SE's Pre event. Tweaker's melee multiplier applies once.
- Hobilars saved before 0.8.25 have no balance record, so they get the 80% HP on their first tick after load.
