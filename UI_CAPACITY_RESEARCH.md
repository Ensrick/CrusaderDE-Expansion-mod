# Expanded recruitment and building catalogs

**Current installed follow-up (0.8.12):** the ordinary European Barracks has one row of fourteen
slots: seven native units, Ranger, Hobilar and five planned entries. Ranger and Hobilar use typed
custom routes; the planned entries remain disabled as **Coming later**. Hobilar has installed
neutral/mask team art for its normal/hover Barracks card, editor button, selected detail portrait and
normal/hover selection shield. The small editor popup is 124×65 with side-by-side 56×57 Ranger and
Hobilar buttons and appears only on the native European **Units** tab. See the
[current implementation contract](ui-research/EUROPEAN_BARRACKS_MVP.md). Hidden run
`20260923-033459` proves one paid native Hobilar purchase and horse receipt. Hidden editor run
`20260923-034631` proves the two-card Units-only gating in fresh and reloaded editors, typed Hobilar
Knight ghost arming, and ordinary-Knight scope clearing. Isolated run `20260923-041302` proves an
actual Hobilar editor spawn and exact-ID map save/load beside an ordinary Knight. It does not show
rendered ghost pixels, and none of the installed Hobilar GUI surfaces has received
user-visible QA.

The sixteen-slot, two-row, paged-catalog and separate Ranger Barracks ideas below are obsolete
proposals retained as historical design research. Their original prototype dimensions and action
plans do not describe the installed 0.8.12 UI. The linked fourteen-entry preview is also an earlier
offline composition, not a current game screenshot.

**Source audit and offline proposal, 21 September 2026. Nothing in this research changes the installed game or the approved Ranger artwork. The proposed expanded native roster has not been tested in the game.**

The interface can be extended. The smallest safe implementation is a new paged catalog injected beside the existing Barracks panel, retaining the original seven-unit panel on a **Standard** tab. A **Custom** tab uses independently registered entries and the existing exact-building Ranger purchase path. A later **All** view can display native and custom entries together, but each entry must keep its own availability and recruitment policy.

Making the existing seven pictures smaller is useful for modest expansion, but it does not create more working recruitment slots. The native controller names and updates each of those seven controls explicitly. The stone frame also has seven arches baked into its texture.

## Historical offline comparison

- [Interactive capacity review](output/ui-capacity-review/index.html): page through 32 or 39 placeholder entries, compare combined versus separate tabs, and inspect a building-catalog example. Buttons only update this offline preview.
- [Comparison SVG](output/ui-capacity-review/layout-comparison.svg) and [PNG](output/ui-capacity-review/layout-comparison.png).
- [Extraction provenance](output/ui-capacity-review/reference-assets.json): actual local UI-MasterAtlas portraits, frame and stone-barracks build icon. Ranger uses a derived preview portrait from the existing prototype icon: its solid alpha bounds (threshold230) plus a two-pixel edge guard remove empty canvas and the lower shadow. The 96 × 96 source becomes a 33 × 75 crop at `[30,4,63,79]`, then uniformly fits the same portrait area as the native figures. Compact cards use the same upper62% crop for all eight portraits. The source icon's SHA-256 is recorded and checked unchanged; no color, silhouette or aspect-ratio edits are made. These crops and numbered future entries are illustrative, not installed assets.

The native row in the comparison is reconstructed from source dimensions and actual art, not a captured game screenshot. Equipment icons, rally flags and all native hover states are not reproduced in the offline drawing. All proposals preserve the 800 × 195 logical panel footprint; the diagram shows the right-hand building-context area separately instead of assuming it is free roster space.

| Layout | Actual or proposed card geometry | Visible entries | 32 total entries | 7 native + 32 custom |
|---|---|---:|---:|---:|
| Native Barracks | Archer 53 × 120; six other click targets 72 × 120 | 7 | Not a generic list | Not a generic list |
| Smaller single row | 10 × 52 wide + nine 2-unit gaps = 538; height 96 | 10 | 4 pages | 4 pages |
| Compact two-row catalog | Eight 64 × 58 cards per row; 4-unit gaps; 540 × 120 total | 16 | 2 pages | 3 pages in All view |
| Separate Standard / Custom | Original seven on Standard; 16 custom per page | 7 or 16 | Depends on split | Standard + 2 Custom pages |

The 64 × 58 proposal is close to the **native 56 × 57 stone-barracks building button**, rather than an arbitrarily tiny target. It needs compact portrait crops, abbreviated labels with full hover names, and a shared cost/equipment line. Full-height figures become too small when simply scaled into two rows. The diagram makes that tradeoff reviewable; final readability still needs in-game checks at the user's UI scale and with longer translations. Putting all 32 entries into one 540-wide row allows only about 17 units of width per entry, which is not a practical portrait button.

## Historical native-UI audit

### Barracks: seven independent controls

[HUD_Buildings.xaml](vendor/runtime-research/Serpens66/_inspect/CrusaderDE-Native-Baseline/sem/FBCB9319/resources/xaml/Assets/GUI/XAMLResources/HUD_Buildings.xaml:49) declares `InBuildingLayoutRoot` and `BarracksPanel` as **800 × 195**. The seven click areas start at x = **19, 89, 167, 246, 323, 400, 474**, all have height 120 and bottom margin 47. The last right edge is x546. The practical recruitment strip is about 540 wide, not all 800.

Each slot has a transparent clickable `Button` using `ButtonCreateTroopCommand` and a specific `CHIMP_TYPE_*` string. A separate named `ToggleButton` displays normal/hover/disabled art and is not hit-testable. Portraits bind to `UIButtonsO001`, `O004`, `O007`, `O010`, `O013`, `O016`, `O019`; their heights range from 104 to 137. Changing only the clickable rectangle would leave the artwork and native hover/disabled state in the old location.

There are also **seven separate 19 × 19 rally buttons**, with native mapper IDs corresponding to the original troop classes, plus **nine 50 × 52 equipment/horse cells** at the bottom. A dense replacement must account for those controls and their current bindings. Custom variants sharing Archer cannot acquire an independent native rally category merely by duplicating Archer's flag button.

[HUD_Buildings.cs](vendor/runtime-research/Serpens66/_inspect/AssemblyCSharp/CrusaderDE/HUD_Buildings.cs:442) calls `FindName` separately for the seven recruitment art controls. [FatControler.cs](vendor/runtime-research/Serpens66/_inspect/AssemblyCSharp/FatControler.cs:1364) updates those references individually, checks live gold/equipment and availability, and updates the seven `Show_Barracks...` properties. An injected UI should retain those objects and their names; arbitrary per-frame visibility/enabled edits may be overwritten by the native refresh.

[MainViewModel.ButtonCreateTroop](vendor/runtime-research/Serpens66/_inspect/AssemblyCSharp/CrusaderDE/MainViewModel.cs:35795) switches over known troop types, checks their availability and enabled state, then invokes `GameAction(MakeTroop, amount, chimpType)`. Its public `ButtonCreateTroopCommand`, `ButtonTroopCreateEnterCommand` and leave command are reusable for the seven native entries. Keeping this path retains native Shift/Ctrl behavior and scenario restrictions. Passing an invented unit string does not add a unit type.

### Construction and editor catalogs

[HUD_Main.cs](vendor/runtime-research/Serpens66/_inspect/AssemblyCSharp/CrusaderDE/HUD_Main.cs:128) has `buildButtons[588]`, indexed by existing structure IDs, and `BuildIconLists[23,17]`. `SetupNewBuildScreen` actually loops over those 23 categories and 17 entries ([line2284](vendor/runtime-research/Serpens66/_inspect/AssemblyCSharp/CrusaderDE/HUD_Main.cs:2284)); zero/missing entries terminate a category. Those array sizes are not 588 available custom slots. Existing controls are explicitly assigned by name and native structure ID.

The stone-barracks button is [56 × 57](vendor/runtime-research/Serpens66/_inspect/CrusaderDE-Native-Baseline/sem/FBCB9319/resources/xaml/Assets/GUI/XAMLResources/HUD_Main.xaml:318). A paged custom building catalog can reuse that scale without extending native structure enums or replacing one of the native build pages. Editor troop placement, editor building placement and paid gameplay construction must remain distinct actions; a troop recruitment card is not a map-editor placement command.

## Historical injected-Ranger prototype (superseded)

[RangerHudAdapter.cs](ui-research/RangerHudAdapter.cs:226) already injects Noesis controls into `HUD_Main.LayoutRoot` and `HUD_Buildings.InBuildingLayoutRoot`. Its custom catalog does not consume `buildButtons` slots. Current dimensions are a 168 × 24 toggle, a 312 × 76 editor catalog (160 wide in gameplay), 144 × 60 catalog cards with 48 × 50 images, and a selected Ranger Barracks overlay 512 wide with minimum height126. There is no generic roster collection or page model yet.

The production integration already provides the important custom actions:

- `BeginRangerUnitPlacement()` and `BeginRangerBarracksPlacement()` select the existing scoped placement paths.
- `SelectedBuildingId()` reads `lastGameState.in_structure`; identities then validate the live native global ID.
- `NativeRangerRecruitment.CanRecruit(barracksId)` queries actual native affordability with the Ranger's scoped costs.
- `RequestRecruitment(barracksId, amount)` queues a request carrying the exact building ID/global ID and validates ownership, life state, the Ranger Barracks identity and singleplayer mode. It must **not** be followed by another `GameAction(MakeTroop)`.

[NativeRangerRecruitment.cs:236](runtime-research/NativeRangerRecruitment.cs:236) is explicit about that last constraint. The current HUD callback's ordinary-Archer action is a fallback; the integrated runtime dispatches the exact custom purchase instead.

**Building-context caveat:** today `CanRecruit` and `RequestRecruitment` require `isRangerBarracks`. Ordinary native `MakeTroop` uses the ordinary native barracks registry. Showing both policies on the same page does not make both produce from the currently selected custom building. The first implementation should show entries only for compatible production buildings, or display incompatible entries disabled with a short reason. Allowing Ranger purchase at an ordinary Barracks, or native troop purchase at Ranger Barracks, is a separate production-origin policy change requiring tests. Do not silently recruit the native seven at a different ordinary Barracks elsewhere on the map.

## Historical Serpens APIShared audit

This audit reads the local current source, **APISharedPlugin 0.3.7**; its README still says0.3.6. The plugin requires SE2.3.0 minimum and migration documentation targets2.6.0. The installed Ranger prototype originally targets SE1.44. This source is evidence of an extension approach, **not a confirmed drop-in dependency** for the current installation.

| Surface | Current local capability | Consequence for a larger roster |
|---|---|---|
| Recruitment | European Archer variants only; previous/next carousel on the existing Archer button | Does not provide sixteen simultaneous cards or a generic building roster |
| Selection | 8 visible entries per page; custom categories are paged | Can represent more than eight custom categories without reallocating native type IDs |
| Control groups | 10 groups; 4 category icons visible per group, remainder aggregated | 32 types can belong to a group, but all32 cannot have separate visible group icons at once |
| Army report | Creates every nonempty custom category, 64 × 76 plus 4-unit margins each side | No category cap in C#, but current horizontal host needs wrap/scroll/paging; 32 entries would consume2304 logical units |
| Unit details | One current-unit image, tint and description | No general custom stat schema or mounted-state action model |
| Custom buildings | No building matcher/selected-building contract in UnitHud | Needs a separate catalog/production-context contract |

Sources: [UnitHudPresentationCapability constants](vendor/runtime-research/Serpens66/APIShared/src/UnitHudPresentationCapability.cs:22), [Archer-only registration](vendor/runtime-research/Serpens66/APIShared/src/UnitHudPresentationCapability.cs:318), [selection paging](vendor/runtime-research/Serpens66/APIShared/src/UnitHudPresentationCapability.cs:462), [control-group truncation](vendor/runtime-research/Serpens66/APIShared/src/UnitHudPresentationCapability.cs:769), [army entries](vendor/runtime-research/Serpens66/APIShared/src/UnitHudPresentationCapability.cs:1314), [patched horizontal army host](vendor/runtime-research/Serpens66/APIShared/Patches/Assets/GUI/XAMLResources/HUD_Buildings.xaml:3).

Categories use an owner-local stable ID and a matcher receiving GameId, GlobalId, native type, owner and alive state. Overlapping claims fall back to vanilla classification. Those presentation APIs can be used independently of recruitment.

The [recruitment ticket](vendor/runtime-research/Serpens66/APIShared/src/UnitHudContracts.cs:200) has owner/category/player/base type/amount, **no selected building/global ID**. The [GameAction hook](vendor/runtime-research/Serpens66/APIShared/src/UnitHudPresentationCapability.cs:706) notifies its handler and always invokes the original native purchase afterward. It leases one shared recruitment context for10seconds. Therefore registering the existing direct Ranger purchase as that callback could buy twice and cannot express Ranger Barracks origin faithfully. The proposed generic roster should use its own exclusive dispatch contract; it should not repurpose this notification callback as a custom purchase override.

## Superseded implementation proposal

1. **Generic catalog, two live providers.** Refactor only `ui-research/RangerHudAdapter.cs` into a paged Noesis view backed by stable entries. Keep the original `RefBarracksPanel` intact and reachable via Standard; reuse the existing Custom toggle and current placement/purchase callbacks. Initially register the seven native types and Ranger only. Empty future slots are for this offline review, not the shipped catalog.
2. **Preserve the native route.** Native entries retain their exact command parameter, image/hover bindings, scenario visibility and native enabled state. The initial Standard view can be the untouched native panel. Compact proxies, if added, invoke the existing `MainViewModel.ButtonCreateTroopCommand` and enter/leave commands; they do not duplicate cost logic or modify native type tables.
3. **Keep custom purchase exclusive and contextual.** Ranger cards call `CanRecruit` and then `RequestRecruitment` once. Capture the production building's current native/global IDs when clicking and revalidate when executing. Page/tab changes do not reserve a peasant, change the selected building or arm placement. Clear stale selection/action state on map changes and disposed HUDs.
4. **Reuse catalog visuals for construction/editor.** Separate entry action types select editor unit placement, editor building placement or paid gameplay building placement. Keep the native build pages intact. A future Brigand camp gets a stable custom building key, real per-instance identity and a roster provider; it does not borrow the ordinary Barracks singleton or occupy an invented native array index.
5. **Add broader presentation deliberately.** Unit selection paging, control-group summaries and army-report paging/wrapping must understand the same stable custom category key. Mounted/on-foot status should normally be a state/action of an existing identity, not an extra recruitment button, unless there is genuinely a separately recruitable type. A dismount must not lose the saved category or counted unit; its behavior/assets and native carrier compatibility are separate from this layout task.

Suggested new local interfaces, not existing APIs: `CatalogEntry` (stable owner/key, label/icon, category/order), `CatalogContext` (game/editor mode, player, selected building ID **and global ID**), `Availability(context)` (enabled/reason/live cost), and an **exclusive** `TryExecute(context, quantity)` action. Keep native command forwarding and custom direct purchase as different implementations of that action. A building-entry registry and a unit-entry registry can share a page renderer without pretending recruitment and placement are the same operation.

Files likely changed in an implementation: `RangerHudAdapter.cs` plus a new catalog view/model; `Plugin.cs` only to register providers and lifecycle callbacks. `NativeRangerRecruitment.cs` and `NativeRangerPlacement.cs` can stay unchanged for the current Ranger-only production policy. Broadening which buildings may recruit which units would explicitly require those production contracts to change. APIShared upstream work would need selected-building context and exclusive handled/not-handled purchase semantics, plus a roster collection, before replacing the local purchase integration.

## Historical acceptance checklist

The review assets were generated by local scripts and inspected as images. `validate_review.py` passed: it verified seven native recruit controls and seven distinct rally controls, all quoted click-target dimensions, valid SVG XML, JavaScript syntax, and all 22 local source/artifact links. [source-layout.json](output/ui-capacity-review/source-layout.json) records the extracted native attributes. No game or browser was launched; interaction inside Noesis was not established by this mockup. This was a pre-implementation checklist and is not evidence for the installed Hobilar route.

A functioning implementation should prove all seven native recruit commands remain reachable; native gold/equipment/peasants, scenario locks and Shift/Ctrl behavior stay correct; Ranger costs are deducted once from the correct selected custom building; ordinary barracks registry/original units remain intact; page switches do not trigger purchases; editor placement keeps its exact identity; and saved custom types still appear correctly in selection and army summaries. Verify smaller buttons at normal/large UI scales, translated labels, hover/disabled states and keyboard navigation. Retain the existing paid-recruitment/save/load and ordinary-unit controls rather than replacing them with a UI-only test.
