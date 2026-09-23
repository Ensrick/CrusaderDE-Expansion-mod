using System;
using System.Collections.Generic;

namespace RangerPrototype
{
    public enum BarracksEntryKind { Native, Ranger, Hobilar, Planned, Reserved }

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
        /// <summary>
        /// Intended requirement for a unit that is not implemented yet, shown on hover so the
        /// roster reads as a plan rather than blank arches. This is a DESIGN statement, never a
        /// live price: it is not read from the game and never takes part in cost sorting, which
        /// stays on real configured gold for implemented units only.
        /// </summary>
        public string PlannedCost { get; }
        /// <summary>Has a typed UI route. Hobilar's route still requires an explicit live offer.</summary>
        public bool Implemented => Kind == BarracksEntryKind.Native || Kind == BarracksEntryKind.Ranger ||
            Kind == BarracksEntryKind.Hobilar;

        internal BarracksRosterEntry(string key, string name, string cardLabel, BarracksEntryKind kind,
            string nativeCommand = null, string hoverName = null, string rallyCommand = null,
            int nativeIndex = -1, int availabilityIndex = -1, string note = null,
            string valueAnchorKey = null, bool beforeValueAnchor = false, string plannedCost = null)
        {
            Key = key; Name = name; CardLabel = cardLabel; Kind = kind;
            NativeCommand = nativeCommand; HoverName = hoverName; RallyCommand = rallyCommand;
            NativeIndex = nativeIndex; AvailabilityIndex = availabilityIndex; Note = note ?? string.Empty;
            ValueAnchorKey = valueAnchorKey; BeforeValueAnchor = beforeValueAnchor;
            PlannedCost = plannedCost;
        }
    }

    public static class EuropeanBarracksCatalog
    {
        public const string RangerKey = "shc2:ranger";
        public const string HobilarKey = "sh2:hobilar";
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
            // The same fourteenth-row slot remains provisional until the runtime supplies a
            // typed Knight purchase, live gold quote and final icon. It is never a native Knight
            // command, even when its live cost eventually joins the price sort.
            new BarracksRosterEntry(HobilarKey, "Hobilar", "Hobilar", BarracksEntryKind.Hobilar,
                note: "Not yet available; position provisional.", valueAnchorKey: "native:knight",
                beforeValueAnchor: true, plannedCost: "1 Spear\n1 Leather Armour\n1 Horse"),
            Planned("sergeant-at-arms", "Sergeant-at-Arms", "Sergeant-at-\nArms", "native:swordsman"),
            // Templar and Champion costs are the user's design decision (2026-09-21). They are
            // shown on hover as a plan and take no part in cost sorting.
            Planned("templar", "Templar (mace)", "Templar\n(mace)", "native:knight",
                plannedCost: "4 Heavy Armour\n1 Mace"),
            Planned("champion", "Champion", "Champion", "last", false,
                "Provisional Stronghold 3 sword-knight source.", "4 Heavy Armour\n1 Sword")
        });
        public static IReadOnlyList<BarracksRosterEntry> Entries => entries;

        private static BarracksRosterEntry Native(string key, string name, string label, string type,
            string hover, int index, int availability, int rally)
            => new BarracksRosterEntry("native:" + key, name, label, BarracksEntryKind.Native,
                "CHIMP_TYPE_" + type, hover, "MAPPER_PLACE_ASSEMBLY_POINT" + rally, index, availability);
        private static BarracksRosterEntry Planned(string key, string name, string label, string anchor,
            bool before = false, string note = null, string plannedCost = null)
            => new BarracksRosterEntry("planned:" + key, name, label, BarracksEntryKind.Planned,
                note: (plannedCost == null ? "Position provisional; cost not set."
                                           : "Not yet available; position provisional.")
                    + (note == null ? string.Empty : " " + note),
                valueAnchorKey: anchor, beforeValueAnchor: before, plannedCost: plannedCost);

        /// <summary>Live units sort strictly by real configured gold, equipment count, then stable key.
        /// Future units have relative positions only, never fictional prices.</summary>
        public static List<BarracksRosterEntry> OrderByLiveCosts(IDictionary<string, BarracksEntryPrice> prices)
        {
            if (prices == null) throw new ArgumentNullException(nameof(prices));
            var live = new List<BarracksRosterEntry>();
            foreach (var entry in entries)
                if (entry.Implemented && (entry.Kind != BarracksEntryKind.Hobilar || prices.ContainsKey(HobilarKey)))
                    live.Add(entry);
            live.Sort((left, right) =>
            {
                int result = prices[left.Key].Gold.CompareTo(prices[right.Key].Gold);
                if (result == 0) result = prices[left.Key].EquipmentCount.CompareTo(prices[right.Key].EquipmentCount);
                return result == 0 ? StringComparer.Ordinal.Compare(left.Key, right.Key) : result;
            });
            var resultList = new List<BarracksRosterEntry>(Capacity);
            foreach (var entry in entries)
                if (Provisional(entry, prices) && entry.ValueAnchorKey == "first") resultList.Add(entry);
            foreach (var current in live)
            {
                foreach (var planned in entries)
                    if (Provisional(planned, prices) && planned.BeforeValueAnchor && planned.ValueAnchorKey == current.Key)
                        resultList.Add(planned);
                resultList.Add(current);
                foreach (var planned in entries)
                    if (Provisional(planned, prices) && !planned.BeforeValueAnchor && planned.ValueAnchorKey == current.Key)
                        resultList.Add(planned);
            }
            foreach (var entry in entries)
                if (Provisional(entry, prices) && entry.ValueAnchorKey == "last") resultList.Add(entry);
            foreach (var entry in entries) if (entry.Kind == BarracksEntryKind.Reserved) resultList.Add(entry);
            return resultList;
        }

        private static bool Provisional(BarracksRosterEntry entry, IDictionary<string, BarracksEntryPrice> prices)
            => entry.Kind == BarracksEntryKind.Planned ||
                (entry.Kind == BarracksEntryKind.Hobilar && !prices.ContainsKey(HobilarKey));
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

}
