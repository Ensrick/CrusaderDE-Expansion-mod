using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;

namespace RangerPrototype
{
    // Global IDs survive saving and prevent a recycled engine slot inheriting a variant.
    internal sealed class VariantIdentities
    {
        private const int Magic = 0x524E4752;
        private const int Version = 2;
        private readonly object gate = new object();
        private HashSet<int> units = new HashSet<int>();
        private HashSet<int> buildings = new HashSet<int>();
        private Dictionary<int, int> origins = new Dictionary<int, int>();
        public bool IsUnit(int id) { lock (gate) return id > 0 && units.Contains(id); }
        public bool IsBuilding(int id) { lock (gate) return id > 0 && buildings.Contains(id); }
        public int GetOrigin(int unitGlobalId) { lock (gate) return origins.TryGetValue(unitGlobalId, out int origin) ? origin : 0; }
        public void AddUnit(int id, int originBuildingGlobalId = 0)
        {
            if (id <= 0) throw new ArgumentOutOfRangeException(nameof(id));
            if (originBuildingGlobalId < 0) throw new ArgumentOutOfRangeException(nameof(originBuildingGlobalId));
            lock (gate)
            {
                units.Add(id);
                if (originBuildingGlobalId > 0) origins[id] = originBuildingGlobalId;
            }
        }
        public void AddBuilding(int id) { if (id <= 0) throw new ArgumentOutOfRangeException(nameof(id)); lock (gate) buildings.Add(id); }
        public void RemoveUnit(int id) { lock (gate) { units.Remove(id); origins.Remove(id); } }
        public void RemoveBuilding(int id) { lock (gate) buildings.Remove(id); }
        public int UnitCount { get { lock (gate) return units.Count; } }
        public int BuildingCount { get { lock (gate) return buildings.Count; } }
        public void Clear() { lock (gate) { units.Clear(); buildings.Clear(); origins.Clear(); } }
        public byte[] Save()
        {
            lock (gate)
            using (var stream = new MemoryStream())
            using (var writer = new BinaryWriter(stream))
            {
                writer.Write(Magic); writer.Write(Version);
                WriteIds(writer, units); WriteIds(writer, buildings);
                writer.Write(origins.Count);
                foreach (var origin in origins.OrderBy(pair => pair.Key))
                { writer.Write(origin.Key); writer.Write(origin.Value); }
                return stream.ToArray();
            }
        }
        public void Load(byte[] data)
        {
            // Validate both collections before replacing the live state.
            using (var stream = new MemoryStream(data, false))
            using (var reader = new BinaryReader(stream))
            {
                if (reader.ReadInt32() != Magic)
                    throw new InvalidDataException("Unsupported Ranger save data.");
                int version = reader.ReadInt32();
                if (version != 1 && version != Version) throw new InvalidDataException("Unsupported Ranger save version.");
                var newUnits = ReadIds(reader, 100000);
                var newBuildings = ReadIds(reader, 4000);
                var newOrigins = new Dictionary<int, int>();
                if (version >= 2)
                {
                    int count = reader.ReadInt32();
                    if (count < 0 || count > newUnits.Count) throw new InvalidDataException("Invalid Ranger origin count.");
                    for (int i = 0; i < count; i++)
                    {
                        int unit = reader.ReadInt32(), building = reader.ReadInt32();
                        if (!newUnits.Contains(unit) || building <= 0 || newOrigins.ContainsKey(unit))
                            throw new InvalidDataException("Invalid Ranger recruitment origin.");
                        newOrigins.Add(unit, building);
                    }
                }
                if (stream.Position != stream.Length) throw new InvalidDataException("Trailing Ranger save data.");
                lock (gate) { units = newUnits; buildings = newBuildings; origins = newOrigins; }
            }
        }
        private static void WriteIds(BinaryWriter writer, HashSet<int> ids)
        {
            writer.Write(ids.Count);
            foreach (int id in ids.OrderBy(x => x)) writer.Write(id);
        }
        private static HashSet<int> ReadIds(BinaryReader reader, int max)
        {
            int count = reader.ReadInt32();
            if (count < 0 || count > max) throw new InvalidDataException("Invalid Ranger identity count.");
            var ids = new HashSet<int>();
            for (int i = 0; i < count; i++)
            {
                int id = reader.ReadInt32();
                if (id <= 0 || !ids.Add(id)) throw new InvalidDataException("Invalid or duplicate Ranger identity.");
            }
            return ids;
        }
    }
}
