# Hobilar Barracks and map-editor UI route (installed 0.8.12)

Installed 0.8.12 wires `HobilarUiRoute` from `Plugin.cs` into the existing European Barracks row and
small map-editor popup. The complete private Knight atlas, six Barracks/editor neutral/mask PNGs and
six selected-unit neutral/mask PNGs are installed. The Hobilar card and editor button enable only
when the typed runtime, art and current game-state preflights all pass; otherwise the route fails
closed. Ranger and all seven stock cards retain their existing command paths. Hidden tests now prove
one native Hobilar purchase/horse receipt and the editor's two-card/scoped-ghost control path, but
the user has not yet visually accepted the Hobilar GUI or world art.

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

The selected-unit surfaces have **six installed neutral/mask files**: a **plateless full-body** detail
portrait and R mask for `HUD_Buildings.RefChimpPanel`, plus **shield-bearing** normal/hover pairs
for troop-selection sprites. The shield sprites include the native Knight's stone plate; only the
figure's team-colour parts belong in mask R. `Plugin.cs` now constructs
`VariantSelectedUnitDetailPortrait` and registers `VariantSelectionBar.SetTeamArt` when the atlas
and art preflights pass. Their visible appearance and selection behaviour are still unverified.

**Team-colour route and visual QA gate:** `HobilarNoesisTeamIcons` composes neutral RGB with the pair's mask R, leaving mask-zero details and the outline unchanged and retaining shaded folds. Every mask must have the same dimensions and alpha as its neutral image, no G/B selection, and at least one visible R-selection pixel. The resulting alpha is copied exactly. This is intentionally fail-closed: a bad pair disables Hobilar's card instead of showing a red icon. The editor's current `EditorDirector.ActivePlayerID` or the local game player goes through `SpriteMapping.remapColours`; `spriteLoader.GetGMMaterial(GM_BODY_KNIGHT, offset, ...)` supplies the installed Knight body's real `Unlit/TeamColour` tint. The adapter checks owner, remap offset and RGB on each HUD update and replaces normal, hover and editor Noesis images whenever one changes. It uses no hardcoded red team and the current red-only comparison PNG remains outside the tracked shipping assets.

The 2D composition follows the source's neutral light/shadow values rather than rendering the Unity shader into Noesis, so the **hard visual QA gate remains**: inspect red, blue and yellow normal/hover/editor and selected-detail/group icons beside the world Hobilar, including edges, shading and selection changes. Source art must actually be neutral (white/gray in recolorable cross/pennant regions); a baked-red source with a mask would retain red shading. `TeamColourIconsReady` is no longer a setter and should not be reinstated as a guessed flag. Selected-detail and selection-bar sprites use their **own** paired PNGs; they recolor from each selected Knight-carrier unit's `r_ControllableForPlayerId`, not the local player. The detail helper verifies exact typed identity and carrier under the engine lock. The selection bar displays a team-tinted variant button only when every selected Hobilar in that group shares one valid owner and both shield pairs compose. For mixed owners or missing/invalid art it keeps native layout; it never shows a guessed red or local-team Hobilar. Ranger-only selection keeps its existing static art route. Inspect a non-local Hobilar and switch editor owner/color during visual QA.

The installed catalog has one row of fourteen slots: seven native units, Ranger, Hobilar and five
planned units. Hobilar joins the live sort by configured price (default 30 gold, provisional),
equipment count three, then key whenever its route is ready. No second row or new building appears.
Its hover uses the game's existing `Show_BarracksSpears2`, `Show_BarracksLeatherArmour2`, and
`Show_BarracksHorses2` layers; leaving hover clears those three only. The small editor popup is
124×65 when the installed route is ready and contains side-by-side 56×57 Ranger and Hobilar buttons.
The popup remains restricted to the European editor Units tab (`MEMode=1`, `SubMode=26`,
`buildScreenID=16`).

The editor button arms native Knight mapper **276** together with `sh2:hobilar`. The placement detour requires that exact key, mapper, editor tab, mouse state 3, edit permission and ready route. It cancels an armed Hobilar click if those conditions disappear rather than spawning an ordinary untagged Knight. A stock Knight selection arms mapper 276 without this variant key and follows the unmodified native path. `HobilarGhostArmed` and `ArmedEditorVariantKey` expose the scoped preview state; `ReleaseEditorGhost` remains the common disarm callback. Existing Ranger-specific `UnitPlacementRequested` remains Ranger-only; the new `VariantUnitPlacementRequested` includes a key for optional diagnostics.

## Current wiring and remaining gates

`Plugin.cs` passes a typed `HobilarUiRoute` to `RangerHudAdapter`, connects
`HobilarEditorGhostArmed` to the private sprite runtime, registers a Knight-carrier variant by
exact global ID, and preflights selected-detail and shield art before enabling the card. The
neutral/mask pairs are composed against the owner palette at runtime. An invalid pair keeps the
route disabled instead of falling back to an ordinary Knight purchase or cursor.

The installed private atlas and twelve GUI PNGs passed the installer audit, and initialization logs
show the atlas, selection-bar variant service, typed recruiter and catalog attaching. Historical
0.8.6 run `20260923-032137` failed before its native purchase query because the fixture's Knight
permission reverted to zero. The corrected 0.8.7 run `20260923-033459` subsequently proved one exact
30-gold + spear + leather + stable-horse purchase, typed global-ID tag and bidirectional stable link.
It did not exercise Hobilar save/load or visible rendering.

Installed 0.8.8 hidden editor run `20260923-034631` passed the two-card contract in both fresh and
reloaded editors: Ranger and Hobilar were available only on the European Units tab, the typed
Hobilar Knight ghost scope armed, and selecting ordinary Knight cleared that custom scope. Existing
Ranger placement, save/load and combat/audio regressions also passed. The fixture did not spawn an
actual Hobilar or inspect rendered ghost pixels.

Installed 0.8.12 dedicated `-HobilarEditor` run `20260923-041302` passed the separate
`hobilar-editor-identity-save-load` scope. It placed a typed Hobilar with Knight mapper 276 and an
ordinary Knight beside Ranger/Archer controls, saved the native editor map, then verified all four
exact global identities after reload. The ordinary Knight stayed untagged and the log applied the
private sprite to the placed Hobilar. This focused fixture does not run the Ranger combat audit; the
0.8.8 result above remains that regression's evidence. Neither test inspects rendered ghost pixels.

User-visible QA remains required for the one-row card, three hover highlights, two-card Units-only
editor popup, ghost pixels, selected-detail portrait, separate selection-bar group and red/blue/yellow
team composition. Purchased-unit save/load and stable-link recovery after load remain unproven. The
GUI's appearance and world motion are not established by hidden route assertions, offline
compositions or the install audit. An independent Hobilar rally point remains open.

Earlier proposals that described a staged 0.8.5 candidate, a Ranger-only 64×65 popup, six future
slots or an unpacked Hobilar atlas are obsolete. They describe pre-install planning rather than the
installed 0.8.12 GUI contract.
