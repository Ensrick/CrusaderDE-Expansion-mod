# Hobilar Barracks and map-editor UI route (0.8.5 dev source candidate)

The integration branch wires `HobilarUiRoute` from `Plugin.cs` into the existing European Barracks
row and small map-editor popup. Six Barracks/editor neutral/mask PNGs and six selected-unit PNGs are
staged in `ui-research/Assets`. The card becomes live only when the complete private Knight atlas,
typed recruiter, selected-unit art and route preflight are ready; otherwise it stays disabled.
`installed.json` still records Ranger 0.8.4 without Hobilar. Ranger and all seven stock cards retain
their existing command paths. Headless and user-visible checks of this route are pending.

## Activation contract

`RangerHudAdapter` accepts an optional final `HobilarUiRoute` constructor argument. The route requires all of these together:

- `IsRuntimeReady`: true only when typed `sh2:hobilar` identity, the file-44 atlas/ghost route, scoped recruitment, selected-unit art/service, and a singleplayer game state are ready.
- Six approved PNG paths: a neutral portrait and a matching R-selection mask for each of normal Barracks, hovered Barracks and editor button. `BarracksNeutralIconPath`, `BarracksTeamMaskPath`, `BarracksHoverNeutralIconPath`, `BarracksHoverTeamMaskPath`, `EditorNeutralIconPath`, and `EditorTeamMaskPath` must all be set. The route no longer accepts a caller-declared `TeamColourIconsReady` flag: the adapter becomes ready only after it has decoded and composited all three pairs against a live game palette. The unapproved red-only front icon cannot satisfy this contract.
- `GetGoldCost`: the **current configured** Hobilar gold price. No gold price is in the UI source. The user chose one spear, one leather armour and one stable horse; the UI displays those three requirements plus a peasant. The native recruiter must use the same goods slots, including `_SE_REQUIRE_HORSE` in slot four.
- `CanRecruit(buildingId)`: the exact typed native query for the selected owned Stone Barracks. The UI also requires Knight mission availability (`troop_types_available[6]`).
- `CanEdit`: the map-editor permission and Hobilar feature gate. It is separate from the current Ranger-specific editor callback, so disabling Ranger settings need not disable Hobilar.
- `Recruit(buildingId)`: the exact scoped Knight-carrier purchase and global-ID tag. The Hobilar card **never** sends `CHIMP_TYPE_KNIGHT` through the ordinary HUD command and has no Knight fallback.
- `RunEditorPlacement(original)`: invoke `original` exactly once inside a Hobilar-only `OnUnitCreate` Post scope, then tag the actual spawned Knight global ID. No nearest-unit or next-Knight heuristic is acceptable.
- All six paths are read from disk; missing or invalid art leaves Hobilar disabled. Staging the PNGs
  in source is not evidence of a correct installed or visible result.

The selected-unit surfaces have **six staged neutral/mask files**: a **plateless full-body** detail
portrait and R mask for `HUD_Buildings.RefChimpPanel`, plus **shield-bearing** normal/hover pairs
for troop-selection sprites. The shield sprites include the native Knight's stone plate; only the
figure's team-colour parts belong in mask R. `Plugin.cs` now constructs
`VariantSelectedUnitDetailPortrait` and registers `VariantSelectionBar.SetTeamArt` when the atlas
and art preflights pass. Their visible appearance and selection behaviour are still unverified.

**Team-colour route and visual QA gate:** `HobilarNoesisTeamIcons` composes neutral RGB with the pair's mask R, leaving mask-zero details and the outline unchanged and retaining shaded folds. Every mask must have the same dimensions and alpha as its neutral image, no G/B selection, and at least one visible R-selection pixel. The resulting alpha is copied exactly. This is intentionally fail-closed: a bad pair disables Hobilar's card instead of showing a red icon. The editor's current `EditorDirector.ActivePlayerID` or the local game player goes through `SpriteMapping.remapColours`; `spriteLoader.GetGMMaterial(GM_BODY_KNIGHT, offset, ...)` supplies the installed Knight body's real `Unlit/TeamColour` tint. The adapter checks owner, remap offset and RGB on each HUD update and replaces normal, hover and editor Noesis images whenever one changes. It uses no hardcoded red team and the current red-only comparison PNG remains outside the tracked shipping assets.

The 2D composition follows the source's neutral light/shadow values rather than rendering the Unity shader into Noesis, so the **hard visual QA gate remains**: inspect red, blue and yellow normal/hover/editor and selected-detail/group icons beside the world Hobilar, including edges, shading and selection changes. Source art must actually be neutral (white/gray in recolorable cross/pennant regions); a baked-red source with a mask would retain red shading. `TeamColourIconsReady` is no longer a setter and should not be reinstated as a guessed flag. Selected-detail and selection-bar sprites use their **own** paired PNGs; they recolor from each selected Knight-carrier unit's `r_ControllableForPlayerId`, not the local player. The detail helper verifies exact typed identity and carrier under the engine lock. The selection bar displays a team-tinted variant button only when every selected Hobilar in that group shares one valid owner and both shield pairs compose. For mixed owners or missing/invalid art it keeps native layout; it never shows a guessed red or local-team Hobilar. Ranger-only selection keeps its existing static art route. Inspect a non-local Hobilar and switch editor owner/color during visual QA.

When the complete route and artwork are present, the same fourteen slots contain nine live entries and five future entries. Hobilar joins the live sort by the configured price (default 30 gold, provisional), equipment count three, then key. No second row or new building appears. Its hover uses the game's existing `Show_BarracksSpears2`, `Show_BarracksLeatherArmour2`, and `Show_BarracksHorses2` layers; leaving hover clears those three only. A 56×57 Hobilar button expands the editor popup from 64×65 to 124×65. Both buttons and the popup remain restricted to the European editor Units tab (`MEMode=1`, `SubMode=26`, `buildScreenID=16`).

The editor button arms native Knight mapper **276** together with `sh2:hobilar`. The placement detour requires that exact key, mapper, editor tab, mouse state 3, edit permission and ready route. It cancels an armed Hobilar click if those conditions disappear rather than spawning an ordinary untagged Knight. A stock Knight selection arms mapper 276 without this variant key and follows the unmodified native path. `HobilarGhostArmed` and `ArmedEditorVariantKey` expose the scoped preview state; `ReleaseEditorGhost` remains the common disarm callback. Existing Ranger-specific `UnitPlacementRequested` remains Ranger-only; the new `VariantUnitPlacementRequested` includes a key for optional diagnostics.

## Current wiring and remaining gates

`Plugin.cs` passes a typed `HobilarUiRoute` to `RangerHudAdapter`, connects
`HobilarEditorGhostArmed` to the private sprite runtime, registers a Knight-carrier variant by
exact global ID, and preflights selected-detail and shield art before enabling the card. The
neutral/mask pairs are composed against the owner palette at runtime. An invalid pair keeps the
route disabled instead of falling back to an ordinary Knight purchase or cursor.

The source also contains the isolated `-HobilarRecruitment` horse-receipt fixture. After a complete
independently validated v2 atlas is packed, the candidate still needs installation, that headless
receipt, editor/Ranger regression gates and the user's in-game look. Check exact global-ID tag,
one stable horse reservation/payment, ordinary Knight unchanged, persistence, three equipment hover
layers, editor ghost, exact selected detail portrait and a separate selection-bar group. The GUI's
red/blue/yellow 1× appearance and motion are visual QA, not implied by an offline composition.
An independent Hobilar rally point is separate and remains open.

Earlier offline checks covered one-row capacity, cost order, the three equipment layers,
Units-tab gating, ordinary Knight key isolation, owner-colour composition and mask validation;
GuiOnly and Full builds also compiled. Those checks do not prove the final 0.8.5 atlas, headless
receipt or visible result.
