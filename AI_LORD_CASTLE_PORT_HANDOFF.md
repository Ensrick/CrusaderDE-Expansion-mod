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
`runtime/RangerAiAddon.cs` already has a named Wolf/Bullseye profile,
affordability/quota checks, and paid Ranger recruitment at an owned Barracks,
but `runtime/RangerPrototype.csproj` excludes it from the default GuiOnly
build. Its comment and `runtime-research/HeadlessRangerAiAudit.cs` explicitly
leave **native army adoption** as a separate test. Do not call the unit an
attack-wave or castle-defense troop until the tagged global ID is observed
receiving native tribe orders or occupying the intended defense role.

## Smallest safe implementation sequence for Claude

1. **Prove one DE AIV decode/re-encode** from a native export using the SE
   tools, then record `itemType`/tile-offset semantics and a measured
   SC2-to-DE grid transform. Keep source XML and resulting draft AIV local.
2. **Pilot one donor castle**, preferably Templar's `tiny` or `small` bank
   `001` plan. Map only its actual building set, preserve turn order, then
   check footprints, walls, gates, economic buildings, and defense positions
   in a controlled headless map. Unsupported features require an explicit
   substitute or omission record; no guess at mapper IDs.
3. **Package one new lord** with the SE `extended_lord_example` pattern:
   own `info.json`/`lordmeta.json`, portrait, speech, an AIC derived from a
   suitable DE baseline, and the validated AIV. Confirm the custom slot
   used at runtime so packages do not fight over `SK_Xn` overrides. Confirm
   save/load and multiplayer determinism before wider distribution.
4. **Integrate one existing lord's custom troops** separately, beginning
   with the staged Wolf/Bullseye Ranger profile. Preserve native Archers.
   Assert one paid recruit with exact global-ID identity, then observe its
   assignment to a native attack tribe and a defense position. Check bows,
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
