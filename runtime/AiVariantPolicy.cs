using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text;

namespace RangerPrototype
{
    /// <summary>One `[AI] RosterEdits` entry: `SK_LORD.field=value` on the native AIC record.</summary>
    internal struct AiRosterEdit
    {
        public string Lord;
        public string Field;
        public int Value;
    }

    /// <summary>
    /// AI-06/AI-09 (AI_LORDS.md section 3.4, design A): which AI lords convert which share of their
    /// own carrier purchases (Archer -> Ranger, Knight -> Hobilar). Pure data and arithmetic, no
    /// game or BepInEx types, so the offline `runtime-tests` project compiles it as-is.
    ///
    /// A share is a fraction 0..1 of that lord's carrier purchases. It is not random: it becomes the
    /// same exact repeating cycle the Hobilar pennant split uses (`HobilarAppearancePolicy.BuildPennantCycle`,
    /// smallest exact cycle up to 20 steps), walked per AI player and per variant, so a game replays
    /// the same decisions (NET-01 stays possible). Lords are named by their `AILords` enum name
    /// (`SK_WOLF`); the caller decides which names exist. A lord with no entry gets the variant's
    /// default share (0 unless configured), so the AI-04 question (Arabic lords) is answered by
    /// listing only the lords the author wants.
    /// </summary>
    internal sealed class AiVariantPolicy
    {
        internal const double Epsilon = 1e-9;

        private sealed class VariantShares
        {
            internal readonly Dictionary<string, double> ByLord = new Dictionary<string, double>(StringComparer.OrdinalIgnoreCase);
            internal readonly Dictionary<double, bool[]> Cycles = new Dictionary<double, bool[]>();
            internal double Default;
            internal int MaxAlive;
        }

        private readonly Dictionary<string, VariantShares> variants = new Dictionary<string, VariantShares>(StringComparer.OrdinalIgnoreCase);

        internal AiVariantPolicy(bool enabled, bool reportMissingGoods, bool customLordsFollowParent)
        {
            Enabled = enabled;
            ReportMissingGoods = reportMissingGoods;
            CustomLordsFollowParent = customLordsFollowParent;
        }

        /// <summary>Master switch (`[AI] Enabled`). False installs no hook and edits nothing.</summary>
        internal bool Enabled { get; }
        /// <summary>
        /// When a variant purchase fails only for a good the carrier does not need (sword, leather),
        /// hand that refusal (reason 2 + good id) back to the AI so its own `buy_weapons` loop orders
        /// the good; the AI keeps the native unit on its next pass. False = retry with native costs
        /// at once (the AI never loses a recruit to the mod).
        /// </summary>
        internal bool ReportMissingGoods { get; }
        /// <summary>SK_X1..SK_X8 custom lords use their `extendedLordParent` lord's share.</summary>
        internal bool CustomLordsFollowParent { get; }

        internal IEnumerable<string> VariantKeys => variants.Keys;

        /// <summary>Registers (or replaces) one variant's shares. Problems are reported, never thrown.</summary>
        internal void SetVariant(string variantKey, string sharesText, double defaultShare, int maxAlive,
            Func<string, bool> isLordName, ICollection<string> problems)
        {
            if (string.IsNullOrEmpty(variantKey)) throw new ArgumentNullException(nameof(variantKey));
            var shares = new VariantShares();
            shares.Default = ClampShare(defaultShare, variantKey + " default share", problems);
            shares.MaxAlive = maxAlive < 0 ? 0 : maxAlive;
            if (maxAlive < 0) problems?.Add(variantKey + " MaxAlive " + maxAlive + " is negative; using 0 (no cap).");
            foreach (KeyValuePair<string, double> pair in ParseShares(sharesText, isLordName, problems))
                shares.ByLord[pair.Key] = pair.Value;
            variants[variantKey] = shares;
        }

        internal bool HasVariant(string variantKey) => variantKey != null && variants.ContainsKey(variantKey);

        /// <summary>The configured share for this lord, or the variant's default. 0 when unknown.</summary>
        internal double ShareFor(string variantKey, string lordName)
        {
            if (variantKey == null || !variants.TryGetValue(variantKey, out VariantShares shares)) return 0;
            if (lordName != null && shares.ByLord.TryGetValue(lordName, out double share)) return share;
            return shares.Default;
        }

        /// <summary>True when any lord (or the default) would ever convert this variant.</summary>
        internal bool HasAnyShare(string variantKey)
        {
            if (variantKey == null || !variants.TryGetValue(variantKey, out VariantShares shares)) return false;
            if (shares.Default > Epsilon) return true;
            foreach (double share in shares.ByLord.Values) if (share > Epsilon) return true;
            return false;
        }

        internal int MaxAliveFor(string variantKey) =>
            variantKey != null && variants.TryGetValue(variantKey, out VariantShares shares) ? shares.MaxAlive : 0;

        /// <summary>
        /// Whether the purchase at this cycle position (the count of this player's earlier decided
        /// carrier purchases for this variant) becomes the variant.
        /// </summary>
        internal bool WantsVariant(string variantKey, string lordName, long position)
        {
            if (position < 0) throw new ArgumentOutOfRangeException(nameof(position));
            if (variantKey == null || !variants.TryGetValue(variantKey, out VariantShares shares)) return false;
            double share = ShareFor(variantKey, lordName);
            if (share <= Epsilon) return false;
            if (!shares.Cycles.TryGetValue(share, out bool[] cycle))
            {
                cycle = CycleFor(share);
                shares.Cycles[share] = cycle;
            }
            return cycle[(int)(position % cycle.Length)];
        }

        /// <summary>The exact repeating decision cycle for a share (same generator as the pennant split).</summary>
        internal static bool[] CycleFor(double share)
        {
            double clamped = double.IsNaN(share) ? 0 : Math.Min(1, Math.Max(0, share));
            return HobilarAppearancePolicy.BuildPennantCycle(clamped, out _);
        }

        internal static string CycleText(bool[] cycle)
        {
            var text = new StringBuilder(cycle.Length);
            foreach (bool convert in cycle) text.Append(convert ? 'V' : '-');
            return text.ToString();
        }

        internal string Describe()
        {
            var text = new StringBuilder(Enabled ? "enabled" : "disabled");
            text.Append("; reportMissingGoods=").Append(ReportMissingGoods ? "true" : "false");
            text.Append("; customLordsFollowParent=").Append(CustomLordsFollowParent ? "true" : "false");
            foreach (KeyValuePair<string, VariantShares> variant in variants)
            {
                text.Append("; ").Append(variant.Key).Append(": default=")
                    .Append(variant.Value.Default.ToString("0.###", CultureInfo.InvariantCulture));
                foreach (KeyValuePair<string, double> lord in variant.Value.ByLord)
                    text.Append(' ').Append(lord.Key).Append('=')
                        .Append(lord.Value.ToString("0.###", CultureInfo.InvariantCulture))
                        .Append('(').Append(CycleText(CycleFor(lord.Value))).Append(')');
                text.Append(" maxAlive=").Append(variant.Value.MaxAlive == 0 ? "none" : variant.Value.MaxAlive.ToString(CultureInfo.InvariantCulture));
            }
            return text.ToString();
        }

        /// <summary>
        /// Parses `SK_WOLF=0.5, SK_RICHARD=1/3; SK_RAT=25%`. Separators: comma, semicolon, newline.
        /// Unknown lords, bad numbers and duplicates are reported and skipped; values clamp to 0..1.
        /// </summary>
        internal static Dictionary<string, double> ParseShares(string text, Func<string, bool> isLordName, ICollection<string> problems)
        {
            var result = new Dictionary<string, double>(StringComparer.OrdinalIgnoreCase);
            foreach (string rawEntry in SplitEntries(text))
            {
                string entry = rawEntry.Trim();
                if (entry.Length == 0) continue;
                int equals = entry.IndexOf('=');
                if (equals <= 0 || equals == entry.Length - 1)
                {
                    problems?.Add("share entry '" + entry + "' is not LORD=share; skipped.");
                    continue;
                }
                string lord = entry.Substring(0, equals).Trim().ToUpperInvariant();
                if (!IsUsableLordName(lord, isLordName))
                {
                    problems?.Add("share entry '" + entry + "': '" + lord + "' is not a vanilla AI lord name (SK_...); skipped.");
                    continue;
                }
                if (!TryParseShare(entry.Substring(equals + 1), out double share))
                {
                    problems?.Add("share entry '" + entry + "': share must be a number 0..1, a fraction like 1/3 or a percentage like 25%; skipped.");
                    continue;
                }
                share = ClampShare(share, lord, problems);
                if (result.ContainsKey(lord)) problems?.Add("share entry '" + entry + "' repeats " + lord + "; the later value wins.");
                result[lord] = share;
            }
            return result;
        }

        /// <summary>
        /// Parses `SK_BULLSEYE.defensive_troops2=22; SK_BULLSEYE.blacksmiths_make=22`. Field names
        /// are `InternalAIC` field names (the caller validates them). Bad entries are reported and skipped.
        /// </summary>
        internal static List<AiRosterEdit> ParseRosterEdits(string text, Func<string, bool> isLordName,
            Func<string, bool> isFieldName, ICollection<string> problems)
        {
            var edits = new List<AiRosterEdit>();
            var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            foreach (string rawEntry in SplitEntries(text))
            {
                string entry = rawEntry.Trim();
                if (entry.Length == 0) continue;
                int equals = entry.IndexOf('=');
                int dot = entry.IndexOf('.');
                if (dot <= 0 || equals <= dot + 1 || equals == entry.Length - 1)
                {
                    problems?.Add("roster edit '" + entry + "' is not LORD.field=value; skipped.");
                    continue;
                }
                string lord = entry.Substring(0, dot).Trim().ToUpperInvariant();
                string field = entry.Substring(dot + 1, equals - dot - 1).Trim();
                string valueText = entry.Substring(equals + 1).Trim();
                if (!IsUsableLordName(lord, isLordName))
                {
                    problems?.Add("roster edit '" + entry + "': '" + lord + "' is not a vanilla AI lord name (SK_...); skipped.");
                    continue;
                }
                if (field.Length == 0 || isFieldName == null || !isFieldName(field))
                {
                    problems?.Add("roster edit '" + entry + "': '" + field + "' is not an InternalAIC field name; skipped.");
                    continue;
                }
                if (!int.TryParse(valueText, NumberStyles.Integer, CultureInfo.InvariantCulture, out int value))
                {
                    problems?.Add("roster edit '" + entry + "': value must be an integer (raw eChimps/eGoods id); skipped.");
                    continue;
                }
                string key = lord + "." + field;
                if (!seen.Add(key))
                {
                    problems?.Add("roster edit '" + entry + "' repeats " + key + "; skipped.");
                    continue;
                }
                edits.Add(new AiRosterEdit { Lord = lord, Field = field, Value = value });
            }
            return edits;
        }

        /// <summary>Vanilla lords only: SK_NULL, the SK_X custom slots and SK_TEMP carry no policy of their own.</summary>
        internal static bool IsUsableLordName(string lord, Func<string, bool> isLordName)
        {
            if (string.IsNullOrEmpty(lord) || !lord.StartsWith("SK_", StringComparison.Ordinal)) return false;
            if (lord == "SK_NULL" || lord == "SK_TEMP" || lord.StartsWith("SK_X", StringComparison.Ordinal)) return false;
            return isLordName != null && isLordName(lord);
        }

        internal static bool TryParseShare(string text, out double share)
        {
            share = 0;
            string value = (text ?? "").Trim();
            if (value.Length == 0) return false;
            bool percent = value.EndsWith("%", StringComparison.Ordinal);
            if (percent) value = value.Substring(0, value.Length - 1).Trim();
            int slash = value.IndexOf('/');
            if (slash > 0)
            {
                if (!double.TryParse(value.Substring(0, slash).Trim(), NumberStyles.Float, CultureInfo.InvariantCulture, out double numerator) ||
                    !double.TryParse(value.Substring(slash + 1).Trim(), NumberStyles.Float, CultureInfo.InvariantCulture, out double denominator) ||
                    denominator <= 0 || double.IsNaN(numerator) || double.IsInfinity(numerator)) return false;
                share = numerator / denominator;
            }
            else if (!double.TryParse(value, NumberStyles.Float, CultureInfo.InvariantCulture, out share) ||
                double.IsNaN(share) || double.IsInfinity(share)) return false;
            if (percent) share /= 100;
            return true;
        }

        private static double ClampShare(double share, string what, ICollection<string> problems)
        {
            if (double.IsNaN(share) || double.IsInfinity(share)) { problems?.Add(what + ": share is not a number; using 0."); return 0; }
            if (share < 0) { problems?.Add(what + ": share " + share.ToString(CultureInfo.InvariantCulture) + " is below 0; using 0."); return 0; }
            if (share > 1) { problems?.Add(what + ": share " + share.ToString(CultureInfo.InvariantCulture) + " is above 1; using 1."); return 1; }
            return share;
        }

        private static IEnumerable<string> SplitEntries(string text) =>
            (text ?? "").Split(new[] { ',', ';', '\n', '\r' }, StringSplitOptions.RemoveEmptyEntries);
    }
}
