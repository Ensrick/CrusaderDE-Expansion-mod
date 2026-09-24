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
        /// <summary>
        /// Intended requirement for a unit that is not implemented yet, shown on hover so the
        /// roster reads as a plan rather than blank arches. This is a DESIGN statement, never a
        /// live price: it is not read from the game and never changes the fixed card order.
        /// </summary>
        public string PlannedCost { get; }
        /// <summary>Has a typed UI route. Hobilar's route still requires an explicit live offer.</summary>
        public bool Implemented => Kind == BarracksEntryKind.Native || Kind == BarracksEntryKind.Ranger ||
            Kind == BarracksEntryKind.Hobilar;

        internal BarracksRosterEntry(string key, string name, string cardLabel, BarracksEntryKind kind,
            string nativeCommand = null, string hoverName = null, string rallyCommand = null,
            int nativeIndex = -1, int availabilityIndex = -1, string note = null,
            string plannedCost = null)
        {
            Key = key; Name = name; CardLabel = cardLabel; Kind = kind;
            NativeCommand = nativeCommand; HoverName = hoverName; RallyCommand = rallyCommand;
            NativeIndex = nativeIndex; AvailabilityIndex = availabilityIndex; Note = note ?? string.Empty;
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
        /// <summary>The author's permanent left-to-right Barracks order. Prices affect text,
        /// availability and payment only; they never move cards.</summary>
        private static readonly IReadOnlyList<BarracksRosterEntry> entries = Array.AsReadOnly(new[]
        {
            Planned("conscript", "Conscript", "Conscript"),
            Native("spearman", "Spearman", "Spearman", "SPEARMAN", "Spearman", 1, 2, 3),
            Native("archer", "Archer", "Archer", "ARCHER", "Archer", 0, 0, 1),
            Native("crossbowman", "Crossbowman", "Crossbow", "XBOWMAN", "XBowman", 3, 1, 2),
            Native("maceman", "Maceman", "Maceman", "MACEMAN", "Maceman", 2, 4, 4),
            Planned("men-at-arms", "Man-at-Arms", "Man-at-Arms"),
            Native("pikeman", "Pikeman", "Pikeman", "PIKEMAN", "Pikeman", 4, 3, 5),
            new BarracksRosterEntry(HobilarKey, "Hobilar", "Hobilar", BarracksEntryKind.Hobilar,
                note: "Requires 1 Spear and 1 Leather Armour."),
            new BarracksRosterEntry(RangerKey, "Ranger", "Ranger", BarracksEntryKind.Ranger),
            Native("swordsman", "Swordsman", "Swordsman", "SWORDSMAN", "Swordsman", 5, 5, 6),
            Planned("sergeant-at-arms", "Sergeant-at-Arms", "Sergeant-at-\nArms"),
            Native("knight", "Knight", "Knight", "KNIGHT", "Knight", 6, 6, 7),
            Planned("templar", "Templar Knight", "Templar Knight",
                plannedCost: "4 Heavy Armour\n1 Mace"),
            Planned("champion", "Knight Champion", "Knight Champion",
                plannedCost: "4 Heavy Armour\n1 Sword",
                note: "Stronghold 3 sword-knight source planned.")
        });
        public static IReadOnlyList<BarracksRosterEntry> Entries => entries;

        private static BarracksRosterEntry Native(string key, string name, string label, string type,
            string hover, int index, int availability, int rally)
            => new BarracksRosterEntry("native:" + key, name, label, BarracksEntryKind.Native,
                "CHIMP_TYPE_" + type, hover, "MAPPER_PLACE_ASSEMBLY_POINT" + rally, index, availability);
        private static BarracksRosterEntry Planned(string key, string name, string label,
            string plannedCost = null, string note = null)
            => new BarracksRosterEntry("planned:" + key, name, label, BarracksEntryKind.Planned,
                note: (plannedCost == null ? "Not yet available; cost not set."
                                           : "Not yet available.")
                    + (note == null ? string.Empty : " " + note),
                plannedCost: plannedCost);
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
