using System;
using System.IO;
using System.Linq;
using RangerPrototype;

var source = new VariantIdentities();
source.AddUnit(700); source.AddUnit(100); source.AddBuilding(100);
source.AddUnit(700, 100);
var saved = source.Save();
var loaded = new VariantIdentities(); loaded.Load(saved);
Check(loaded.IsUnit(700) && loaded.IsUnit(100) && loaded.IsBuilding(100), "save/load identities");
Check(!loaded.IsUnit(701) && !loaded.IsBuilding(700), "new slot/global ID and entity-kind isolation");
Check(loaded.GetOrigin(700) == 100 && loaded.GetOrigin(100) == 0, "recruitment origin round trip and editor origin isolation");
loaded.RemoveUnit(100);
Check(!loaded.IsUnit(100) && loaded.IsBuilding(100), "disband removes only unit identity");
var alternate = new VariantIdentities(); alternate.AddUnit(100); alternate.AddUnit(700); alternate.AddBuilding(100);
alternate.AddUnit(700, 100);
Check(saved.SequenceEqual(alternate.Save()), "deterministic persistence order");
foreach (var bad in new[] { saved.Take(10).ToArray(), saved.Concat(new byte[] { 1 }).ToArray(), new byte[16] })
{
    try { loaded.Load(bad); throw new Exception("Malformed data was accepted"); }
    catch (Exception error) when (error is InvalidDataException || error is EndOfStreamException) { }
    Check(loaded.IsUnit(700) && !loaded.IsUnit(100), "invalid load is atomic");
}
var invalidOrigin = (byte[])saved.Clone();
Array.Clear(invalidOrigin, invalidOrigin.Length - 4, 4);
try { loaded.Load(invalidOrigin); throw new Exception("Invalid recruitment origin was accepted"); }
catch (InvalidDataException) { }
Check(loaded.GetOrigin(700) == 100, "invalid origin load is atomic");
// Fixed version-one payload: units 100/700, building 100; no origin section existed.
var legacy = new byte[] { 0x52, 0x47, 0x4e, 0x52, 1,0,0,0, 2,0,0,0, 100,0,0,0, 0xbc,2,0,0, 1,0,0,0, 100,0,0,0 };
var migrated = new VariantIdentities(); migrated.Load(legacy);
Check(migrated.IsUnit(700) && migrated.IsBuilding(100) && migrated.GetOrigin(700) == 0, "legacy map compatibility");
loaded.RemoveUnit(700); Check(loaded.GetOrigin(700) == 0, "unit removal clears recruitment origin");
loaded.Clear(); Check(loaded.UnitCount == 0 && loaded.BuildingCount == 0 && loaded.GetOrigin(700) == 0, "map unload clears identities");
Console.WriteLine("PASS: identity/origin persistence, legacy maps, slot isolation, disband, invalid saves and map unload.");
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
static void Check(bool condition, string name) { if (!condition) throw new Exception("FAIL: " + name); }
