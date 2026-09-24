using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using BepInEx.Logging;
using CrusaderDE;
using SHCDESE.API;
using SHCDESE.Interop;
using AliveState = SHCDESE.Interop.Enums.AliveState;

namespace RangerPrototype
{
    /// <summary>
    /// Opt-in batch-mode integration test. Tick on the Unity thread after plugin initialization.
    /// Uses the same commands as the custom tiles, not desktop input. Creates only a new map and
    /// a uniquely named test file. Completion does not quit the application; the caller owns exit.
    /// </summary>
    public sealed unsafe class HeadlessEditorTest
    {
        private const string RendererNotBoundMessage = "Sprite audit needs bound Ranger and ordinary Archer renderers.";
        private const float RendererReadinessLimitSeconds = 20f;
        private const float TestBudgetSeconds = 180f;
        private readonly ManualLogSource _log;
        private readonly RangerHudAdapter _hud;
        private readonly Func<int, bool> _isRanger;
        private readonly Func<int, bool> _isHobilar;
        private readonly Func<int, bool> _isRangerBarracks;
        private readonly Action<bool, string> _complete;
        private readonly string _savePath;
        private float _deadline = float.MaxValue; // armed at stage 0 once stock sprites are ready
        private readonly object _engineLock;
        private readonly Func<int> _readOrdinaryBarracksId;
        private readonly Func<string> _auditSprites;
        private readonly HeadlessStockSpriteReadiness _stockSprites;
        private readonly Func<Action<bool, string>, HeadlessEditorCombatAudit> _createFreshCombatAudit;
        private readonly bool _legacyBuildingFixture;
        private readonly Func<int, int, string> _probeEditorGhost;
        private HeadlessEditorCombatAudit _freshCombat;
        private bool _freshCombatFinished, _freshCombatSuccess;
        private string _freshCombatDetails;
        private string _spriteAuditResult;
        private float _spriteReadinessStarted = -1f, _nextSpriteReadinessLog;
        private int _spriteReadinessAttempts;
        private int _stage;
        private int _minimumSimulationTick;
        private float _nextStep;
        private readonly HashSet<int> _watchedUnitSlots = new HashSet<int>();
        private readonly HashSet<int> _watchedBuildingSlots = new HashSet<int>();
        private Snapshot _beforeReload;
        private Snapshot _afterReload;
        private uint _addedBarracksGlobal;
        private int _ordinaryRegistryBefore;
        private bool _done;

        public HeadlessEditorTest(ManualLogSource log, RangerHudAdapter hud,
            Func<int, bool> isRanger, Func<int, bool> isHobilar, Func<int, bool> isRangerBarracks,
            Action<bool, string> complete, string saveTestDirectory = null,
            Func<int> readOrdinaryBarracksId = null, Func<string> auditSprites = null,
            Func<Action<bool, string>, HeadlessEditorCombatAudit> createFreshCombatAudit = null,
            bool legacyBuildingFixture = false, Func<int, int, string> probeEditorGhost = null)
        {
            if (!UnityEngine.Application.isBatchMode)
                throw new InvalidOperationException("The automated editor test requires batch mode.");
            _log = log ?? throw new ArgumentNullException(nameof(log));
            _hud = hud ?? throw new ArgumentNullException(nameof(hud));
            _isRanger = isRanger ?? throw new ArgumentNullException(nameof(isRanger));
            _isHobilar = isHobilar ?? throw new ArgumentNullException(nameof(isHobilar));
            _isRangerBarracks = isRangerBarracks ?? throw new ArgumentNullException(nameof(isRangerBarracks));
            _complete = complete ?? throw new ArgumentNullException(nameof(complete));
            _readOrdinaryBarracksId = readOrdinaryBarracksId;
            _auditSprites = auditSprites;
            _stockSprites = new HeadlessStockSpriteReadiness(_log, "editor");
            _createFreshCombatAudit = createFreshCombatAudit;
            _legacyBuildingFixture = legacyBuildingFixture;
            _probeEditorGhost = probeEditorGhost;
            _engineLock = typeof(EngineInterface).GetField("threadLock", BindingFlags.NonPublic | BindingFlags.Static)?.GetValue(null)
                ?? throw new MissingFieldException("EngineInterface.threadLock");
            // SE-01. The 180s budget covers the TEST, not the game's startup: the stock sprite load alone
            // takes 46-57s under SE 2.8.0 and, counted here, it consumed the budget that the stage-4
            // reload verification then ran out of (20260923-011727). Same rule as the recruitment test.
            if (!string.IsNullOrEmpty(saveTestDirectory))
            {
                Directory.CreateDirectory(saveTestDirectory);
                _savePath = Path.Combine(Path.GetFullPath(saveTestDirectory),
                    "ranger-editor-test-" + Guid.NewGuid().ToString("N") + ".map");
            }
        }

        public void Tick()
        {
            if (_done) return;
            try
            {
                float now = UnityEngine.Time.realtimeSinceStartup;
                if (now > _deadline) throw new TimeoutException("Editor test timed out at stage " + _stage);
                if (now < _nextStep) return;
                MainViewModel vm = MainViewModel.Instance;
                switch (_stage)
                {
                    case 0:
                        if (vm == null || !MainViewModel.viewModelLoaded ||
                            vm.HUDmain == null || vm.HUDBuildingPanel == null || vm.IngameUI == null ||
                            Director.instance == null || EditorDirector.instance == null || GameMap.instance == null)
                            return;
                        // Intro starts and completes the stock resource/material coroutine.
                        // Switching scenes first hides Intro and can prevent that startup forever.
                        if (!_stockSprites.Ready()) return;
                        if (_deadline == float.MaxValue) _deadline = now + TestBudgetSeconds;
                        if (Director.instance.SimRunning)
                            throw new InvalidOperationException("Refusing to replace an already running map.");
                        // Exact sequence used by FRONT_EditorSetup.ButtonClicked("Start").
                        Director.instance.SetWaitCursor();
                        vm.InitNewScene(global::Enums.SceneIDS.MapEditor);
                        EditorDirector.instance.createNewMap(160, global::Enums.GameModes.BUILD, false, false);
                        _log.LogInfo("RANGER_EDITOR_TEST: created disposable 160x160 editor map.");
                        _stage = 1;
                        _nextStep = now + 1;
                        break;
                    case 1:
                        if (!vm.IsMapEditorMode || !Director.instance.SimRunning) return;
                        _hud.Update();
                        VerifyEditorCatalog("fresh editor");
                        Snapshot empty = ReadSnapshot();
                        Require(empty.Total == 0, "New editor map unexpectedly contains test carrier entities.");
                        _log.LogInfo("RANGER_EDITOR_TEST: placement context mapSize=" + GameTileManagerAPI.Instance.GetCurrentMapSize() +
                            ", paused=" + Director.instance.Paused + ", ticks=" + Director.instance.getSimTickCount() +
                            ", editor=" + vm.IsMapEditorMode + ", editorMode=" + vm.MEMode);
                        Require(_hud.BeginRangerUnitPlacement(), "Ranger tile command failed to arm.");
                        PreviewAndPlace(270, 385, 420, 3);
                        // Ordinary selection must clear the custom scope, even for the same mapper.
                        EditorDirector.instance.placeBuildingInteraction(global::Enums.eMappers.MAPPER_PEOPLE_ARCHERS);
                        PreviewAndPlace(270, 415, 420, 3);
                        if (_legacyBuildingFixture)
                        {
                            // Explicit compatibility coverage only: this hidden command
                            // is not part of the MVP editor popup or default fixture.
                            Require(_hud.BeginRangerBarracksPlacement(), "Legacy Ranger Barracks command failed to arm.");
                            PreviewAndPlace(87, 385, 385, 1);
                            _minimumSimulationTick = Director.instance.getSimTickCount() + 2;
                            _stage = 11;
                            _nextStep = now + 0.3f;
                        }
                        else
                        {
                            vm.HUDmain.NewBuildScreenMilitaryBuildings(null, null);
                            _hud.Update();
                            EditorDirector.instance.placeBuildingInteraction(global::Enums.eMappers.MAPPER_BARRACKS_STONE);
                            PreviewAndPlace(87, 415, 385, 1);
                            MainControls.instance.StopAllPlacement();
                            _stage = 2;
                            _nextStep = now + 2;
                        }
                        break;
                    case 11:
                        // Let the custom building complete native initialization before another
                        // toolbar command queues an ordinary building. This mirrors distinct clicks
                        // on separate game frames while retaining the final coexistence assertion.
                        if (Director.instance.getSimTickCount() < _minimumSimulationTick) return;
                        Snapshot settled = ReadSnapshot();
                        _log.LogInfo("RANGER_EDITOR_TEST: custom building settled at tick=" +
                            Director.instance.getSimTickCount() + " snapshot=" + settled);
                        Require(settled.RangerBarracks.Count == 1,
                            "Ranger Barracks disappeared before the ordinary build command: " + settled);
                        EditorDirector.instance.placeBuildingInteraction(global::Enums.eMappers.MAPPER_BARRACKS_STONE);
                        PreviewAndPlace(87, 415, 385, 1);
                        MainControls.instance.StopAllPlacement();
                        _stage = 2;
                        _nextStep = now + 2;
                        break;
                    case 2:
                        Snapshot placed = ReadSnapshot();
                        RequireExpected(placed, includeKnightControls: false);
                        if (!TryAuditSprites(now, "fresh editor", out _spriteAuditResult)) return;
                        if (_spriteAuditResult != null) _log.LogInfo("RANGER_EDITOR_TEST: " + _spriteAuditResult);
                        _log.LogInfo("RANGER_EDITOR_TEST: original Ranger/Archer and Barracks controls verified before fresh combat. " + placed);
                        _beforeReload = placed;
                        if (_createFreshCombatAudit != null)
                        {
                            // The first map has not raised OnLoadSave: this is the actual
                            // fresh-editor gate condition from the reported sound failure.
                            _freshCombat = _createFreshCombatAudit((success, details) =>
                            { _freshCombatSuccess = success; _freshCombatDetails = details; _freshCombatFinished = true; });
                            Require(_freshCombat != null, "Fresh editor combat factory returned null.");
                            _freshCombat.StartExistingFreshEditor();
                            _stage = 12;
                            _nextStep = now;
                        }
                        else
                        {
                            PlaceKnightControls(vm);
                            _stage = 13;
                            _nextStep = now + 2;
                        }
                        break;
                    case 12:
                        _freshCombat.Tick();
                        if (!_freshCombatFinished) return;
                        Require(_freshCombatSuccess, "Fresh editor combat failed: " + _freshCombatDetails);
                        Snapshot afterCombat = ReadSnapshot();
                        RequireExpected(afterCombat, includeKnightControls: false);
                        Require(_beforeReload.SameIdentities(afterCombat), "Fresh editor combat changed original unit/building identities: " + afterCombat);
                        _spriteAuditResult += "; fresh-editor combat: " + _freshCombatDetails;
                        PlaceKnightControls(vm);
                        _stage = 13;
                        _nextStep = now + 2;
                        break;
                    case 13:
                        Snapshot withKnights = ReadSnapshot();
                        RequireExpected(withKnights);
                        _log.LogInfo("RANGER_EDITOR_TEST: four exact typed unit identities settled before save. " + withKnights);
                        SaveAndStartReload(withKnights, now);
                        break;
                    case 3:
                        Director.instance.stopSimThread();
                        Require(EditorDirector.instance.loadMapIntoEditor(_savePath,
                            "Ranger isolated editor integration test"), "Native editor map reload failed.");
                        _stage = 4;
                        _nextStep = now + 2;
                        break;
                    case 4:
                        Snapshot reloaded = ReadSnapshot();
                        RequireExpected(reloaded);
                        Require(_beforeReload.SameIdentities(reloaded), "Global identities changed or were lost across map save/load.");
                        if (_auditSprites != null)
                        {
                            if (!TryAuditSprites(now, "reloaded editor", out string reloadedSpriteAudit)) return;
                            _spriteAuditResult += "; after reload: " + reloadedSpriteAudit;
                            _log.LogInfo("RANGER_EDITOR_TEST: reloaded sprite/palette isolation: " + reloadedSpriteAudit);
                        }
                        _log.LogInfo("RANGER_EDITOR_TEST: original identities survived map save/load. " + reloaded);
                        _afterReload = reloaded;
                        if (_readOrdinaryBarracksId != null)
                        {
                            _ordinaryRegistryBefore = _readOrdinaryBarracksId();
                            bool identifiesOrdinary = false;
                            foreach (uint global in reloaded.Barracks)
                                identifiesOrdinary |= reloaded.BuildingSlots[global] == _ordinaryRegistryBefore;
                            Require(identifiesOrdinary, "Native ordinary registry does not identify the surviving ordinary barracks: " + _ordinaryRegistryBefore);
                        }
                        _hud.Update();
                        VerifyEditorCatalog("reloaded editor");
                        if (!_legacyBuildingFixture)
                        {
                            VerifyOrdinaryRegistry();
                            _spriteAuditResult += "; " + _hud.TeamColourSelfTest();
                            Finish(true, "Editor Ranger+Hobilar two-card Units popup and typed Hobilar ghost route, no Ranger Barracks card or custom building; " +
                                (_createFreshCombatAudit != null ? "Ranger/Archer identities survived fresh-editor combat, then " : "no combat audit in this identity fixture; ") +
                                "exact Ranger/Archer and Hobilar/Knight global IDs survived map save/load; native sprite/palette audit preserved; ordinary Barracks remains untagged: " + reloaded +
                                "; ordinaryRegistryVerified=" + (_readOrdinaryBarracksId != null) + "; " + _spriteAuditResult + "; artifact=" + _savePath);
                            break;
                        }
                        Require(_hud.BeginRangerBarracksPlacement(), "Second custom barracks tile command failed to arm.");
                        PreviewAndPlace(87, 370, 400, 1);
                        MainControls.instance.StopAllPlacement();
                        _minimumSimulationTick = Director.instance.getSimTickCount() + 2;
                        _stage = 5;
                        _nextStep = now + 1;
                        break;
                    case 5:
                        if (Director.instance.getSimTickCount() < _minimumSimulationTick) return;
                        Snapshot reversed = ReadSnapshot();
                        Require(_afterReload.Rangers.SetEquals(reversed.Rangers) && _afterReload.Archers.SetEquals(reversed.Archers) &&
                            _afterReload.Hobilars.SetEquals(reversed.Hobilars) && _afterReload.Knights.SetEquals(reversed.Knights) &&
                            _afterReload.Barracks.SetEquals(reversed.Barracks) && _afterReload.RangerBarracks.IsSubsetOf(reversed.RangerBarracks) &&
                            reversed.RangerBarracks.Count == 2,
                            "Adding a custom barracks after an ordinary one replaced an existing entity: " + reversed);
                        foreach (uint global in reversed.RangerBarracks)
                            if (!_afterReload.RangerBarracks.Contains(global)) _addedBarracksGlobal = global;
                        Require(_addedBarracksGlobal != 0, "Reverse-order placement did not produce a distinct custom global ID.");
                        VerifyOrdinaryRegistry();
                        _log.LogInfo("RANGER_EDITOR_TEST: reverse placement order preserved originals; new custom global=" + _addedBarracksGlobal + "; " + reversed);
                        BulldozeExactBuilding(reversed.BuildingSlots[_addedBarracksGlobal], _addedBarracksGlobal);
                        _stage = 6;
                        _nextStep = now + 2;
                        break;
                    case 6:
                        Snapshot deleted = ReadSnapshot();
                        RequireExpected(deleted);
                        Require(_afterReload.SameIdentities(deleted), "Deleting the additional custom barracks changed original identities: " + deleted);
                        Require(!deleted.RangerBarracks.Contains(_addedBarracksGlobal), "Additional custom barracks survived bulldozing.");
                        VerifyOrdinaryRegistry();
                        Finish(true, "editor-placement-and-map-save-load-and-both-placement-orders-and-custom-bulldoze: " + deleted +
                            "; ordinaryRegistryVerified=" + (_readOrdinaryBarracksId != null) + "; " + _spriteAuditResult + "; artifact=" + _savePath);
                        break;
                }
            }
            catch (Exception error) { Finish(false, error.ToString()); }
        }

        private void PlaceKnightControls(MainViewModel vm)
        {
            // The Ranger combat audit uses the original two-unit editor map. Add Knight
            // controls afterward, or directly in the dedicated no-combat identity fixture.
            vm.HUDmain.METoggleToBuildings(null, null);
            vm.HUDmain.NewBuildScreenMETroops(null, null);
            _hud.Update();
            Require(_hud.BeginHobilarUnitPlacement(), "Hobilar identity fixture tile command failed to arm.");
            PreviewAndPlace(HobilarUiPolicy.KnightMapper, 385, 445, 3);
            // The same native mapper without the exact Hobilar key remains an ordinary Knight.
            EditorDirector.instance.placeBuildingInteraction(global::Enums.eMappers.MAPPER_PEOPLE_KNIGHTS);
            PreviewAndPlace(HobilarUiPolicy.KnightMapper, 420, 445, 3);
            MainControls.instance.StopAllPlacement();
            Snapshot placed = ReadSnapshot();
            RequireExpected(placed);
            _log.LogInfo("RANGER_EDITOR_TEST: post-combat Hobilar and ordinary Knight placed with distinct typed global IDs. " + placed);
        }

        private bool TryAuditSprites(float now, string context, out string result)
        {
            result = null;
            if (_auditSprites == null) return true;
            try
            {
                result = _auditSprites();
                if (_spriteReadinessAttempts > 0)
                    _log.LogInfo("RANGER_EDITOR_TEST: " + context + " sprite renderers bound after " +
                        (now - _spriteReadinessStarted).ToString("F1") + "s and " + _spriteReadinessAttempts + " readiness retries.");
                _spriteReadinessStarted = -1f;
                _spriteReadinessAttempts = 0;
                _nextSpriteReadinessLog = 0f;
                return true;
            }
            catch (InvalidOperationException error) when (error.Message == RendererNotBoundMessage)
            {
                if (_spriteReadinessStarted < 0f) _spriteReadinessStarted = now;
                _spriteReadinessAttempts++;
                float waited = now - _spriteReadinessStarted;
                if (waited >= RendererReadinessLimitSeconds)
                    throw new TimeoutException(context + " sprite audit renderers did not bind within " +
                        RendererReadinessLimitSeconds + "s after " + _spriteReadinessAttempts + " attempts.", error);
                if (now >= _nextSpriteReadinessLog)
                {
                    _log.LogInfo("RANGER_EDITOR_TEST: waiting for " + context + " Ranger and ordinary Archer renderers; elapsed=" +
                        waited.ToString("F1") + "s, attempts=" + _spriteReadinessAttempts + ".");
                    _nextSpriteReadinessLog = now + 5f;
                }
                _nextStep = now + 0.5f;
                return false;
            }
        }

        private void SaveAndStartReload(Snapshot placed, float now)
        {
            if (_savePath == null) { Finish(true, "editor-placement-only: " + placed + "; " + _spriteAuditResult); return; }
            _beforeReload = placed;
            EngineInterface.SetUTF8MapName("Ranger isolated editor integration test");
            Require(EngineInterface.SaveSaveGame(_savePath, 400, 400, 400, 400,
                false, false, true), "Native editor map save failed.");
            Require(File.Exists(_savePath), "Native save reported success but test file is missing.");
            _log.LogInfo("RANGER_EDITOR_TEST: saved " + _savePath);
            _stage = 3;
            _nextStep = now + 1;
        }

        private Snapshot ReadSnapshot()
        {
            var result = new Snapshot();
            lock (_engineLock)
            {
                var units = GameUnitManagerAPI.Instance.GetUnitsAsSpan();
                for (int i = 0; i < units.Length; i++)
                {
                    var unit = units[i];
                    if ((unit.r_UnitChimp == eChimps.CHIMP_TYPE_ARCHER ||
                        unit.r_UnitChimp == eChimps.CHIMP_TYPE_KNIGHT) && unit.r_GlobalId > 0)
                        _watchedUnitSlots.Add(i + 1);
                    if (_watchedUnitSlots.Contains(i + 1)) result.Entities.Add(
                        "unit[id=" + (i + 1) + ",global=" + unit.r_GlobalId + ",type=" + unit.r_UnitChimp +
                        ",alive=" + unit.r_AliveState + ",tile=" + unit.r_CurrentTilePositionX + "," +
                        unit.r_CurrentTilePositionY + ",ranger=" + _isRanger(i + 1) +
                        ",hobilar=" + _isHobilar(i + 1) + "]");
                    if ((unit.r_AliveState != AliveState.IsAlive && unit.r_AliveState != AliveState.NeedsInit) ||
                        (unit.r_UnitChimp != eChimps.CHIMP_TYPE_ARCHER &&
                        unit.r_UnitChimp != eChimps.CHIMP_TYPE_KNIGHT)) continue;
                    if (unit.r_UnitChimp == eChimps.CHIMP_TYPE_ARCHER)
                    {
                        Require(!_isHobilar(i + 1), "Archer carrier was cross-tagged as Hobilar: global=" + unit.r_GlobalId);
                        (_isRanger(i + 1) ? result.Rangers : result.Archers).Add(unit.r_GlobalId);
                    }
                    else
                    {
                        Require(!_isRanger(i + 1), "Knight carrier was cross-tagged as Ranger: global=" + unit.r_GlobalId);
                        (_isHobilar(i + 1) ? result.Hobilars : result.Knights).Add(unit.r_GlobalId);
                    }
                }
                var buildings = GameBuildingManagerAPI.Instance.GetBuildingsAsSpan();
                for (int i = 0; i < buildings.Length; i++)
                {
                    var building = buildings[i];
                    if (building.r_BuildingType == eStructs.STRUCT_BARRACKS_STONE && building.r_GlobalId > 0)
                        _watchedBuildingSlots.Add(i + 1);
                    if (_watchedBuildingSlots.Contains(i + 1)) result.Entities.Add(
                        "building[id=" + (i + 1) + ",global=" + building.r_GlobalId + ",type=" + building.r_BuildingType +
                        ",alive=" + building.r_AliveState + ",tile=" + building.r_TilePositionXBegin + "," +
                        building.r_TilePositionYBegin + ",ranger=" + _isRangerBarracks(i + 1) + "]");
                    if ((building.r_AliveState != AliveState.IsAlive && building.r_AliveState != AliveState.NeedsInit) ||
                        building.r_BuildingType != eStructs.STRUCT_BARRACKS_STONE) continue;
                    (_isRangerBarracks(i + 1) ? result.RangerBarracks : result.Barracks).Add(building.r_GlobalId);
                    result.BuildingSlots[building.r_GlobalId] = i + 1;
                }
            }
            return result;
        }

        private void VerifyOrdinaryRegistry()
        {
            if (_readOrdinaryBarracksId != null)
                Require(_readOrdinaryBarracksId() == _ordinaryRegistryBefore,
                    "Custom placement/deletion changed the ordinary native barracks registry.");
        }

        private void VerifyEditorCatalog(string context)
        {
            MainViewModel vm = MainViewModel.Instance;
            Require(vm.IsMapEditorMode, "Editor catalog acceptance left native editor mode.");
            Require(_hud.CustomCatalogAttached, "Custom Content catalog was not attached: " + context);
            Require(_hud.RangerIconLoaded, "Donor-frame Ranger button icon did not load: " + context);
            // Invoke the stock toolbar handlers, rather than manufacturing mode/view
            // properties. Leave Units selected for the following real placement command.
            vm.HUDmain.METoggleToBuildings(null, null);
            vm.HUDmain.NewBuildScreenMETroops(null, null);
            _hud.Update();
            BarracksUiState state = _hud.CaptureRecruitmentUiState();
            Require(state.Attached && state.EditorCatalogEntries == 2 && state.EditorOnlyUnit &&
                state.EditorUnitsTabActive && state.EditorCatalogVisible && state.EditorRangerAvailable &&
                state.HobilarRouteReady && state.EditorHobilarAvailable && HobilarEditorCardVisible() &&
                !state.RangerBarracksBuildCardVisible,
                "Editor popup must expose enabled Ranger and visible/enabled Hobilar unit cards, with no custom building card: " + context +
                ", attached=" + state.Attached + ", entries=" + state.EditorCatalogEntries +
                ", onlyUnit=" + state.EditorOnlyUnit + ", RangerAvailable=" + state.EditorRangerAvailable +
                ", HobilarRouteReady=" + state.HobilarRouteReady +
                ", HobilarAvailable=" + state.EditorHobilarAvailable +
                ", HobilarVisible=" + HobilarEditorCardVisible() +
                ", RangerBarracksCard=" + state.RangerBarracksBuildCardVisible);
            // The Buildings mode toggle alone retains SubMode; use the real military
            // building tab (native SubMode14/buildScreen9) to leave the Units roster.
            vm.HUDmain.NewBuildScreenMilitaryBuildings(null, null);
            _hud.Update();
            state = _hud.CaptureRecruitmentUiState();
            Require(!state.EditorUnitsTabActive && !state.EditorCatalogVisible &&
                !state.EditorRangerAvailable && !state.EditorHobilarAvailable &&
                !_hud.BeginRangerUnitPlacement() && !_hud.BeginHobilarUnitPlacement(),
                "Ranger/Hobilar editor popup or placement command remained active on the buildings tab: " + context);
            vm.HUDmain.METoggleToTerrain(null, null);
            _hud.Update();
            state = _hud.CaptureRecruitmentUiState();
            Require(!state.EditorUnitsTabActive && !state.EditorCatalogVisible &&
                !state.EditorRangerAvailable && !state.EditorHobilarAvailable &&
                !_hud.BeginRangerUnitPlacement() && !_hud.BeginHobilarUnitPlacement(),
                "Ranger/Hobilar editor popup or placement command remained active on the terrain tab: " + context);
            vm.HUDmain.METoggleToBuildings(null, null);
            vm.HUDmain.NewBuildScreenMETroops(null, null);
            _hud.Update();
            state = _hud.CaptureRecruitmentUiState();
            Require(state.EditorUnitsTabActive && state.EditorCatalogVisible &&
                state.EditorRangerAvailable && state.EditorHobilarAvailable && HobilarEditorCardVisible(),
                "Returning to the stock Units tab did not restore Ranger and Hobilar placement: " + context);
            Require(_hud.BeginHobilarUnitPlacement(), "Hobilar editor tile command failed to arm: " + context);
            state = _hud.CaptureRecruitmentUiState();
            Require(state.HobilarGhostArmed && _hud.ArmedEditorVariantKey == EuropeanBarracksCatalog.HobilarKey &&
                MainControls.instance.CurrentAction == 7 &&
                MainControls.instance.CurrentSubAction == HobilarUiPolicy.KnightMapper,
                "Hobilar editor ghost did not arm the exact keyed native Knight mapper: " + context +
                ", ghostArmed=" + state.HobilarGhostArmed + ", variant=" + _hud.ArmedEditorVariantKey +
                ", action=" + MainControls.instance.CurrentAction +
                ", subaction=" + MainControls.instance.CurrentSubAction);
            string hobilarGhost = ProbeGhost(Knight, "hobilar:", "armed Hobilar Knight-file cursor", context);
            string hobilarArcher = ProbeGhost(Archer, null, "armed Hobilar Archer-file cursor", context);
            EditorDirector.instance.placeBuildingInteraction(global::Enums.eMappers.MAPPER_PEOPLE_KNIGHTS);
            Require(!_hud.HobilarGhostArmed && _hud.ArmedEditorVariantKey == null,
                "Ordinary Knight toolbar command did not clear the Hobilar ghost scope: " + context);
            string knightGhost = ProbeGhost(Knight, null, "ordinary Knight cursor", context);
            MainControls.instance.StopAllPlacement();
            string rangerGhost = "unprobed", rangerKnight = "unprobed", archerGhost = "unprobed";
            if (_probeEditorGhost != null)
            {
                Require(_hud.BeginRangerUnitPlacement() && _hud.RangerGhostArmed,
                    "Ranger editor tile command failed to arm the keyed Archer ghost: " + context);
                rangerGhost = ProbeGhost(Archer, "ranger:", "armed Ranger Archer-file cursor", context);
                rangerKnight = ProbeGhost(Knight, null, "armed Ranger Knight-file cursor", context);
                EditorDirector.instance.placeBuildingInteraction(global::Enums.eMappers.MAPPER_PEOPLE_ARCHERS);
                Require(!_hud.RangerGhostArmed && _hud.ArmedEditorVariantKey == null,
                    "Ordinary Archer toolbar command did not clear the Ranger ghost scope: " + context);
                archerGhost = ProbeGhost(Archer, null, "ordinary Archer cursor", context);
                MainControls.instance.StopAllPlacement();
            }
            _log.LogInfo("RANGER_EDITOR_TEST: EDITOR-01 cursor routes " + context + ": Hobilar=" + hobilarGhost +
                ", Hobilar-armed Archer file=" + hobilarArcher + ", ordinary Knight=" + knightGhost +
                ", Ranger=" + rangerGhost + ", Ranger-armed Knight file=" + rangerKnight + ", ordinary Archer=" + archerGhost + ".");
            _log.LogInfo("RANGER_EDITOR_TEST: Ranger+Hobilar two-card Units catalog and typed Hobilar ghost route verified " + context +
                "; entries=2, both available only on Units, hidden/disabled on Buildings and Terrain, RangerBarracksCard=false, legacyBuildingFixture=" + _legacyBuildingFixture + ".");
        }

        private const int Archer = (int)SHCDESE.Interop.GM.GM_BODY_ARCHER;
        private const int Knight = (int)SHCDESE.Interop.GM.GM_BODY_KNIGHT;

        /// <summary>
        /// EDITOR-01. Repeats GameMap case 5's SetBodySprite call on the real cursor renderer and
        /// requires the expected route prefix, or the native route when <paramref name="expected"/>
        /// is null. Batch mode renders no pixels, so the chosen atlas route is the observable.
        /// </summary>
        private string ProbeGhost(int file, string expected, string what, string context)
        {
            if (_probeEditorGhost == null) return "unprobed";
            string result;
            try { result = _probeEditorGhost(file, 1); }
            catch (InvalidOperationException ex) { result = "error:" + ex.Message; }
            bool ok = expected == null ? result.StartsWith("native|", StringComparison.Ordinal)
                : result.StartsWith(expected, StringComparison.Ordinal);
            Require(ok, "EDITOR-01 " + what + " chose the wrong sprite route: " + result + " (" + context + ")");
            return result;
        }

        private bool HobilarEditorCardVisible()
        {
            var field = typeof(RangerHudAdapter).GetField("_hobilarUnitButton",
                BindingFlags.Instance | BindingFlags.NonPublic)
                ?? throw new MissingFieldException("RangerHudAdapter._hobilarUnitButton");
            return field.GetValue(_hud) is Noesis.Button button &&
                button.Visibility == Noesis.Visibility.Visible;
        }

        private void BulldozeExactBuilding(int id, uint global)
        {
            lock (_engineLock)
            {
                Require(GameBuildingManagerAPI.Instance.TryGetBuildingById(id, out GameBuilding* building) && building != null &&
                    building->r_GlobalId == global && building->r_AliveState == AliveState.IsAlive && _isRangerBarracks(id),
                    "Additional custom barracks changed before its deletion test.");
                int hitX = -1, hitY = -1;
                var tiles = GameTileManagerAPI.Instance;
                // SE 2.8.0 dropped r_TilePositionXEnd/YEnd from GameBuilding. The search only needs
                // SOME tile the native map attributes to this building, and every tile is still
                // checked against the map itself, so a bounded window from the origin is exact.
                const int FootprintWindow = 16;
                for (int y = building->r_TilePositionYBegin; y < building->r_TilePositionYBegin + FootprintWindow && hitX < 0; y++)
                    for (int x = building->r_TilePositionXBegin; x < building->r_TilePositionXBegin + FootprintWindow; x++)
                        if (tiles.IsTileInsideMapBounds(x, y) && tiles.GetTileBuildingId(tiles.GetTileId(x, y)) == id)
                        { hitX = x; hitY = y; break; }
                Require(hitX >= 0, "No native tile refers to the exact additional barracks to bulldoze.");
                EditorDirector.instance.placeBuildingInteraction(global::Enums.eMappers.MAPPER_DELETE);
                // Exact CurrentAction6/mouse-down call used by EditorDirector, including its
                // inGameNotEditor=true argument even while the map editor is active.
                EngineInterface.DeleteBuilding(hitX, hitY, 1, true, 1);
                MainControls.instance.StopAllPlacement();
                _log.LogInfo("RANGER_EDITOR_TEST: stock bulldozer requested exact building=" + id + "/" + global + " at=" + hitX + "," + hitY);
            }
        }

        private void PreviewAndPlace(int mapper, int x, int y, int commitMouseState)
        {
            // Native tile coordinates stay in an 800x800 grid even for a 160-sized map.
            // Its playable diamond is centered at (400,400), not (mapSize/2,mapSize/2).
            Require(GameTileManagerAPI.Instance.IsTileInsideMapBounds(x, y),
                "Test placement is outside the native map diamond: " + x + "," + y);
            // EditorDirector first submits the hovered footprint with constructingOnly=true,
            // mouseState=0. Native placement may cache validity/footprint state in this call.
            // Hold the same native mutex across preview and commit so the live simulation's
            // ordinary no-mouse update cannot replace that preview between our two calls.
            lock (_engineLock)
            {
                EngineInterface.PlaceMapperItem(mapper, x, y, 0, 1, false, true, 0);
                EngineInterface.PlaceMapperItem(mapper, x, y, 0, 1, false, false, commitMouseState);
            }
            _log.LogInfo("RANGER_EDITOR_TEST: preview+commit mapper=" + mapper + " tile=" + x + "," + y +
                " mouse=" + commitMouseState + " action=" + MainControls.instance.CurrentAction +
                " subaction=" + MainControls.instance.CurrentSubAction + " snapshot=" + ReadSnapshot());
        }

        private static void Require(bool condition, string message)
        {
            if (!condition) throw new InvalidOperationException(message);
        }

        private void RequireExpected(Snapshot snapshot, bool includeKnightControls = true)
        {
            var unitGlobals = new HashSet<uint>(snapshot.Rangers);
            unitGlobals.UnionWith(snapshot.Archers);
            unitGlobals.UnionWith(snapshot.Hobilars);
            unitGlobals.UnionWith(snapshot.Knights);
            int expectedKnights = includeKnightControls ? 1 : 0;
            Require(snapshot.Rangers.Count == 1 && snapshot.Archers.Count == 1 &&
                snapshot.Hobilars.Count == expectedKnights && snapshot.Knights.Count == expectedKnights &&
                unitGlobals.Count == 2 + 2 * expectedKnights && !unitGlobals.Contains(0) &&
                snapshot.RangerBarracks.Count == (_legacyBuildingFixture ? 1 : 0) && snapshot.Barracks.Count == 1,
                (includeKnightControls ? "Expected distinct Ranger/Archer and Hobilar/Knight global IDs" :
                    "Expected only distinct Ranger/Archer global IDs before fresh combat") +
                (_legacyBuildingFixture ? ", one custom and one ordinary Barracks in the explicit legacy fixture" :
                    ", one ordinary Barracks and no custom Barracks in the MVP editor fixture") +
                "; got " + snapshot);
        }

        private void Finish(bool success, string details)
        {
            if (_done) return;
            _done = true;
            _freshCombat?.Dispose();
            _log.LogInfo("RANGER_EDITOR_TEST_" + (success ? "PASS: " : "FAIL: ") + details);
            _complete(success, details);
        }

        private sealed class Snapshot
        {
            public readonly HashSet<uint> Rangers = new HashSet<uint>();
            public readonly HashSet<uint> Archers = new HashSet<uint>();
            public readonly HashSet<uint> Hobilars = new HashSet<uint>();
            public readonly HashSet<uint> Knights = new HashSet<uint>();
            public readonly HashSet<uint> RangerBarracks = new HashSet<uint>();
            public readonly HashSet<uint> Barracks = new HashSet<uint>();
            public readonly List<string> Entities = new List<string>();
            public readonly Dictionary<uint, int> BuildingSlots = new Dictionary<uint, int>();
            public int Total => Rangers.Count + Archers.Count + Hobilars.Count + Knights.Count + RangerBarracks.Count + Barracks.Count;
            public bool SameIdentities(Snapshot other) => Rangers.SetEquals(other.Rangers) &&
                Archers.SetEquals(other.Archers) && Hobilars.SetEquals(other.Hobilars) && Knights.SetEquals(other.Knights) &&
                RangerBarracks.SetEquals(other.RangerBarracks) && Barracks.SetEquals(other.Barracks);
            public override string ToString() => "Rangers=" + Rangers.Count + ", Archers=" + Archers.Count +
                ", Hobilars=" + Hobilars.Count + ", Knights=" + Knights.Count +
                ", RangerBarracks=" + RangerBarracks.Count + ", Barracks=" + Barracks.Count +
                "; " + string.Join("; ", Entities);
        }
    }

    /// <summary>Waits for the normal Intro resource path; never installs synthetic sprites or colors.</summary>
    internal sealed class HeadlessStockSpriteReadiness
    {
        private readonly ManualLogSource log;
        private readonly string context;
        private const float LoadLimitSeconds = 600;
        private float started = -1, nextLog;
        private bool ready, loggedLoadTime;
        internal HeadlessStockSpriteReadiness(ManualLogSource log, string context)
        { this.log = log; this.context = context; }

        internal bool Ready()
        {
            if (ready) return true;
            float now = UnityEngine.Time.realtimeSinceStartup;
            if (started < 0) started = now;
            var loader = spriteLoader.instance;
            if (loader == null || !loader.spritesLoaded)
            {
                // The limit exists to catch a hang, not to measure speed. It was 45s; under SE 2.8.0
                // the batch-mode stock load measured 45.7s, so healthy runs failed. 600s still catches
                // a real stall, and the actual load time is logged when it completes.
                if (now - started > LoadLimitSeconds)
                    throw new TimeoutException("Stock sprite loader did not finish normal Intro startup within " + LoadLimitSeconds + " seconds; context=" + context +
                        ", introVisible=" + (MainViewModel.Instance != null && MainViewModel.Instance.Show_IntroSequence) +
                        ", loadingProgress=" + IntroSequence.loadingProgress + ", loaderExists=" + (loader != null));
                if (now >= nextLog)
                {
                    log.LogInfo("RANGER_STOCK_SPRITES_WAIT: context=" + context + ", preserve Intro until spritesLoaded; introVisible=" +
                        (MainViewModel.Instance != null && MainViewModel.Instance.Show_IntroSequence) + ", progress=" + IntroSequence.loadingProgress);
                    nextLog = now + 5;
                }
                return false;
            }
            if (!loggedLoadTime)
            {
                loggedLoadTime = true;
                log.LogInfo("RANGER_STOCK_SPRITES_READY: context=" + context + ", stock load took " +
                    (now - started).ToString("F1") + "s after the wait began.");
            }
            var first = loader.GetGMSprite(global::Enums.GM.GM_BODY_ARCHER, 0);
            var death = loader.GetGMSprite(global::Enums.GM.GM_BODY_ARCHER, 1368);
            var material1 = loader.GetGMMaterial(global::Enums.GM.GM_BODY_ARCHER, 1, 0, out UnityEngine.Color colour1, 0);
            var material2 = loader.GetGMMaterial(global::Enums.GM.GM_BODY_ARCHER, 2, 0, out UnityEngine.Color colour2, 0);
            if (first == null || first.texture == null || death == null || death.texture == null ||
                material1 == null || material2 == null || material1.shader == null || material1.shader.name != "Unlit/TeamColour" ||
                material1.GetTexture("_TeamMask") == null || colour1.Equals(colour2))
                throw new InvalidOperationException("Stock loader reported ready without real Archer sprites, death frame, team mask and distinct installed colors; context=" + context);
            ready = true;
            log.LogInfo("RANGER_STOCK_SPRITES_READY: context=" + context + ", first=" + first.name + ", death=" + death.name +
                ", shader=" + material1.shader.name + ", nativeColours=" + colour1 + "/" + colour2 + ", elapsed=" + (now - started).ToString("F2") + "s.");
            return true;
        }
    }

}
