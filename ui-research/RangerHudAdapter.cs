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
using Path = System.IO.Path;

namespace RangerPrototype
{
    /// <summary>
    /// Adds an expanded European Barracks roster and an editor-only custom-unit catalog.
    /// The original seven-unit panel remains reachable through Standard, with its rally controls intact.
    /// Call Update from the Unity thread. Command callbacks receive the ordinary native action
    /// as a fallback; the runtime may replace it with its audited per-instance native route.
    /// </summary>
    public sealed class RangerHudAdapter : IDisposable
    {
        private const int BarracksMapper = (int)global::Enums.eMappers.MAPPER_BARRACKS_STONE;
        private const int RangerMapper = (int)global::Enums.eMappers.MAPPER_PEOPLE_ARCHERS;
        private const int HobilarMapper = HobilarUiPolicy.KnightMapper;
        private readonly ManualLogSource _log;
        private readonly Func<int, bool> _isRangerBarracks;
        private readonly Action<Action> _runRangerRecruitment;
        private readonly Action<Action> _runRangerPlacement;
        private readonly Func<bool> _canInteract;
        private readonly Action<Action> _runRangerUnitPlacement;
        private readonly Func<bool> _canEdit;
        private readonly Func<int, bool> _canRecruitRanger;
        private readonly HobilarUiRoute _hobilarRoute;
        private readonly HobilarNoesisTeamIcons _hobilarTeamIcons;
        private readonly string _rangerIconPath;
        private readonly string _rangerRecruitmentIconPath;
        private readonly object _engineLock;
        private Hook _startHook, _placeHook;
        private StartMapper _startOriginal;
        private PlaceMapper _placeOriginal;
        private HUD_Main _main;
        private HUD_Buildings _buildings;
        private Grid _mainRoot, _buildingRoot, _customPanel;
        private Button _customToggle, _unitButton, _hobilarUnitButton;
        private Image _unitButtonImage;   // GUI-10: repainted when the team colour changes
        private StackPanel _editorCatalog;
        private EuropeanBarracksView _roster;
        private bool _showedRangerPanel, _disposed, _editorExpanded = true, _expandedRecruitment = true;
        private string _detailEntryKey = EuropeanBarracksCatalog.RangerKey, _nativeHoveredKey, _hoveredEntryKey;
        private int _armingMapper, _armedMapper;
        private string _armingVariantKey, _armedVariantKey;
        // RALLY-01: a variant card's flag button arms the CARRIER's assembly-point mapper (the
        // native flag cursor and command), remembered here so the native executor detour can
        // divert the resulting write into the variant's own flag. Separate from the building /
        // editor-unit arming above because rally mappers run as MainControls action 5 with the
        // mapper's own sub-action, never as an editor unit tool.
        private int _armingRallyMapper, _armedRallyMapper, _armedRallySubAction;
        private string _armingRallyKey, _armedRallyKey;
        private bool _loggedSharedRallyFallback;
        /// <summary>RALLY-01: set by the plugin; false keeps the pre-0.8.30 shared carrier flag.</summary>
        public Func<bool> VariantRallyAvailable { get; set; }
        /// <summary>RALLY-01: the variant whose rally cursor is armed right now, or null.</summary>
        public string ArmedRallyVariantKey => !_disposed ? _armedRallyKey : null;
        /// <summary>RALLY-01: the map click for an armed variant rally (variant key, tile x, tile y, player),
        /// raised just before the native placement call that turns it into the assembly-point command.</summary>
        public event Action<string, int, int, int> RallyCaptureRequested;
        private ImageSource _rangerIcon, _rangerRecruitmentIcon, _rangerBarracksIcon, _rangerBarracksHoverIcon, _nativeExpandedBackground;
        private ImageSource _hobilarBarracksIcon, _hobilarBarracksHoverIcon, _hobilarEditorIcon;
        private Image _hobilarEditorImage;
        private bool _hobilarArtFailed, _hobilarQueryWarning, _variantPopupShown;
        /// <summary>GUI-07: native rally artwork harvested once from a suppressed native control.</summary>
        private ImageSource _cardRallyNormal, _cardRallyHover;
        private Style _cardRallyStyle;
        private readonly Dictionary<UIElement, NativeChildPresentation> _nativeBarracksChildren = new Dictionary<UIElement, NativeChildPresentation>();
        private readonly Dictionary<string, BarracksEntryPrice> _entryPrices = new Dictionary<string, BarracksEntryPrice>();
        private sealed class NativeChildPresentation
        {
            internal float Opacity;
            internal bool IsHitTestVisible;
            internal NativeChildKind Kind;
            internal ImageSource OriginalFrameSource;
            internal bool OwnedByRoster => Kind == NativeChildKind.RecruitHitbox ||
                Kind == NativeChildKind.Portrait || Kind == NativeChildKind.Rally;
        }
        private enum NativeChildKind { Untouched, Frame, RecruitHitbox, Portrait, Rally }

        /// <summary>Invoked before the native placement call with mapper, tile X/Y, and player.
        /// The runtime can correlate a deferred spawn to this exact request instead of tagging
        /// an arbitrary subsequent barracks. Calls caused by preview are excluded.</summary>
        public event Action<int, int, int, int> PlacementRequested;
        public event Action<int, int, int, int> UnitPlacementRequested;
        /// <summary>Variant-keyed editor request; the legacy event above remains Ranger-only.</summary>
        public event Action<string, int, int, int, int> VariantUnitPlacementRequested;
        /// <summary>Reports a dispatched UI command, not proof of a completed purchase.</summary>
        public event Action<string, int> RecruitmentEntryDispatched;

        private delegate int StartMapper(int item);
        private delegate void PlaceMapper(int item, int x, int y, int size, int player,
            bool inGameNotEditor, bool constructingOnly, int mouseState);

        public RangerHudAdapter(ManualLogSource log, Func<int, bool> isRangerBarracks,
            Action<Action> runRangerRecruitment, Action<Action> runRangerPlacement,
            Func<bool> canInteract = null, Action<Action> runRangerUnitPlacement = null,
            Func<bool> canEdit = null, string rangerIconPath = null, Func<int, bool> canRecruitRanger = null,
            string rangerRecruitmentIconPath = null, HobilarUiRoute hobilarRoute = null)
        {
            _log = log ?? throw new ArgumentNullException(nameof(log));
            _isRangerBarracks = isRangerBarracks ?? throw new ArgumentNullException(nameof(isRangerBarracks));
            _runRangerRecruitment = runRangerRecruitment ?? throw new ArgumentNullException(nameof(runRangerRecruitment));
            _runRangerPlacement = runRangerPlacement ?? throw new ArgumentNullException(nameof(runRangerPlacement));
            _canInteract = canInteract ?? (() => true);
            _runRangerUnitPlacement = runRangerUnitPlacement;
            _canEdit = canEdit ?? (() => false);
            _canRecruitRanger = canRecruitRanger;
            _hobilarRoute = hobilarRoute;
            _hobilarTeamIcons = new HobilarNoesisTeamIcons(hobilarRoute);
            _rangerIconPath = rangerIconPath ?? Path.Combine(Path.GetDirectoryName(
                typeof(RangerHudAdapter).Assembly.Location), "Assets", "ranger-icon.png");
            _rangerRecruitmentIconPath = rangerRecruitmentIconPath;
            _engineLock = typeof(global::EngineInterface).GetField("threadLock", BindingFlags.Static | BindingFlags.NonPublic)?.GetValue(null)
                ?? throw new MissingFieldException("EngineInterface.threadLock");
        }

        public void Initialize()
        {
            if (_disposed) throw new ObjectDisposedException(nameof(RangerHudAdapter));
            if (_startHook != null) return;
            const BindingFlags flags = BindingFlags.Public | BindingFlags.Static;
            _startHook = new Hook(typeof(global::EngineInterface).GetMethod("StartMapperItem", flags),
                (StartMapper)StartMapperDetour);
            _startOriginal = _startHook.GenerateTrampoline<StartMapper>();
            _placeHook = new Hook(typeof(global::EngineInterface).GetMethod("PlaceMapperItem", flags),
                (PlaceMapper)PlaceMapperDetour);
            _placeOriginal = _placeHook.GenerateTrampoline<PlaceMapper>();
            _log.LogInfo("Ranger HUD: 14-slot single-row European Barracks roster, native Standard fallback and keyed custom editor placement installed.");
        }

        private int StartMapperDetour(int item)
        {
            // Every ordinary build selection (including an ordinary stone barracks) cancels
            // the custom placement session. MainControls.StopAllPlacement calls this with 0.
            Disarm();
            DisarmRally();
            int result = _startOriginal(item);
            if (_armingMapper == item && result >= 0)
            {
                _armedMapper = item;
                _armedVariantKey = _armingVariantKey;
                if (_armedVariantKey != null && _ghostLogLines < GhostLogLimit)
                {
                    // EDITOR-01: the 0.8.32 log had no arm line at all; keep one per arm, bounded.
                    _ghostLogLines++;
                    _log.LogInfo("EDITOR_GHOST armed key=" + _armedVariantKey + " mapper=" + item + " result=" + result +
                        " unitsTab=" + EditorUnitsTabActive + " rangerGhost=" + RangerGhostArmed +
                        " hobilarGhost=" + HobilarGhostArmed + ".");
                }
            }
            if (_armingRallyKey != null && _armingRallyMapper == item && result >= 0)
            {
                _armedRallyKey = _armingRallyKey;
                _armedRallyMapper = item;
                // placeBuilding keeps CurrentSubAction only when StartMapperItem returns > 0.
                _armedRallySubAction = result > 0 ? result : -1;
            }
            return result;
        }

        private void DisarmRally()
        {
            _armedRallyKey = null;
            _armedRallyMapper = 0;
            _armedRallySubAction = -1;
        }

        private void PlaceMapperDetour(int item, int x, int y, int size, int player,
            bool inGameNotEditor, bool constructingOnly, int mouseState)
        {
            Action original = () => _placeOriginal(item, x, y, size, player,
                inGameNotEditor, constructingOnly, mouseState);
            // RALLY-01: the committed map click (EditorDirector: action 5, mouse state 1, not a
            // preview) for an armed variant rally. The native call goes ahead unchanged - it
            // serialises the carrier's assembly-point command - and the executor detour diverts
            // the write. Report first so the claim exists before the command runs.
            if (_armedRallyKey != null && (item == _armedRallyMapper || (_armedRallySubAction > 0 && item == _armedRallySubAction)) &&
                !constructingOnly && mouseState == 1 && inGameNotEditor && _canInteract())
            {
                try { RallyCaptureRequested?.Invoke(_armedRallyKey, x, y, player); }
                catch (Exception ex) { _log.LogWarning("Variant rally capture observer failed: " + ex.Message); }
            }
            // Mouse state 0 is preview; state 1 is the building click in EditorDirector.
            // Restrict the runtime identity scope to an actual native in-game placement call.
            if (_armedMapper == BarracksMapper && item == BarracksMapper && !constructingOnly &&
                mouseState == 1 && (inGameNotEditor ? _canInteract() : _canEdit()))
            {
                PlacementRequested?.Invoke(item, x, y, player);
                _runRangerPlacement(original);
            }
            else if (_armedVariantKey == EuropeanBarracksCatalog.RangerKey &&
                _armedMapper == RangerMapper && item == RangerMapper && !inGameNotEditor &&
                !constructingOnly && mouseState == 3 && EditorUnitsTabActive && _canEdit() && _runRangerUnitPlacement != null)
            {
                // EditorDirector invokes this once per placed unit, including its Shift/Ctrl/Alt
                // loops, so the scope covers precisely the native spawn for each requested Ranger.
                UnitPlacementRequested?.Invoke(item, x, y, player);
                VariantUnitPlacementRequested?.Invoke(EuropeanBarracksCatalog.RangerKey, item, x, y, player);
                _runRangerUnitPlacement(original);
            }
            else if (_armedVariantKey == EuropeanBarracksCatalog.HobilarKey &&
                _armedMapper == HobilarMapper && item == HobilarMapper &&
                !constructingOnly && mouseState == 3)
            {
                if (!HobilarUiPolicy.ShouldRouteEditorPlacement(_armedVariantKey, _armedMapper,
                    item, inGameNotEditor, constructingOnly, mouseState, EditorUnitsTabActive,
                    HobilarCanEdit, HobilarUiReady))
                {
                    // A route that goes unready between arming and clicking must not fall
                    // through to an untagged native Knight purchase/placement.
                    Disarm();
                    _log.LogWarning("Hobilar editor placement cancelled: typed route or Units tab unavailable.");
                    return;
                }
                // Mapper 276 also belongs to ordinary Knights. Only a button armed with the
                // exact variant key enters the typed scope; a native Knight goes to original().
                VariantUnitPlacementRequested?.Invoke(EuropeanBarracksCatalog.HobilarKey, item, x, y, player);
                _hobilarRoute.RunEditorPlacement(original);
            }
            else
                original();
        }

        /// <summary>
        /// EDITOR-01. True only while THIS mod's Ranger placement is armed on the editor Units
        /// tab. The Ranger rides the Archer's mapper, so the sprite runtime must key the ghost
        /// repaint on this rather than on mapper 270, or it would also repaint an ordinary
        /// Archer's placement ghost.
        /// </summary>
        public bool RangerGhostArmed => !_disposed && _armedMapper == RangerMapper &&
            _armedVariantKey == EuropeanBarracksCatalog.RangerKey && EditorUnitsTabActive;
        public bool HobilarGhostArmed => !_disposed && _armedMapper == HobilarMapper &&
            _armedVariantKey == EuropeanBarracksCatalog.HobilarKey && EditorUnitsTabActive && HobilarCanEdit;
        public string ArmedEditorVariantKey => RangerGhostArmed || HobilarGhostArmed ? _armedVariantKey : null;

        /// <summary>
        /// EDITOR-01. Invoked the moment custom placement stops being armed, so the pooled cursor
        /// renderer is handed back before native draw data stops arriving. Set by the plugin to
        /// <c>PrivateSpriteRuntime.ReleaseEditorGhost</c>.
        /// </summary>
        public Action ReleaseEditorGhost { get; set; }

        /// <summary>EDITOR-01 diagnostic: set by the plugin to the sprite runtime's per-session cursor summary.</summary>
        public Func<string> EditorGhostSessionSummary { get; set; }
        private const int GhostLogLimit = 40;
        private int _ghostLogLines;

        private void Disarm()
        {
            string ghostKey = _armedVariantKey;
            if (ghostKey != null && _ghostLogLines < GhostLogLimit)
            {
                // EDITOR-01: report what the sprite runtime saw on the cursor while this was armed.
                _ghostLogLines++;
                string summary;
                try { summary = EditorGhostSessionSummary?.Invoke() ?? "unavailable"; }
                catch (Exception ex) { summary = "failed: " + ex.Message; }
                _log.LogInfo("EDITOR_GHOST disarmed key=" + ghostKey + " " + summary + ".");
            }
            _armedMapper = 0;
            _armedVariantKey = null;
            try { ReleaseEditorGhost?.Invoke(); }
            catch (Exception ex) { _log.LogWarning("Custom editor ghost release failed: " + ex.Message); }
        }

        public void Update()
        {
            if (_disposed) return;
            MainViewModel vm = MainViewModel.Instance;
            if (vm == null) return;
            RefreshHobilarIcons(vm);
            if (_armedMapper != 0)
            {
                bool editorUnitArmed = _armedVariantKey == EuropeanBarracksCatalog.RangerKey ||
                    _armedVariantKey == EuropeanBarracksCatalog.HobilarKey;
                int action = editorUnitArmed ? 7 : 5;
                bool allowed = vm.IsMapEditorMode
                    ? (_armedVariantKey == EuropeanBarracksCatalog.HobilarKey ? HobilarCanEdit : _canEdit())
                    : _canInteract();
                if (editorUnitArmed) allowed &= EditorUnitsTabActive;
                if (_armedVariantKey == EuropeanBarracksCatalog.HobilarKey) allowed &= HobilarUiReady;
                if (editorUnitArmed && !EditorUnitsTabActive && MainControls.instance != null &&
                    MainControls.instance.CurrentAction == 7 && MainControls.instance.CurrentSubAction == _armedMapper)
                {
                    // Preserve the accepted editor QA behavior: cancel this exact custom session,
                    // not an ordinary Archer or Knight tool, before another tab commits its mapper.
                    Disarm();
                    MainControls.instance.StopAllPlacement();
                }
                else if (MainControls.instance == null || MainControls.instance.CurrentAction != action ||
                    MainControls.instance.CurrentSubAction != _armedMapper || !allowed) Disarm();
            }
            // RALLY-01: the flag cursor lives as MainControls action 5; when that session ends
            // (placed, cancelled, another tool) the variant claim ends with it.
            if (_armedRallyKey != null && (MainControls.instance == null || MainControls.instance.CurrentAction != 5 ||
                (_armedRallySubAction > 0 && MainControls.instance.CurrentSubAction != _armedRallySubAction) ||
                vm.IsMapEditorMode || !_canInteract()))
                DisarmRally();

            if (vm.HUDmain != null && !ReferenceEquals(vm.HUDmain, _main)) AttachMain(vm.HUDmain);
            if (vm.HUDBuildingPanel != null && !ReferenceEquals(vm.HUDBuildingPanel, _buildings))
                AttachBuildings(vm.HUDBuildingPanel);

            if (_customToggle != null)
            {
                bool editor = vm.IsMapEditorMode;
                bool visible = vm.Show_HUD_Main && EditorUnitsTabActive && (_canEdit() || HobilarCanEdit);
                _customToggle.Visibility = visible ? Visibility.Visible : Visibility.Hidden;
                _customToggle.Content = (_editorExpanded ? "- " : "+ ") + "Custom";
                _customPanel.Visibility = visible && _editorExpanded ? Visibility.Visible : Visibility.Hidden;
                _unitButton.Visibility = editor ? Visibility.Visible : Visibility.Collapsed;
                _unitButton.IsEnabled = EditorUnitsTabActive && _canEdit() && _runRangerUnitPlacement != null;
                if (_hobilarUnitButton != null)
                {
                    _hobilarUnitButton.Visibility = editor && HobilarUiReady ? Visibility.Visible : Visibility.Collapsed;
                    _hobilarUnitButton.IsEnabled = EditorUnitsTabActive && HobilarCanEdit;
                    _customPanel.Width = HobilarUiReady
                        ? HobilarUiPolicy.WithHobilarPopupWidth : HobilarUiPolicy.RangerOnlyPopupWidth;
                }
            }

            if (_roster == null) return;
            int selected = SelectedBuildingId();
            bool show = CanShowRecruitment(selected);
            _roster.Show(show, _expandedRecruitment);
            if (show)
            {
                // The expanded controls are children of this native panel, so never hide it.
                // Preserve the native visibility bindings and enabled-state machinery beneath them.
                _buildings.RefBarracksPanel.Visibility = Visibility.Visible;
                SetNativeBarracksPresentation(_expandedRecruitment);
                RefreshRosterOrder();
                foreach (BarracksRosterEntry entry in EuropeanBarracksCatalog.Entries)
                    _roster.SetCardState(entry.Key, IsEntryAvailable(entry, selected), EntryImage(entry));
                RefreshRecruitmentDetails(selected);
                RefreshCardRallyControls(selected);
            }
            else if (_showedRangerPanel)
            {
                ClearNativeHover();
                SetNativeBarracksPresentation(false);
                if (vm.Show_HUD_Building && GameData.Instance.app_sub_mode == 1)
                    _buildings.RefBarracksPanel.Visibility = Visibility.Visible;
            }
            _showedRangerPanel = show;
        }

        private unsafe bool CanShowRecruitment(int selected)
        {
            MainViewModel vm = MainViewModel.Instance;
            if (_disposed || vm == null || vm.IsMapEditorMode || !_canInteract() || !vm.Show_HUD_Building ||
                GameData.Instance == null || GameData.Instance.app_sub_mode != 1 || selected <= 0 ||
                !_isRangerBarracks(selected)) return false;
            return GameBuildingManagerAPI.Instance.TryGetBuildingById(selected, out GameBuilding* building) &&
                building != null && building->r_GlobalId != 0 && building->r_AliveState == AliveState.IsAlive &&
                building->r_BuildingType == eStructs.STRUCT_BARRACKS_STONE &&
                building->r_PlayerIdOwner == GamePlayerManagerAPI.Instance.GetLocalPlayerId();
        }

        private static string GetRecruitmentCostText()
        {
            return FormatRecruitmentCosts(RangerBalancePolicy.GoldCost, RangerBalancePolicy.RecruitmentGoods);
        }

        private static string FormatRecruitmentCosts(int gold, UnitGoodCosts costs)
        {
            return gold + " gold + " + FormatGoodsRequirements(costs);
        }

        /// <summary>Equipment and peasant only, in slot order, e.g. "1 bow + 1 sword + 1 peasant".</summary>
        private static string FormatGoodsRequirements(UnitGoodCosts costs)
        {
            var counts = new Dictionary<eGoods32, int>();
            var order = new List<eGoods32>();
            foreach (eGoods32 good in new[] { costs.cost1, costs.cost2, costs.cost3, costs.cost4 })
            {
                if (good == eGoods32.STORED_NULL) continue;
                if (counts.TryGetValue(good, out int count)) counts[good] = count + 1;
                else { counts.Add(good, 1); order.Add(good); }
            }
            var requirements = new List<string>();
            foreach (eGoods32 good in order)
                requirements.Add(counts[good] + " " + GoodLabel(good, counts[good]));
            requirements.Add("1 peasant");
            return string.Join(" + ", requirements);
        }

        private static string GoodLabel(eGoods32 good, int count)
        {
            switch (good)
            {
                case eGoods32._SE_REQUIRE_HORSE: return count == 1 ? "horse from a stable" : "horses from stables";
                case eGoods32.STORED_WOOD_LOGS: return count == 1 ? "wood log" : "wood logs";
                case eGoods32.STORED_WOOD_PLANKS: return count == 1 ? "wood plank" : "wood planks";
                case eGoods32.STORED_RAW_HOPS: return "hops";
                case eGoods32.STORED_STONE_BLOCKS: return count == 1 ? "stone block" : "stone blocks";
                case eGoods32.STORED_COW_HIDES: return count == 1 ? "cow hide" : "cow hides";
                case eGoods32.STORED_IRON_INGOTS: return count == 1 ? "iron ingot" : "iron ingots";
                case eGoods32.STORED_PITCH_RAW: return "raw pitch";
                case eGoods32.STORED_PITCH_REFINED: return "pitch";
                case eGoods32.STORED_RAW_WHEAT: return "wheat";
                case eGoods32.STORED_FOOD_BREAD: return "bread";
                case eGoods32.STORED_FOOD_CHEESE: return "cheese";
                case eGoods32.STORED_FOOD_MEAT: return "meat";
                case eGoods32.STORED_FOOD_FRUIT: return "fruit";
                case eGoods32.STORED_FOOD_ALE: return "ale";
                case eGoods32.STORED_GOLD: return "gold";
                case eGoods32.STORED_FLOUR: return "flour";
                case eGoods32.STORED_BOWS: return count == 1 ? "bow" : "bows";
                case eGoods32.STORED_CROSSBOWS: return count == 1 ? "crossbow" : "crossbows";
                case eGoods32.STORED_SPEARS: return count == 1 ? "spear" : "spears";
                case eGoods32.STORED_PIKES: return count == 1 ? "pike" : "pikes";
                case eGoods32.STORED_MACES: return count == 1 ? "mace" : "maces";
                case eGoods32.STORED_SWORDS: return count == 1 ? "sword" : "swords";
                case eGoods32.STORED_LEATHER_ARMOUR: return count == 1 ? "set of leather armour" : "sets of leather armour";
                case eGoods32.STORED_METAL_ARMOUR: return count == 1 ? "set of metal armour" : "sets of metal armour";
                default: return count == 1 ? "unrecognized requirement" : "unrecognized requirements";
            }
        }

        private void AttachMain(HUD_Main hud)
        {
            RemoveCustomPanel();
            _main = hud;
            _mainRoot = hud.FindName("LayoutRoot") as Grid;
            if (_mainRoot == null) throw new InvalidOperationException("HUD_Main.LayoutRoot was not found.");
            LoadIcons();
            _customToggle = MakeButton("+ Custom", 76, 20);
            _customToggle.FontSize = 11;
            _customToggle.Margin = new Thickness(278, 112, 0, 0);
            _customToggle.Click += delegate
            {
                if (MainViewModel.Instance.IsMapEditorMode) _editorExpanded = !_editorExpanded;
            };
            _customPanel = new Grid
            {
                Width = HobilarUiPolicy.RangerOnlyPopupWidth, Height = HobilarUiPolicy.PopupHeight,
                Margin = new Thickness(284, 44, 0, 0),
                HorizontalAlignment = HorizontalAlignment.Left, VerticalAlignment = VerticalAlignment.Top,
                Background = new SolidColorBrush(Color.FromArgb(248, 35, 42, 30)),
                Visibility = Visibility.Hidden
            };
            // Editor-only content does not consume native building or troop slots.
            var catalog = _editorCatalog = new StackPanel { Orientation = Orientation.Horizontal, Margin = new Thickness(4) };
            // GUI-09. Use the Barracks card portrait here, not the small flat `ranger-icon.png`.
            // That portrait is the full-body render that already carries the player's team colour,
            // so the editor placement button matches the unit it places instead of showing a
            // neutral icon. Falls back to the old icon if the portrait is unavailable.
            _unitButton = MakeCatalogButton("Ranger", _rangerBarracksIcon ?? _rangerIcon);
            _unitButtonImage = (_unitButton.Content as StackPanel)?.Children.Count > 0
                ? (_unitButton.Content as StackPanel).Children[0] as Image : null;
            _unitButton.Click += PlaceRangerClicked;
            catalog.Children.Add(_unitButton);
            if (_hobilarRoute?.IsConfigured == true)
            {
                _hobilarUnitButton = MakeCatalogButton("Hobilar", _hobilarEditorIcon);
                _hobilarEditorImage = (Image)((StackPanel)_hobilarUnitButton.Content).Children[0];
                _hobilarUnitButton.Click += delegate { BeginHobilarUnitPlacement(); };
                _hobilarUnitButton.Visibility = Visibility.Collapsed;
                catalog.Children.Add(_hobilarUnitButton);
            }
            else _hobilarUnitButton = null;
            _customPanel.Children.Add(catalog);
            Panel.SetZIndex(_customToggle, 100);
            Panel.SetZIndex(_customPanel, 100);
            _mainRoot.Children.Add(_customToggle);
            _mainRoot.Children.Add(_customPanel);
        }

        private void AttachBuildings(HUD_Buildings hud)
        {
            SetNativeBarracksPresentation(false);
            if (_buildingRoot != null && _roster != null) _buildingRoot.Children.Remove(_roster.Root);
            _nativeBarracksChildren.Clear();
            _buildings = hud;
            _showedRangerPanel = false;
            _buildingRoot = hud.RefBarracksPanel;
            if (_buildingRoot == null) throw new InvalidOperationException("HUD_Buildings.RefBarracksPanel was not found.");
            for (int i = 0; i < _buildingRoot.Children.Count; i++)
            {
                UIElement child = _buildingRoot.Children[i];
                NativeChildKind kind = ClassifyNativeBarracksChild(child, i);
                _nativeBarracksChildren.Add(child, new NativeChildPresentation
                {
                    Opacity = child.Opacity, IsHitTestVisible = child.IsHitTestVisible,
                    Kind = kind,
                    OriginalFrameSource = kind == NativeChildKind.Frame ? ((Image)child).Source : null
                });
            }
            LoadIcons();
            _roster = new EuropeanBarracksView(key => TryActivateRecruitmentEntry(key),
                HoverRecruitmentEntry, SetExpandedRecruitment, () => TrySetNativeRally(_detailEntryKey),
                key => TrySetNativeRally(key));
            _buildingRoot.Children.Add(_roster.Root);
            _log.LogInfo("European Barracks catalog attached INSIDE native BarracksPanel: 14 named entries; Hobilar requires an explicit typed route; Standard keeps all native controls.");
        }

        private void SetNativeBarracksPresentation(bool expanded)
        {
            foreach (var pair in _nativeBarracksChildren)
            {
                if (pair.Value.Kind == NativeChildKind.Frame)
                {
                    // Swap only the existing background image, leaving native equipment above
                    // it in the same visual tree and restoring the exact source for Standard.
                    var frame = (Image)pair.Key;
                    ImageSource source = expanded && _nativeExpandedBackground != null
                        ? _nativeExpandedBackground : pair.Value.OriginalFrameSource;
                    if (!Equals(frame.Source, source)) frame.Source = source;
                    continue;
                }
                // Do not assign even a restored value to equipment/count/help children: some
                // have live Opacity bindings, and a local assignment would replace that binding.
                if (!pair.Value.OwnedByRoster) continue;
                pair.Key.Opacity = expanded ? 0 : pair.Value.Opacity;
                pair.Key.IsHitTestVisible = expanded ? false : pair.Value.IsHitTestVisible;
            }
        }

        private NativeChildKind ClassifyNativeBarracksChild(UIElement child, int childIndex)
        {
            foreach (BarracksRosterEntry entry in EuropeanBarracksCatalog.Entries)
            {
                if (entry.Kind != BarracksEntryKind.Native) continue;
                // NativeVisual resolves the seven exact HUD_Buildings RefRecruit* fields;
                // their XAML names are BarracksArcher/.../BarracksKnight, not arbitrary images.
                if (child is ToggleButton && Equals(child, NativeVisual(entry))) return NativeChildKind.Portrait;
                if (child is Button button && button.CommandParameter is string command)
                {
                    if (StringComparer.Ordinal.Equals(command, entry.NativeCommand)) return NativeChildKind.RecruitHitbox;
                    if (StringComparer.Ordinal.Equals(command, entry.RallyCommand)) return NativeChildKind.Rally;
                }
            }
            // The stock BarracksPanel's first XAML child is the unnamed UI-HUD 005 frame.
            // Only its image source may change; native frame layout/opacity remain untouched.
            return childIndex == 0 && child is Image ? NativeChildKind.Frame : NativeChildKind.Untouched;
        }

        private void RefreshRosterOrder()
        {
            lock (_engineLock)
            {
                foreach (BarracksRosterEntry entry in EuropeanBarracksCatalog.Entries)
                {
                    if (!entry.Implemented || entry.Kind == BarracksEntryKind.Hobilar) continue;
                    int gold;
                    UnitGoodCosts goods;
                    if (entry.Kind == BarracksEntryKind.Ranger)
                    {
                        gold = RangerBalancePolicy.GoldCost;
                        goods = RangerBalancePolicy.RecruitmentGoods;
                    }
                    else
                    {
                        var type = (eChimps)(int)MainViewModel.Instance.getChimpEnum(entry.NativeCommand);
                        gold = GameUnitManagerAPI.Instance.GetUnitGoldCost(type);
                        goods = GameUnitManagerAPI.Instance.GetUnitGoodCosts(type);
                    }
                    int count = 0;
                    foreach (eGoods32 good in new[] { goods.cost1, goods.cost2, goods.cost3, goods.cost4 })
                        if (good != eGoods32.STORED_NULL) count++;
                    _entryPrices[entry.Key] = new BarracksEntryPrice { Gold = gold, EquipmentCount = count };
                }
                if (HobilarUiReady)
                    _entryPrices[EuropeanBarracksCatalog.HobilarKey] = new BarracksEntryPrice
                    {
                        Gold = _hobilarRoute.GetGoldCost(),
                        EquipmentCount = HobilarUiPolicy.EquipmentRequirementCount
                    };
                else _entryPrices.Remove(EuropeanBarracksCatalog.HobilarKey);
            }
            // Recruitment prices still refresh from the game, but the author's Barracks
            // sequence is fixed and never rearranges when a config changes a price.
            _roster.SetOrder(EuropeanBarracksCatalog.Entries);
        }

        private void LoadIcons()
        {
            string nativeBackgroundPath = Path.Combine(Path.GetDirectoryName(_rangerIconPath), "barracks-expanded-native.png");
            if (_nativeExpandedBackground == null && File.Exists(nativeBackgroundPath))
                _nativeExpandedBackground = MainViewModel.Instance.LoadImageFile(File.ReadAllBytes(nativeBackgroundPath));
            if (_rangerIcon == null && File.Exists(_rangerIconPath))
                _rangerIcon = MainViewModel.Instance.LoadImageFile(File.ReadAllBytes(_rangerIconPath));
            string assets = Path.GetDirectoryName(_rangerIconPath);
            if (_rangerRecruitmentIcon == null)
            {
                if (!string.IsNullOrEmpty(_rangerRecruitmentIconPath) && File.Exists(_rangerRecruitmentIconPath))
                    _rangerRecruitmentIcon = LoadTeamIcon(_rangerRecruitmentIconPath,
                        Sibling(_rangerRecruitmentIconPath, "-neutral"), Sibling(_rangerRecruitmentIconPath, "-team"));
                else _rangerRecruitmentIcon = _rangerIcon;
            }
            string barracksIconPath = Path.Combine(assets, "ranger-barracks-fullbody.png");
            string barracksTeamPath = Path.Combine(assets, "ranger-barracks-fullbody-team.png");
            if (_rangerBarracksIcon == null && File.Exists(barracksIconPath))
                _rangerBarracksIcon = LoadTeamIcon(barracksIconPath, Path.Combine(assets, "ranger-barracks-fullbody-neutral.png"), barracksTeamPath);
            string barracksHoverPath = Path.Combine(assets, "ranger-barracks-fullbody-hover.png");
            if (_rangerBarracksHoverIcon == null && File.Exists(barracksHoverPath))
                _rangerBarracksHoverIcon = LoadTeamIcon(barracksHoverPath, Path.Combine(assets, "ranger-barracks-fullbody-hover-neutral.png"), barracksTeamPath);
        }

        /// <summary>
        /// GUI-10. The Ranger's portraits in the player's team colour. Native re-points its own portrait
        /// bindings when the colour is set; these are plain files, so without this they stayed red.
        /// Falls back to the approved red original if the tinter is unavailable.
        /// </summary>
        public TeamColourIcons TeamIcons
        {
            get => _teamIcons;
            set
            {
                if (_teamIcons != null) _teamIcons.Changed -= OnTeamColourChanged;
                _teamIcons = value;
                if (_teamIcons != null) _teamIcons.Changed += OnTeamColourChanged;
            }
        }
        private TeamColourIcons _teamIcons;

        private ImageSource LoadTeamIcon(string red, string neutral, string team) =>
            _teamIcons?.Get(new TeamIcon(red, neutral, team)) ?? MainViewModel.Instance.LoadImageFile(File.ReadAllBytes(red));

        /// <summary>
        /// GUI-10 headless check. Switches the player colour to Blue through the game's own
        /// UpdateUITroopSprites, requires the Barracks card, hover and editor button to receive a new,
        /// tinted image, then switches back to Red and requires the approved original back.
        /// Throws on any failure so the editor gate fails loudly.
        /// </summary>
        internal string TeamColourSelfTest()
        {
            if (_teamIcons == null) throw new InvalidOperationException("GUI-10: team-colour tinter not installed.");
            MainViewModel vm = MainViewModel.Instance ?? throw new InvalidOperationException("GUI-10: no MainViewModel.");
            LoadIcons();
            ImageSource redCard = _rangerBarracksIcon, redButton = _unitButtonImage?.Source;
            int before = _teamIcons.UiColour;
            vm.UpdateUITroopSprites(4, false);   // 4 = Blue in native UI order
            try
            {
                if (_teamIcons.UiColour != 4) throw new InvalidOperationException("GUI-10: colour hook did not observe Blue.");
                if (_rangerBarracksIcon == null || ReferenceEquals(_rangerBarracksIcon, redCard))
                    throw new InvalidOperationException("GUI-10: Barracks card kept the red image under Blue.");
                if (_rangerBarracksHoverIcon == null) throw new InvalidOperationException("GUI-10: no hover image under Blue.");
                if (_unitButtonImage != null && ReferenceEquals(_unitButtonImage.Source, redButton))
                    throw new InvalidOperationException("GUI-10: editor button kept the red image under Blue.");
            }
            finally { vm.UpdateUITroopSprites(before < 1 ? 1 : before, false); }
            return "teamColourIcons=blue card+hover+editor button re-tinted, restored ui=" + _teamIcons.UiColour +
                   ", tints=" + _teamIcons.TintCount;
        }

        private static string Sibling(string path, string suffix) =>
            Path.Combine(Path.GetDirectoryName(path), Path.GetFileNameWithoutExtension(path) + suffix + Path.GetExtension(path));

        private void OnTeamColourChanged()
        {
            if (_disposed || MainViewModel.Instance == null) return;
            // Drop the cached portraits and reload them in the new colour, then repaint every place
            // the Ranger's picture is shown: the Barracks card, its detail panel and the editor button.
            _rangerBarracksIcon = _rangerBarracksHoverIcon = null;
            if (!ReferenceEquals(_rangerRecruitmentIcon, _rangerIcon)) _rangerRecruitmentIcon = null;
            LoadIcons();
            RefreshCardPortrait(EuropeanBarracksCatalog.RangerKey);
            RefreshRecruitmentDetails(SelectedBuildingId());
            if (_unitButtonImage != null) _unitButtonImage.Source = _rangerBarracksIcon ?? _rangerIcon;
        }

        private void RefreshHobilarIcons(MainViewModel vm)
        {
            if (_hobilarRoute?.IsConfigured != true) return;
            bool ready = false;
            try
            {
                if (!_hobilarArtFailed) ready = _hobilarTeamIcons.TryRefresh(vm);
            }
            catch (Exception ex)
            {
                _hobilarArtFailed = true;
                _hobilarTeamIcons.Invalidate();
                _log.LogWarning("Hobilar neutral/team-mask art failed validation; its route remains disabled: " + ex.Message);
            }
            ImageSource barracks = ready ? _hobilarTeamIcons.Barracks : null;
            ImageSource hover = ready ? _hobilarTeamIcons.Hover : null;
            ImageSource editor = ready ? _hobilarTeamIcons.Editor : null;
            bool changed = !ReferenceEquals(_hobilarBarracksIcon, barracks) ||
                !ReferenceEquals(_hobilarBarracksHoverIcon, hover) ||
                !ReferenceEquals(_hobilarEditorIcon, editor);
            _hobilarBarracksIcon = barracks;
            _hobilarBarracksHoverIcon = hover;
            _hobilarEditorIcon = editor;
            if (!changed) return;
            if (_hobilarEditorImage != null) _hobilarEditorImage.Source = editor;
            RefreshCardPortrait(EuropeanBarracksCatalog.HobilarKey);
        }

        /// <summary>Headless gate: the price a live Hobilar card shows (typed route gold + UNIT-05f goods).</summary>
        internal bool TryGetHobilarPrice(out int gold, out UnitGoodCosts goods)
        {
            gold = -1; goods = default(UnitGoodCosts);
            if (!HobilarUiReady) return false;
            gold = _hobilarRoute.GetGoldCost();
            goods = HobilarGoods;
            return gold >= 0;
        }

        // REL-01: the public build has no Hobilar recruitment; its (never shown) card prices read nothing.
#if RANGER_RELEASE
        private static UnitGoodCosts HobilarGoods => default(UnitGoodCosts);
#else
        private static UnitGoodCosts HobilarGoods => NativeHobilarRecruitment.HobilarGoods;
#endif
        private bool HobilarUiReady
        {
            get
            {
                if (_disposed || _hobilarRoute?.ServicesReady != true || !_hobilarTeamIcons.Ready ||
                    _hobilarBarracksIcon == null || _hobilarBarracksHoverIcon == null ||
                    _hobilarEditorIcon == null) return false;
                return true;
            }
        }

        private bool HobilarCanEdit
        {
            get
            {
                if (!HobilarUiReady) return false;
                try { return _hobilarRoute.CanEdit(); }
                catch (Exception) { return false; }
            }
        }

        private static Button MakeButton(string label, float width, float height)
        {
            return new Button
            {
                Content = label, Width = width, Height = height, FontSize = 14,
                Padding = new Thickness(3, 1, 3, 1),
                HorizontalAlignment = HorizontalAlignment.Left, VerticalAlignment = VerticalAlignment.Top,
                Background = new SolidColorBrush(Color.FromArgb(255, 79, 91, 48)),
                Foreground = new SolidColorBrush(Color.FromArgb(255, 255, 242, 202)),
                Visibility = Visibility.Hidden
            };
        }

        private static Button MakeCatalogButton(string title, ImageSource icon)
        {
            var button = MakeButton(title, 56, 57);
            button.Visibility = Visibility.Visible;
            button.Margin = new Thickness(0);
            var row = new StackPanel { Orientation = Orientation.Vertical };
            // Match the native56x57 building-button footprint, keeping the editor icon distinct.
            row.Children.Add(new Image { Source = icon, Width = 48, Height = 38, Stretch = Stretch.Uniform });
            row.Children.Add(new TextBlock
            {
                Text = title, FontSize = 10, Width = 48, TextAlignment = TextAlignment.Center,
                VerticalAlignment = VerticalAlignment.Center,
                Foreground = new SolidColorBrush(Color.FromArgb(255, 255, 242, 202))
            });
            button.Content = row;
            return button;
        }

        /// <summary>Legacy fixture compatibility only. No Ranger Barracks card is exposed in the UI.</summary>
        public bool BeginRangerBarracksPlacement()
        {
            bool editor = MainViewModel.Instance.IsMapEditorMode;
            if (!(editor ? _canEdit() : _canInteract()) ||
                !MainViewModel.Instance.CanPlaceMapper("STRUCT_BARRACKS_STONE")) return false;
            _armingMapper = BarracksMapper;
            try { EditorDirector.instance.placeBuildingInteraction(global::Enums.eMappers.MAPPER_BARRACKS_STONE); }
            finally { _armingMapper = 0; }
            return _armedMapper == BarracksMapper;
        }

        private void PlaceRangerClicked(object sender, RoutedEventArgs args)
        {
            BeginRangerUnitPlacement();
        }

        /// <summary>The same placement command used by the map-editor Ranger tile.</summary>
        public bool BeginRangerUnitPlacement()
        {
            if (!_canEdit() || !EditorUnitsTabActive || _runRangerUnitPlacement == null) return false;
            _armingMapper = RangerMapper;
            _armingVariantKey = EuropeanBarracksCatalog.RangerKey;
            try { EditorDirector.instance.placeBuildingInteraction(global::Enums.eMappers.MAPPER_PEOPLE_ARCHERS); }
            finally { _armingMapper = 0; _armingVariantKey = null; }
            return _armedMapper == RangerMapper && _armedVariantKey == EuropeanBarracksCatalog.RangerKey;
        }

        /// <summary>Arms mapper 276 only with the exact Hobilar key and a live typed route.</summary>
        public bool BeginHobilarUnitPlacement()
        {
            if (!HobilarCanEdit || !EditorUnitsTabActive) return false;
            _armingMapper = HobilarMapper;
            _armingVariantKey = EuropeanBarracksCatalog.HobilarKey;
            try { EditorDirector.instance.placeBuildingInteraction(global::Enums.eMappers.MAPPER_PEOPLE_KNIGHTS); }
            finally { _armingMapper = 0; _armingVariantKey = null; }
            return _armedMapper == HobilarMapper && _armedVariantKey == EuropeanBarracksCatalog.HobilarKey;
        }

        public bool CustomCatalogAttached => _customPanel != null && _unitButton != null;
        public bool RangerIconLoaded => _rangerIcon != null;
        public bool RangerRecruitmentIconLoaded => _rangerRecruitmentIcon != null;
        /// <summary>Stock European Units tab: NewBuildScreenMETroops sets SubMode26/buildScreen16.
        /// MEMode1 is shared by all construction tabs and alone is not a Units-tab check.</summary>
        public bool EditorUnitsTabActive
        {
            get
            {
                MainViewModel vm = MainViewModel.Instance;
                return vm != null && HobilarUiPolicy.IsEuropeanEditorUnitsTab(
                    vm.IsMapEditorMode, vm.MEMode, vm.SubMode, vm.buildScreenID);
            }
        }

        private ToggleButton NativeVisual(BarracksRosterEntry entry)
        {
            if (_buildings == null || entry == null) return null;
            switch (entry.NativeIndex)
            {
                case 0: return _buildings.RefRecruitArcherButton;
                case 1: return _buildings.RefRecruitSpearmanButton;
                case 2: return _buildings.RefRecruitMacemanButton;
                case 3: return _buildings.RefRecruitXBowmanButton;
                case 4: return _buildings.RefRecruitPikemanButton;
                case 5: return _buildings.RefRecruitSwordsmanButton;
                case 6: return _buildings.RefRecruitKnightButton;
                default: return null;
            }
        }

        private ImageSource EntryImage(BarracksRosterEntry entry)
        {
            if (entry == null) return null;
            bool hovered = _hoveredEntryKey == entry.Key;
            if (entry.Kind == BarracksEntryKind.Ranger)
                return (hovered ? _rangerBarracksHoverIcon : null) ?? _rangerBarracksIcon ?? _rangerRecruitmentIcon;
            if (entry.Kind == BarracksEntryKind.Hobilar)
                return HobilarUiReady ? (hovered ? _hobilarBarracksHoverIcon : null) ?? _hobilarBarracksIcon : null;
            ToggleButton native = NativeVisual(entry);
            return native != null ? (hovered ? PropEx.GetSprite2(native) as ImageSource : null)
                ?? PropEx.GetSprite1(native) as ImageSource : null;
        }

        private bool NativeTypeAllowed(BarracksRosterEntry entry)
        {
            var available = GameData.Instance?.lastGameState?.troop_types_available;
            if (entry.Kind != BarracksEntryKind.Native || available == null || entry.AvailabilityIndex < 0 ||
                entry.AvailabilityIndex >= available.Length || available[entry.AvailabilityIndex] <= 0) return false;
            MainViewModel vm = MainViewModel.Instance;
            switch (entry.NativeIndex)
            {
                case 0: return vm.Show_BarracksArcher;
                case 1: return vm.Show_BarracksSpearman;
                case 2: return vm.Show_BarracksMaceman;
                case 3: return vm.Show_BarracksXbowman;
                case 4: return vm.Show_BarracksPikeman;
                case 5: return vm.Show_BarracksSwordsman;
                case 6: return vm.Show_BarracksKnight;
                default: return false;
            }
        }

        private bool IsEntryAvailable(BarracksRosterEntry entry, int buildingId)
        {
            if (entry == null || !entry.Implemented || !CanShowRecruitment(buildingId)) return false;
            if (entry.Kind == BarracksEntryKind.Native)
                return NativeTypeAllowed(entry) && NativeVisual(entry)?.IsEnabled == true;
            if (entry.Kind == BarracksEntryKind.Hobilar)
            {
                if (!HobilarUiReady || !_entryPrices.ContainsKey(EuropeanBarracksCatalog.HobilarKey) ||
                    !NativeTypeAllowed(EuropeanBarracksCatalog.Find("native:knight"))) return false;
                try { return _hobilarRoute.CanRecruit(buildingId); }
                catch (Exception ex)
                {
                    if (!_hobilarQueryWarning)
                    {
                        _hobilarQueryWarning = true;
                        _log.LogWarning("Hobilar recruit query failed; its card stays disabled: " + ex.Message);
                    }
                    return false;
                }
            }
            if (!NativeTypeAllowed(EuropeanBarracksCatalog.Find("native:archer"))) return false;
            return _canRecruitRanger != null ? _canRecruitRanger(buildingId) :
                _buildings.RefRecruitArcherButton.IsEnabled &&
                RangerBalancePolicy.CanAfford(GamePlayerManagerAPI.Instance.GetLocalPlayerId());
        }

        private string EntryStatus(BarracksRosterEntry entry, int buildingId)
        {
            if (entry.Kind == BarracksEntryKind.Planned ||
                (entry.Kind == BarracksEntryKind.Hobilar && !HobilarUiReady)) return "Coming later";
            if (entry.Kind == BarracksEntryKind.Reserved) return "Future slot";
            if (!CanShowRecruitment(buildingId)) return "Select an owned Barracks";
            if (entry.Kind == BarracksEntryKind.Native && !NativeTypeAllowed(entry)) return "Unavailable in this mission";
            if (entry.Kind == BarracksEntryKind.Hobilar &&
                !NativeTypeAllowed(EuropeanBarracksCatalog.Find("native:knight"))) return "Unavailable in this mission";
            return IsEntryAvailable(entry, buildingId) ? "Ready to recruit" : "Currently unavailable";
        }

        /// <summary>The actual card-click path. True means dispatched, not that recruitment completed.
        /// Planned/reserved entries cannot call native code even if invoked directly by a harness.</summary>
        public bool TryActivateRecruitmentEntry(string key)
        {
            BarracksRosterEntry entry = EuropeanBarracksCatalog.Find(key);
            int selected = SelectedBuildingId();
            if (_roster == null || !_expandedRecruitment || !IsEntryAvailable(entry, selected)) return false;
            _detailEntryKey = key;
            if (entry.Kind == BarracksEntryKind.Native)
            {
                MainViewModel vm = MainViewModel.Instance;
                if (vm.ButtonCreateTroopCommand == null || !vm.ButtonCreateTroopCommand.CanExecute(entry.NativeCommand)) return false;
                // Preserve the native quantity modifiers, scenario rules and real native action.
                vm.ButtonCreateTroopCommand.Execute(entry.NativeCommand);
            }
            else if (entry.Kind == BarracksEntryKind.Ranger)
            {
                // The integrated runtime replaces this fallback action with its exact selected-
                // building native purchase. Never invoke an additional MakeTroop afterward.
                _runRangerRecruitment(() => EngineInterface.GameAction(global::Enums.GameActionCommand.MakeTroop,
                    1, (int)global::Enums.eChimps.CHIMP_TYPE_ARCHER));
            }
            else if (entry.Kind == BarracksEntryKind.Hobilar)
            {
                // No native Knight fallback: that would buy the wrong unit and could tag an
                // unrelated Knight. The injected callback owns the exact typed purchase.
                _hobilarRoute.Recruit(selected);
            }
            else return false;
            RecruitmentEntryDispatched?.Invoke(entry.Key, selected);
            return true;
        }

        internal void HoverRecruitmentEntry(string key, bool entered)
        {
            BarracksRosterEntry entry = EuropeanBarracksCatalog.Find(key);
            if (entry == null || !_expandedRecruitment || !CanShowRecruitment(SelectedBuildingId())) return;
            if (entered)
            {
                ClearNativeHover();
                _detailEntryKey = key;
                _hoveredEntryKey = key;
                if (entry.Kind == BarracksEntryKind.Native)
                {
                    MainViewModel.Instance.ButtonTroopCreateEnterCommand?.Execute(entry.HoverName);
                    _nativeHoveredKey = key;
                }
                else if (entry.Kind == BarracksEntryKind.Ranger)
                {
                    // These native bound highlight layers are the same ones lit by Archer
                    // and Swordsman. Ranger consumes both items, so show both at once.
                    MainViewModel.Instance.Show_BarracksBows2 = true;
                    MainViewModel.Instance.Show_BarracksSwords2 = true;
                }
                else if (entry.Kind == BarracksEntryKind.Hobilar)
                {
                    // UNIT-05f: spear and leather armour only; the horse layer stays dark.
                    SetHobilarEquipmentHover(MainViewModel.Instance, true);
                }
                RefreshCardPortrait(key);
            }
            else if (_hoveredEntryKey == key) ClearNativeHover();
            RefreshRecruitmentDetails(SelectedBuildingId());
        }

        private void RefreshCardPortrait(string key)
        {
            if (_roster == null || key == null) return;
            if (_roster.Images.TryGetValue(key, out Image image))
                image.Source = EntryImage(EuropeanBarracksCatalog.Find(key));
        }

        private void ClearNativeHover()
        {
            string previousKey = _hoveredEntryKey;
            BarracksRosterEntry previous = EuropeanBarracksCatalog.Find(_nativeHoveredKey);
            _hoveredEntryKey = null;
            _nativeHoveredKey = null;
            if (previous != null) MainViewModel.Instance?.ButtonTroopCreateLeaveCommand?.Execute(previous.HoverName);
            if (previousKey == EuropeanBarracksCatalog.RangerKey && MainViewModel.Instance != null)
            {
                MainViewModel.Instance.Show_BarracksBows2 = false;
                MainViewModel.Instance.Show_BarracksSwords2 = false;
            }
            if (previousKey == EuropeanBarracksCatalog.HobilarKey && MainViewModel.Instance != null)
                SetHobilarEquipmentHover(MainViewModel.Instance, false);
            HideVariantTroopPopup();
            RefreshCardPortrait(previousKey);
        }

        /// <summary>
        /// GUI-11: the native Barracks hover popup, driven for the Ranger and Hobilar cards.
        /// Native <c>MainViewModel.ButtonEnterCreateTroop</c> (bound as ButtonTroopCreateEnterCommand)
        /// calls <c>setCreateTroopText</c>, which writes the bound strings TroopNameCostText
        /// (TEXT_CHIMP_NAMES name), TroopCostText (" " + gold + "  ") and TroopNameCostText2, then
        /// shows <c>HUD_Buildings.RefTroopNameText</c> (XAML TroopNameText) and
        /// <c>RefTroopCostsText</c> (XAML TroopCostsText: TEXT_IN_BARRACKS_003 + TroopCostText +
        /// UISprites F001 gold icon). We write the same properties and show the same two
        /// TextBlocks, so the style is the native one by construction. There is no chimp ID or
        /// TEXT_CHIMP_NAMES row for these units, so the name is the catalog name and the second
        /// line carries the equipment requirement (native puts its Shift/Ctrl hints there; these
        /// cards buy one unit). Gold and goods are read from the exact values the purchase uses.
        /// FatControler re-runs ButtonEnterCreateTroop each frame only while lastTroopBuildOver is
        /// non-empty and lastTroopBuildChimp is a real chimp; both stay cleared here, so native
        /// never overwrites these strings with an Archer's or Knight's.
        /// </summary>
        private void RefreshVariantTroopPopup()
        {
            MainViewModel vm = MainViewModel.Instance;
            if (_buildings == null || vm == null) return;
            BarracksRosterEntry entry = EuropeanBarracksCatalog.Find(_hoveredEntryKey);
            if (!TryGetVariantPopupCost(entry, out int gold, out UnitGoodCosts goods))
            {
                HideVariantTroopPopup();
                return;
            }
            vm.TroopNameCostText = entry.Name;
            vm.TroopCostText = " " + gold + "  ";
            vm.TroopNameCostText2 = FormatGoodsRequirements(goods);
            SetVisibility(_buildings.RefTroopHelpText, Visibility.Hidden);
            SetVisibility(_buildings.RefTroopNameText, Visibility.Visible);
            SetVisibility(_buildings.RefTroopCostsText, Visibility.Visible);
            _variantPopupShown = true;
        }

        private bool TryGetVariantPopupCost(BarracksRosterEntry entry, out int gold, out UnitGoodCosts goods)
        {
            gold = 0;
            goods = default(UnitGoodCosts);
            if (entry == null || !_expandedRecruitment) return false;
            if (entry.Kind == BarracksEntryKind.Ranger && entry.Implemented)
            {
                // Same values NativeRangerRecruitment writes into the carrier for the purchase.
                gold = RangerBalancePolicy.GoldCost;
                goods = RangerBalancePolicy.RecruitmentGoods;
                return true;
            }
            if (entry.Kind == BarracksEntryKind.Hobilar && HobilarUiReady)
            {
                // Same config delegate and goods table NativeHobilarRecruitment.WithKnightCosts pays with.
                gold = _hobilarRoute.GetGoldCost();
                goods = HobilarGoods;
                return gold >= 0;
            }
            return false;
        }

        private void HideVariantTroopPopup()
        {
            if (!_variantPopupShown) return;
            _variantPopupShown = false;
            MainViewModel vm = MainViewModel.Instance;
            if (vm != null)
            {
                // Mirror native ButtonLeaveCreateTroop's resets for the strings we wrote.
                vm.TroopCostText = "0";
                vm.TroopNameCostText2 = string.Empty;
            }
            if (_buildings == null) return;
            SetVisibility(_buildings.RefTroopNameText, Visibility.Hidden);
            SetVisibility(_buildings.RefTroopCostsText, Visibility.Hidden);
        }

        private static void SetVisibility(UIElement element, Visibility visibility)
        {
            if (element != null && element.Visibility != visibility) element.Visibility = visibility;
        }

        private static void SetHobilarEquipmentHover(MainViewModel vm, bool active)
        {
            HobilarHoverEquipment layers = active ? HobilarUiPolicy.HoverEquipment : HobilarHoverEquipment.None;
            vm.Show_BarracksSpears2 = (layers & HobilarHoverEquipment.Spear) != 0;
            vm.Show_BarracksLeatherArmour2 = (layers & HobilarHoverEquipment.LeatherArmour) != 0;
            vm.Show_BarracksHorses2 = (layers & HobilarHoverEquipment.Horse) != 0;
        }

        private void RefreshRecruitmentDetails(int buildingId)
        {
            if (_roster == null) return;
            BarracksRosterEntry entry = EuropeanBarracksCatalog.Find(_detailEntryKey)
                ?? EuropeanBarracksCatalog.Find(EuropeanBarracksCatalog.RangerKey);
            _roster.DetailName.Text = entry.Name;
            _roster.DetailImage.Source = entry.Kind == BarracksEntryKind.Ranger
                ? _rangerRecruitmentIcon : EntryImage(entry);
            string cost = string.Empty;
            if (entry.Kind == BarracksEntryKind.Ranger) cost = GetRecruitmentCostText();
            else if (entry.Kind == BarracksEntryKind.Hobilar && HobilarUiReady)
                cost = FormatRecruitmentCosts(_hobilarRoute.GetGoldCost(), HobilarGoods);
            else if (entry.Kind == BarracksEntryKind.Native)
            {
                var type = (eChimps)(int)MainViewModel.Instance.getChimpEnum(entry.NativeCommand);
                lock (_engineLock)
                    cost = FormatRecruitmentCosts(GameUnitManagerAPI.Instance.GetUnitGoldCost(type),
                        GameUnitManagerAPI.Instance.GetUnitGoodCosts(type));
            }
            // GUI-03b: the cards carry no text, so this hover detail is the only place a unit's
            // name and cost appear - including the planned ones. A planned entry shows its
            // INTENDED requirement under a "Planned" heading so it can never be mistaken for a
            // live price; entries whose cost is still undecided show nothing rather than a guess.
            bool live = entry.Kind != BarracksEntryKind.Hobilar ? entry.Implemented : HobilarUiReady;
            _roster.DetailCost.Text = live ? "Per unit:\n" + cost
                : string.IsNullOrEmpty(entry.PlannedCost) ? string.Empty
                : "Planned:\n" + entry.PlannedCost;
            string status = EntryStatus(entry, buildingId);
            _roster.Footer.Text = entry.Name + " — " + status +
                (entry.Kind == BarracksEntryKind.Native ? "  ·  Shift: 5 / Ctrl: maximum" : string.Empty);
            // RALLY-01: variant cards offer the control too; their clicks are captured into the
            // variant's own flag (or, without native support, keep the carrier's flag as before).
            BarracksRosterEntry rallySource = RallySource(entry);
            bool nativeRally = rallySource != null && NativeTypeAllowed(rallySource);
            _roster.Rally.Visibility = nativeRally ? Visibility.Visible : Visibility.Hidden;
            _roster.Rally.IsEnabled = nativeRally;
            _roster.DetailNote.Text = nativeRally || (entry.Kind == BarracksEntryKind.Hobilar && live)
                ? string.Empty : entry.Note;
            // GUI-11: refreshed every frame with the details, so a config/balance change shows live.
            RefreshVariantTroopPopup();
        }

        /// <summary>
        /// The native entry whose MAPPER_PLACE_ASSEMBLY_POINT command an entry's flag button
        /// arms: itself for the seven natives, the carrier for a variant (Archer for the Ranger,
        /// Knight for a live Hobilar), null when the entry has no flag at all.
        /// </summary>
        private BarracksRosterEntry RallySource(BarracksRosterEntry entry)
        {
            if (entry == null) return null;
            switch (entry.Kind)
            {
                case BarracksEntryKind.Native: return entry;
                case BarracksEntryKind.Ranger: return EuropeanBarracksCatalog.Find("native:archer");
                case BarracksEntryKind.Hobilar: return HobilarUiReady ? EuropeanBarracksCatalog.Find("native:knight") : null;
                default: return null;
            }
        }

        private static string VariantKeyOf(BarracksRosterEntry entry)
        {
            if (entry == null) return null;
            if (entry.Kind == BarracksEntryKind.Ranger) return EuropeanBarracksCatalog.RangerKey;
            if (entry.Kind == BarracksEntryKind.Hobilar) return EuropeanBarracksCatalog.HobilarKey;
            return null;
        }

        /// <summary>
        /// Uses the same existing mapper strings as the seven original rally buttons. RALLY-01: a
        /// variant card arms its carrier's command with the variant key attached, so the flag the
        /// player then drops becomes the variant's own (see <c>NativeVariantRally</c>); the
        /// Archer's and the Knight's flags stay where they are.
        /// </summary>
        public bool TrySetNativeRally(string key)
        {
            BarracksRosterEntry entry = EuropeanBarracksCatalog.Find(key);
            if (_roster == null || entry == null || !_expandedRecruitment ||
                !CanShowRecruitment(SelectedBuildingId())) return false;
            BarracksRosterEntry commandSource = RallySource(entry);
            if (commandSource == null || commandSource.Kind != BarracksEntryKind.Native ||
                !NativeTypeAllowed(commandSource)) return false;
            string variantKey = VariantKeyOf(entry);
            UnitVariant variant = variantKey != null ? UnitVariants.Find(variantKey) : null;
            bool ownFlag = variant != null && variant.RallyCategory >= 0 && VariantRallyAvailable?.Invoke() == true;
            if (variantKey != null && !ownFlag && !_loggedSharedRallyFallback)
            {
                _loggedSharedRallyFallback = true;
                _log.LogWarning("Variant rally unavailable in this session; the " + entry.Name + " flag button moves its carrier's flag (pre-0.8.30 behaviour).");
            }
            int rallyMapper = ownFlag ? (int)global::Enums.eMappers.MAPPER_PLACE_ASSEMBLY_POINT1 + variant.RallyCategory : 0;
            if (ownFlag)
            {
                _armingRallyKey = variant.Key;
                _armingRallyMapper = rallyMapper;
            }
            try { MainViewModel.Instance.ButtonCreateTroopCommand.Execute(commandSource.RallyCommand); }
            finally { _armingRallyKey = null; _armingRallyMapper = 0; }
            if (ownFlag && _armedRallyKey == null)
                _log.LogWarning($"Variant rally for {entry.Name} did not arm (mapper {rallyMapper} not started); this click sets the carrier's flag.");
            return true;
        }

        /// <summary>
        /// GUI-07: give every per-card rally control the real native rally artwork, harvested from
        /// one of the seven suppressed native rally buttons, and show it only where it can be used.
        /// Suppression only zeroes their opacity and hit-testing, so their sprites stay readable.
        /// </summary>
        private void RefreshCardRallyControls(int buildingId)
        {
            if (_roster == null || _roster.RallyButtons.Count == 0) return;
            if (_cardRallyNormal == null)
            {
                foreach (var pair in _nativeBarracksChildren)
                {
                    if (pair.Value.Kind != NativeChildKind.Rally || !(pair.Key is Button source)) continue;
                    _cardRallyNormal = PropEx.GetSprite1(source) as ImageSource;
                    _cardRallyHover = PropEx.GetSprite2(source) as ImageSource ?? _cardRallyNormal;
                    // PropEx sprites are only drawn by the BTN_Image control template, which is
                    // what the native rally button uses. Copy its Style rather than reconstructing
                    // the template, or these buttons render as empty default chrome.
                    _cardRallyStyle = source.Style;
                    if (_cardRallyNormal != null) break;
                }
                if (_cardRallyNormal != null)
                    foreach (var pair in _roster.RallyButtons)
                    {
                        if (_cardRallyStyle != null) pair.Value.Style = _cardRallyStyle;
                        PropEx.SetSprite1(pair.Value, _cardRallyNormal);
                        PropEx.SetSprite2(pair.Value, _cardRallyHover);
                        PropEx.SetSprite3(pair.Value, _cardRallyHover);
                        // Native sets Sprite4 (disabled) to the normal art; matching it keeps a
                        // disabled rally control looking native rather than blank.
                        PropEx.SetSprite4(pair.Value, _cardRallyNormal);
                        pair.Value.Focusable = false;
                        pair.Value.FocusVisualStyle = null;
                    }
                // GUI-09/GUI-10: the same native style strips the default Button chrome and
                // pressed rectangle from the cards themselves. Their template draws only sprites,
                // which these cards never set, over a transparent hit box - so the card stays
                // invisible and clickable, and the portrait beneath it shows through.
                if (_cardRallyStyle != null)
                    foreach (var pair in _roster.Cards)
                        if (!ReferenceEquals(pair.Value.Style, _cardRallyStyle))
                            pair.Value.Style = _cardRallyStyle;
            }
            foreach (var pair in _roster.RallyButtons)
            {
                bool usable = CardRallyUsable(pair.Key, buildingId);
                pair.Value.Visibility = usable ? Visibility.Visible : Visibility.Hidden;
                pair.Value.IsEnabled = usable;
            }
        }

        /// <summary>GUI-07: the one availability rule for a per-card rally control - the native
        /// artwork is harvested, the expanded panel is usable and the carrier's native row is
        /// allowed by the mission (native Show_Barracks* plus troop_types_available).</summary>
        private bool CardRallyUsable(string key, int buildingId)
        {
            if (_cardRallyNormal == null || !_expandedRecruitment || !CanShowRecruitment(buildingId)) return false;
            BarracksRosterEntry source = RallySource(EuropeanBarracksCatalog.Find(key));
            return source != null && source.Kind == BarracksEntryKind.Native && NativeTypeAllowed(source);
        }

        /// <summary>
        /// GUI-07 headless fixture: press a card's rally control the way a click does, by raising
        /// Click on the actual Button, so the test covers the control's own wiring rather than
        /// calling <see cref="TrySetNativeRally"/> around it. False when the card has no usable
        /// control.
        /// </summary>
        public bool TryPressCardRally(string key)
        {
            if (_disposed || _roster == null || key == null ||
                !_roster.RallyButtons.TryGetValue(key, out Button button) ||
                button.Visibility != Visibility.Visible || !button.IsEnabled) return false;
            button.RaiseEvent(new RoutedEventArgs(Button.ClickEvent, button));
            return true;
        }

        public void SetExpandedRecruitment(bool expanded)
        {
            ClearNativeHover();
            _expandedRecruitment = expanded;
            Update();
        }

        public BarracksUiState CaptureRecruitmentUiState()
        {
            var state = new BarracksUiState
            {
                Attached = _roster != null, Capacity = EuropeanBarracksCatalog.Capacity,
                SelectedBuildingId = SelectedBuildingId(), RangerPortraitLoaded = _rangerRecruitmentIcon != null,
                RangerFullBodyIconLoaded = _rangerBarracksIcon != null,
                RangerHoverIconLoaded = _rangerBarracksHoverIcon != null,
                RangerHoverActive = _hoveredEntryKey == EuropeanBarracksCatalog.RangerKey,
                RangerBowHighlighted = MainViewModel.Instance?.Show_BarracksBows2 == true,
                RangerSwordHighlighted = MainViewModel.Instance?.Show_BarracksSwords2 == true,
                RangerHoverPortraitShown = _roster != null && _rangerBarracksHoverIcon != null &&
                    ReferenceEquals(_roster.Images[EuropeanBarracksCatalog.RangerKey].Source, _rangerBarracksHoverIcon),
                HobilarRouteReady = HobilarUiReady,
                HobilarIconLoaded = _hobilarBarracksIcon != null && _hobilarBarracksHoverIcon != null,
                HobilarHoverActive = _hoveredEntryKey == EuropeanBarracksCatalog.HobilarKey,
                HobilarSpearHighlighted = _hoveredEntryKey == EuropeanBarracksCatalog.HobilarKey &&
                    MainViewModel.Instance?.Show_BarracksSpears2 == true,
                HobilarLeatherHighlighted = _hoveredEntryKey == EuropeanBarracksCatalog.HobilarKey &&
                    MainViewModel.Instance?.Show_BarracksLeatherArmour2 == true,
                HobilarHorseHighlighted = _hoveredEntryKey == EuropeanBarracksCatalog.HobilarKey &&
                    MainViewModel.Instance?.Show_BarracksHorses2 == true,
                HobilarGhostArmed = HobilarGhostArmed,
                EditorCatalogEntries = _editorCatalog?.Children.Count ?? 0,
                EditorOnlyUnit = _editorCatalog != null && _editorCatalog.Children.Count >= 1 &&
                    _editorCatalog.Children.Count <= 2 && ReferenceEquals(_editorCatalog.Children[0], _unitButton) &&
                    (_editorCatalog.Children.Count == 1 ||
                        ReferenceEquals(_editorCatalog.Children[1], _hobilarUnitButton)),
                EditorCatalogVisible = _customPanel?.Visibility == Visibility.Visible,
                EditorUnitsTabActive = EditorUnitsTabActive,
                EditorRangerAvailable = _unitButton != null && _unitButton.IsEnabled,
                EditorHobilarAvailable = _hobilarUnitButton != null && _hobilarUnitButton.IsEnabled,
            };
            // Fail closed if any unexpected building card appears. The optional second card is
            // exactly Hobilar; the ordinary Barracks build card is never added here.
            state.RangerBarracksBuildCardVisible = state.EditorCatalogVisible && state.EditorCatalogEntries > 0 && !state.EditorOnlyUnit;
            state.NativePanelVisible = _buildings?.RefBarracksPanel?.Visibility == Visibility.Visible;
            state.TroopPopupVisible = _buildings?.RefTroopNameText?.Visibility == Visibility.Visible &&
                _buildings.RefTroopCostsText?.Visibility == Visibility.Visible;
            state.TroopPopupName = MainViewModel.Instance?.TroopNameCostText;
            state.TroopPopupGold = MainViewModel.Instance?.TroopCostText;
            state.TroopPopupGoods = MainViewModel.Instance?.TroopNameCostText2;
            state.HostName = _buildingRoot?.Name;
            state.SortPolicy = "Fixed 14-slot author roster; configured prices do not change positions";
            state.NativeChildrenRestored = true;
            state.NativeControlsSuppressed = true;
            int nativeRecruit = 0, nativePortraits = 0, nativeRally = 0;
            foreach (var pair in _nativeBarracksChildren)
            {
                if (pair.Value.Kind == NativeChildKind.Frame)
                {
                    state.NativeFrameRetained = pair.Key.Opacity == pair.Value.Opacity &&
                        pair.Key.IsHitTestVisible == pair.Value.IsHitTestVisible &&
                        Equals(VisualTreeHelper.GetParent(pair.Key), _buildingRoot);
                    state.NativeFrameSourceSwapped = _nativeExpandedBackground != null &&
                        Equals(((Image)pair.Key).Source, _nativeExpandedBackground);
                }
                if (!pair.Value.OwnedByRoster) continue;
                if (pair.Value.Kind == NativeChildKind.RecruitHitbox) nativeRecruit++;
                if (pair.Value.Kind == NativeChildKind.Portrait) nativePortraits++;
                if (pair.Value.Kind == NativeChildKind.Rally) nativeRally++;
                state.NativeChildrenRestored &= pair.Key.Opacity == pair.Value.Opacity &&
                    pair.Key.IsHitTestVisible == pair.Value.IsHitTestVisible;
                state.NativeControlsSuppressed &= pair.Key.Opacity == 0 && !pair.Key.IsHitTestVisible;
            }
            bool completeNativeControls = nativeRecruit == 7 && nativePortraits == 7 && nativeRally == 7;
            state.NativeChildrenRestored &= completeNativeControls;
            state.NativeControlsSuppressed &= completeNativeControls;
            state.InsideNativeBarracksPanel = _roster != null && _buildingRoot != null &&
                ReferenceEquals(_buildingRoot, _buildings.RefBarracksPanel) &&
                Equals(VisualTreeHelper.GetParent(_roster.Root), _buildingRoot);
            if (_roster != null && _buildingRoot != null)
            {
                state.HostWidth = _buildingRoot.ActualWidth; state.HostHeight = _buildingRoot.ActualHeight;
                state.RootWidth = _roster.Root.ActualWidth; state.RootHeight = _roster.Root.ActualHeight;
                state.RootX = _roster.Root.Margin.Left; state.RootY = _roster.Root.Margin.Top;
                bool hostMeasured = ReadScreenBounds(_buildingRoot, out state.HostScreenX, out state.HostScreenY,
                    out state.HostScreenWidth, out state.HostScreenHeight);
                bool rootMeasured = ReadScreenBounds(_roster.Root, out state.RootScreenX, out state.RootScreenY,
                    out state.RootScreenWidth, out state.RootScreenHeight);
                state.LayoutMeasured = hostMeasured && rootMeasured;
                state.BoundsInsideNativePanel = state.LayoutMeasured && ContainsBounds(state.HostScreenX, state.HostScreenY,
                    state.HostScreenWidth, state.HostScreenHeight, state.RootScreenX, state.RootScreenY,
                    state.RootScreenWidth, state.RootScreenHeight);
            }
            bool shown = _roster != null && _roster.Root.Visibility == Visibility.Visible && state.NativePanelVisible;
            state.ExpandedVisible = shown && _expandedRecruitment && _roster.Expanded.Visibility == Visibility.Visible;
            state.StandardVisible = shown && !_expandedRecruitment && _buildings.RefBarracksPanel.Visibility == Visibility.Visible;
            if (_buildings?.RefBarracksPanel != null)
                for (int i = 0; i < _buildings.RefBarracksPanel.Children.Count; i++)
                {
                    var button = _buildings.RefBarracksPanel.Children[i] as Button;
                    string command = button?.CommandParameter as string;
                    if (command?.StartsWith("CHIMP_TYPE_", StringComparison.Ordinal) == true) state.NativeRecruitControls++;
                    if (command?.StartsWith("MAPPER_PLACE_ASSEMBLY_POINT", StringComparison.Ordinal) == true) state.NativeRallyControls++;
                }
            IReadOnlyList<BarracksRosterEntry> ordered = _roster != null ? _roster.OrderedEntries : EuropeanBarracksCatalog.Entries;
            int position = 0;
            foreach (BarracksRosterEntry entry in ordered)
            {
                if (entry.Kind != BarracksEntryKind.Reserved) state.NamedEntries++;
                bool entryLive = entry.Implemented && (entry.Kind != BarracksEntryKind.Hobilar || HobilarUiReady);
                if (entryLive) state.ImplementedEntries++;
                if (entry.Kind == BarracksEntryKind.Planned ||
                    (entry.Kind == BarracksEntryKind.Hobilar && !entryLive)) state.PlannedEntries++;
                if (entry.Kind == BarracksEntryKind.Reserved) state.ReservedEntries++;
                Button card = _roster != null ? _roster.Cards[entry.Key] : null;
                var entryState = new BarracksEntryUiState { Key = entry.Key, Name = entry.Name, Kind = entry.Kind,
                    Implemented = entryLive, Enabled = card?.IsEnabled == true,
                    Visible = state.ExpandedVisible && card?.Visibility == Visibility.Visible,
                    NativeCommand = entry.NativeCommand, RallyCommand = entry.RallyCommand,
                    Position = position++, ProvisionalOrder = false,
                    Status = EntryStatus(entry, state.SelectedBuildingId) };
                if (_entryPrices.TryGetValue(entry.Key, out BarracksEntryPrice price))
                {
                    entryState.GoldCost = price.Gold;
                    entryState.EquipmentRequirementCount = price.EquipmentCount;
                }
                if (_roster != null)
                {
                    Grid host = _roster.CardHosts[entry.Key];
                    entryState.X = host.Margin.Left; entryState.Y = host.Margin.Top;
                    entryState.Width = host.ActualWidth; entryState.Height = host.ActualHeight;
                    entryState.Measured = ReadScreenBounds(host, out entryState.ScreenX, out entryState.ScreenY,
                        out entryState.ScreenWidth, out entryState.ScreenHeight);
                    entryState.InsideNativePanel = IsVisualDescendant(host, _buildingRoot) && entryState.Measured &&
                        ContainsBounds(state.HostScreenX, state.HostScreenY, state.HostScreenWidth, state.HostScreenHeight,
                            entryState.ScreenX, entryState.ScreenY, entryState.ScreenWidth, entryState.ScreenHeight);
                    if (_roster.Images.TryGetValue(entry.Key, out Image portrait))
                    {
                        entryState.PortraitWidth = portrait.ActualWidth;
                        entryState.PortraitHeight = portrait.ActualHeight;
                        entryState.PortraitMeasured = ReadScreenBounds(portrait, out _, out float portraitY,
                            out _, out float portraitScreenHeight);
                        entryState.PortraitScreenBottom = portraitY + portraitScreenHeight;
                        // Needed to convert logical layout values into this resolution's screen px.
                        entryState.PortraitScreenHeight = portraitScreenHeight;
                        entryState.PortraitScreenTop = portraitY;
                    }
                    if (_roster.RallyButtons.TryGetValue(entry.Key, out Button rally))
                    {
                        entryState.RallyControl = true;
                        entryState.RallyUsable = CardRallyUsable(entry.Key, state.SelectedBuildingId);
                        entryState.RallyVisible = state.ExpandedVisible && rally.Visibility == Visibility.Visible;
                        entryState.RallyEnabled = rally.IsEnabled;
                        entryState.RallyNativeArt = _cardRallyNormal != null && _cardRallyStyle != null &&
                            ReferenceEquals(rally.Style, _cardRallyStyle) &&
                            Equals(PropEx.GetSprite1(rally), _cardRallyNormal);
                        entryState.RallyMeasured = ReadScreenBounds(rally, out entryState.RallyScreenX,
                            out entryState.RallyScreenY, out entryState.RallyScreenWidth, out entryState.RallyScreenHeight);
                    }
                }
                state.Entries.Add(entryState);
            }
            return state;
        }

        private static bool ReadScreenBounds(FrameworkElement element, out float x, out float y, out float width, out float height)
        {
            x = y = width = height = 0;
            if (element.ActualWidth <= 0 || element.ActualHeight <= 0) return false;
            Point begin = element.PointToScreen(new Point(0, 0));
            Point end = element.PointToScreen(new Point(element.ActualWidth, element.ActualHeight));
            x = begin.X; y = begin.Y; width = end.X - begin.X; height = end.Y - begin.Y;
            return width > 0 && height > 0;
        }

        private static bool ContainsBounds(float outerX, float outerY, float outerWidth, float outerHeight,
            float x, float y, float width, float height)
        {
            const float tolerance = 0.5f;
            return x >= outerX - tolerance && y >= outerY - tolerance &&
                x + width <= outerX + outerWidth + tolerance && y + height <= outerY + outerHeight + tolerance;
        }

        private static bool IsVisualDescendant(DependencyObject child, DependencyObject ancestor)
        {
            for (int depth = 0; child != null && depth < 16; depth++, child = VisualTreeHelper.GetParent(child))
                if (Equals(child, ancestor)) return true;
            return false;
        }

        public static int SelectedBuildingId()
        {
            return GameData.Instance?.lastGameState?.in_structure ?? 0;
        }

        public void ResetPlacement() { _armingMapper = 0; _armingVariantKey = null; _armingRallyKey = null; _armingRallyMapper = 0; Disarm(); DisarmRally(); }

        private void RemoveCustomPanel()
        {
            if (_mainRoot == null) return;
            if (_customToggle != null) _mainRoot.Children.Remove(_customToggle);
            if (_customPanel != null) _mainRoot.Children.Remove(_customPanel);
        }

        public void Dispose()
        {
            if (_disposed) return;
            _disposed = true;
            ResetPlacement();
            _placeHook?.Dispose();
            _startHook?.Dispose();
            RemoveCustomPanel();
            ClearNativeHover();
            SetNativeBarracksPresentation(false);
            if (_buildingRoot != null && _roster != null) _buildingRoot.Children.Remove(_roster.Root);
            if (_showedRangerPanel && _buildings != null) _buildings.RefBarracksPanel.Visibility = Visibility.Visible;
        }
    }
}
