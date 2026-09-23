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
