using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using System.Text;
using BepInEx.Logging;
using CrusaderDE;
using Noesis;
using SHCDESE.API;
using SHCDESE.Interop;
using SHCDESE.Interop.Enums;

namespace RangerPrototype
{
    /// <summary>
    /// Presentation only: retain the native Archer category, count, paging and commands.
    /// Replace its artwork only when every selected Archer carrier is an exact Ranger.
    /// A mixed Ranger/ordinary Archer category deliberately keeps its native artwork.
    /// </summary>
    public sealed unsafe class RangerSelectedUnitPortrait : IDisposable
    {
        /// <summary>
        /// The three sprite layers HUD_Troops.xaml actually binds on a troop-selection button:
        /// Sprite1 = normal, Sprite2 = mouse-over, Sprite3 = pressed. Sprite4 is the disabled
        /// image and the native XAML leaves it unset for every *Selected button, so we leave it
        /// unset too - writing it would give the button a disabled visual it never had.
        /// </summary>
        private static readonly DependencyProperty[] PortraitProperties = {
            PropEx.Sprite1Property, PropEx.Sprite2Property, PropEx.Sprite3Property };
        private readonly ManualLogSource log;
        private readonly Func<int, bool> isRanger;
        private readonly Func<bool> canPresent;
        private readonly string detailPortraitPath;
        private readonly string fallbackPortraitPath;
        private readonly string shieldNormalPath;
        private readonly string shieldHoverPath;
        private readonly object engineLock;
        private HUD_Troops troopPanel;
        private Button archerButton;
        private HUD_Buildings detailPanel;
        private Image detailPortrait;
        private ImageSource portrait;
        /// <summary>Per-property replacement images, parallel to <see cref="PortraitProperties"/>:
        /// { shield-normal, shield-hover, shield-hover } mirroring the native K023/K024/K024.</summary>
        private ImageSource[] shieldLayers;
        private BindingBase[] savedBindings;
        private object[] savedValues;
        private bool overriding, disposed, warned, missingPortrait, missingShield;
        private Audit audit;

        /// <summary>
        /// HUD-01. True for the original design, where a Ranger-only selection repainted the native
        /// Archer group button. False once <c>VariantSelectionBar</c> gives mod units their own
        /// button, so this helper then only keeps the single-unit detail portrait.
        /// </summary>
        public bool ManageTroopButton { get; set; } = true;

        /// <summary>GUI-10: the detail portrait follows the player's team colour like the Barracks card.</summary>
        public TeamColourIcons TeamIcons
        {
            get => teamIcons;
            set
            {
                if (teamIcons != null) teamIcons.Changed -= OnTeamColourChanged;
                teamIcons = value;
                if (teamIcons != null) teamIcons.Changed += OnTeamColourChanged;
            }
        }
        private TeamColourIcons teamIcons;
        // Reloaded in the new colour on the next Update; Attach then re-points the detail image.
        private void OnTeamColourChanged() => portrait = null;

        private static string Sibling(string path, string suffix) =>
            System.IO.Path.Combine(System.IO.Path.GetDirectoryName(path), System.IO.Path.GetFileNameWithoutExtension(path) + suffix + System.IO.Path.GetExtension(path));

        /// <param name="detailPortraitPath">Full-body art for the single-unit ChimpPanel detail.</param>
        /// <param name="shieldNormalPath">Troop-button sprite INCLUDING the native stone shield
        /// plate. The native sprite is one image holding plate plus figure, so a plateless
        /// cut-out here erases the shield the player expects behind a selected unit.</param>
        /// <param name="shieldHoverPath">The same, built from the native hover plate.</param>
        public RangerSelectedUnitPortrait(ManualLogSource log, Func<int, bool> isRanger,
            Func<bool> canPresent, string detailPortraitPath, string fallbackPortraitPath = null,
            string shieldNormalPath = null, string shieldHoverPath = null)
        {
            this.log = log ?? throw new ArgumentNullException(nameof(log));
            this.isRanger = isRanger ?? throw new ArgumentNullException(nameof(isRanger));
            this.canPresent = canPresent ?? throw new ArgumentNullException(nameof(canPresent));
            this.detailPortraitPath = detailPortraitPath ?? throw new ArgumentNullException(nameof(detailPortraitPath));
            this.fallbackPortraitPath = fallbackPortraitPath;
            this.shieldNormalPath = shieldNormalPath;
            this.shieldHoverPath = shieldHoverPath;
            engineLock = typeof(global::EngineInterface).GetField("threadLock", BindingFlags.Static | BindingFlags.NonPublic)?.GetValue(null)
                ?? throw new MissingFieldException("EngineInterface.threadLock");
        }

        /// <summary>Call from the Unity/Noesis thread, after the ordinary HUD update.</summary>
        public void Update()
        {
            if (disposed) return;
            try
            {
                MainViewModel vm = MainViewModel.Instance;
                if (vm == null || !canPresent()) { RestoreTroopPortrait(); HideDetails(); return; }
                if (portrait == null && !missingPortrait)
                {
                    string sourcePath = detailPortraitPath;
                    if (!File.Exists(sourcePath) && !string.IsNullOrEmpty(fallbackPortraitPath) && File.Exists(fallbackPortraitPath))
                    {
                        log.LogWarning("Ranger full-body selected-unit icon missing; diagnostic compact portrait fallback: " + detailPortraitPath);
                        sourcePath = fallbackPortraitPath;
                    }
                    if (!File.Exists(sourcePath))
                    {
                        missingPortrait = true;
                        log.LogWarning("Ranger selected-unit portrait unavailable: " + detailPortraitPath);
                    }
                    else portrait = (sourcePath == detailPortraitPath ? teamIcons?.Get(new TeamIcon(sourcePath,
                            Sibling(sourcePath, "-neutral"), Sibling(sourcePath, "-team"))) : null)
                        ?? vm.LoadImageFile(File.ReadAllBytes(sourcePath));
                }
                EnsureShieldLayers(vm);
                Attach(vm);
                Snapshot selection = CaptureSelection();
                SetTroopPortrait(ManageTroopButton && vm.Show_HUD_Troops && selection.Complete && selection.Rangers > 0 &&
                    selection.OrdinaryArchers == 0 && shieldLayers != null);
                bool showDetail = false;
                lock (engineLock)
                {
                    int unitId = GameData.Instance?.lastGameState?.in_chimp ?? 0;
                    showDetail = portrait != null && vm.Show_HUD_Building && detailPanel != null &&
                        detailPanel.RefChimpPanel.Visibility == Visibility.Visible && IsLiveRanger(unitId);
                }
                if (detailPortrait != null)
                    detailPortrait.Visibility = showDetail ? Visibility.Visible : Visibility.Collapsed;
                TickAudit();
            }
            catch (Exception error)
            {
                RestoreTroopPortrait(); HideDetails();
                if (!warned) { warned = true; log.LogError("Ranger selected-unit portrait disabled for this update: " + error); }
                FinishAudit(false, error.Message);
            }
        }

        /// <summary>
        /// Load the shield-bearing troop-button sprites once. Without them the troop button is
        /// left entirely native: a plateless portrait there loses the stone shield, so no
        /// override is better than a wrong one.
        /// </summary>
        private void EnsureShieldLayers(MainViewModel vm)
        {
            if (shieldLayers != null || missingShield) return;
            if (string.IsNullOrEmpty(shieldNormalPath) || string.IsNullOrEmpty(shieldHoverPath) ||
                !File.Exists(shieldNormalPath) || !File.Exists(shieldHoverPath))
            {
                missingShield = true;
                log.LogWarning("Ranger troop-selection shield sprites unavailable; the native Archer " +
                    "shield stays in place for selected Rangers: " + shieldNormalPath);
                return;
            }
            ImageSource normal = vm.LoadImageFile(File.ReadAllBytes(shieldNormalPath));
            ImageSource hover = vm.LoadImageFile(File.ReadAllBytes(shieldHoverPath));
            if (normal == null || hover == null)
            {
                missingShield = true;
                log.LogWarning("Ranger troop-selection shield sprites failed to decode; keeping native art.");
                return;
            }
            // Parallel to PortraitProperties: Sprite1 normal, Sprite2 + Sprite3 hover/pressed.
            shieldLayers = new[] { normal, hover, hover };
        }

        private void Attach(MainViewModel vm)
        {
            if (!ReferenceEquals(troopPanel, vm.HUDTroopPanel))
            {
                RestoreTroopPortrait();
                troopPanel = vm.HUDTroopPanel;
                archerButton = troopPanel?.FindName("ArchersSelected") as Button;
            }
            if (!ReferenceEquals(detailPanel, vm.HUDBuildingPanel))
            {
                if (detailPortrait != null && detailPanel?.RefChimpPanel != null)
                    detailPanel.RefChimpPanel.Children.Remove(detailPortrait);
                detailPanel = vm.HUDBuildingPanel;
                detailPortrait = null;
                if (detailPanel?.RefChimpPanel != null)
                {
                    // Stock ChimpPanel text starts at X=140. Use its otherwise empty left column.
                    detailPortrait = new Image { Source = portrait, Width = 116, Height = 118,
                        Margin = new Thickness(12, 32, 0, 0), HorizontalAlignment = HorizontalAlignment.Left,
                        VerticalAlignment = VerticalAlignment.Top, Stretch = Stretch.Uniform,
                        IsHitTestVisible = false, Visibility = Visibility.Collapsed };
                    detailPanel.RefChimpPanel.Children.Add(detailPortrait);
                }
            }
            if (detailPortrait != null && !ReferenceEquals(detailPortrait.Source, portrait)) detailPortrait.Source = portrait;
        }

        private bool IsLiveRanger(int id) => id > 0 &&
            GameUnitManagerAPI.Instance.TryGetUnitById(id, out GameUnit* unit) && unit != null &&
            unit->r_AliveState == AliveState.IsAlive && unit->r_GlobalId != 0 &&
            unit->r_UnitChimp == eChimps.CHIMP_TYPE_ARCHER && isRanger(id);

        private Snapshot CaptureSelection()
        {
            var result = new Snapshot();
            lock (engineLock)
            {
                var state = GameData.Instance?.lastGameState;
                if (state == null || state.numSelectedChimps < 0 || state.selectedChimps == null ||
                    state.selectedChimpTypes == null || state.numSelectedChimps > state.selectedChimps.Length ||
                    state.numSelectedChimps > state.selectedChimpTypes.Length)
                { result.IncompleteReason = "Missing/invalid PlayState selection arrays"; return result; }
                var seen = new HashSet<int>();
                for (int i = 0; i < state.numSelectedChimps; i++)
                {
                    int id = state.selectedChimps[i];
                    if (!seen.Add(id) || !GameUnitManagerAPI.Instance.TryGetUnitById(id, out GameUnit* unit) ||
                        unit == null || unit->r_GlobalId == 0 || unit->r_AliveState != AliveState.IsAlive ||
                        (int)unit->r_UnitChimp != state.selectedChimpTypes[i])
                    { result.IncompleteReason = "Duplicate, stale, dead or type-mismatched selected unit at index " + i + ": " + id; return result; }
                    if (unit->r_UnitChimp != eChimps.CHIMP_TYPE_ARCHER) result.OtherUnits++;
                    else if (isRanger(id)) result.Rangers++;
                    else result.OrdinaryArchers++;
                }
                result.Complete = true;
                result.SelectedIds = new int[state.numSelectedChimps];
                Array.Copy(state.selectedChimps, result.SelectedIds, result.SelectedIds.Length);
            }
            return result;
        }

        private void SetTroopPortrait(bool custom)
        {
            if (!custom) { RestoreTroopPortrait(); return; }
            if (archerButton == null || overriding || shieldLayers == null) return;
            savedBindings = new BindingBase[PortraitProperties.Length];
            savedValues = new object[PortraitProperties.Length];
            for (int i = 0; i < PortraitProperties.Length; i++)
            {
                savedBindings[i] = BindingOperations.GetBindingBase(archerButton, PortraitProperties[i]);
                savedValues[i] = archerButton.ReadLocalValue(PortraitProperties[i]);
            }
            overriding = true; // Permit complete restoration if an individual setter fails.
            for (int i = 0; i < PortraitProperties.Length; i++)
                archerButton.SetValue(PortraitProperties[i], shieldLayers[i]);
        }

        private void RestoreTroopPortrait()
        {
            if (!overriding || archerButton == null) return;
            for (int i = 0; i < PortraitProperties.Length; i++)
            {
                // Respect another HUD provider that replaced a value after our override.
                if (!ReferenceEquals(archerButton.GetValue(PortraitProperties[i]), shieldLayers?[i])) continue;
                if (savedBindings[i] != null) BindingOperations.SetBinding(archerButton, PortraitProperties[i], savedBindings[i]);
                else if (ReferenceEquals(savedValues[i], DependencyProperty.UnsetValue)) archerButton.ClearValue(PortraitProperties[i]);
                else archerButton.SetValue(PortraitProperties[i], savedValues[i]);
            }
            overriding = false;
            savedBindings = null; savedValues = null;
        }

        private void HideDetails()
        {
            if (detailPortrait != null) detailPortrait.Visibility = Visibility.Collapsed;
        }

        public Snapshot CaptureSnapshot()
        {
            Snapshot result = CaptureSelection();
            result.PortraitLoaded = portrait != null;
            result.ShieldLayersLoaded = shieldLayers != null;
            result.RangerPortraitApplied = overriding && archerButton != null && shieldLayers != null;
            if (result.RangerPortraitApplied)
                for (int i = 0; i < PortraitProperties.Length; i++)
                    result.RangerPortraitApplied &=
                        ReferenceEquals(archerButton.GetValue(PortraitProperties[i]), shieldLayers[i]);
            // Sprite4 is the disabled image; the native XAML never sets it on these buttons and
            // neither may we. A value here means a leak from an earlier revision.
            result.DisabledSpriteUntouched =
                archerButton == null ||
                ReferenceEquals(archerButton.ReadLocalValue(PropEx.Sprite4Property), DependencyProperty.UnsetValue);
            result.DetailPortraitVisible = detailPortrait?.Visibility == Visibility.Visible;
            result.ArcherButtonVisible = archerButton?.Visibility == Visibility.Visible;
            result.NativeCommandParameter = Convert.ToString(archerButton?.CommandParameter);
            return result;
        }

        public sealed class Snapshot
        {
            public bool Complete, PortraitLoaded, RangerPortraitApplied, DetailPortraitVisible, ArcherButtonVisible;
            public bool ShieldLayersLoaded, DisabledSpriteUntouched;
            public int Rangers, OrdinaryArchers, OtherUnits;
            public int[] SelectedIds = Array.Empty<int>();
            public string NativeCommandParameter;
            public string IncompleteReason;
        }

        /// <summary>Batch-only asynchronous audit using existing live fixture units and stock selection.
        /// Update must continue pumping until completion. No unit, group or order is created.</summary>
        public void BeginHeadlessAudit(int rangerId, int ordinaryId, Action<bool, string> complete)
        {
            if (!UnityEngine.Application.isBatchMode || disposed || audit != null)
                throw new InvalidOperationException("Portrait audit requires batch mode and no active audit.");
            lock (engineLock)
            {
                if (!IsLiveRanger(rangerId) || !GameUnitManagerAPI.Instance.TryGetUnitById(ordinaryId, out GameUnit* ordinary) ||
                    ordinary == null || ordinary->r_AliveState != AliveState.IsAlive || ordinary->r_GlobalId == 0 ||
                    ordinary->r_UnitChimp != eChimps.CHIMP_TYPE_ARCHER || isRanger(ordinaryId))
                    throw new InvalidOperationException("Portrait audit needs exact live Ranger and ordinary Archer fixture units.");
                Snapshot prior = CaptureSelection();
                if (!prior.Complete) throw new InvalidOperationException("Cannot safely restore incomplete native selection.");
                if (archerButton == null) throw new InvalidOperationException("The stock Archer selection button is unavailable.");
                RestoreTroopPortrait();
                audit = new Audit { Ranger = rangerId, Ordinary = ordinaryId, SavedSelection = prior.SelectedIds,
                    Complete = complete ?? throw new ArgumentNullException(nameof(complete)),
                    Deadline = UnityEngine.Time.realtimeSinceStartup + 12, NativeCommand = archerButton?.Command,
                    RangerGlobal = GameUnitManagerAPI.Instance.GetGlobalId(rangerId), OrdinaryGlobal = unchecked((int)ordinary->r_GlobalId) };
                audit.OriginalSprites = new object[PortraitProperties.Length];
                audit.OriginalBindings = new BindingBase[PortraitProperties.Length];
                for (int i = 0; i < PortraitProperties.Length; i++)
                {
                    audit.OriginalSprites[i] = archerButton.GetValue(PortraitProperties[i]);
                    audit.OriginalBindings[i] = BindingOperations.GetBindingBase(archerButton, PortraitProperties[i]);
                }
                IssueAuditSelection(new[] { rangerId });
            }
        }

        private void IssueAuditSelection(int[] ids)
        {
            audit.Expected = ids;
            audit.PresentationRequested = false;
            lock (engineLock) EngineInterface.TroopSelectionChanged(ids);
            log.LogInfo("RANGER_SELECTED_PORTRAIT_AUDIT_REQUEST: " + DescribeAudit());
        }

        private void TickAudit()
        {
            if (audit == null) return;
            if (UnityEngine.Time.realtimeSinceStartup > audit.Deadline)
                throw new InvalidOperationException("Native selected-unit portrait audit timed out: " + DescribeAudit());
            Snapshot state = CaptureSnapshot();
            if (!state.Complete || state.SelectedIds.Length != audit.Expected.Length) return;
            foreach (int id in audit.Expected) if (Array.IndexOf(state.SelectedIds, id) < 0) return;
            if (GameUnitManagerAPI.Instance.GetGlobalId(audit.Ranger) != audit.RangerGlobal ||
                GameUnitManagerAPI.Instance.GetGlobalId(audit.Ordinary) != audit.OrdinaryGlobal)
                throw new InvalidOperationException("Portrait fixture unit identity changed.");
            MainViewModel vm = MainViewModel.Instance;
            if (vm.HUDTroopPanel == null || archerButton == null) return;
            if (!audit.PresentationRequested)
            {
                if (state.SelectedIds.Length > 0) vm.TroopsSelectedGameAction(false);
                else vm.DefaultGameUIGameAction();
                audit.PresentationRequested = true;
                // Return to the regular Update path; only its live eligibility decision may
                // change the portrait. The audit never applies an expected image itself.
                return;
            }
            if (audit.Stage < 3 && (!vm.Show_HUD_Troops || state.OtherUnits != 0 ||
                state.Rangers != (audit.Stage == 1 ? 0 : 1) || state.OrdinaryArchers != (audit.Stage == 0 ? 0 : 1)))
                throw new InvalidOperationException("Actual native portrait selection counts/panel differ at audit stage " + audit.Stage);
            bool expectCustom = state.Rangers > 0 && state.OrdinaryArchers == 0;
            if (!state.PortraitLoaded || (audit.Stage < 3 && !state.ArcherButtonVisible) ||
                state.RangerPortraitApplied != expectCustom || state.NativeCommandParameter != "CHIMP_TYPE_ARCHER" ||
                (audit.NativeCommand != null && !ReferenceEquals(audit.NativeCommand, archerButton.Command)))
                throw new InvalidOperationException("Selected-unit portrait or original Archer selection command changed at audit stage " + audit.Stage);
            // GUI-01: the replacement must be the shield-bearing sprite, not a plateless
            // cut-out, and Sprite4 (disabled) must stay exactly as the native XAML left it.
            if (!state.ShieldLayersLoaded)
                throw new InvalidOperationException("Ranger troop-selection shield sprites did not load at audit stage " + audit.Stage);
            if (!state.DisabledSpriteUntouched)
                throw new InvalidOperationException("Sprite4 (disabled image) was written; HUD_Troops.xaml leaves it unset at stage " + audit.Stage);
            if (expectCustom && !ReferenceEquals(archerButton.GetValue(PropEx.Sprite2Property),
                                                 archerButton.GetValue(PropEx.Sprite3Property)))
                throw new InvalidOperationException("Hover and pressed sprites differ; native binds one hover image to both at stage " + audit.Stage);
            if (!expectCustom)
                for (int i = 0; i < PortraitProperties.Length; i++)
                    if (!Equals(archerButton.GetValue(PortraitProperties[i]), audit.OriginalSprites[i]) ||
                        (audit.OriginalBindings[i] != null && BindingOperations.GetBindingBase(archerButton, PortraitProperties[i]) == null))
                        throw new InvalidOperationException("Original native Archer image/binding was not restored at portrait stage " + audit.Stage);
            if (audit.Stage++ == 0) IssueAuditSelection(new[] { audit.Ordinary });
            else if (audit.Stage == 2) IssueAuditSelection(new[] { audit.Ranger, audit.Ordinary });
            else if (audit.Stage == 3) IssueAuditSelection(audit.SavedSelection);
            else FinishAudit(true, "Actual stock Ranger-only, ordinary-only and mixed selection snapshots: private portrait only for Ranger-only; native Archer command and original bindings retained; prior selection restored and observed. Visible layout remains manual QA.");
        }

        private string DescribeAudit()
        {
            lock (engineLock)
            {
                var snapshot = CaptureSnapshot();
                var state = GameData.Instance?.lastGameState;
                var vm = MainViewModel.Instance;
                var text = new StringBuilder("stage=").Append(audit?.Stage).Append(", expected=[")
                    .Append(audit == null ? "" : string.Join(",", audit.Expected ?? Array.Empty<int>())).Append("]")
                    .Append(", complete=").Append(snapshot.Complete).Append(", reason=").Append(snapshot.IncompleteReason)
                    .Append(", stateCount=").Append(state?.numSelectedChimps).Append(", stateUnits=[");
                int count = state == null ? 0 : Math.Max(0, Math.Min(8, Math.Min(state.numSelectedChimps,
                    Math.Min(state.selectedChimps?.Length ?? 0, state.selectedChimpTypes?.Length ?? 0))));
                for (int i = 0; i < count; i++)
                    text.Append(i == 0 ? "" : ",").Append(state.selectedChimps[i]).Append(':').Append(state.selectedChimpTypes[i]);
                text.Append("], raw=[");
                if (audit != null)
                    foreach (int id in new[] { audit.Ranger, audit.Ordinary })
                        if (GameUnitManagerAPI.Instance.TryGetUnitById(id, out GameUnit* unit) && unit != null)
                            text.Append(id).Append('/').Append(unit->r_GlobalId).Append(':').Append((int)unit->r_UnitChimp)
                                .Append(" alive=").Append((int)unit->r_AliveState).Append(" selected=").Append((ushort)unit->r_UnitSelected)
                                .Append(" tribe=").Append(unit->r_TribeId).Append(';');
                return text.Append("], mode=").Append(GameData.Instance?.app_mode).Append('/')
                    .Append(GameData.Instance?.app_sub_mode).Append(", troopPanel=").Append(vm?.HUDTroopPanel != null)
                    .Append(", button=").Append(archerButton != null).Append(", showTroops=").Append(vm?.Show_HUD_Troops)
                    .Append(", canPresent=").Append(canPresent()).ToString();
            }
        }

        private void FinishAudit(bool passed, string details)
        {
            Audit finished = audit;
            if (finished == null) return;
            audit = null;
            if (!passed)
            {
                RestoreTroopPortrait();
                lock (engineLock) EngineInterface.TroopSelectionChanged(finished.SavedSelection);
            }
            log.LogInfo("RANGER_SELECTED_PORTRAIT_AUDIT_" + (passed ? "PASS: " : "FAIL: ") + details);
            finished.Complete(passed, details);
        }

        private sealed class Audit
        {
            internal int Ranger, Ordinary, Stage;
            internal int RangerGlobal, OrdinaryGlobal;
            internal int[] SavedSelection, Expected;
            internal float Deadline;
            internal bool PresentationRequested;
            internal object NativeCommand;
            internal object[] OriginalSprites;
            internal BindingBase[] OriginalBindings;
            internal Action<bool, string> Complete;
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            RestoreTroopPortrait();
            if (detailPortrait != null && detailPanel?.RefChimpPanel != null)
                detailPanel.RefChimpPanel.Children.Remove(detailPortrait);
            detailPortrait = null;
            audit = null;
        }
    }
}
