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
    /// Odds for a new Hobilar. Author 2026-09-23: 60% pennant, and each of the four coats at
    /// 25%, chosen independently. Both are config values.
    /// </summary>
    internal sealed class HobilarAppearancePolicy
    {
        internal const double DefaultPennantChance = 0.6;
        internal const string DefaultCoatWeights = "25,25,25,25";

        private readonly double pennantChance;
        private readonly double[] coatWeights;
        private readonly double coatTotal;
        private readonly Random random;
        private readonly object gate = new object();

        internal HobilarAppearancePolicy(double pennantChance, double[] coatWeights, Random random)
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
            this.pennantChance = pennantChance;
            this.coatWeights = (double[])coatWeights.Clone();
            coatTotal = total;
            this.random = random ?? throw new ArgumentNullException(nameof(random));
        }

        internal double PennantChance => pennantChance;
        internal double CoatWeight(HobilarCoat coat) => coatWeights[(int)coat] / coatTotal;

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

        /// <summary>A fresh independent roll for a newly recruited or placed Hobilar.</summary>
        internal byte Roll()
        {
            double coatDraw, pennantDraw;
            lock (gate) { coatDraw = random.NextDouble(); pennantDraw = random.NextDouble(); }
            return From(coatDraw, pennantDraw);
        }

        /// <summary>
        /// Deterministic choice for a Hobilar that has an identity but no stored appearance
        /// (a save written before UNIT-05m/p). The same global ID gives the same variant every
        /// time that old save is loaded; the next save then stores it.
        /// </summary>
        internal byte ForLegacy(int globalId)
        {
            ulong state = unchecked((ulong)(uint)globalId * 0x9E3779B97F4A7C15UL + 0x5EED05F0UL);
            double coatDraw = UnitInterval(SplitMix(ref state));
            double pennantDraw = UnitInterval(SplitMix(ref state));
            return From(coatDraw, pennantDraw);
        }

        private byte From(double coatDraw, double pennantDraw)
        {
            double threshold = coatDraw * coatTotal;
            int coat = coatWeights.Length - 1;
            double cumulative = 0;
            for (int i = 0; i < coatWeights.Length; i++)
            {
                cumulative += coatWeights[i];
                if (coatWeights[i] > 0 && threshold < cumulative) { coat = i; break; }
            }
            while (coatWeights[coat] <= 0) coat--; // floating-point tail lands on the last positive weight
            return HobilarAppearance.Make((HobilarCoat)coat, pennantDraw < pennantChance);
        }

        private static ulong SplitMix(ref ulong state)
        {
            ulong z = unchecked(state += 0x9E3779B97F4A7C15UL);
            z = unchecked((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9UL);
            z = unchecked((z ^ (z >> 27)) * 0x94D049BB133111EBUL);
            return z ^ (z >> 31);
        }

        private static double UnitInterval(ulong value) => (value >> 11) * (1.0 / (1UL << 53));
    }
}
