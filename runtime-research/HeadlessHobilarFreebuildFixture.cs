using BepInEx.Logging;
using CrusaderDE;
using SHCDESE.API;
using SHCDESE.Interop;
using SHCDESE.Interop.Enums;
using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using MonoMod.RuntimeDetour;

namespace RangerPrototype
{
    /// <summary>
    /// Standalone, opt-in batch fixture. Reuses the stock-sprite wait and editor-map-to-real-
    /// freebuild sequence proven by HeadlessRecruitmentTest, leaving that Ranger fixture intact.
    /// Native map placement creates a real Stables; no horse counter or stable link is written.
    /// </summary>
    internal sealed unsafe class HeadlessHobilarFreebuildFixture : IDisposable
    {
        private delegate void SetGameStateDelegate(GameData data, EngineInterface.PlayState state);

        private const float SetupBudgetSeconds = 240;
        private const float AuditBudgetSeconds = 200;
        private readonly ManualLogSource log;
        private readonly Action<bool, string> complete;
        private readonly HeadlessStockSpriteReadiness stockSprites;
        private readonly HeadlessHobilarRecruitmentAudit audit;
        private readonly object engineLock;
        private readonly string fixturePath;
        private float deadline = float.MaxValue, nextStep, nextDiagnostic;
        private int stage, barracksId, stableId;
        private uint barracksGlobal, stableGlobal;
        private readonly Dictionary<byte[], byte> originalKnightPermissions = new Dictionary<byte[], byte>();
        private SetGameStateDelegate setGameStateCallback, setGameStateOriginal;
        private Hook gameStateHook;
        private int permissionReassertions;
        private string permissionFailure;
        private bool done, loggedPreflight;

        internal HeadlessHobilarFreebuildFixture(ManualLogSource log,
            NativeHobilarRecruitment recruitment, VariantIdentities identities,
            Action<bool, string> complete, string outputDirectory)
        {
            string[] args = Environment.GetCommandLineArgs();
            if (!UnityEngine.Application.isBatchMode ||
                Array.IndexOf(args, "-batchmode") < 0 ||
                Array.IndexOf(args, "-nosound") < 0 ||
                Array.IndexOf(args, "-hobilar-recruitment-test") < 0)
                throw new InvalidOperationException("Hobilar freebuild fixture requires its explicit silent Unity batch flag.");
            this.log = log ?? throw new ArgumentNullException(nameof(log));
            this.complete = complete ?? throw new ArgumentNullException(nameof(complete));
            if (string.IsNullOrWhiteSpace(outputDirectory)) throw new ArgumentException("Missing fixture output directory.", nameof(outputDirectory));
            stockSprites = new HeadlessStockSpriteReadiness(log, "hobilar-horse-receipt");
            audit = new HeadlessHobilarRecruitmentAudit(log, recruitment, identities, OnAuditFinished);
            engineLock = typeof(global::EngineInterface)
                .GetField("threadLock", BindingFlags.Static | BindingFlags.NonPublic)?.GetValue(null)
                ?? throw new MissingFieldException("EngineInterface.threadLock");
            Directory.CreateDirectory(outputDirectory);
            fixturePath = Path.Combine(Path.GetFullPath(outputDirectory),
                "hobilar-horse-" + Guid.NewGuid().ToString("N") + ".map");
        }

        /// <summary>Call from the future headless-only Plugin update branch; no production path does.</summary>
        internal void Tick()
        {
            if (done) return;
            try
            {
                if (stage >= 8)
                {
                    lock (engineLock)
                    {
                        Require(permissionFailure == null, "Knight permission scope failed: " + permissionFailure);
                        ReassertCurrentKnightPermission("fixture-update");
                    }
                }
                audit.Poll();
                if (done) return;
                float now = UnityEngine.Time.realtimeSinceStartup;
                if (now > deadline) throw new TimeoutException("Hobilar fixture stage=" + stage + "; " + Describe());
                if (now < nextStep) return;
                MainViewModel vm = MainViewModel.Instance;
                switch (stage)
                {
                    case 0:
                        if (vm == null || !MainViewModel.viewModelLoaded || vm.HUDmain == null || vm.IngameUI == null ||
                            vm.HUDBuildingPanel == null || Director.instance == null || EditorDirector.instance == null ||
                            GameMap.instance == null) return;
                        if (!stockSprites.Ready()) return;
                        deadline = now + SetupBudgetSeconds;
                        Require(!Director.instance.SimRunning, "Refusing to replace an existing map.");
                        vm.InitNewScene(global::Enums.SceneIDS.MapEditor);
                        EditorDirector.instance.createNewMap(160, global::Enums.GameModes.BUILD, false, false);
                        Advance(1, 1); break;
                    case 1:
                        PlaceNativeMapBuilding(global::Enums.eMappers.MAPPER_KEEP2, 400, 420);
                        Advance(2, 1); break;
                    case 2:
                        Require(GamePlayerManagerAPI.Instance.GetPlayerKeepId(1) > 0,
                            "Native Keep placement did not create a Keep.");
                        PlaceNativeMapBuilding(global::Enums.eMappers.MAPPER_ARMOURY, 385, 408);
                        Advance(3, 1); break;
                    case 3:
                        Require(GamePlayerManagerAPI.Instance.TryGetPlayerResourcesById(1, out GamePlayerResources* resources) &&
                            resources != null && resources->r_FirstArmouryId > 0,
                            "Native Armoury placement did not create an Armoury.");
                        PlaceNativeMapBuilding(global::Enums.eMappers.MAPPER_BARRACKS_STONE, 415, 385);
                        Advance(4, 1); break;
                    case 4:
                        Require(TryFindOwnedBuilding(eStructs.STRUCT_BARRACKS_STONE, 0, out barracksId, out barracksGlobal),
                            "Native Barracks placement did not create an owned Barracks.");
                        PlaceNativeMapBuilding(global::Enums.eMappers.MAPPER_STABLES, 430, 405);
                        Advance(5, 1); break;
                    case 5:
                        Require(TryFindOwnedBuilding(eStructs.STRUCT_STABLES, 0, out stableId, out stableGlobal),
                            "Native Stables placement did not create an owned stable.");
                        MainControls.instance.StopAllPlacement();
                        EngineInterface.SetUTF8MapName("Hobilar horse receipt fixture");
                        Require(EngineInterface.SaveSaveGame(fixturePath, 400, 400, 400, 400,
                            false, false, true), "Hobilar fixture map save failed.");
                        Advance(6, 1); break;
                    case 6:
                        Director.instance.stopSimThread();
                        vm.PreStartMapMission();
                        EngineInterface.sendPath(UnityEngine.Application.streamingAssetsPath,
                            ConfigSettings.GetMpAutoSavePath(), ConfigSettings.GetSavesPath());
                        var init = EngineInterface.loadJustBuildMap(fixturePath, false, 0, 0, 0, 0, 0, 0, 0, 4, 0,
                            true, false, false, false, Array.Empty<byte>());
                        Require(init.errorCode == 1, "Native freebuild fixture load returned " + init.errorCode);
                        EditorDirector.instance.postLoading(init);
                        vm.Show_BlackOut = false;
                        Advance(7, 2); break;
                    case 7:
                        Require(!vm.IsMapEditorMode && Director.instance.SimRunning &&
                            !GamePlayerManagerAPI.Instance.IsInMapEditor(),
                            "Hobilar fixture did not enter real native gameplay.");
                        Require(GamePlayerManagerAPI.Instance.GetLocalPlayerId() == 1,
                            "Hobilar fixture local player changed.");
                        Require(TryFindOwnedBuilding(eStructs.STRUCT_BARRACKS_STONE, barracksGlobal,
                            out barracksId, out _) &&
                            TryFindOwnedBuilding(eStructs.STRUCT_STABLES, stableGlobal,
                            out stableId, out _),
                            "Exact Barracks or Stables global identity was lost on freebuild load.");
                        PermitKnightForFixture();
                        SeedEquipmentAndGold();
                        log.LogInfo("HOBILAR_FIXTURE native freebuild ready: " + Describe());
                        Advance(8, 1); break;
                    case 8:
                        if (!HasReadyPeasantAndHorse())
                        { LogWaiting(now); return; }
                        Require(TryFindOwnedBuilding(eStructs.STRUCT_BARRACKS_STONE, barracksGlobal,
                            out barracksId, out _) &&
                            TryFindOwnedBuilding(eStructs.STRUCT_STABLES, stableGlobal,
                            out stableId, out _),
                            "Barracks or Stables disappeared while awaiting an actual horse.");
                        // The native state snapshot can change between stage 7 and the horse spawn.
                        lock (engineLock)
                        {
                            ReassertCurrentKnightPermission("before-audit");
                            if (!loggedPreflight)
                            {
                                loggedPreflight = true;
                                log.LogInfo("HOBILAR_FIXTURE Knight permission before audit=1 arrays=" +
                                    originalKnightPermissions.Count + " reassertions=" + permissionReassertions);
                            }
                        }
                        if (!audit.TryStart(barracksId, 1, out string diagnostic))
                        {
                            // Stable may report an unused horse before a free slot becomes visible.
                            if (diagnostic != null && diagnostic.StartsWith("No available stable horse/slot", StringComparison.Ordinal))
                            { LogWaiting(now); return; }
                            throw new InvalidOperationException("Hobilar audit could not start: " + diagnostic);
                        }
                        deadline = now + AuditBudgetSeconds;
                        Advance(9, 0); break;
                    case 9:
                        // The audit's native tick observer owns transaction/horse proof.
                        // Tick() continues to call audit.Poll() for a stopped simulation.
                        break;
                }
            }
            catch (Exception error) { Finish(false, "stage=" + stage + ": " + error); }
        }

        private void PlaceNativeMapBuilding(global::Enums.eMappers mapper, int x, int y)
        {
            Require(MainViewModel.Instance.IsMapEditorMode, "Native map building fixture left editor mode.");
            EditorDirector.instance.placeBuildingInteraction(mapper);
            lock (engineLock)
            {
                EngineInterface.PlaceMapperItem((int)mapper, x, y, 0, 1, false, true, 0);
                EngineInterface.PlaceMapperItem((int)mapper, x, y, 0, 1, false, false, 1);
            }
            log.LogInfo("HOBILAR_FIXTURE native map building requested: " + mapper + " at " + x + "," + y);
        }

        private bool TryFindOwnedBuilding(eStructs type, uint expectedGlobal,
            out int id, out uint global)
        {
            id = 0; global = 0;
            lock (engineLock)
            {
                var buildings = GameBuildingManagerAPI.Instance.GetBuildingsAsSpan();
                for (int i = 0; i < buildings.Length; i++)
                {
                    ref GameBuilding building = ref buildings[i];
                    if (building.r_AliveState != AliveState.IsAlive || building.r_PlayerIdOwner != 1 ||
                        building.r_BuildingType != type || building.r_GlobalId == 0 ||
                        (expectedGlobal != 0 && building.r_GlobalId != expectedGlobal)) continue;
                    if (id != 0 && expectedGlobal == 0)
                        throw new InvalidOperationException("Fixture unexpectedly has multiple owned " + type + " buildings.");
                    id = i + 1; global = building.r_GlobalId;
                }
                return id > 0;
            }
        }

        private void SeedEquipmentAndGold()
        {
            lock (engineLock)
            {
                var players = GamePlayerManagerAPI.Instance;
                players.SetTaxesMode(1, TaxesMode.None);
                Require(players.SetPlayerGold(1, 5000), "Could not seed fixture gold.");
                Require(players.SetPlayerPopularity(1, 10000), "Could not seed fixture popularity.");
                Require(players.TryAddGood(1, eGoods.STORED_SPEARS, 20),
                    "Could not stock the native Armoury with spears.");
                Require(players.TryAddGood(1, eGoods.STORED_LEATHER_ARMOUR, 20),
                    "Could not stock the native Armoury with leather armour.");
            }
        }

        private void PermitKnightForFixture()
        {
            lock (engineLock)
            {
                Require(gameStateHook == null, "Knight mission permission was already scoped.");
                const BindingFlags flags = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic;
                MethodInfo method = typeof(GameData).GetMethod("setGameState", flags, null,
                    new[] { typeof(EngineInterface.PlayState) }, null)
                    ?? throw new MissingMethodException("GameData.setGameState(EngineInterface.PlayState)");
                setGameStateCallback = OnSetGameState;
                gameStateHook = new Hook(method, setGameStateCallback);
                setGameStateOriginal = gameStateHook.GenerateTrampoline<SetGameStateDelegate>();
                ReassertCurrentKnightPermission("stage-7");
                log.LogInfo("HOBILAR_FIXTURE Knight permission scope active on managed game-state refresh.");
            }
        }

        private void OnSetGameState(GameData data, EngineInterface.PlayState state)
        {
            lock (engineLock)
            {
                if (!done && stage >= 7 && permissionFailure == null)
                {
                    try { ReassertKnightPermission(state?.troop_types_available, "state-refresh"); }
                    catch (Exception error)
                    {
                        permissionFailure = error.Message;
                        log.LogError("HOBILAR_FIXTURE Knight permission refresh failed: " + error);
                    }
                }
            }
            // Publish the incoming snapshot only after its permission is scoped.
            setGameStateOriginal(data, state);
        }

        private void ReassertCurrentKnightPermission(string source) => ReassertKnightPermission(
            GameData.Instance?.lastGameState?.troop_types_available, source);

        private void ReassertKnightPermission(byte[] available, string source)
        {
            Require(available != null && available.Length > 6,
                "Native freebuild has no managed Knight mission permission to scope (" + source + ").");
            if (!originalKnightPermissions.ContainsKey(available))
            {
                originalKnightPermissions.Add(available, available[6]);
                if (originalKnightPermissions.Count <= 3)
                    log.LogInfo("HOBILAR_FIXTURE captured Knight permission array=" +
                        originalKnightPermissions.Count + " original=" + available[6] + " source=" + source);
            }
            if (available[6] == 1) return;
            byte before = available[6];
            available[6] = 1;
            permissionReassertions++;
            if (permissionReassertions <= 3)
                log.LogInfo("HOBILAR_FIXTURE reasserted Knight permission " + before +
                    "->1 source=" + source + ".");
        }

        private void RestoreKnightPermission()
        {
            lock (engineLock)
            {
                try
                {
                    gameStateHook?.Dispose();
                    gameStateHook = null;
                }
                finally
                {
                    foreach (var item in originalKnightPermissions)
                        item.Key[6] = item.Value;
                    if (originalKnightPermissions.Count > 0)
                        log.LogInfo("HOBILAR_FIXTURE restored Knight permission arrays=" +
                            originalKnightPermissions.Count + " reassertions=" + permissionReassertions + ".");
                    originalKnightPermissions.Clear();
                }
            }
        }

        private bool HasReadyPeasantAndHorse()
        {
            // As in HeadlessRecruitmentTest, a ready-peasant counter alone can include a
            // newly spawned peasant still dissolving/emerging from the keep. Await native idle.
            lock (engineLock)
            {
                if (!GamePlayerManagerAPI.Instance.TryGetPlayerResourcesById(1, out GamePlayerResources* resources) ||
                    resources == null || resources->r_ReadyPeasants < 1 ||
                    resources->r_UnusedHorsesTotal < 1) return false;
                var units = GameUnitManagerAPI.Instance.GetUnitsAsSpan();
                for (int i = 0; i < units.Length; i++)
                    if (units[i].r_AliveState == AliveState.IsAlive &&
                        units[i].r_ControllableForPlayerId == 1 &&
                        units[i].r_UnitChimp == eChimps.CHIMP_TYPE_PEASANT &&
                        units[i].r_AIState == 8 &&
                        units[i].r_LinkedProductionBuildingId > 0 &&
                        units[i].r_TransformIntoUnitOfType == eChimps.CHIMP_TYPE_NULL)
                        return true;
                return false;
            }
        }

        private void LogWaiting(float now)
        {
            if (now < nextDiagnostic) return;
            string counters = "resources unavailable";
            int permissionArrays, reassertions;
            lock (engineLock)
            {
                if (GamePlayerManagerAPI.Instance.TryGetPlayerResourcesById(1, out GamePlayerResources* resources) &&
                    resources != null)
                    counters = "readyPeasants=" + resources->r_ReadyPeasants +
                        " unusedHorses=" + resources->r_UnusedHorsesTotal;
                permissionArrays = originalKnightPermissions.Count;
                reassertions = permissionReassertions;
            }
            log.LogInfo("HOBILAR_FIXTURE waiting for a native ready peasant and stable horse: " +
                counters + "; permissionArrays=" + permissionArrays +
                " reassertions=" + reassertions + "; " + Describe());
            nextDiagnostic = now + 10;
            nextStep = now + 1;
        }

        private string Describe() => "stage=" + stage + " barracks=" + barracksId + "/" + barracksGlobal +
            " stable=" + stableId + "/" + stableGlobal + " map=" + fixturePath;

        private void Advance(int next, float wait)
        { stage = next; nextStep = UnityEngine.Time.realtimeSinceStartup + wait; }

        private static void Require(bool condition, string message)
        { if (!condition) throw new InvalidOperationException(message); }

        private void OnAuditFinished(bool pass, string details)
        { Finish(pass, "native horse receipt: " + details); }

        private void Finish(bool pass, string details)
        {
            if (done) return;
            done = true;
            try { audit.Dispose(); }
            finally { RestoreKnightPermission(); }
            log.LogInfo("HOBILAR_FIXTURE_" + (pass ? "PASS " : "FAIL ") + details);
            complete(pass, details);
        }

        public void Dispose()
        {
            done = true;
            try { audit.Dispose(); }
            finally { RestoreKnightPermission(); }
        }
    }
}
