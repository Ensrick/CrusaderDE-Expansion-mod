using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;

namespace RangerPrototype
{
    // Global IDs survive saving and prevent a recycled engine slot inheriting a variant.
    internal sealed class VariantIdentities
    {
        public const string RangerKey = "shc2:ranger";
        public const string HobilarKey = "sh2:hobilar";

        private const int Magic = 0x524E4752;
        private const int Version = 6;
        private const int MaxPlayers = 64;
        private const byte NoAppearance = 0xFF;
        private const int MaxUnits = 100000;
        private const int MaxBuildings = 4000;
        private const int MaxVariantKeyBytes = 128;
        private static readonly UTF8Encoding StrictUtf8 = new UTF8Encoding(false, true);
        private readonly object gate = new object();
        private Dictionary<int, UnitIdentity> units = new Dictionary<int, UnitIdentity>();
        private HashSet<int> buildings = new HashSet<int>();
        // UNIT-05m/p: each player's Hobilar cycle position (total, pennant group, plain group).
        private Dictionary<int, HobilarCycleState> hobilarCounters = new Dictionary<int, HobilarCycleState>();

        /// <summary>Advances a player's cycle state by one Hobilar and returns its look.</summary>
        public delegate byte HobilarAppearanceStep(ref HobilarCycleState state);

        private sealed class UnitIdentity
        {
            public readonly string VariantKey;
            public int OriginBuildingGlobalId;
            // UNIT-05m/p: Hobilar coat + pennant byte (HobilarAppearance), NoAppearance otherwise.
            public byte Appearance = NoAppearance;

            public UnitIdentity(string variantKey, int originBuildingGlobalId)
            {
                VariantKey = variantKey;
                OriginBuildingGlobalId = originBuildingGlobalId;
            }
        }

        /// <summary>
        /// UNIT-05m/p. Gives a player's next Hobilar its coat and pennant from the saved per-player
        /// cycle state. Called once, when the identity is first added (recruitment receipt and
        /// editor placement both call AddUnit with the owner). Null leaves new Hobilars without a
        /// stored appearance; readers then fall back to the single base atlas.
        /// </summary>
        public HobilarAppearanceStep HobilarAppearanceNext { get; set; }

        /// <summary>Rebuilds the group counters from a 0.8.43 (v5) save's single total.</summary>
        public Func<long, HobilarCycleState> HobilarStateFromTotal { get; set; }

        /// <summary>A player's cycle state (all zero before the first Hobilar).</summary>
        public HobilarCycleState GetHobilarCounters(int playerId)
        {
            lock (gate) return hobilarCounters.TryGetValue(CounterKey(playerId), out HobilarCycleState state) ? state : default(HobilarCycleState);
        }

        /// <summary>Hobilars this player has been given a look for.</summary>
        public long GetHobilarCounter(int playerId) => GetHobilarCounters(playerId).Total;

        private static int CounterKey(int playerId) => playerId < 0 || playerId >= MaxPlayers ? 0 : playerId;

        /// <summary>Deterministic appearance for a Hobilar loaded from a pre-v4 save.</summary>
        public Func<int, byte> HobilarLegacyAppearance { get; set; }

        /// <summary>
        /// The stored appearance of an exact Hobilar global ID, assigning it once if missing.
        /// False for any other unit or when no policy is configured.
        /// </summary>
        public bool TryGetHobilarAppearance(int globalId, out byte appearance)
        {
            appearance = NoAppearance;
            lock (gate)
            {
                if (!units.TryGetValue(globalId, out UnitIdentity unit) || unit.VariantKey != HobilarKey) return false;
                if (unit.Appearance == NoAppearance)
                {
                    Func<int, byte> legacy = HobilarLegacyAppearance;
                    if (legacy == null) return false;
                    unit.Appearance = Checked(legacy(globalId));
                }
                appearance = unit.Appearance;
                return true;
            }
        }

        private static byte Checked(byte appearance)
        {
            if (!HobilarAppearance.IsValid(appearance))
                throw new InvalidOperationException("Invalid Hobilar appearance " + appearance + ".");
            return appearance;
        }

        // The one-argument APIs remain Ranger-specific for existing Plugin call sites.
        public bool IsUnit(int id) { return IsUnit(id, RangerKey); }
        public bool IsUnit(int id, string variantKey)
        {
            if (id <= 0 || string.IsNullOrEmpty(variantKey)) return false;
            lock (gate) return units.TryGetValue(id, out UnitIdentity unit) && unit.VariantKey == variantKey;
        }
        public string GetVariantKey(int unitGlobalId)
        {
            lock (gate) return units.TryGetValue(unitGlobalId, out UnitIdentity unit) ? unit.VariantKey : null;
        }
        public bool IsBuilding(int id) { lock (gate) return id > 0 && buildings.Contains(id); }
        public int GetOrigin(int unitGlobalId)
        {
            lock (gate) return units.TryGetValue(unitGlobalId, out UnitIdentity unit) ? unit.OriginBuildingGlobalId : 0;
        }
        public void AddUnit(int id, int originBuildingGlobalId = 0)
        {
            AddUnit(id, RangerKey, originBuildingGlobalId);
        }
        public void AddUnit(int id, string variantKey, int originBuildingGlobalId = 0, int ownerPlayerId = 0)
        {
            if (id <= 0) throw new ArgumentOutOfRangeException(nameof(id));
            if (originBuildingGlobalId < 0) throw new ArgumentOutOfRangeException(nameof(originBuildingGlobalId));
            ValidateVariantKey(variantKey);
            lock (gate)
            {
                if (units.TryGetValue(id, out UnitIdentity existing))
                {
                    if (existing.VariantKey != variantKey)
                        throw new InvalidOperationException("A global unit ID cannot have two variant identities.");
                    // As in v2, an origin-less observation must not erase a recruitment origin.
                    if (originBuildingGlobalId > 0) existing.OriginBuildingGlobalId = originBuildingGlobalId;
                }
                else
                {
                    var identity = new UnitIdentity(variantKey, originBuildingGlobalId);
                    HobilarAppearanceStep next = HobilarAppearanceNext;
                    if (variantKey == HobilarKey && next != null)
                    {
                        int player = CounterKey(ownerPlayerId);
                        hobilarCounters.TryGetValue(player, out HobilarCycleState state);
                        identity.Appearance = Checked(next(ref state));
                        hobilarCounters[player] = state;
                    }
                    units.Add(id, identity);
                }
            }
        }
        public void AddBuilding(int id) { if (id <= 0) throw new ArgumentOutOfRangeException(nameof(id)); lock (gate) buildings.Add(id); }
        public void RemoveUnit(int id) { lock (gate) units.Remove(id); }
        public void RemoveBuilding(int id) { lock (gate) buildings.Remove(id); }
        public int UnitCount { get { lock (gate) return units.Count; } }
        public int BuildingCount { get { lock (gate) return buildings.Count; } }
        public void Clear() { lock (gate) { units.Clear(); buildings.Clear(); hobilarCounters.Clear(); } }

        public byte[] Save()
        {
            lock (gate)
            using (var stream = new MemoryStream())
            using (var writer = new BinaryWriter(stream))
            {
                // v6: magic, version, count, sorted (global ID, UTF-8 key, origin, appearance
                // byte; 0xFF = none) entries, sorted building global IDs, then sorted per-player
                // Hobilar cycle state (player, total, pennant, plain as longs). v1-v5 are read only.
                writer.Write(Magic); writer.Write(Version);
                writer.Write(units.Count);
                foreach (var pair in units.OrderBy(pair => pair.Key))
                {
                    writer.Write(pair.Key);
                    byte[] key = StrictUtf8.GetBytes(pair.Value.VariantKey);
                    writer.Write(key.Length);
                    writer.Write(key);
                    writer.Write(pair.Value.OriginBuildingGlobalId);
                    writer.Write(pair.Value.Appearance);
                }
                WriteIds(writer, buildings);
                writer.Write(hobilarCounters.Count);
                foreach (var pair in hobilarCounters.OrderBy(pair => pair.Key))
                {
                    writer.Write(pair.Key);
                    writer.Write(pair.Value.Total);
                    writer.Write(pair.Value.Pennant);
                    writer.Write(pair.Value.Plain);
                }
                return stream.ToArray();
            }
        }

        public void Load(byte[] data)
        {
            if (data == null) throw new ArgumentNullException(nameof(data));
            // Validate the entire payload before replacing live state.
            using (var stream = new MemoryStream(data, false))
            using (var reader = new BinaryReader(stream))
            {
                try
                {
                    if (reader.ReadInt32() != Magic)
                        throw new InvalidDataException("Unsupported variant save data.");
                    int version = reader.ReadInt32();
                    Dictionary<int, UnitIdentity> newUnits;
                    HashSet<int> newBuildings;
                    var newCounters = new Dictionary<int, HobilarCycleState>();
                    if (version == 1 || version == 2)
                    {
                        HashSet<int> legacyUnits = ReadIds(reader, MaxUnits);
                        newBuildings = ReadIds(reader, MaxBuildings);
                        newUnits = legacyUnits.ToDictionary(id => id, id => new UnitIdentity(RangerKey, 0));
                        if (version == 2)
                        {
                            int count = reader.ReadInt32();
                            if (count < 0 || count > newUnits.Count)
                                throw new InvalidDataException("Invalid Ranger origin count.");
                            var seen = new HashSet<int>();
                            for (int i = 0; i < count; i++)
                            {
                                int unit = reader.ReadInt32(), building = reader.ReadInt32();
                                if (!newUnits.TryGetValue(unit, out UnitIdentity identity) || building <= 0 || !seen.Add(unit))
                                    throw new InvalidDataException("Invalid Ranger recruitment origin.");
                                identity.OriginBuildingGlobalId = building;
                            }
                        }
                    }
                    else if (version >= 3 && version <= Version)
                    {
                        int count = reader.ReadInt32();
                        if (count < 0 || count > MaxUnits)
                            throw new InvalidDataException("Invalid variant identity count.");
                        newUnits = new Dictionary<int, UnitIdentity>(count);
                        for (int i = 0; i < count; i++)
                        {
                            int id = reader.ReadInt32();
                            int keyBytes = reader.ReadInt32();
                            if (id <= 0 || newUnits.ContainsKey(id) || keyBytes <= 0 || keyBytes > MaxVariantKeyBytes)
                                throw new InvalidDataException("Invalid or duplicate variant identity.");
                            byte[] bytes = reader.ReadBytes(keyBytes);
                            if (bytes.Length != keyBytes) throw new InvalidDataException("Truncated variant key.");
                            string variantKey;
                            try { variantKey = StrictUtf8.GetString(bytes); }
                            catch (DecoderFallbackException error) { throw new InvalidDataException("Invalid variant key encoding.", error); }
                            if (!IsValidVariantKey(variantKey)) throw new InvalidDataException("Invalid variant key.");
                            int origin = reader.ReadInt32();
                            if (origin < 0) throw new InvalidDataException("Invalid variant recruitment origin.");
                            var identity = new UnitIdentity(variantKey, origin);
                            if (version >= 4)
                            {
                                byte appearance = reader.ReadByte();
                                if (appearance != NoAppearance &&
                                    (variantKey != HobilarKey || !HobilarAppearance.IsValid(appearance)))
                                    throw new InvalidDataException("Invalid Hobilar appearance.");
                                identity.Appearance = appearance;
                            }
                            newUnits.Add(id, identity);
                        }
                        newBuildings = ReadIds(reader, MaxBuildings);
                        if (version >= 5)
                        {
                            int counters = reader.ReadInt32();
                            if (counters < 0 || counters > MaxPlayers)
                                throw new InvalidDataException("Invalid Hobilar counter count.");
                            for (int i = 0; i < counters; i++)
                            {
                                int player = reader.ReadInt32();
                                var state = new HobilarCycleState { Total = reader.ReadInt64() };
                                if (version >= 6)
                                {
                                    state.Pennant = reader.ReadInt64();
                                    state.Plain = reader.ReadInt64();
                                }
                                if (player < 0 || player >= MaxPlayers || state.Total < 0 || state.Pennant < 0 ||
                                    state.Plain < 0 || (version >= 6 && state.Pennant + state.Plain != state.Total) ||
                                    newCounters.ContainsKey(player))
                                    throw new InvalidDataException("Invalid or duplicate Hobilar counter.");
                                if (version == 5)
                                {
                                    // 0.8.43 stored only the total; derive both group counters from it.
                                    Func<long, HobilarCycleState> derive = HobilarStateFromTotal;
                                    state = derive != null ? derive(state.Total) : state;
                                }
                                newCounters.Add(player, state);
                            }
                        }
                    }
                    else throw new InvalidDataException("Unsupported variant save version.");

                    if (stream.Position != stream.Length) throw new InvalidDataException("Trailing variant save data.");
                    lock (gate) { units = newUnits; buildings = newBuildings; hobilarCounters = newCounters; }
                }
                catch (EndOfStreamException error)
                {
                    throw new InvalidDataException("Truncated variant save data.", error);
                }
            }
        }

        private static void ValidateVariantKey(string key)
        {
            if (!IsValidVariantKey(key)) throw new ArgumentException("Invalid variant key.", nameof(key));
        }

        private static bool IsValidVariantKey(string key)
        {
            if (string.IsNullOrEmpty(key) || key.Length > MaxVariantKeyBytes) return false;
            // Stable, case-sensitive namespace:name keys with no whitespace or control characters.
            int separator = key.IndexOf(':');
            if (separator <= 0 || separator >= key.Length - 1 || key.IndexOf(':', separator + 1) >= 0)
                return false;
            for (int i = 0; i < key.Length; i++)
            {
                if (i == separator) continue;
                char c = key[i];
                if (!((c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') ||
                      (i != 0 && i != separator + 1 && (c == '-' || c == '_' || c == '.')))) return false;
            }
            return true;
        }

        private static void WriteIds(BinaryWriter writer, HashSet<int> ids)
        {
            writer.Write(ids.Count);
            foreach (int id in ids.OrderBy(x => x)) writer.Write(id);
        }
        private static HashSet<int> ReadIds(BinaryReader reader, int max)
        {
            int count = reader.ReadInt32();
            if (count < 0 || count > max) throw new InvalidDataException("Invalid variant identity count.");
            var ids = new HashSet<int>();
            for (int i = 0; i < count; i++)
            {
                int id = reader.ReadInt32();
                if (id <= 0 || !ids.Add(id)) throw new InvalidDataException("Invalid or duplicate variant identity.");
            }
            return ids;
        }
    }
}
