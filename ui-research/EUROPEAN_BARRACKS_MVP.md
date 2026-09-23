# European Barracks MVP

Updated for installed GUI **0.2.5**, 2026-09-21. The requirement is **one horizontal row of fourteen slots total: native seven + Ranger + six planned units, with no reserved slots**, using original native GUI artwork. The sixteen-slot candidate, two-row and generic green-card arrangements are superseded. Root isolates the GUI build from AI/configuration changes and owns installation and guarded headless acceptance. This revision uses a level-camera Ranger icon, preserves native portrait sizes at one shared scale/foot baseline, repairs the first lower equipment recess shadow, names the final planned slot Champion, and restores Ranger hover portrait/bow/sword feedback. Layout, hover and recruitment stages passed while user visual QA and selected-unit portrait QA remain outstanding. A build or an offline preview does not prove actual appearance.

The expanded view is the default for a selected, locally owned, live ordinary Stone Barracks. It retains the native **800 × 195** logical footprint, with **one row of fourteen 36 × 108 slots**. Every slot has a named entry:

- Live: Archer, Spearman, Maceman, Crossbowman, Pikeman, Swordsman, Knight, Ranger.
- Disabled and explicitly marked **Coming later**: Conscript, Men-at-Arms, Hobilar, Sergeant-at-Arms, Templar (mace), Champion. Hobilar has a typed opt-in route but stays disabled until runtime callbacks and final art are supplied; see `HOBILAR_UI_ROUTE.md`. Champion's proposed Stronghold 3 sword source remains provisional.

The seven native cards retain their original `CHIMP_TYPE_*` command strings, scenario availability and native enabled state. Actual clicks call `MainViewModel.ButtonCreateTroopCommand.Execute`, retaining native quantity modifiers. Their hover calls use the native enter/leave commands and alternate Sprite2 portraits; each native entry's Set rally point button uses its original mapper. Ranger hover switches to its brighter portrait and sets both native bow and sword requirement highlight bindings; leave and Archer transition clear them. The **Standard** tab exposes the untouched original seven-unit panel, all equipment controls and all seven native rally flags. Disabled cards have an enabled, non-actionable hover wrapper so their requirements or Coming later status can still be inspected.

The expanded root is a **direct child of `HUD_Buildings.RefBarracksPanel`**, at local `(0,0)`. The native parent remains visible. Its original background Image stays in the same visual tree; Expanded swaps only its `Source` to `Assets/barracks-expanded-native.png`, and Standard, deselection and disposal restore its exact saved source. There is no opaque foreground background image over the native equipment.

The new frame uses **only deterministic cropping, resizing and retiling of the original extracted Barracks artwork**. The requirement is to match the original game's GUI art, not generate or redesign it. The stone arches are arranged in one row of fourteen; the first lower equipment recess copies the adjacent native recess interior to repair its incomplete shadow. The rest of the equipment strip at **y = 143–195** and the right-hand panel artwork are preserved. Transparent slot controls replace generic colored cards. The recruitment Ranger portrait remains an actual donor-model render, not generated GUI artwork.

Selective suppression owns exactly **seven original recruitment hitboxes, seven named portrait ToggleButtons and seven rally buttons**. They are identified through exact native commands and `RefRecruit*` references, not dimensions. Expanded sets only those controls' opacity to zero and disables their hit testing; Standard restores their saved values. Native equipment images/counts and cost/help/peasant text remain untouched, including their live opacity/visibility bindings. The stock hover text sits at y = -18 above the panel. The expanded root has no opaque background and its empty area does not intercept native equipment interactions.

Live entries are sorted on every visible refresh by **current configured gold**, then the number of non-null native equipment slots (including repeated slots and the horse requirement), then stable catalog key. Ranger uses its actual custom policy costs. Future units have **no assigned or displayed price**. Their relative positions are: Conscript first; Men-at-Arms after Pikeman; Sergeant-at-Arms after Swordsman; Hobilar before Knight while inactive; Templar after Knight; **Champion fixed last**. Other future positions are provisional. There are no reserved entries. The eight currently implemented entries remain monotonically ordered by actual costs even if configurations change. Once the typed Hobilar route is active, its injected live price joins that sort without adding a slot.

Actual slot hosts use **`(11 + 39*i, 29)` for i = 0..13**, each **36 × 108**. The final slot ends at **`(554,137)`**, leaving a gap before native equipment begins at y = 143. Portrait viewports are **34 × 82**. The seven native source images share **34/133 logical pixels per source pixel**, chosen so the widest Knight fits; their feet align and none is stretched or cropped. Ranger's directly front-facing 3D render uses a **0° portrait-camera elevation** and fits a **30 × 53** display box with sword and bow visible. Narrow captions use abbreviations; hover shows full names and actual requirements or Coming later status. The right side retains native artwork and the selected-entry detail/rally area. The compact detail portrait, editor icon and world sprites remain unchanged.

Ranger uses the key `shc2:ranger`, live custom costs and the existing exclusive selected-building callback. Root wiring broadens that callback's eligibility to ordinary Stone Barracks; this view does not edit unit types or production registries. It does not issue a second ordinary Archer purchase after the custom callback. No Ranger Barracks card is present anywhere in the visible UI.

The editor keeps its original sprite-based Ranger icon. Its popup is now **64 × 65**, containing one **56 × 57** card, with a **76 × 20** toggle. Both popup and toggle are visible only on the native European **Units** tab: `IsMapEditorMode && MEMode == 1 && SubMode == 26 && buildScreenID == 16`, plus editor/HUD availability. `BeginRangerUnitPlacement` uses the same gate. Other construction tabs, Terrain, Arabian/Bedouin troop tabs and gameplay hide it. The old `BeginRangerBarracksPlacement()` remains a hidden compatibility entry point for explicit legacy fixtures; users cannot invoke it from the UI.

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

`RangerHudAdapter` retains its existing constructor parameters and appends optional `string rangerRecruitmentIconPath = null`. This uses a dedicated portrait for recruitment while preserving the editor icon. Missing optional portrait falls back to the original icon. Root stages the approved compact red sword-and-bow portrait as `Assets/ranger-recruitment-icon.png`.

The **selected-unit portrait helper** remains installed in 0.2.5. Its intended behavior is a Ranger portrait for an exact Ranger selection while ordinary Archer selections retain their native portrait. It uses the full-body asset in this revision. This is separate from the Barracks recruitment picture and requires visible manual QA; no successful selection result is claimed here.

Existing first predicate parameter `isRangerBarracks` is retained for source compatibility but now receives the root's ordinary-Barracks eligibility predicate. The UI also validates live state, ownership and native Stone Barracks type before exposing actions.

Public headless interfaces:

- `TryActivateRecruitmentEntry(key)`: same dispatch handler as an actual card click. Returns true when dispatched, not proof of completed recruitment. Planned/unknown entries return false without calling native commands. Removed reserved keys are not catalog entries.
- `TrySetNativeRally(key)`: uses one of the exact seven stock mapper strings, only for a native category allowed in the current mission.
- `SetExpandedRecruitment(bool)`: switches the actual visible view and refreshes the UI.
- `CaptureRecruitmentUiState()`: reads actual card visibility/enabled state and original-panel control counts, alongside capacity/name/kind counts and selected building ID. Includes `EditorOnlyUnit`, `EditorCatalogEntries`, `EditorRangerAvailable`, `EditorCatalogVisible`, `EditorUnitsTabActive` and a conservative unexpected-building-card check. `InsideNativeBarracksPanel` checks the real Noesis visual parent. `HostName`, `NativePanelVisible`, `HostWidth/Height`, `RootWidth/Height`, `RootX/Y`, `LayoutMeasured` and `BoundsInsideNativePanel` expose actual measured layout. `HostScreen*`/`RootScreen*` derive from `PointToScreen` after layout. `NativeChildrenRestored` and `NativeControlsSuppressed` now require exactly the owned **7+7+7** controls; they do not compare changing equipment values against stale snapshots. `NativeFrameRetained` verifies the original frame's parent/opacity/hit testing, while `NativeFrameSourceSwapped` reports its actual source. Expanded must report the swapped source; Standard must restore the original.
- `BarracksUiState.Entries`: now in actual displayed order. Each includes `Position`, `GoldCost`, `EquipmentRequirementCount`, `ProvisionalOrder`, logical `X/Y/Width/Height`, measured `ScreenX/Y/Width/Height`, `Measured`, and `InsideNativePanel` (real ancestry plus measured containment). Future cost fields are `-1`, not invented values. Allow a real Noesis layout frame after sorting before requiring measured bounds.
- `RecruitmentEntryDispatched(key, selectedBuildingId)`: optional diagnostic event. Does not imply that a peasant has transformed.

Native keys: `native:archer`, `native:spearman`, `native:maceman`, `native:crossbowman`, `native:pikeman`, `native:swordsman`, `native:knight`. Ranger: `shc2:ranger`. Typed but inactive Hobilar: `sh2:hobilar`. Other future keys: `planned:conscript`, `planned:men-at-arms`, `planned:sergeant-at-arms`, `planned:templar`, `planned:champion`. These are the fourteen entries; the two former reserved keys have been removed.

## Validation so far

The fourteen-slot **0.2.5 GuiOnly build is installed**. Headless run `20260921-181840` passed measured native Noesis one-row bounds, portrait sizes at one source-pixel scale and foot baseline, frame-source swap/Standard restoration, retained native controls, live cost sorting, Ranger portrait + bow/sword hover state and cleanup, actual Ranger/Archer recruitment, save/load and combat-audio stages. The measured logical sizes include Pikeman 22×60, Knight 34×56 and Ranger 30×53; Champion is position 13 (zero-based), and all eight implemented portraits share the same screen-bottom line. Its combined result failed at the later motion audit because both Ranger and ordinary Archer had no bound renderer. The earlier integrated editor run `20260921-165347` passed; no editor functionality changed in 0.2.5. The selected-unit portrait audit could not establish a real selection in batch mode, so selected-unit artwork and visible GUI appearance still need the user's in-game QA. Equipment counts and hover appearance need visible confirmation.

Earlier run **20260921-160618 is 0.2.1**: GUI/recruitment/gameplay/balance/audio stages passed, but the downstream motion audit failed with both managed renderers unbound and zero observed frames. **20260921-161038 is a 0.2.1 editor pass**. Neither earlier result establishes 0.2.5 acceptance.

The earlier offline reconstruction `output/ui-capacity-review/expanded-barracks-mvp.png` and its snapshot-driven helper describe the previous 0.2.1 card arrangement; they are historical. The current native-art preview is `output/ui-capacity-review/native-expanded/native-expanded-preview.png`; it is an offline composition, not a game screenshot. The matching Noesis panel geometry was measured in headless mode, but no framebuffer screenshot was produced.
