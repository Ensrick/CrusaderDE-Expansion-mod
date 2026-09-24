using System;
using System.Collections.Generic;
using System.Reflection;
using BepInEx.Configuration;
using BepInEx.Logging;
using SHCDESE.Interop;

namespace RangerPrototype
{
    /// <summary>
    /// `[AI]` section of BepInEx/config/RangerPrototype.cfg (AI-06/AI-08/AI-09). Everything here is
    /// OFF by default: `Enabled = false` installs no hook and edits no AIC. Read once at startup.
    /// Lord names are the game's `AILords` enum names (SK_WOLF, SK_RICHARD, ...); the SK_X custom
    /// slots, SK_NULL and SK_TEMP are never accepted as policy keys.
    /// </summary>
    internal static class AiVariantConfig
    {
        internal const string Section = "AI";

        /// <summary>Vanilla lord names accepted in shares and roster edits, from the game's enum.</summary>
        internal static readonly string[] LordNames = BuildLordNames();

        internal static bool IsLordName(string name) => Array.IndexOf(LordNames, name) >= 0;

        /// <summary>An `InternalAIC` Int32 field name, exactly as SE declares it (case-sensitive).</summary>
        internal static bool IsAicFieldName(string name)
        {
            if (string.IsNullOrEmpty(name)) return false;
            FieldInfo field = typeof(InternalAIC).GetField(name, BindingFlags.Public | BindingFlags.Instance);
            return field != null && field.FieldType == typeof(int);
        }

        internal static AiVariantPolicy Bind(ConfigFile config, ManualLogSource log, out List<AiRosterEdit> rosterEdits)
        {
            string lords = string.Join(", ", LordNames);
            bool enabled = config.Bind(Section, "Enabled", false,
                "AI-06/AI-09 master switch (AI_LORDS.md design A). true = an AI lord's own recruiter purchases can become " +
                "Rangers (from Archers) and Hobilars (from Knights) per the shares below, paid at the variant's real price " +
                "(Ranger: its gold + bow + sword; Hobilar: its gold + spear + leather armour, no horse). If the lord cannot " +
                "pay the variant price it keeps the native unit. The AI then places, patrols, raids and sieges with them " +
                "natively. false = nothing is hooked and no AIC is edited. Singleplayer only. Read at startup.").Value;
            string rangerShares = config.Bind(Section, "RangerShares", "",
                "Per-lord share (0..1) of that AI lord's Archer purchases that become Rangers, e.g. " +
                "SK_WOLF=0.5, SK_RICHARD=1/3, SK_RAT=25%. Not random: each player walks the smallest exact repeating " +
                "cycle for its share (0.5 = convert, keep, convert, keep ...). Lords not listed use DefaultRangerShare. " +
                "Names: " + lords + ".").Value;
            double defaultRangerShare = config.Bind(Section, "DefaultRangerShare", 0.0,
                "Ranger share for every AI lord not listed in RangerShares (0..1). 0 = only listed lords convert.").Value;
            int rangerMaxAlive = config.Bind(Section, "RangerMaxAlive", 0,
                "0 = no cap. Otherwise an AI player keeps at most this many living Rangers; further Archer purchases " +
                "stay Archers until one dies.").Value;
            string hobilarShares = config.Bind(Section, "HobilarShares", "",
                "Per-lord share (0..1) of that AI lord's Knight purchases that become Hobilars, same syntax as " +
                "RangerShares. Only lords whose AIC fields Knights ever buy them (vanilla: Frederick and Marshal raids, " +
                "Marshal bodyguard; see AI_LORDS.md section 2). Needs the Hobilar atlas installed.").Value;
            double defaultHobilarShare = config.Bind(Section, "DefaultHobilarShare", 0.0,
                "Hobilar share for every AI lord not listed in HobilarShares (0..1).").Value;
            int hobilarMaxAlive = config.Bind(Section, "HobilarMaxAlive", 0,
                "0 = no cap. Otherwise an AI player keeps at most this many living Hobilars.").Value;
            bool reportMissingGoods = config.Bind(Section, "ReportMissingGoods", false,
                "When a variant purchase fails only for a good the native unit does not need (Ranger: swords; Hobilar: " +
                "spears or leather armour), hand that refusal (native reason 2 + good id) back to the AI so its own " +
                "buy_weapons market loop orders the good (that batch's recruit is skipped; the next purchase is native). " +
                "false = retry at once at the native price, so the AI never loses a recruit to the mod but also never " +
                "learns it lacks swords/leather.").Value;
            bool customLordsFollowParent = config.Bind(Section, "CustomLordsFollowParent", true,
                "Custom lords (SK_X1..SK_X8 slots from .lordjson) use the share of their base personality " +
                "(the AIC record's extendedLordParent). false = custom lords never convert.").Value;
            string rosterEditsText = config.Bind(Section, "RosterEdits", "",
                "AI-08. Optional per-lord AIC edits, applied at every map start while Enabled = true and restored at game " +
                "exit: SK_LORD.field=value entries separated by ; (fields are InternalAIC names, AI_LORDS.md section 2; " +
                "values are raw ids: Archer 22, Crossbowman 23, Knight 28, bows 17, swords 22, -999 = alternate). " +
                "Bullseye has no Archer in any roster, so he can never field a Ranger without this; example that gives him " +
                "an Archer defender slot and alternating swords/bows: " +
                "SK_BULLSEYE.defensive_troops2=22;SK_BULLSEYE.blacksmiths_make=-999;SK_BULLSEYE.fletchers_make=-999").Value;

            var problems = new List<string>();
            var policy = new AiVariantPolicy(enabled, reportMissingGoods, customLordsFollowParent);
            policy.SetVariant(VariantIdentities.RangerKey, rangerShares, defaultRangerShare, rangerMaxAlive, IsLordName, problems);
            policy.SetVariant(VariantIdentities.HobilarKey, hobilarShares, defaultHobilarShare, hobilarMaxAlive, IsLordName, problems);
            rosterEdits = AiVariantPolicy.ParseRosterEdits(rosterEditsText, IsLordName, IsAicFieldName, problems);
            foreach (string problem in problems) log.LogWarning("[AI] " + problem);
            log.LogInfo("AI_VARIANTS policy: " + policy.Describe() + "; rosterEdits=" + rosterEdits.Count + ".");
            return policy;
        }

        private static string[] BuildLordNames()
        {
            var names = new List<string>();
            foreach (string name in Enum.GetNames(typeof(global::Enums.AILords)))
                if (AiVariantPolicy.IsUsableLordName(name, _ => true)) names.Add(name);
            return names.ToArray();
        }
    }
}
