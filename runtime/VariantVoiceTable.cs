using System;
using System.Collections.Generic;
using System.IO;
using System.Text.RegularExpressions;

namespace RangerPrototype
{
    /// <summary>
    /// UNIT-05d / UNIT-05q. What one mod unit sounds like, as data: which carrier speech files it
    /// replaces, which donor bank replaces them, and how a carrier event maps onto a donor event.
    /// Pure logic with no Unity or SE types, so the offline tests compile it unchanged.
    ///
    /// This is the per-variant voice registry the unit framework asks for (UNIT_FRAMEWORK.md,
    /// "Hire voice line" / "voice pack" rows): the speech hooks in <see cref="RangerAudioRuntime"/>
    /// read a definition instead of naming the Ranger, so the Hobilar is a registration.
    /// </summary>
    public sealed class VariantVoiceDefinition
    {
        /// <summary>Stable variant key, the same as <see cref="UnitVariant.Key"/>.</summary>
        public string VariantKey { get; set; }
        /// <summary>Short lower-case name used in log reasons, e.g. "ranger", "hobilar".</summary>
        public string Label { get; set; }
        /// <summary>Capitalised name used in log sentences, e.g. "Ranger".</summary>
        public string DisplayName { get; set; }
        /// <summary>Lower-case carrier name used in diagnostic counters, e.g. "archer", "knight".</summary>
        public string CarrierLabel { get; set; }
        /// <summary>Native DE speech file prefix of the carrier, e.g. "Arch_", "Knight_".</summary>
        public string CarrierPrefix { get; set; }
        /// <summary>Donor clip prefix inside the pack, e.g. "Ranger_", "Cavalry_".</summary>
        public string DonorPrefix { get; set; }
        /// <summary>Private queue marker handed to native speech in place of a filename.</summary>
        public string SpeechMarker { get; set; }
        /// <summary>Private path prefix handed to MyAudioManager.LoadClip for a packed clip.</summary>
        public string PackPathPrefix { get; set; }
        /// <summary>Plugin sub-folder holding the pack, e.g. "RangerAudio".</summary>
        public string AudioFolder { get; set; }
        /// <summary>Container file name, e.g. "RangerVoices.dat".</summary>
        public string PackFile { get; set; }
        /// <summary>The number of clips the pack must hold.</summary>
        public int ExpectedClips { get; set; }
        /// <summary>Describes the donor set in the count-mismatch error.</summary>
        public string ExpectedDescription { get; set; }
        /// <summary>Loose-WAV fallback (Ranger only: keeps an older install audible).</summary>
        public bool AllowLooseFallback { get; set; }
        /// <summary>Carrier event key -> donor event key. Keys are upper-case event names.</summary>
        public IReadOnlyDictionary<string, string> EventMap { get; set; }
        /// <summary>True: a carrier event missing from <see cref="EventMap"/> maps to itself.</summary>
        public bool IdentityForUnmapped { get; set; }
        /// <summary>The hire line, a pack clip name.</summary>
        public string RecruitClip { get; set; }
        /// <summary>Log marker for the hire line, e.g. "RANGER_HIRE_VOICE".</summary>
        public string RecruitLogTag { get; set; }

        public Regex ClipName => new Regex("^" + Regex.Escape(DonorPrefix) + "[A-Za-z_]+[0-9]*\\.wav$", RegexOptions.IgnoreCase);

        /// <summary>"Knight_s3.wav" with prefix "Knight_" -> "S"; null when the prefix differs.</summary>
        public static string EventKey(string name, string prefix)
        {
            if (string.IsNullOrEmpty(name)) return null;
            string basename = Path.GetFileNameWithoutExtension(name.Replace('\\', '/'));
            if (!basename.StartsWith(prefix, StringComparison.OrdinalIgnoreCase)) return null;
            return Regex.Replace(basename.Substring(prefix.Length), "[0-9]+$", "").ToUpperInvariant();
        }

        /// <summary>The donor event that answers a native carrier speech file, or null.</summary>
        public string DonorEventFor(string carrierFilename)
        {
            string key = EventKey(carrierFilename, CarrierPrefix);
            if (key == null) return null;
            if (EventMap != null && EventMap.TryGetValue(key, out string mapped)) return mapped;
            return IdentityForUnmapped ? key : null;
        }
    }

    public static class VariantVoiceTable
    {
        public const string RangerKey = "shc2:ranger";
        public const string HobilarKey = "sh2:hobilar";

        /// <summary>
        /// The Ranger, exactly as before UNIT-05d. SC2 Ranger has no ATKH recording (DE's ranged
        /// attack-here acknowledgement); its real generic attack response answers instead. Every
        /// other Archer event maps to the Ranger event of the same name.
        /// </summary>
        public static VariantVoiceDefinition Ranger(string recruitClip) => new VariantVoiceDefinition
        {
            VariantKey = RangerKey, Label = "ranger", DisplayName = "Ranger", CarrierLabel = "archer",
            CarrierPrefix = "Arch_", DonorPrefix = "Ranger_", SpeechMarker = "ranger:",
            PackPathPrefix = "rangerpack://", AudioFolder = "RangerAudio", PackFile = "RangerVoices.dat",
            ExpectedClips = 65, ExpectedDescription = "the 65 original SC2 English Ranger clips",
            AllowLooseFallback = true,
            EventMap = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase) { ["ATKH"] = "ATKM" },
            IdentityForUnmapped = true,
            RecruitClip = recruitClip, RecruitLogTag = "RANGER_HIRE_VOICE",
        };

        /// <summary>
        /// UNIT-05d. DE Knight speech event -> Stronghold 2 light-cavalry event. A closed table:
        /// DE's CrusaderDE.dll names exactly six Knight families (knight_s1-6, m1-5, atks1-4,
        /// atkw1-4, disband1, moat1-3; the installed Troops folder lacks the atks files), and each
        /// has a same-meaning FXT_CAVALRY row in SH2's fx/sh2_speech.csv (lines 458-480).
        /// A Knight event not listed here keeps the native Knight line.
        ///
        /// | DE Knight | SH2 event                    | SH2 clips      |
        /// |-----------|------------------------------|----------------|
        /// | S         | FXT_CAVALRY_SELECT           | Cavalry_S1-10  |
        /// | M         | FXT_CAVALRY_MOVE             | Cavalry_M1-10  |
        /// | ATKS      | FXT_CAVALRY_ATTACK_STRONGER  | Cavalry_ATKS1-4|
        /// | ATKW      | FXT_CAVALRY_ATTACK_WEAKER    | Cavalry_ATKW1-4|
        /// | DISBAND   | FXT_CAVALRY_DISBAND          | Cavalry_Disband1 |
        /// | MOAT      | FXT_CAVALRY_DIG_MOAT         | Cavalry_Moat1-3|
        ///
        /// The other 17 SH2 events (charge, formations, stances, battle cry, ...) are packed but
        /// have no DE Knight trigger.
        /// </summary>
        public static readonly IReadOnlyDictionary<string, string> HobilarKnightEvents =
            new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
            {
                ["S"] = "S", ["M"] = "M", ["ATKS"] = "ATKS", ["ATKW"] = "ATKW",
                ["DISBAND"] = "DISBAND", ["MOAT"] = "MOAT",
            };

        /// <summary>SH2 event name behind each donor key, for logs and docs.</summary>
        public static readonly IReadOnlyDictionary<string, string> HobilarSh2EventNames =
            new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
            {
                ["S"] = "FXT_CAVALRY_SELECT", ["M"] = "FXT_CAVALRY_MOVE",
                ["ATKS"] = "FXT_CAVALRY_ATTACK_STRONGER", ["ATKW"] = "FXT_CAVALRY_ATTACK_WEAKER",
                ["DISBAND"] = "FXT_CAVALRY_DISBAND", ["MOAT"] = "FXT_CAVALRY_DIG_MOAT",
            };

        /// <summary>
        /// UNIT-05q default hire line. SH2 ships no subtitle or transcript for its speech (only
        /// fx/sh2_speech.csv, which names files, and i18n/en-us.xml, which has no speech text), and
        /// no clip may be auditioned here, so the pick is by event: SH2 has no recruit event, and
        /// FXT_CAVALRY_SELECT is the unit's "ready for orders" acknowledgement. Swap it with the
        /// config key [Hobilar] RecruitVoiceClip, any of the 52 Cavalry_*.wav names.
        /// </summary>
        public const string HobilarDefaultRecruitClip = "Cavalry_S1.wav";

        public static VariantVoiceDefinition Hobilar(string recruitClip) => new VariantVoiceDefinition
        {
            VariantKey = HobilarKey, Label = "hobilar", DisplayName = "Hobilar", CarrierLabel = "knight",
            CarrierPrefix = "Knight_", DonorPrefix = "Cavalry_", SpeechMarker = "hobilar:",
            PackPathPrefix = "hobilarpack://", AudioFolder = "HobilarAudio", PackFile = "HobilarVoices.dat",
            ExpectedClips = 52, ExpectedDescription = "the 52 Stronghold 2 light-cavalry clips",
            AllowLooseFallback = false,
            EventMap = HobilarKnightEvents, IdentityForUnmapped = false,
            RecruitClip = string.IsNullOrWhiteSpace(recruitClip) ? HobilarDefaultRecruitClip : recruitClip.Trim(),
            RecruitLogTag = "HOBILAR_HIRE_VOICE",
        };
    }
}
