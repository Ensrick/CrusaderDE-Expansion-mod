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
        /// <summary>
        /// UNIT-05k. The native unit whose melee attack sounds this variant makes instead of its
        /// carrier's, or null to keep the carrier's (the Ranger keeps null: its sword audio is the
        /// older AUDIO-01 carrier swap plus the stock-positional combat audio). Only pairs with a
        /// <see cref="UnitVariants.MeleeSoundsOf"/> profile on both sides are routed.
        /// </summary>
        public eChimps? MeleeSoundsAs { get; set; }
    }

    /// <summary>
    /// UNIT-05k. The melee sound cues native plays for one attacking unit type, by role, from the
    /// audited CrusaderDE.dll (Ghidra 12.1.3 headless, 2026-09-23). 0 = native plays nothing in that
    /// role for this type. Sound IDs are eSFX values; SFXManager.stronghold_main_list gives the files.
    /// </summary>
    public sealed class NativeMeleeSounds
    {
        public NativeMeleeSounds(eChimps attacker, int swing, int clash, int kill, int killAlternate, int weaponHit)
        {
            Attacker = attacker; Swing = swing; Clash = clash; Kill = kill; KillAlternate = killAlternate; WeaponHit = weaponHit;
        }

        public eChimps Attacker { get; }
        /// <summary>Played by the attacker's own state machine in state 106 (swing).</summary>
        public int Swing { get; }
        /// <summary>Played by the attacker's own state machine in state 106 against masked target types (steel clash).</summary>
        public int Clash { get; }
        /// <summary>Melee kill, chosen by the melee routine 0x199110 from the ATTACKER's type; victim flag +0x9DC bit 0 clear.</summary>
        public int Kill { get; }
        /// <summary>The same kill with victim flag +0x9DC bit 0 set.</summary>
        public int KillAlternate { get; }
        /// <summary>The weapon impact 0x199110 plays instead of a kill for flagged victims (+0x984, or the victim-type mask).</summary>
        public int WeaponHit { get; }

        /// <summary>The state-machine cues (swing, clash) as a from-to map onto another profile.</summary>
        public int MapStateCue(int soundId, NativeMeleeSounds to)
        {
            if (soundId == 0 || to == null) return soundId;
            if (soundId == Swing) return to.Swing;
            if (soundId == Clash) return to.Clash;
            return soundId;
        }

        /// <summary>The melee-routine cues (kill, alternate kill, weapon hit) as a from-to map.</summary>
        public int MapStrikeCue(int soundId, NativeMeleeSounds to)
        {
            if (soundId == 0 || to == null) return soundId;
            if (soundId == Kill) return to.Kill;
            if (soundId == KillAlternate) return to.KillAlternate;
            if (soundId == WeaponHit) return to.WeaponHit;
            return soundId;
        }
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
        /// UNIT-05k native melee sound profiles, audited in CrusaderDE.dll (Ghidra 12.1.3, 2026-09-23).
        /// Per-type state machines come from the table at RVA 0x321CB0 (8 bytes per eChimps value):
        /// [28] Knight = 0x1493E0, [78] Camel Lancer = 0x1731F0.
        /// * Knight state 106: FX_SWISH 145 when the animation counter is 4 or 13 (call 0x149D4D) and
        ///   FX_STEEL1 65 when it is 5 or 14 against target types in mask 0xA00008000001F (call 0x149D07).
        /// * Camel Lancer state 106 plays no swing and no clash: its only calls in 0x1731F0 are the
        ///   building hit (163/164 by material, the Knight's too), FX_CAMEL_DIE 245 and FX_HORSE_FALL 91.
        /// * Melee routine 0x199110 switches on the ATTACKER's type (unit +0x6E6): Knight shares the
        ///   sword case (with Swordsman) = 119 FX_DEATH_SWORD / 154, weapon hit 188 FX_SWORD_HIT; Camel
        ///   Lancer shares the pike case (with Pikeman) = 240 / 241 (fx\axedeath_*; the managed enum
        ///   names them FX_LORD_KILL / FX_ARAB_LORD_KILL), weapon hit 186 FX_PIKE_HIT (fx\pikebasic_*).
        ///   Sites: 0x1992F6 switch -> call 0x199314; 0x199652 switch -> calls 0x19981E/0x199832/0x199952.
        /// Horse sounds are not part of either attack set.
        /// </summary>
        public static NativeMeleeSounds MeleeSoundsOf(eChimps attacker)
        {
            switch (attacker)
            {
                case eChimps.CHIMP_TYPE_KNIGHT: return new NativeMeleeSounds(attacker, 145, 65, 119, 154, 188);
                case eChimps.CHIMP_TYPE_BEDOUIN_CAMEL_LANCER: return new NativeMeleeSounds(attacker, 0, 0, 240, 241, 186);
                default: return null;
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
