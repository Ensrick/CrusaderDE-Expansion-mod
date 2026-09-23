using BepInEx.Logging;
using SHCDESE.API;
using SHCDESE.Interop;
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;

namespace RangerPrototype
{
    /// <summary>
    /// Applies half of the live Knight's initialized health to exact sh2:hobilar
    /// instances. The original Knight table, including Tweaker's value, is untouched.
    /// A separate save record prevents a second application after loading a wounded unit.
    /// </summary>
    internal sealed unsafe class HobilarUnitBalanceRuntime : IDisposable
    {
        private const int Magic = 0x48424850, Version = 1;
        private readonly ManualLogSource log;
        private readonly Func<int, bool> isHobilar;
        private readonly Func<bool> canMutate;
        private readonly object engineLock;
        private readonly string saveKey;
        private readonly Dictionary<uint, Record> records = new Dictionary<uint, Record>();
        private readonly Dictionary<uint, int> firstSeenFrame = new Dictionary<uint, int>();
        private int frame;
        private bool disposed;

        internal HobilarUnitBalanceRuntime(ManualLogSource log, Func<int, bool> isHobilar,
            Func<bool> canMutate, string saveKey)
        {
            this.log = log ?? throw new ArgumentNullException(nameof(log));
            this.isHobilar = isHobilar ?? throw new ArgumentNullException(nameof(isHobilar));
            this.canMutate = canMutate ?? throw new ArgumentNullException(nameof(canMutate));
            this.saveKey = saveKey ?? throw new ArgumentNullException(nameof(saveKey));
            engineLock = typeof(EngineInterface).GetField("threadLock", BindingFlags.Static | BindingFlags.NonPublic)?.GetValue(null)
                ?? throw new MissingFieldException("EngineInterface.threadLock");
            ModSaveDataAPI.Instance.RegisterModDataHandler(saveKey,
                context => Save(), (bytes, context) => Load(bytes), () =>
                { lock (engineLock) { records.Clear(); firstSeenFrame.Clear(); } });
            log.LogInfo("Hobilar per-unit health enabled: half the live initialized Knight maximum; wounds preserved; native Knight health table unchanged.");
        }

        /// <summary>
        /// Called by Plugin's Unity Update. Tweaker applies its live health multiplier on
        /// the second Update after a native transition. Four observed frames ensure the
        /// Knight has already received that multiplier regardless of plugin Update order.
        /// </summary>
        internal void UpdateFrame()
        {
            if (disposed || !canMutate() || GameNetworkAPI.IsMultiplayerGame()) return;
            lock (engineLock)
            {
                frame++;
                Span<GameUnit> units = GameUnitManagerAPI.Instance.GetUnitsAsSpan();
                HashSet<uint> seen = (frame & 63) == 0 ? new HashSet<uint>() : null;
                for (int index = 0; index < units.Length; index++)
                {
                    ref GameUnit unit = ref units[index];
                    if (unit.r_AliveState == 0 || unit.r_GlobalId == 0 ||
                        unit.r_UnitChimp != eChimps.CHIMP_TYPE_KNIGHT || !isHobilar(index + 1)) continue;
                    seen?.Add(unit.r_GlobalId);
                    if (records.ContainsKey(unit.r_GlobalId) || unit.r_MaxHealth == 0) continue;
                    if (!firstSeenFrame.TryGetValue(unit.r_GlobalId, out int first))
                    {
                        firstSeenFrame.Add(unit.r_GlobalId, frame);
                        continue;
                    }
                    if (frame - first < 4) continue;
                    uint before = unit.r_MaxHealth;
                    uint after = HobilarCombatPolicy.HalfHealth(before);
                    uint current = HobilarCombatPolicy.PreserveWounds(unit.r_CurrentHealth, before, after);
                    unit.r_MaxHealth = after;
                    unit.r_CurrentHealth = current;
                    records.Add(unit.r_GlobalId, new Record { GlobalId = unit.r_GlobalId,
                        NativeMaximum = before, HobilarMaximum = after });
                    firstSeenFrame.Remove(unit.r_GlobalId);
                    log.LogInfo($"Hobilar health applied once: unit={index + 1}, global={unit.r_GlobalId}, " +
                        $"maxHP={before}->{after}, currentHP={current}.");
                }
                if (seen != null)
                {
                    foreach (uint global in records.Keys.Where(global => !seen.Contains(global)).ToArray())
                        records.Remove(global);
                    foreach (uint global in firstSeenFrame.Keys.Where(global => !seen.Contains(global)).ToArray())
                        firstSeenFrame.Remove(global);
                }
            }
        }

        private byte[] Save()
        {
            lock (engineLock)
            using (var stream = new MemoryStream())
            using (var writer = new BinaryWriter(stream))
            {
                writer.Write(Magic); writer.Write(Version); writer.Write(records.Count);
                foreach (Record record in records.Values.OrderBy(record => record.GlobalId))
                {
                    writer.Write(record.GlobalId);
                    writer.Write(record.NativeMaximum);
                    writer.Write(record.HobilarMaximum);
                }
                return stream.ToArray();
            }
        }

        private void Load(byte[] bytes)
        {
            var loaded = new Dictionary<uint, Record>();
            using (var stream = new MemoryStream(bytes, false))
            using (var reader = new BinaryReader(stream))
            {
                try
                {
                    if (reader.ReadInt32() != Magic || reader.ReadInt32() != Version)
                        throw new InvalidDataException("Unsupported Hobilar health payload.");
                    int count = reader.ReadInt32();
                    if (count < 0 || count > 100000)
                        throw new InvalidDataException("Invalid Hobilar health record count.");
                    for (int i = 0; i < count; i++)
                    {
                        var record = new Record { GlobalId = reader.ReadUInt32(),
                            NativeMaximum = reader.ReadUInt32(), HobilarMaximum = reader.ReadUInt32() };
                        if (record.GlobalId == 0 || record.NativeMaximum == 0 ||
                            record.HobilarMaximum != HobilarCombatPolicy.HalfHealth(record.NativeMaximum) ||
                            loaded.ContainsKey(record.GlobalId))
                            throw new InvalidDataException("Invalid Hobilar health record.");
                        loaded.Add(record.GlobalId, record);
                    }
                    if (stream.Position != stream.Length)
                        throw new InvalidDataException("Trailing Hobilar health data.");
                }
                catch (EndOfStreamException error)
                {
                    throw new InvalidDataException("Truncated Hobilar health data.", error);
                }
            }
            lock (engineLock)
            {
                records.Clear(); firstSeenFrame.Clear();
                foreach (var pair in loaded) records.Add(pair.Key, pair.Value);
            }
            log.LogInfo($"Loaded {loaded.Count} Hobilar health records without reapplying HP.");
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            ModSaveDataAPI.Instance.UnregisterModDataHandler(saveKey);
        }

        private sealed class Record
        {
            public uint GlobalId, NativeMaximum, HobilarMaximum;
        }
    }
}
