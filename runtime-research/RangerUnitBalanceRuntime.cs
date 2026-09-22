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
    public sealed class RangerBalanceMetrics
    {
        public int GlobalId, HealthBeforeApplication, HealthAfterApplication;
        public uint CurrentHealth, MaxHealth;
        public int BaseSpeed, AppliedSpeed;
        public long CompletedMovementIntervals, ExpectedBaseUpdates, AddedDelayUpdates, ObservedMovementUpdates;
        public double MeasuredBaseSpeedRatio => ObservedMovementUpdates > 0
            ? (double)ExpectedBaseUpdates / ObservedMovementUpdates : 0;
    }

    /// <summary>Per-instance balance only. Never changes the Archer's native type tables.</summary>
    public sealed unsafe class RangerUnitBalanceRuntime : IDisposable
    {
        private const int Magic = 0x52424C31, Version = 1;
        private readonly ManualLogSource log;
        private readonly Func<int, bool> isRanger;
        private readonly Func<bool> canMutate;
        private readonly object engineLock;
        private readonly string saveKey;
        private readonly Dictionary<uint, Record> records = new Dictionary<uint, Record>();
        public RangerMeleeDamageRuntime MeleeDamage { get; }
        private bool disposed;

        public RangerUnitBalanceRuntime(ManualLogSource log, Func<int, bool> isRanger,
            Func<bool> canMutate, string saveKey)
        {
            this.log = log;
            this.isRanger = isRanger;
            this.canMutate = canMutate;
            this.saveKey = saveKey;
            engineLock = typeof(global::EngineInterface).GetField("threadLock", BindingFlags.Static | BindingFlags.NonPublic).GetValue(null);
            MeleeDamage = new RangerMeleeDamageRuntime(log, isRanger, canMutate);
            try
            {
                ModSaveDataAPI.Instance.RegisterModDataHandler(saveKey,
                    context => Save(), (bytes, context) => Load(bytes), () => { lock (engineLock) records.Clear(); });
                GameTimeManagerAPI.Instance.OnTick += OnTick;
            }
            catch { MeleeDamage.Dispose(); throw; }
            log.LogInfo($"Ranger per-unit balance enabled: HP x{(double)RangerBalancePolicy.HealthNumerator / RangerBalancePolicy.HealthDenominator} once, " +
                $"live {RangerBalancePolicy.MeleeDamageSource} outgoing melee, unchanged projectiles, fractional movement target{RangerBalancePolicy.MovementPercent}%; no Archer table changes.");
        }

        private bool Enabled => !disposed && canMutate() && !GameNetworkAPI.IsMultiplayerGame();

        private void OnTick(int tick)
        {
            if (!Enabled) return;
            lock (engineLock)
            {
                Span<GameUnit> units = GameUnitManagerAPI.Instance.GetUnitsAsSpan();
                HashSet<uint> seen = (tick & 255) == 0 ? new HashSet<uint>() : null;
                ushort baseSpeed = GameUnitManagerAPI.Instance.GetDefaultSpeed(eChimps.CHIMP_TYPE_ARCHER);
                for (int index = 0; index < units.Length; index++)
                {
                    int id = index + 1; // Native IDs are one-based; GetUnitsAsSpan is zero-based.
                    ref GameUnit unit = ref units[index];
                    if (unit.r_AliveState == 0 || unit.r_GlobalId == 0 ||
                        unit.r_UnitChimp != eChimps.CHIMP_TYPE_ARCHER || !isRanger(id)) continue;
                    seen?.Add(unit.r_GlobalId);
                    if (!records.TryGetValue(unit.r_GlobalId, out Record record))
                    {
                        // A saved native Ranger already contains its modified HP. Persisting this
                        // record, separately from the identity payload, prevents reapplication.
                        if (unit.r_MaxHealth == 0) continue;
                        uint originalMax = unit.r_MaxHealth;
                        uint maximum = (uint)Math.Max(1, Math.Min(int.MaxValue,
                            (long)originalMax * RangerBalancePolicy.HealthNumerator / RangerBalancePolicy.HealthDenominator));
                        uint health = (uint)Math.Min(maximum, (ulong)unit.r_CurrentHealth * maximum / originalMax);
                        unit.r_MaxHealth = maximum;
                        unit.r_CurrentHealth = health; // Preserve wounds; never refill on tagging.
                        record = new Record { GlobalId = unit.r_GlobalId, UnitId = id,
                            HealthBefore = (int)originalMax, HealthAfter = (int)maximum,
                            LastMarker = unit.r_AliveTicks1, BaseSpeed = baseSpeed, AppliedSpeed = baseSpeed };
                        records.Add(unit.r_GlobalId, record);
                        log.LogInfo($"Ranger balance applied once: unit={id}, global={unit.r_GlobalId}, maxHP={originalMax}->{maximum}, currentHP={health}.");
                    }
                    record.UnitId = id;
                    ApplyMovement(ref unit, record, baseSpeed);
                }
                if (seen != null)
                    foreach (uint id in records.Keys.Where(id => !seen.Contains(id)).ToArray()) records.Remove(id);
            }
        }

        private static bool IsMoving(ref GameUnit unit)
        {
            // Native1855A0 performs movement only for path states2/4. The Archer's
            // supported movement FSM states are2,101,105,123,124,125; combat/rest
            // states are excluded, including their animation timers and attack bonus.
            if (unit.r_PathPlanStateBitFlags != 2 && unit.r_PathPlanStateBitFlags != 4) return false;
            int state = unit.r_AIState;
            return state == 2 || state == 101 || state == 105 || state == 123 || state == 124 || state == 125;
        }

        private static void ApplyMovement(ref GameUnit unit, Record record, ushort baseSpeed)
        {
            record.BaseSpeed = baseSpeed;
            if (!IsMoving(ref unit))
            {
                if (unit.r_CurrentSpeed == record.AppliedSpeed && record.Extra > 0)
                {
                    unit.r_CurrentSpeed = baseSpeed;
                    // Remove only the delay this helper supplied, preserving native terrain
                    // additions. No combat timing field or position is changed.
                    unit.r_CurrentSpeed2 = (ushort)Math.Max(0, (int)unit.r_CurrentSpeed2 - record.Extra);
                }
                record.Active = false;
                record.Extra = 0;
                record.AppliedSpeed = baseSpeed;
                record.LastMarker = unit.r_AliveTicks1;
                return;
            }
            uint marker = unit.r_AliveTicks1; // manager+9A8: last actual movement-attempt clock.
            if (record.Active && marker == record.LastMarker) return;
            if (record.Active)
            {
                uint elapsed = unchecked(marker - record.LastMarker);
                // Ignore reset/teleport boundaries; retain only completed native intervals.
                if (elapsed > 0 && elapsed < 10000)
                {
                    record.Completed++;
                    record.BaseUpdates += record.LastBaseInterval;
                    record.ExtraUpdates += record.Extra;
                    record.ObservedUpdates += elapsed;
                }
            }
            //19B260 recalculates active speed using the unit base plus terrain. Preserve
            // that native difference and add our selected integer delay only to this unit.
            int nativeActive = Math.Max(0, (int)unit.r_CurrentSpeed2 - (int)unit.r_CurrentSpeed + baseSpeed);
            int interval = Math.Max(1, nativeActive + unchecked((short)unit.r_SpeedBonus) +
                unchecked((short)unit.r_PathPlanRelated1) + 1);
            record.Credit += interval * (100 - RangerBalancePolicy.MovementPercent);
            int extra = record.Credit / RangerBalancePolicy.MovementPercent;
            record.Credit %= RangerBalancePolicy.MovementPercent;
            // Typical flat walking selects+1 on2of9steps (base interval2), exactly
            //90% average throughput. Running/terrain retain their native interval.
            unit.r_CurrentSpeed = (ushort)Math.Min(32767, baseSpeed + extra);
            unit.r_CurrentSpeed2 = (ushort)Math.Min(32767, nativeActive + extra);
            record.LastMarker = marker;
            record.LastBaseInterval = interval;
            record.Extra = extra;
            record.AppliedSpeed = unit.r_CurrentSpeed;
            record.Active = true;
        }

        public bool TryGetMetrics(int globalId, out RangerBalanceMetrics metrics)
        {
            lock (engineLock)
            {
                metrics = null;
                if (!records.TryGetValue((uint)globalId, out Record r) ||
                    !GameUnitManagerAPI.Instance.TryGetUnitById(r.UnitId, out GameUnit* unit) || unit == null ||
                    unit->r_GlobalId != globalId) return false;
                metrics = new RangerBalanceMetrics { GlobalId = globalId, HealthBeforeApplication = r.HealthBefore,
                    HealthAfterApplication = r.HealthAfter, CurrentHealth = unit->r_CurrentHealth, MaxHealth = unit->r_MaxHealth,
                    BaseSpeed = r.BaseSpeed, AppliedSpeed = unit->r_CurrentSpeed, CompletedMovementIntervals = r.Completed,
                    ExpectedBaseUpdates = r.BaseUpdates, AddedDelayUpdates = r.ExtraUpdates, ObservedMovementUpdates = r.ObservedUpdates };
                return true;
            }
        }

        private byte[] Save()
        {
            lock (engineLock)
            using (var stream = new MemoryStream())
            using (var writer = new BinaryWriter(stream))
            {
                writer.Write(Magic); writer.Write(Version); writer.Write(records.Count);
                foreach (Record r in records.Values.OrderBy(r => r.GlobalId))
                {
                    writer.Write(r.GlobalId); writer.Write(r.UnitId); writer.Write(r.HealthBefore); writer.Write(r.HealthAfter);
                    writer.Write(r.LastMarker); writer.Write(r.Credit); writer.Write(r.Extra); writer.Write(r.BaseSpeed);
                    writer.Write(r.AppliedSpeed); writer.Write(r.Active); writer.Write(r.LastBaseInterval);
                    writer.Write(r.Completed); writer.Write(r.BaseUpdates); writer.Write(r.ExtraUpdates); writer.Write(r.ObservedUpdates);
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
                if (reader.ReadInt32() != Magic || reader.ReadInt32() != Version) throw new InvalidDataException("Unsupported Ranger balance payload.");
                int count = reader.ReadInt32();
                if (count < 0 || count > 100000) throw new InvalidDataException("Invalid Ranger balance record count.");
                for (int i = 0; i < count; i++)
                {
                    var r = new Record { GlobalId = reader.ReadUInt32(), UnitId = reader.ReadInt32(), HealthBefore = reader.ReadInt32(),
                        HealthAfter = reader.ReadInt32(), LastMarker = reader.ReadUInt32(), Credit = reader.ReadInt32(),
                        Extra = reader.ReadInt32(), BaseSpeed = reader.ReadInt32(), AppliedSpeed = reader.ReadInt32(),
                        Active = reader.ReadBoolean(), LastBaseInterval = reader.ReadInt32(), Completed = reader.ReadInt64(),
                        BaseUpdates = reader.ReadInt64(), ExtraUpdates = reader.ReadInt64(), ObservedUpdates = reader.ReadInt64() };
                    if (r.GlobalId == 0 || r.UnitId <= 0 || r.UnitId >= 10000 || r.HealthBefore <= 0 || r.HealthAfter <= 0 ||
                        r.Credit < 0 || r.Credit >= 100 || r.Extra < 0 || r.Extra > 32767 ||
                        r.BaseSpeed < 0 || r.BaseSpeed > 32767 || r.AppliedSpeed < 0 || r.AppliedSpeed > 32767 || loaded.ContainsKey(r.GlobalId))
                        throw new InvalidDataException("Invalid Ranger balance record.");
                    // Saved residual credit may come from a different startup movement setting.
                    r.Credit %= RangerBalancePolicy.MovementPercent;
                    loaded.Add(r.GlobalId, r);
                }
                if (stream.Position != stream.Length) throw new InvalidDataException("Trailing Ranger balance data.");
            }
            lock (engineLock) { records.Clear(); foreach (var item in loaded) records.Add(item.Key, item.Value); }
            log.LogInfo($"Loaded {loaded.Count} Ranger balance records without reapplying health.");
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            GameTimeManagerAPI.Instance.OnTick -= OnTick;
            MeleeDamage.Dispose();
            ModSaveDataAPI.Instance.UnregisterModDataHandler(saveKey);
        }

        private sealed class Record
        {
            public uint GlobalId, LastMarker;
            public int UnitId, HealthBefore, HealthAfter, Credit, Extra, BaseSpeed, AppliedSpeed, LastBaseInterval;
            public bool Active;
            public long Completed, BaseUpdates, ExtraUpdates, ObservedUpdates;
        }
    }
}
