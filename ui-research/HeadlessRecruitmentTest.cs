using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using System.Text;
using BepInEx.Logging;
using CrusaderDE;
using SHCDESE.API;
using SHCDESE.Interop;
using AliveState = SHCDESE.Interop.Enums.AliveState;
using TaxesMode = SHCDESE.Interop.Enums.TaxesMode;

namespace RangerPrototype
{
    /// <summary>Independent batch fixtures: authored-map custom recruitment, or a stock
    /// freebuild native control with all construction performed in gameplay. No input automation.</summary>
    public sealed unsafe class HeadlessRecruitmentTest
    {
        private readonly ManualLogSource log;
        private readonly HeadlessStockSpriteReadiness stockSprites;
        private const float TestBudgetSeconds = 180;
        private readonly RangerHudAdapter hud;
        private readonly Func<int, bool> isRanger, isRangerBarracks;
        private readonly Func<int, bool> requestRanger;
        private readonly Action<bool, string> complete;
        private readonly object engineLock;
        private readonly string fixturePath;
        private readonly NativeRangerRecruitment recruitment;
        private readonly bool nativeControl;
        private readonly bool ordinaryBarracksMvp;
        private readonly bool captureBarracksScreenshot;
        private readonly bool stockNativeControl;
        private readonly Func<int> readOrdinaryBarracksId;
        private readonly Func<int, int> readRangerOrigin;
        private readonly RangerUnitBalanceRuntime balanceRuntime;
        private readonly Action auditVoices;
        private readonly string gameplaySavePath;
        private readonly Dictionary<uint, RallyRoute> rallyRoutes = new Dictionary<uint, RallyRoute>();
        private readonly Dictionary<uint, int> prePurchaseDissolveTicks = new Dictionary<uint, int>();
        private float deadline; // armed at stage 0 once stock sprites are ready
        private readonly Dictionary<eGoods, int> goodsCost = new Dictionary<eGoods, int>();
        private readonly Dictionary<eGoods, int> rangerGoodsCost = new Dictionary<eGoods, int>();
        private UnitGoodCosts ordinaryArcherGoods;
        private uint ordinaryArcherHealth;
        private readonly Dictionary<uint, uint> ordinaryRecruitHealth = new Dictionary<uint, uint>();
        private ushort ordinaryArcherSpeed;
        private readonly Dictionary<uint, RangerBalanceMetrics> balanceBeforeReload = new Dictionary<uint, RangerBalanceMetrics>();
        private readonly Dictionary<uint, uint> healthAfterNativeMelee = new Dictionary<uint, uint>();
        private int ordinaryArcherMelee, meleeDamageTick;
        private HeadlessSwordsmanDamageAudit swordsmanDamageAudit;
        private int ordinaryArcherGold, ordinaryArcherVisualGold, missingSwordTick, missingSwordReadyPeasants;
        private int stage, rangerBarracksId, ordinaryBarracksId, goldCost;
        private float nextStep, nextDiagnostic;
        private float barracksSelectionDeadline, barracksScreenshotDeadline, rallyCheckDeadline;
        // GUI-07: native row flags and variant flags as found, restored after the rally stages.
        private int archerFlagBefore, knightFlagBefore;
        private short rangerFlagX, rangerFlagY, hobilarFlagX, hobilarFlagY;
        private bool rallyStateCaptured, hobilarRallyChecked;
        private int barracksUiFrame, barracksUiTick;
        private bool barracksScreenshotRequested;
        private bool temporarySpearmanCostChanged;
        private int originalSpearmanGold, changedSpearmanGold;
        private readonly List<string> originalRosterOrder = new List<string>();
        private State beforeCustom, beforeOrdinary;
        private State beforeMissingSword;
        private BuildingSnapshot beforePaidPlacement;
        private readonly Dictionary<eGoods, int> buildingGoodsCost = new Dictionary<eGoods, int>();
        private readonly Dictionary<eGoods, int> beforeBuildingGoods = new Dictionary<eGoods, int>();
        private int buildingGoldCost, beforeBuildingGold, ordinaryRegistryBefore, paidPlacementTick;
        private uint paidBarracksGlobal;
        private State beforeGameplayReload;
        private BuildingSnapshot buildingsBeforeGameplayReload;
        private bool done;
        public int VerifiedRangerUnitId { get; private set; }
        public int VerifiedOrdinaryArcherUnitId { get; private set; }

        public HeadlessRecruitmentTest(ManualLogSource log, RangerHudAdapter hud,
            Func<int, bool> isRanger, Func<int, bool> isRangerBarracks,
            Func<int, bool> requestRangerRecruitment, Action<bool, string> complete,
            string testOutputDirectory, NativeRangerRecruitment recruitment = null, bool nativeControl = false, bool stockNativeControl = false,
            Func<int> readOrdinaryBarracksId = null, Func<int, int> readRangerOrigin = null,
            RangerUnitBalanceRuntime balanceRuntime = null, Action auditVoices = null, bool ordinaryBarracksMvp = true,
            bool captureBarracksScreenshot = true)
        {
            if (!UnityEngine.Application.isBatchMode) throw new InvalidOperationException("Recruitment test requires batch mode.");
            this.log = log; this.hud = hud; this.nativeControl = nativeControl;
            this.ordinaryBarracksMvp = !nativeControl && ordinaryBarracksMvp;
            this.captureBarracksScreenshot = captureBarracksScreenshot;
            stockSprites = new HeadlessStockSpriteReadiness(log, "recruitment");
            this.stockNativeControl = nativeControl && stockNativeControl;
            this.readOrdinaryBarracksId = readOrdinaryBarracksId;
            this.readRangerOrigin = readRangerOrigin;
            this.balanceRuntime = balanceRuntime;
            this.auditVoices = auditVoices;
            this.isRanger = isRanger ?? (nativeControl ? (Func<int, bool>)(_ => false) : throw new ArgumentNullException(nameof(isRanger)));
            this.isRangerBarracks = isRangerBarracks ?? (nativeControl ? (Func<int, bool>)(_ => false) : throw new ArgumentNullException(nameof(isRangerBarracks)));
            requestRanger = requestRangerRecruitment;
            if (!nativeControl && hud == null) throw new ArgumentNullException(nameof(hud));
            this.complete = complete;
            engineLock = typeof(EngineInterface).GetField("threadLock", BindingFlags.NonPublic | BindingFlags.Static)?.GetValue(null)
                ?? throw new MissingFieldException("EngineInterface.threadLock");
            Directory.CreateDirectory(testOutputDirectory);
            fixturePath = this.stockNativeControl
                ? Path.Combine(UnityEngine.Application.streamingAssetsPath, "Maps", "Small Barren Desert.map")
                : Path.Combine(Path.GetFullPath(testOutputDirectory), "ranger-recruitment-" + Guid.NewGuid().ToString("N") + ".map");
            gameplaySavePath = Path.Combine(Path.GetFullPath(testOutputDirectory), "ranger-gameplay-" + Guid.NewGuid().ToString("N") + ".sav");
            // The 180s budget covers the TEST, not the game's own startup: it is armed once stock
            // sprites are ready (stage 0). Under SE 2.8.0 that load alone takes ~46s, and counting it
            // here failed healthy runs - including native control, with none of the mod's hooks. The
            // load has its own 600s hang limit in HeadlessStockSpriteReadiness.
            deadline = float.MaxValue;
            this.recruitment = nativeControl ? null : recruitment;
            if (this.recruitment != null) this.recruitment.RallyDestinationSelected += OnRallySelected;
            log.LogInfo("RANGER_RECRUIT_TEST fixture mode=" + (nativeControl ? "native-control (no custom HUD or custom entities)" : "additive-ranger"));
        }

        public void Tick()
        {
            if (done) return;
            try
            {
                float now = UnityEngine.Time.realtimeSinceStartup;
                if (now > deadline) throw new TimeoutException("Recruitment stage=" + stage + "; " + Describe());
                if (now < nextStep) return;
                MainViewModel vm = MainViewModel.Instance;
                switch (stage)
                {
                    case 0:
                        if (vm == null || !MainViewModel.viewModelLoaded || vm.HUDmain == null || vm.IngameUI == null ||
                            vm.HUDBuildingPanel == null || Director.instance == null || EditorDirector.instance == null || GameMap.instance == null) return;
                        // Retain normal Intro until native body sprites and materials finish.
                        if (!stockSprites.Ready()) return;
                        if (deadline == float.MaxValue) deadline = now + TestBudgetSeconds;
                        Require(!Director.instance.SimRunning, "Refusing to replace an existing map.");
                        if (stockNativeControl)
                        {
                            StartStockNativeControl(vm);
                            Advance(100, 2); break;
                        }
                        vm.InitNewScene(global::Enums.SceneIDS.MapEditor);
                        EditorDirector.instance.createNewMap(160, global::Enums.GameModes.BUILD, false, false);
                        Advance(1, 1); break;
                    case 1:
                        // Controlled fixture variation: KEEP2 has the same seven-tile footprint
                        // as KEEP1, but different native geometry/spawn exit. Keep coordinates and
                        // all other buildings unchanged to isolate the prior stuck exit peasant.
                        PlaceOrdinary(global::Enums.eMappers.MAPPER_KEEP2, 400, 420);
                        log.LogInfo("RANGER_RECRUIT_TEST fixture uses stock KEEP2 at400,420 (seven-tile footprint).");
                        Advance(2, 1); break;
                    case 2:
                        Require(GamePlayerManagerAPI.Instance.GetPlayerKeepId(1) > 0, "Fixture keep placement did not create a native keep.");
                        PlaceOrdinary(global::Enums.eMappers.MAPPER_ARMOURY, 385, 408);
                        Advance(3, 1); break;
                    case 3:
                        Require(TryResources(out var resource) && resource->r_FirstArmouryId > 0, "Fixture armoury placement failed.");
                        if (nativeControl || ordinaryBarracksMvp)
                        {
                            PlaceOrdinary(global::Enums.eMappers.MAPPER_BARRACKS_STONE, 415, 385);
                            Advance(5, 1); break;
                        }
                        hud.Update();
                        Require(hud.BeginRangerBarracksPlacement(), "Custom barracks tile could not arm.");
                        CommitBuilding(385, 385);
                        Advance(4, 1); break;
                    case 4:
                        FindBarracks();
                        Require(rangerBarracksId > 0, "Custom fixture barracks did not survive initialization.");
                        PlaceOrdinary(global::Enums.eMappers.MAPPER_BARRACKS_STONE, 415, 385);
                        Advance(5, 1); break;
                    case 5:
                        FindBarracks();
                        Require(ordinaryBarracksId > 0 && (nativeControl ? rangerBarracksId == 0 : rangerBarracksId > 0),
                            nativeControl ? "Native control fixture has no ordinary barracks or contains a custom barracks." : "Fixture barracks do not coexist.");
                        MainControls.instance.StopAllPlacement();
                        EngineInterface.SetUTF8MapName("Ranger recruitment test fixture");
                        Require(EngineInterface.SaveSaveGame(fixturePath, 400, 400, 400, 400, false, false, true), "Fixture map save failed.");
                        Advance(6, 1); break;
                    case 6:
                        Director.instance.stopSimThread();
                        // Stock FreeBuild launch sequence. MEMode is terrain/building editor mode
                        // and must not be used as a substitute for entering gameplay.
                        vm.PreStartMapMission();
                        EngineInterface.sendPath(UnityEngine.Application.streamingAssetsPath, ConfigSettings.GetMpAutoSavePath(), ConfigSettings.GetSavesPath());
                        var init = EngineInterface.loadJustBuildMap(fixturePath, false, 0, 0, 0, 0, 0, 0, 0, 4, 0,
                            true, false, false, false, Array.Empty<byte>());
                        Require(init.errorCode == 1, "Stock freebuild fixture load returned " + init.errorCode);
                        EditorDirector.instance.postLoading(init);
                        vm.Show_BlackOut = false;
                        Advance(7, 2); break;
                    case 7:
                        Require(!vm.IsMapEditorMode && Director.instance.SimRunning, "Fixture did not enter real gameplay.");
                        log.LogInfo("RANGER_RECRUIT_TEST native mode readback: " + DescribeMode());
                        Require(!GamePlayerManagerAPI.Instance.IsInMapEditor(), "Native map-editor flag remained set after freebuild load.");
                        Require(GamePlayerManagerAPI.Instance.GetLocalPlayerId() == 1, "Unexpected fixture local player.");
                        FindBarracks();
                        Require(ordinaryBarracksId > 0 && (nativeControl ? rangerBarracksId == 0 : rangerBarracksId > 0),
                            "Required fixture barracks identities were lost when loading map into gameplay.");
                        PrepareResources();
                        if (ordinaryBarracksMvp)
                        {
                            beforePaidPlacement = ReadBuildings();
                            Require(beforePaidPlacement.Custom.Count == 0 && beforePaidPlacement.Ordinary.Count == 1,
                                "Ordinary Barracks MVP fixture unexpectedly contains a custom building.");
                            ordinaryRegistryBefore = readOrdinaryBarracksId();
                            Require(ordinaryRegistryBefore == ordinaryBarracksId, "Native Barracks registry mismatch.");
                            Require(GameBuildingManagerAPI.Instance.TryGetBuildingById(ordinaryBarracksId, out GameBuilding* ordinaryBuilding),
                                "Ordinary recruitment building missing.");
                            paidBarracksGlobal = ordinaryBuilding->r_GlobalId;
                            SelectOrdinaryBarracksNatively();
                            barracksSelectionDeadline = now + 15;
                            Advance(40, .25f);
                        }
                        else Advance(nativeControl ? 8 : 20, 1);
                        break;
                    case 40:
                        hud.Update();
                        if (RangerHudAdapter.SelectedBuildingId() != ordinaryBarracksId || !vm.Show_HUD_Building ||
                            GamePlayerManagerAPI.Instance.GetSelectedBuildingId() != ordinaryBarracksId)
                        {
                            Require(now < barracksSelectionDeadline, "Native ordinary Barracks selection did not settle: " +
                                DescribeBarracksSelection());
                            if (now >= nextDiagnostic)
                            { log.LogInfo("RANGER_RECRUIT_TEST waiting for native Barracks selection: " + DescribeBarracksSelection()); nextDiagnostic = now + 3; }
                            return;
                        }
                        barracksUiFrame = UnityEngine.Time.frameCount;
                        barracksUiTick = Director.instance.getSimTickCount();
                        Advance(41, .15f); break;
                    case 41:
                        hud.Update();
                        // Let Noesis measure/arrange the actual selected native container
                        // across rendered frames before reading bounds or queuing capture.
                        if (UnityEngine.Time.frameCount < barracksUiFrame + 3 ||
                            Director.instance.getSimTickCount() <= barracksUiTick) return;
                        VerifyExpandedBarracksUi();
                        VerifyRangerRecruitmentHover();
                        File.Copy(fixturePath + ".hud.json", fixturePath + ".hud.baseline.json", true);
                        BeginFixedOrderCostCheck();
                        barracksUiFrame = UnityEngine.Time.frameCount;
                        barracksUiTick = Director.instance.getSimTickCount();
                        Advance(43, .15f); break;
                    case 43:
                        hud.Update();
                        if (UnityEngine.Time.frameCount < barracksUiFrame + 3 ||
                            Director.instance.getSimTickCount() <= barracksUiTick) return;
                        try
                        {
                            VerifyExpandedBarracksUi();
                            BarracksUiState changedOrder = hud.CaptureRecruitmentUiState();
                            BarracksEntryUiState spearman = null;
                            foreach (var entry in changedOrder.Entries)
                                if (entry.Key == "native:spearman") spearman = entry;
                            Require(spearman != null && spearman.GoldCost == changedSpearmanGold,
                                "The real Spearman card did not show its changed native price.");
                            Require(SameRosterOrder(changedOrder, originalRosterOrder),
                                "Changing the live Spearman cost rearranged the fixed roster.");
                            File.Copy(fixturePath + ".hud.json", fixturePath + ".hud.cost-perturbed.json", true);
                        }
                        finally { RestoreTemporarySpearmanCost(); }
                        barracksUiFrame = UnityEngine.Time.frameCount;
                        barracksUiTick = Director.instance.getSimTickCount();
                        Advance(44, .15f); break;
                    case 44:
                        hud.Update();
                        if (UnityEngine.Time.frameCount < barracksUiFrame + 3 ||
                            Director.instance.getSimTickCount() <= barracksUiTick) return;
                        VerifyExpandedBarracksUi();
                        Require(SameRosterOrder(hud.CaptureRecruitmentUiState(), originalRosterOrder),
                            "Restoring the exact native Spearman price rearranged the fixed roster.");
                        log.LogInfo("RANGER_BARRACKS_FIXED_ORDER_PASS: native Spearman gold changed temporarily " + originalSpearmanGold + "->" +
                            changedSpearmanGold + "->" + originalSpearmanGold + "; price readback changed while all fourteen card positions stayed fixed; no config files changed.");
                        if (captureBarracksScreenshot)
                        {
                            try
                            {
                                UnityEngine.ScreenCapture.CaptureScreenshot(fixturePath + ".barracks.png", 1);
                                barracksScreenshotRequested = true;
                                barracksScreenshotDeadline = now + 5;
                                log.LogInfo("RANGER_BARRACKS_FRAMEBUFFER requested owned batch-game frame; no desktop capture or display changes: " + fixturePath + ".barracks.png");
                                Advance(42, .15f); break;
                            }
                            catch (Exception error) { log.LogWarning("RANGER_BARRACKS_FRAMEBUFFER unavailable (visual review remains unverified): " + error.Message); }
                        }
                        Advance(45, .1f); break;
                    case 42:
                        string screenshot = fixturePath + ".barracks.png";
                        if (File.Exists(screenshot) && new FileInfo(screenshot).Length > 0)
                            log.LogInfo("RANGER_BARRACKS_FRAMEBUFFER saved for manual visual inspection (file existence alone is not a visual PASS): " + screenshot);
                        else if (now < barracksScreenshotDeadline) return;
                        else log.LogWarning("RANGER_BARRACKS_FRAMEBUFFER did not complete; visual capture remains unverified.");
                        Advance(45, .1f); break;
                    case 45:
                        // GUI-07 + RALLY-01: press the actual per-card rally controls and read the
                        // flags back. Ranger -> its own variant flag, Archer card -> the native
                        // Archer row, Hobilar (when live and Knights are allowed) -> its own flag.
                        hud.Update();
                        Require(recruitment?.VariantRally != null && recruitment.VariantRally.Active,
                            "RALLY-01: variant rally is not active, so the Ranger flag cannot be proven: " +
                            (recruitment?.VariantRally?.Diagnostic ?? "no runtime"));
                        archerFlagBefore = recruitment.VariantRally.ReadCarrierFlag(1, 0);
                        knightFlagBefore = recruitment.VariantRally.ReadCarrierFlag(1, 6);
                        recruitment.VariantRally.TryGetFlag(UnitVariants.Find(EuropeanBarracksCatalog.RangerKey), 1, out rangerFlagX, out rangerFlagY);
                        recruitment.VariantRally.TryGetFlag(UnitVariants.Find(EuropeanBarracksCatalog.HobilarKey), 1, out hobilarFlagX, out hobilarFlagY);
                        rallyStateCaptured = true;
                        PressCardRallyAndPlace(EuropeanBarracksCatalog.RangerKey, RangerRallyX, RangerRallyY, EuropeanBarracksCatalog.RangerKey);
                        Advance(46, .1f); break;
                    case 46:
                        if (!VariantFlagAt(EuropeanBarracksCatalog.RangerKey, RangerRallyX, RangerRallyY))
                        {
                            Require(now < rallyCheckDeadline, "RALLY-01: the Ranger card's rally click did not set the Ranger flag; archer row=" +
                                RallyText(recruitment.VariantRally.ReadCarrierFlag(1, 0)));
                            return;
                        }
                        Require(recruitment.VariantRally.ReadCarrierFlag(1, 0) == archerFlagBefore,
                            "RALLY-01: setting the Ranger flag moved the Archer row flag to " + RallyText(recruitment.VariantRally.ReadCarrierFlag(1, 0)));
                        log.LogInfo("RANGER_BARRACKS_RALLY Ranger flag=" + RangerRallyX + "," + RangerRallyY + "; Archer row kept at " + RallyText(archerFlagBefore));
                        PressCardRallyAndPlace("native:archer", ArcherRallyX, ArcherRallyY, null);
                        Advance(47, .1f); break;
                    case 47:
                        if (recruitment.VariantRally.ReadCarrierFlag(1, 0) != PackRally(ArcherRallyX, ArcherRallyY))
                        {
                            Require(now < rallyCheckDeadline, "GUI-07: the native Archer card's rally click did not move the native Archer flag; row=" +
                                RallyText(recruitment.VariantRally.ReadCarrierFlag(1, 0)));
                            return;
                        }
                        Require(VariantFlagAt(EuropeanBarracksCatalog.RangerKey, RangerRallyX, RangerRallyY),
                            "RALLY-01: setting the native Archer flag moved the Ranger flag.");
                        log.LogInfo("RANGER_BARRACKS_RALLY native Archer flag=" + ArcherRallyX + "," + ArcherRallyY + "; Ranger flag unchanged");
                        BarracksEntryUiState hobilarCard = hud.CaptureRecruitmentUiState().Entries
                            .Find(e => e.Kind == BarracksEntryKind.Hobilar);
                        hobilarRallyChecked = hobilarCard != null && hobilarCard.Implemented && hobilarCard.RallyUsable;
                        if (!hobilarRallyChecked)
                        {
                            log.LogInfo("RANGER_BARRACKS_RALLY Hobilar flag not exercised: card live=" + (hobilarCard?.Implemented == true) +
                                ", rally usable=" + (hobilarCard?.RallyUsable == true) + " (Knight row not allowed or Hobilar route not ready).");
                            Advance(49, .1f); break;
                        }
                        PressCardRallyAndPlace(EuropeanBarracksCatalog.HobilarKey, HobilarRallyX, HobilarRallyY, EuropeanBarracksCatalog.HobilarKey);
                        Advance(48, .1f); break;
                    case 48:
                        if (!VariantFlagAt(EuropeanBarracksCatalog.HobilarKey, HobilarRallyX, HobilarRallyY))
                        {
                            Require(now < rallyCheckDeadline, "RALLY-01: the Hobilar card's rally click did not set the Hobilar flag; knight row=" +
                                RallyText(recruitment.VariantRally.ReadCarrierFlag(1, 6)));
                            return;
                        }
                        Require(recruitment.VariantRally.ReadCarrierFlag(1, 6) == knightFlagBefore,
                            "RALLY-01: setting the Hobilar flag moved the Knight row flag to " + RallyText(recruitment.VariantRally.ReadCarrierFlag(1, 6)));
                        log.LogInfo("RANGER_BARRACKS_RALLY Hobilar flag=" + HobilarRallyX + "," + HobilarRallyY + "; Knight row kept at " + RallyText(knightFlagBefore));
                        Advance(49, .1f); break;
                    case 49:
                        RestoreRallyFixtureState();
                        log.LogInfo("RANGER_BARRACKS_RALLY_PASS (GUI-07): per-card rally controls pressed through their own Buttons; " +
                            "Ranger set its own flag without moving the Archer row, the native Archer card moved only the Archer row" +
                            (hobilarRallyChecked ? ", Hobilar set its own flag without moving the Knight row" : ", Hobilar not exercised") +
                            "; all flags restored for the recruitment stages.");
                        Advance(8, .1f); break;
                    case 8:
                        if (!AreFixturePeasantsSettled(out string campPrerequisite))
                        {
                            if (now >= nextDiagnostic) { log.LogInfo("RANGER_RECRUIT_TEST waiting for settled native camp: " + campPrerequisite + "; " + Describe()); nextDiagnostic = now + 10; }
                            return;
                        }
                        log.LogInfo("RANGER_RECRUIT_TEST settled native camp prerequisite passed: " + campPrerequisite);
                        beforeOrdinary = ReadState();
                        Require(beforeOrdinary.Rangers.Count == 0 && beforeOrdinary.Archers.Count == 0, "Recruitment fixture unexpectedly began with archers.");
                        int result;
                        if (ordinaryBarracksMvp)
                        {
                            Require(hud.TryActivateRecruitmentEntry("native:archer"), "Expanded Archer card did not dispatch its native command.");
                            result = 1;
                        }
                        else result = EngineInterface.GameAction(global::Enums.GameActionCommand.MakeTroop, 1, (int)global::Enums.eChimps.CHIMP_TYPE_ARCHER);
                        log.LogInfo("RANGER_RECRUIT_TEST queued ordinary control MakeTroop result=" + result + ", native ordinary barracks=" + ordinaryBarracksId);
                        Advance(9, 0.1f); break;
                    case 9:
                        State ordinary = ReadState();
                        if (ordinary.Archers.Count == 0) { LogWaiting(now, "ordinary control transformation"); return; }
                        Require(ordinary.Rangers.Count == 0 && ordinary.Archers.Count == 1, "Ordinary control acquired custom classification: " + ordinary);
                        Require(AllWerePeasants(ordinary.Archers, beforeOrdinary.Peasants), "Ordinary archer did not transform from a fixture peasant.");
                        CheckCharge(beforeOrdinary, ordinary);
                        VerifyOrdinaryUnitBalance(ordinary);
                        log.LogInfo("RANGER_RECRUIT_TEST ordinary control transformation and charge verified: " + ordinary);
                        beforeCustom = ordinary;
                        Advance(12, 0.1f); break;
                    case 12:
                        if (!HasArrivedAtLinkedGrounds(beforeCustom.Archers, ordinaryBarracksId, false))
                        { LogWaiting(now, "ordinary control arrival at its exact training grounds"); return; }
                        if (nativeControl)
                        {
                            State control = ReadState();
                            Require(control.Rangers.Count == 0 && control.Archers.SetEquals(beforeCustom.Archers),
                                "Native control recruit identity changed during travel.");
                            Finish(true, "native-control: genuine native peasant settled, ordinary MakeTroop transformed its original global ID, charged live costs, and reached ordinary parent-linked grounds; " +
                                control + "; fixture=" + fixturePath);
                            break;
                        }
                        BeginMissingSwordCheck();
                        Advance(13, 0.1f); break;
                    case 13:
                        if (Director.instance.getSimTickCount() < missingSwordTick + 2) return;
                        CompleteMissingSwordCheckAndRecruit();
                        Advance(10, 0.1f); break;
                    case 10:
                        State custom = ReadState();
                        Require(custom.Archers.SetEquals(beforeCustom.Archers), "Custom purchase changed ordinary archer identities: " + Describe());
                        if (custom.Rangers.Count == 0) { LogWaiting(now, "custom transformation"); return; }
                        Require(custom.Rangers.Count == 1 && custom.Archers.Count == 1, "Custom purchase affected unrelated archer identity: " + custom);
                        Require(AllWerePeasants(custom.Rangers, beforeCustom.Peasants), "Ranger did not transform from a fixture peasant.");
                        CheckCharge(beforeCustom, custom, true);
                        Advance(11, 0.1f); break;
                    case 11:
                        State arrived = ReadState();
                        Require(arrived.Rangers.Count == 1 && arrived.Archers.SetEquals(beforeCustom.Archers), "Recruit identities changed during travel: " + arrived);
                        if (!HasArrivedAtLinkedGrounds(arrived.Rangers, rangerBarracksId, recruitment != null) ||
                            !HasArrivedAtLinkedGrounds(arrived.Archers, ordinaryBarracksId, false))
                        { LogWaiting(now, "both recruits to reach their exact parent-linked training grounds"); return; }
                        VerifyPaidBuildingCoexistence(ReadBuildings());
                        VerifyCustomUnitBalance(arrived, false);
                        VerifyNativeMeleeBalance(arrived);
                        Advance(14, 0.1f); break;
                    case 14:
                        lock (engineLock)
                        {
                            if (swordsmanDamageAudit == null || !swordsmanDamageAudit.Ready) return;
                            foreach (var wound in swordsmanDamageAudit.Complete()) healthAfterNativeMelee[wound.Key] = wound.Value;
                            swordsmanDamageAudit = null;
                            meleeDamageTick = Director.instance.getSimTickCount();
                        }
                        Advance(15, 0.1f); break;
                    case 15:
                        if (Director.instance.getSimTickCount() < meleeDamageTick + 2) return;
                        VerifyCustomUnitBalance(ReadState(), false);
                        SaveGameplayFixture();
                        Advance(30, 0.1f);
                        break;
                    case 20:
                        BeginPaidCustomBuilding();
                        Advance(21, 0.1f); break;
                    case 21:
                        if (Director.instance.getSimTickCount() < paidPlacementTick + 2) return;
                        if (!VerifyPaidCustomBuilding()) { LogWaiting(now, "paid custom barracks construction"); return; }
                        MainControls.instance.StopAllPlacement();
                        Advance(8, 0.1f); break;
                    case 30:
                        ReloadGameplayFixture();
                        Advance(31, 2); break;
                    case 31:
                        VerifyGameplayRoundtrip();
                        break;
                    case 100:
                        Require(!vm.IsMapEditorMode && Director.instance.SimRunning && !GamePlayerManagerAPI.Instance.IsInMapEditor(),
                            "Stock freebuild did not enter native gameplay: " + DescribeMode());
                        Require(GamePlayerManagerAPI.Instance.GetLocalPlayerId() == 1, "Unexpected stock fixture local player.");
                        Require(GamePlayerManagerAPI.Instance.GetPlayerKeepId(1) <= 0, "Stock control unexpectedly contains a pre-authored keep.");
                        lock (engineLock)
                            Require(GamePlayerManagerAPI.Instance.SetPlayerGold(1, 5000), "Could not seed stock construction gold.");
                        PlaceStockGameplayBuilding(global::Enums.eMappers.MAPPER_KEEP2, 400, 420);
                        Advance(101, 1); break;
                    case 101:
                        Require(GamePlayerManagerAPI.Instance.GetPlayerKeepId(1) > 0, "Stock gameplay keep placement did not create a native keep.");
                        SeedStockConstructionResources();
                        PlaceStockGameplayBuilding(global::Enums.eMappers.MAPPER_ARMOURY, 385, 408);
                        Advance(102, 1); break;
                    case 102:
                        Require(TryResources(out var stockResource) && stockResource->r_FirstArmouryId > 0, "Stock paid armoury placement failed.");
                        PlaceStockGameplayBuilding(global::Enums.eMappers.MAPPER_BARRACKS_STONE, 415, 385);
                        Advance(103, 1); break;
                    case 103:
                        FindBarracks();
                        Require(ordinaryBarracksId > 0 && rangerBarracksId == 0, "Stock paid barracks placement failed or acquired custom identity.");
                        MainControls.instance.StopAllPlacement();
                        log.LogInfo("RANGER_RECRUIT_TEST stock gameplay construction completed: " + DescribeMode());
                        PrepareResources();
                        Advance(8, 1); break;
                }
            }
            catch (Exception error) { Finish(false, "stage=" + stage + ": " + error); }
        }

        private void BeginMissingSwordCheck()
        {
            lock (engineLock)
            {
                Require(recruitment != null, "The custom economy test requires the exact native recruitment adapter.");
                if (ordinaryBarracksMvp)
                {
                    var available = GameData.Instance.lastGameState.troop_types_available;
                    var oldPermission = available[0];
                    State beforeRestriction = ReadState();
                    try
                    {
                        available[0] = 0;
                        hud.Update();
                        Require(!recruitment.CanRecruit(rangerBarracksId) && !requestRanger(rangerBarracksId) &&
                            !hud.TryActivateRecruitmentEntry("shc2:ranger"), "Ranger bypassed the mission's Archer recruitment restriction.");
                    }
                    finally { available[0] = oldPermission; hud.Update(); }
                    State afterRestriction = ReadState();
                    Require(beforeRestriction.Gold == afterRestriction.Gold && beforeRestriction.Peasants.SetEquals(afterRestriction.Peasants),
                        "Blocked mission recruitment changed resources or peasants.");
                    log.LogInfo("RANGER_MISSION_GATE_PASS: Ranger UI/query/request rejected the temporary mission restriction without payment; exact permission restored.");
                }
                var players = GamePlayerManagerAPI.Instance;
                int swords = players.GetGoodAmount(1, eGoods.STORED_SWORDS);
                players.RemoveGood(1, eGoods.STORED_SWORDS, swords);
                Require(players.GetGoodAmount(1, eGoods.STORED_SWORDS) == 0, "Fixture could not remove sword stock for the shortage test.");
                beforeMissingSword = ReadState();
                Require(TryResources(out var resources), "Fixture player resources disappeared before shortage test.");
                missingSwordReadyPeasants = (int)resources->r_ReadyPeasants;
                Require(beforeMissingSword.Gold >= RangerBalancePolicy.GoldCost &&
                    beforeMissingSword.Goods[eGoods.STORED_BOWS] >= 1 && missingSwordReadyPeasants > 0,
                    "No-sword test lacks another requirement; rejection would be ambiguous.");
                Require(!recruitment.CanRecruit(rangerBarracksId), "Custom HUD availability query accepted a Ranger with no sword.");
                Require(!requestRanger(rangerBarracksId), "Ranger request accepted a shortage of required swords.");
                if (ordinaryBarracksMvp)
                    Require(!hud.TryActivateRecruitmentEntry(EuropeanBarracksCatalog.RangerKey), "Expanded Ranger card accepted a missing sword.");
                VerifyOrdinaryRecruitmentPolicyUnchanged();
                missingSwordTick = Director.instance.getSimTickCount();
            }
        }

        private void CompleteMissingSwordCheckAndRecruit()
        {
            lock (engineLock)
            {
                State rejected = ReadState();
                Require(rejected.Gold == beforeMissingSword.Gold &&
                    beforeMissingSword.Peasants.IsSubsetOf(rejected.Peasants) &&
                    beforeMissingSword.Rangers.SetEquals(rejected.Rangers) && beforeMissingSword.Archers.SetEquals(rejected.Archers),
                    "Rejected no-sword Ranger request consumed gold/a peasant or changed unit identities.");
                Require(TryResources(out var resources) && resources->r_ReadyPeasants >= missingSwordReadyPeasants,
                    "Rejected no-sword request consumed a ready peasant.");
                foreach (var good in beforeMissingSword.Goods)
                    Require(rejected.Goods[good.Key] == good.Value, "Rejected no-sword request consumed equipment: " + good.Key);
                VerifyOrdinaryRecruitmentPolicyUnchanged();
                log.LogInfo("RANGER_RECRUIT_TEST no-sword availability and request rejected without gold, bow, peasant or identity changes; ordinary Archer tables unchanged.");
                Require(GamePlayerManagerAPI.Instance.TryAddGood(1, eGoods.STORED_SWORDS, 1) &&
                    GamePlayerManagerAPI.Instance.GetGoodAmount(1, eGoods.STORED_SWORDS) == 1,
                    "Fixture could not add exactly one sword for the successful custom purchase.");
                Require(recruitment.CanRecruit(rangerBarracksId), "Custom native availability query remained false after supplying exactly one sword.");
                VerifyOrdinaryRecruitmentPolicyUnchanged();
                beforeCustom = ReadState();
                Require(ordinaryBarracksMvp ? hud.TryActivateRecruitmentEntry(EuropeanBarracksCatalog.RangerKey) : requestRanger(rangerBarracksId),
                    "Runtime rejected fully supplied selected Barracks recruitment request.");
                VerifyOrdinaryRecruitmentPolicyUnchanged();
                log.LogInfo("RANGER_RECRUIT_TEST requested Barracks=" + rangerBarracksId + "; configured gold=" + RangerBalancePolicy.GoldCost + "; " + beforeCustom);
            }
        }

        private void VerifyOrdinaryRecruitmentPolicyUnchanged()
        {
            var units = GameUnitManagerAPI.Instance;
            UnitGoodCosts goods = units.GetUnitGoodCosts(eChimps.CHIMP_TYPE_ARCHER);
            Require(units.GetUnitGoldCost(eChimps.CHIMP_TYPE_ARCHER) == ordinaryArcherGold &&
                GameData.getChimpGoldCost((int)global::Enums.eChimps.CHIMP_TYPE_ARCHER) == ordinaryArcherVisualGold &&
                goods.cost1 == ordinaryArcherGoods.cost1 && goods.cost2 == ordinaryArcherGoods.cost2 &&
                goods.cost3 == ordinaryArcherGoods.cost3 && goods.cost4 == ordinaryArcherGoods.cost4,
                "Ranger query/purchase changed ordinary Archer gold or equipment tables.");
        }

        private void VerifyOrdinaryUnitBalance(State state)
        {
            var api = GameUnitManagerAPI.Instance;
            Require(api.GetDefaultHealth(eChimps.CHIMP_TYPE_ARCHER) == ordinaryArcherHealth &&
                api.GetDefaultSpeed(eChimps.CHIMP_TYPE_ARCHER) == ordinaryArcherSpeed,
                "Custom balance changed the ordinary Archer health or speed tables.");
            var units = api.GetUnitsAsSpan();
            foreach (uint global in state.Archers)
            {
                bool found = false;
                for (int i = 0; i < units.Length; i++)
                {
                    var unit = units[i];
                    if (unit.r_GlobalId != global || unit.r_AliveState != AliveState.IsAlive) continue;
                    // A cooperating mod may apply per-unit health on recruitment without
                    // changing the base type table. Capture that live value once; the table
                    // remains independently protected by the assertion above.
                    if (!ordinaryRecruitHealth.TryGetValue(global, out uint recruitedHealth))
                    {
                        Require(unit.r_MaxHealth > 0 && unit.r_CurrentHealth == unit.r_MaxHealth,
                            "New ordinary recruit did not initialize with positive full health.");
                        ordinaryRecruitHealth[global] = recruitedHealth = unit.r_MaxHealth;
                    }
                    uint expectedCurrent = healthAfterNativeMelee.TryGetValue(global, out uint wounded) ? wounded : recruitedHealth;
                    Require(unit.r_MaxHealth == recruitedHealth && unit.r_CurrentHealth == expectedCurrent &&
                        unit.r_CurrentSpeed == ordinaryArcherSpeed,
                        "Ordinary Archer per-unit health/speed changed: global=" + global + ", HP=" +
                        unit.r_CurrentHealth + "/" + unit.r_MaxHealth + ", speed=" + unit.r_CurrentSpeed);
                    found = true; break;
                }
                Require(found, "Could not find ordinary Archer for balance verification: " + global);
            }
        }

        private void VerifyCustomUnitBalance(State state, bool afterReload)
        {
            Require(balanceRuntime != null, "Custom balance acceptance requires the runtime metrics accessor.");
            VerifyOrdinaryUnitBalance(state);
            foreach (uint global in state.Rangers)
            {
                Require(balanceRuntime.TryGetMetrics(unchecked((int)global), out RangerBalanceMetrics metrics),
                    "No per-instance Ranger balance record exists for global=" + global);
                Require(ordinaryRecruitHealth.Count == 1, "The original ordinary recruit health baseline is unavailable.");
                uint recruitedHealth = 0;
                foreach (uint health in ordinaryRecruitHealth.Values) recruitedHealth = health;
                long expectedHealth = (long)recruitedHealth * RangerBalancePolicy.HealthNumerator / RangerBalancePolicy.HealthDenominator;
                long expectedCurrent = healthAfterNativeMelee.TryGetValue(global, out uint wounded) ? wounded : expectedHealth;
                Require(metrics.HealthBeforeApplication == recruitedHealth && metrics.HealthAfterApplication == expectedHealth &&
                    metrics.MaxHealth == expectedHealth && metrics.CurrentHealth == expectedCurrent,
                    "Ranger health differs from the single HealthMultiplier application: global=" + global + ", HP=" +
                    metrics.CurrentHealth + "/" + metrics.MaxHealth + ", original=" + metrics.HealthBeforeApplication);
                Require(metrics.BaseSpeed == ordinaryArcherSpeed, "Ranger movement no longer derives from the original Archer speed.");
                // These are observed native movement-clock intervals along the actual rally
                // walk, not the policy's intended delay sum. Physical arrival is asserted
                // separately above; this measurement does not claim a matched-path race.
                Require(metrics.CompletedMovementIntervals >= 18,
                    "Ranger walk did not provide enough completed intervals to verify the movement policy: " + metrics.CompletedMovementIntervals);
                // BAL-01. Speed is now an integer on the native 0..6 scale, applied as a signed
                // offset from the Archer's default on every movement step. So the added delay is
                // not a tolerance band around a percentage any more - it is exact: every completed
                // step carries precisely (Speed - ArcherDefault) extra updates. Equal speeds add
                // nothing, which the old `AddedDelayUpdates > 0` check would have wrongly failed.
                long perStep = RangerBalancePolicy.Speed - metrics.BaseSpeed;
                Require(metrics.AddedDelayUpdates == metrics.CompletedMovementIntervals * perStep,
                    "Ranger movement offset differs from the configured native speed: speed=" + RangerBalancePolicy.Speed +
                    ", archerDefault=" + metrics.BaseSpeed + ", completed=" + metrics.CompletedMovementIntervals +
                    ", added=" + metrics.AddedDelayUpdates + ", expected=" + metrics.CompletedMovementIntervals * perStep);
                // Observed throughput must still agree with what was applied: the native clock is
                // the independent witness that the offset actually reached the movement code.
                double expectedRatio = (double)metrics.ExpectedBaseUpdates / Math.Max(1, metrics.ExpectedBaseUpdates + metrics.AddedDelayUpdates);
                Require(Math.Abs(metrics.MeasuredBaseSpeedRatio - expectedRatio) <= .04,
                    "Observed Ranger native movement throughput disagrees with the applied offset: observed=" +
                    metrics.MeasuredBaseSpeedRatio.ToString("F4") + ", expected=" + expectedRatio.ToString("F4") +
                    ", baseUpdates=" + metrics.ExpectedBaseUpdates + ", actualUpdates=" + metrics.ObservedMovementUpdates +
                    ", added=" + metrics.AddedDelayUpdates);
                if (afterReload)
                {
                    Require(balanceBeforeReload.TryGetValue(global, out RangerBalanceMetrics saved), "Missing pre-save balance snapshot.");
                    Require(metrics.HealthBeforeApplication == saved.HealthBeforeApplication &&
                        metrics.HealthAfterApplication == saved.HealthAfterApplication && metrics.MaxHealth == saved.MaxHealth &&
                        metrics.CurrentHealth == saved.CurrentHealth && metrics.CompletedMovementIntervals >= saved.CompletedMovementIntervals &&
                        metrics.ExpectedBaseUpdates >= saved.ExpectedBaseUpdates && metrics.ObservedMovementUpdates >= saved.ObservedMovementUpdates,
                        "Gameplay save/load lost or reapplied the Ranger's persisted balance state.");
                }
                else balanceBeforeReload[global] = metrics;
                log.LogInfo("RANGER_RECRUIT_TEST balance verified" + (afterReload ? " after reload" : "") + ": global=" + global +
                    ", HP=" + metrics.CurrentHealth + "/" + metrics.MaxHealth + ", ordinaryRecruitedHP=" + recruitedHealth + ", ordinaryBaseTableHP=" + ordinaryArcherHealth +
                    ", completedIntervals=" + metrics.CompletedMovementIntervals + ", nativeSpeedRatio=" + metrics.MeasuredBaseSpeedRatio.ToString("F4"));
            }
        }

        private void VerifyNativeMeleeBalance(State state)
        {
            lock (engineLock)
            {
                Require(state.Rangers.Count == 1 && state.Archers.Count == 1, "Melee regression requires the two original recruits.");
                int rangerId = 0, archerId = 0;
                var api = GameUnitManagerAPI.Instance;
                var units = api.GetUnitsAsSpan();
                for (int i = 0; i < units.Length; i++)
                {
                    var unit = units[i];
                    if (unit.r_AliveState != AliveState.IsAlive) continue;
                    if (state.Rangers.Contains(unit.r_GlobalId)) rangerId = i + 1;
                    if (state.Archers.Contains(unit.r_GlobalId)) archerId = i + 1;
                }
                GameUnit* ranger = null;
                GameUnit* archer = null;
                Require(api.TryGetUnitById(rangerId, out ranger) && api.TryGetUnitById(archerId, out archer),
                    "Melee regression could not resolve the exact original recruits.");
                Require(api.GetMeleeDamageFromTo(eChimps.CHIMP_TYPE_ARCHER, eChimps.CHIMP_TYPE_ARCHER) == ordinaryArcherMelee,
                    "Ranger balance changed the global Archer melee table.");
                swordsmanDamageAudit = new HeadlessSwordsmanDamageAudit(log, isRanger);
                swordsmanDamageAudit.Start(rangerId, archerId);
            }
        }

        private void SaveGameplayFixture()
        {
            Require(!nativeControl && readRangerOrigin != null, "Gameplay save acceptance requires the read-only Ranger origin accessor.");
            Require(!MainViewModel.Instance.IsMapEditorMode && !GamePlayerManagerAPI.Instance.IsInMapEditor(), "Gameplay fixture save attempted in editor mode.");
            lock (engineLock)
            {
                beforeGameplayReload = ReadState();
                buildingsBeforeGameplayReload = ReadBuildings();
                Require(beforeGameplayReload.Rangers.Count == 1 && beforeGameplayReload.Archers.Count == 1 &&
                    buildingsBeforeGameplayReload.Custom.Count == (ordinaryBarracksMvp ? 0 : 2) && buildingsBeforeGameplayReload.Ordinary.Count == 1,
                    "Unexpected entity counts before gameplay save.");
                VerifyPaidBuildingCoexistence(buildingsBeforeGameplayReload);
                VerifySavedRecruitOrigins(beforeGameplayReload);
            }
            MainControls.instance.StopAllPlacement();
            // mapSave=false is the normal singleplayer gameplay save, including extender data.
            // SafeToSave may wait for a simulation tick, so do not hold the engine monitor here.
            Require(EngineInterface.SaveSaveGame(gameplaySavePath, 400, 400, 400, 400, false, false, false), "Native gameplay save failed.");
            Require(File.Exists(gameplaySavePath) && new FileInfo(gameplaySavePath).Length > 0, "Native gameplay save was not written.");
            log.LogInfo("RANGER_RECRUIT_TEST gameplay save written after both recruits arrived: " + gameplaySavePath +
                "; " + beforeGameplayReload + "; paidBarracksGlobal=" + paidBarracksGlobal);
        }

        private void ReloadGameplayFixture()
        {
            FileHeader header = MapFileManager.Instance.GetFileInfoFromFileName(gameplaySavePath, gameplaySavePath, 0, true);
            Require(header != null, "Stock file-header reader could not read the new gameplay save.");
            // Exact normal in-game LoadSinglePlayerGame callback from HUD_IngameMenu.
            // No fixture identity is reattached here; only the installed save handlers may load it.
            MainViewModel.Instance.HUDIngameMenu.Close();
            EditorDirector.instance.stopGameSim();
            Platform_Multiplayer.Instance.gameMembers = null;
            EditorDirector.instance.loadSaveGame(header.filePath, header.standAlone_filename, header);
            MainViewModel.Instance.InitObjectiveGoodsPanelDelayed();
            log.LogInfo("RANGER_RECRUIT_TEST stock gameplay reload requested: " + gameplaySavePath);
        }

        private void VerifySavedRecruitOrigins(State state)
        {
            foreach (uint unitGlobal in state.Rangers)
                Require(readRangerOrigin(unchecked((int)unitGlobal)) == unchecked((int)paidBarracksGlobal),
                    "Purchased Ranger's saved recruitment origin does not identify its paid custom barracks: unit=" + unitGlobal);
            foreach (uint unitGlobal in state.Archers)
                Require(readRangerOrigin(unchecked((int)unitGlobal)) == 0, "Ordinary Archer acquired a custom recruitment origin: unit=" + unitGlobal);
        }

        private void VerifyGameplayRoundtrip()
        {
            Require(Director.instance.SimRunning && !MainViewModel.Instance.IsMapEditorMode && !GamePlayerManagerAPI.Instance.IsInMapEditor(),
                "Stock gameplay reload did not resume native singleplayer simulation.");
            lock (engineLock)
            {
                State after = ReadState();
                Require(beforeGameplayReload.Rangers.SetEquals(after.Rangers) && beforeGameplayReload.Archers.SetEquals(after.Archers),
                    "Gameplay save/load changed exact Ranger/ordinary Archer identities or classifications: " + after);
                BuildingSnapshot buildings = ReadBuildings();
                Require(buildingsBeforeGameplayReload.Custom.SetEquals(buildings.Custom) && buildingsBeforeGameplayReload.Ordinary.SetEquals(buildings.Ordinary),
                    "Gameplay save/load changed one of the three exact barracks identities or classifications.");
                VerifyPaidBuildingCoexistence(buildings);
                VerifySavedRecruitOrigins(after);
                VerifyOrdinaryRecruitmentPolicyUnchanged();
                VerifyCustomUnitBalance(after, true);
                Require(after.Gold == beforeGameplayReload.Gold, "Gameplay reload changed the fixture's gold balance.");
                foreach (var good in beforeGameplayReload.Goods)
                    Require(after.Goods[good.Key] == good.Value, "Gameplay reload changed recruitment equipment balance: " + good.Key);
                Require(HasArrivedAtLinkedGrounds(after.Rangers, rangerBarracksId, false) &&
                    HasArrivedAtLinkedGrounds(after.Archers, ordinaryBarracksId, false),
                    "Gameplay reload lost a recruit's actual position within its own parent-linked training grounds.");
                auditVoices?.Invoke();
                var verifiedUnits = GameUnitManagerAPI.Instance.GetUnitsAsSpan();
                for (int i = 0; i < verifiedUnits.Length; i++)
                {
                    if (after.Rangers.Contains(verifiedUnits[i].r_GlobalId)) VerifiedRangerUnitId = i + 1;
                    if (after.Archers.Contains(verifiedUnits[i].r_GlobalId)) VerifiedOrdinaryArcherUnitId = i + 1;
                }
                Require(VerifiedRangerUnitId > 0 && VerifiedOrdinaryArcherUnitId > 0, "Saved paid recruits are unavailable for subsequent selection audit.");
                Finish(true, (ordinaryBarracksMvp ? "ordinary Barracks MVP:14slots/14named/8implemented/6planned, native7commands+rally retained, Ranger full-body sword+bow portrait, no Ranger Barracks build card; actual expanded Archer and Ranger cards dispatched; " : "legacy custom building fixture; ") +
                    "missing sword rejected without consuming resources or peasants, Ranger paid configured equipment/gold once, ordinary Archer retained live costs; native recruits reached exact Barracks grounds; Ranger HP/movement and target-specific Swordsman melee equivalence verified including changed rows, downstream x1.75, explicit damage and fail-closed nonpositive rows; gameplay save/load preserved wounds, globals, building classifications, ordinary registry, resources and recruitment origin=" + paidBarracksGlobal +
                    "; " + after + "; exactCustomRallyEvent=" + (recruitment != null) + "; framebufferRequested=" + barracksScreenshotRequested +
                    "; gameplaySave=" + gameplaySavePath + "; fixture=" + fixturePath);
            }
        }

        private void BeginPaidCustomBuilding()
        {
            Require(!nativeControl && readOrdinaryBarracksId != null, "Paid custom fixture requires the audited ordinary-barracks registry accessor.");
            lock (engineLock)
            {
                Require(!MainViewModel.Instance.IsMapEditorMode && !GamePlayerManagerAPI.Instance.IsInMapEditor(), "Paid custom fixture is still in editor mode.");
                beforePaidPlacement = ReadBuildings();
                Require(beforePaidPlacement.Custom.Count == 1 && beforePaidPlacement.Ordinary.Count == 1, "Paid fixture did not begin with one custom and one ordinary barracks.");
                ordinaryRegistryBefore = readOrdinaryBarracksId();
                Require(ordinaryRegistryBefore == ordinaryBarracksId, "Native registry did not identify the original ordinary barracks.");
                var buildings = GameBuildingManagerAPI.Instance;
                buildingGoldCost = buildings.GetGoldCost(eStructs.STRUCT_BARRACKS_STONE);
                buildingGoodsCost[eGoods.STORED_WOOD_PLANKS] = buildings.GetWoodCost(eStructs.STRUCT_BARRACKS_STONE);
                buildingGoodsCost[eGoods.STORED_STONE_BLOCKS] = buildings.GetStoneCost(eStructs.STRUCT_BARRACKS_STONE);
                buildingGoodsCost[eGoods.STORED_PITCH_RAW] = buildings.GetRawPitchCost(eStructs.STRUCT_BARRACKS_STONE);
                buildingGoodsCost[eGoods.STORED_IRON_INGOTS] = buildings.GetIronIngotCost(eStructs.STRUCT_BARRACKS_STONE);
                Require(buildingGoldCost >= 0, "Unexpected negative native barracks gold cost.");
                var players = GamePlayerManagerAPI.Instance;
                Require(players.SetPlayerGold(1, Math.Max(players.GetPlayerGold(1), checked(buildingGoldCost + 5000))), "Could not supply paid construction gold.");
                foreach (var item in buildingGoodsCost)
                {
                    Require(item.Value >= 0, "Unexpected negative native barracks goods cost: " + item.Key);
                    int missing = Math.Max(0, item.Value - players.GetGoodAmount(1, item.Key));
                    Require(players.TryAddGood(1, item.Key, missing), "Could not supply paid construction good: " + item.Key);
                    int actual = players.GetGoodAmount(1, item.Key);
                    Require(actual >= item.Value, "Paid construction storage did not contain the required amount: " + item.Key);
                    beforeBuildingGoods[item.Key] = actual;
                }
                beforeBuildingGold = players.GetPlayerGold(1);
                // The native generic mapper centers its five-tile barracks footprint on the
                // cursor. This empty position is separate from both original barracks.
                var tiles = GameTileManagerAPI.Instance;
                for (int y = 398; y <= 402; y++)
                    for (int x = 368; x <= 372; x++)
                        Require(tiles.IsTileInsideMapBounds(x, y) && tiles.GetTileBuildingId(tiles.GetTileId(x, y)) == 0,
                            "Paid fixture footprint is not clear: " + x + "," + y);
                hud.Update();
                Require(hud.CustomCatalogAttached && hud.BeginRangerBarracksPlacement(), "Custom Buildings HUD tile could not arm paid placement.");
                paidPlacementTick = Director.instance.getSimTickCount();
                CommitBuilding(370, 400, true);
                EditorDirector.instance.clearMouseStateForEngine();
            }
            var costs = new StringBuilder("gold=" + buildingGoldCost);
            foreach (var item in buildingGoodsCost) costs.Append(", ").Append(item.Key).Append('=').Append(item.Value);
            log.LogInfo("RANGER_RECRUIT_TEST paid custom HUD placement requested at370,400; live costs: " + costs);
        }

        private bool VerifyPaidCustomBuilding()
        {
            lock (engineLock)
            {
                BuildingSnapshot after = ReadBuildings();
                var newCustom = new HashSet<uint>(after.Custom);
                newCustom.ExceptWith(beforePaidPlacement.Custom);
                if (newCustom.Count == 0) return false;
                Require(newCustom.Count == 1, "One paid HUD click created multiple new custom barracks.");
                foreach (uint global in newCustom) paidBarracksGlobal = global;
                rangerBarracksId = after.Slots[paidBarracksGlobal];
                VerifyPaidBuildingCoexistence(after);
                Require(GameBuildingManagerAPI.Instance.TryGetBuildingById(rangerBarracksId, out GameBuilding* main) && main != null &&
                    main->r_TilePositionXBegin == 368 && main->r_TilePositionYBegin == 398 &&
                    main->r_OccupyTileGridSize == 5,
                    "Paid custom main does not have the expected native five-by-five footprint at368,398.");
                // Native BB3D0 stores a reachable entry tile in the fields named XEnd/YEnd;
                // the actual footprint is determined by Begin plus OccupyTileGridSize.
                var expectedNew = new HashSet<uint> { paidBarracksGlobal };
                foreach (var pair in after.Slots)
                {
                    if (!GameBuildingManagerAPI.Instance.TryGetBuildingById(pair.Value, out GameBuilding* child) || child == null) continue;
                    int type = (int)child->r_BuildingType;
                    if (type >= 56 && type <= 58 && *(ushort*)((byte*)child + 0x192) == rangerBarracksId)
                        expectedNew.Add(child->r_GlobalId);
                }
                Require(expectedNew.Count == 4, "Paid barracks did not create exactly three parent-linked training grounds.");
                var actualNew = new HashSet<uint>(after.Slots.Keys);
                actualNew.ExceptWith(beforePaidPlacement.Slots.Keys);
                Require(actualNew.SetEquals(expectedNew), "Paid HUD placement created an unexpected native building or training-ground identity.");
                int nativeFootprintTiles = 0;
                var tiles = GameTileManagerAPI.Instance;
                for (int y = 398; y <= 402; y++)
                    for (int x = 368; x <= 372; x++)
                        if (tiles.GetTileBuildingId(tiles.GetTileId(x, y)) == rangerBarracksId) nativeFootprintTiles++;
                Require(nativeFootprintTiles > 0, "Paid custom barracks has no native occupied footprint tiles.");
                var players = GamePlayerManagerAPI.Instance;
                Require(beforeBuildingGold - players.GetPlayerGold(1) == buildingGoldCost, "Paid custom barracks deducted the wrong live gold cost.");
                foreach (var item in buildingGoodsCost)
                    Require(beforeBuildingGoods[item.Key] - players.GetGoodAmount(1, item.Key) == item.Value,
                        "Paid custom barracks deducted the wrong live goods cost: " + item.Key);
                log.LogInfo("RANGER_RECRUIT_TEST paid custom construction verified: exact=" + rangerBarracksId + "/" + paidBarracksGlobal +
                    ", nativeFootprintTiles=" + nativeFootprintTiles + ", exactLinkedGrounds=3, ordinaryRegistry=" + ordinaryRegistryBefore + "; live costs deducted exactly.");
                return true;
            }
        }

        private void VerifyPaidBuildingCoexistence(BuildingSnapshot after)
        {
            Require(beforePaidPlacement.Custom.IsSubsetOf(after.Custom) && after.Custom.Count == (ordinaryBarracksMvp ? 0 : 2) &&
                beforePaidPlacement.Ordinary.SetEquals(after.Ordinary) &&
                (ordinaryBarracksMvp ? after.Ordinary.Contains(paidBarracksGlobal) : after.Custom.Contains(paidBarracksGlobal)),
                "Paid custom construction or recruitment replaced an original barracks identity.");
            foreach (var original in beforePaidPlacement.Slots)
                Require(after.Slots.TryGetValue(original.Key, out int slot) && slot == original.Value,
                    "Paid custom operation replaced original native building global=" + original.Key);
            Require(readOrdinaryBarracksId() == ordinaryRegistryBefore, "Paid custom operation changed the native ordinary-barracks registry.");
        }

        private BuildingSnapshot ReadBuildings()
        {
            lock (engineLock)
            {
                var snapshot = new BuildingSnapshot();
                var buildings = GameBuildingManagerAPI.Instance.GetBuildingsAsSpan();
                for (int i = 0; i < buildings.Length; i++)
                {
                    var building = buildings[i];
                    if (building.r_AliveState != AliveState.IsAlive || building.r_PlayerIdOwner != 1 || building.r_GlobalId == 0) continue;
                    snapshot.Slots.Add(building.r_GlobalId, i + 1);
                    if (building.r_BuildingType == eStructs.STRUCT_BARRACKS_STONE)
                        (isRangerBarracks(i + 1) ? snapshot.Custom : snapshot.Ordinary).Add(building.r_GlobalId);
                }
                return snapshot;
            }
        }

        private void StartStockNativeControl(MainViewModel vm)
        {
            Require(File.Exists(fixturePath), "Official native-control map is missing: " + fixturePath);
            FileHeader header = MapFileManager.Instance.GetFileInfoFromFileName(fixturePath, fixturePath, 1);
            Require(header != null && header.builtinMap && header.mapType == 0 && header.scnMissionSiegeOrInvasion == 3 &&
                !header.missionMap && header.hostileAnimals == 0, "Official control map is not the expected peaceful freebuild.");
            var restart = new HUD_IngameMenu.RestartMapInfo
            {
                missionType = global::Enums.StartUpUIPanels.FreeBuild,
                selectedHeader = header,
                advancedFreebuild = false,
                freebuild_GoldLevel = -1,
                freebuild_FoodLevel = -1,
                freebuild_ResourcesLevel = -1,
                freebuild_WeaponsLevel = -1,
                freebuild_Peacetime = 4,
                freebuild_Opponents = 7
            };
            // FRONT_StandaloneMission.ButtonClicked("Play") follows this sequence. The
            // official map is read only; no editor session or authored-map save is involved.
            vm.PreStartMapMission();
            vm.HUDIngameMenu.restartMapInfo = restart;
            vm.HUDIngameMenu.restartSkirmishMapInfo = null;
            vm.HUDIngameMenu.restartMPInfo = null;
            FRONT_StandaloneMission.StartMap(restart);
            log.LogInfo("RANGER_RECRUIT_TEST directly started official stock freebuild: " + fixturePath + "; size=" + header.world_size);
        }

        private void SeedStockConstructionResources()
        {
            lock (engineLock)
            {
                var players = GamePlayerManagerAPI.Instance;
                var buildings = GameBuildingManagerAPI.Instance;
                int wood = buildings.GetWoodCost(eStructs.STRUCT_ARMOURY) + buildings.GetWoodCost(eStructs.STRUCT_BARRACKS_STONE);
                int stone = buildings.GetStoneCost(eStructs.STRUCT_ARMOURY) + buildings.GetStoneCost(eStructs.STRUCT_BARRACKS_STONE);
                int woodMissing = Math.Max(0, wood - players.GetGoodAmount(1, eGoods.STORED_WOOD_PLANKS));
                int stoneMissing = Math.Max(0, stone - players.GetGoodAmount(1, eGoods.STORED_STONE_BLOCKS));
                Require(players.TryAddGood(1, eGoods.STORED_WOOD_PLANKS, woodMissing), "Could not supply stock fixture construction wood.");
                Require(players.TryAddGood(1, eGoods.STORED_STONE_BLOCKS, stoneMissing), "Could not supply stock fixture construction stone.");
                log.LogInfo("RANGER_RECRUIT_TEST stock construction requirements: wood=" + wood + ", stone=" + stone +
                    "; supplied wood=" + woodMissing + ", stone=" + stoneMissing);
            }
        }

        private void PlaceStockGameplayBuilding(global::Enums.eMappers mapper, int x, int y)
        {
            Require(!MainViewModel.Instance.IsMapEditorMode && !GamePlayerManagerAPI.Instance.IsInMapEditor(),
                "Paid stock construction requires native gameplay.");
            EditorDirector.instance.placeBuildingInteraction(mapper);
            Require(MainControls.instance.CurrentAction == 5 && MainControls.instance.CurrentSubAction > 0,
                "Stock build command did not select a building mapper: " + mapper);
            int actualMapper = MainControls.instance.CurrentSubAction;
            lock (engineLock)
            {
                EngineInterface.PlaceMapperItem(actualMapper, x, y, 0, 1, true, true, 0);
                EngineInterface.PlaceMapperItem(actualMapper, x, y, 0, 1, true, false, 1);
            }
            EditorDirector.instance.clearMouseStateForEngine();
            log.LogInfo("RANGER_RECRUIT_TEST paid stock placement queued: requested=" + mapper + ", actual=" + actualMapper + ", tile=" + x + "," + y);
        }

        private void PrepareResources()
        {
            lock (engineLock)
            {
                var player = GamePlayerManagerAPI.Instance;
                player.SetTaxesMode(1, TaxesMode.None);
                Require(player.SetPlayerGold(1, 5000), "Could not seed fixture gold.");
                // Native popularity stores hundredths: 100 is 1%, which makes peasants
                // depart and repeatedly resets the first departure's dissolve state.
                Require(player.SetPlayerPopularity(1, 10000), "Could not seed fixture popularity.");
                Require(player.GetPlayerPopularity(1) == 10000, "Fixture popularity readback was not 100% (raw10000).");
                log.LogInfo("RANGER_RECRUIT_TEST native popularity seeded: raw=" + player.GetPlayerPopularity(1) + " (100%).");
                goldCost = ordinaryArcherVisualGold = GameData.getChimpGoldCost((int)global::Enums.eChimps.CHIMP_TYPE_ARCHER);
                ordinaryArcherGold = GameUnitManagerAPI.Instance.GetUnitGoldCost(eChimps.CHIMP_TYPE_ARCHER);
                ordinaryArcherHealth = GameUnitManagerAPI.Instance.GetDefaultHealth(eChimps.CHIMP_TYPE_ARCHER);
                ordinaryArcherSpeed = GameUnitManagerAPI.Instance.GetDefaultSpeed(eChimps.CHIMP_TYPE_ARCHER);
                ordinaryArcherMelee = GameUnitManagerAPI.Instance.GetMeleeDamageFromTo(eChimps.CHIMP_TYPE_ARCHER, eChimps.CHIMP_TYPE_ARCHER);
                UnitGoodCosts costs = ordinaryArcherGoods = GameUnitManagerAPI.Instance.GetUnitGoodCosts(eChimps.CHIMP_TYPE_ARCHER);
                foreach (int raw in new[] { (int)costs.cost1, (int)costs.cost2, (int)costs.cost3, (int)costs.cost4 })
                {
                    if (raw == 0) continue;
                    Require(raw > 0 && raw < (int)eGoods.Count, "Fixture does not support non-goods recruitment requirement " + raw);
                    var good = (eGoods)raw;
                    goodsCost[good] = goodsCost.TryGetValue(good, out int count) ? count + 1 : 1;
                }
                if (!nativeControl)
                {
                    UnitGoodCosts rangerCosts = RangerBalancePolicy.RecruitmentGoods;
                    foreach (int raw in new[] { (int)rangerCosts.cost1, (int)rangerCosts.cost2, (int)rangerCosts.cost3, (int)rangerCosts.cost4 })
                    {
                        if (raw == 0) continue;
                        Require(raw > 0 && raw < (int)eGoods.Count, "Unexpected custom equipment requirement.");
                        var good = (eGoods)raw;
                        rangerGoodsCost[good] = rangerGoodsCost.TryGetValue(good, out int count) ? count + 1 : 1;
                        // Track zero ordinary costs too: the ordinary control must not consume
                        // the sword that is required exclusively by this custom unit policy.
                        if (!goodsCost.ContainsKey(good)) goodsCost[good] = 0;
                    }
                }
                foreach (var good in goodsCost)
                    Require(player.TryAddGood(1, good.Key, Math.Max(good.Value,
                        rangerGoodsCost.TryGetValue(good.Key, out int rangerCount) ? rangerCount : 0) * 20), "Fixture cannot store required good " + good.Key);
            }
            log.LogInfo("RANGER_RECRUIT_TEST seeded fixture resources; goldCost=" + goldCost + "; " + Describe());
        }

        private bool AreFixturePeasantsSettled(out string details)
        {
            lock (engineLock)
            {
                int total = 0, settled = 0;
                int tick = Director.instance.getSimTickCount();
                var dissolving = new HashSet<uint>();
                var units = GameUnitManagerAPI.Instance.GetUnitsAsSpan();
                for (int i = 0; i < units.Length; i++)
                {
                    var unit = units[i];
                    if (unit.r_AliveState != AliveState.IsAlive || unit.r_ControllableForPlayerId != 1 || unit.r_UnitChimp != eChimps.CHIMP_TYPE_PEASANT) continue;
                    total++;
                    if (unit.r_AIState == 110)
                    {
                        dissolving.Add(unit.r_GlobalId);
                        if (!prePurchaseDissolveTicks.TryGetValue(unit.r_GlobalId, out int firstTick))
                            prePurchaseDissolveTicks[unit.r_GlobalId] = tick;
                        else Require(tick - firstTick <= 200,
                            "Pre-purchase fixture peasant remained in native death-dissolve AI110 for over200 ticks: global=" + unit.r_GlobalId + "; " + Describe());
                    }
                    // Native peasant FSM state 8 is idle at the camp. Waiting for every fixture
                    // peasant excludes recruits still emerging from the keep or walking to camp.
                    if (unit.r_AIState == 8 && unit.r_LinkedProductionBuildingId > 0 && unit.r_TransformIntoUnitOfType == eChimps.CHIMP_TYPE_NULL)
                        settled++;
                }
                foreach (uint global in new List<uint>(prePurchaseDissolveTicks.Keys))
                    if (!dissolving.Contains(global)) prePurchaseDissolveTicks.Remove(global);
                int readyCount = TryResources(out var resource) ? (int)resource->r_ReadyPeasants : 0;
                details = "settled=" + settled + "/" + total + ", nativeReady=" + readyCount;
                return readyCount >= 2 && total >= 2 && settled == total;
            }
        }

        private void PlaceOrdinary(global::Enums.eMappers mapper, int x, int y)
        {
            EditorDirector.instance.placeBuildingInteraction(mapper);
            lock (engineLock)
            {
                EngineInterface.PlaceMapperItem((int)mapper, x, y, 0, 1, false, true, 0);
                EngineInterface.PlaceMapperItem((int)mapper, x, y, 0, 1, false, false, 1);
            }
        }
        private void CommitBuilding(int x, int y, bool inGameNotEditor = false)
        {
            lock (engineLock)
            {
                EngineInterface.PlaceMapperItem(87, x, y, 0, 1, inGameNotEditor, true, 0);
                EngineInterface.PlaceMapperItem(87, x, y, 0, 1, inGameNotEditor, false, 1);
            }
        }
        private void FindBarracks()
        {
            rangerBarracksId = ordinaryBarracksId = 0;
            lock (engineLock)
            {
                var buildings = GameBuildingManagerAPI.Instance.GetBuildingsAsSpan();
                for (int i = 0; i < buildings.Length; i++)
                    if (buildings[i].r_BuildingType == eStructs.STRUCT_BARRACKS_STONE && buildings[i].r_AliveState == AliveState.IsAlive)
                    { if (isRangerBarracks(i + 1)) rangerBarracksId = i + 1; else ordinaryBarracksId = i + 1; }
                if (ordinaryBarracksMvp)
                {
                    Require(rangerBarracksId == 0, "MVP fixture must not create a Ranger Barracks.");
                    rangerBarracksId = ordinaryBarracksId;
                }
            }
        }

        private void SelectOrdinaryBarracksNatively()
        {
            Require(ordinaryBarracksMvp && !MainViewModel.Instance.IsMapEditorMode &&
                !GamePlayerManagerAPI.Instance.IsInMapEditor(), "Native Barracks selection requires the disposable gameplay fixture.");
            lock (engineLock)
            {
                Require(GameBuildingManagerAPI.Instance.TryGetBuildingById(ordinaryBarracksId, out GameBuilding* building) &&
                    building != null && building->r_AliveState == AliveState.IsAlive &&
                    building->r_BuildingType == eStructs.STRUCT_BARRACKS_STONE && building->r_PlayerIdOwner == 1 &&
                    building->r_GlobalId == paidBarracksGlobal && !isRangerBarracks(ordinaryBarracksId),
                    "The exact ordinary Barracks is unavailable for native selection.");
                // Installed KeyManager.Update IL0518 is the actual Barracks select/open
                // hotkey route: SelectBuildingType(StoneBarracks=9, -1, 0). The separate
                // KeyFunctions.Barracks route centers the camera and need not select it.
                // This changes native selection; no managed view-model property is set.
                int result = EngineInterface.GameAction(global::Enums.GameActionCommand.SelectBuildingType,
                    (int)eStructs.STRUCT_BARRACKS_STONE, -1, 0);
                log.LogInfo("RANGER_RECRUIT_TEST native select/open Barracks command1047: exactFixture=" + ordinaryBarracksId +
                    "/" + paidBarracksGlobal + ", result=" + result + "; " + DescribeBarracksSelection());
            }
        }

        private string DescribeBarracksSelection() => "nativeSelected=" + GamePlayerManagerAPI.Instance.GetSelectedBuildingId() +
            ", managedSelected=" + RangerHudAdapter.SelectedBuildingId() + ", Show_HUD_Building=" + MainViewModel.Instance.Show_HUD_Building +
            ", " + DescribeMode();

        private void BeginFixedOrderCostCheck()
        {
            BarracksUiState state = hud.CaptureRecruitmentUiState();
            int maximum = 0;
            foreach (var entry in state.Entries)
            {
                originalRosterOrder.Add(entry.Key);
                if (entry.Implemented && entry.GoldCost > maximum) maximum = entry.GoldCost;
            }
            lock (engineLock)
            {
                originalSpearmanGold = GameUnitManagerAPI.Instance.GetUnitGoldCost(eChimps.CHIMP_TYPE_SPEARMAN);
                changedSpearmanGold = checked(maximum + 37);
                temporarySpearmanCostChanged = true;
                GameUnitManagerAPI.Instance.SetUnitGoldCost(eChimps.CHIMP_TYPE_SPEARMAN, changedSpearmanGold);
                Require(GameUnitManagerAPI.Instance.GetUnitGoldCost(eChimps.CHIMP_TYPE_SPEARMAN) == changedSpearmanGold,
                    "Could not set the temporary native Spearman test cost.");
            }
            hud.Update();
        }

        private void RestoreTemporarySpearmanCost()
        {
            if (!temporarySpearmanCostChanged) return;
            lock (engineLock)
            {
                GameUnitManagerAPI.Instance.SetUnitGoldCost(eChimps.CHIMP_TYPE_SPEARMAN, originalSpearmanGold);
                Require(GameUnitManagerAPI.Instance.GetUnitGoldCost(eChimps.CHIMP_TYPE_SPEARMAN) == originalSpearmanGold,
                    "Failed to restore the exact original native Spearman price.");
                temporarySpearmanCostChanged = false;
            }
            hud.Update();
        }

        private static bool SameRosterOrder(BarracksUiState state, List<string> expected)
        {
            if (state.Entries.Count != expected.Count) return false;
            for (int i = 0; i < expected.Count; i++) if (state.Entries[i].Key != expected[i]) return false;
            return true;
        }

        private void VerifyRangerRecruitmentHover()
        {
            const string archerKey = "native:archer";
            const string rangerKey = EuropeanBarracksCatalog.RangerKey;
            try
            {
                hud.HoverRecruitmentEntry(rangerKey, true);
                BarracksUiState ranger = hud.CaptureRecruitmentUiState();
                Require(ranger.RangerHoverActive && ranger.RangerHoverPortraitShown &&
                    ranger.RangerBowHighlighted && ranger.RangerSwordHighlighted,
                    "Ranger Barracks hover did not show its hover portrait and highlight both bow and sword requirements.");
                // GUI-11: the native name/cost popup, with the purchase's own configured gold.
                Require(ranger.TroopPopupVisible && ranger.TroopPopupName == "Ranger" &&
                    ranger.TroopPopupGold == " " + RangerBalancePolicy.GoldCost + "  " &&
                    ranger.TroopPopupGoods != null && ranger.TroopPopupGoods.Contains("bow") &&
                    ranger.TroopPopupGoods.Contains("sword") && ranger.TroopPopupGoods.Contains("peasant"),
                    "Ranger Barracks hover did not show the native name/cost popup with the configured cost: name=" +
                    ranger.TroopPopupName + ", gold=" + ranger.TroopPopupGold + ", goods=" + ranger.TroopPopupGoods);

                // Moving straight to an existing troop must release only the Ranger-owned
                // sword highlight while preserving the native Archer bow highlight.
                hud.HoverRecruitmentEntry(archerKey, true);
                BarracksUiState archer = hud.CaptureRecruitmentUiState();
                Require(!archer.RangerHoverActive && !archer.RangerHoverPortraitShown &&
                    archer.RangerBowHighlighted && !archer.RangerSwordHighlighted,
                    "Switching Ranger hover to Archer left a Ranger highlight behind or lost native Archer's bow highlight.");

                hud.HoverRecruitmentEntry(rangerKey, true);
                ranger = hud.CaptureRecruitmentUiState();
                Require(ranger.RangerHoverActive && ranger.RangerHoverPortraitShown &&
                    ranger.RangerBowHighlighted && ranger.RangerSwordHighlighted,
                    "Returning from native Archer hover did not restore the Ranger portrait and two weapon highlights.");

                hud.HoverRecruitmentEntry(rangerKey, false);
                BarracksUiState left = hud.CaptureRecruitmentUiState();
                Require(!left.RangerHoverActive && !left.RangerHoverPortraitShown &&
                    !left.RangerBowHighlighted && !left.RangerSwordHighlighted,
                    "Leaving Ranger hover retained its portrait or bow/sword equipment highlights.");
                Require(!left.TroopPopupVisible, "Leaving Ranger hover left the native name/cost popup visible.");
            }
            finally
            {
                hud.HoverRecruitmentEntry(archerKey, false);
                hud.HoverRecruitmentEntry(rangerKey, false);
            }
            log.LogInfo("RANGER_BARRACKS_HOVER_PASS: Ranger hover portrait, native name/cost popup (GUI-11) and both native bow/sword requirement highlights activate; Archer transition and Ranger leave clear stale highlights.");
        }

        /// <summary>
        /// GUI-07: every live card carries the per-card rally control, shown exactly when the
        /// adapter's availability rule allows it, with the harvested native art. Native and Ranger
        /// controls are centred above their portraits; Hobilar's sits at the card's right edge,
        /// clear of the full-height spear's visible pixels. Planned cards have no unit to rally.
        /// </summary>
        private static void VerifyCardRallyControl(BarracksEntryUiState entry)
        {
            if (entry.Kind == BarracksEntryKind.Planned || (entry.Kind == BarracksEntryKind.Hobilar && !entry.Implemented))
            {
                Require(!entry.RallyControl || !entry.RallyVisible, "A card with no unit shows a rally control: " + entry.Key);
                return;
            }
            if (!entry.Implemented) return;
            Require(entry.RallyControl, "GUI-07: live card has no per-card rally control: " + entry.Key);
            Require(entry.RallyVisible == entry.RallyUsable && entry.RallyEnabled == entry.RallyUsable,
                "GUI-07: rally control visibility disagrees with its availability rule: " + entry.Key +
                " usable=" + entry.RallyUsable + " visible=" + entry.RallyVisible + " enabled=" + entry.RallyEnabled);
            if (entry.Key == "native:archer" || entry.Kind == BarracksEntryKind.Ranger)
                Require(entry.RallyUsable, "GUI-07: the fixture allows Archers, yet this rally control is unusable: " + entry.Key);
            if (!entry.RallyUsable) return;
            Require(entry.RallyNativeArt && entry.RallyMeasured,
                "GUI-07: rally control lacks the native rally art/style or has no measured bounds: " + entry.Key);
            float rallyCentre = entry.RallyScreenX + entry.RallyScreenWidth / 2, cardCentre = entry.ScreenX + entry.ScreenWidth / 2;
            if (entry.Kind == BarracksEntryKind.Hobilar)
                Require(Math.Abs(entry.RallyScreenX + entry.RallyScreenWidth -
                    (entry.ScreenX + entry.ScreenWidth)) < 1f,
                    "GUI-07: Hobilar rally control is not right-aligned inside its card: " + entry.Key);
            else
                Require(Math.Abs(rallyCentre - cardCentre) < 1f,
                    "GUI-07: rally control is not centred over its card: " + entry.Key +
                    " rally=" + rallyCentre + " card=" + cardCentre);
            Require(entry.RallyScreenY >= entry.ScreenY - .5f &&
                entry.RallyScreenY + entry.RallyScreenHeight <= entry.ScreenY + entry.ScreenHeight + .5f &&
                (entry.Kind == BarracksEntryKind.Hobilar || !entry.PortraitMeasured ||
                    entry.RallyScreenY + entry.RallyScreenHeight <= entry.PortraitScreenTop + .5f),
                "GUI-07: rally control leaves its card or overlaps the portrait: " + entry.Key +
                " rally=" + entry.RallyScreenY + "+" + entry.RallyScreenHeight + " portraitTop=" + entry.PortraitScreenTop);
        }

        // Open tiles east of the fixture Barracks (placed at 415,385); none is the Barracks itself,
        // where native clears the flag to the training grounds instead.
        private const int RangerRallyX = 440, RangerRallyY = 400, ArcherRallyX = 443, ArcherRallyY = 403,
            HobilarRallyX = 446, HobilarRallyY = 406;

        /// <summary>Puts every flag the rally stages touched back as found and leaves the cursor,
        /// so the recruitment stages still route recruits to the training grounds.</summary>
        private void RestoreRallyFixtureState()
        {
            if (!rallyStateCaptured || recruitment?.VariantRally == null || !recruitment.VariantRally.Active) return;
            rallyStateCaptured = false;
            recruitment.VariantRally.RestoreCarrierFlag(1, 0, archerFlagBefore);
            recruitment.VariantRally.RestoreCarrierFlag(1, 6, knightFlagBefore);
            recruitment.VariantRally.RestoreVariantFlag(UnitVariants.Find(EuropeanBarracksCatalog.RangerKey), 1, rangerFlagX, rangerFlagY);
            recruitment.VariantRally.RestoreVariantFlag(UnitVariants.Find(EuropeanBarracksCatalog.HobilarKey), 1, hobilarFlagX, hobilarFlagY);
            if (MainControls.instance != null && MainControls.instance.CurrentAction == 5) MainControls.instance.StopAllPlacement();
        }

        private static int PackRally(int x, int y) => (x & 0xFFFF) | ((y & 0xFFFF) << 16);
        private static string RallyText(int flag) => (flag & 0xFFFF) + "," + ((flag >> 16) & 0xFFFF);

        /// <summary>GUI-07/RALLY-01: press a card's rally control and drop the flag on a tile with
        /// the same in-game mapper calls EditorDirector makes for a click (preview, then commit).</summary>
        private void PressCardRallyAndPlace(string key, int x, int y, string expectedVariant)
        {
            Require(hud.TryPressCardRally(key), "GUI-07: the " + key + " card's rally control could not be pressed.");
            Require(MainControls.instance.CurrentAction == 5 && MainControls.instance.CurrentSubAction > 0,
                "GUI-07: pressing the " + key + " rally control did not arm the native flag cursor.");
            Require(hud.ArmedRallyVariantKey == expectedVariant, "RALLY-01: the " + key + " rally armed variant '" +
                hud.ArmedRallyVariantKey + "', expected '" + (expectedVariant ?? "none (native)") + "'.");
            int mapper = MainControls.instance.CurrentSubAction;
            lock (engineLock)
            {
                EngineInterface.PlaceMapperItem(mapper, x, y, 0, 1, true, true, 0);
                EngineInterface.PlaceMapperItem(mapper, x, y, 0, 1, true, false, 1);
            }
            EditorDirector.instance.clearMouseStateForEngine();
            rallyCheckDeadline = UnityEngine.Time.realtimeSinceStartup + 15;
            log.LogInfo("RANGER_BARRACKS_RALLY pressed " + key + " rally control; mapper=" + mapper + ", flag queued at " + x + "," + y);
        }

        private bool VariantFlagAt(string key, int x, int y)
        {
            UnitVariant variant = UnitVariants.Find(key);
            return recruitment.VariantRally.TryGetFlag(variant, 1, out short fx, out short fy) && fx == x && fy == y;
        }

        private void VerifyExpandedBarracksUi()
        {
            BarracksUiState state = hud.CaptureRecruitmentUiState();
            Require(state.Attached && state.ExpandedVisible && state.SelectedBuildingId == ordinaryBarracksId,
                "Expanded roster is not visible on the selected ordinary Barracks.");
            Require(GamePlayerManagerAPI.Instance.GetSelectedBuildingId() == ordinaryBarracksId && !isRangerBarracks(ordinaryBarracksId),
                "Expanded roster selection does not agree with the native ordinary building identity.");
            // Seven natives + Ranger, plus the Hobilar card once its typed route is live (0.8.12+);
            // a Hobilar that is not live counts among the planned entries instead.
            int liveHobilarCards = 0;
            foreach (BarracksEntryUiState entry in state.Entries)
                if (entry.Kind == BarracksEntryKind.Hobilar && entry.Implemented) liveHobilarCards++;
            Require(state.Capacity == 14 && state.NamedEntries == 14 && state.ImplementedEntries == 8 + liveHobilarCards &&
                state.PlannedEntries == 6 - liveHobilarCards && state.ReservedEntries == 0,
                $"Expanded roster capacity/content mismatch (implemented={state.ImplementedEntries}, planned={state.PlannedEntries}, liveHobilar={liveHobilarCards}).");
            Require(state.NativeRecruitControls == 7 && state.NativeRallyControls == 7 && state.RangerPortraitLoaded &&
                state.RangerFullBodyIconLoaded && state.RangerHoverIconLoaded &&
                !state.RangerBarracksBuildCardVisible, "Native controls, Ranger portrait or retired build card mismatch.");
            Require(state.NativeControlsSuppressed && state.NativeFrameRetained && state.NativeFrameSourceSwapped,
                "Expanded roster did not retain the native frame with its expanded native artwork and selectively suppress recruitment controls.");
            Require(state.InsideNativeBarracksPanel && state.NativePanelVisible && state.LayoutMeasured && state.BoundsInsideNativePanel &&
                state.HostWidth > 0 && state.HostHeight > 0 && state.RootWidth > 0 && state.RootHeight > 0,
                "Expanded roster is not measured inside the actual native Barracks container: host=" + state.HostName +
                ", inside=" + state.InsideNativeBarracksPanel + ", measured=" + state.LayoutMeasured +
                ", contained=" + state.BoundsInsideNativePanel + ", hostSize=" + state.HostWidth + "x" + state.HostHeight +
                ", rootSize=" + state.RootWidth + "x" + state.RootHeight);
            Require(state.Entries.Count == 14, "Actual roster does not contain exactly14 ordered cards.");
            string[] expectedKeys =
            {
                "planned:conscript", "native:spearman", "native:archer", "native:crossbowman",
                "native:maceman", "planned:men-at-arms", "native:pikeman", EuropeanBarracksCatalog.HobilarKey,
                EuropeanBarracksCatalog.RangerKey, "native:swordsman", "planned:sergeant-at-arms",
                "native:knight", "planned:templar", "planned:champion"
            };
            string[] expectedNames =
            {
                "Conscript", "Spearman", "Archer", "Crossbowman", "Maceman", "Man-at-Arms",
                "Pikeman", "Hobilar", "Ranger", "Swordsman", "Sergeant-at-Arms", "Knight",
                "Templar Knight", "Knight Champion"
            };
            float nativePortraitBottom = float.NaN;
            var nativePortraitSources = new Dictionary<string, (int Width, int Height)>
            {
                ["native:archer"] = (106, 239), ["native:spearman"] = (127, 209),
                ["native:maceman"] = (112, 222), ["native:crossbowman"] = (120, 188),
                ["native:pikeman"] = (87, 236), ["native:swordsman"] = (107, 201),
                ["native:knight"] = (133, 220),
            };
            var positions = new Dictionary<string, int>();
            for (int i = 0; i < state.Entries.Count; i++)
            {
                BarracksEntryUiState entry = state.Entries[i];
                Require(entry.Key == expectedKeys[i] && entry.Name == expectedNames[i],
                    "Roster card differs from the requested fixed slot " + (i + 1) + ": " +
                    entry.Key + "/" + entry.Name);
                Require(!entry.ProvisionalOrder,
                    "Fixed roster card still reports provisional order: " + entry.Key);
                Require(entry.Position == i && entry.Visible && entry.Measured && entry.InsideNativePanel &&
                    entry.Width > 0 && entry.Height > 0 && !positions.ContainsKey(entry.Key),
                    "Roster card position/visibility/actual native bounds failed: " + entry.Key + ", position=" + entry.Position);
                positions.Add(entry.Key, i);
                Require(entry.Y + entry.Height <= 143,
                    "Roster card overlaps the native equipment/count strip: " + entry.Key);
                if (i > 0)
                {
                    var previous = state.Entries[i - 1];
                    Require(Math.Abs(entry.ScreenY - previous.ScreenY) < 1 && entry.ScreenX >= previous.ScreenX + previous.ScreenWidth - .5,
                        "Actual card bounds do not follow the nonoverlapping single native row: " + previous.Key + " -> " + entry.Key);
                }
                VerifyCardRallyControl(entry);
                if (!entry.Implemented)
                {
                    Require(entry.GoldCost == -1 && entry.EquipmentRequirementCount == -1,
                        "Future card presents a fictional price: " + entry.Key);
                    continue;
                }
                Require(entry.PortraitMeasured && entry.PortraitWidth > 0 && entry.PortraitHeight > 0,
                    "Implemented portrait has no measured Noesis bounds: " + entry.Key);
                if (nativePortraitSources.TryGetValue(entry.Key, out var nativeSource))
                {
                    const float commonScale = 34f / 133f;
                    // Noesis snaps layout sizes to integer logical pixels.
                    Require(Math.Abs(entry.PortraitWidth - nativeSource.Width * commonScale) < .75f &&
                        Math.Abs(entry.PortraitHeight - nativeSource.Height * commonScale) < .75f,
                        "Native portrait lost its shared source-pixel scale: " + entry.Key +
                        ", measured=" + entry.PortraitWidth + "x" + entry.PortraitHeight);
                    if (!float.IsNaN(nativePortraitBottom))
                        Require(Math.Abs(entry.PortraitScreenBottom - nativePortraitBottom) < 1f,
                            "Native portrait feet no longer share one baseline: " + entry.Key);
                    nativePortraitBottom = entry.PortraitScreenBottom;
                }
                else if (entry.Kind == BarracksEntryKind.Ranger)
                {
                    // GUI-02: sized by body height against the native Archer (39.4 at the shared
                    // scale), not the old hand-set 31x58 which put the Ranger's body at 47.7 -
                    // taller than every native card. See EuropeanBarracksCatalog.PortraitDimensions.
                    // GUI-06 lifts the Ranger off the shared baseline on purpose, because it is
                    // shorter than every native card and otherwise hugs the bottom of its arch.
                    // The lift is authored in LOGICAL px but the foot lines are SCREEN px, so
                    // convert with this portrait's own screen/logical ratio - the HUD scales with
                    // resolution (about 2.2x at 4K), and hardcoding either unit is wrong.
                    float hudScale = entry.PortraitHeight > 0.01f
                        ? entry.PortraitScreenHeight / entry.PortraitHeight : 1f;
                    float expectedLift = EuropeanBarracksCatalog.RangerFootLift * hudScale;
                    float actualLift = nativePortraitBottom - entry.PortraitScreenBottom;
                    Require(Math.Abs(entry.PortraitWidth - 25.8f) < .75f &&
                        Math.Abs(entry.PortraitHeight - 47.9f) < .75f &&
                        Math.Abs(actualLift - expectedLift) < Math.Max(1f, hudScale),
                        "Ranger portrait lost its size or its intended lift off the native foot line: measured=" +
                        entry.PortraitWidth + "x" + entry.PortraitHeight +
                        ", foot=" + entry.PortraitScreenBottom +
                        ", nativeFoot=" + nativePortraitBottom +
                        ", lift=" + actualLift + " expected=" + expectedLift +
                        " (logical " + EuropeanBarracksCatalog.RangerFootLift +
                        " x hudScale " + hudScale + ").");
                }
                else if (entry.Kind == BarracksEntryKind.Hobilar)
                {
                    const float hobilarHeight = 300f * 34f / 133f;
                    Require(Math.Abs(entry.PortraitWidth - 34f) < .75f &&
                        Math.Abs(entry.PortraitHeight - hobilarHeight) < .75f,
                        "Hobilar's full-spear icon lost its intended 34x76.7 card size: measured=" +
                        entry.PortraitWidth + "x" + entry.PortraitHeight);
                }
                int actualGold;
                UnitGoodCosts actualGoods;
                lock (engineLock)
                {
                    if (entry.Kind == BarracksEntryKind.Ranger)
                    { actualGold = RangerBalancePolicy.GoldCost; actualGoods = RangerBalancePolicy.RecruitmentGoods; }
                    else if (entry.Kind == BarracksEntryKind.Hobilar)
                    {
                        // A live Hobilar card prices from its typed route (UNIT-05f), not the Knight row.
                        Require(hud.TryGetHobilarPrice(out actualGold, out actualGoods),
                            "Live Hobilar card without a typed price route: " + entry.Key);
                    }
                    else
                    {
                        eChimps type = (eChimps)(int)MainViewModel.Instance.getChimpEnum(entry.NativeCommand);
                        actualGold = GameUnitManagerAPI.Instance.GetUnitGoldCost(type);
                        actualGoods = GameUnitManagerAPI.Instance.GetUnitGoodCosts(type);
                    }
                }
                int equipment = 0;
                foreach (var good in new[] { actualGoods.cost1, actualGoods.cost2, actualGoods.cost3, actualGoods.cost4 })
                    if (good != eGoods32.STORED_NULL) equipment++;
                Require(entry.GoldCost == actualGold && entry.EquipmentRequirementCount == equipment,
                    "Roster price readback differs from the live native/Ranger policy: " + entry.Key);
            }
            Require(liveHobilarCards == 0 || state.HobilarIconLoaded,
                "Live Hobilar card did not load its normal and hover portraits.");
            State before = ReadState();
            foreach (var entry in state.Entries)
                if (!entry.Implemented)
                    Require(!entry.Enabled && !hud.TryActivateRecruitmentEntry(entry.Key), "Future unit placeholder dispatched: " + entry.Key);
            State after = ReadState();
            Require(before.Gold == after.Gold && before.Peasants.SetEquals(after.Peasants) &&
                before.Rangers.SetEquals(after.Rangers) && before.Archers.SetEquals(after.Archers), "UI placeholder checks changed recruitment state.");
            foreach (var good in before.Goods) Require(after.Goods[good.Key] == good.Value, "Placeholder consumed equipment.");
            hud.SetExpandedRecruitment(false);
            BarracksUiState standard = hud.CaptureRecruitmentUiState();
            Require(standard.StandardVisible && standard.NativeChildrenRestored && standard.NativeFrameRetained && !standard.NativeFrameSourceSwapped,
                "Original Standard panel or its exact native control properties were not restored.");
            hud.SetExpandedRecruitment(true);
            Require(hud.CaptureRecruitmentUiState().ExpandedVisible, "Expanded panel did not return.");
            File.WriteAllText(fixturePath + ".hud.json", System.Text.Json.JsonSerializer.Serialize(state,
                new System.Text.Json.JsonSerializerOptions { IncludeFields = true, WriteIndented = true }));
            log.LogInfo("RANGER_BARRACKS_UI_PASS: ordinary building selected through native command1047;14slots in the requested fixed order/14named/" + state.ImplementedEntries + "implemented/" + state.PlannedEntries + "planned; all7native portraits measured at one source-pixel scale and shared foot baseline; card positions are nonoverlapping inside native container; all7native controls+rallies retained; planned slots cannot buy; Standard/Expanded switch is side-effect-free. Visual appearance still requires framebuffer inspection.");
        }
        private State ReadState()
        {
            var state = new State();
            lock (engineLock)
            {
                state.Gold = GamePlayerManagerAPI.Instance.GetPlayerGold(1);
                foreach (var good in goodsCost) state.Goods[good.Key] = GamePlayerManagerAPI.Instance.GetGoodAmount(1, good.Key);
                var units = GameUnitManagerAPI.Instance.GetUnitsAsSpan();
                for (int i = 0; i < units.Length; i++)
                {
                    var unit = units[i];
                    if (unit.r_AliveState != AliveState.IsAlive || unit.r_ControllableForPlayerId != 1) continue;
                    if (unit.r_UnitChimp == eChimps.CHIMP_TYPE_PEASANT) state.Peasants.Add(unit.r_GlobalId);
                    if (unit.r_UnitChimp == eChimps.CHIMP_TYPE_ARCHER)
                        (isRanger(i + 1) ? state.Rangers : state.Archers).Add(unit.r_GlobalId);
                }
            }
            return state;
        }
        private void CheckCharge(State before, State after, bool rangerPurchase = false)
        {
            int expectedGold = rangerPurchase ? RangerBalancePolicy.GoldCost : goldCost;
            Require(before.Gold - after.Gold == expectedGold, "Incorrect gold delta: " + before.Gold + " -> " + after.Gold + "; expected=" + expectedGold);
            foreach (var good in goodsCost)
            {
                int expected = rangerPurchase ? (rangerGoodsCost.TryGetValue(good.Key, out int count) ? count : 0) : good.Value;
                Require(before.Goods[good.Key] - after.Goods[good.Key] == expected, "Incorrect charge for " + good.Key + "; expected=" + expected);
            }
            VerifyOrdinaryRecruitmentPolicyUnchanged();
        }
        private void OnRallySelected(int unitGlobal, int buildingGlobal, int x, int y)
        {
            lock (engineLock)
                rallyRoutes[unchecked((uint)unitGlobal)] = new RallyRoute { BuildingGlobal = unchecked((uint)buildingGlobal), X = x, Y = y };
        }
        private bool HasArrivedAtLinkedGrounds(HashSet<uint> unitGlobals, int barracksId, bool requireCustomEvent)
        {
            lock (engineLock)
            {
                Require(GameBuildingManagerAPI.Instance.TryGetBuildingById(barracksId, out GameBuilding* selected) &&
                    selected != null && selected->r_AliveState == AliveState.IsAlive && selected->r_BuildingType == eStructs.STRUCT_BARRACKS_STONE,
                    "Selected barracks disappeared before rally verification.");
                var grounds = new List<Ground>();
                var buildings = GameBuildingManagerAPI.Instance.GetBuildingsAsSpan();
                for (int i = 0; i < buildings.Length; i++)
                {
                    int type = (int)buildings[i].r_BuildingType;
                    if (type < 56 || type > 58 || buildings[i].r_AliveState != AliveState.IsAlive || buildings[i].r_PlayerIdOwner != 1) continue;
                    if (!GameBuildingManagerAPI.Instance.TryGetBuildingById(i + 1, out GameBuilding* ground) || ground == null) continue;
                    // Audited native prefab RVA 0x72E10 writes the exact main-building slot here.
                    // C0880 generates native formation offsets 0..4 within each linked ground.
                    if (*(ushort*)((byte*)ground + 0x192) == barracksId)
                        grounds.Add(new Ground { Id = i + 1, X = ground->r_TilePositionXBegin, Y = ground->r_TilePositionYBegin });
                }
                Require(grounds.Count == 3, "Barracks " + barracksId + " has " + grounds.Count + " exact parent-linked training grounds; expected3.");
                foreach (uint unitGlobal in unitGlobals)
                {
                    RallyRoute route = null;
                    if (requireCustomEvent)
                    {
                        // The type changes before native fade-in finishes. Its Archer FSM
                        // requests the rally afterward, so await that event within the test's
                        // existing deadline instead of treating this normal interval as failure.
                        if (!rallyRoutes.TryGetValue(unitGlobal, out route)) return false;
                        Require(route.BuildingGlobal == selected->r_GlobalId, "Ranger rally used another barracks identity.");
                        Require(grounds.Exists(g => g.Contains(route.X, route.Y)), "Native Ranger rally lies outside its exact parent-linked grounds.");
                    }
                    GameUnit* recruit = null;
                    var units = GameUnitManagerAPI.Instance.GetUnitsAsSpan();
                    for (int i = 0; i < units.Length; i++)
                        if (units[i].r_GlobalId == unitGlobal && GameUnitManagerAPI.Instance.TryGetUnitById(i + 1, out recruit)) break;
                    Require(recruit != null && recruit->r_GlobalId == unitGlobal && recruit->r_AliveState == AliveState.IsAlive && recruit->r_UnitChimp == eChimps.CHIMP_TYPE_ARCHER,
                        "Purchased recruit disappeared while travelling: " + unitGlobal);
                    int goalX = recruit->r_TargetTilePositionX2, goalY = recruit->r_TargetTilePositionY2;
                    if (route != null) Require(goalX == route.X && goalY == route.Y, "Ranger path request differs from exact native rally selection.");
                    int tileX = recruit->r_CurrentTilePositionX, tileY = recruit->r_CurrentTilePositionY;
                    if (!grounds.Exists(g => g.Contains(goalX, goalY)) || !grounds.Exists(g => g.Contains(tileX, tileY))) return false;
                    log.LogInfo("RANGER_RECRUIT_TEST exact ground arrival verified: unitGlobal=" + unitGlobal + ", barracksGlobal=" + selected->r_GlobalId +
                        ", goal=" + goalX + "," + goalY + ", actual=" + tileX + "," + tileY);
                }
                return true;
            }
        }
        private bool TryResources(out GamePlayerResources* resources) => GamePlayerManagerAPI.Instance.TryGetPlayerResourcesById(1, out resources);
        private string Describe()
        {
            lock (engineLock)
            {
                if (!TryResources(out var resource)) return "player resources unavailable";
                var details = new StringBuilder("readyPeasants=" + resource->r_ReadyPeasants + ", keep=" + resource->r_KeepId + ", armoury=" + resource->r_FirstArmouryId +
                    ", rangerBarracks=" + rangerBarracksId + ", ordinaryBarracks=" + ordinaryBarracksId + ", state=" + ReadState() + ", " + DescribeMode());
                if (Director.instance != null)
                    details.Append(", simTicks=").Append(Director.instance.getSimTickCount()).Append(", paused=").Append(Director.instance.Paused);
                if (GameData.Instance.lastGameState != null)
                    details.Append(", nativePaused=").Append(GameData.Instance.lastGameState.game_paused)
                        .Append(", editorPaused=").Append(GameData.Instance.lastGameState.editor_time_paused);
                var units = GameUnitManagerAPI.Instance.GetUnitsAsSpan();
                int reported = 0;
                for (int i = 0; i < units.Length && reported < 16; i++)
                {
                    var unit = units[i];
                    if (unit.r_GlobalId == 0 || unit.r_ControllableForPlayerId != 1) continue;
                    reported++;
                    details.Append("; unit=").Append(i + 1).Append('/').Append(unit.r_GlobalId)
                        .Append(" type=").Append((int)unit.r_UnitChimp).Append(" alive=").Append((int)unit.r_AliveState)
                        .Append(" ai=").Append(unit.r_AIState).Append(" counter=").Append(unit.r_TimeSinceDeathTicker)
                        .Append(" transform=").Append((int)unit.r_TransformIntoUnitOfType)
                        .Append(" tile=").Append(unit.r_CurrentTilePositionX).Append(',').Append(unit.r_CurrentTilePositionY)
                        .Append(" target=").Append(unit.r_TargetTilePositionX).Append(',').Append(unit.r_TargetTilePositionY)
                        .Append(" goal=").Append(unit.r_TargetTilePositionX2).Append(',').Append(unit.r_TargetTilePositionY2)
                        .Append(" linked=").Append(unit.r_LinkedProductionBuildingId);
                    if (unit.r_TransformIntoUnitOfType == eChimps.CHIMP_TYPE_ARCHER || (unit.r_UnitChimp == eChimps.CHIMP_TYPE_PEASANT && unit.r_AIState == 110))
                    {
                        byte* raw = (byte*)&unit;
                        details.Append(" fade=").Append(raw[0x32A]).Append('/').Append((sbyte)raw[0x32B])
                            .Append(" recruitFlag=").Append(*(ushort*)(raw + 0x36E))
                            .Append(" health=").Append(unit.r_CurrentHealth).Append('/').Append(unit.r_MaxHealth);
                        var tiles = GameTileManagerAPI.Instance;
                        int tileId = (int)unit.r_CurrentPositionTileId;
                        var path = tiles.TileManager.PathConnectionGrid;
                        if (tileId >= 0 && tileId < path.Length)
                            details.Append(" tileId=").Append(tileId).Append(" tileFlags=0x")
                                .Append(((uint)tiles.GetTilePropertyFlag(tileId)).ToString("X8"))
                                .Append(" pathComponent=").Append(path[tileId])
                                .Append(" tileBuilding=").Append(tiles.GetTileBuildingId(tileId));
                    }
                }
                return details.ToString();
            }
        }
        private string DescribeMode()
        {
            var state = GameData.Instance.lastGameState;
            return "nativeEditor=" + GamePlayerManagerAPI.Instance.IsInMapEditor() + ", gameType=" + GameData.Instance.game_type +
                (state == null ? ", appMode=unavailable" : ", appMode=" + state.app_mode + ", appSubMode=" + state.app_sub_mode + ", forceAppMode=" + state.force_app_mode);
        }
        private void LogWaiting(float now, string operation)
        {
            if (now < nextDiagnostic) return;
            log.LogInfo("RANGER_RECRUIT_TEST waiting for " + operation + ": " + Describe());
            nextDiagnostic = now + 10;
        }
        private static bool AllWerePeasants(HashSet<uint> units, HashSet<uint> peasants)
        { foreach (uint unit in units) if (!peasants.Contains(unit)) return false; return true; }
        private void Advance(int next, float wait) { stage = next; nextStep = UnityEngine.Time.realtimeSinceStartup + wait; }
        private static void Require(bool condition, string details) { if (!condition) throw new InvalidOperationException(details); }
        private void Finish(bool success, string details)
        {
            if (done) return; done = true;
            try { RestoreTemporarySpearmanCost(); }
            catch (Exception ex)
            {
                success = false;
                details += "; failed to restore temporary recruitment price: " + ex.Message;
                log.LogError("RANGER_RECRUIT_TEST price cleanup failed: " + ex);
            }
            lock (engineLock) { swordsmanDamageAudit?.Dispose(); swordsmanDamageAudit = null; }
            if (recruitment != null) recruitment.RallyDestinationSelected -= OnRallySelected;
            log.LogInfo("RANGER_RECRUIT_TEST_" + (success ? "PASS: " : "FAIL: ") + details);
            complete(success, details);
        }
        private sealed class State
        {
            public int Gold;
            public readonly Dictionary<eGoods, int> Goods = new Dictionary<eGoods, int>();
            public readonly HashSet<uint> Peasants = new HashSet<uint>(), Rangers = new HashSet<uint>(), Archers = new HashSet<uint>();
            public override string ToString() => "gold=" + Gold + ", peasants=" + Peasants.Count + ", rangers=" + Rangers.Count + ", archers=" + Archers.Count;
        }
        private sealed class RallyRoute { public uint BuildingGlobal; public int X, Y; }
        private sealed class BuildingSnapshot
        {
            public readonly Dictionary<uint, int> Slots = new Dictionary<uint, int>();
            public readonly HashSet<uint> Custom = new HashSet<uint>(), Ordinary = new HashSet<uint>();
        }
        private sealed class Ground
        {
            public int Id, X, Y;
            public bool Contains(int x, int y) => x >= X && x <= X + 4 && y >= Y && y <= Y + 4;
        }
    }
}
