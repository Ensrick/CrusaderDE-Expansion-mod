using System;
using System.Globalization;

namespace RangerPrototype
{
    /// <summary>
    /// UNIT-05m horse coat and UNIT-05p pennant choice for one exact Hobilar global ID.
    /// Encoded in one byte: bits 0-1 coat, bit 2 pennant. The value is rolled once, stored in
    /// <see cref="VariantIdentities"/> and saved with it, so it never changes between frames
    /// or across save/load. Pure logic; no Unity or native access.
    /// </summary>
    internal enum HobilarCoat : byte { Brown = 0, Grey = 1, White = 2, Black = 3 }

    internal static class HobilarAppearance
    {
        internal const byte PennantBit = 0x04;
        internal const byte CoatMask = 0x03;
        internal const int Count = 8;
        internal static readonly string[] CoatNames = { "brown", "grey", "white", "black" };

        internal static bool IsValid(byte value) => value < Count;
        internal static HobilarCoat Coat(byte value) => (HobilarCoat)(value & CoatMask);
        internal static bool HasPennant(byte value) => (value & PennantBit) != 0;
        internal static byte Make(HobilarCoat coat, bool pennant) =>
            (byte)(((byte)coat & CoatMask) | (pennant ? PennantBit : 0));

        /// <summary>File stem of this variant's colour atlas, e.g. "grey-pennant" or "white-plain".</summary>
        internal static string Name(byte value) =>
            CoatNames[(int)Coat(value)] + (HasPennant(value) ? "-pennant" : "-plain");
    }

    /// <summary>
    /// Per-player cycle position, saved with the identities: how many Hobilars this player has
    /// been given a look for, and how many of those were pennant / plain.
    /// </summary>
    internal struct HobilarCycleState
    {
        public long Total;
        public long Pennant;
        public long Plain;
    }

    /// <summary>
    /// UNIT-05m/p appearance rules, deterministic (author 2026-09-23: "not super random. Literally
    /// cycling with each hire", then "exactly 1 in 4 with a pennant gets a horse color and 1 in 4
    /// without a pennant gets a horse color"). Each player's new Hobilars step through:
    /// <list type="bullet">
    /// <item>a pennant cycle from PennantChance (0.4: none, pennant, none, pennant, none);</item>
    /// <item>a separate coat counter per group (pennant / plain): every SpecialCoatEvery-th Hobilar
    /// of that group gets the next special coat (grey, white, black, rotating per group); the rest
    /// keep native brown.</item>
    /// </list>
    /// </summary>
    internal sealed class HobilarAppearancePolicy
    {
        internal const double DefaultPennantChance = 0.4;
        internal const int DefaultSpecialCoatEvery = 4;
        internal const string DefaultSpecialCoatOrder = "grey,white,black";
        internal const int MaxPennantCycle = 20;
        private const double Epsilon = 1e-9;

        private readonly bool[] pennantCycle;
        private readonly int pennantsPerCycle;
        private readonly HobilarCoat[] specialOrder;

        internal HobilarAppearancePolicy(double pennantChance, int specialCoatEvery, HobilarCoat[] specialCoatOrder)
        {
            if (double.IsNaN(pennantChance) || pennantChance < 0 || pennantChance > 1)
                throw new ArgumentOutOfRangeException(nameof(pennantChance));
            if (specialCoatEvery < 0) throw new ArgumentOutOfRangeException(nameof(specialCoatEvery));
            if (specialCoatEvery > 0 && (specialCoatOrder == null || specialCoatOrder.Length == 0))
                throw new ArgumentException("A special coat order is required.", nameof(specialCoatOrder));
            PennantChance = pennantChance;
            SpecialCoatEvery = specialCoatEvery;
            specialOrder = specialCoatOrder == null ? new HobilarCoat[0] : (HobilarCoat[])specialCoatOrder.Clone();
            pennantCycle = BuildPennantCycle(pennantChance, out bool exact);
            PennantExact = exact;
            foreach (bool pennant in pennantCycle) if (pennant) pennantsPerCycle++;
        }

        internal double PennantChance { get; }
        internal bool PennantExact { get; }
        /// <summary>0 = every Hobilar keeps native brown.</summary>
        internal int SpecialCoatEvery { get; }
        internal int PennantCycleLength => pennantCycle.Length;
        internal bool PennantAt(int step) => pennantCycle[step];

        /// <summary>Look of the player's next Hobilar; advances the state by one.</summary>
        internal byte Next(ref HobilarCycleState state)
        {
            if (state.Total < 0 || state.Pennant < 0 || state.Plain < 0)
                throw new ArgumentOutOfRangeException(nameof(state));
            bool pennant = pennantCycle[(int)(state.Total % pennantCycle.Length)];
            long inGroup = (pennant ? state.Pennant : state.Plain) + 1;   // 1-based within the group
            HobilarCoat coat = HobilarCoat.Brown;
            if (SpecialCoatEvery > 0 && inGroup % SpecialCoatEvery == 0)
                coat = specialOrder[(int)((inGroup / SpecialCoatEvery - 1) % specialOrder.Length)];
            state.Total++;
            if (pennant) state.Pennant++; else state.Plain++;
            return HobilarAppearance.Make(coat, pennant);
        }

        /// <summary>Group counters implied by a total alone (0.8.43 saves stored only the total).</summary>
        internal HobilarCycleState FromTotal(long total)
        {
            if (total < 0) throw new ArgumentOutOfRangeException(nameof(total));
            long pennants = total / pennantCycle.Length * pennantsPerCycle;
            for (int i = 0; i < total % pennantCycle.Length; i++) if (pennantCycle[i]) pennants++;
            return new HobilarCycleState { Total = total, Pennant = pennants, Plain = total - pennants };
        }

        /// <summary>
        /// A Hobilar with an identity but no stored look (save written before 0.8.21): its global
        /// ID is its cycle position, so reloading that old save always shows the same horse.
        /// </summary>
        internal byte ForLegacy(int globalId)
        {
            HobilarCycleState state = FromTotal((uint)globalId);
            return Next(ref state);
        }

        internal string Describe()
        {
            var text = new System.Text.StringBuilder("pennant cycle ");
            foreach (bool pennant in pennantCycle) text.Append(pennant ? 'P' : '-');
            if (SpecialCoatEvery == 0) return text.Append(", all brown").ToString();
            text.Append(", every ").Append(SpecialCoatEvery).Append("th of each group: ");
            for (int i = 0; i < specialOrder.Length; i++)
                text.Append(i == 0 ? "" : ",").Append(HobilarAppearance.CoatNames[(int)specialOrder[i]]);
            return text.Append(", else brown").ToString();
        }

        /// <summary>
        /// Smallest n (up to 20) with k/n equal to the chance; otherwise the closest n. The k
        /// pennants are spread evenly: step i has one when floor((i*k + n/2)/n) steps up, so
        /// 2 in 5 gives none, pennant, none, pennant, none.
        /// </summary>
        internal static bool[] BuildPennantCycle(double chance, out bool exact)
        {
            int bestN = 1, bestK = (int)Math.Round(chance);
            double bestError = Math.Abs(bestK - chance);
            for (int n = 1; n <= MaxPennantCycle && bestError > Epsilon; n++)
            {
                int k = (int)Math.Round(chance * n);
                double error = Math.Abs((double)k / n - chance);
                if (error < bestError - Epsilon) { bestN = n; bestK = k; bestError = error; }
            }
            exact = bestError <= Epsilon;
            var cycle = new bool[bestN];
            int offset = bestN / 2;
            for (int i = 0; i < bestN; i++)
                cycle[i] = ((i + 1) * bestK + offset) / bestN > (i * bestK + offset) / bestN;
            return cycle;
        }

        /// <summary>Parses e.g. "grey,white,black". Bad text falls back to the default order.</summary>
        internal static HobilarCoat[] ParseCoatOrder(string text, out bool usedDefault)
        {
            usedDefault = false;
            var order = new System.Collections.Generic.List<HobilarCoat>();
            foreach (string part in (text ?? "").Split(','))
            {
                int index = Array.IndexOf(HobilarAppearance.CoatNames, part.Trim().ToLowerInvariant());
                if (index < 0) { order.Clear(); break; }
                order.Add((HobilarCoat)index);
            }
            if (order.Count > 0 && order.Count <= 16) return order.ToArray();
            usedDefault = true;
            return new[] { HobilarCoat.Grey, HobilarCoat.White, HobilarCoat.Black };
        }

        internal static double ClampChance(double value, out bool clamped)
        {
            double result = double.IsNaN(value) ? DefaultPennantChance : Math.Min(1, Math.Max(0, value));
            clamped = result != value;
            return result;
        }
    }
}
