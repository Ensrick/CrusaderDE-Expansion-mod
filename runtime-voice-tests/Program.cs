using System;
using System.IO;
using System.Linq;
using System.Text.Json;
using RangerPrototype;

// UNIT-05d / UNIT-05q offline checks. Optional arg: path to output/hobilar-audio/manifest.json
// (local, ignored) to check the table against the SH2 clips actually decoded.
var ranger = VariantVoiceTable.Ranger("Ranger_S6.wav");
Check(ranger.DonorEventFor("arch_s1.wav") == "S" && ranger.DonorEventFor("Arch_m3.wav") == "M", "Ranger identity events unchanged");
Check(ranger.DonorEventFor("arch_atkh1.wav") == "ATKM", "Ranger ATKH -> ATKM alias unchanged");
Check(ranger.DonorEventFor("arch_light_pitch1.wav") == "LIGHT_PITCH", "Ranger unmapped Archer events map to themselves");
Check(ranger.DonorEventFor("knight_s1.wav") == null, "Ranger never answers Knight speech");
Check(ranger.ClipName.IsMatch("Ranger_S6.wav") && !ranger.ClipName.IsMatch("Cavalry_S1.wav"), "Ranger clip-name filter");

var hobilar = VariantVoiceTable.Hobilar(null);
Check(hobilar.RecruitClip == "Cavalry_S5.wav", "Hobilar default recruit clip");
Check(VariantVoiceTable.Hobilar("  Cavalry_Guard.wav ").RecruitClip == "Cavalry_Guard.wav", "Hobilar recruit clip is configurable");
string[] knightFiles = { "knight_s1", "knight_s6", "knight_m1", "knight_m5", "knight_atks1", "knight_atks4",
    "knight_atkw1", "knight_atkw4", "knight_disband1", "knight_moat1", "knight_moat3" };
string[] expected = { "S", "S", "M", "M", "ATKS", "ATKS", "ATKW", "ATKW", "DISBAND", "MOAT", "MOAT" };
for (int i = 0; i < knightFiles.Length; i++)
    Check(hobilar.DonorEventFor(knightFiles[i] + ".wav") == expected[i], "Hobilar maps " + knightFiles[i]);
Check(hobilar.DonorEventFor("knight_charge1.wav") == null, "Hobilar table is closed: unknown Knight events keep the native line");
Check(hobilar.DonorEventFor("arch_s1.wav") == null, "Hobilar never answers Archer speech");
Check(hobilar.SpeechMarker != ranger.SpeechMarker && hobilar.PackPathPrefix != ranger.PackPathPrefix
    && !hobilar.PackPathPrefix.StartsWith(ranger.PackPathPrefix) && !ranger.PackPathPrefix.StartsWith(hobilar.PackPathPrefix)
    && !hobilar.SpeechMarker.StartsWith(ranger.SpeechMarker) && !ranger.SpeechMarker.StartsWith(hobilar.SpeechMarker),
    "Ranger and Hobilar markers cannot shadow each other");
Check(VariantVoiceDefinition.EventKey("Cavalry_battle_cry4.wav", "Cavalry_") == "BATTLE_CRY", "donor event key strips the variant number");
Check(VariantVoiceTable.HobilarKnightEvents.Count == 6 && VariantVoiceTable.HobilarSh2EventNames.Count == 6, "six DE Knight families");
Console.WriteLine("PASS: voice table (Ranger unchanged, Hobilar Knight->SH2 cavalry closed map).");

if (args.Length > 0)
{
    using var doc = JsonDocument.Parse(File.ReadAllText(args[0]));
    var samples = doc.RootElement.GetProperty("samples").EnumerateArray()
        .Select(s => (file: s.GetProperty("file").GetString(), ev: s.GetProperty("event").GetString())).ToArray();
    Check(samples.Length == hobilar.ExpectedClips, "manifest holds 52 clips");
    Check(samples.All(s => hobilar.ClipName.IsMatch(s.file)), "every SH2 clip passes the runtime name filter");
    Check(samples.Any(s => s.file == hobilar.RecruitClip), "default recruit clip is in the bank");
    foreach (var pair in VariantVoiceTable.HobilarKnightEvents)
    {
        string sh2 = VariantVoiceTable.HobilarSh2EventNames[pair.Value];
        var byKey = samples.Where(s => VariantVoiceDefinition.EventKey(s.file, hobilar.DonorPrefix) == pair.Value).ToArray();
        Check(byKey.Length > 0 && byKey.All(s => s.ev == sh2), $"{pair.Key} -> {pair.Value} is exactly {sh2} ({byKey.Length} clips)");
        Console.WriteLine($"  Knight {pair.Key,-8} -> {sh2,-28} {byKey.Length} clips");
    }
    Console.WriteLine("PASS: table matches the decoded SH2 manifest.");
}

static void Check(bool condition, string name)
{
    if (!condition) throw new Exception("FAIL: " + name);
}
