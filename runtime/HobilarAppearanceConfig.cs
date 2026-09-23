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
                "Chance (0-1) that a newly recruited or placed Hobilar carries a pennant on his spear " +
                "(UNIT-05p default 0.6 = 60%). Chosen once per Hobilar and kept through save/load.").Value, out bool clamped);
            if (clamped) log.LogWarning("[Hobilar] PennantChance is outside 0-1; clamped to " + chance.ToString(CultureInfo.InvariantCulture) + ".");
            double[] weights = HobilarAppearancePolicy.ParseCoatWeights(config.Bind("Hobilar", "CoatWeights",
                HobilarAppearancePolicy.DefaultCoatWeights,
                "Relative odds of the four horse coats, in the order brown,grey,white,black (UNIT-05m default " +
                "25,25,25,25 = each 25%). Chosen once per Hobilar, independently of the pennant.").Value, out bool fallback);
            if (fallback) log.LogWarning("[Hobilar] CoatWeights must be four non-negative numbers with a positive sum; using 25,25,25,25.");
            var policy = new HobilarAppearancePolicy(chance, weights, new Random());
            identities.HobilarAppearanceRoller = policy.Roll;
            identities.HobilarLegacyAppearance = policy.ForLegacy;
            log.LogInfo(string.Format(CultureInfo.InvariantCulture,
                "Hobilar appearance odds: pennant {0:P0}; coats brown {1:P0}, grey {2:P0}, white {3:P0}, black {4:P0}.",
                chance, policy.CoatWeight(HobilarCoat.Brown), policy.CoatWeight(HobilarCoat.Grey),
                policy.CoatWeight(HobilarCoat.White), policy.CoatWeight(HobilarCoat.Black)));
            return policy;
        }
    }
}
