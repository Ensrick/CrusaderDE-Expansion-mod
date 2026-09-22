using BepInEx.Logging;
using R3;
using SHCDESE.API;
using SHCDESE.EventAPI;
using SHCDESE.Interop;
using SHCDESE.Interop.Enums;
using System;
using System.Collections.Generic;
using System.Reflection;

namespace RangerPrototype
{
    public sealed class RangerMeleeRecoveryMetrics
    {
        public uint GlobalId, LastAlternateStartClock, LastAlternateEndClock;
        public int CompletedAlternates, LastAlternateTotalUpdates, LastAlternateRecoveryUpdates;
        public int RecoveryDamageIntervals, RecoveryDamageMin, RecoveryDamageMax;
        public int BaselineDamageIntervals, BaselineDamageMin, BaselineDamageMax;
        public int OrdinaryDamageIntervals, OrdinaryDamageMin, OrdinaryDamageMax;
        public uint OrdinaryControlGlobal;
    }

    /// <summary>
    /// Extends only the exact Ranger's alternate unit-melee recovery. Native damage195170
    /// runs before the Archer FSM every update, independently of these animation clocks.
    /// The first16 updates stay native; the two recovery phases last16 updates each.
    /// No attack counters, target, health, AI state, position or type tables are written.
    /// </summary>
    public sealed unsafe class RangerMeleeRecoveryRuntime : IDisposable
    {
        public const int StockDelay = 3, ExtendedDelay = 15;
        private readonly ManualLogSource log;
        private readonly NativeRangerRecruitment recruitment;
        private readonly Func<int, bool> isRanger;
        private readonly Func<bool> canMutate;
        private readonly bool collectDiagnostics;
        private readonly object engineLock;
        // Native slots bound storage; every access additionally verifies the global identity.
        private readonly Dictionary<int, Record> records = new Dictionary<int, Record>();
        private readonly Dictionary<int, DamageRecord> ordinary = new Dictionary<int, DamageRecord>();
        private IDisposable damageSubscription;
        private bool disposed;

        private sealed class Intervals
        {
            internal int Count, Min = int.MaxValue, Max;
            internal void Add(uint interval) { if (interval == 0 || interval > int.MaxValue) return;
                Count++; Min = Math.Min(Min, (int)interval); Max = Math.Max(Max, (int)interval); }
        }
        private sealed class DamageRecord
        {
            internal uint Global, Target, LastClock;
            internal bool HasClock;
            internal readonly Intervals Values = new Intervals();
        }
        private sealed class Record
        {
            internal uint Global, Target, StartClock, RecoveryClock, LastClock;
            internal bool OwnsDelay, TrackingCycle, SawRecovery;
            internal int Variant = -1, Counter = -1;
            internal uint DamageTarget, LastDamageClock;
            internal bool HasDamageClock, LastDamageRecovery;
            internal readonly Intervals RecoveryDamage = new Intervals(), BaselineDamage = new Intervals();
            internal readonly RangerMeleeRecoveryMetrics Metrics = new RangerMeleeRecoveryMetrics();
        }

        public RangerMeleeRecoveryRuntime(ManualLogSource log, NativeRangerRecruitment recruitment,
            Func<int, bool> isRanger, Func<bool> canMutate, bool collectDiagnostics = false)
        {
            this.log = log ?? throw new ArgumentNullException(nameof(log));
            this.recruitment = recruitment ?? throw new ArgumentNullException(nameof(recruitment));
            this.isRanger = isRanger ?? throw new ArgumentNullException(nameof(isRanger));
            this.canMutate = canMutate ?? throw new ArgumentNullException(nameof(canMutate));
            this.collectDiagnostics = collectDiagnostics;
            engineLock = typeof(EngineInterface).GetField("threadLock", BindingFlags.Static | BindingFlags.NonPublic).GetValue(null);
            // Subscriptions do not query map state during Plugin.Initialize.
            recruitment.ArcherStateExecuted += AfterArcherState;
            if (collectDiagnostics)
                damageSubscription = UnitR3EventHooks.OnUnitTakeMeleeDamage.Observable.Subscribe(args =>
                {
                    if (args.Phase == EventHookPhase.Pre && args.Damage < 1000000)
                        ObserveDamage(args.AttackingUnitId, args.DamagedUnitId);
                });
            log.LogInfo("Ranger alternate recovery enabled: native16-update lead-in +32-update recovery; original damage path remains independent.");
        }

        private void AfterArcherState(int id)
        {
            if (id <= 0 || disposed || !canMutate() || GameNetworkAPI.IsMultiplayerGame()) return;
            lock (engineLock)
            {
                if (!GameUnitManagerAPI.Instance.TryGetUnitById(id, out GameUnit* unit) || unit == null || unit->r_GlobalId == 0) return;
                if (!isRanger(id))
                {
                    if (records.TryGetValue(id, out Record former)) Restore(unit, former);
                    records.Remove(id);
                    if (collectDiagnostics && ordinary.TryGetValue(id, out DamageRecord control) &&
                        (unit->r_GlobalId != control.Global || unit->r_AIState != 106)) control.HasClock = false;
                    return;
                }
                if (!records.TryGetValue(id, out Record record) || record.Global != unit->r_GlobalId)
                    records[id] = record = new Record { Global = unit->r_GlobalId };
                byte* p = (byte*)unit;
                int variant = *(ushort*)(p + 0x37C), counter = checked((int)unit->r_AnimationTimer);
                bool fighting = unit->r_UnitChimp == eChimps.CHIMP_TYPE_ARCHER && unit->r_AliveState == AliveState.IsAlive &&
                    unit->r_CurrentHealth > 0 && unit->r_AIState == 106;
                bool extended = fighting && variant == 1 && (counter == 4 || counter == 5);
                int delay = *(int*)(p + 0x40);
                if (extended && (delay == StockDelay || delay == ExtendedDelay))
                {
                    *(int*)(p + 0x40) = ExtendedDelay;
                    record.OwnsDelay = true;
                }
                else Restore(unit, record);
                if (collectDiagnostics) ObserveCycle(unit, record, fighting, variant, counter);
            }
        }

        private static void Restore(GameUnit* unit, Record record)
        {
            // Native death writes delay2 and resets its clocks. Never overwrite that,
            // a reused slot, or any other native state-specific delay.
            if (record.OwnsDelay && unit->r_GlobalId == record.Global && *(int*)((byte*)unit + 0x40) == ExtendedDelay)
                *(int*)((byte*)unit + 0x40) = StockDelay;
            record.OwnsDelay = false;
        }

        private void ObserveCycle(GameUnit* unit, Record record, bool fighting, int variant, int counter)
        {
            uint clock = *(uint*)((byte*)unit + 0x3C);
            if (!fighting || unit->r_AttackingUnitId <= 0)
            {
                // Idle/walking Rangers have no target. Avoid an API lookup for the
                // native zero sentinel on every simulation update.
                record.TrackingCycle = false; record.HasDamageClock = false;
                record.Target = 0; record.LastClock = clock; record.Variant = variant; record.Counter = counter;
                return;
            }
            uint target = 0;
            if (GameUnitManagerAPI.Instance.TryGetUnitById(unit->r_AttackingUnitId, out GameUnit* victim) && victim != null)
                target = victim->r_GlobalId;
            bool continuous = fighting && target != 0 && target == record.Target && clock >= record.LastClock;
            if (record.TrackingCycle && continuous && variant != record.Variant && counter == 0)
            {
                if (record.Variant == 1 && record.Counter == 5 && record.SawRecovery)
                {
                    var metrics = record.Metrics;
                    metrics.CompletedAlternates++;
                    metrics.LastAlternateStartClock = record.StartClock;
                    metrics.LastAlternateEndClock = clock;
                    metrics.LastAlternateTotalUpdates = checked((int)(clock - record.StartClock));
                    metrics.LastAlternateRecoveryUpdates = checked((int)(clock - record.RecoveryClock));
                    log.LogInfo("RANGER_RECOVERY_CYCLE global=" + record.Global + ", total=" + metrics.LastAlternateTotalUpdates +
                        ", recovery=" + metrics.LastAlternateRecoveryUpdates + ", clocks=" + record.StartClock + ".." + clock);
                }
                record.TrackingCycle = false;
            }
            if (!continuous || (!fighting) || (variant == record.Variant && counter < record.Counter))
                record.TrackingCycle = false;
            // A real transition to counter0 is a cycle start. Do not infer a start
            // from attaching midway through an already-running phase.
            if (fighting && target != 0 && counter == 0 && (variant != record.Variant || !continuous))
            {
                record.TrackingCycle = true; record.StartClock = clock; record.SawRecovery = false;
            }
            if (record.TrackingCycle && variant == 1 && counter == 4 && !record.SawRecovery)
            { record.SawRecovery = true; record.RecoveryClock = clock; }
            if (!fighting || target != record.Target) record.HasDamageClock = false;
            record.Target = target; record.LastClock = clock; record.Variant = variant; record.Counter = counter;
        }

        private void ObserveDamage(int attackerId, int victimId)
        {
            if (attackerId <= 0 || victimId <= 0 || disposed || !canMutate() || GameNetworkAPI.IsMultiplayerGame()) return;
            lock (engineLock)
            {
                var api = GameUnitManagerAPI.Instance;
                if (!api.TryGetUnitById(attackerId, out GameUnit* attacker) || attacker == null ||
                    attacker->r_GlobalId == 0 || attacker->r_UnitChimp != eChimps.CHIMP_TYPE_ARCHER ||
                    attacker->r_AIState != 106 || attacker->r_AttackingUnitId != victimId ||
                    !api.TryGetUnitById(victimId, out GameUnit* victim) || victim == null || victim->r_CurrentHealth == 0) return;
                uint clock = *(uint*)((byte*)attacker + 0x3C), target = victim->r_GlobalId;
                if (isRanger(attackerId))
                {
                    if (!records.TryGetValue(attackerId, out Record r) || r.Global != attacker->r_GlobalId) return;
                    bool recovery = *(ushort*)((byte*)attacker + 0x37C) == 1 &&
                        (attacker->r_AnimationTimer == 4 || attacker->r_AnimationTimer == 5) &&
                        *(int*)((byte*)attacker + 0x40) == ExtendedDelay;
                    if (r.HasDamageClock && r.DamageTarget == target && clock >= r.LastDamageClock && recovery == r.LastDamageRecovery)
                        (recovery ? r.RecoveryDamage : r.BaselineDamage).Add(clock - r.LastDamageClock);
                    r.HasDamageClock = true; r.DamageTarget = target; r.LastDamageClock = clock; r.LastDamageRecovery = recovery;
                }
                else
                {
                    if (!ordinary.TryGetValue(attackerId, out DamageRecord r) || r.Global != attacker->r_GlobalId)
                        ordinary[attackerId] = r = new DamageRecord { Global = attacker->r_GlobalId };
                    if (r.HasClock && r.Target == target && clock >= r.LastClock) r.Values.Add(clock - r.LastClock);
                    r.Target = target; r.LastClock = clock; r.HasClock = true;
                }
            }
        }

        public bool TryGetMetrics(uint global, out RangerMeleeRecoveryMetrics result)
        {
            lock (engineLock)
            {
                foreach (Record r in records.Values)
                {
                    if (r.Global != global) continue;
                    DamageRecord control = null;
                    foreach (DamageRecord candidate in ordinary.Values)
                        if (control == null || candidate.Values.Count > control.Values.Count) control = candidate;
                    var m = r.Metrics;
                    result = new RangerMeleeRecoveryMetrics { GlobalId = global, CompletedAlternates = m.CompletedAlternates,
                        LastAlternateStartClock = m.LastAlternateStartClock, LastAlternateEndClock = m.LastAlternateEndClock,
                        LastAlternateTotalUpdates = m.LastAlternateTotalUpdates, LastAlternateRecoveryUpdates = m.LastAlternateRecoveryUpdates,
                        RecoveryDamageIntervals = r.RecoveryDamage.Count, RecoveryDamageMin = r.RecoveryDamage.Count == 0 ? 0 : r.RecoveryDamage.Min,
                        RecoveryDamageMax = r.RecoveryDamage.Max, BaselineDamageIntervals = r.BaselineDamage.Count,
                        BaselineDamageMin = r.BaselineDamage.Count == 0 ? 0 : r.BaselineDamage.Min, BaselineDamageMax = r.BaselineDamage.Max,
                        OrdinaryControlGlobal = control?.Global ?? 0, OrdinaryDamageIntervals = control?.Values.Count ?? 0,
                        OrdinaryDamageMin = control == null || control.Values.Count == 0 ? 0 : control.Values.Min,
                        OrdinaryDamageMax = control?.Values.Max ?? 0 };
                    return true;
                }
            }
            result = null; return false;
        }

        /// <summary>Call with identity-map cleanup on unload; never touch an unloaded native unit.</summary>
        public void Reset() { lock (engineLock) { records.Clear(); ordinary.Clear(); } }
        public void Dispose()
        {
            if (disposed) return;
            recruitment.ArcherStateExecuted -= AfterArcherState;
            damageSubscription?.Dispose();
            lock (engineLock)
            {
                if (canMutate() && !GameNetworkAPI.IsMultiplayerGame())
                    foreach (var pair in records)
                        if (pair.Key > 0 && GameUnitManagerAPI.Instance.TryGetUnitById(pair.Key, out GameUnit* unit) && unit != null) Restore(unit, pair.Value);
                records.Clear(); ordinary.Clear(); disposed = true;
            }
        }
    }
}
