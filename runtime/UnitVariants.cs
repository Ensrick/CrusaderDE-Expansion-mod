using System;
using System.Collections.Generic;
using SHCDESE.API;
using SHCDESE.Interop;

namespace RangerPrototype
{
    /// <summary>
    /// The seed of the unit framework (see UNIT_FRAMEWORK.md). A mod unit is a real native unit of
    /// some carrier type that the mod tells apart by global unit ID. Services written from now on
    /// ask this registry instead of naming a carrier or a unit, so a second unit is a registration,
    /// not a copy of the Ranger's code.
    ///
    /// Deliberately small: only what the surfaces built so far need. Older Ranger services still
    /// take the single <c>IsRanger</c> predicate and migrate on `dev` after the Ranger ships.
    /// </summary>
    public sealed class UnitVariant
    {
        public UnitVariant(string key, eChimps carrier, Func<int, bool> owns, string pluralName)
        {
            Key = key ?? throw new ArgumentNullException(nameof(key));
            Carrier = carrier;
            Owns = owns ?? throw new ArgumentNullException(nameof(owns));
            PluralName = pluralName ?? throw new ArgumentNullException(nameof(pluralName));
            RallyCategory = UnitVariants.RallyCategoryOf(carrier);
        }

        /// <summary>Stable key, e.g. "shc2:ranger". Also the Tweaker settings key.</summary>
        public string Key { get; }
        /// <summary>The native type every unit of this variant actually is.</summary>
        public eChimps Carrier { get; }
        /// <summary>True when the unit ID is this variant. Must already check the carrier.</summary>
        public Func<int, bool> Owns { get; }
        /// <summary>Shown to the player, e.g. in "Select/Deselect Rangers".</summary>
        public string PluralName { get; }
        /// <summary>
        /// RALLY-01. The carrier's native Barracks rally category (the index into the per-player
        /// assembly-point and formation-counter arrays, and the offset of its
        /// MAPPER_PLACE_ASSEMBLY_POINT mapper), or -1 when the carrier has no Barracks flag.
        /// </summary>
        public int RallyCategory { get; }
        /// <summary>Which per-player formation counters the carrier's state machine bumps.</summary>
        public int[] RallyCounterIndices => UnitVariants.RallyCounterIndicesOf(Carrier);
    }

    public static class UnitVariants
    {
        private static readonly List<UnitVariant> registered = new List<UnitVariant>();

        public static IReadOnlyList<UnitVariant> All => registered;

        public static void Register(UnitVariant variant)
        {
            if (variant == null) throw new ArgumentNullException(nameof(variant));
            foreach (UnitVariant existing in registered)
                if (string.Equals(existing.Key, variant.Key, StringComparison.OrdinalIgnoreCase))
                    throw new InvalidOperationException("Unit variant already registered: " + variant.Key);
            registered.Add(variant);
        }

        public static bool IsCarrier(eChimps type)
        {
            foreach (UnitVariant variant in registered) if (variant.Carrier == type) return true;
            return false;
        }

        public static UnitVariant Find(string key)
        {
            if (string.IsNullOrEmpty(key)) return null;
            foreach (UnitVariant variant in registered)
                if (string.Equals(variant.Key, key, StringComparison.OrdinalIgnoreCase)) return variant;
            return null;
        }

        /// <summary>
        /// RALLY-01 carrier facts, from the audited CrusaderDE.dll (Ghidra, 2026-09-23): the
        /// Archer state machine (RVA 0x13F540) asks the rally selector 0xBED20 with category 0
        /// and bumps formation counter [0]; the Knight state machine (0x1493E0) asks with
        /// category 6 and bumps counters [5] and [6] (it shares the Swordsman's training-ground
        /// list). Only carriers the mod actually rides are listed; anything else has no flag.
        /// </summary>
        public static int RallyCategoryOf(eChimps carrier)
        {
            switch (carrier)
            {
                case eChimps.CHIMP_TYPE_ARCHER: return 0;
                case eChimps.CHIMP_TYPE_KNIGHT: return 6;
                default: return -1;
            }
        }

        public static int[] RallyCounterIndicesOf(eChimps carrier)
        {
            switch (carrier)
            {
                case eChimps.CHIMP_TYPE_ARCHER: return new[] { 0 };
                case eChimps.CHIMP_TYPE_KNIGHT: return new[] { 5, 6 };
                default: return new int[0];
            }
        }

        /// <summary>
        /// Which variant a unit is: a registered mod unit, or null for a plain native unit of that
        /// carrier. Callers must already hold the engine lock.
        /// </summary>
        public static UnitVariant Classify(int unitId)
        {
            foreach (UnitVariant variant in registered)
                if (variant.Owns(unitId)) return variant;
            return null;
        }
    }
}
