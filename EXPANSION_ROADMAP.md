# Additive Stronghold unit and building expansion

Updated 2026-09-21. This records the user's requested scope, including tentative ideas. It is a development plan, not a claim that the listed ports or mechanics already work. Preserve every ordinary DE unit and building. The approved Ranger is the visual baseline; experimental art stays in separate preview folders until selected.

**Latest priority override:** user wants a minimal playable baseline now: Ranger at the **ordinary Barracks**, still in the editorpopup, no RangerBarracks buildentry; fullplannedEuropeanrosterslots inBarracks; Ranger sword+bowportrait; existing-AIaddon; modded-unitconfigextension forCrusaderDETweaker. Art refinements and the rest ofthisroadmapremaintracked butdeferred. ISSUES.md is thecurrentprioritizedregister. ReferencesbelowtoanexistingcustomBarracksdescribe thepreviousprototype, notthetargetdesign.

## Immediate work

1. Ranger bow: slightly larger, lighter woody brown, modest visible draw flex; preserve grip, arrow release timing, approved camera/body/material lighting.
2. Inspect the perceived small sword sheath. The visible back container may be the quiver; identify the actual mesh before changing it. Keep any quiver-size experiment separate and labelled.
3. Separate ranged death: slightly enlarged donor arrow embedded in the chest, brief authored impact, backward fall. Preserve the approved fall for melee. Add a native-style blood pool only at the final one or two poses and retain it on the corpse. Inspect at game scale and all eight facings before packing/installing.
4. Compact, extensible recruitment and custom building/editor catalogs. Reducing native slot artwork does not create new purchase/rally handlers. See UI_CAPACITY_RESEARCH.md for measured limits and the offline comparison.
5. Complete the already-requested live Swordsman unit-melee update without changing the approved artwork. See RANGER_STATS.md for deployment/acceptance status.

## Confirmed design decisions

- **Spearmen remain useful cheap infantry.** User clarified this explicitly.
- **Men-at-Arms are a more expensive, sturdy alternative**, requiring **one spear, one leather armour and one sword**, plus a peasant and a gold cost still to be balanced. They have Swordsman-equivalent melee and higher durability. They must have a different role from the Skirmisher. The precise ranged spear attack, if any, remains to be designed rather than silently inherited from the donor.
- Men-at-Arms clothing uses the owner's team colour with a **fixed white cross**. The cross is excluded from the team mask; cloth receives the same DE palette treatment already proven on Ranger.
- SC2 Sassanid Knight is called **Cataphract** in this expansion.
- Original Knight remains available. Renaming it Cavalryman was only an idea, not an instruction to change it.
- Siege comes last. Stronghold HD Knight/Swordsman ports are deferred.
- No desktop control or visible application launches. Background conversion and the guarded silent game test script only.

## Unit roster

| Entry | Donor and intended recruitment | Requested role/equipment | Work beyond sprite conversion |
|---|---|---|---|
| Ranger | SC2; ordinary Stone Barracks | Bow+sword; bow and Swordsman unit-melee hybrid | Existing prototype; current refinements above |
| Conscript | SC2; Barracks | Low-end infantry; exact cost/stat line undecided | Distinct identity, DE balance, icon/voices and recruitment |
| Men-at-Arms | SC2; Barracks | Sturdy spear+sword infantry, **spear+leather+sword**, more expensive than Spearman; Swordsman melee | Three-item purchase; distinct defense/movement; white-cross texture/mask; decide spear attack without duplicating Skirmisher |
| Sergeant-at-Arms | SC2; Barracks | Sergeant requested; cost/stats undecided | Donor leadership/healing effect, if desired, needs an explicit DE rule and separate implementation |
| Templar | SC2 mace Templar; Barracks | Stronger than regular Knight; mounted/dismounted; excels against heavy armour | Persistent mount state and horse accounting, rider/horse clips, per-target damage balance |
| Champion | SH3 two-handed-sword Knight; Barracks | Mounted/dismounted; better against light units, at least Swordsman-equivalent against heavy units | Same mount system, separate damage row and two-handed sword readability; user selected this final name |
| Hobilar / Hobelar | SH2 light cavalry; recruitment location undecided | Light cavalry, **spear+horse+leather** | Granny import, rider/horse synchronization, cavalry behavior and horse payment |
| Mongol-style Horse Archer | SH2 Horse Archer candidate; perhaps Bedouin Stockade | Mounted archer; Khan relationship undecided | Granny import and palette, horse/rider aim directions, native mounted firing mapping |
| Mounted archer/lancer hybrid | SH2 Horse Archer body with Hobilar lance/animations proposed | Premium light cavalry combining bow and lance; equipment/cost undecided | First prove compatible skeleton/retargeting; moving fire plus melee weapon switching, facing, target/range transitions and balance |
| Slave Driver | SC2; Arabic roster | User calls it Slaver Driver; final display name undecided | Whip visuals and melee; any donor slave-boost mechanic is a separate feature |
| Whirling Dervish | SC2; Arabic roster | Dervish requested | Spin clip is art; multi-target/special damage must be implemented deliberately |
| Cataphract | SC2 Sassanid Knight; Arabic roster | Heavy cavalry | Rider/horse rendering and stats; any charge mechanic needs its own rule/state |
| Brigand | SH3 Outlaw; Brigand Camp | Spear/spear-thrower and weaker, cheaper Men-at-Arms counterpart; **mace+spear** | Equip actual desired weapons, decide thrown-spear cadence, melee/defenses and cheap-cost niche |
| Brigand ranged unit | SH3 Ranger or modified Archer; Brigand Camp | Candidate ranged/hybrid bandit; final name/equipment undecided | Choose donor, avoid confusing existing Ranger, author palette/equipment/stat line |
| Brigand Maceman | SH3 Maceman candidate; Brigand Camp | Possible bandit melee unit | Scope not yet committed; distinct icon/voice/balance |
| Spearman appearance option | SH2 Spearman | Potential opt-in Spearman appearance replacement | **Ordinary Spearman gameplay remains useful**; a skin is distinct from replacing the unit's role |
| Sapper | SC2/SH3 candidate | Possible future addition | Define actual sabotage/demolition mechanics before choosing native carrier |
| Further variants | Existing SC2 counterparts of DE units | Optional visual/gameplay variants | Do not replace originals by default; establish a specific role first |
| Lord models | SC2, SH3 and Stronghold HD | Additional lord appearances | Keep defeat/victory identity; lord portrait/voice/AI are separate assets and systems |
| HD Knight/Swordsman | Stronghold HD | Deferred explicitly | Leave untouched for now |

**Knight names:** The user chose **Champion** for the SH3 sword variant in the final Barracks slot. The SC2 mace specialist remains **Templar**, and the ordinary Knight keeps its familiar name.

A Mongol-style bow/lance cavalry unit is a reasonable historical inspiration: the [North Carolina Museum of Natural Sciences' Genghis Khan exhibition](https://www.naturalsciences.org/exhibits/special-exhibitions/genghis-khan) includes both lances and bows among Mongolian arms. This supports the weapon combination as an inspiration; it does not dictate the mod's armour class, stats, recruitment building or exact animation technique. “Mongol Horseman” is a neutral working name for the hybrid, with the Khan assignment still undecided.

## Buildings, economy and siege

| Feature | Requested intent | Necessary work |
|---|---|---|
| Expanded Barracks | More European units in a compact GUI | Reusable entry registry, pages/tabs, live costs/availability, actual click and rally routing; never assume new native enum values create units |
| Custom building catalog | Space for multiple new structures in gameplay and editor | Paged categories, owner/build permissions, footprint/cost previews, persistent building identities |
| Brigand Camp | Bandit recruitment; optional cheap player-built mercenaries at a fear-factor cost | Separate building identity and roster; define whether penalty is per active camp or per recruited unit; aggregate/reverse penalty on destruction/capture/load without cumulative drift |
| Bedouin Stockade | Possible home for Mongol-style archer/lancer | Assignment still tentative; inspect existing stockade roster and preserve its units |
| SC2 economic buildings absent in DE | Widen the economy | First compare donor buildings against current DE content; choose specific production chains, goods, worker tasks, storage/collision/cost/fire behavior. An imported building sprite does not import production logic |
| Burning Oil/Burning Cart | SC2 siege mechanics | Mobile entity, ignition/impact, area fire, pathfinding/collision, crew and ownership rules; **last phase** |
| Packable Trebuchet | SC2 mobile transport and deployed firing states | Persist packed/deployed state, transition animations, movement prohibition while deployed, range/cooldown/ammunition/crew; **last phase** |

## AI lords, AIVs and presets

Port the SC2 AI lords with new AIV castle plans and unit rosters. The installed SC2 lord definitions include Caliph, Duke, Emperor, Hermit, Jackal, Khan, Pig, Princess, Rat, Richard, Saladin, Shah, Slave King, Sultana, Templar and Wolf, plus generic lords. This list is asset evidence, **not a list of missing DE personalities**. Compare with the installed DE roster before creating duplicates.

Allow optional integration into existing lords, specifically **Wolf and Bullseye recruiting Rangers**. Keep vanilla personalities and existing user presets available. AIV describes a castle plan; it does not by itself add a unit to recruitment, resource purchasing or army composition. Each new lord needs separate checks for portrait/voice, personality, economy, castle construction, army recruitment, tactics and save/load. Existing native AIC fields use native unit types, so custom variants need deliberate identity-aware AI purchase and army policies.

Use versioned, shareable profiles with explicit dependencies. Preview the selected roster and changes before applying a profile; keep per-trail/profile data separated from the user's global Tweaker defaults. Do not assume Serpens APIShared already provides complete unit/building/AI registration.

## Reusable implementation foundation

1. Register stable namespaced unit/building IDs with native carrier, visuals, equipment list, balance policy, allowed buildings and editor presentation. Keep per-instance global IDs as the authoritative identity. No proximity tagging or changing global Archer tables.
2. Make purchase requests explicit about owner, exact building global ID, variant and quantity. Validate all equipment, gold, peasants, permissions and active mod policies before the native transaction. Existing `UnitGoodCosts` exposes four equipment slots, enough for the proposed three-item Men-at-Arms requirement; native horse accounting is a special case, not just a stockpile item.
3. Share HUD hooks and purchase policy dispatch rather than allowing every content pack to detour the same UI independently. Current APIShared recruitment is an Archer-variant carousel and lacks the selected-building contract needed here. Its inspected version also requires SE2.3+, while this prototype targets installed SE1.44. A compatibility adapter or explicit version migration requires testing; no silent upgrade.
4. Separate content assets from runtime mechanics. Adding a portrait/model must not accidentally grant leadership, area attacks, charge, dismounting or a production chain.
5. Add stateful mechanics one at a time. Mount/dismount must preserve owner, exact variant, wounds, selection/orders and save identity; define whether the horse waits, returns to a stable, or must be repurchased. Do not reset HP or create free horses during swaps. Mounted-only pathing and wall access need tests.
6. Treat multiplayer as a later gate. Commands, randomness, identity/state and resources must replicate deterministically; current prototype remains singleplayer.

## Donor evidence and next order

Read-only inventory: `output/expansion-donor-audit/inventory.json` and `inventory.md`, reproducible with `scripts/inventory-expansion-donors.py`.

- SC2 and SH3 installed archives both expose XOR0x55 ZIP containers with Vision model/animation files. Ranger import is proven; compatibility of each additional model is still to be checked. SC2 Men-at-Arms model definition points to the `spearman` donor asset rather than a folder named `man_at_arms`.
- SH3 contains actual Outlaw, Ranger, Archer, Maceman, Knight, horse and Sapper model files. SH3 shared death animations inspected in this session match SC2; the donor Ranger has multiple real arrow-death options.
- SH2 is installed with actual high-detail `light_cavalry`, `horse_archer`, `spearman`, horse, lance and bow files. They are **Granny GR2**, so our Vision importer is not sufficient. See SH2_IMPORT_RESEARCH.md for conversion candidates and proof still needed.
- Donor assets are local game files; a matching filename is not proof of a usable decoded rig or final sprite.

Recommended order: finish Ranger preview decisions and scalable catalogs; prove reusable registration with Conscript; add Men-at-Arms and its fixed-white-cross team mask; add straightforward Arabic/brigand infantry; prove SH2 conversion and mounted rendering; build the shared mount and hybrid cavalry mechanics; then specific economic buildings and AI integration; leave siege until those foundations are tested. Roster balance can develop alongside ports, but no speculative stats are frozen here.

Official donor references: [SC2 manual](https://cdn.akamai.steamstatic.com/steam/apps/232890/manuals/Stronghold_Crusader_2_Manual_EN.pdf), [SH2 manual](https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/40960/manuals/Stronghold_2_Manual_English.pdf?t=1742482046), [SH3 manual](https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/47400/manuals/SH3_EN.pdf?t=1758726085). Donor equipment/abilities inform research; the user's custom equipment and role choices take precedence.
