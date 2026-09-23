using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Reflection;
using BepInEx.Logging;
using SHCDESE.Interop;

namespace RangerPrototype
{
    /// <summary>Optional, startup-only contract with Tweaker's general custom-unit registry.
    /// No hard assembly dependency, native type allocation, or writes to native Archer tables.</summary>
    public static class RangerModdedUnitSettings
    {
        public const string UnitKey = "shc2:ranger";
        public static bool Enabled { get; private set; } = true;
        public static int GoldCost { get; private set; } = 24;
        public static int HealthNumerator { get; private set; } = 1500;
        public const int HealthDenominator = 1000;
        /// <summary>
        /// BAL-01. Movement on the game's own speed scale: 0..6, LOWER IS FASTER (SE
        /// `SetDefaultSpeed` clamps to that range; see the Tweaker's docs/shcde-se/API_REFERENCE.md).
        /// Each value is one extra native update between movement steps, so 0 is the fastest ground
        /// unit and 1 is one step below it - the author's call for the Ranger. This replaced a
        /// percentage (MovementPercent, 90) that could not express the scale players know, and could
        /// not express "faster than the carrier" at all.
        /// </summary>
        public static int Speed { get; private set; } = 2;

        /// <summary>
        /// BAL-01. Local override from BepInEx config, applied at startup. The logged speed table
        /// (RANGER_SPEED_TABLE, 2026-09-22) shows the fastest real ground tier is 1 - Archer,
        /// Spearman, Maceman, Knight - and 0 holds only the CHIMP_NUM_TYPES sentinel. So the author's
        /// rule "one below the max speed" is 2: Crossbowman/Pikeman tier, ~67% of an Archer.
        /// </summary>
        internal static void OverrideSpeed(int value) => Speed = Math.Max(0, Math.Min(6, value));
        public static eChimps MeleeSource { get; private set; } = eChimps.CHIMP_TYPE_SWORDSMAN;
        public static UnitGoodCosts Goods { get; private set; } = new UnitGoodCosts(
            eGoods32.STORED_BOWS, eGoods32.STORED_SWORDS, eGoods32.STORED_NULL, eGoods32.STORED_NULL);
        public static bool TweakerConnected { get; private set; }
        public static string Diagnostic { get; private set; } = "Provider defaults";

        internal static void Initialize(ManualLogSource log)
        {
            const string apiName = "CrusaderDETweaker.Config.ModdedUnits.ModdedUnitConfigApi";
            // Prefer a future integrated Tweaker API over the separately packaged extension.
            Type api = AppDomain.CurrentDomain.GetAssemblies().OrderBy(a => a.GetName().Name == "CrusaderDETweaker" ? 0 : 1)
                .Select(a => a.GetType(apiName, false)).FirstOrDefault(t => t != null);
            if (api == null)
            {
                log.LogInfo("Ranger custom-unit configuration API unavailable; using provider defaults.");
                return;
            }
            try
            {
                var defaults = new Dictionary<string, object>
                {
                    ["Enabled"] = true, ["GoldCost"] = 24, ["HealthMultiplier"] = 1.5d,
                    ["Speed"] = 2, ["MeleeSource"] = "CHIMP_TYPE_SWORDSMAN",
                    ["RecruitmentGoods"] = new[] { "STORED_BOWS", "STORED_SWORDS" }
                };
                MethodInfo register = api.GetMethod("TryRegisterUnit", BindingFlags.Public | BindingFlags.Static);
                MethodInfo read = api.GetMethod("TryGetUnit", BindingFlags.Public | BindingFlags.Static);
                if (register == null || read == null) throw new MissingMethodException(apiName, "TryRegisterUnit/TryGetUnit");
                object[] registration = { UnitKey, defaults, defaults.Keys.ToArray(), null };
                if (!(bool)register.Invoke(null, registration)) throw new InvalidOperationException(Convert.ToString(registration[3]));
                object[] lookup = { UnitKey, null, null };
                if (!(bool)read.Invoke(null, lookup)) throw new InvalidOperationException(Convert.ToString(lookup[2]));
                var settings = lookup[1] as IDictionary<string, object>
                    ?? throw new InvalidOperationException("Tweaker returned no typed unit settings.");
                ApplyValidated(settings);
                TweakerConnected = true;
                Diagnostic = Convert.ToString(lookup[2]);
                log.LogInfo($"RANGER_MODDED_CONFIG connected: id={UnitKey}, enabled={Enabled}, gold={GoldCost}, " +
                    $"HPx={HealthNumerator / 1000d}, speed={Speed}, meleeSource={MeleeSource}; {Diagnostic}");
            }
            catch (Exception error)
            {
                Diagnostic = (error is TargetInvocationException && error.InnerException != null ? error.InnerException : error).Message;
                log.LogError("Ranger custom-unit config rejected atomically; provider defaults retained: " + Diagnostic);
            }
        }

        private static void ApplyValidated(IDictionary<string, object> values)
        {
            bool enabled = Convert.ToBoolean(values["Enabled"], CultureInfo.InvariantCulture);
            int gold = ExactInt(values["GoldCost"], 0, 1000000, "GoldCost");
            // An older Tweaker registry may still hold the retired MovementPercent key; it is ignored.
            int speed = values.ContainsKey("Speed") ? ExactInt(values["Speed"], 0, 6, "Speed") : 2;
            double health = Convert.ToDouble(values["HealthMultiplier"], CultureInfo.InvariantCulture);
            if (double.IsNaN(health) || double.IsInfinity(health) || health < .001 || health > 1000)
                throw new InvalidOperationException("HealthMultiplier must be between0.001and1000.");
            int healthNumerator = checked((int)Math.Round(health * 1000, MidpointRounding.AwayFromZero));
            if (!Enum.TryParse(Convert.ToString(values["MeleeSource"], CultureInfo.InvariantCulture), false, out eChimps source)
                || !Enum.IsDefined(typeof(eChimps), source) || source == eChimps.CHIMP_TYPE_NULL)
                throw new InvalidOperationException("MeleeSource must be an existing native CHIMP_TYPE name.");
            var list = values["RecruitmentGoods"] as System.Collections.IEnumerable;
            if (list == null || values["RecruitmentGoods"] is string)
                throw new InvalidOperationException("RecruitmentGoods must be an array of up to4 native STORED_ names.");
            var goods = new List<eGoods32>();
            foreach (object item in list)
            {
                if (goods.Count >= 4 || !Enum.TryParse(Convert.ToString(item, CultureInfo.InvariantCulture), false, out eGoods32 good)
                    || !Enum.IsDefined(typeof(eGoods32), good) || good == eGoods32.STORED_NULL
                    || good == eGoods32._SE_REQUIRE_HORSE || !good.ToString().StartsWith("STORED_", StringComparison.Ordinal))
                    throw new InvalidOperationException("RecruitmentGoods supports up to4 stockpile requirements; horse accounting is not in this provider's current contract.");
                goods.Add(good);
            }
            while (goods.Count < 4) goods.Add(eGoods32.STORED_NULL);
            // Assign only after the complete unit configuration is validated.
            var costs = new UnitGoodCosts(goods[0], goods[1], goods[2], goods[3]);
            Enabled = enabled; GoldCost = gold; HealthNumerator = healthNumerator;
            Speed = speed; MeleeSource = source; Goods = costs;
        }

        private static int ExactInt(object value, int minimum, int maximum, string key)
        {
            double number = Convert.ToDouble(value, CultureInfo.InvariantCulture);
            if (double.IsNaN(number) || double.IsInfinity(number) || number != Math.Truncate(number) || number < minimum || number > maximum)
                throw new InvalidOperationException(key + " must be an integer in " + minimum + ".." + maximum + ".");
            return (int)number;
        }
    }
}
