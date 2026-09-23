# Hobilar native purchase route

Current installed status and test evidence are in `HOBILAR_STATUS.md`. This guide records the
purchase contract originally developed in the 0.8.5 candidate; 0.8.7 passed the isolated native
horse receipt (`output/headless-tests/20260923-033459-result.json`). User-visible QA is pending.

`runtime-research/NativeHobilarRecruitment.cs` is wired from `Plugin.cs` and the typed Hobilar
Barracks route on `dev`. It is constructed only after a validated private
Hobilar atlas is loaded, using the shared v3 `VariantIdentities` store, an ordinary stone-Barracks
predicate, the singleplayer mutation predicate, and the configured gold-cost provider. The
**provisional** default is **30 gold**. This is below the Script Extender's documented native Knight
default of 40; it is a purchase-plumbing value, **not a verified Stronghold 2 Hobilar price**. The
equipment is one spear, one set of leather armour and one stable horse. The route and validated
atlas are installed in 0.8.7; `installed.json` records the exact files.

The service verifies the same installed native purchase function RVA `0x190CA0`/SHA-256 fingerprint already audited for Ranger. For both availability (`queryOnly=1`) and payment (`queryOnly=0`), it holds `EngineInterface.threadLock`, temporarily swaps only the Knight gold/goods table, calls native purchase, and restores the exact live Knight values in `finally`. The goods slots are `STORED_SPEARS`, `STORED_LEATHER_ARMOUR`, `STORED_NULL`, `_SE_REQUIRE_HORSE`. The horse marker **must be fourth** and is never passed to stockpile `GetGoodAmount`.

Purchase requests are queued to a native simulation tick. On that tick the service rechecks the Barracks' live global ID, owner, building type, mission Knight permission and singleplayer status. During the native call it accepts only one `OnUnitTransition` **Pre** event from `EuropeanBarracks` targeting Knight for that same player. It then requires the returned unit ID, captured global ID, live owner and Knight transformation target to agree, and verifies the synchronous gold, spear and leather deltas. Only then does it write `sh2:hobilar` by **unit global ID** and persist the Barracks global origin. A failed proof leaves any already-paid recruit native; it never deletes, refunds or retypes the unit.

Horse evidence remains **unverified in play**. The receipt records `GamePlayerResources.r_UnusedHorsesTotal` before/after native purchase and the new unit's `r_LinkedStableBuildingId`/`r_LinkedStableGlobalId` at reservation. The native call initially reserves a peasant for Knight transformation, so a stable link or horse-count change may occur on a later tick rather than at this reservation point. Neither an unchanged immediate count nor a zero immediate link proves that no horse was consumed. The wired headless trace must follow the exact global ID through transformation and record stable slot links and free-horse counts before the candidate is accepted; cancellation, death and save/load are further gates. The service does not create or link a stable horse itself.

`Plugin.OnTransition` now uses key/carrier-aware cleanup: a `sh2:hobilar` tag survives peasant→Knight and Knight→Knight, while a wrong source/destination carrier removes it. The Ranger rule remains exactly "keep only when the next carrier is Archer," including v1/v2 saves migrated to Ranger. The cleanup also remembers each observed native slot's global ID and retires its old tag if that slot reappears with a different global ID; save load and map clear reset this short-lived slot history. This does not yet model a mounted unit changing to a distinct dismounted carrier. Mount/dismount must gain an explicit typed transition policy before it is enabled.

Offline tests exercise temporary table restoration on success and exceptions, fourth-slot horse exclusion, the exact transition gate, receipt failures and v3 identity persistence. Earlier GuiOnly and Full builds compiled the wired source, but no Hobilar game launch, installation or live payment validation has been recorded. Any other mod that mutates Knight costs without taking `EngineInterface.threadLock` can still race this scoped swap; compatibility needs a shared cost API or coordinated hook before production activation.

## Wired headless horse audit, not yet run

`runtime-research/HeadlessHobilarFreebuildFixture.cs` now supplies the missing batch setup without changing Ranger's `HeadlessRecruitmentTest`. It reuses that fixture's stock-sprite readiness and native editor-map→real-freebuild sequence, placing stock Keep, Armoury, ordinary Barracks and `MAPPER_STABLES` on its own temporary map. In gameplay it seeds gold, spears, leather armour and popularity, then waits for a native unused stable horse **and a settled idle peasant**. It re-finds the Barracks and Stables by their exact building global IDs after map load, then hands the live owned Barracks ID to `HeadlessHobilarRecruitmentAudit.TryStart`. It never writes horse counters or stable links. The setup wait is capped at 240 seconds; once the audit starts its fixture callback has a separate 200-second cap.

`runtime-research/HeadlessHobilarRecruitmentAudit.cs` is a batch-only, one-recruit observer. Its `TryStart(barracksId, playerId, out diagnostic)` first snapshots all owned stables and returns false **without purchasing** when no stable/free horse/slot exists or the native Knight query refuses the transaction. It then requests exactly one Hobilar through the wired service and follows its global ID through peasant reservation, Knight transformation and a bidirectional stable-slot link. It records exact gold/spear/leather deltas, `r_UnusedHorsesTotal`, each stable's `r_TotalHorses`/`r_UsedHorses`, all four slot unit/global-ID pairs, and the unit's own stable ID/global-ID fields. A stable link must match in both directions before the core proof can pass. Snapshots are change-logged and capped at 128 lines; the audit has a 5,000-tick and 180-second bound. The fixture calls `audit.Poll()` from its `Tick()` so a stalled simulation cannot evade the wall-clock bound.

The observer also records a matched unit deletion before or after Knight transformation, melee/projectile kill events, and a subsequent save-load Post event with identity and bidirectional stable-link readback. It does not cause cancellation, combat/death or save/load. These flags remain "not exercised" unless the fixture deliberately runs those stages. For an extended fixture use `autoCompleteCore: false`, call read-only `MarkBeforeSave()` just before the fixture's native save operation, and call `CompleteAfterOptionalStages()` once its actions and checks finish; the same bounds still apply. A deletion before transformation is labelled **removed-before-Knight**, not assumed to mean a particular cancellation mechanism. The audit never creates or mutates stable links. It reads the four `ushort` native unit-ID fields directly because the current SE `GetStablesUnitIdLink` implementation casts their address to `int*`, which combines adjacent IDs.

Current integration points:

1. `runtime/Plugin.cs` reads `-hobilar-recruitment-test`, initializes the Hobilar recruiter when
   the validated atlas is present, and ticks `HeadlessHobilarFreebuildFixture` in its own batch
   branch. The result uses the existing JSON contract with scope
   `hobilar-native-horse-recruitment`. The fixture independently requires `-batchmode`,
   `-nosound`, and `-hobilar-recruitment-test`.
2. `scripts/test-headless.ps1 -HobilarRecruitment` is isolated from the other test modes, appends
   the dedicated flag and verifies that result scope. Its default overall timeout is **540 seconds**.
   It may start only its own hidden batch process after refusing a running game. The test has not
   yet run against an installed complete v2 atlas, so no PASS stamp exists.

`Plugin.OnTransition` currently gates cleanup with `CanInteract()` and thus does not run in the map editor when `CanEdit()` alone is true. The audited SE transition hook sources are European/mercenary purchase, worker assignment and disband; editor placement is tagged through `OnUnitCreate` rather than a transition. This branch leaves the gate unchanged. The staged editor button still needs a headless/editor check of disband or any other action that might require `CanEdit()` cleanup.
