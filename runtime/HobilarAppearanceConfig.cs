using System;
using System.Globalization;
using BepInEx.Configuration;
using BepInEx.Logging;

namespace RangerPrototype
{
    /// <summary>
    /// UNIT-05m/p wiring: reads [Hobilar] PennantChance and CoatWeights, then has
    /// <see cref="VariantIdentities"/> roll each new Hobilar's coat and pennant once, at the moment
    /// its exact global-ID identity is added (Barracks receipt or editor placement). The byte is
    /// saved with the identity, so it is stable across frames and save/load.
    /// </summary>
    internal static class HobilarAppearanceConfig
    {
        internal static HobilarAppearancePolicy Bind(ConfigFile config, VariantIdentities identities, ManualLogSource log)
        {
            double chance = HobilarAppearancePolicy.ClampChance(config.Bind("Hobilar", "PennantChance",
                HobilarAppearancePolicy.DefaultPennantChance,
                "Share (0-1) of each player's Hobilars that carry a pennant (UNIT-05p default 0.4: exactly 2 in every 5, " +
                "60% carry none). Not random: a fixed repeating cycle, the smallest (up to 20) that matches exactly. " +
                "Chosen once per Hobilar and kept through save/load.").Value, out bool clamped);
            if (clamped) log.LogWarning("[Hobilar] PennantChance is outside 0-1; clamped to " + chance.ToString(CultureInfo.InvariantCulture) + ".");
            double[] weights = HobilarAppearancePolicy.ParseCoatWeights(config.Bind("Hobilar", "CoatWeights",
                HobilarAppearancePolicy.DefaultCoatWeights,
                "Relative shares of the four horse coats, in the order brown,grey,white,black (UNIT-05m default " +
                "25,25,25,25: brown, grey, white, black in turn). Not random: a fixed repeating cycle (up to 100 " +
                "steps) per player, independent of the pennant cycle.").Value, out bool fallback);
            if (fallback) log.LogWarning("[Hobilar] CoatWeights must be four non-negative numbers with a positive sum; using 25,25,25,25.");
            var policy = new HobilarAppearancePolicy(chance, weights);
            identities.HobilarAppearanceForIndex = policy.ForIndex;
            identities.HobilarLegacyAppearance = policy.ForLegacy;
            if (!policy.PennantExact)
                log.LogWarning($"[Hobilar] PennantChance {chance.ToString(CultureInfo.InvariantCulture)} has no exact cycle of 20 or fewer; using the closest {policy.PennantCycleLength}-step cycle.");
            if (!policy.CoatExact)
                log.LogWarning($"[Hobilar] CoatWeights have no exact cycle of {HobilarAppearancePolicy.MaxCoatCycle} or fewer; using the closest {policy.CoatCycleLength}-step cycle.");
            log.LogInfo("Hobilar appearance (per player, per new Hobilar): " + policy.Describe() + ".");
            return policy;
        }
    }
}
