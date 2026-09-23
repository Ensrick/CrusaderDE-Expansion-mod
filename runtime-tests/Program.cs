using System;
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
Check(BitConverter.ToInt32(saved, 4) == 3, "save format is v3");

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
Check(saved.SequenceEqual(alternate.Save()), "deterministic sorted v3 save");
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
Check(migratedV2.Save().SequenceEqual(V3(writer =>
{
    writer.Write(2);
    WriteUnit(writer, 100, VariantIdentities.RangerKey, 0);
    WriteUnit(writer, 700, VariantIdentities.RangerKey, 100);
    writer.Write(1); writer.Write(100);
})), "migrated v2 data saves deterministically as v3");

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
    writer.Write(Magic); writer.Write(4);
});

foreach (byte[] bad in new[]
{
    saved.Take(10).ToArray(), saved.Take(saved.Length - 1).ToArray(),
    saved.Concat(new byte[] { 1 }).ToArray(), new byte[16],
    duplicateV3, duplicateBuilding, negativeOrigin, overlongKey, invalidUtf8, invalidKey,
    duplicateLegacyOrigin, duplicateLegacyUnit, zeroV3Unit, unsupportedVersion,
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
Console.WriteLine("PASS: v3 typed identities, Ranger v1/v2 migration, deterministic saves, malformed input and map unload.");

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

Check(HobilarRecruitmentContract.ProvisionalGoldCost == 30, "provisional Hobilar price remains explicit");
var stockpileRequirements = HobilarRecruitmentContract.StockpileRequirements(19, 23, 0, -1);
Check(stockpileRequirements.Count == 2 && stockpileRequirements[19] == 1 &&
    stockpileRequirements[23] == 1 && !stockpileRequirements.ContainsKey(-1),
    "fourth-slot horse marker is excluded from stockpile charge");
Expect<ArgumentException>(() => HobilarRecruitmentContract.StockpileRequirements(-1, 23, 0, 0),
    "horse marker outside fourth slot rejected");
int liveGold = 40;
string liveGoods = "sword+metal+horse";
int nativeResult = HobilarRecruitmentContract.WithTemporaryCosts(
    () => liveGold, value => liveGold = value,
    () => liveGoods, value => liveGoods = value,
    HobilarRecruitmentContract.ProvisionalGoldCost, "spear+leather+horse", () =>
    {
        Check(liveGold == 30 && liveGoods == "spear+leather+horse", "native action sees only Hobilar costs");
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
    ExpectedGold = 30, GoldBefore = 100, GoldAfter = 70,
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
    "gold, spear and leather charge can be verified without treating horse as stockpile");
hobilarReceipt.StockpileAfter[23] = 4;
Check(!hobilarReceipt.GoldAndStockpilePaidExactly, "missing leather charge fails receipt");
hobilarReceipt.StockpileAfter[23] = 3;
hobilarReceipt.GoldAfter = 69;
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
Console.WriteLine("PASS: no-stable guard and exact bidirectional stable-slot evidence.");

Check(HobilarCombatPolicy.HalfHealth(20000) == 10000 &&
    HobilarCombatPolicy.HalfHealth(100000) == 50000 &&
    HobilarCombatPolicy.HalfHealth(1) == 1 &&
    HobilarCombatPolicy.HalfHealth(uint.MaxValue) == 2147483648u,
    "Hobilar halves the live Knight health, including a fivefold Tweaker multiplier and boundary values");
Check(HobilarCombatPolicy.PreserveWounds(80000, 100000, 50000) == 40000 &&
    HobilarCombatPolicy.PreserveWounds(12345, 20000, 10000) == 6172 &&
    HobilarCombatPolicy.PreserveWounds(120000, 100000, 50000) == 50000,
    "health conversion retains the native wound fraction without healing or exceeding the new maximum");
Expect<ArgumentOutOfRangeException>(() => HobilarCombatPolicy.HalfHealth(0),
    "uninitialized Knight health is rejected");
const int NativeKnight = 28, NativeArcher = 22, NativeSwordsman = 27,
    NativeMaceman = 26, NativeArabHorseman = 74;
var bothHobilar = HobilarCombatPolicy.MeleeRow(NativeKnight, NativeKnight,
    false, true, true, NativeSwordsman, NativeMaceman, NativeArabHorseman);
Check(bothHobilar == (NativeMaceman, NativeArabHorseman, true),
    "Hobilar against Hobilar resolves the live Maceman-to-Arab-Horseman matrix cell");
Check(HobilarCombatPolicy.MeleeRow(NativeKnight, NativeArcher,
    false, true, false, NativeSwordsman, NativeMaceman, NativeArabHorseman)
    == (NativeMaceman, NativeArcher, true),
    "Hobilar attacker changes its outgoing source only");
Check(HobilarCombatPolicy.MeleeRow(NativeArcher, NativeKnight,
    true, false, true, NativeSwordsman, NativeMaceman, NativeArabHorseman)
    == (NativeSwordsman, NativeArabHorseman, true),
    "Ranger versus Hobilar combines both exact-variant rules");
Check(HobilarCombatPolicy.MeleeRow(NativeKnight, NativeKnight,
    false, false, false, NativeSwordsman, NativeMaceman, NativeArabHorseman)
    == (NativeKnight, NativeKnight, false),
    "ordinary Knight against ordinary Knight keeps native matrix coordinates");
Console.WriteLine("PASS: live Knight HP scaling and exact Ranger/Hobilar melee matrix routing.");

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
