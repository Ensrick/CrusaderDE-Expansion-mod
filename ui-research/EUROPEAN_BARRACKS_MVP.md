# European Barracks MVP

The layout baseline below was measured in installed GUI **0.2.5** on 2026-09-21. On the isolated
`hobilar-integration-dev` branch, the **0.8.5 dev candidate** wires Hobilar into that same row through
an exact typed route and staged neutral/mask art. It is not installed: `installed.json` still records
Ranger 0.8.4, and the complete v2 atlas, headless and user-visible QA remain pending. The requirement
is **one horizontal row of fourteen slots total: native seven + Ranger + Hobilar + five future units,
with no reserved slots**, using original native GUI artwork. The sixteen-slot candidate, two-row and
generic green-card arrangements are superseded. Historical measurements and run stamps below refer
to the earlier Ranger GUI build, not to Hobilar acceptance.

The expanded view is the default for a selected, locally owned, live ordinary Stone Barracks. It retains the native **800 × 195** logical footprint, with **one row of fourteen 36 × 108 slots**. Every slot has a named entry:

- Installed 0.8.4 live entries: Archer, Spearman, Maceman, Crossbowman, Pikeman, Swordsman, Knight, Ranger.
- The 0.8.5 source candidate adds a typed Hobilar card in its existing slot. It becomes live only with
  the complete validated Knight atlas, usable recruitment route and approved neutral/mask art; until
  then its card fails closed. See `HOBILAR_UI_ROUTE.md`.
- Still planned and marked **Coming later**: Conscript, Men-at-Arms, Sergeant-at-Arms, Templar (mace),
  Champion. Champion's proposed Stronghold 3 sword source remains provisional.

The seven native cards retain their original `CHIMP_TYPE_*` command strings, scenario availability and native enabled state. Actual clicks call `MainViewModel.ButtonCreateTroopCommand.Execute`, retaining native quantity modifiers. Their hover calls use the native enter/leave commands and alternate Sprite2 portraits; each native entry's Set rally point button uses its original mapper. Ranger hover switches to its brighter portrait and sets both native bow and sword requirement highlight bindings; leave and Archer transition clear them. The **Standard** tab exposes the untouched original seven-unit panel, all equipment controls and all seven native rally flags. Disabled cards have an enabled, non-actionable hover wrapper so their requirements or Coming later status can still be inspected.

The expanded root is a **direct child of `HUD_Buildings.RefBarracksPanel`**, at local `(0,0)`. The native parent remains visible. Its original background Image stays in the same visual tree; Expanded swaps only its `Source` to `Assets/barracks-expanded-native.png`, and Standard, deselection and disposal restore its exact saved source. There is no opaque foreground background image over the native equipment.

The new frame uses **only deterministic cropping, resizing and retiling of the original extracted Barracks artwork**. The requirement is to match the original game's GUI art, not generate or redesign it. The stone arches are arranged in one row of fourteen; the first lower equipment recess copies the adjacent native recess interior to repair its incomplete shadow. The rest of the equipment strip at **y = 143–195** and the right-hand panel artwork are preserved. Transparent slot controls replace generic colored cards. The recruitment Ranger portrait remains an actual donor-model render, not generated GUI artwork.

Selective suppression owns exactly **seven original recruitment hitboxes, seven named portrait ToggleButtons and seven rally buttons**. They are identified through exact native commands and `RefRecruit*` references, not dimensions. Expanded sets only those controls' opacity to zero and disables their hit testing; Standard restores their saved values. Native equipment images/counts and cost/help/peasant text remain untouched, including their live opacity/visibility bindings. The stock hover text sits at y = -18 above the panel. The expanded root has no opaque background and its empty area does not intercept native equipment interactions.

Live entries are sorted on every visible refresh by **current configured gold**, then the number of
non-null native equipment slots (including repeated slots and the horse requirement), then stable
catalog key. Ranger uses its actual custom policy costs. The Hobilar candidate supplies its current
configured price (default **30 gold, provisional**) and three requirements (spear, leather armour,
horse) when its typed route is ready; then it joins the live sort without adding a slot. If the route
is unavailable, its planned ordering anchor keeps its card in the row. The other five future units
have no assigned live price. Conscript comes first; Men-at-Arms follows Pikeman; Sergeant-at-Arms
follows Swordsman; Templar follows Knight; **Champion remains last**. Their positions are provisional.

Actual slot hosts use **`(11 + 39*i, 29)` for i = 0..13**, each **36 × 108**. The final slot ends at **`(554,137)`**, leaving a gap before native equipment begins at y = 143. Portrait viewports are **34 × 82**. The seven native source images share **34/133 logical pixels per source pixel**, chosen so the widest Knight fits; their feet align and none is stretched or cropped. Ranger's directly front-facing 3D render uses a **0° portrait-camera elevation** and fits a **30 × 53** display box with sword and bow visible. Narrow captions use abbreviations; hover shows full names and actual requirements or Coming later status. The right side retains native artwork and the selected-entry detail/rally area. The compact detail portrait, editor icon and world sprites remain unchanged.

Ranger uses the key `shc2:ranger`, live custom costs and the existing exclusive selected-building callback. Root wiring broadens that callback's eligibility to ordinary Stone Barracks; this view does not edit unit types or production registries. It does not issue a second ordinary Archer purchase after the custom callback. No Ranger Barracks card is present anywhere in the visible UI.

The editor keeps its original sprite-based Ranger icon. Its popup is **64 × 65** with Ranger alone;
when the Hobilar route and art are ready, the staged Hobilar button expands it to **124 × 65**.
Both buttons remain visible only on the native European **Units** tab:
`IsMapEditorMode && MEMode == 1 && SubMode == 26 && buildScreenID == 16`, plus editor/HUD availability.
Typed Hobilar placement arms Knight mapper 276 with `sh2:hobilar`; ordinary Knight placement keeps the
native route. Other construction tabs, Terrain, Arabian/Bedouin troop tabs and gameplay hide the popup.

Native tab handlers for tests, without desktop input:

```csharp
// Enter native European Units.
vm.HUDmain.METoggleToBuildings(null, null);
vm.HUDmain.NewBuildScreenMETroops(null, null); // SubMode26, buildScreen16
hud.Update();

// Leave Units for an actual native building category.
vm.HUDmain.NewBuildScreenMilitaryBuildings(null, null); // SubMode14, buildScreen9
hud.Update();

// Enter Terrain.
vm.HUDmain.METoggleToTerrain(null, null); // MEMode0
hud.Update();
```

`METoggleToBuildings` alone changes mode, not the active category. Native `NewBuildScreenCastle(null,null)` is also a valid building-tab change (SubMode10/buildScreen1), but its stock handler additionally plays a UI sound when the screen changes.

## Integration contracts

`RangerHudAdapter` retains its existing constructor parameters and accepts the optional Ranger
recruitment portrait path plus a `HobilarUiRoute`. The latter supplies exact typed recruitment and
placement callbacks and six validated Barracks/editor neutral/mask PNG paths. Missing or invalid
Hobilar art disables that route. The Ranger recruitment portrait remains separate from its editor icon.

The **selected-unit portrait helper** remains installed in 0.2.5. Its intended behavior is a Ranger portrait for an exact Ranger selection while ordinary Archer selections retain their native portrait. It uses the full-body asset in this revision. This is separate from the Barracks recruitment picture and requires visible manual QA; no successful selection result is claimed here.

Existing first predicate parameter `isRangerBarracks` is retained for source compatibility but now receives the root's ordinary-Barracks eligibility predicate. The UI also validates live state, ownership and native Stone Barracks type before exposing actions.

Public headless interfaces:

- `TryActivateRecruitmentEntry(key)`: same dispatch handler as an actual card click. Returns true when dispatched, not proof of completed recruitment. Hobilar uses its exact typed callback only when ready; planned/unknown entries return false without calling native commands. Removed reserved keys are not catalog entries.
- `TrySetNativeRally(key)`: uses one of the exact seven stock mapper strings, only for a native category allowed in the current mission.
- `SetExpandedRecruitment(bool)`: switches the actual visible view and refreshes the UI.
- `CaptureRecruitmentUiState()`: reads actual card visibility/enabled state and original-panel control counts, alongside capacity/name/kind counts and selected building ID. Includes `EditorOnlyUnit`, `EditorCatalogEntries`, `EditorRangerAvailable`, `EditorCatalogVisible`, `EditorUnitsTabActive` and a conservative unexpected-building-card check. `InsideNativeBarracksPanel` checks the real Noesis visual parent. `HostName`, `NativePanelVisible`, `HostWidth/Height`, `RootWidth/Height`, `RootX/Y`, `LayoutMeasured` and `BoundsInsideNativePanel` expose actual measured layout. `HostScreen*`/`RootScreen*` derive from `PointToScreen` after layout. `NativeChildrenRestored` and `NativeControlsSuppressed` now require exactly the owned **7+7+7** controls; they do not compare changing equipment values against stale snapshots. `NativeFrameRetained` verifies the original frame's parent/opacity/hit testing, while `NativeFrameSourceSwapped` reports its actual source. Expanded must report the swapped source; Standard must restore the original.
- `BarracksUiState.Entries`: now in actual displayed order. Each includes `Position`, `GoldCost`, `EquipmentRequirementCount`, `ProvisionalOrder`, logical `X/Y/Width/Height`, measured `ScreenX/Y/Width/Height`, `Measured`, and `InsideNativePanel` (real ancestry plus measured containment). The five still-planned units have `-1` live cost; Hobilar receives its configured cost and three requirements only when its route is ready. Allow a real Noesis layout frame after sorting before requiring measured bounds.
- `RecruitmentEntryDispatched(key, selectedBuildingId)`: optional diagnostic event. Does not imply that a peasant has transformed.

Native keys: `native:archer`, `native:spearman`, `native:maceman`, `native:crossbowman`, `native:pikeman`, `native:swordsman`, `native:knight`. Ranger: `shc2:ranger`. The typed 0.8.5 Hobilar candidate: `sh2:hobilar`, live only when its route and art pass readiness checks. Other future keys: `planned:conscript`, `planned:men-at-arms`, `planned:sergeant-at-arms`, `planned:templar`, `planned:champion`. These are the fourteen entries; the two former reserved keys have been removed.

## Validation so far

The fourteen-slot **0.2.5 GuiOnly build was installed**. Headless run `20260921-181840` passed measured native Noesis one-row bounds, portrait sizes at one source-pixel scale and foot baseline, frame-source swap/Standard restoration, retained native controls, live cost sorting, Ranger portrait + bow/sword hover state and cleanup, actual Ranger/Archer recruitment, save/load and combat-audio stages. The measured logical sizes include Pikeman 22×60, Knight 34×56 and Ranger 30×53; Champion is position 13 (zero-based), and all eight then-implemented portraits share the same screen-bottom line. Its combined result failed at the later motion audit because both Ranger and ordinary Archer had no bound renderer. The earlier integrated editor run `20260921-165347` passed; no editor functionality changed in 0.2.5. These stamps predate the Hobilar route. Hobilar headless and visible GUI QA remain pending.

Earlier run **20260921-160618 is 0.2.1**: GUI/recruitment/gameplay/balance/audio stages passed, but the downstream motion audit failed with both managed renderers unbound and zero observed frames. **20260921-161038 is a 0.2.1 editor pass**. Neither earlier result establishes 0.2.5 acceptance.

The earlier offline reconstruction `output/ui-capacity-review/expanded-barracks-mvp.png` and its snapshot-driven helper describe the previous 0.2.1 card arrangement; they are historical. The current native-art preview is `output/ui-capacity-review/native-expanded/native-expanded-preview.png`; it is an offline composition, not a game screenshot. The matching Noesis panel geometry was measured in headless mode, but no framebuffer screenshot was produced.
