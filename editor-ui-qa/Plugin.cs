using System;
using System.IO;
using System.Reflection;
using System.Security.Cryptography;
using BepInEx;
using BepInEx.Bootstrap;
using CrusaderDE;
using MonoMod.RuntimeDetour;
using Noesis;
using RangerPrototype;

namespace RangerEditorUiQA
{
    /// <summary>Temporary, removable UI-only QA layer over the exact accepted Ranger build.
    /// It will be retired when the expanded Barracks build is accepted.</summary>
    [BepInPlugin("RangerEditorUiQA", "Ranger - Compact Editor UI QA", "0.1.0")]
    [BepInDependency("RangerPrototype")]
    public sealed class Plugin : BaseUnityPlugin
    {
        internal const string AcceptedHash = "0F8A60D8F40CA10A019221D5CF6A938BABEE14F8307A7C439957265B7F25721D";
        internal const BindingFlags Fields = BindingFlags.Instance | BindingFlags.NonPublic;
        private Hook updateHook, unitHook, buildingHook;
        private Action<RangerHudAdapter> originalUpdate;
        private Func<RangerHudAdapter, bool> originalUnit, originalBuilding;
        private Grid decoratedPanel;
        private object originalUnitContent;
        private bool editorGeometry;
        private TestDriver driver;

        private void Awake()
        {
            string actual;
            using (var stream = File.OpenRead(typeof(RangerHudAdapter).Assembly.Location))
            using (var hash = SHA256.Create()) actual = BitConverter.ToString(hash.ComputeHash(stream)).Replace("-", "");
            if (actual != AcceptedHash)
            {
                Logger.LogWarning("Editor QA layer inactive: Ranger build changed. Integrated builds should supply their own editor UI.");
                return;
            }
            updateHook = new Hook(typeof(RangerHudAdapter).GetMethod("Update"), (Action<RangerHudAdapter>)UpdateHud);
            originalUpdate = updateHook.GenerateTrampoline<Action<RangerHudAdapter>>();
            unitHook = new Hook(typeof(RangerHudAdapter).GetMethod("BeginRangerUnitPlacement"), (Func<RangerHudAdapter, bool>)BeginUnit);
            originalUnit = unitHook.GenerateTrampoline<Func<RangerHudAdapter, bool>>();
            buildingHook = new Hook(typeof(RangerHudAdapter).GetMethod("BeginRangerBarracksPlacement"), (Func<RangerHudAdapter, bool>)BeginBuilding);
            originalBuilding = buildingHook.GenerateTrampoline<Func<RangerHudAdapter, bool>>();
            UnityEngine.Application.quitting += DisposeHooks;
            Logger.LogInfo("Editor UI QA active: one 56x57 Ranger card in a 64x65 popup; European Units tab only; no editor Ranger Barracks button.");

            if (Array.IndexOf(Environment.GetCommandLineArgs(), "-ranger-editor-ui-test") >= 0)
            {
                if (!UnityEngine.Application.isBatchMode) throw new InvalidOperationException("Editor UI test requires batch mode.");
                var baseline = (RangerPrototype.Plugin)Chainloader.PluginInfos["RangerPrototype"].Instance;
                typeof(RangerPrototype.Plugin).GetField("headlessSmoke", Fields).SetValue(baseline, false);
                var go = new UnityEngine.GameObject("RangerEditorUiQA.Test");
                go.hideFlags = UnityEngine.HideFlags.HideAndDontSave;
                UnityEngine.Object.DontDestroyOnLoad(go);
                driver = go.AddComponent<TestDriver>();
                var test = new EditorUiTest(Logger, baseline, this);
                driver.Tick = test.Tick;
            }
        }

        internal static T Read<T>(RangerHudAdapter hud, string field)
            => (T)(typeof(RangerHudAdapter).GetField(field, Fields)?.GetValue(hud)
                ?? throw new MissingFieldException(typeof(RangerHudAdapter).FullName, field));

        internal static bool UnitsTab
        {
            get
            {
                var vm = MainViewModel.Instance;
                return vm != null && vm.IsMapEditorMode && vm.MEMode == 1 && vm.SubMode == 26 && vm.buildScreenID == 16;
            }
        }

        private bool BeginUnit(RangerHudAdapter hud) => UnitsTab && originalUnit(hud);
        private bool BeginBuilding(RangerHudAdapter hud)
            => MainViewModel.Instance != null && !MainViewModel.Instance.IsMapEditorMode && originalBuilding(hud);

        private void UpdateHud(RangerHudAdapter hud)
        {
            originalUpdate(hud);
            ApplyEditorUi(hud);
        }

        internal void ApplyEditorUi(RangerHudAdapter hud)
        {
            var vm = MainViewModel.Instance;
            var panel = typeof(RangerHudAdapter).GetField("_customPanel", Fields).GetValue(hud) as Grid;
            if (vm == null || panel == null) return;
            Button toggle = Read<Button>(hud, "_customToggle"), unit = Read<Button>(hud, "_unitButton"), build = Read<Button>(hud, "_buildButton");
            if (!ReferenceEquals(decoratedPanel, panel))
            {
                decoratedPanel = panel;
                originalUnitContent = unit.Content;
                editorGeometry = false;
            }
            if (!vm.IsMapEditorMode)
            {
                if (editorGeometry)
                {
                    unit.Content = originalUnitContent; unit.Width = 144; unit.Height = 60;
                    unit.Margin = new Thickness(0, 0, 6, 0); unit.Padding = new Thickness(3, 1, 3, 1);
                    panel.Height = 76; panel.Margin = new Thickness(278, 7, 0, 0);
                    toggle.Width = 168; toggle.Height = 24; toggle.FontSize = 14;
                    toggle.Margin = new Thickness(278, 86, 0, 0);
                    build.Visibility = Visibility.Visible;
                    if (panel.Children.Count > 0 && panel.Children[0] is ScrollViewer scroll)
                        scroll.HorizontalScrollBarVisibility = ScrollBarVisibility.Auto;
                    editorGeometry = false;
                }
                return;
            }
            if (!editorGeometry)
            {
                var stack = new StackPanel { Orientation = Orientation.Vertical };
                stack.Children.Add(new Image { Source = Read<ImageSource>(hud, "_rangerIcon"), Width = 48, Height = 38, Stretch = Stretch.Uniform });
                stack.Children.Add(new TextBlock { Text = "Ranger", Width = 48, FontSize = 10, TextAlignment = TextAlignment.Center,
                    Foreground = new SolidColorBrush(Color.FromArgb(255, 255, 242, 202)) });
                unit.Content = stack;
                unit.Width = 56; unit.Height = 57; unit.Margin = new Thickness(0); unit.Padding = new Thickness(3, 1, 3, 1);
                panel.Height = 65; panel.Margin = new Thickness(284, 44, 0, 0);
                toggle.Width = 76; toggle.Height = 20; toggle.FontSize = 11; toggle.Margin = new Thickness(278, 112, 0, 0);
                if (panel.Children.Count > 0 && panel.Children[0] is ScrollViewer scroll)
                { scroll.HorizontalScrollBarVisibility = ScrollBarVisibility.Disabled; scroll.VerticalScrollBarVisibility = ScrollBarVisibility.Disabled; }
                editorGeometry = true;
            }
            panel.Width = 64;
            bool allowed = UnitsTab && vm.Show_HUD_Main && Read<Func<bool>>(hud, "_canEdit")();
            bool expanded = Read<bool>(hud, "_editorExpanded");
            toggle.Content = (expanded ? "- " : "+ ") + "Custom";
            toggle.Visibility = allowed ? Visibility.Visible : Visibility.Hidden;
            panel.Visibility = allowed && expanded ? Visibility.Visible : Visibility.Hidden;
            unit.IsEnabled = allowed;
            build.Visibility = Visibility.Collapsed;
            build.IsEnabled = false;
            int armed = Read<int>(hud, "_armedMapper");
            if ((!UnitsTab && armed == (int)global::Enums.eMappers.MAPPER_PEOPLE_ARCHERS) || armed == (int)global::Enums.eMappers.MAPPER_BARRACKS_STONE)
            {
                typeof(RangerHudAdapter).GetField("_armedMapper", Fields).SetValue(hud, 0);
                MainControls.instance?.StopAllPlacement();
            }
        }

        private void DisposeHooks()
        {
            if (driver != null) driver.Tick = null;
            buildingHook?.Dispose(); unitHook?.Dispose(); updateHook?.Dispose();
        }
    }
    public sealed class TestDriver : UnityEngine.MonoBehaviour
    {
        internal Action Tick;
        private void Update() => Tick?.Invoke();
    }
}
