using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using RangerPrototype;

const int Magic = 0x524E4752;
var source = new VariantIdentities();
source.AddUnit(700);
source.AddUnit(100);
source.AddBuilding(100);
source.AddUnit(700, 100);
source.AddUnit(900, VariantIdentities.HobilarKey, 300);
var saved = source.Save();
Check(BitConverter.ToInt32(saved, 4) == 6, "identity save format is v6");

var loaded = new VariantIdentities();
loaded.Load(saved);
Check(loaded.IsUnit(700) && loaded.IsUnit(100) && loaded.IsBuilding(100), "Ranger call sites survive v3 round trip");
Check(loaded.GetVariantKey(700) == VariantIdentities.RangerKey, "Ranger key persists");
Check(loaded.IsUnit(900, VariantIdentities.HobilarKey) && loaded.GetVariantKey(900) == VariantIdentities.HobilarKey,
    "typed Hobilar key persists");
Check(!loaded.IsUnit(900) && !loaded.IsUnit(900, VariantIdentities.RangerKey),
    "existing Ranger query never identifies Hobilar as Ranger");
Check(!loaded.IsUnit(701) && !loaded.IsBuilding(700), "global ID and entity-kind isolation");
Check(loaded.GetOrigin(700) == 100 && loaded.GetOrigin(100) == 0 && loaded.GetOrigin(900) == 300,
    "optional origin round trip for both variants");

var alternate = new VariantIdentities();
alternate.AddUnit(900, VariantIdentities.HobilarKey, 300);
alternate.AddBuilding(100);
alternate.AddUnit(100);
alternate.AddUnit(700, 100);
Check(saved.SequenceEqual(alternate.Save()), "deterministic sorted v5 save");
alternate.AddUnit(900, VariantIdentities.HobilarKey);
Check(alternate.GetOrigin(900) == 300, "origin-less observation preserves origin");
Expect<InvalidOperationException>(() => alternate.AddUnit(900), "conflicting Ranger tag refused");
Check(alternate.IsUnit(900, VariantIdentities.HobilarKey), "conflicting tag leaves typed identity intact");
Expect<ArgumentException>(() => alternate.AddUnit(901, "SH2:Hobilar"), "invalid variant key refused");

// Fixed v1 payload: units 100/700, building 100; no origin section.
var legacyV1 = new byte[] { 0x52, 0x47, 0x4e, 0x52, 1,0,0,0, 2,0,0,0, 100,0,0,0, 0xbc,2,0,0, 1,0,0,0, 100,0,0,0 };
var migratedV1 = new VariantIdentities();
migratedV1.Load(legacyV1);
Check(migratedV1.IsUnit(700) && migratedV1.GetVariantKey(700) == VariantIdentities.RangerKey &&
    migratedV1.IsBuilding(100) && migratedV1.GetOrigin(700) == 0, "v1 identities migrate to Ranger");

var legacyV2 = Raw(writer =>
{
    writer.Write(Magic); writer.Write(2);
    writer.Write(2); writer.Write(100); writer.Write(700);
    writer.Write(1); writer.Write(100);
    writer.Write(1); writer.Write(700); writer.Write(100);
});
var migratedV2 = new VariantIdentities();
migratedV2.Load(legacyV2);
Check(migratedV2.IsUnit(700) && migratedV2.GetVariantKey(700) == VariantIdentities.RangerKey &&
    migratedV2.GetOrigin(700) == 100, "v2 identity and origin migrate to Ranger");
Check(migratedV2.Save().SequenceEqual(Raw(writer =>
{
    writer.Write(Magic); writer.Write(6);
    writer.Write(2);
    WriteUnit4(writer, 100, VariantIdentities.RangerKey, 0, 0xFF);
    WriteUnit4(writer, 700, VariantIdentities.RangerKey, 100, 0xFF);
    writer.Write(1); writer.Write(100);
    writer.Write(0);
})), "migrated v2 data saves deterministically as v6 with no appearance or counters");

byte[] duplicateV3 = V3(writer =>
{
    writer.Write(2);
    WriteUnit(writer, 900, VariantIdentities.HobilarKey, 300);
    WriteUnit(writer, 900, VariantIdentities.RangerKey, 0);
    writer.Write(0);
});
byte[] duplicateBuilding = V3(writer =>
{
    writer.Write(0);
    writer.Write(2); writer.Write(100); writer.Write(100);
});
byte[] negativeOrigin = V3(writer =>
{
    writer.Write(1); WriteUnit(writer, 900, VariantIdentities.HobilarKey, -1);
    writer.Write(0);
});
byte[] overlongKey = V3(writer =>
{
    writer.Write(1); writer.Write(900); writer.Write(129);
});
byte[] invalidUtf8 = V3(writer =>
{
    writer.Write(1); writer.Write(900); writer.Write(1); writer.Write((byte)0xff); writer.Write(0);
    writer.Write(0);
});
byte[] invalidKey = V3(writer =>
{
    writer.Write(1); WriteUnit(writer, 900, "SH2:Hobilar", 0);
    writer.Write(0);
});
byte[] duplicateLegacyOrigin = Raw(writer =>
{
    writer.Write(Magic); writer.Write(2);
    writer.Write(2); writer.Write(700); writer.Write(701);
    writer.Write(0);
    writer.Write(2); writer.Write(700); writer.Write(100); writer.Write(700); writer.Write(101);
});
byte[] duplicateLegacyUnit = Raw(writer =>
{
    writer.Write(Magic); writer.Write(1);
    writer.Write(2); writer.Write(700); writer.Write(700);
    writer.Write(0);
});
byte[] zeroV3Unit = V3(writer =>
{
    writer.Write(1); WriteUnit(writer, 0, VariantIdentities.HobilarKey, 0);
    writer.Write(0);
});
byte[] unsupportedVersion = Raw(writer =>
{
    writer.Write(Magic); writer.Write(7);
});
byte[] appearanceOutOfRange = V4(writer =>
{
    writer.Write(1); WriteUnit4(writer, 900, VariantIdentities.HobilarKey, 0, 8);
    writer.Write(0);
});
byte[] rangerWithAppearance = V4(writer =>
{
    writer.Write(1); WriteUnit4(writer, 700, VariantIdentities.RangerKey, 0, 3);
    writer.Write(0);
});

foreach (byte[] bad in new[]
{
    saved.Take(10).ToArray(), saved.Take(saved.Length - 1).ToArray(),
    saved.Concat(new byte[] { 1 }).ToArray(), new byte[16],
    duplicateV3, duplicateBuilding, negativeOrigin, overlongKey, invalidUtf8, invalidKey,
    duplicateLegacyOrigin, duplicateLegacyUnit, zeroV3Unit, unsupportedVersion,
    appearanceOutOfRange, rangerWithAppearance,
})
{
    Expect<InvalidDataException>(() => loaded.Load(bad), "malformed or duplicate save rejected");
    Check(loaded.IsUnit(900, VariantIdentities.HobilarKey) && loaded.GetOrigin(900) == 300 && loaded.IsUnit(700),
        "failed load leaves existing identities intact");
}

loaded.RemoveUnit(900);
Check(loaded.GetVariantKey(900) == null && loaded.GetOrigin(900) == 0 && loaded.IsBuilding(100),
    "disband removes only the typed unit identity and origin");
loaded.Clear();
Check(loaded.UnitCount == 0 && loaded.BuildingCount == 0 && loaded.GetOrigin(700) == 0,
    "map unload clears all identities");
Console.WriteLine("PASS: v6 typed identities, v1-v5 migration, deterministic saves, malformed input and map unload.");

// UNIT-05m/p: deterministic per-player looks. Pennant cycle 2 in 5; within each group
// (pennant / plain) every 4th Hobilar gets the next of grey, white, black; the rest are brown.
var greyWhiteBlack = new[] { HobilarCoat.Grey, HobilarCoat.White, HobilarCoat.Black };
var odds = new HobilarAppearancePolicy(0.4, 4, greyWhiteBlack);
Check(odds.PennantExact && odds.PennantCycleLength == 5, "0.4 gives an exact 5-step pennant cycle");
Check(!odds.PennantAt(0) && odds.PennantAt(1) && !odds.PennantAt(2) && odds.PennantAt(3) && !odds.PennantAt(4),
    "pennants spread as none, pennant, none, pennant, none");
List<byte> Sequence(HobilarAppearancePolicy policy, int count)
{
    var state = new HobilarCycleState();
    var looks = new List<byte>();
    for (int i = 0; i < count; i++) looks.Add(policy.Next(ref state));
    return looks;
}
string Short(byte look) => (HobilarAppearance.HasPennant(look) ? "P-" : "-") + HobilarAppearance.CoatNames[(int)HobilarAppearance.Coat(look)];
var first20 = Sequence(odds, 20);
string expected20 = "-brown,P-brown,-brown,P-brown,-brown,-grey,P-brown,-brown,P-grey,-brown," +
                    "-brown,P-brown,-white,P-brown,-brown,-brown,P-brown,-brown,P-white,-black";
Check(string.Join(",", first20.Select(Short)) == expected20, "first 20 hires match the documented table");
var first240 = Sequence(odds, 240);
var pennantLooks = first240.Where(HobilarAppearance.HasPennant).ToList();
var plainLooks = first240.Where(look => !HobilarAppearance.HasPennant(look)).ToList();
Check(pennantLooks.Count == 96 && plainLooks.Count == 144, "exactly 40% pennant over 240 hires");
foreach (var group in new[] { pennantLooks, plainLooks })
{
    for (int i = 0; i < group.Count; i++)
    {
        HobilarCoat coat = HobilarAppearance.Coat(group[i]);
        bool special = (i + 1) % 4 == 0;
        Check(special ? coat == greyWhiteBlack[((i + 1) / 4 - 1) % 3] : coat == HobilarCoat.Brown,
            "every 4th of a group is special in grey, white, black order; the rest brown");
    }
    Check(group.Count(look => HobilarAppearance.Coat(look) != HobilarCoat.Brown) * 4 == group.Count,
        "exactly 1 in 4 of each group is coloured");
    foreach (HobilarCoat coat in greyWhiteBlack)
        Check(group.Count(look => HobilarAppearance.Coat(look) == coat) * 12 == group.Count,
            "each special coat is exactly 1 in 12 of its group");
}
Check(first240.Distinct().Count() == 8, "all eight looks occur");
var allBrown = new HobilarAppearancePolicy(0.4, 0, greyWhiteBlack);
Check(Sequence(allBrown, 50).All(look => HobilarAppearance.Coat(look) == HobilarCoat.Brown), "SpecialCoatEvery 0 keeps all brown");
var everySecond = Sequence(new HobilarAppearancePolicy(0, 2, new[] { HobilarCoat.Black }), 10);
Check(string.Join(",", everySecond.Select(Short)) == "-brown,-black,-brown,-black,-brown,-black,-brown,-black,-brown,-black",
    "configurable interval and order");
Check(HobilarAppearancePolicy.ParseCoatOrder(" Black , grey", out bool orderDefault).SequenceEqual(new[] { HobilarCoat.Black, HobilarCoat.Grey }) &&
    !orderDefault, "coat order parses case-insensitively");
foreach (string badOrder in new[] { "", "grey,,white", "purple", null })
    Check(HobilarAppearancePolicy.ParseCoatOrder(badOrder, out bool fell).SequenceEqual(greyWhiteBlack) && fell,
        "malformed coat order falls back to grey, white, black");
var fromTotal = odds.FromTotal(13);
var walked = new HobilarCycleState();
for (int i = 0; i < 13; i++) odds.Next(ref walked);
Check(fromTotal.Total == walked.Total && fromTotal.Pennant == walked.Pennant && fromTotal.Plain == walked.Plain,
    "a total alone reconstructs both group counters");

var cycled = new VariantIdentities { HobilarAppearanceNext = odds.Next, HobilarStateFromTotal = odds.FromTotal };
cycled.AddUnit(700);
Check(cycled.GetHobilarCounter(1) == 0, "Rangers never advance the Hobilar cycle");
for (int i = 0; i < 9; i++) cycled.AddUnit(900 + i, VariantIdentities.HobilarKey, 300, 1);
cycled.AddUnit(900, VariantIdentities.HobilarKey, 0, 1);
Check(cycled.GetHobilarCounter(1) == 9, "re-tagging an existing Hobilar does not advance the cycle");
for (int i = 0; i < 9; i++)
    Check(cycled.TryGetHobilarAppearance(900 + i, out byte look) && look == first20[i], "player 1's Hobilars follow the table in hire order");
cycled.AddUnit(950, VariantIdentities.HobilarKey, 0, 2);
Check(cycled.TryGetHobilarAppearance(950, out byte otherPlayer) && otherPlayer == first20[0] &&
    cycled.GetHobilarCounter(2) == 1 && cycled.GetHobilarCounter(1) == 9, "each player has independent counters");
Check(!cycled.TryGetHobilarAppearance(700, out _) && !cycled.TryGetHobilarAppearance(999, out _),
    "Ranger and unknown IDs have no Hobilar appearance");
for (int frame = 0; frame < 100; frame++)
    Check(cycled.TryGetHobilarAppearance(908, out byte again) && again == first20[8], "appearance stable across frames");
byte[] v6 = cycled.Save();
Check(BitConverter.ToInt32(v6, 4) == 6, "save format is v6");
var resumed = new VariantIdentities { HobilarAppearanceNext = odds.Next,
    HobilarLegacyAppearance = _ => throw new Exception("stored looks must not use the legacy path") };
resumed.Load(v6);
Check(resumed.Save().SequenceEqual(v6), "v6 save is deterministic");
var counters = resumed.GetHobilarCounters(1);
Check(counters.Total == 9 && counters.Pennant == 4 && counters.Plain == 5, "both group counters persist");
for (int i = 9; i < 20; i++) resumed.AddUnit(1000 + i, VariantIdentities.HobilarKey, 0, 1);
for (int i = 9; i < 20; i++)
    Check(resumed.TryGetHobilarAppearance(1000 + i, out byte continued) && continued == first20[i],
        "a loaded game continues the sequence exactly");
var changedCfg = new VariantIdentities { HobilarAppearanceNext = new HobilarAppearancePolicy(1, 1, new[] { HobilarCoat.Black }).Next };
changedCfg.Load(v6);
Check(changedCfg.TryGetHobilarAppearance(908, out byte existing) && existing == first20[8],
    "existing Hobilars keep their saved look when the cfg changes");
resumed.Clear();
Check(resumed.GetHobilarCounter(1) == 0, "map unload resets the cycles");
var noPolicy = new VariantIdentities();
noPolicy.AddUnit(960, VariantIdentities.HobilarKey);
Check(!noPolicy.TryGetHobilarAppearance(960, out _), "no configured policy leaves the base-atlas fallback");
Expect<InvalidOperationException>(() => new VariantIdentities { HobilarAppearanceNext = (ref HobilarCycleState _) => 8 }
    .AddUnit(961, VariantIdentities.HobilarKey), "invalid appearance refused");

// 0.8.43 (v5) saves stored one total per player; both group counters are derived from it.
byte[] v5Save = Raw(writer =>
{
    writer.Write(Magic); writer.Write(5);
    writer.Write(1); WriteUnit4(writer, 900, VariantIdentities.HobilarKey, 300, 6);
    writer.Write(0);
    writer.Write(1); writer.Write(1); writer.Write(13L);
});
var fromV5 = new VariantIdentities { HobilarAppearanceNext = odds.Next, HobilarStateFromTotal = odds.FromTotal };
fromV5.Load(v5Save);
var derived = fromV5.GetHobilarCounters(1);
Check(fromV5.TryGetHobilarAppearance(900, out byte v5Look) && v5Look == 6 &&
    derived.Total == 13 && derived.Pennant == fromTotal.Pennant && derived.Plain == fromTotal.Plain,
    "0.8.43 look kept and its total becomes both group counters");
fromV5.AddUnit(990, VariantIdentities.HobilarKey, 0, 1);
Check(fromV5.TryGetHobilarAppearance(990, out byte v5Next) && v5Next == first20[13], "a 0.8.43 game continues at hire 14");
byte[] v4WithLook = V4(writer =>
{
    writer.Write(1); WriteUnit4(writer, 900, VariantIdentities.HobilarKey, 300, 6);
    writer.Write(0);
});
var fromV4 = new VariantIdentities { HobilarAppearanceNext = odds.Next };
fromV4.Load(v4WithLook);
Check(fromV4.TryGetHobilarAppearance(900, out byte v4Look) && v4Look == 6 && fromV4.GetHobilarCounter(1) == 0,
    "0.8.21 v4 look is kept; its save had no counters");
byte[] legacyHobilarV3 = V3(writer =>
{
    writer.Write(1); WriteUnit(writer, 900, VariantIdentities.HobilarKey, 300);
    writer.Write(0);
});
byte legacyFirst = 0, legacySecond = 0;
foreach (int pass in new[] { 0, 1 })
{
    var legacy = new VariantIdentities { HobilarLegacyAppearance = odds.ForLegacy };
    legacy.Load(legacyHobilarV3);
    Check(legacy.TryGetHobilarAppearance(900, out byte value), "pre-v4 Hobilar receives an appearance");
    if (pass == 0) legacyFirst = value; else legacySecond = value;
    var resaved = new VariantIdentities();
    resaved.Load(legacy.Save());
    Check(resaved.TryGetHobilarAppearance(900, out byte stored) && stored == value,
        "pre-v4 Hobilar appearance is stored on the next save");
}
Check(legacyFirst == legacySecond, "reloading the same pre-v4 save gives the same appearance");
foreach (byte[] bad in new[]
{
    v6.Concat(new byte[] { 1 }).ToArray(), v6.Take(v6.Length - 1).ToArray(),
    Raw(writer => { writer.Write(Magic); writer.Write(6); writer.Write(0); writer.Write(0); writer.Write(1); writer.Write(64); writer.Write(0L); writer.Write(0L); writer.Write(0L); }),
    Raw(writer => { writer.Write(Magic); writer.Write(6); writer.Write(0); writer.Write(0); writer.Write(1); writer.Write(1); writer.Write(3L); writer.Write(1L); writer.Write(1L); }),
    Raw(writer => { writer.Write(Magic); writer.Write(6); writer.Write(0); writer.Write(0); writer.Write(1); writer.Write(1); writer.Write(-1L); writer.Write(0L); writer.Write(-1L); }),
    Raw(writer => { writer.Write(Magic); writer.Write(6); writer.Write(0); writer.Write(0); writer.Write(2); writer.Write(1); writer.Write(0L); writer.Write(0L); writer.Write(0L); writer.Write(1); writer.Write(0L); writer.Write(0L); writer.Write(0L); }),
})
    Expect<InvalidDataException>(() => new VariantIdentities().Load(bad), "malformed v6 counters rejected");
Check(HobilarAppearance.Name(HobilarAppearance.Make(HobilarCoat.Grey, false)) == "grey-plain" &&
    HobilarAppearance.Name(HobilarAppearance.Make(HobilarCoat.Black, true)) == "black-pennant",
    "variant atlas file names");
var inexact = new HobilarAppearancePolicy(0.123456, 4, greyWhiteBlack);
Check(!inexact.PennantExact && inexact.PennantCycleLength <= HobilarAppearancePolicy.MaxPennantCycle,
    "inexact pennant share falls back to the closest capped cycle and reports it");
Check(HobilarAppearancePolicy.ClampChance(1.5, out bool clampedHigh) == 1 && clampedHigh &&
    HobilarAppearancePolicy.ClampChance(0.4, out bool clampedOk) == 0.4 && !clampedOk,
    "pennant chance clamps to 0-1");
Console.WriteLine("PASS: UNIT-05m/p 2-in-5 pennants, 1-in-4 coloured per group (grey/white/black), v6 counters, saved looks kept.");

const int Peasant = 1, Archer = 22, Spearman = 24, Knight = 28;
var transitionIds = new VariantIdentities();
var transitionCleanup = new VariantTransitionCleanup();
transitionIds.AddUnit(900, VariantIdentities.HobilarKey, 300);
transitionCleanup.Apply(transitionIds, 17, 900, Peasant, Knight, Peasant, Archer, Knight);
Check(transitionIds.IsUnit(900, VariantIdentities.HobilarKey) && transitionIds.GetOrigin(900) == 300,
    "paid Hobilar survives peasant-to-Knight transition with origin intact");
transitionCleanup.Apply(transitionIds, 17, 900, Knight, Knight, Peasant, Archer, Knight);
Check(transitionIds.IsUnit(900, VariantIdentities.HobilarKey), "Knight-to-Knight state retains Hobilar");
transitionCleanup.Apply(transitionIds, 17, 900, Knight, Spearman, Peasant, Archer, Knight);
Check(transitionIds.GetVariantKey(900) == null, "incorrect Hobilar destination carrier removes tag");
transitionIds.AddUnit(901, VariantIdentities.HobilarKey);
transitionCleanup.Apply(transitionIds, 18, 901, Archer, Knight, Peasant, Archer, Knight);
Check(!transitionIds.IsUnit(901, VariantIdentities.HobilarKey),
    "wrong Hobilar source carrier cannot preserve tag merely by targeting Knight");
transitionIds.AddUnit(902, VariantIdentities.HobilarKey);
transitionCleanup.Apply(transitionIds, 19, 902, Knight, Knight, Peasant, Archer, Knight);
transitionCleanup.Apply(transitionIds, 19, 903, Peasant, Knight, Peasant, Archer, Knight);
Check(transitionIds.GetVariantKey(902) == null && transitionIds.GetVariantKey(903) == null,
    "recycled native slot retires prior global tag and never transfers it to new global ID");
transitionIds.AddUnit(700);
transitionCleanup.Apply(transitionIds, 20, 700, Peasant, Archer, Peasant, Archer, Knight);
Check(transitionIds.IsUnit(700), "Ranger peasant-to-Archer behavior unchanged");
transitionCleanup.Apply(transitionIds, 20, 700, Archer, Knight, Peasant, Archer, Knight);
Check(!transitionIds.IsUnit(700), "Ranger non-Archer cleanup unchanged");
transitionCleanup.Apply(migratedV1, 21, 700, Peasant, Archer, Peasant, Archer, Knight);
Check(migratedV1.IsUnit(700) && migratedV1.GetVariantKey(700) == VariantIdentities.RangerKey,
    "v1 migrated Ranger follows original Archer transition rule");
transitionCleanup.Apply(migratedV1, 21, 700, Archer, Knight, Peasant, Archer, Knight);
Check(!migratedV1.IsUnit(700), "v1 migrated Ranger still drops on non-Archer transition");
Console.WriteLine("PASS: key/carrier-aware transition cleanup, global-ID slot reuse and Ranger legacy behavior.");

foreach (int start in new[] { 481, 1201 })
    for (int offset = 0; offset < 96; offset++)
        Check(HobilarSpriteSelection.AtlasIndex(3, start + offset) == start + offset - 1,
            "Hobilar state-3 guard remap across both parity families");
Check(HobilarSpriteSelection.AtlasIndex(1, 1200) == 1200 &&
    HobilarSpriteSelection.AtlasIndex(1, 1201) == 1201,
    "Knight state-1 odd overlap remains unchanged");
Check(HobilarSpriteSelection.AtlasIndex(106, 576) == 576 &&
    HobilarSpriteSelection.AtlasIndex(107, 1296) == 1296,
    "Knight attack overlap remains unchanged");
Check(HobilarSpriteSelection.AtlasIndex(3, 480) == 480 &&
    HobilarSpriteSelection.AtlasIndex(3, 1297) == 1297,
    "Hobilar guard remap is bounded");
Check(HobilarSpriteSelection.NeedsRepaint(true, true, 100, 100, 3, 106, 575, 576),
    "same native image repaints on guard-to-attack state transition");
Check(!HobilarSpriteSelection.NeedsRepaint(true, true, 100, 100, 106, 106, 576, 576),
    "unchanged Hobilar pose does not force repaint");
Check(HobilarSpriteSelection.NeedsRepaint(true, true, 100, 101, 3, 3, 575, 576),
    "recycled native slot repaints when global unit ID changes");
Check(HobilarSpriteSelection.NeedsRepaint(false, true, 0, 100, 3, 3, -1, 576) &&
    HobilarSpriteSelection.NeedsRepaint(true, false, 100, 0, 3, 3, 575, 576),
    "variant identity changes repaint both ways");
Console.WriteLine("PASS: Hobilar guard ranges, shared attack/state-1 IDs, and state-change repaint.");

Check(HobilarRecruitmentContract.GoldCost == 15, "UNIT-05f Hobilar price is 15 gold");
var stockpileRequirements = HobilarRecruitmentContract.StockpileRequirements(19, 23, 0, 0);
Check(stockpileRequirements.Count == 2 && stockpileRequirements[19] == 1 &&
    stockpileRequirements[23] == 1 && !stockpileRequirements.ContainsKey(0),
    "stable-free Hobilar charges exactly one spear and one leather armour");
Expect<ArgumentException>(() => HobilarRecruitmentContract.StockpileRequirements(19, 23, 0, -1),
    "horse marker in slot four is rejected for the stable-free Hobilar");
Expect<ArgumentException>(() => HobilarRecruitmentContract.StockpileRequirements(-1, 23, 0, 0),
    "horse marker in any slot is rejected");
int liveGold = 40;
string liveGoods = "sword+metal+horse";
int nativeResult = HobilarRecruitmentContract.WithTemporaryCosts(
    () => liveGold, value => liveGold = value,
    () => liveGoods, value => liveGoods = value,
    HobilarRecruitmentContract.GoldCost, "spear+leather", () =>
    {
        Check(liveGold == 15 && liveGoods == "spear+leather", "native action sees only Hobilar costs");
        return 801;
    });
Check(nativeResult == 801 && liveGold == 40 && liveGoods == "sword+metal+horse",
    "native Knight costs restored after successful purchase");
Expect<InvalidOperationException>(() => HobilarRecruitmentContract.WithTemporaryCosts<int, string>(
    () => liveGold, value => liveGold = value,
    () => liveGoods, value => liveGoods = value,
    27, "spear+leather+horse", () => throw new InvalidOperationException("native purchase failed")),
    "failed native purchase propagates");
Check(liveGold == 40 && liveGoods == "sword+metal+horse",
    "native Knight costs restored after purchase throws");
Expect<InvalidOperationException>(() => HobilarRecruitmentContract.WithTemporaryCosts(
    () => liveGold, value => liveGold = value,
    () => liveGoods, value => { if (value == "bad custom") throw new InvalidOperationException(); liveGoods = value; },
    27, "bad custom", () => 0), "failed custom table write propagates");
Check(liveGold == 40 && liveGoods == "sword+metal+horse",
    "native Knight costs restored after custom table setter throws");
Check(HobilarRecruitmentContract.IsExactReservation(801, 1, 801, 900, 900, 1, 1, true),
    "one returned Knight transition with matching global ID is exact");
Check(!HobilarRecruitmentContract.IsExactReservation(801, 0, 801, 900, 900, 1, 1, true) &&
    !HobilarRecruitmentContract.IsExactReservation(801, 2, 801, 900, 900, 1, 1, true) &&
    !HobilarRecruitmentContract.IsExactReservation(0, 1, 801, 900, 900, 1, 1, true) &&
    !HobilarRecruitmentContract.IsExactReservation(801, 1, 802, 900, 900, 1, 1, true) &&
    !HobilarRecruitmentContract.IsExactReservation(801, 1, 801, 0, 0, 1, 1, true) &&
    !HobilarRecruitmentContract.IsExactReservation(801, 1, 801, uint.MaxValue, uint.MaxValue, 1, 1, true) &&
    !HobilarRecruitmentContract.IsExactReservation(801, 1, 801, 900, 901, 1, 1, true) &&
    !HobilarRecruitmentContract.IsExactReservation(801, 1, 801, 900, 900, 1, 2, true) &&
    !HobilarRecruitmentContract.IsExactReservation(801, 1, 801, 900, 900, 1, 1, false),
    "missing, duplicate, recycled, wrong-owner or wrong-carrier transitions are rejected");
var hobilarReceipt = new HobilarRecruitmentReceipt {
    PlayerId = 1, UnitId = 801, UnitGlobalId = 900, BuildingId = 21, BuildingGlobalId = 300,
    ExpectedGold = 15, GoldBefore = 100, GoldAfter = 85,
    UnusedHorsesBefore = 1, UnusedHorsesAfter = 1,
    LinkedStableBuildingIdAtReservation = 0, LinkedStableGlobalIdAtReservation = 0
};
foreach (var requirement in stockpileRequirements)
    hobilarReceipt.ExpectedStockpile[requirement.Key] = requirement.Value;
hobilarReceipt.StockpileBefore[19] = 3;
hobilarReceipt.StockpileAfter[19] = 2;
hobilarReceipt.StockpileBefore[23] = 4;
hobilarReceipt.StockpileAfter[23] = 3;
Check(hobilarReceipt.GoldAndStockpilePaidExactly,
    "15 gold, spear and leather charge verified exactly");
Check(hobilarReceipt.NoHorseOrStableLink, "unchanged horse count and zero link prove a stable-free purchase");
hobilarReceipt.UnusedHorsesAfter = 0;
Check(!hobilarReceipt.NoHorseOrStableLink, "a consumed horse fails the stable-free receipt");
hobilarReceipt.UnusedHorsesAfter = 1;
hobilarReceipt.LinkedStableBuildingIdAtReservation = 42;
Check(!hobilarReceipt.NoHorseOrStableLink, "a stable link fails the stable-free receipt");
hobilarReceipt.LinkedStableBuildingIdAtReservation = 0;
hobilarReceipt.UnusedHorsesBefore = -1; hobilarReceipt.UnusedHorsesAfter = -1;
Check(!hobilarReceipt.NoHorseOrStableLink, "unreadable horse count cannot prove stable-free");
hobilarReceipt.UnusedHorsesBefore = 1; hobilarReceipt.UnusedHorsesAfter = 1;
hobilarReceipt.StockpileAfter[23] = 4;
Check(!hobilarReceipt.GoldAndStockpilePaidExactly, "missing leather charge fails receipt");
hobilarReceipt.StockpileAfter[23] = 3;
hobilarReceipt.GoldAfter = 84;
Check(!hobilarReceipt.GoldAndStockpilePaidExactly, "incorrect gold charge fails receipt");
Console.WriteLine("PASS: Hobilar Knight cost restoration, exact transition gate and stockpile receipt.");

var stableSlots = new[] {
    new HorseSlotObservation(55, 550), new HorseSlotObservation(801, 900),
    new HorseSlotObservation(0, 0), new HorseSlotObservation(0, 0)
};
var stable = new StableHorseObservation(42, 420, 2, 1, stableSlots);
var inconsistentStable = new StableHorseObservation(42, 420, 4, 4, new[] {
    new HorseSlotObservation(1, 101), new HorseSlotObservation(2, 102),
    new HorseSlotObservation(3, 103), new HorseSlotObservation(77, 0)
});
Check(!HobilarHorseAuditLogic.HasCandidateHorse(1, Array.Empty<StableHorseObservation>()) &&
    !HobilarHorseAuditLogic.HasCandidateHorse(0, new[] { stable }) &&
    !HobilarHorseAuditLogic.HasCandidateHorse(1, new[] { inconsistentStable }) &&
    HobilarHorseAuditLogic.HasCandidateHorse(1, new[] { stable }),
    "headless audit skips no stable/no free horse and accepts a real free slot");
Check(HobilarHorseAuditLogic.TryExactBidirectionalLink(new[] { stable }, 801, 900, 42, 420,
    out int matchedSlot) && matchedSlot == 1,
    "horse proof requires exact unit and stable global links");
Check(!HobilarHorseAuditLogic.TryExactBidirectionalLink(new[] { stable }, 801, 901, 42, 420, out _) &&
    !HobilarHorseAuditLogic.TryExactBidirectionalLink(new[] { stable }, 801, 900, 42, 421, out _) &&
    !HobilarHorseAuditLogic.TryExactBidirectionalLink(new[] { stable }, 802, 900, 42, 420, out _),
    "recycled unit, stable or slot ID cannot satisfy horse proof");
Expect<ArgumentException>(() => new StableHorseObservation(42, 420, 2, 1,
    new[] { new HorseSlotObservation(0, 0) }), "stable observation requires all four native slots");
var held = HobilarHorseAuditLogic.SlotsHoldingUnit(new[] { stable, inconsistentStable }, 801, 900);
Check(held.Count == 1 && held[0].Key == 42 && held[0].Value == 1,
    "stable-free guard finds the exact slot holding a Hobilar");
Check(HobilarHorseAuditLogic.SlotsHoldingUnit(new[] { stable }, 801, 901).Count == 0 &&
    HobilarHorseAuditLogic.SlotsHoldingUnit(new[] { stable }, 55, 900).Count == 0 &&
    HobilarHorseAuditLogic.SlotsHoldingUnit(Array.Empty<StableHorseObservation>(), 801, 900).Count == 0,
    "stable-free guard never matches a recycled ID or another Knight's slot");
Console.WriteLine("PASS: no-stable guard and exact bidirectional stable-slot evidence.");
// GUI-13: the native export deselects the IDs it is given, so a group click passes the complement.
{
    int[] ids = { 11, 12, 13, 14, 15 };
    string[] kind = { "archer", "ranger", "archer", "ranger", "spearman" };
    int[] leftRanger = VariantSelectionPolicy.IdsToDeselect(ids, i => kind[i] == "ranger");
    Check(leftRanger.SequenceEqual(new[] { 11, 13, 15 }), "left-click Rangers drops every non-Ranger, keeps exact Ranger IDs");
    int[] rightRanger = VariantSelectionPolicy.IdsToDeselect(ids, i => kind[i] != "ranger");
    Check(rightRanger.SequenceEqual(new[] { 12, 14 }), "right-click Rangers drops exactly the Ranger IDs");
    int[] leftArcher = VariantSelectionPolicy.IdsToDeselect(ids, i => kind[i] == "archer");
    Check(leftArcher.SequenceEqual(new[] { 12, 14, 15 }), "left-click Archers keeps only ordinary Archers");
    int[] rightArcher = VariantSelectionPolicy.IdsToDeselect(ids, i => kind[i] != "archer");
    Check(rightArcher.SequenceEqual(new[] { 11, 13 }), "right-click Archers drops only ordinary Archers, keeps Rangers");
    Check(VariantSelectionPolicy.IdsToDeselect(ids, i => true).Length == 0, "keeping everything deselects nothing");
    Check(VariantSelectionPolicy.IdsToDeselect(ids, i => false).SequenceEqual(ids), "keeping nothing deselects all");
}
Console.WriteLine("PASS: GUI-13 selection-bar clicks keep/drop exact variant IDs.");

// RALLY-01: per-variant, per-player assembly points and formation counters, saved and restored.
var rally = new VariantRallyPoints();
Check(!rally.TryGet(VariantIdentities.RangerKey, 1, out short noX, out short noY) && noX == 0 && noY == 0,
    "no flag reads as (0,0) = training grounds");
rally.Set(VariantIdentities.RangerKey, 1, 373, 407);
rally.Set(VariantIdentities.HobilarKey, 1, 12, 34);
rally.Set(VariantIdentities.RangerKey, 2, 5, 6);
rally.SetCounter(VariantIdentities.RangerKey, 1, 17);
Check(rally.TryGet(VariantIdentities.RangerKey, 1, out short rx, out short ry) && rx == 373 && ry == 407, "Ranger flag stored per player");
Check(rally.TryGet(VariantIdentities.HobilarKey, 1, out short hx, out short hy) && hx == 12 && hy == 34, "Hobilar flag independent of the Ranger's");
Check(!rally.TryGet(VariantIdentities.HobilarKey, 2, out _, out _), "player 2 has no Hobilar flag");
Check(rally.GetCounter(VariantIdentities.RangerKey, 1) == 17 && rally.GetCounter(VariantIdentities.RangerKey, 2) == 0, "counters per player");
Check(rally.Count == 3, "three flags set");
var rallySaved = rally.Save();
var rallyLoaded = new VariantRallyPoints();
rallyLoaded.Load(rallySaved);
Check(rallyLoaded.TryGet(VariantIdentities.RangerKey, 1, out rx, out ry) && rx == 373 && ry == 407 &&
    rallyLoaded.TryGet(VariantIdentities.HobilarKey, 1, out hx, out hy) && hx == 12 && hy == 34 &&
    rallyLoaded.TryGet(VariantIdentities.RangerKey, 2, out rx, out ry) && rx == 5 && ry == 6 &&
    rallyLoaded.GetCounter(VariantIdentities.RangerKey, 1) == 17, "flags and counters survive save/load");
Check(rallySaved.SequenceEqual(rallyLoaded.Save()), "deterministic rally save");
rally.Set(VariantIdentities.RangerKey, 1, 0, 0);
Check(!rally.TryGet(VariantIdentities.RangerKey, 1, out _, out _) && rally.GetCounter(VariantIdentities.RangerKey, 1) == 17,
    "(0,0) clears the flag and keeps the counter");
Expect<InvalidDataException>(() => new VariantRallyPoints().Load(new byte[] { 1, 2, 3 }), "malformed rally payload refused");
Expect<InvalidDataException>(() => new VariantRallyPoints().Load(rallySaved.Take(rallySaved.Length - 2).ToArray()), "truncated rally payload refused");
Expect<ArgumentException>(() => rally.Set("Bad Key", 1, 1, 1), "invalid rally variant key refused");
Expect<ArgumentOutOfRangeException>(() => rally.Set(VariantIdentities.RangerKey, 9, 1, 1), "player out of range refused");
rally.Clear();
Check(rally.Count == 0 && rally.GetCounter(VariantIdentities.RangerKey, 1) == 0, "map unload clears flags and counters");
Console.WriteLine("PASS: RALLY-01 per-variant rally points: isolation, save/load, clear and malformed input.");

// AI-06/AI-08/AI-09: [AI] policy parsing and the exact per-lord conversion cycles (no game types).
{
    string[] lords = { "SK_RAT", "SK_WOLF", "SK_RICHARD", "SK_BULLSEYE", "SK_MARSHAL", "SK_NULL", "SK_X1", "SK_TEMP" };
    Func<string, bool> isLord = name => Array.IndexOf(lords, name) >= 0;
    var problems = new List<string>();
    var shares = AiVariantPolicy.ParseShares("SK_WOLF=0.5, sk_richard=1/3; SK_RAT=25%\nSK_MARSHAL=1", isLord, problems);
    Check(problems.Count == 0 && shares.Count == 4 && shares["SK_WOLF"] == 0.5 && Math.Abs(shares["SK_RICHARD"] - 1.0 / 3) < 1e-12 &&
        shares["SK_RAT"] == 0.25 && shares["SK_MARSHAL"] == 1, "shares parse decimals, fractions, percents, any separator, any case");
    problems.Clear();
    var rejected = AiVariantPolicy.ParseShares("SK_NULL=1, SK_X1=1, SK_TEMP=1, SK_NOBODY=1, SK_WOLF=abc, SK_WOLF, =0.5, SK_RAT=2, SK_RAT=0.5", isLord, problems);
    Check(rejected.Count == 1 && rejected["SK_RAT"] == 0.5 && problems.Count == 9,
        "unusable lords, unknown names, bad numbers and shapes are reported and skipped; out-of-range clamps; the later duplicate wins");
    Check(AiVariantPolicy.CycleText(AiVariantPolicy.CycleFor(0.5)) == "V-" && AiVariantPolicy.CycleText(AiVariantPolicy.CycleFor(1.0 / 3)) == "-V-" &&
        AiVariantPolicy.CycleText(AiVariantPolicy.CycleFor(0.25)) == "-V--" && AiVariantPolicy.CycleText(AiVariantPolicy.CycleFor(1)) == "V" &&
        AiVariantPolicy.CycleText(AiVariantPolicy.CycleFor(0)) == "-" && AiVariantPolicy.CycleFor(0.4).Length == 5,
        "shares become the smallest exact repeating cycle (same generator as the pennant split)");
    var policy = new AiVariantPolicy(true, false, true);
    problems.Clear();
    policy.SetVariant("shc2:ranger", "SK_WOLF=0.5, SK_RICHARD=1/3", 0, 0, isLord, problems);
    policy.SetVariant("sh2:hobilar", "", 0.25, 3, isLord, problems);
    Check(problems.Count == 0 && policy.ShareFor("shc2:ranger", "SK_WOLF") == 0.5 && policy.ShareFor("shc2:ranger", "SK_RAT") == 0 &&
        policy.ShareFor("sh2:hobilar", "SK_RAT") == 0.25 && policy.ShareFor("unknown", "SK_RAT") == 0 && policy.MaxAliveFor("sh2:hobilar") == 3 &&
        policy.MaxAliveFor("shc2:ranger") == 0 && policy.HasAnyShare("shc2:ranger") && policy.HasAnyShare("sh2:hobilar") && !policy.HasAnyShare("unknown"),
        "listed shares, defaults and caps per variant");
    string Walk(string variant, string lord, int count)
    {
        var text = new StringBuilder();
        for (int i = 0; i < count; i++) text.Append(policy.WantsVariant(variant, lord, i) ? 'V' : '-');
        return text.ToString();
    }
    Check(Walk("shc2:ranger", "SK_WOLF", 6) == "V-V-V-", "Wolf converts every second Archer purchase, exactly");
    Check(Walk("shc2:ranger", "SK_RICHARD", 6) == "-V--V-", "Richard converts one Archer purchase in three");
    Check(Walk("shc2:ranger", "SK_RAT", 6) == "------", "a lord without a share never converts");
    Check(Walk("sh2:hobilar", "SK_MARSHAL", 8) == "-V---V--", "the default share applies to unlisted lords");
    Expect<ArgumentOutOfRangeException>(() => policy.WantsVariant("shc2:ranger", "SK_WOLF", -1), "negative cycle position refused");
    var off = new AiVariantPolicy(false, true, false);
    off.SetVariant("shc2:ranger", "SK_WOLF=1", 1, 0, isLord, null);
    Check(!off.Enabled && off.ReportMissingGoods && !off.CustomLordsFollowParent && off.WantsVariant("shc2:ranger", "SK_WOLF", 0) &&
        off.Describe().StartsWith("disabled"), "master switch is separate from the shares (the runtime installs nothing while disabled)");
    var clamped = new AiVariantPolicy(true, false, true);
    problems.Clear();
    clamped.SetVariant("shc2:ranger", "", 1.5, -2, isLord, problems);
    Check(problems.Count == 2 && clamped.ShareFor("shc2:ranger", "SK_RAT") == 1 && clamped.MaxAliveFor("shc2:ranger") == 0,
        "default share above 1 clamps and a negative cap becomes no cap, both reported");
    Check(AiVariantPolicy.TryParseShare(" 1/4 ", out double quarter) && quarter == 0.25 &&
        AiVariantPolicy.TryParseShare("40%", out double forty) && Math.Abs(forty - 0.4) < 1e-12 &&
        !AiVariantPolicy.TryParseShare("1/0", out _) && !AiVariantPolicy.TryParseShare("", out _) && !AiVariantPolicy.TryParseShare("x", out _),
        "share syntax: fraction, percent, invalid");
    string[] fields = { "defensive_troops2", "blacksmiths_make", "fletchers_make" };
    Func<string, bool> isField = name => Array.IndexOf(fields, name) >= 0;
    problems.Clear();
    var edits = AiVariantPolicy.ParseRosterEdits("SK_BULLSEYE.defensive_troops2=22;SK_BULLSEYE.blacksmiths_make=-999\n sk_bullseye.fletchers_make = 17 ", isLord, isField, problems);
    Check(problems.Count == 0 && edits.Count == 3 && edits[0].Lord == "SK_BULLSEYE" && edits[0].Field == "defensive_troops2" && edits[0].Value == 22 &&
        edits[1].Value == -999 && edits[2].Lord == "SK_BULLSEYE" && edits[2].Field == "fletchers_make" && edits[2].Value == 17,
        "roster edits parse LORD.field=value with negative values, whitespace and lower-case lord names");
    problems.Clear();
    var badEdits = AiVariantPolicy.ParseRosterEdits("SK_X1.defensive_troops2=22; SK_BULLSEYE.free01=1; SK_BULLSEYE.blacksmiths_make=sword; SK_BULLSEYE=22; " +
        "SK_BULLSEYE.defensive_troops2=22; SK_BULLSEYE.defensive_troops2=23", isLord, isField, problems);
    Check(badEdits.Count == 1 && badEdits[0].Value == 22 && problems.Count == 5,
        "custom-lord, unknown-field, non-integer, shapeless and duplicate roster edits are reported and skipped");
    Check(AiVariantPolicy.ParseRosterEdits("", isLord, isField, null).Count == 0 && AiVariantPolicy.ParseShares(null, isLord, null).Count == 0,
        "empty cfg values mean no edits and no shares");
}
Console.WriteLine("PASS: AI-06/08/09 [AI] shares, exact per-lord conversion cycles, caps, roster-edit parsing.");

static byte[] Raw(Action<BinaryWriter> write)
{
    using var stream = new MemoryStream();
    using var writer = new BinaryWriter(stream);
    write(writer);
    return stream.ToArray();
}
static byte[] V3(Action<BinaryWriter> write) => Raw(writer =>
{
    writer.Write(Magic); writer.Write(3); write(writer);
});
static byte[] V4(Action<BinaryWriter> write) => Raw(writer =>
{
    writer.Write(Magic); writer.Write(4); write(writer);
});
static void WriteUnit4(BinaryWriter writer, int id, string key, int origin, byte appearance)
{
    WriteUnit(writer, id, key, origin); writer.Write(appearance);
}
static void WriteUnit(BinaryWriter writer, int id, string key, int origin)
{
    byte[] bytes = Encoding.UTF8.GetBytes(key);
    writer.Write(id); writer.Write(bytes.Length); writer.Write(bytes); writer.Write(origin);
}
static void Check(bool condition, string name)
{
    if (!condition) throw new Exception("FAIL: " + name);
}
static void Expect<T>(Action action, string name) where T : Exception
{
    try { action(); }
    catch (T) { return; }
    throw new Exception("FAIL: " + name);
}
