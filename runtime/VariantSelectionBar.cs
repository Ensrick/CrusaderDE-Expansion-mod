using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using BepInEx.Logging;
using CrusaderDE;
using MonoMod.RuntimeDetour;
using Noesis;
using SHCDESE.API;
using SHCDESE.Interop;
using SHCDESE.Interop.Enums;

namespace RangerPrototype
{
    /// <summary>
    /// HUD-01 and HUD-02: mod units get their own group on the troop selection bar.
    ///
    /// The author: selecting a Ranger and an Archer showed "two Archers", the group's tooltip read
    /// "Select/Deselect Archers", and clicking that group kept or dropped both kinds together.
    ///
    /// Traced in the installed build, all managed: <c>HUD_Troops.SetupSelectedTroops</c> lays the bar
    /// out from one <c>int[89]</c> count per chimp type, 8 entries per page, each type owning one
    /// named button (<c>ArchersSelected</c> for type 22). A Ranger's type is the Archer's, so both land
    /// in one count and one button. The group tooltip is not composed from a unit name - it is one
    /// fixed localised string per button - and the group click deselects by <i>type</i> through
    /// <c>GameAction(Troops_DeSelectType / DeSelectExceptType)</c>, which cannot split them either.
    ///
    /// So, after native lays the bar out, this re-lays it with each registered variant as its own
    /// entry placed right after its carrier's, using native's own helpers for every native button
    /// and native's paging rule (8 per page). Each variant gets one button of its own, built from
    /// the carrier's button style, with its own art, tooltip and ID-based clicks. The carrier's group
    /// clicks are overridden only while a variant of that carrier is selected, and then select by
    /// unit ID (<c>EngineInterface.TroopSelectionChanged</c>, which narrows the current selection).
    ///
    /// Everything reads <see cref="UnitVariants"/>; nothing here names the Ranger or the Archer
    /// except the carrier-button table, which is carrier-profile data (UNIT_FRAMEWORK.md).
    /// Any failure leaves native's layout exactly as native drew it.
    /// </summary>
    public sealed unsafe class VariantSelectionBar : IDisposable
    {
        /// <summary>Carrier-profile data: the native bar button for each carrier type, and the
        /// plural word native's tooltip uses for it.</summary>
        private static readonly Dictionary<eChimps, (string Button, string NativePlural)> CarrierButtons =
            new Dictionary<eChimps, (string, string)> { [eChimps.CHIMP_TYPE_ARCHER] = ("ArchersSelected", "Archers") };

        private static readonly DependencyProperty[] SpriteProperties = {
            PropEx.Sprite1Property, PropEx.Sprite2Property, PropEx.Sprite3Property };
        private const int PageSize = 8, MaxTypes = 89, SkippedType = 55;

        private delegate void SetupDelegate(HUD_Troops self);
        private delegate void ClickDelegate(MainViewModel self, object parameter);

        private readonly ManualLogSource log;
        private readonly Func<bool> canPresent;
        private readonly object engineLock;
        private readonly Dictionary<UnitVariant, (TeamIcon Normal, TeamIcon Hover)> artPaths = new Dictionary<UnitVariant, (TeamIcon, TeamIcon)>();
        private TeamColourIcons teamIcons;
        private readonly Dictionary<UnitVariant, ImageSource[]> art = new Dictionary<UnitVariant, ImageSource[]>();
        private readonly Dictionary<UnitVariant, Button> buttons = new Dictionary<UnitVariant, Button>();
        private readonly SetupDelegate setupCallback;
        private readonly ClickDelegate leftCallback, rightCallback;
        private readonly FieldInfo positionsField, pagesField, currentPageField, page1Field, page2Field;
        private Hook setupHook, leftHook, rightHook;
        private SetupDelegate setupOriginal;
        private ClickDelegate leftOriginal, rightOriginal;
        private HUD_Troops attachedPanel;
        private bool disposed, warned, loggedLayout;

        public bool Active => !disposed && setupHook != null;

        public VariantSelectionBar(ManualLogSource log, Func<bool> canPresent)
        {
            this.log = log ?? throw new ArgumentNullException(nameof(log));
            this.canPresent = canPresent ?? throw new ArgumentNullException(nameof(canPresent));
            engineLock = typeof(global::EngineInterface).GetField("threadLock", BindingFlags.Static | BindingFlags.NonPublic)?.GetValue(null)
                ?? throw new MissingFieldException("EngineInterface.threadLock");
            const BindingFlags instance = BindingFlags.Instance | BindingFlags.NonPublic | BindingFlags.Public;
            positionsField = Field(typeof(HUD_Troops), "SelTroopPositions", instance);
            pagesField = Field(typeof(HUD_Troops), "pages", instance);
            currentPageField = Field(typeof(HUD_Troops), "currentPage", instance);
            page1Field = Field(typeof(HUD_Troops), "RefButtonTroopPanelPage1", instance);
            page2Field = Field(typeof(HUD_Troops), "RefButtonTroopPanelPage2", instance);

            MethodInfo setup = typeof(HUD_Troops).GetMethod("SetupSelectedTroops", instance, null, Type.EmptyTypes, null)
                ?? throw new MissingMethodException("HUD_Troops.SetupSelectedTroops");
            MethodInfo left = typeof(MainViewModel).GetMethod("TroopsLeftClickCommand", instance, null, new[] { typeof(object) }, null)
                ?? throw new MissingMethodException("MainViewModel.TroopsLeftClickCommand");
            MethodInfo right = typeof(MainViewModel).GetMethod("TroopsRightClickCommand", instance, null, new[] { typeof(object) }, null)
                ?? throw new MissingMethodException("MainViewModel.TroopsRightClickCommand");
            setupCallback = SetupDetour; leftCallback = LeftDetour; rightCallback = RightDetour;
            try
            {
                setupHook = new Hook(setup, setupCallback);
                setupOriginal = setupHook.GenerateTrampoline<SetupDelegate>();
                leftHook = new Hook(left, leftCallback);
                leftOriginal = leftHook.GenerateTrampoline<ClickDelegate>();
                rightHook = new Hook(right, rightCallback);
                rightOriginal = rightHook.GenerateTrampoline<ClickDelegate>();
            }
            catch { Dispose(); throw; }
            log.LogInfo("Unit variants: selection bar gives each variant its own group, tooltip and clicks.");
        }

        private static FieldInfo Field(Type type, string name, BindingFlags flags) =>
            type.GetField(name, flags) ?? throw new MissingFieldException(type.Name + "." + name);

        /// <summary>Shield-bearing troop-button art for a variant (plate plus figure, as native).</summary>
        public void SetArt(UnitVariant variant, TeamIcon normal, TeamIcon hover) =>
            artPaths[variant] = (normal, hover);

        /// <summary>
        /// GUI-10. Native troop-bar portraits are per-colour art swapped by UpdateUITroopSprites; the
        /// variant's shield follows the same colour through the shared tinter.
        /// </summary>
        public void UseTeamColours(TeamColourIcons icons)
        {
            if (teamIcons != null) teamIcons.Changed -= OnTeamColourChanged;
            teamIcons = icons;
            if (teamIcons != null) teamIcons.Changed += OnTeamColourChanged;
        }

        private void OnTeamColourChanged()
        {
            art.Clear();
            foreach (var pair in buttons)
            {
                if (pair.Value == null) continue;
                ImageSource[] layers = LoadArt(pair.Key);
                if (layers == null) continue;
                for (int i = 0; i < SpriteProperties.Length; i++) pair.Value.SetValue(SpriteProperties[i], layers[i]);
            }
        }

        // ----------------------------------------------------------------- selection snapshot

        private sealed class Selected
        {
            internal readonly List<int> Ids = new List<int>();
            internal readonly List<eChimps> Types = new List<eChimps>();
            internal readonly List<UnitVariant> Variants = new List<UnitVariant>();
            internal bool AnyVariant;
        }

        /// <summary>The live selection with each unit classified, or null when it cannot be read
        /// cleanly - in which case every caller leaves native behaviour untouched.</summary>
        private Selected Capture()
        {
            lock (engineLock)
            {
                var state = GameData.Instance?.lastGameState;
                if (state == null || state.selectedChimps == null || state.selectedChimpTypes == null ||
                    state.numSelectedChimps < 0 || state.numSelectedChimps > state.selectedChimps.Length ||
                    state.numSelectedChimps > state.selectedChimpTypes.Length) return null;
                var result = new Selected();
                var seen = new HashSet<int>();
                for (int i = 0; i < state.numSelectedChimps; i++)
                {
                    int id = state.selectedChimps[i];
                    if (!seen.Add(id) || !GameUnitManagerAPI.Instance.TryGetUnitById(id, out GameUnit* unit) || unit == null ||
                        unit->r_GlobalId == 0 || unit->r_AliveState != AliveState.IsAlive ||
                        (int)unit->r_UnitChimp != state.selectedChimpTypes[i]) return null;
                    UnitVariant variant = UnitVariants.IsCarrier(unit->r_UnitChimp) ? UnitVariants.Classify(id) : null;
                    result.Ids.Add(id); result.Types.Add(unit->r_UnitChimp); result.Variants.Add(variant);
                    result.AnyVariant |= variant != null;
                }
                return result;
            }
        }

        // ------------------------------------------------------------------------- layout

        private void SetupDetour(HUD_Troops self)
        {
            setupOriginal(self);
            try { Relayout(self); }
            catch (Exception error)
            {
                HideButtons();
                if (!warned) { warned = true; log.LogWarning("Variant selection bar fell back to native layout: " + error.Message); }
            }
        }

        private void Relayout(HUD_Troops hud)
        {
            if (disposed || hud == null) return;
            if (!ReferenceEquals(attachedPanel, hud)) { buttons.Clear(); attachedPanel = hud; }
            Selected selection = canPresent() ? Capture() : null;
            if (selection == null || !selection.AnyVariant) { HideButtons(); return; }

            // Native counts, with every variant unit taken out of its carrier's count.
            var nativeCounts = new int[MaxTypes];
            var variantCounts = new Dictionary<UnitVariant, int>();
            for (int i = 0; i < selection.Ids.Count; i++)
            {
                if (selection.Variants[i] != null)
                {
                    variantCounts.TryGetValue(selection.Variants[i], out int n);
                    variantCounts[selection.Variants[i]] = n + 1;
                }
                else if ((int)selection.Types[i] >= 0 && (int)selection.Types[i] < MaxTypes) nativeCounts[(int)selection.Types[i]]++;
            }
            // Entries in native's order, each variant straight after its carrier.
            var entries = new List<(int Type, UnitVariant Variant, int Count)>();
            for (int type = 0; type < MaxTypes; type++)
            {
                if (type == SkippedType) continue;
                if (nativeCounts[type] > 0) entries.Add((type, null, nativeCounts[type]));
                foreach (UnitVariant variant in UnitVariants.All)
                    if ((int)variant.Carrier == type && variantCounts.TryGetValue(variant, out int count) && count > 0)
                        entries.Add((type, variant, count));
            }

            var positions = (TranslateTransform[])positionsField.GetValue(hud);
            int pages = Math.Max(1, (entries.Count + PageSize - 1) / PageSize);
            int page = Math.Max(0, Math.Min(pages - 1, (int)currentPageField.GetValue(hud)));
            pagesField.SetValue(hud, pages);
            currentPageField.SetValue(hud, page);
            SetPageButtons(hud, pages, page);

            hud.HideAllSelectedTroops();
            hud.HideAllSelectedTroopsNumbers();
            HideButtons();
            for (int slot = 0, index = page * PageSize; slot < PageSize && index < entries.Count; slot++, index++)
            {
                var entry = entries[index];
                if (entry.Variant == null)
                {
                    positions[slot].Y = hud.SetSelectedTroopVisible(entry.Type);
                    hud.SetSelectedTroopPosition(entry.Type, slot);
                }
                else
                {
                    Button button = EnsureButton(hud, entry.Variant);
                    if (button == null) continue;
                    positions[slot].Y = CarrierY(hud, entry.Variant.Carrier);
                    button.RenderTransform = positions[slot];
                    button.Visibility = Visibility.Visible;
                }
                hud.ShowSelectedTroopsNumber(slot, entry.Count);
            }
            if (!loggedLayout)
            {
                loggedLayout = true;
                log.LogInfo($"VARIANT_SELECTION_BAR laid out {entries.Count} group(s) across {pages} page(s); " +
                            $"variants: {string.Join(", ", VariantSummary(variantCounts))}.");
            }
        }

        private static IEnumerable<string> VariantSummary(Dictionary<UnitVariant, int> counts)
        {
            foreach (var pair in counts) yield return pair.Key.Key + "=" + pair.Value;
        }

        private void SetPageButtons(HUD_Troops hud, int pages, int page)
        {
            // Native's rule, verbatim: previous shows except on the first page, next except on the last.
            var previous = page1Field.GetValue(hud) as Button;
            var next = page2Field.GetValue(hud) as Button;
            if (previous == null || next == null) return;
            if (pages <= 1)
            {
                PropEx.SetButtonVisibility(previous, Visibility.Hidden);
                PropEx.SetButtonVisibility(next, Visibility.Hidden);
                return;
            }
            PropEx.SetButtonVisibility(previous, page == 0 ? Visibility.Visible : page == pages - 1 ? Visibility.Hidden : Visibility.Visible);
            PropEx.SetButtonVisibility(next, page == 0 ? Visibility.Hidden : Visibility.Visible);
        }

        /// <summary>The vertical offset native gives the carrier's button, without leaving it visible.</summary>
        private int CarrierY(HUD_Troops hud, eChimps carrier)
        {
            Button carrierButton = CarrierButtons.TryGetValue(carrier, out var names) ? hud.FindName(names.Button) as Button : null;
            Visibility before = carrierButton?.Visibility ?? Visibility.Hidden;
            int y = hud.SetSelectedTroopVisible((int)carrier);
            if (carrierButton != null) carrierButton.Visibility = before;
            return y;
        }

        private Button EnsureButton(HUD_Troops hud, UnitVariant variant)
        {
            if (buttons.TryGetValue(variant, out Button existing) && existing != null) return existing;
            if (!CarrierButtons.TryGetValue(variant.Carrier, out var names)) return null;
            if (!(hud.FindName(names.Button) is Button carrier) || !(carrier.Parent is Panel parent)) return null;

            var button = new Button
            {
                Style = carrier.Style, Template = carrier.Template,
                Width = carrier.Width, Height = carrier.Height, Margin = carrier.Margin,
                HorizontalAlignment = carrier.HorizontalAlignment, VerticalAlignment = carrier.VerticalAlignment,
                Visibility = Visibility.Hidden,
            };
            ImageSource[] layers = LoadArt(variant);
            for (int i = 0; i < SpriteProperties.Length; i++)
                button.SetValue(SpriteProperties[i], layers != null ? layers[i] : carrier.GetValue(SpriteProperties[i]));
            button.PreviewMouseLeftButtonDown += (sender, e) => { e.Handled = true; OnVariantClick(variant, keep: true); };
            button.PreviewMouseRightButtonDown += (sender, e) => { e.Handled = true; OnVariantClick(variant, keep: false); };
            button.MouseEnter += (sender, e) => ShowRollover(hud, variant);
            button.MouseLeave += (sender, e) => HideRollover(hud);
            int at = parent.Children.IndexOf(carrier);
            parent.Children.Insert(at < 0 ? parent.Children.Count : at + 1, button);
            buttons[variant] = button;
            return button;
        }

        private ImageSource[] LoadArt(UnitVariant variant)
        {
            if (art.TryGetValue(variant, out ImageSource[] cached)) return cached;
            ImageSource[] layers = null;
            if (artPaths.TryGetValue(variant, out var paths) && File.Exists(paths.Normal.Red) && File.Exists(paths.Hover.Red))
            {
                ImageSource normal = teamIcons?.Get(paths.Normal) ?? MainViewModel.Instance.LoadImageFile(File.ReadAllBytes(paths.Normal.Red));
                ImageSource hover = teamIcons?.Get(paths.Hover) ?? MainViewModel.Instance.LoadImageFile(File.ReadAllBytes(paths.Hover.Red));
                // Native binds one hover image to both mouse-over and pressed (K023/K024/K024).
                if (normal != null && hover != null) layers = new[] { normal, hover, hover };
            }
            if (layers == null) log.LogWarning("No selection-bar art for " + variant.Key + "; using the carrier's.");
            art[variant] = layers;
            return layers;
        }

        private void HideButtons()
        {
            foreach (Button button in buttons.Values) if (button != null) button.Visibility = Visibility.Hidden;
        }

        // ------------------------------------------------------------------------ tooltip

        private void ShowRollover(HUD_Troops hud, UnitVariant variant)
        {
            try
            {
                MainViewModel vm = MainViewModel.Instance;
                if (vm == null) return;
                string text = null;
                if (CarrierButtons.TryGetValue(variant.Carrier, out var names))
                {
                    // Native's own phrasing for the carrier, with the carrier's plural swapped for ours,
                    // so the line reads exactly like its neighbours.
                    string native = Translate.Instance.lookUpText(Enums.eTextSections.TEXT_BUBBLE_HELP_TEXT,
                        Enums.eTextValues.BHELP_TEXT_SELECT_ARCHERS);
                    if (!string.IsNullOrEmpty(native) && native.Contains(names.NativePlural))
                        text = native.Replace(names.NativePlural, variant.PluralName);
                }
                vm.TroopsPanelRollover = text ?? "Select/Deselect " + variant.PluralName;
                hud.RefTroopsPanelRollover.Visibility = Visibility.Visible;
                hud.RefTroopsPanelRollover2.Visibility = Visibility.Hidden;
            }
            catch (Exception error) { if (!warned) { warned = true; log.LogWarning("Variant tooltip failed: " + error.Message); } }
        }

        private static void HideRollover(HUD_Troops hud)
        {
            if (hud?.RefTroopsPanelRollover != null) hud.RefTroopsPanelRollover.Visibility = Visibility.Hidden;
            if (hud?.RefTroopsPanelRollover2 != null) hud.RefTroopsPanelRollover2.Visibility = Visibility.Hidden;
        }

        // ------------------------------------------------------------------------- clicks

        private void OnVariantClick(UnitVariant variant, bool keep)
        {
            try
            {
                Selected selection = Capture();
                if (selection == null) return;
                SelectWhere(selection, i => ReferenceEquals(selection.Variants[i], variant) == keep, variant.Carrier);
            }
            catch (Exception error) { if (!warned) { warned = true; log.LogWarning("Variant group click failed: " + error.Message); } }
        }

        private void LeftDetour(MainViewModel self, object parameter) => CarrierClick(self, parameter, keep: true);
        private void RightDetour(MainViewModel self, object parameter) => CarrierClick(self, parameter, keep: false);

        /// <summary>
        /// The carrier's own group button. Native keeps/drops by chimp type, which would keep/drop the
        /// variant too - so while a variant of this carrier is selected, act on the carrier's plain
        /// native units by ID instead. With no variant selected, native runs untouched.
        /// </summary>
        private void CarrierClick(MainViewModel self, object parameter, bool keep)
        {
            try
            {
                if (!disposed && canPresent() && Enum.TryParse(parameter as string, false, out eChimps type) && UnitVariants.IsCarrier(type))
                {
                    Selected selection = Capture();
                    if (selection != null && selection.AnyVariant)
                    {
                        bool VariantOfThisCarrier(int i) => selection.Variants[i] != null && selection.Types[i] == type;
                        if (Exists(selection, VariantOfThisCarrier))
                        {
                            SelectWhere(selection, i => (selection.Types[i] == type && selection.Variants[i] == null) == keep, type);
                            return;
                        }
                    }
                }
            }
            catch (Exception error) { if (!warned) { warned = true; log.LogWarning("Carrier group click fell back to native: " + error.Message); } }
            (keep ? leftOriginal : rightOriginal)(self, parameter);
        }

        private static bool Exists(Selected selection, Func<int, bool> predicate)
        {
            for (int i = 0; i < selection.Ids.Count; i++) if (predicate(i)) return true;
            return false;
        }

        private void SelectWhere(Selected selection, Func<int, bool> keep, eChimps carrier)
        {
            // Native ignores group clicks while paused (EditorDirector.removeSelectedChimpTypes); so do we.
            if (Director.instance != null && Director.instance.Paused) return;
            var ids = new List<int>();
            for (int i = 0; i < selection.Ids.Count; i++) if (keep(i)) ids.Add(selection.Ids[i]);
            lock (engineLock)
            {
                // Nothing left means every selected unit was in the removed set, and those are all
                // this carrier's - so native's own deselect-by-type produces exactly that.
                if (ids.Count == 0)
                    global::EngineInterface.GameAction(Enums.GameActionCommand.Troops_DeSelectType, 0, (int)carrier);
                else global::EngineInterface.TroopSelectionChanged(ids.ToArray());
            }
            MainViewModel.Instance?.HUDTroopPanel?.SelectedTroops();
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            HideButtons();
            foreach (Button button in buttons.Values)
                if (button?.Parent is Panel parent) parent.Children.Remove(button);
            buttons.Clear();
            if (teamIcons != null) teamIcons.Changed -= OnTeamColourChanged;
            setupHook?.Dispose(); leftHook?.Dispose(); rightHook?.Dispose();
        }
    }
}
