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
        /// <summary>BAL-02: exact-shooter arrow multipliers and incoming projectile scaling.</summary>
        public RangerRangedDamageRuntime RangedDamage { get; }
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
                RangedDamage = new RangerRangedDamageRuntime(log, isRanger, canMutate);
                ModSaveDataAPI.Instance.RegisterModDataHandler(saveKey,
                    context => Save(), (bytes, context) => Load(bytes),
                    () => { lock (engineLock) records.Clear(); RangedDamage.Reset(); });
                GameTimeManagerAPI.Instance.OnTick += OnTick;
            }
            catch { RangedDamage?.Dispose(); MeleeDamage.Dispose(); throw; }
            log.LogInfo($"Ranger per-unit balance enabled: HP x{(double)RangerBalancePolicy.HealthNumerator / RangerBalancePolicy.HealthDenominator} once, " +
                $"live {RangerBalancePolicy.MeleeDamageSource} outgoing melee, arrows x{RangerBalancePolicy.ArrowDamageMultiplier} (heavy x{RangerBalancePolicy.ArrowHeavyArmourMultiplier}), " +
                $"incoming missile x{RangerBalancePolicy.IncomingMissileMultiplier} / melee x{RangerBalancePolicy.IncomingMeleeMultiplier} of an Archer's, " +
                $"speed {RangerBalancePolicy.Speed} on the native 0-6 scale (lower is faster); no Archer table changes.");
        }

        private bool loggedSpeedTable;

        /// <summary>
        /// BAL-01. Logs every unit type's real default speed once, so "what is the fastest ground
        /// unit" is a logged fact rather than a recollection. Types without speed data throw
        /// IndexOutOfRangeException from SE, exactly as the Tweaker's SpeedProperty handles them.
        /// </summary>
        private void LogSpeedTable()
        {
            if (loggedSpeedTable) return;
            loggedSpeedTable = true;
            var byValue = new SortedDictionary<int, List<string>>();
            foreach (eChimps chimp in Enum.GetValues(typeof(eChimps)))
            {
                if (chimp == eChimps.CHIMP_TYPE_NULL) continue;
                try
                {
                    int value = GameUnitManagerAPI.Instance.GetDefaultSpeed(chimp);
                    if (!byValue.TryGetValue(value, out List<string> names)) byValue[value] = names = new List<string>();
                    names.Add(chimp.ToString().Replace("CHIMP_TYPE_", ""));
                }
                catch (IndexOutOfRangeException) { }
                catch (Exception) { }
            }
            foreach (var pair in byValue)
                log.LogInfo($"RANGER_SPEED_TABLE speed={pair.Key}: {string.Join(", ", pair.Value)}");
            log.LogInfo($"RANGER_SPEED_TABLE archer={GameUnitManagerAPI.Instance.GetDefaultSpeed(eChimps.CHIMP_TYPE_ARCHER)}, " +
                $"ranger={RangerBalancePolicy.Speed} (lower is faster).");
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
                if (!loggedSpeedTable) { try { LogSpeedTable(); } catch (Exception error) { loggedSpeedTable = true; log.LogWarning("Speed table unavailable: " + error.Message); } }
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
                if (unit.r_CurrentSpeed == record.AppliedSpeed && record.Extra != 0)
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
            // BAL-01. The speed value IS the per-step delay: interval = speed + terrain + bonus + 1,
            // so moving the unit from the carrier's default to the configured value on the same
            // 0..6 scale is a signed integer offset on every step. Negative is legal - it makes the
            // Ranger faster than an Archer - and is clamped so active speed never goes below 0.
            // Terrain, running and path delays keep their native contribution untouched.
            int target = Math.Max(0, Math.Min(6, RangerBalancePolicy.Speed));
            int requested = target - baseSpeed;
            int active = Math.Max(0, nativeActive + requested);
            int extra = active - nativeActive;   // what was actually applied, after the clamp
            record.Credit = 0;                   // retained in the save format; no longer used
            unit.r_CurrentSpeed = (ushort)Math.Max(0, Math.Min(32767, baseSpeed + extra));
            unit.r_CurrentSpeed2 = (ushort)Math.Min(32767, active);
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
                        r.Credit < 0 || r.Credit >= 100 || r.Extra < -32767 || r.Extra > 32767 ||
                        r.BaseSpeed < 0 || r.BaseSpeed > 32767 || r.AppliedSpeed < 0 || r.AppliedSpeed > 32767 || loaded.ContainsKey(r.GlobalId))
                        throw new InvalidDataException("Invalid Ranger balance record.");
                    // Residual credit from a pre-BAL-01 save (the old fractional model) is discarded;
                    // the integer speed offset is recomputed on the unit's next movement step.
                    r.Credit = 0;
                    loaded.Add(r.GlobalId, r);
                }
                if (stream.Position != stream.Length) throw new InvalidDataException("Trailing Ranger balance data.");
            }
            lock (engineLock) { records.Clear(); foreach (var item in loaded) records.Add(item.Key, item.Value); }
            RangedDamage.Reset(); // in-flight arrows from before the load are not attributed
            log.LogInfo($"Loaded {loaded.Count} Ranger balance records without reapplying health.");
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            GameTimeManagerAPI.Instance.OnTick -= OnTick;
            RangedDamage.Dispose();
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
