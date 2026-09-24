# Unit framework: what "feature complete" means, and how a new unit gets there

The author, 2026-09-22: *"We're going to have to make sure we have a working framework for adding new
units that are feature complete."*

This file is that framework's contract. It exists because the Ranger was built as a single unit, and
the inventory taken on 2026-09-22 found **28 surfaces** where the game tells unit types apart, nearly
every one hardcoded to *one unit riding the Archer carrier*. The Hobilar rides the Knight carrier, so
without this it would be a second hand-built copy of the Ranger, and the unit after that a third.

## 1. The model: a unit is a definition on top of a carrier

Every mod unit is a real native unit of some existing type - its **carrier** - that the mod tells apart
by **global unit ID**. Two layers of data, and code that reads them instead of constants:

| Layer | One per | Holds | Example |
|---|---|---|---|
| **Carrier profile** | native unit type the mod rides | Everything true of *every* unit on that carrier: `eChimps` type, body sprite file and frame-name prefix, animation index blocks and their AI states, the editor mapper, the selected-unit button name, speech file prefix, state-machine RVAs, rally/formation globals, the Barracks availability slot | Archer: `CHIMP_TYPE_ARCHER`, `GM_BODY_ARCHER`, `body_archer-`, idle 688-703, death 1176-1367, mapper 270, `ArchersSelected`, `Arch_`, state RVA `0x13F540`, rally `0xBED20` |
| **Unit definition** | mod unit | Everything true of *this* unit: key (`shc2:ranger`), carrier, display name, costs (goods, gold, **horse**), balance (HP multiplier, native speed 0-6, melee source), atlas + mask, voice pack, hire line, icons and portraits, private animation tracks and their index ranges, which carrier behaviours it overrides (death-sound carrier swap, melee recovery) | Ranger: bows + swords, 24 gold, HP x1.5, speed 2, Swordsman melee, `RangerAtlas`, `RangerVoices.dat`, `Ranger_S6` |

The rule that makes it work: **no service may name a carrier or a unit.** A service receives a
definition (and through it a carrier profile) and asks it. `IsRanger(id)` becomes
`TryGetDefinition(id, out UnitDefinition def)`.

A new unit on an **existing** carrier is then a definition plus assets - no reverse engineering. A new
unit on a **new** carrier needs one carrier profile, which is where the reverse engineering goes, once.
Per `CLAUDE.md`, new carrier profiles are Fable-tier work.

## 2. What "feature complete" means: the surface checklist

A unit is feature complete when **every row below is satisfied and checked**. This is the definition
the author's word "feature complete" maps to, and it is also the Ranger's remaining-work list.

Status is for the **Ranger** as of 0.8.3. `Carrier` means the surface needs carrier-profile data;
`Unit` means it needs definition data.

### Identity and persistence

| Surface | Needs | Ranger | Acceptance |
|---|---|---|---|
| Identity by global ID, with unit kind | Unit | Partial - no kind field | Save/load round-trips *which* unit each ID is; two units on one carrier never confuse each other |
| Survives carrier type changes | Carrier | Partial - removed on any non-Archer type | Knight mount/dismount (a type change) keeps the unit's identity |
| Editor placement tags the unit | Both | Done | A placed unit is the mod unit, not the carrier |

### Recruitment and economy

| Surface | Needs | Ranger | Acceptance |
|---|---|---|---|
| Purchase through the native path | Carrier | Done | Resources, peasants and events behave as a native recruit |
| Costs: goods, gold, **horse** | Unit | Done, but horses rejected by settings | Hobilar consumes a horse from a stable |
| Mission availability | Carrier | Done | Respects the carrier's `troop_types_available` slot |
| Barracks card, hover name + cost | Unit | Done | Name and cost shown on hover like native cards |
| **Own rally point** | Carrier | **Installed 0.8.32, QA pending - RALLY-01** (`UnitVariant.RallyCategory`; Archer row 0, Knight row 6) | Setting the unit's rally never moves the carrier's |
| **Recruit "tic"** | Carrier | **Installed 0.8.x, QA pending - AUDIO-02** | Same recruit sound as every native unit |
| Hire voice line | Unit | Done | Plays once per batch, never cuts off other speech |

### HUD and selection

| Surface | Needs | Ranger | Acceptance |
|---|---|---|---|
| Selected-unit portrait + shield | Both | Done (single-type selection) | Own portrait on the carrier's plate |
| **Selection-bar group** | Both | **Installed 0.8.x, QA pending - HUD-01** | Shows as its own group, not merged with the carrier |
| **Selection-bar tooltip** | Unit | **Installed 0.8.x, QA pending - HUD-02** | "Select/Deselect Rangers", not "... Archers" |
| **Double-click selects own kind** | Carrier | **Installed 0.8.x, QA pending - HUD-01** | Double-click a Ranger selects Rangers only, and an Archer selects Archers only |
| **Icons carry team colour** | Unit | **Not done - GUI-10** | Barracks/HUD icon tints with the player colour |
| Editor button + placement ghost | Both | Done | Ghost shows the unit; carrier's ghost untouched |

### World presentation

| Surface | Needs | Ranger | Acceptance |
|---|---|---|---|
| World sprite substitution | Both | Done | Every native pose index has an authored frame |
| Smooth tracks (melee, gait, idle) | Both | Done; gait cadence tunable | No stutter; legs match travel |
| Team colour matches native | Unit | Done (0.7.0) | Tinted value/saturation within a few points of the carrier |
| Death, corpse, blood | Both | Death done; blood is art (ART-04) | Corpse persists; blood matches native |
| Death variants (arrow vs melee) | Carrier | Blocked on a trace (ART-03) | Correct variant per cause |

### Combat and balance

| Surface | Needs | Ranger | Acceptance |
|---|---|---|---|
| HP, melee source | Unit | Done | Per-instance, never edits the carrier's tables |
| **Speed on the native 0-6 scale** | Unit | **Done, 0.8.2 - BAL-01** (speed 2) | Configured value, logged against every unit's default |
| Death sound of its victims | Unit | Done (carrier swap) | Victims die with the right sound; optional per unit |
| Combat audio (swish, clash) | Carrier | Done | Matches the carrier's timing |

### AI

| Surface | Needs | Ranger | Acceptance |
|---|---|---|---|
| AI lords recruit it | Unit | Staged, inactive (AI-02/03/04) | Profiles per lord, quotas per unit |
| Supply chain (bows, swords, horses) | Unit | Not started | AI can afford what it recruits |

## 3. The offline pipeline, per unit

The pipeline is Ranger-shaped the same way the runtime is: rig and object names, the `soldier.ranger.`
action prefix, Archer index ranges written into `prepare_*` scripts, and fixed 1232/1392 counts in
the validators. The target is a **unit pipeline config** (JSON, one per unit) naming the donor scene,
object names, action prefix, weapon modules, and the carrier profile's index blocks - generated from
the same carrier profile the runtime reads, so the runtime and the validators cannot disagree about
where a pose lives.

Generic already and reusable as-is: `pack_ranger_atlas.py`, the Vision readers, `inspect_*`,
`scripts/measure-*-motion.py`, `scripts/extract-native-*.py`, `scripts/inventory-expansion-donors.py`.

## 4. How we get there without breaking the Ranger

The Ranger is the accepted reference and ships first, one unit per release. So:

1. **New surface work is written in framework shape from the start.** Selection bar, rally point,
   recruit tic and icon tinting are all unbuilt; each takes a definition and a carrier profile, even
   while only the Ranger exists. No new hardcoding.
2. **Ranger 1.0 ships from `main`.**
3. **Then, on `dev`, the existing surfaces migrate one at a time**, in dependency order:
   identity v3 (kind per ID, still reads v2 as all-Ranger) -> definition registry -> Archer carrier
   profile -> services take definitions -> per-unit settings (with horses) -> per-unit asset folders
   -> pipeline config. **Each step is a behaviour-preserving refactor, gated by the existing Ranger
   headless tests**, which already assert Archer-versus-Ranger behaviour in detail - they are the
   regression harness this needs.
4. **The Hobilar is the framework's first real test**: a Knight carrier profile (new reverse
   engineering), a definition, and assets. If adding it needs a code change outside those three, the
   framework has a hole and the hole gets fixed rather than worked around.

## 5. Known hard parts, stated now

- **Knight type changes.** Identity is currently dropped on any change away from the carrier type. If
  mounting/dismounting changes a Knight's type, a Hobilar would silently lose its identity.
  Unverified; the carrier profile must say which type transitions keep identity.
- **Horses.** The settings contract rejects `_SE_REQUIRE_HORSE` today, and the Barracks cost text
  assumes "goods + 1 peasant". Mount/dismount rules (UNIT-04b) need a stable and horse accounting.
- **Animation contracts.** The selector, death remap, melee recovery and combat-audio timings are
  Archer state-machine facts (states 106/107, fields `+0x37A`/`+0x37C`, attack counters). A Knight has
  its own, including charge. Each carrier profile carries its own contract; none of it transfers.
