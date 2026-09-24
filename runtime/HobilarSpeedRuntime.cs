using BepInEx.Logging;
using SHCDESE.API;
using SHCDESE.Interop;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;

namespace RangerPrototype
{
    /// <summary>
    /// UNIT-05o. Makes an exact-ID Hobilar move a little faster than an ordinary Knight, per unit,
    /// without touching the Knight's native type tables.
    ///
    /// Native facts (installed CrusaderDE.dll, decompiled/disassembled offline):
    /// * Unit loop 0x182B00: a movement attempt fires when clock(+9AC) - marker(+9A8) exceeds
    ///   active speed(+9A2) + run bonus(+916) + path delay(+74C); it then calls 0x1855A0.
    /// * 0x1855A0 advances (+916) + (+A2A) + 1 sub-tile steps per attempt (loop over param_3).
    /// * 0x19B260 recomputes +9A2 from the base tier +9A4 plus terrain after every attempt.
    /// * The Knight's speed comes from its FSM 0x1493E0 as well as the tier: in its run branch
    ///   (0x1496A9..0x1496BA) it writes +916 = 2 every update, versus the Archer's 1 (0x13FD0A).
    ///   On flat ground a Knight therefore takes 3 steps per 1+2+0+1 = 4 updates (0.75/update);
    ///   a running Archer 2 per 3 (0.667). Tier 0 would give the Knight 3 per 3 = +33%.
    /// Because the FSM rewrites +916 every update, the managed tick cannot hold it. This helper
    /// instead removes one update from the Hobilar's active speed +9A2 on a fraction of attempts
    /// (never below 0), which 0x19B260 restores natively after the next attempt. Credit per
    /// attempt = interval x (1 - 100/percent), so the average interval is interval/percent.
    /// </summary>
    public sealed unsafe class HobilarSpeedRuntime : IDisposable
    {
        public const int DefaultPercent = 120;          // BAL-03 (author, 2026-09-23: "about 20% faster")
        public const int PreviousDefaultPercent = 112;  // UNIT-05o
        public const int MinimumPercent = 100, MaximumPercent = 133;
        private readonly ManualLogSource log;
        private readonly Func<int, bool> isHobilar;
        private readonly Func<bool> canMutate;
        private readonly object engineLock;
        private readonly double reductionFraction;
        private readonly Dictionary<uint, Record> records = new Dictionary<uint, Record>();
        private bool disposed;
        private int nextSummaryTick;

        public int Percent { get; }

        public HobilarSpeedRuntime(ManualLogSource log, Func<int, bool> isHobilar, Func<bool> canMutate, int percent)
        {
            this.log = log;
            this.isHobilar = isHobilar;
            this.canMutate = canMutate;
            Percent = Math.Max(MinimumPercent, Math.Min(MaximumPercent, percent));
            if (Percent != percent)
                log.LogWarning($"Hobilar [Hobilar] SpeedPercentOfKnight={percent} is outside {MinimumPercent}-{MaximumPercent}; using {Percent}.");
            reductionFraction = 1.0 - 100.0 / Percent;
            engineLock = typeof(global::EngineInterface).GetField("threadLock", BindingFlags.Static | BindingFlags.NonPublic).GetValue(null);
            GameTimeManagerAPI.Instance.OnTick += OnTick;
            log.LogInfo($"Hobilar per-unit speed enabled: {Percent}% of an ordinary Knight (exact Hobilar IDs only; " +
                "ordinary Knights and the Knight type tables are untouched).");
        }

        public void Reset()
        {
            lock (engineLock) { records.Clear(); motion.Clear(); nextSummaryTick = 0; ResetWindow(); }
        }

        // UNIT-05o reopen: read-only motion evidence. Each native sub-step moves +70E/+710
        // (r_CurrentWorldPositionX/Y) by one on x and/or y (0x1855A0 direction switch), so
        // max(|dx|,|dy|) per tick counts sub-steps; +9AC (r_AliveTicks2) is the unit clock
        // that the step gate in 0x182B00 compares against. Ordinary Knights are only read.
        private readonly Dictionary<uint, Motion> motion = new Dictionary<uint, Motion>();
        private long hobilarSteps, hobilarUpdates, knightSteps, knightUpdates;
        private readonly HashSet<uint> hobilarMovers = new HashSet<uint>(), knightMovers = new HashSet<uint>();
        private void ResetWindow()
        {
            hobilarSteps = hobilarUpdates = knightSteps = knightUpdates = 0;
            hobilarMovers.Clear(); knightMovers.Clear();
        }

        private void Measure(ref GameUnit unit, bool hobilar)
        {
            uint global = unit.r_GlobalId;
            bool moving = IsMoving(ref unit);
            if (!motion.TryGetValue(global, out Motion m))
            {
                motion.Add(global, new Motion { X = unit.r_CurrentWorldPositionX, Y = unit.r_CurrentWorldPositionY,
                    Clock = unit.r_AliveTicks2, Moving = moving });
                return;
            }
            uint elapsed = unchecked(unit.r_AliveTicks2 - m.Clock);
            int dx = Math.Abs(unit.r_CurrentWorldPositionX - m.X), dy = Math.Abs(unit.r_CurrentWorldPositionY - m.Y);
            int steps = Math.Max(dx, dy);
            // Count only ticks that started and ended in a native moving path state; reject
            // teleports, clock resets and load boundaries.
            if (moving && m.Moving && elapsed > 0 && elapsed < 64 && steps <= 8 * (int)elapsed)
            {
                if (hobilar) { hobilarSteps += steps; hobilarUpdates += elapsed; hobilarMovers.Add(global); }
                else { knightSteps += steps; knightUpdates += elapsed; knightMovers.Add(global); }
            }
            m.X = unit.r_CurrentWorldPositionX; m.Y = unit.r_CurrentWorldPositionY; m.Clock = unit.r_AliveTicks2; m.Moving = moving;
        }

        private sealed class Motion
        {
            public ushort X, Y;
            public uint Clock;
            public bool Moving;
        }

        private bool Enabled => !disposed && Percent > 100 && canMutate() && !GameNetworkAPI.IsMultiplayerGame();

        private static bool IsMoving(ref GameUnit unit) =>
            // 0x1855A0 steps only for path states 2 and 4 (+74E).
            unit.r_PathPlanStateBitFlags == 2 || unit.r_PathPlanStateBitFlags == 4;

        private void OnTick(int tick)
        {
            if (!Enabled) return;
            lock (engineLock)
            {
                Span<GameUnit> units = GameUnitManagerAPI.Instance.GetUnitsAsSpan();
                HashSet<uint> seen = (tick & 255) == 0 ? new HashSet<uint>() : null;
                for (int index = 0; index < units.Length; index++)
                {
                    ref GameUnit unit = ref units[index];
                    if (unit.r_AliveState == 0 || unit.r_GlobalId == 0 || unit.r_UnitChimp != eChimps.CHIMP_TYPE_KNIGHT) continue;
                    int id = index + 1; // Native IDs are one-based; GetUnitsAsSpan is zero-based.
                    bool hobilar = isHobilar(id);
                    seen?.Add(unit.r_GlobalId);
                    Measure(ref unit, hobilar);
                    if (!hobilar) continue;
                    if (!records.TryGetValue(unit.r_GlobalId, out Record record))
                    {
                        record = new Record { LastMarker = unit.r_AliveTicks1 };
                        records.Add(unit.r_GlobalId, record);
                        log.LogInfo($"HOBILAR_SPEED tracking unit={id} global={unit.r_GlobalId} percent={Percent}.");
                    }
                    Apply(ref unit, record);
                }
                if (seen != null)
                {
                    foreach (uint global in records.Keys.Where(g => !seen.Contains(g)).ToArray()) records.Remove(global);
                    foreach (uint global in motion.Keys.Where(g => !seen.Contains(g)).ToArray()) motion.Remove(global);
                }
                if (tick < nextSummaryTick - 8192) nextSummaryTick = 0; // tick counter restarted (new map)
                bool due = tick >= nextSummaryTick;
                if (due && hobilarUpdates >= 200)
                {
                    double h = hobilarUpdates > 0 ? (double)hobilarSteps / hobilarUpdates : 0;
                    double k = knightUpdates > 0 ? (double)knightSteps / knightUpdates : 0;
                    log.LogInfo($"HOBILAR_SPEED measure hobilar={h:0.000} steps/update ({hobilarSteps}/{hobilarUpdates}, {hobilarMovers.Count} units) " +
                        $"knight={k:0.000} steps/update ({knightSteps}/{knightUpdates}, {knightMovers.Count} units) " +
                        $"ratio={(k > 0 && h > 0 ? (h / k).ToString("0.000") : "n/a")} target={Percent / 100.0:0.00}.");
                    ResetWindow();
                }
                if (due && records.Count > 0)
                {
                    nextSummaryTick = tick + 2048;
                    long attempts = records.Values.Sum(r => r.Attempts), native = records.Values.Sum(r => r.NativeUpdates),
                        observed = records.Values.Sum(r => r.ObservedUpdates);
                    if (observed > 0)
                        log.LogInfo($"HOBILAR_SPEED units={records.Count} attempts={attempts} nativeUpdates={native} " +
                            $"observedUpdates={observed} measuredVsKnight={(double)native / observed:0.000} target={Percent / 100.0:0.00}.");
                }
            }
        }

        private void Apply(ref GameUnit unit, Record record)
        {
            if (!IsMoving(ref unit))
            {
                // Hand back an unused shortening; 0x19B260 would otherwise restore it on the next step.
                if (record.Reduced > 0 && unit.r_CurrentSpeed2 == record.AppliedActive)
                    unit.r_CurrentSpeed2 = (ushort)(unit.r_CurrentSpeed2 + record.Reduced);
                record.Reduced = 0;
                record.Active = false;
                record.LastMarker = unit.r_AliveTicks1;
                return;
            }
            uint marker = unit.r_AliveTicks1; // +9A8: clock of the last movement attempt.
            if (record.Active && marker == record.LastMarker) return;
            if (record.Active)
            {
                uint elapsed = unchecked(marker - record.LastMarker);
                if (elapsed > 0 && elapsed < 10000)
                {
                    record.Attempts++;
                    record.NativeUpdates += record.LastNativeInterval;
                    record.ObservedUpdates += elapsed;
                }
            }
            // The attempt just happened, so 0x19B260 has rewritten +9A2 natively.
            int active = unit.r_CurrentSpeed2;
            int bonus = unchecked((short)unit.r_SpeedBonus);
            int interval = active + bonus + unchecked((short)unit.r_PathPlanRelated1) + 1;
            int reduce = 0;
            if (bonus >= 0 && interval > 1)
            {
                // bonus -1 is the native rest pause (0x1855A0 takes no steps); no credit for it.
                record.Credit += interval * reductionFraction;
                reduce = Math.Min(active, Math.Min(interval - 1, (int)Math.Floor(record.Credit)));
                record.Credit -= reduce;
                if (record.Credit > 2) record.Credit = 2; // blocked terrain must not bank a sprint
            }
            if (reduce > 0) unit.r_CurrentSpeed2 = (ushort)(active - reduce);
            record.Reduced = reduce;
            record.AppliedActive = unit.r_CurrentSpeed2;
            record.LastNativeInterval = Math.Max(1, interval);
            record.LastMarker = marker;
            record.Active = true;
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            GameTimeManagerAPI.Instance.OnTick -= OnTick;
        }

        private sealed class Record
        {
            public uint LastMarker;
            public int Reduced, AppliedActive, LastNativeInterval;
            public double Credit;
            public bool Active;
            public long Attempts, NativeUpdates, ObservedUpdates;
        }
    }
}
