# Ranger additive HUD adapter

`RangerHudAdapter.cs` compiles against the installed Stronghold Crusader DE managed assembly, BepInEx, MonoMod RuntimeDetour, and Noesis. It does not require a newer Script Extender. Batch-mode editor tests have verified catalog/icon initialization, separate Ranger and normal archer placement, and applying the private Ranger sprite. Visual interaction still needs the user's in-game check; building and persistence results are recorded separately by the integration harness.

The adapter adds an expandable catalog to `HUD_Main.LayoutRoot`, above the existing construction strip. In the map editor it is titled **Custom Content** and contains a **Ranger** unit tile and **Ranger Barracks** building tile. In-game it is titled **Custom Buildings** and contains the barracks tile. The catalog has its own horizontal scrolling space for future additions. Existing entries in `HUD_Main.buildButtons` and `BuildIconLists` are not overwritten.

The Ranger tile uses the actual donor animation frame `idle_01_d01_f00.png`, copied unchanged to `Assets/ranger-icon.png`. Package that asset beside the plugin DLL, or supply its path explicitly. The barracks tile uses the game's existing barracks icon. Map-editor content starts expanded; the in-game building catalog starts collapsed.

It also adds its own recruitment panel to `HUD_Buildings.InBuildingLayoutRoot`. Ordinary barracks retain their normal recruitment panel. This panel is shown only when the supplied per-instance identity callback recognizes the currently selected building.

## Integration

Construct in namespace `RangerPrototype`:

```csharp
new RangerHudAdapter(log, isRangerBarracks, runRangerRecruitment,
    runRangerPlacement, canInteract, runRangerUnitPlacement, canEdit,
    rangerIconPath);
```

- `Initialize()` installs two managed detours.
- `Update()` attaches/recreates controls and updates their visibility. Call on the Unity UI thread.
- `ResetPlacement()` clears placement state on map unload.
- `Dispose()` removes controls and detours.
- `SelectedBuildingId()` reads the selected native building ID.
- `BeginRangerUnitPlacement()` and `BeginRangerBarracksPlacement()` are the same command methods used by the clickable catalog tiles. They return whether the expected native placement mode was armed, allowing automated tests without desktop input.
- `PlacementRequested(mapper, tileX, tileY, player)` is raised immediately before an actual custom placement call, allowing exact request correlation if native placement is deferred.
- `UnitPlacementRequested(mapper, tileX, tileY, player)` is raised once per actual map-editor Ranger placement call. `runRangerUnitPlacement` scopes the native spawn; capture its identity from `OnUnitCreate`.
- The three `Action<Action>` command callbacks receive the ordinary native action as a fallback. The integrated runtime can replace that action with its audited per-instance implementation. It owns persistent identity, safe simulation mutation, multiplayer gating, and deferred native work.
- Recruitment currently dispatches to `NativeRangerRecruitment.RequestRecruitment(selectedBuildingId)` instead of executing the supplied public `MakeTroop` action. That runtime retains the selected barracks ID, invokes the audited native purchase function on the simulation thread, and captures the exact reserved peasant. An arbitrary later archer transformation must never consume a generic pending Ranger flag.

The `canInteract` predicate should restrict gameplay to a loaded single-player game. The separate `canEdit` predicate should permit a loaded map-editor session after the native engine is initialized and with `MEMode == 1` (building editing); editor startup need not emit the same map-start event as gameplay. `MEMode == 0` selects terrain editing and is not gameplay. The UI cost label reads the live native archer gold cost and equipment slots, combines duplicate goods into counts, labels the horse sentinel as a horse from a stable, and includes the peasant requirement. It displays friendly item names and wraps longer equipment lists.

## Verified managed entry points

Verified by ILSpy 9.1.0 against the installed `Assembly-CSharp.dll` on 2026-09-20:

| Purpose | Entry point and semantics |
|---|---|
| Choose barracks footprint | `EditorDirector.instance.placeBuildingInteraction(Enums.eMappers.MAPPER_BARRACKS_STONE)`; mapper value **87** |
| Start/clear native placement | `EngineInterface.StartMapperItem(int)`; ordinary toolbar actions call this, and `MainControls.StopAllPlacement()` calls it with zero |
| Preview/place at tile | `EngineInterface.PlaceMapperItem(int item, int x, int y, int size, int player, bool inGameNotEditor, bool constructingOnly, int mouseState)` |
| Actual building click | `EditorDirector` calls the above with `constructingOnly=false`, `mouseState=1`; previews use `constructingOnly=true` |
| Active native placement | `MainControls.instance.CurrentAction == 5` and `CurrentSubAction == 87` |
| Choose map-editor Ranger carrier | `EditorDirector.instance.placeBuildingInteraction(Enums.eMappers.MAPPER_PEOPLE_ARCHERS)`; mapper value **270** |
| Active map-editor unit placement | `CurrentAction == 7`, `CurrentSubAction == 270` |
| Actual map-editor unit placement | `PlaceMapperItem` with `inGameNotEditor=false`, `constructingOnly=false`, `mouseState=3` |
| Selected building | `GameData.Instance.lastGameState.in_structure` |
| Barracks UI context | `MainViewModel.Instance.Show_HUD_Building` and `GameData.Instance.app_sub_mode == 1` |
| Recruit one archer | `EngineInterface.GameAction(Enums.GameActionCommand.MakeTroop, 1, (int)Enums.eChimps.CHIMP_TYPE_ARCHER, 0)` |

`GameAction`'s parameter named `structureID` is **the requested troop count** for `MakeTroop`, not a building ID. Vanilla uses 1, 5 for Shift, and 1000 for Ctrl. The prototype requests one at a time through its dedicated native recruitment route. That route performs native gold/weapon/peasant checks and uses current archer costs. It does not enter managed hooks attached specifically to public `EngineInterface.GameAction(MakeTroop)`, including Tweaker's managed recruitment cap hook; any such custom policy needs explicit integration.

The custom placement flag is armed only by a custom tile. Any ordinary `StartMapperItem` call clears it, including selecting a normal stone barracks or archer. Update clears it on cancellation or leaving its placement mode. The building runtime wrapper runs for mapper 87 during a real placement click, in gameplay or the editor. The unit wrapper runs for mapper 270 during the editor's actual unit placement. Previews are excluded. The native editor invokes each unit placement separately when Shift/Ctrl/Alt requests 5/20/50 units, preserving scoped identity capture.

## Build verification

```powershell
dotnet build .\ui-research\RangerHudAdapter.csproj -c Release --nologo
```

Result: **0 errors, 0 warnings**. Outputs remain in `ui-research/bin`; this command does not deploy to the installed game.

## Native placement alternative

`GameBuildingManagerAPI.CreatePrefab(playerId, tileX, tileY, mapper, BuildingScales.GetScale(mapper), 0, false, false)` calls the native building creation function directly and is documented to validate placement and deduct costs. It returns a placement result, not reliably a building ID. Its documentation specifies top-left tile coordinates; the cursor-to-footprint offset of `PlaceMapperItem` must be established before substituting it for the native command path. `OnBuildingSpawn` gives the resulting instance and is the appropriate identity capture hook.

## Remaining in-game checks

1. Custom button renders and accepts input at supported resolutions.
2. Place a normal barracks and a Ranger Barracks; verify identities and resource charges.
3. Repeatedly switch between the two and confirm normal buttons return.
4. Failed/blocked placement and canceling cannot mark a later ordinary barracks.
5. Recruit alternately from each; delayed peasant transformations must be assigned to the correct instance.
6. Save/load, destroy/rebuild, and unit slot reuse must preserve or invalidate identities correctly.

The `*.cs.txt` files are local decompilation evidence and are not plugin source or redistributable package content.

## Automated editor integration harness

`HeadlessEditorTest.cs` is an opt-in class for a batch-mode plugin driver. It does not start a process, send input, or create a desktop window. Construct it after the Ranger runtime initializes, then call `Tick()` from the Unity thread:

```csharp
editorTest = new HeadlessEditorTest(Logger, hud, IsRanger, IsRangerBarracks,
    (success, details) => { /* Write a structured result, then exit the test process. */ },
    optionalWorkspaceTestDirectory);
```

It waits for existing game/HUD objects, refuses to replace an already running map, and uses the exact new-map sequence from `FRONT_EditorSetup.ButtonClicked("Start")`: `InitNewScene(MapEditor)` followed by `EditorDirector.createNewMap(160, BUILD, false, false)`. It checks the custom catalog and donor icon, then exercises custom and ordinary placement commands to create one Ranger, one normal archer, one Ranger Barracks, and one normal barracks. Native-array snapshots must distinguish all four correctly.

Native placement coordinates use the persistent 800×800 grid, with the playable diamond centered at **(400,400)** even on a 160-sized map. The harness uses central coordinates and checks `IsTileInsideMapBounds`; using coordinates near (80,80) silently targets the void. Each placement submits the native hover preview before its commit, under the native engine mutex.

When an output directory is supplied, it writes a uniquely named disposable `.map`, reloads it through `loadMapIntoEditor`, and verifies the same global identities and classifications. Without the directory, its scope is placement only. It has a 90-second deadline and reports a precise failure stage. Compilation verifies the signatures; runtime success must come from the harness result, not from compilation.

After the save/reload proof, the editor fixture adds a second custom barracks while the ordinary barracks exists, verifies both original buildings and units retain their identities, and bulldozes only the additional building through the stock delete command. An optional final `Func<int> readOrdinaryBarracksId` constructor argument verifies the native ordinary registry still identifies the original barracks throughout; use `() => placement.GetOrdinaryBarracksId(1)`.

## Automated gameplay recruitment fixture

`HeadlessRecruitmentTest.cs` is a separate opt-in batch fixture. Construct it with `(log, hud, isRanger, isRangerBarracks, requestRangerRecruitment, complete, testOutputDirectory, optionalNativeRecruitment)`, then call `Tick()` from the Unity driver. `requestRangerRecruitment` takes the exact custom barracks ID and returns whether the runtime accepted the request.

The fixture creates a native keep and armoury, plus custom and ordinary barracks through their placement commands. It saves only to a unique workspace `.map`, then enters actual gameplay through the stock `PreStartMapMission`, `loadJustBuildMap`, and `postLoading` path. It seeds gold and native equipment resources, disables taxation, waits for genuine idle peasants, and first purchases an ordinary archer through the normal `MakeTroop` action as a fixture control. Only after that succeeds does it purchase a Ranger through the runtime. Both original peasant global IDs must transform with distinct classifications and exact live native resource charges.

When the native recruitment adapter is supplied, its rally event must identify the exact Ranger global ID and selected barracks global ID. The selected native destination must lie in one of the three live training grounds with the exact native parent link to that barracks. This uses the audited parent field at `GameBuilding + 0x192` and native ground types 56/57/58, rather than inferring ownership from nearby buildings.

The 180-second deadline reports the failing stage, resource counts, live and hidden entity state, simulation ticks, and managed/native pause flags. This fixture does not prove construction cost deductions; editor fixture placement is free. A successful runtime result is required before describing any recruitment or routing assertion as passed.

For an independent native control, pass final constructor argument `nativeControl: true`. This accepts `hud: null` and null identity callbacks, creates only stock KEEP2, armoury, and ordinary barracks, and exits after proving ordinary recruitment, costs, original peasant identity, and physical arrival. The calling driver must omit the Ranger runtime's hooks as well; the fixture flag by itself cannot uninstall existing hooks. Both fixture modes require every initial peasant to settle naturally in the camp before purchase and fail if an initial peasant remains in native death-dissolve state AI110 for more than 200 simulation ticks. Neither mode repairs or deletes invalid peasants.
