using System;
using System.Globalization;
using BepInEx.Configuration;
using BepInEx.Logging;

namespace RangerPrototype
{
    /// <summary>
    /// UNIT-05m/p wiring: reads [Hobilar] PennantChance, SpecialCoatEvery and SpecialCoatOrder, then has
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
            int every = config.Bind("Hobilar", "SpecialCoatEvery", HobilarAppearancePolicy.DefaultSpecialCoatEvery,
                "UNIT-05m: every Nth Hobilar WITHIN each group (pennant / no pennant, counted separately per player) gets " +
                "a special coat; the rest keep native brown. Default 4 = exactly 1 in 4 of each group. 0 = all brown.").Value;
            if (every < 0) { log.LogWarning("[Hobilar] SpecialCoatEvery must be 0 or more; using 4."); every = HobilarAppearancePolicy.DefaultSpecialCoatEvery; }
            HobilarCoat[] order = HobilarAppearancePolicy.ParseCoatOrder(config.Bind("Hobilar", "SpecialCoatOrder",
                HobilarAppearancePolicy.DefaultSpecialCoatOrder,
                "UNIT-05m: special coats in rotation, comma-separated from brown, grey, white, black. Each group has its " +
                "own rotation, so both see every colour. Default grey,white,black.").Value, out bool fallback);
            if (fallback) log.LogWarning("[Hobilar] SpecialCoatOrder must list coats from brown, grey, white, black; using grey,white,black.");
            var policy = new HobilarAppearancePolicy(chance, every, order);
            identities.HobilarAppearanceNext = policy.Next;
            identities.HobilarStateFromTotal = policy.FromTotal;
            identities.HobilarLegacyAppearance = policy.ForLegacy;
            if (!policy.PennantExact)
                log.LogWarning($"[Hobilar] PennantChance {chance.ToString(CultureInfo.InvariantCulture)} has no exact cycle of 20 or fewer; using the closest {policy.PennantCycleLength}-step cycle.");
            log.LogInfo("Hobilar appearance (per player, per new Hobilar): " + policy.Describe() + ".");
            return policy;
        }
    }
}
