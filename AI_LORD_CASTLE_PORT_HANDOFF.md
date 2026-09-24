# AI lords, SC2 castles, and custom-unit rosters — research handoff

Status: **offline research and donor inventory only**, 2026-09-24. No lord,
castle, AI-wave, or defense policy was installed or tested in game. Keep this
separate from the selected Men-at-Arms art/audio work and the current GuiOnly
build. Track implementation under `AI-01` (new lords), `AI-02` (castle/army
integration), `AI-03` (equipment economy), and `MVP-04` (the staged
Wolf/Bullseye Ranger addon) in `ISSUES.md`.

## Source evidence

The user's installed SC2 `assets/assets.v` is the XOR-`0x55` ZIP decoded by
`probe_shc2.py` into the ignored `output/shc2-assets.zip`. Run
`py -3.13 scripts/inventory-shc2-castles.py` to regenerate the **ignored**
`output/shc2-castle-inventory/manifest.json` from that archive. The decoded
archive SHA-256 for this inventory is
`2da6d66f1d52a90c0e8050ce81a0bb5a84ab90b2cbcbb1085893b06141f91864`.
No donor XML is committed.

The inventory proves **120 XML castle plans for 16 named SC2 lords**. Bank
`001` has five sizes for each lord; bank `000` adds a second five-size set
for eight of them. Across the plans there are 4,816 building entries, 2,505
wall entries, and 6,989 defense/harass/patrol markers. There are 57 distinct
SC2 building names. For example, `castles/001/templar_medium.xml` contains
62 ordered `<turn>` elements, 50 buildings, 12 walls, and 49 markers. Its
keep is at `(19000,19200,0)` in SC2 world coordinates. The XML explicitly
preserves build order and rotation; it is **not** a DE AIV file.

The sixteen donor names are Caliph, Duke, Emperor, Hermit, Jackal, Khan, Pig,
Princess, Rat, Richard, Saladin, Shah, Slave King, Sultana, Templar, and
Wolf. Six names (Caliph, Pig, Rat, Richard, Saladin, Wolf) already exist in
DE's `Enums.AILords`; the other ten are candidates for new lord packages.
This is a roster comparison, not proof that each donor personality has all
needed media or DE-compatible behavior.

Do not duplicate community work blindly: another author has already released
nine SC2-inspired custom lords through DE's official editor: [Slave King](https://steamcommunity.com/sharedfiles/filedetails/?id=3693569091),
[Hermit](https://steamcommunity.com/sharedfiles/filedetails/?id=3693580632),
[Princess](https://steamcommunity.com/sharedfiles/filedetails/?id=3693585205),
[Sultana](https://steamcommunity.com/sharedfiles/filedetails/?id=3696010163),
[Emperor](https://steamcommunity.com/sharedfiles/filedetails/?id=3696015234),
[Duke](https://steamcommunity.com/sharedfiles/filedetails/?id=3696022380),
[Templar](https://steamcommunity.com/sharedfiles/filedetails/?id=3713490545),
[Khan](https://steamcommunity.com/sharedfiles/filedetails/?id=3713494108), and
[Jackal](https://steamcommunity.com/sharedfiles/filedetails/?id=3713498790).
These are redesigns using DE's available unit roster, not verified imports
of the SC2 XML or integration with this mod's exact custom troops. Treat them
as design references or optional user subscriptions; do not copy their files
without the creator's permission. [The creator says](https://www.reddit.com/r/stronghold/comments/1s5f12a/remake_of_all_9_unique_ais_from_stronghold/)
they treat SC2 Shah as represented by DE's Sultan, so Shah is not in that
nine-item series. Our local archive does contain separate Shah castle plans;
whether to make him a distinct DE lord remains a design choice.

## DE interfaces already available

The installed local Script Extender source is commit `5b4d48e`. Its
[`extended-ai-modding.md`](https://gitlab.com/rawra-stronghold-crusader/shcde-script-extender/-/blob/main/docs/guides/extended-ai-modding.md)
describes a custom-lord folder with `info.json`, `lordmeta.json`, an optional
`init.lua`, and local portrait/audio/video overrides. That provides the lord's
name, portrait, speech, and Lua entry point. It does **not** convert SC2's
castle plan or combat policy automatically. The source enum has eight
`SK_X1`–`SK_X8` custom slots; verify named-lord-to-slot assignment and
per-match limits before packaging several new lords.

The Script Extender's
[`asset-api.md`](https://gitlab.com/rawra-stronghold-crusader/shcde-script-extender/-/blob/main/docs/guides/asset-api.md)
loads `Override/AIV/SK_<LORD>_<index>.aivjson` and
`Override/AIC/SK_<LORD>.baic`. Its
[`AIVDecoder`](https://gitlab.com/rawra-stronghold-crusader/shcde-script-extender/-/tree/main/src/SHCDESE.AIVDecoder)
round-trips DE `.baiv` and `.aivjson`; each JSON frame has an `itemType`,
one or more `tilePositionOfsets`, and a pause flag, with separate misc items.
Its
[`AICDecoder`](https://gitlab.com/rawra-stronghold-crusader/shcde-script-extender/-/tree/main/src/SHCDESE.AICDecoder)
converts native 1508-byte `.baic` to editable `.lordjson` and back. AIC fields
include defensive troops, harassment troops, siege roles, starting troops,
production rates, and wave multipliers. In the SE loader, AIV/AIC override
filenames are keyed to the **native lord enum**; safe per-name routing of
several custom `SK_Xn` lords is not yet proven.

## Why an AIV and a roster are different work

SC2 XML uses world positions, named 3D buildings, wall segments, and placed
defense markers. DE AIV uses tile offsets and `eMappers` item IDs. A converter
needs a measured coordinate origin, scale and rotation; a mapping for all
used buildings and wall variants; footprint/terrain validation; and a way to
translate or deliberately reauthor defense markers. Some SC2 entries (for
example `CrusaderWatchTower`, `ArabicWatchTower`, `ManTrap`, and `StakeTrap`)
have no **verified** DE mapper mapping yet. A valid JSON round trip would
prove serialization only, not that the AI can build or defend the result.

An AIV specifies construction order; the AIC and runtime AI select troop
types and attack behavior. Native AIC troop fields use native unit IDs, not
the mod's exact Ranger/Hobilar/Men-at-Arms identities. The staged
`runtime/RangerAiAddon.cs` has a named Wolf/Bullseye profile, affordability
checks, and paid Ranger recruitment at an owned Barracks, but
`runtime/RangerPrototype.csproj` excludes it from the default GuiOnly build.
`AI_LORDS.md` traced the native AI recruit loop: it assigns a defense, raid,
or siege role **after its own purchase returns a unit ID**. The staged timer
addon buys separately, so its Rangers have no proven route into those roles.
Treat it as an inactive prototype. The recommended route is exact, cost-correct
conversion of selected native Archer/Knight purchases for configured lords,
with native role assignment observed in a headless proof.

## Smallest safe implementation sequence for Claude

1. **Prove one DE AIV decode/re-encode** from a native export using the SE
   tools, then record `itemType`/tile-offset semantics and a measured
   SC2-to-DE grid transform. Keep source XML and resulting draft AIV local.
   `SC2_CASTLE_AIV_CONVERSION_FEASIBILITY.md` records the source lattice,
   target format, and missing transform. Firefly's separate
   [Castle & CPU Lord Editor](https://steamcommunity.com/sharedfiles/filedetails/?id=3669320761)
   can author/review DE `.aivjson` and `.lordjson`; it does not advertise a
   direct SC2 XML import.
2. **Pilot one donor castle**, preferably Templar's `tiny` or `small` bank
   `001` plan. Map only its actual building set, preserve turn order, then
   check footprints, walls, gates, economic buildings, and defense positions
   in a controlled headless map. Unsupported features require an explicit
   substitute or omission record; no guess at mapper IDs.
3. **Package one new lord** with the official editor's `CustomLords`
   `.lordjson` and the validated AIV, deriving the AI policy from a suitable
   DE baseline. Add the SE `extended_lord_example` metadata and media overrides
   where its portrait, voice, or Lua hooks are needed; a new stock-editor lord
   otherwise uses generic voice/video. Confirm its per-player `SK_Xn` slot at
   runtime so overrides do not collide. Prove singleplayer save/load first;
   multiplayer determinism belongs to the later `NET-01` gate.
4. **Integrate one existing lord's custom troops** separately, beginning
   with Wolf's native Archer purchases. Follow the purchase-level design in
   `AI_LORDS.md`: convert only a configured share into Rangers under their
   actual gold/bow/sword costs; leave ordinary Archers available. Assert exact
   global-ID identity and native assignment to a defense, raid, or siege
   tribe. Bullseye first needs an Archer carrier in its AIC roster. Check bows,
   swords, peasants and gold under real AI production/trade; otherwise a
   lord may be configured to want Rangers but be unable to buy them.
5. Generalize the roster/profile schema to Hobilar, Men-at-Arms, Templar,
   and Champion only after each unit's own recruitment and mount-state
   contracts pass. Keep castle AIV, AIC economy, and exact-identity roster
   policies independently optional so other mods can combine them.

Acceptance is a headless construction/recruitment/tribe-order/save-load
proof plus the author's later visible game QA. The current evidence is the
donor inventory and code audit alone. Do not install a combined AI change
while another unit's art is awaiting its one-issue QA pass.
