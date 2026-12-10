# Additive Stronghold unit and building expansion

Updated 2026-10-02 for Champion variants, the Hobilar rouncy and the Mameluk Rider plan. This records the user's requested scope, including tentative ideas. It is a development plan, not a claim that every listed port or mechanic works. Preserve every ordinary DE unit and building. The approved Ranger is the visual baseline; experimental art stays in separate preview folders until selected.

**Installed baseline:** read `installed.json` for the current version; this roadmap does not freeze a build number. The ordinary Barracks has fourteen slots for seven native units, Ranger, Hobilar and five future units; Ranger and Hobilar also have Units-tab editor entries, with no separate custom Barracks. The earlier native Hobilar purchase/horse receipt passed `20260923-033459`; the two-card popup and typed ghost arming/isolation passed `20260923-034631`; isolated Hobilar editor placement and exact-ID map save/load passed `20260923-041302`. These are historical proofs, not the current install's complete QA. Existing-AI integration and the CrusaderDETweaker modded-unit bridge remain separate inactive work. `ISSUES.md` is the current prioritized register; older custom-Barracks references describe superseded prototypes.

## Immediate work

1. Ranger bow: slightly larger, lighter woody brown, modest visible draw flex; preserve grip, arrow release timing, approved camera/body/material lighting.
2. Inspect the perceived small sword sheath. The visible back container may be the quiver; identify the actual mesh before changing it. Keep any quiver-size experiment separate and labelled.
3. Separate ranged death: slightly enlarged donor arrow embedded in the chest, brief authored impact, backward fall. Preserve the approved fall for melee. Add a native-style blood pool only at the final one or two poses and retain it on the corpse. Inspect at game scale and all eight facings before packing/installing.
4. Finish QA of the installed fourteen-slot Barracks and two-button Units-tab popup, then generalize their typed registration and purchase policies for later units/buildings. Reducing slot artwork alone does not create purchase or rally handlers.
5. Complete the already-requested live Swordsman unit-melee update without changing the approved artwork. See RANGER_STATS.md for deployment/acceptance status.

## Confirmed design decisions

- **Spearmen remain useful cheap infantry.** User clarified this explicitly.
- **Men-at-Arms are a more durable Crusader spear-thrower**, requiring **one spear and one leather armour, no sword good**, plus a peasant and a gold cost still to be balanced. They throw spears like Skirmishers, stab with a spear in melee, and draw a short/arming sword from a physical sheath for swing and stab attacks. Use suitable spear-throw audio and metallic Swordsman-style melee clashes. Balance their extra durability against Skirmishers without displacing cheap Spearmen.
- Men-at-Arms clothing has a shaded **white torso with a team-coloured cross** and darker team-coloured sleeves/legs. Hold a white kite shield with its own team-coloured cross in every action, including throw, spear stab and both sword attacks. Prove continuous motion and prop clearance in an offline preview before production sprites. The team regions need a UV-correct DE palette mask; white cloth must remain neutral.
- SC2 Sassanid Knight is called **Cataphract** in this expansion.
- Original Knight remains available. Renaming it Cavalryman was only an idea, not an instruction to change it.
- **Knight Champion variants (author, 2026-10-02):** sword and shield, or longsword on foot. The longsword variant uses lance and shield on horseback. Both variants can mount and dismount. Foot, horseback, walking and loadout-specific attacks need distinct voice pools; see [the new voice plan](EXPANSION_VOICE_PLAN.md).
- **Hobilar mount (author, 2026-10-02):** Crusader light cavalry riding a rouncy. This records the intended horse; it does not change the existing installed horse-payment path.
- **Mameluk Rider (author, 2026-10-02):** Arabian heavy cavalry with horse archery, combining Border Rider and Cataphract roles while exceeding either individually. Melee strength should equal a Crusader Knight, with somewhat higher vulnerability to ranged attacks in the Cataphract style. Ranged attacks gain bonus damage against Crossbowmen and Byzantine Sentinels. Exact numbers and melee equipment remain undecided.
- Siege comes last. Stronghold HD Knight/Swordsman ports are deferred.
- No desktop control or visible application launches. Background conversion and the guarded silent game test script only.

## Unit roster

| Entry | Donor and intended recruitment | Requested role/equipment | Work beyond sprite conversion |
|---|---|---|---|
| Ranger | SC2; ordinary Stone Barracks | Bow+sword; bow and Swordsman unit-melee hybrid | Existing prototype; current refinements above |
| Conscript | SC2; Barracks | Low-end infantry; exact cost/stat line undecided | Distinct identity, DE balance, icon/voices and recruitment |
| Men-at-Arms | SC2 `MAN_AT_ARMS`; Barracks | Sturdy spear-throwing infantry, **spear+leather**, no sword good; sheathed/drawn short sword with swing and stab; metallic melee clash | Two-good purchase; distinct defense/movement; white torso/team cross and darker team sleeves/legs; held kite shield in all actions; offline animation proof first |
| Sergeant-at-Arms | SC2; Barracks | Sergeant requested; cost/stats undecided | Donor leadership/healing effect, if desired, needs an explicit DE rule and separate implementation |
| Templar | SC2 mace Templar; Barracks | Stronger than regular Knight; one Destrier horse at recruitment, then mount/dismount with that horse bound to the unit; excels against heavy armour | Persistent mount state and horse entitlement, rider/horse clips, per-target damage balance |
| Champion | SH3 Knight donor; Barracks | Sword and shield variant, or longsword on foot switching to lance and shield when mounted; one Destrier bound through mount/dismount; earlier light-target specialist role retained pending balance | Persistent mount state, equipment variants, separate voice pools and weapon readability; user selected the Champion name |
| Hobilar | SH2 light cavalry; ordinary Stone Barracks dev candidate | Mounted light cavalry on a **rouncy**, **spear+horse+leather**, provisional 30 gold | GR2 import, exact Knight-target render, private atlas, typed identity, GUI/editor routes and native horse receipt are installed; purchase/link passed `20260923-033459`, popup/ghost routing passed `20260923-034631`. Actual editor spawn, visible motion/UI, final balance, AI, rouncy recruitment integration and any dismount system remain pending. |
| Mongol-style Horse Archer | SH2 Horse Archer candidate; perhaps Bedouin Stockade | Mounted archer; Khan relationship undecided | Granny import and palette, horse/rider aim directions, native mounted firing mapping |
| Mounted archer/lancer hybrid | SH2 Horse Archer body with Hobilar lance/animations proposed | Premium light cavalry combining bow and lance; equipment/cost undecided | First prove compatible skeleton/retargeting; moving fire plus melee weapon switching, facing, target/range transitions and balance |
| Mameluk Rider | Donor and Arabian recruitment building undecided | Heavy horse archer with Crusader Knight-equivalent melee; Cataphract-style ranged vulnerability; bonus ranged damage against Crossbowmen and Byzantine Sentinels | Mounted bow/melee states, exact-target damage rules, movement/attack voice pools, equipment, cost and balance validation |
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
| Expanded Barracks | More European units in a compact GUI | Installed one-row fourteen-slot baseline now includes Ranger and Hobilar typed routes plus five disabled future slots. Continue reusable registration, live cost/availability and rally routing; never assume new native enum values create units. |
| Destrier and Rouncey Stables (later) | Rename the current Stable **Destrier Stable**; add a **Rouncey Stable** for future Hobilar horse supply | Rouncey building costs 200 gold and continuously refills a pasture of up to 10 horses per building, more slowly than the current Stable; multiple buildings increase throughput. Add a distinct Rouncey horse icon and equipment/availability display in the Barracks before changing Hobilar recruitment. No change to the current installed Hobilar path now. Templar/Champion consume one Destrier horse at recruitment; that horse remains bound through mount/dismount. Exact rate, art, AI and save/load still need design and QA. |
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

## Optional Arabian and Bedouin faction addon — later idea

Tracked in [GitHub issue #2](https://github.com/Ensrick/CrusaderDE-Expansion-mod/issues/2)
and local `ADDON-01` through `ADDON-04`.

**Design goal:** give each lord culturally appropriate peasants, workers, voices, portraits
and military presentation while keeping recruitment choices balanced. Preserve existing
European culture for European lords; do not turn an Arabian or Bedouin lord's own troops
into the easy mercenary shortcut merely because the native game prices them in gold.

The author proposed a **separate, opt-in Arabian-themed addon** for Arabian lords. It would
replace the appearance of the ordinary peasant and all worker-peasant roles with Arabian
versions, and give those peasants/workers matching voice lines and selection portraits.
For Arabian owners, the Barracks should show **scimitars and lamellar armour** in place of
European swords and shields. **Bedouin lords need a similar system**, with their own
appropriate worker looks, voices, portraits, equipment presentation and balance decisions
to be designed later. Do not assume every Arabian asset or cost maps directly to Bedouin.

The addon also changes recruitment costs. For an Arabian lord, Arabian units should consume
weapons and armour instead of remaining purely gold-hired mercenaries, while Crusader units
should have a gold-paid mercenary role. **Keep each unit in its existing recruitment building.**
The author explicitly rejected a literal full cost swap: actual gold/equipment mixes,
production requirements and prices must be balanced unit by unit. Apply the same design
approach to Bedouin lords rather than copying an untested price matrix. European-lord costs
and the current installed build remain as-is.

Provide an **optional configurable mercenary gold premium** during that balance pass.
In a gold-rich deathmatch, instant mercenary hiring can outpace weapon/armour production
and even undercut buying equipment. Choose the premium only after comparing real costs and
wait times, and define which owner/roster pairs count as mercenaries. Leave standard
prices unchanged when this option is off; do not freeze a percentage from this idea alone.

For an Arabian lord's **Crusader mercenaries**, use the existing Definitive Edition
Knight and Swordsman sprites. Create cross-free mercenary skins for the expansion's
European custom units: normally a solid team-colour outfit, while the Ranger keeps its
team-coloured arms and legs with the cross removed. Treat them as owner-scoped variants
of the units, with matching animation frames, portraits/icons and team masks, rather than
global replacements. Bedouin lords need a comparable presentation; their exact skins are
still open. Keep the standard Crusader art for European owners.

When this is scheduled, inventory the worker variants, animation/atlas sets, speech events
and portrait surfaces; determine Arabian/Bedouin owner rules (including player-controlled
cases), source or commission voice/art with recorded permissions, and test mixed-faction
maps and save/load. Decide whether scimitar/lamellar are **new goods** or faction-specific
presentation for existing goods, then specify production, stockpile and AI purchase
behavior. Track worker art, balanced costs, cross-free mercenary visuals and the optional
price premium separately as `ADDON-01` through `ADDON-04` in `ISSUES.md`, and QA them one
change at a time. **No implementation or further feasibility work is scheduled now.**

## Reusable implementation foundation

1. Register stable namespaced unit/building IDs with native carrier, visuals, equipment list, balance policy, allowed buildings and editor presentation. Keep per-instance global IDs as the authoritative identity. No proximity tagging or changing global Archer tables.
2. Make purchase requests explicit about owner, exact building global ID, variant and quantity. Validate all equipment, gold, peasants, permissions and active mod policies before the native transaction. Men-at-Arms use two goods (spear and leather armour); their carried sword has no sword-good purchase cost. Existing `UnitGoodCosts` exposes four equipment slots for future designs; native horse accounting is a special case, not just a stockpile item.
3. Share HUD hooks and purchase policy dispatch rather than allowing every content pack to detour the same UI independently. The inspected APIShared recruitment prototype is an Archer-variant carousel and lacks the selected-building contract needed here. The project now targets installed SHCDE-SE 2.8.x, so its old SE2.3+ floor is no longer the blocker; interface coverage and coexistence still require an explicit compatibility design and tests.
4. Separate content assets from runtime mechanics. Adding a portrait/model must not accidentally grant leadership, area attacks, charge, dismounting or a production chain.
5. Add stateful mechanics one at a time. For Templar and Champion, consume one horse on recruitment, then keep that entitlement bound to the exact unit across mount/dismount and save/load; do not return it to a Stable or charge again per toggle. Preserve owner, variant, wounds, selection/orders and identity. Do not reset HP or create free horses during swaps. Mounted-only pathing and wall access need tests.
6. Treat multiplayer as a later gate. Commands, randomness, identity/state and resources must replicate deterministically; current prototype remains singleplayer.

## Donor evidence and next order

Read-only inventory: `output/expansion-donor-audit/inventory.json` and `inventory.md`, reproducible with `scripts/inventory-expansion-donors.py`.

- SC2 and SH3 installed archives both expose XOR0x55 ZIP containers with Vision model/animation files. Ranger import is proven; compatibility of each additional model is still to be checked. **Correction 2026-09-23:** SC2 `definitions/models.xml` maps `MAN_AT_ARMS` to the distinct `meshes/characters/man_of_arms/man_of_arms.high.model`, not the `spearman` donor stated in an earlier audit. `actors.xml` maps `Manatarms` to `MAN_AT_ARMS`.
- SH3 contains actual Outlaw, Ranger, Archer, Maceman, Knight, horse and Sapper model files. SH3 shared death animations inspected in this session match SC2; the donor Ranger has multiple real arrow-death options.
- SH2 is installed with actual high-detail `light_cavalry`, `horse_archer`, `spearman`, horse, lance and bow files. The Python Granny importer and mounted 2.5D pipeline are proven for the installed Hobilar candidate. That does not automatically prove compatible skeletons, animation maps or gameplay routes for Horse Archer, Spearman or later SH2 units.
- Donor assets are local game files; a matching filename is not proof of a usable decoded rig or final sprite.

Recommended order: finish Hobilar editor/visible QA and capture its reusable Knight-carrier lessons; stabilize typed registration with Conscript; add Men-at-Arms and its white-torso/team-cross mask; add straightforward Arabic/brigand infantry; extend the proven SH2 render path to Horse Archer only after its own rig/action audit; then build shared mount and hybrid-cavalry mechanics, economic buildings and AI integration. Leave siege until those foundations are tested. Roster balance can develop alongside ports, but no speculative stats are frozen here.

Official donor references: [SC2 manual](https://cdn.akamai.steamstatic.com/steam/apps/232890/manuals/Stronghold_Crusader_2_Manual_EN.pdf), [SH2 manual](https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/40960/manuals/Stronghold_2_Manual_English.pdf?t=1742482046), [SH3 manual](https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/47400/manuals/SH3_EN.pdf?t=1758726085). Donor equipment/abilities inform research; the user's custom equipment and role choices take precedence.
