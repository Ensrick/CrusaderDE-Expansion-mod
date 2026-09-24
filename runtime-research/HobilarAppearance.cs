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
    /// UNIT-05m/p appearance cycles. Author 2026-09-23 (revised): "It should be pretty exact too,
    /// not super random. Literally cycling with each hire to match those numbers exactly." Pennants:
    /// 40% (60% have none). Coats: 25% each. Each is a fixed repeating cycle derived from the cfg
    /// ratio (smallest exact cycle, capped); the two cycles advance together per new Hobilar of one
    /// player, so with the defaults (5 and 4 steps) all eight looks appear within 20 Hobilars.
    /// </summary>
    internal sealed class HobilarAppearancePolicy
    {
        internal const double DefaultPennantChance = 0.4;
        internal const string DefaultCoatWeights = "25,25,25,25";
        internal const int MaxPennantCycle = 20;
        internal const int MaxCoatCycle = 100;
        private const double Epsilon = 1e-9;

        private readonly bool[] pennantCycle;
        private readonly HobilarCoat[] coatCycle;
        private readonly double[] coatShares;

        internal HobilarAppearancePolicy(double pennantChance, double[] coatWeights)
        {
            if (double.IsNaN(pennantChance) || pennantChance < 0 || pennantChance > 1)
                throw new ArgumentOutOfRangeException(nameof(pennantChance));
            if (coatWeights == null || coatWeights.Length != HobilarAppearance.CoatNames.Length)
                throw new ArgumentException("Exactly four coat weights are required.", nameof(coatWeights));
            double total = 0;
            foreach (double weight in coatWeights)
            {
                if (double.IsNaN(weight) || double.IsInfinity(weight) || weight < 0)
                    throw new ArgumentOutOfRangeException(nameof(coatWeights));
                total += weight;
            }
            if (total <= 0) throw new ArgumentException("At least one coat weight must be positive.", nameof(coatWeights));
            PennantChance = pennantChance;
            coatShares = new double[coatWeights.Length];
            for (int i = 0; i < coatWeights.Length; i++) coatShares[i] = coatWeights[i] / total;
            pennantCycle = BuildPennantCycle(pennantChance, out bool pennantExact);
            coatCycle = BuildCoatCycle(coatShares, out bool coatExact);
            PennantExact = pennantExact;
            CoatExact = coatExact;
        }

        internal double PennantChance { get; }
        internal bool PennantExact { get; }
        internal bool CoatExact { get; }
        internal double CoatWeight(HobilarCoat coat) => coatShares[(int)coat];
        internal int PennantCycleLength => pennantCycle.Length;
        internal int CoatCycleLength => coatCycle.Length;
        internal bool PennantAt(int step) => pennantCycle[step];
        internal HobilarCoat CoatAt(int step) => coatCycle[step];

        /// <summary>Appearance of a player's n-th Hobilar (n = 0, 1, 2 ...).</summary>
        internal byte ForIndex(long index)
        {
            if (index < 0) throw new ArgumentOutOfRangeException(nameof(index));
            return HobilarAppearance.Make(coatCycle[(int)(index % coatCycle.Length)],
                pennantCycle[(int)(index % pennantCycle.Length)]);
        }

        /// <summary>
        /// A Hobilar with an identity but no stored look (save written before 0.8.21): the cycle
        /// position is its global ID, so reloading that old save always shows the same horse.
        /// </summary>
        internal byte ForLegacy(int globalId) => ForIndex((uint)globalId);

        internal string Describe()
        {
            var text = new System.Text.StringBuilder("pennant cycle ");
            foreach (bool pennant in pennantCycle) text.Append(pennant ? 'P' : '-');
            text.Append(", coat cycle ");
            for (int i = 0; i < coatCycle.Length; i++)
                text.Append(i == 0 ? "" : ",").Append(HobilarAppearance.CoatNames[(int)coatCycle[i]]);
            return text.ToString();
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

        /// <summary>
        /// Smallest n (up to 100) where every coat share is a whole number of steps; otherwise n =
        /// 100 by largest remainder. Order is a smooth weighted round-robin, ties to the listed
        /// order, so equal weights give brown, grey, white, black.
        /// </summary>
        internal static HobilarCoat[] BuildCoatCycle(double[] shares, out bool exact)
        {
            int length = MaxCoatCycle;
            int[] counts = null;
            exact = false;
            for (int n = 1; n <= MaxCoatCycle && counts == null; n++)
            {
                bool whole = true;
                for (int i = 0; i < shares.Length && whole; i++)
                    whole = Math.Abs(shares[i] * n - Math.Round(shares[i] * n)) <= Epsilon * n;
                if (!whole) continue;
                length = n;
                counts = new int[shares.Length];
                for (int i = 0; i < shares.Length; i++) counts[i] = (int)Math.Round(shares[i] * n);
                exact = true;
            }
            if (counts == null)
            {
                counts = new int[shares.Length];
                var remainders = new double[shares.Length];
                int assigned = 0;
                for (int i = 0; i < shares.Length; i++)
                {
                    counts[i] = (int)Math.Floor(shares[i] * length);
                    remainders[i] = shares[i] * length - counts[i];
                    assigned += counts[i];
                }
                while (assigned < length)
                {
                    int best = 0;
                    for (int i = 1; i < shares.Length; i++) if (remainders[i] > remainders[best] + Epsilon) best = i;
                    counts[best]++; remainders[best] = -1; assigned++;
                }
            }
            var cycle = new HobilarCoat[length];
            var current = new int[shares.Length];
            for (int step = 0; step < length; step++)
            {
                int pick = -1;
                for (int i = 0; i < shares.Length; i++)
                {
                    current[i] += counts[i];
                    if (counts[i] > 0 && (pick < 0 || current[i] > current[pick])) pick = i;
                }
                current[pick] -= length;
                cycle[step] = (HobilarCoat)pick;
            }
            return cycle;
        }

        /// <summary>Parses "brown,grey,white,black" weights. Bad text falls back to equal weights.</summary>
        internal static double[] ParseCoatWeights(string text, out bool usedDefault)
        {
            usedDefault = false;
            string[] parts = (text ?? "").Split(',');
            var weights = new double[HobilarAppearance.CoatNames.Length];
            double total = 0;
            bool ok = parts.Length == weights.Length;
            for (int i = 0; ok && i < weights.Length; i++)
            {
                ok = double.TryParse(parts[i].Trim(), NumberStyles.Float, CultureInfo.InvariantCulture, out weights[i]) &&
                    !double.IsNaN(weights[i]) && !double.IsInfinity(weights[i]) && weights[i] >= 0;
                if (ok) total += weights[i];
            }
            if (ok && total > 0) return weights;
            usedDefault = true;
            return new double[] { 25, 25, 25, 25 };
        }

        internal static double ClampChance(double value, out bool clamped)
        {
            double result = double.IsNaN(value) ? DefaultPennantChance : Math.Min(1, Math.Max(0, value));
            clamped = result != value;
            return result;
        }
    }
}
