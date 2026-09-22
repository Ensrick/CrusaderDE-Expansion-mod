using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using BepInEx.Logging;
using CrusaderDE;
using Noesis;
using RangerPrototype;
using SHCDESE.API;
using SHCDESE.Interop;
using SHCDESE.Interop.Enums;

namespace RangerEditorUiQA
{
    /// <summary>Only creates a new disposable editor map in an explicitly owned batch process.</summary>
    internal sealed unsafe class EditorUiTest
    {
        private readonly ManualLogSource log;
        private readonly RangerPrototype.Plugin baseline;
        private readonly Plugin overlay;
        private readonly object stockReadiness, engineLock;
        private readonly MethodInfo readyMethod, isRanger;
        private readonly string resultPath;
        private readonly float deadline;
        private int stage;
        private float nextStep;
        private bool done;
        private readonly List<string> evidence = new List<string>();

        internal EditorUiTest(ManualLogSource log, RangerPrototype.Plugin baseline, Plugin overlay)
        {
            this.log = log; this.baseline = baseline; this.overlay = overlay;
            var args = Environment.GetCommandLineArgs();
            int result = Array.IndexOf(args, "-ranger-smoke-result");
            if (result < 0 || result + 1 >= args.Length) throw new InvalidOperationException("Missing batch result path.");
            resultPath = args[result + 1];
            var stockType = typeof(RangerHudAdapter).Assembly.GetType("RangerPrototype.HeadlessStockSpriteReadiness", true);
            stockReadiness = Activator.CreateInstance(stockType, Plugin.Fields, null, new object[] { log, "editor-ui-only" }, null);
            readyMethod = stockType.GetMethod("Ready", Plugin.Fields);
            isRanger = typeof(RangerPrototype.Plugin).GetMethod("IsRanger", Plugin.Fields);
            engineLock = typeof(EngineInterface).GetField("threadLock", BindingFlags.Static | BindingFlags.NonPublic).GetValue(null);
            deadline = UnityEngine.Time.realtimeSinceStartup + 100;
        }

        internal void Tick()
        {
            if (done) return;
            try
            {
                float now = UnityEngine.Time.realtimeSinceStartup;
                if (now > deadline) throw new TimeoutException("Editor UI test stage " + stage);
                if (now < nextStep) return;
                if (!(bool)typeof(RangerPrototype.Plugin).GetField("initialized", Plugin.Fields).GetValue(baseline)) return;
                var hud = (RangerHudAdapter)typeof(RangerPrototype.Plugin).GetField("hud", Plugin.Fields).GetValue(baseline);
                var vm = MainViewModel.Instance;
                switch (stage)
                {
                    case 0:
                        if (vm == null || !MainViewModel.viewModelLoaded || vm.HUDmain == null || vm.HUDBuildingPanel == null ||
                            vm.IngameUI == null || Director.instance == null || EditorDirector.instance == null || GameMap.instance == null) return;
                        if (!(bool)readyMethod.Invoke(stockReadiness, null)) return;
                        Require(!Director.instance.SimRunning, "Refusing an existing running map.");
                        Director.instance.SetWaitCursor();
                        vm.InitNewScene(global::Enums.SceneIDS.MapEditor);
                        EditorDirector.instance.createNewMap(160, global::Enums.GameModes.BUILD, false, false);
                        stage = 1; nextStep = now + 1; break;
                    case 1:
                        if (!vm.IsMapEditorMode || !Director.instance.SimRunning) return;
                        vm.HUDmain.METoggleToBuildings(null, null);
                        vm.HUDmain.NewBuildScreenMETroops(null, null);
                        hud.Update();
                        Check(hud, true, "Units");
                        // Exercise the UI restoration branch without loading or altering a gameplay map.
                        // This flag is restored in the same Unity call, even on assertion failure.
                        try
                        {
                            vm.IsMapEditorMode = false;
                            overlay.ApplyEditorUi(hud);
                            var originalCard = Plugin.Read<Button>(hud, "_unitButton");
                            var originalPanel = Plugin.Read<Grid>(hud, "_customPanel");
                            Require(originalCard.Width == 144 && originalCard.Height == 60 && originalPanel.Height == 76,
                                "Leaving editor failed to restore accepted UI dimensions.");
                            Require(((ScrollViewer)originalPanel.Children[0]).HorizontalScrollBarVisibility == ScrollBarVisibility.Auto,
                                "Leaving editor failed to restore the existing scrollbar policy.");
                            evidence.Add("Original non-editor card geometry and scroll policy restored.");
                        }
                        finally { vm.IsMapEditorMode = true; hud.Update(); }
                        Require(!hud.BeginRangerBarracksPlacement(), "Editor still accepts the custom building command.");
                        Require(hud.BeginRangerUnitPlacement(), "Ranger placement did not arm on Units.");
                        vm.HUDmain.NewBuildScreenMilitaryBuildings(null, null);
                        hud.Update(); Check(hud, false, "Military Buildings");
                        Require(Plugin.Read<int>(hud, "_armedMapper") == 0, "Changing tab retained custom Ranger placement.");
                        Require(!hud.BeginRangerUnitPlacement(), "Ranger placement armed on Buildings.");
                        vm.HUDmain.METoggleToTerrain(null, null);
                        hud.Update(); Check(hud, false, "Terrain");
                        Require(!hud.BeginRangerUnitPlacement(), "Ranger placement armed on Terrain.");
                        vm.HUDmain.METoggleToBuildings(null, null);
                        vm.HUDmain.NewBuildScreenMETroops(null, null);
                        hud.Update(); Check(hud, true, "Units again");
                        Require(CountCarriers().Count == 0, "New fixture unexpectedly has archers.");
                        Require(hud.BeginRangerUnitPlacement(), "Ranger failed to re-arm.");
                        Place(270, 385, 420, 3);
                        EditorDirector.instance.placeBuildingInteraction(global::Enums.eMappers.MAPPER_PEOPLE_ARCHERS);
                        Place(270, 415, 420, 3);
                        vm.HUDmain.NewBuildScreenMilitaryBuildings(null, null);
                        hud.Update();
                        EditorDirector.instance.placeBuildingInteraction(global::Enums.eMappers.MAPPER_BARRACKS_STONE);
                        Place(87, 415, 385, 1);
                        MainControls.instance.StopAllPlacement();
                        stage = 2; nextStep = now + 2; break;
                    case 2:
                        var carriers = CountCarriers();
                        Require(carriers.Count == 2 && carriers.ContainsValue(true) && carriers.ContainsValue(false), "Expected one Ranger and one ordinary Archer.");
                        int barracks = 0;
                        lock (engineLock)
                        {
                            var buildings = GameBuildingManagerAPI.Instance.GetBuildingsAsSpan();
                            for (int i = 0; i < buildings.Length; i++)
                                if (buildings[i].r_BuildingType == eStructs.STRUCT_BARRACKS_STONE && buildings[i].r_AliveState == AliveState.IsAlive) barracks++;
                        }
                        Require(barracks == 1, "Ordinary Barracks placement changed.");
                        vm.HUDmain.NewBuildScreenMETroops(null, null); hud.Update();
                        Check(hud, true, "After placement");
                        foreach (var pair in carriers) evidence.Add("Placed unit global=" + pair.Key + ", Ranger=" + pair.Value);
                        evidence.Add("Ordinary Barracks remained available; no custom building created.");
                        Finish(true, string.Join("; ", evidence)); break;
                }
            }
            catch (Exception ex) { Finish(false, "stage=" + stage + "; " + ex); }
        }

        private void Check(RangerHudAdapter hud, bool visible, string tab)
        {
            var panel = Plugin.Read<Grid>(hud, "_customPanel");
            var toggle = Plugin.Read<Button>(hud, "_customToggle");
            var unit = Plugin.Read<Button>(hud, "_unitButton");
            var building = Plugin.Read<Button>(hud, "_buildButton");
            Require((panel.Visibility == Visibility.Visible) == visible && (toggle.Visibility == Visibility.Visible) == visible, "Popup visibility mismatch on " + tab);
            Require(unit.IsEnabled == visible && building.Visibility == Visibility.Collapsed && !building.IsEnabled, "Editor card availability mismatch on " + tab);
            Require(panel.Width == 64 && panel.Height == 65 && unit.Width == 56 && unit.Height == 57 && toggle.Width == 76 && toggle.Height == 20, "Popup has incorrect dimensions.");
            evidence.Add(tab + ": popup=" + visible + ", 64x65, Ranger card=56x57, custom building hidden/disabled");
        }

        private Dictionary<uint, bool> CountCarriers()
        {
            var result = new Dictionary<uint, bool>();
            lock (engineLock)
            {
                var units = GameUnitManagerAPI.Instance.GetUnitsAsSpan();
                for (int i = 0; i < units.Length; i++)
                    if (units[i].r_UnitChimp == eChimps.CHIMP_TYPE_ARCHER && units[i].r_AliveState == AliveState.IsAlive)
                        result.Add(units[i].r_GlobalId, (bool)isRanger.Invoke(baseline, new object[] { i + 1 }));
            }
            return result;
        }
        private void Place(int mapper, int x, int y, int mouse)
        {
            lock (engineLock)
            {
                EngineInterface.PlaceMapperItem(mapper, x, y, 0, 1, false, true, 0);
                EngineInterface.PlaceMapperItem(mapper, x, y, 0, 1, false, false, mouse);
            }
        }
        private static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); }
        private void Finish(bool pass, string details)
        {
            done = true;
            log.LogInfo("RANGER_EDITOR_UI_QA " + (pass ? "PASS: " : "FAIL: ") + details);
            string json = System.Text.Json.JsonSerializer.Serialize(new { pass, batchMode = UnityEngine.Application.isBatchMode, scope = "isolated-editor-ui", details });
            File.WriteAllText(resultPath + ".tmp", json); File.Move(resultPath + ".tmp", resultPath);
            UnityEngine.Application.Quit();
        }
    }
}
