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
static void Check(bool condition, string name) { if (!condition) throw new Exception("FAIL: " + name); }
