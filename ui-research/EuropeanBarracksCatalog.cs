using System;
using System.Collections.Generic;
using Noesis;

namespace RangerPrototype
{
    public enum BarracksEntryKind { Native, Ranger, Planned, Reserved }

    /// <summary>Presentation keys are independent of native troop IDs. Planned entries never dispatch.</summary>
    public sealed class BarracksRosterEntry
    {
        public string Key { get; }
        public string Name { get; }
        public string CardLabel { get; }
        public BarracksEntryKind Kind { get; }
        public string NativeCommand { get; }
        public string HoverName { get; }
        public string RallyCommand { get; }
        public int NativeIndex { get; }
        public int AvailabilityIndex { get; }
        public string Note { get; }
        public string ValueAnchorKey { get; }
        public bool BeforeValueAnchor { get; }
        public bool Implemented => Kind == BarracksEntryKind.Native || Kind == BarracksEntryKind.Ranger;

        internal BarracksRosterEntry(string key, string name, string cardLabel, BarracksEntryKind kind,
            string nativeCommand = null, string hoverName = null, string rallyCommand = null,
            int nativeIndex = -1, int availabilityIndex = -1, string note = null,
            string valueAnchorKey = null, bool beforeValueAnchor = false)
        {
            Key = key; Name = name; CardLabel = cardLabel; Kind = kind;
            NativeCommand = nativeCommand; HoverName = hoverName; RallyCommand = rallyCommand;
            NativeIndex = nativeIndex; AvailabilityIndex = availabilityIndex; Note = note ?? string.Empty;
            ValueAnchorKey = valueAnchorKey; BeforeValueAnchor = beforeValueAnchor;
        }
    }

    public static class EuropeanBarracksCatalog
    {
        public const string RangerKey = "shc2:ranger";
        public const int Columns = 14, Rows = 1, Capacity = Columns * Rows;
        public const float CardWidth = 36, CardHeight = 108, Gap = 3;
        /// <summary>
        /// Logical px the Ranger card portrait is raised off the natives' shared foot baseline
        /// (GUI-06). Natives are bottom-aligned at 0. The Ranger is shorter than every native
        /// card (47.9 against 48.1-61.1), so on the exact baseline it hugs the bottom of its arch
        /// with a gap above and reads as sitting too low. 3.6 puts its optical centre on the
        /// natives' mean (54.4 in the 82px viewport, against 58.1 bottom-aligned). Tune here.
        /// </summary>
        public const float RangerFootLift = 3.6f;
        private static readonly IReadOnlyList<BarracksRosterEntry> entries = Array.AsReadOnly(new[]
        {
            Native("archer", "Archer", "Archer", "ARCHER", "Archer", 0, 0, 1),
            Native("spearman", "Spearman", "Spearman", "SPEARMAN", "Spearman", 1, 2, 3),
            Native("maceman", "Maceman", "Maceman", "MACEMAN", "Maceman", 2, 4, 4),
            Native("crossbowman", "Crossbowman", "Crossbow", "XBOWMAN", "XBowman", 3, 1, 2),
            Native("pikeman", "Pikeman", "Pikeman", "PIKEMAN", "Pikeman", 4, 3, 5),
            Native("swordsman", "Swordsman", "Swordsman", "SWORDSMAN", "Swordsman", 5, 5, 6),
            Native("knight", "Knight", "Knight", "KNIGHT", "Knight", 6, 6, 7),
            new BarracksRosterEntry(RangerKey, "Ranger", "Ranger", BarracksEntryKind.Ranger),
            Planned("conscript", "Conscript", "Conscript", "first", true),
            Planned("men-at-arms", "Men-at-Arms", "Men-at-Arms", "native:pikeman"),
            Planned("hobilar", "Hobilar", "Hobilar", "native:knight", true),
            Planned("sergeant-at-arms", "Sergeant-at-Arms", "Sergeant-at-\nArms", "native:swordsman"),
            Planned("templar", "Templar (mace)", "Templar\n(mace)", "native:knight"),
            Planned("champion", "Champion", "Champion", "last", false,
                "Provisional Stronghold 3 sword-knight source.")
        });
        public static IReadOnlyList<BarracksRosterEntry> Entries => entries;

        private static BarracksRosterEntry Native(string key, string name, string label, string type,
            string hover, int index, int availability, int rally)
            => new BarracksRosterEntry("native:" + key, name, label, BarracksEntryKind.Native,
                "CHIMP_TYPE_" + type, hover, "MAPPER_PLACE_ASSEMBLY_POINT" + rally, index, availability);
        private static BarracksRosterEntry Planned(string key, string name, string label, string anchor,
            bool before = false, string note = null)
            => new BarracksRosterEntry("planned:" + key, name, label, BarracksEntryKind.Planned,
                note: "Position provisional; cost not set." + (note == null ? string.Empty : " " + note),
                valueAnchorKey: anchor, beforeValueAnchor: before);

        /// <summary>Live units sort strictly by real configured gold, equipment count, then stable key.
        /// Future units have relative positions only, never fictional prices.</summary>
        public static List<BarracksRosterEntry> OrderByLiveCosts(IDictionary<string, BarracksEntryPrice> prices)
        {
            var live = new List<BarracksRosterEntry>();
            foreach (var entry in entries) if (entry.Implemented) live.Add(entry);
            live.Sort((left, right) =>
            {
                int result = prices[left.Key].Gold.CompareTo(prices[right.Key].Gold);
                if (result == 0) result = prices[left.Key].EquipmentCount.CompareTo(prices[right.Key].EquipmentCount);
                return result == 0 ? StringComparer.Ordinal.Compare(left.Key, right.Key) : result;
            });
            var resultList = new List<BarracksRosterEntry>(Capacity);
            foreach (var entry in entries)
                if (entry.Kind == BarracksEntryKind.Planned && entry.ValueAnchorKey == "first") resultList.Add(entry);
            foreach (var current in live)
            {
                foreach (var planned in entries)
                    if (planned.Kind == BarracksEntryKind.Planned && planned.BeforeValueAnchor && planned.ValueAnchorKey == current.Key)
                        resultList.Add(planned);
                resultList.Add(current);
                foreach (var planned in entries)
                    if (planned.Kind == BarracksEntryKind.Planned && !planned.BeforeValueAnchor && planned.ValueAnchorKey == current.Key)
                        resultList.Add(planned);
            }
            foreach (var entry in entries)
                if (entry.Kind == BarracksEntryKind.Planned && entry.ValueAnchorKey == "last") resultList.Add(entry);
            foreach (var entry in entries) if (entry.Kind == BarracksEntryKind.Reserved) resultList.Add(entry);
            return resultList;
        }
        public static BarracksRosterEntry Find(string key)
        {
            foreach (var entry in entries) if (entry.Key == key) return entry;
            return null;
        }
    }

    public sealed class BarracksEntryPrice
    {
        public int Gold, EquipmentCount;
    }

    public sealed class BarracksEntryUiState
    {
        public string Key, Name, Status, NativeCommand, RallyCommand;
        public BarracksEntryKind Kind;
        public bool Implemented, Enabled, Visible;
        public int Position, GoldCost = -1, EquipmentRequirementCount = -1;
        public bool ProvisionalOrder, InsideNativePanel, Measured;
        public float X, Y, Width, Height, ScreenX, ScreenY, ScreenWidth, ScreenHeight;
        public bool PortraitMeasured;
        // PortraitWidth/Height are LOGICAL (Noesis ActualWidth/Height); PortraitScreenBottom and
        // PortraitScreenHeight are in SCREEN px. The HUD is scaled per resolution, so any check
        // that mixes the two must convert with PortraitScreenHeight / PortraitHeight rather than
        // assume 1:1 - at 4K that factor is about 2.2.
        public float PortraitWidth, PortraitHeight, PortraitScreenBottom, PortraitScreenHeight;
    }

    /// <summary>Read-only runtime evidence for the ordinary-Barracks headless acceptance fixture.</summary>
    public sealed class BarracksUiState
    {
        public bool Attached, ExpandedVisible, StandardVisible, RangerPortraitLoaded, RangerFullBodyIconLoaded, RangerHoverIconLoaded, RangerHoverActive, RangerBowHighlighted, RangerSwordHighlighted, RangerHoverPortraitShown, EditorRangerAvailable, EditorOnlyUnit, EditorCatalogVisible, EditorUnitsTabActive;
        public int Capacity, NamedEntries, ImplementedEntries, PlannedEntries, ReservedEntries;
        public int SelectedBuildingId, NativeRecruitControls, NativeRallyControls, EditorCatalogEntries;
        public bool RangerBarracksBuildCardVisible;
        public bool InsideNativeBarracksPanel, NativePanelVisible, LayoutMeasured, BoundsInsideNativePanel;
        public bool NativeChildrenRestored, NativeControlsSuppressed, NativeFrameRetained, NativeFrameSourceSwapped;
        public string HostName, SortPolicy;
        public float HostWidth, HostHeight, RootWidth, RootHeight, RootX, RootY;
        public float HostScreenX, HostScreenY, HostScreenWidth, HostScreenHeight;
        public float RootScreenX, RootScreenY, RootScreenWidth, RootScreenHeight;
        public readonly List<BarracksEntryUiState> Entries = new List<BarracksEntryUiState>();
    }

    /// <summary>Compact Noesis presentation only. Dispatch and availability stay in RangerHudAdapter.</summary>
    internal sealed class EuropeanBarracksView
    {
        internal readonly Grid Root, Expanded;
        internal readonly Button ExpandedTab, StandardTab, Rally;
        internal readonly TextBlock DetailName, DetailCost, DetailNote, Footer;
        internal readonly Image DetailImage;
        internal readonly Dictionary<string, Button> Cards = new Dictionary<string, Button>();
        internal readonly Dictionary<string, Image> Images = new Dictionary<string, Image>();
        internal readonly Dictionary<string, Grid> CardHosts = new Dictionary<string, Grid>();
        internal readonly List<BarracksRosterEntry> OrderedEntries = new List<BarracksRosterEntry>();

        internal EuropeanBarracksView(Action<string> activate, Action<string, bool> hover,
            Action<bool> setExpanded, Action rally)
        {
            Root = new Grid { Width = 800, Height = 195, VerticalAlignment = VerticalAlignment.Top,
                HorizontalAlignment = HorizontalAlignment.Left, Visibility = Visibility.Hidden, Tag = "IgnoreSelf" };
            // Reuse the original Barracks frame underneath this content, inside its own panel.
            Expanded = new Grid { Width = 800, Height = 195 };
            Root.Children.Add(Expanded);
            for (int i = 0; i < EuropeanBarracksCatalog.Entries.Count; i++)
            {
                BarracksRosterEntry entry = EuropeanBarracksCatalog.Entries[i];
                var card = Button(string.Empty, 11 + i * 39, 29, 36, 108);
                card.Padding = new Thickness(0);
                card.BorderThickness = new Thickness(0);
                card.Background = Brush(0, 0, 0, 0);
                var hoverHost = new Grid { Width = 36, Height = 108, Margin = card.Margin,
                    HorizontalAlignment = HorizontalAlignment.Left, VerticalAlignment = VerticalAlignment.Top,
                    Background = Brush(0, 0, 0, 0) };
                card.Margin = new Thickness(0);
                var content = new Grid { Width = 34, Height = 106 };
                if (entry.Implemented)
                {
                    // Preserve the native portraits' relative size: all seven use the
                    // same source-pixel scale, rather than each filling this niche.
                    // Feet share one baseline as in the stock Barracks presentation.
                    PortraitDimensions(entry, out float portraitWidth, out float portraitHeight);
                    var viewport = new Grid { Width = 34, Height = 82, ClipToBounds = true,
                        VerticalAlignment = VerticalAlignment.Top, HorizontalAlignment = HorizontalAlignment.Center };
                    var picture = new Image { Width = portraitWidth, Height = portraitHeight,
                        Stretch = Stretch.Uniform,
                        VerticalAlignment = VerticalAlignment.Bottom, HorizontalAlignment = HorizontalAlignment.Center,
                        // GUI-06: only the Ranger is lifted; natives keep the exact shared
                        // baseline. See EuropeanBarracksCatalog.RangerFootLift for why.
                        Margin = new Thickness(0, 0, 0, entry.Kind == BarracksEntryKind.Ranger
                            ? EuropeanBarracksCatalog.RangerFootLift : 0) };
                    viewport.Children.Add(picture); content.Children.Add(viewport); Images.Add(entry.Key, picture);
                    var caption = Label(CompactCaption(entry), 0, 88, 34, 15, 8, false, true);
                    caption.Foreground = Brush(255, 53, 42, 28);
                    content.Children.Add(caption);
                }
                else
                {
                    var name = Label(CompactCaption(entry), 0, 48, 34, 15,
                        entry.Key == "planned:champion" ? 6.5f : 8f, false, true);
                    name.Foreground = Brush(255, 53, 42, 28);
                    content.Children.Add(name);
                    var coming = Label(entry.Kind == BarracksEntryKind.Reserved ? "Spare" : "Later",
                        0, 87, 34, 12, 7.5f, false, true);
                    coming.Foreground = Brush(255, 79, 65, 44);
                    content.Children.Add(coming);
                }
                card.Content = content;
                card.IsEnabled = false; // Refreshed from the live native/custom policy before display.
                card.Click += delegate { activate(entry.Key); };
                // The enabled wrapper allows cost inspection even when the inner purchase
                // button is disabled (unaffordable, scenario-locked, or Coming later).
                hoverHost.MouseEnter += delegate { hover(entry.Key, true); };
                hoverHost.MouseLeave += delegate { hover(entry.Key, false); };
                hoverHost.Children.Add(card);
                Cards.Add(entry.Key, card); CardHosts.Add(entry.Key, hoverHost); Expanded.Children.Add(hoverHost);
                OrderedEntries.Add(entry);
            }
            Footer = Label("Select a unit to see its requirements.", 12, 158, 540, 31, 11, false);
            Footer.TextWrapping = TextWrapping.Wrap;
            // The native equipment/count strip occupies y143..195; leave it unobstructed.
            DetailName = Label("Ranger", 572, 33, 214, 25, 15, true);
            DetailName.TextWrapping = TextWrapping.Wrap;
            Expanded.Children.Add(DetailName);
            DetailImage = new Image { Width = 54, Height = 76, Stretch = Stretch.Uniform,
                HorizontalAlignment = HorizontalAlignment.Left, VerticalAlignment = VerticalAlignment.Top,
                Margin = new Thickness(572, 62, 0, 0) };
            Expanded.Children.Add(DetailImage);
            DetailCost = Label(string.Empty, 634, 62, 151, 78, 12, false);
            DetailCost.TextWrapping = TextWrapping.Wrap;
            Expanded.Children.Add(DetailCost);
            DetailNote = Label(string.Empty, 572, 143, 214, 45, 10, false);
            DetailNote.TextWrapping = TextWrapping.Wrap;
            Expanded.Children.Add(DetailNote);
            Rally = Button("Set rally point", 572, 158, 144, 26);
            Rally.Click += delegate { rally(); };
            Expanded.Children.Add(Rally);

            // These remain reachable above the unchanged native panel in Standard view.
            ExpandedTab = Button("Expanded", 572, 3, 96, 23);
            StandardTab = Button("Standard", 674, 3, 110, 23);
            ExpandedTab.Click += delegate { setExpanded(true); };
            StandardTab.Click += delegate { setExpanded(false); };
            Root.Children.Add(ExpandedTab); Root.Children.Add(StandardTab);
            Panel.SetZIndex(Root, 100);
        }

        internal void SetOrder(IReadOnlyList<BarracksRosterEntry> ordered)
        {
            bool changed = OrderedEntries.Count != ordered.Count;
            for (int i = 0; !changed && i < ordered.Count; i++) changed = OrderedEntries[i].Key != ordered[i].Key;
            if (!changed) return;
            OrderedEntries.Clear();
            for (int i = 0; i < ordered.Count; i++)
            {
                OrderedEntries.Add(ordered[i]);
                CardHosts[ordered[i].Key].Margin = new Thickness(11 + i * 39, 29, 0, 0);
            }
        }

        internal void SetCardState(string key, bool enabled, ImageSource image)
        {
            Button button = Cards[key];
            button.IsEnabled = enabled;
            // Keep names and Coming later legible even when recruitment is unavailable.
            button.Background = Brush(0, 0, 0, 0);
            if (Images.TryGetValue(key, out Image picture))
            {
                if (!ReferenceEquals(picture.Source, image)) picture.Source = image;
                picture.Opacity = enabled ? 1 : 0.58f;
            }
        }

        private static void PortraitDimensions(BarracksRosterEntry entry, out float width, out float height)
        {
            // Extracted native source dimensions. The original GUI displays them at
            // a shared scale; 34/133 fits the widest Knight in a 34px card interior.
            const float scale = 34f / 133f;
            int sourceWidth, sourceHeight;
            switch (entry.NativeIndex)
            {
                case 0: sourceWidth = 106; sourceHeight = 239; break; // Archer
                case 1: sourceWidth = 127; sourceHeight = 209; break; // Spearman
                case 2: sourceWidth = 112; sourceHeight = 222; break; // Maceman
                case 3: sourceWidth = 120; sourceHeight = 188; break; // Crossbowman
                case 4: sourceWidth = 87; sourceHeight = 236; break; // Pikeman
                case 5: sourceWidth = 107; sourceHeight = 201; break; // Swordsman
                case 6: sourceWidth = 133; sourceHeight = 220; break; // Knight
                default:
                    // Ranger is a different 3D render at its own camera scale, so the shared
                    // source-pixel scale above cannot be applied to it directly. Size it by
                    // BODY height against the native figures instead - the same rule the
                    // troop-selection shield uses, so the Ranger reads at one stature in both
                    // places. Measured with scripts/, at the shared scale: native card bodies
                    // span 34.3 (Knight) to 45.2 (Spearman), mean 39.1, and the Archer - the
                    // Ranger's own carrier - is 39.4. The Ranger art is 112x208 with its body
                    // occupying rows 26..197 (171px), because it holds its bow raised above its
                    // head, so 39.4/171 sets the scale. 31x58 put its body at 47.7, taller than
                    // every native, which is GUI-02.
                    const float rangerBodyPixels = 171f, rangerSource = 208f, rangerWidthPx = 112f;
                    const float nativeArcherBody = 39.4f;
                    float rangerFit = nativeArcherBody / rangerBodyPixels;
                    width = rangerWidthPx * rangerFit;   // 25.8
                    height = rangerSource * rangerFit;   // 47.9
                    return;
            }
            width = sourceWidth * scale;
            height = sourceHeight * scale;
        }

        internal void Show(bool visible, bool expanded)
        {
            Root.Visibility = visible ? Visibility.Visible : Visibility.Hidden;
            Expanded.Visibility = expanded ? Visibility.Visible : Visibility.Hidden;
            ExpandedTab.Background = expanded ? Brush(255, 99, 119, 70) : Brush(255, 52, 66, 47);
            StandardTab.Background = expanded ? Brush(255, 52, 66, 47) : Brush(255, 99, 119, 70);
        }

        private static SolidColorBrush Brush(byte a, byte r, byte g, byte b)
            => new SolidColorBrush(Color.FromArgb(a, r, g, b));
        private static string CompactCaption(BarracksRosterEntry entry)
        {
            // The full unit name and live requirements remain in the native right-hand
            // detail area on hover. These captions fit one original-style arched row.
            switch (entry.Key)
            {
                case "native:archer": return "Arch";
                case "native:spearman": return "Spear";
                case "native:maceman": return "Mace";
                case "native:crossbowman": return "Xbow";
                case "native:pikeman": return "Pike";
                case "native:swordsman": return "Sword";
                case "native:knight": return "Knight";
                case "shc2:ranger": return "Ranger";
                case "planned:conscript": return "Con";
                case "planned:men-at-arms": return "M-at-A";
                case "planned:hobilar": return "Hobi";
                case "planned:sergeant-at-arms": return "Sgt";
                case "planned:templar": return "Templ";
                case "planned:champion": return "Champion";
                default: return "+";
            }
        }
        private static Button Button(string text, float x, float y, float width, float height)
            => new Button { Content = text, Width = width, Height = height, FontSize = 11,
                Margin = new Thickness(x, y, 0, 0), Padding = new Thickness(2, 0, 2, 0),
                HorizontalAlignment = HorizontalAlignment.Left, VerticalAlignment = VerticalAlignment.Top,
                Background = Brush(255, 69, 87, 60), Foreground = Brush(255, 244, 236, 205),
                Visibility = Visibility.Visible };
        private static TextBlock Label(string text, float x, float y, float width, float height,
            float size, bool bright, bool centered = false)
            => new TextBlock { Text = text, Width = width, Height = height, FontSize = size,
                Margin = new Thickness(x, y, 0, 0), HorizontalAlignment = HorizontalAlignment.Left,
                VerticalAlignment = VerticalAlignment.Top, TextAlignment = centered ? TextAlignment.Center : TextAlignment.Left,
                Foreground = bright ? Brush(255, 247, 231, 184) : Brush(255, 230, 231, 211),
                IsHitTestVisible = false };
    }
}
