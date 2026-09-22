# Additive Ranger runtime findings

Investigated 20 September 2026 against the installed game and Script Extender 1.44.0. The changes are a singleplayer prototype. Original Archer and stone Barracks types remain available; custom instances carry a separate persisted identity. This does **not** allocate new native enum values or extend every native type-indexed table.

## Implementable approach

- Use the native Archer simulation and animations as a carrier, with Ranger identity recorded by the unit's native global ID. Override only that unit's renderer with privately owned sprites. Ordinary Archers keep their original rendering and behavior.
- Use a separate custom build-menu button and recruitment panel for Ranger Barracks instances, whose native carrier is a stone Barracks. Record the exact newly created building's global ID.
- Save both identity sets through `ModSaveDataAPI.RegisterModDataHandler`. Clear queued actions on map unload/load. A queued recruit is already identifiable while it is still a peasant awaiting Archer transformation: do not discard its Ranger identity solely because its current chimp is not Archer yet.
- Execute paid recruitment and building placement on the native simulation tick under `EngineInterface.threadLock`. No timing window, nearest-building search, or tagging the next generic Archer is necessary.

The implementation adapters live in `runtime-research/PrivateSpriteRuntime.cs`, `NativeRangerRecruitment.cs`, and `NativeRangerPlacement.cs`. `PrivateSpriteRuntime.Compile.csproj` builds all three against the actual installed assemblies. Its latest build completed with **zero warnings and zero errors**. Compilation establishes ABI/type compatibility at the managed boundary; it does not establish correct in-game visuals or successful live recruitment/placement.

## Exact recruitment identity

The existing game UI does not carry the selected European Barracks ID through its Archer purchase command. Managed `MakeTroop` sends command 1007, troop type, and count; the native UI path queues chore 31. The native European troop purchase operation receives a third integer that looks like a building ID but overwrites it immediately. Consequently, the selected Ranger Barracks cannot be recovered reliably by inspecting `r_LinkedProductionBuildingId` or `r_WorkerTargetContextEntityGlobalId` in the transition event. Those fields can contain prior peasant work context.

Static analysis of the installed `CrusaderDE.dll` found:

| Item | Evidence |
|---|---|
| Complete DLL SHA256 | `FBCB93195FC7EFCA9BDAC5204852EFDD76F9818F59A6711750D77C9CEF2831E2` |
| European purchase function | RVA `0x190CA0`, size `0x3AA` |
| Original mapped function SHA256 | `8f397249e08a12338327322581cc17f0b9fe6507a426d2b2a29079a102471c6b` |
| Signature | `int purchase(void* unitManager, int troopType, int unusedBuildingId, int playerId, int queryOnly)` |
| SE European transition hook | Unique AOB at RVA `0x190EBB`, before native reservation writes |
| UI availability check | Caller at `0xD5BCA`, fifth argument `1`, tests affordability without purchasing |
| Simulation purchase batch | Caller at `0xD5446`, fifth argument `0` |
| Returned value | Exact reserved peasant unit ID; failure returns no positive unit ID |

The native purchase checks gold, weapon stocks, and eligible idle peasants; it deducts the original current Archer costs, sets the transformation target to Archer, reserves the peasant, and returns that peasant's unit ID. `NativeRangerRecruitment` invokes this operation inside a strictly scoped transition-event capture, verifies that the captured ID equals the returned ID, and verifies global ID, owner, and transformation target before adding Ranger identity. A fingerprint check against the original mapped function and a live prologue check disable this path on a different binary or incompatible entry hook.

`RequestRecruitment(barracksId, amount)` validates the currently selected custom building, owner, and global ID when queued and again when executed. The caller **must suppress the ordinary MakeTroop action** for this custom click; executing both would buy an extra ordinary Archer batch. The queue allows normal single/Shift/Ctrl quantities and stops when the native purchase fails. Native payment is not emulated.

The original reservation fades the selected peasant through FSM state 109 for 33 simulation updates, then the shared unit loop invokes transformation `0x195D10`; the transformed Archer keeps the same global ID. This is not another native unit-create operation. The Archer subsequently asks `0xBED20(buildingManager, playerId, category=0, unitId)` for its training-ground rally destination and requests a native path to that tile. This audited chain does not move the peasant to a Barracks before transformation. “Emergence from the Barracks” would therefore misdescribe the existing native behavior.

The optional exact routing integration takes `originForUnitGlobal` and the placement adapter as constructor arguments. Persist `unitGlobalId -> barracksGlobalId` with the mod's identities, including while the reserved unit is still a peasant. The guarded `0xBED20` detour resolves that exact live building, then temporarily provides its native formation context to the original native destination selector. `NativeRangerPlacement` snapshots and restores the ordinary registry ID, full six-category formation table and count, Archer rally setting, and Archer formation counter under the engine lock. While computing the custom formation, only the selected main Barracks remains visible to the native training-ground parent scan. No unit positions, movement targets, or guessed coordinates are written. The native selector supplies the destination, and the original Archer FSM performs pathfinding. Per-building counters reset each simulation tick. A separate guarded wrapper around the complete Archer FSM (`0x13F540`, current unit ID at `0x9302C4`) borrows that counter for the full invocation and restores the ordinary counter in `finally`. This is necessary because all three native counter increments occur after the selector returns or on state-105 ticks without a selector call. The shared total Archer count remains native. If the originating building no longer exists, ordinary native routing is used.

`RallyDestinationSelected(unitGlobalId, buildingGlobalId, tileX, tileY)` and the matching log expose actual native target selection for headless acceptance checks. Headless gameplay run `20260920-213448` passed exact destination selection and physical arrival: Ranger global 21 was bound to selected Barracks global 30, the native selector returned tile (373,407), and the unit entered that building’s parent-linked training grounds at (377,407). The ordinary Archer global 20 independently reached its ordinary grounds at (418,392). Direct native purchase also bypasses other mods' managed `GameAction(MakeTroop)` interception, so policies implemented only there will not automatically apply.

Read-only disassembly is recorded in `runtime-research/native-eu-full.txt`, `native-eu-callers.txt`, and `native-recruitment.txt`. `probe_native_recruitment.py` contains the PE/AOB probe used to locate the transition hook.

## Exact building placement identity

An ordinary in-game `PlaceMapperItem` click queues native chore 28, so a synchronous identity scope around the managed click ends too early. A long-lived scope is also unsafe because it can catch an unrelated Barracks. Editor placement can behave differently; do not use that fact to infer game-mode timing.

The installed generic building MapAction path at RVA `0x9179E` reads the building scale and subtracts its integer half from both cursor coordinates at `0x917B8` and `0x917BB`. Stone Barracks mapper 87 has scale 5. The correct `CreatePrefab` coordinates are therefore **cursorX - 2, cursorY - 2**, the footprint's top-left tile. The chore is queued at `0x92155`.

`NativeRangerPlacement.RequestPlacement(cursorX, cursorY, playerId)` performs this conversion, queues the request, and on the simulation tick invokes:

```csharp
GameBuildingManagerAPI.Instance.CreatePrefab(
    playerId, cursorX - 2, cursorY - 2,
    eMappers.MAPPER_BARRACKS_STONE, 5, 0,
    bIsFree: false, bypassPlacementRules: false);
```

This public SE API calls the game's normal build routine, retaining its placement validation, resource deduction, and building initialization. The `CreatePrefab` return value is **not the building ID**. The exact ID comes from `OnBuildingSpawn` in its post phase. The adapter captures that event only during this call on the same thread and only for the expected owner, type, scale, and top-left coordinates, then revalidates the resulting native building before recording its global ID.

The custom UI's committed click must suppress its original MapAction. Ordinary preview calls continue unchanged. The adapter intentionally does not delete or retag arbitrary buildings if an unexpected hook changes the result. An identity mismatch is reported without deleting or refunding an already created entity. Because custom registration is isolated, an unexpected identity mismatch requires investigation before the resulting untagged building can be treated as a working ordinary Barracks.

Read-only evidence: `runtime-research/native-mapaction-placement.txt`, `native-build-chore.txt`, and the SE 1.44 source's `GameBuildingManagerAPI.CreatePrefab` documentation and implementation.

## Native Barracks singleton isolation

The staged headless editor test proved that a custom Barracks initially survived multiple native ticks, but creating an ordinary Barracks subsequently deleted that custom instance. This was native singleton behavior, not a slot reuse race. Static decompilation of the exact installed DLL establishes:

- Native building spawn `0xB47E0` calls player-building registration `0xD0630` with category 5 for stone Barracks. Registration bulldozes the previously registered European Barracks and overwrites the player registry.
- Barracks prefab construction `0x72E10` creates the main building plus three linked training grounds (types 56–58). Formation rebuild `0xC0880` scans those grounds by parent type and writes a single player-wide formation table. Merely suppressing demolition would still corrupt the ordinary Barracks registry or its formation destination.
- Native deletion unregister `0xCFE90` uses the first-building finder `0xBD320` to choose a replacement Barracks, then rebuilds formations. Custom buildings must be excluded from that search too.

`NativeRangerPlacement` now guards the original mapped code and live entry bytes for all three functions before installing PolyHook2 detours. It skips category-5 registration only during the exact custom CreatePrefab scope, excludes persisted custom identities from the ordinary first-building finder, and temporarily masks custom main-building types only while the native ordinary-formation scan executes under the engine lock. A `finally` restores every masked type. Ordinary Barracks construction and registry ownership remain native. The persisted identity predicate must remain available until a deletion finishes; subsequent native registry reconstruction then sees only ordinary Barracks.

Integration now requires `Initialize(libraryHandle, originalMappedImage)` and the constructor's `isRangerBarracks` identity predicate. These hooks compile against the installed `PolyHook2.NET.dll`. Headless editor run `20260920-205300` passed custom/ordinary unit and building coexistence plus save/reload, preserving global IDs 2, 4, 5, and 9. Later editor run `20260920-211247` also passed both creation orders and deletion of a second custom Barracks while retaining the ordinary building and registry. Gameplay run `20260920-213448` then passed paid placement and native recruitment/arrival for both variants; expanded run `20260920-213925` additionally preserved their identities, buildings, resources, ordinary registry, and Ranger origin through actual gameplay save/load. An earlier crash exposed that the installed PolyHook2.NET `ManagedFunctionDetour<T>` stores only the callback address and does not root its delegate; the adapters now retain every native callback explicitly for the full hook lifetime, including across Unity asset-unload garbage collection.

## Private rendering and animation mapping

The published [SkinTest Swordsman runtime](https://github.com/Serpens66/Stronghold-Crusader-DE-Mods/blob/ff993d4a26184f45986d94ff5a0db340550072b0/Testmods/SkinTest/src/SwordsmanSkinRuntime.cs) demonstrates the required renderer hook. SE 1.44 already exposes `OnUnitUnityVisualSpawn`, `OnUnitUnityVisualInterpolate`, and `OnUnitUnityVisualRemove`; `SpriteMapping.SetBodySprite` provides file, frame, alternate-frame flag, player color, foot clipping, and transparency.

`PrivateSpriteRuntime` owns its atlas and frame sprites, calls the original game rendering method first, and replaces the resulting sprite only for units accepted by the Ranger identity predicate. It preserves the renderer color, uses the native TeamColour shader and mask property, and selects the native foot-clipping material cutoffs. It does not mutate the shared Archer sprite arrays.

The private atlas uses `body_archer-N` and optional `body_archer-Nx` names with the **zero-based atlas frame index** N: the renderer converts native image numbers using `image - 1`. An alternate-frame request first uses a separately supplied Nx frame when present, then falls back to the supported normal N donor pose. Only unsupported normal indices retain native Archer artwork. Sprite rects/pivots follow the atlas manifest, with 64 pixels per Unity unit as the generic fallback. The current installed Ranger manifest uses 82 pixels per unit as a provisional calibration. Image rectangles, duplicate IDs, and nonfinite pivots are validated before use.

The installed `output/ranger-atlas-death-expanded` atlas now has **600 mapped entries**: walking 0–127, running 128–255, draw 256–319, level aim 320–327, level release 384–447, front idle 688–703, and standard state-111 death 1176–1367. The final 192 entries encode 24 native death phases in eight directions. Exact death mapping evidence is in `output/art-coverage-research/native-idle-death-evidence.json`; the death frame assets passed validation and contact-sheet inspection before installation. This does not establish an actual gameplay death, special death variants, firing, or finished camera/lighting. The gameplay/save proof remains run `20260920-213925`; that run predates the new death texture.

The optional `EnableFrameTrace(csvPath, includeVanillaArchers)` records observed native file/frame/alternate/direction/state combinations with exact unit and global IDs. This is the supported way to compare rendered Ranger clips against real native animation requests. Camera, lighting, directional order, contact shadows, pivots, and action-to-frame mapping remain **provisional until visually and behaviorally checked**. Private renderer hooking alone does not prove that exported frames have the correct angle or movement cadence.

## Published projects and version compatibility

- The public [VirtualUnitsPrototype runtime](https://github.com/Serpens66/Stronghold-Crusader-DE-Mods/blob/ff993d4a26184f45986d94ff5a0db340550072b0/Testmods/VirtualUnitsPrototype/src/VirtualEntityRuntime.cs) demonstrates persisted virtual units/buildings, distinct HUD presentation, and a scoped `CreatePrefab` spawn capture. Its recruitment correlator uses a ticket/lease and tick window for an Archer transition; that alone is insufficient evidence of the selected origin Barracks. The exact native purchase adapter above addresses that ambiguity for this installed binary.
- Current [SHCDE-SE compatibility documentation](https://gitlab.com/rawra-stronghold-crusader/shcde-script-extender/-/blob/5b4d48e732e9b6e2e93c135f0b28ce5b9d8bcd33/README.md) lists game `2.8.0.2` with SE `1.43.0+` or `2.3.0+`. A game version and an extender version are separate numbers.
- SE **2.4.0 exists**, and the inspected current tag is **2.8.0**. The 2.x major upgrade changes the low-level dependency namespace from Zhuqiaomon to redbird and changes the library-load interface, so binaries compiled against 1.44 cannot simply be assumed compatible. The adapters intentionally target the installed 1.44 and do not require upgrading it.
- SE 1.44 already has mod save payload support and chore-backed custom packet support. Having those APIs does not establish multiplayer determinism. The current direct tick queues are local operations and must remain disabled in multiplayer until custom commands, identity state, ordering, save/restore, and all clients are tested together.

## Recruitment fixture popularity bug identified

The generated keep/armoury/two-Barracks fixture initially stalled before any purchase: its first native peasant repeatedly entered AI state 110, and ordinary `GameAction(MakeTroop)` recruitment selected that same entity. A native-only control with all Ranger hooks disabled reproduced the problem. Trace `output/headless-tests/20260920-212328-bepinex.log` recorded the first peasant progressing from native states 109 → 4 → 5 → 110 at tick 131, then its death counter resetting to 1 at ticks 183 and 235 without any delete event.

Static inspection identified a fixture input error: `GamePlayerManagerAPI.SetPlayerPopularity(1, 100)` writes **raw fixed-point popularity 100, equivalent to 1%**. The API clamps its input to 10,000 and writes `r_CurrentPopularity` directly; 100% requires 10,000. The native population controller at RVA `0xD2C40` indexes its population-rate table using raw popularity divided by 500. A raw value of 100 therefore chooses the lowest, negative population-growth rate. When its accumulator reaches zero, it resets the accumulator and calls departure routine `0xCD1F0`.

That departure routine selects the first alive Peasant belonging to the player without excluding a peasant already in state 110. It again sets state 110 and resets the death counter to zero. The peasant death FSM itself increments the counter to 33 before marking the unit for deletion; it does not reset that counter. Repeated departure selection therefore explains why the observed entity repeatedly starts dissolving but never reaches deletion, independently of the Ranger hooks. The native purchase eligibility loop also omits state 110 from its exclusions, explaining why both ordinary and custom purchases selected the same stuck entity.

The fixture was corrected to seed popularity 10,000 and assert its readback. Native-only control `output/headless-tests/20260920-212959-result.json` then passed: a genuine peasant settled, ordinary MakeTroop transformed its original global ID, deducted the native cost (gold 5,000 → 4,988), and physically reached the ordinary Barracks’ parent-linked grounds. This verifies that the fixture input correction resolves the observed native control failure without unit-state repair or production hook changes. The full Ranger gameplay run `20260920-213448-result.json` subsequently passed paid construction, native transformation/payment, and physical arrival at the correct parent-linked grounds for both the Ranger and ordinary Archer. Earlier fixture failures are not evidence of a headless rendering dependency: audited native fade/transform states do not wait for Unity sprite loading.

Read-only evidence is preserved in `runtime-research/native-population-controller.txt`, the exact DLL's `FUN_1800cd1f0` decompilation, `runtime-research/native-decomp-12a8f0.txt`, and SE 1.44 `GamePlayerManagerAPI.cs` at `SetPlayerPopularity`.

The installed delete-hook AOB has exactly one on-disk match, RVA `0x1869C0`. In run `20260920-211432`, module base `0x24137D10000` plus that RVA equals the logged detour address `0x24137E969C0`. Decompiling the installed `SHCDESE.dll` confirms that its wrapper invokes the original unless `SkipOriginalFunction` is set. Native deletion clears the unit struct unconditionally. `BulkUnitDetours` installs this hook eagerly with its 74-hook transaction; the Ranger's delete-event subscription does not lazily activate a new native hook. No AIStateTracker function clones were enabled in that run.

`runtime-research/HeadlessNativeUnitTrace.cs` provides a bounded, read-only diagnostic that can run in the native-control fixture without enabling Ranger features. `CreateForHeadless(logger, module)` requires both Unity batch mode and `-ranger-smoke-test`; it observes only the first four native slots for at most 1,200 ticks and 240 log messages per map. It records state/alive/target transitions, fade-counter boundaries, native FSM pointers, path components, and delete/transition event phases. It installs no native detours and writes no game fields.

## Verified gameplay acceptance and remaining work

Headless gameplay run `output/headless-tests/20260920-213448-result.json` passed the paid construction and recruitment path. The custom HUD placed native Barracks slot 19/global 30, deducted the live 15-stone cost, and created one 5×5 main footprint plus three grounds with exact parent links. Both pre-existing Barracks survived, and the ordinary registry retained slot 15. The main footprint starts at the cursor minus two tiles. SE fields named `r_TilePositionXEnd/YEnd` are actually reachable entry/perimeter coordinates calculated by native `0xBB3D0`, so footprint checks use begin coordinates plus `r_OccupyTileGridSize` and actual tile occupancy instead.

Each purchase transformed an existing peasant without changing its global ID and deducted the current native cost of 12 gold plus one bow. The ordinary Archer reached its ordinary grounds; the Ranger produced an exact native origin/target event and physically entered the selected custom building’s linked grounds. This establishes functioning additive singleplayer recruitment in that fixture; it does not establish all gameplay situations or finished artwork.

Expanded run `output/headless-tests/20260920-213925-result.json` repeated those construction and recruitment checks and then saved and reloaded an actual `.sav` file. It preserved both exact recruited unit global IDs and their ordinary/Ranger classifications, all three Barracks classifications, the ordinary registry, resources, and the Ranger’s persisted origin building global ID 29. This is gameplay persistence evidence beyond the earlier editor-map test. A new native rally selection after that reload remains a separate behavioral check.

1. Test a new native rally selection after gameplay reload and deletion of the originating building. Actual gameplay save/load already preserves exact unit/building identities, resources, ordinary registry, and the Ranger origin mapping; editor-map persistence and deletion of a second custom building have also passed.
2. Test concurrent batches, insufficient gold, missing bows, no eligible peasants, changed ownership, destroyed-building requests, and unit death. The direct native purchase retains native affordability checks but bypasses policies implemented solely in managed MakeTroop interception, including additional Tweaker recruit caps.
3. Verify native direction/action mapping, sprite scale, pivot, camera, team color, wall clipping, occlusion, and shadow placement. Incomplete states still retain native Archer artwork; automated simulation success does not settle visual acceptance.
4. Keep the singleplayer restriction. Multiplayer needs replicated commands, deterministic identity state and ordering, and testing on all clients.

Automated game checks must use `scripts/test-headless.ps1` under the workspace's AGENTS.md constraints. The runner now gives its game process BelowNormal CPU priority to defer to foreground work. No visible game or desktop automation is required by these static adapters or this investigation. Passive native finder/formation hooks also explicitly fall through to the unmodified native implementation in multiplayer, including when an authored map contains persisted custom identities.
