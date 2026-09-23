using BepInEx.Logging;
using R3;
using SHCDESE.API;
using SHCDESE.EventAPI;
using SHCDESE.EventAPI.Projectiles;
using SHCDESE.EventAPI.Units;
using SHCDESE.Interop;
using SHCDESE.Interop.Enums;
using System;
using System.Collections.Generic;
using System.Reflection;

namespace RangerPrototype
{
    /// <summary>
    /// BAL-02. Per-hit projectile balance keyed by the exact shooter/victim, never by type.
    ///
    /// Outgoing: an arrow is a Ranger arrow only if the projectile slot was filled by a spawn whose
    /// source unit was an exact Ranger at that moment. Native c_game_projectile_spawn (CrusaderDE.dll
    /// RVA 0x9B2B0) writes the source unit id into projectile+0xB6 (RVA 0x9B742) and returns the slot
    /// index as the projectile id (RVA 0x9BA14 `mov eax, ebx`); SE's detour publishes that id as the
    /// Post ReturnValue. Every spawn passes through the detour, so each slot's entry here is replaced
    /// or cleared on every reuse: an ordinary Archer's arrow can never inherit a Ranger's record.
    ///
    /// The multiplier is applied in SE's OnUnitTakeProjectileDamageEx Pre event, raised by the context
    /// hook at RVA 0x19307E inside c_game_unit_takedamage_projectile (RVA 0x192750). At that site RBX
    /// already holds native's final per-hit damage: the per-defender arrow table (RVA 0x322990), the
    /// owner-player modifier (call 0x180560) and native special cases. Multiplying it therefore gives
    /// exactly N times what an ordinary Archer's arrow does to the same defender. Tweaker's global
    /// ranged multiplier multiplies the same field in the same event; the two products commute, so
    /// each factor applies exactly once whichever subscriber runs first (integer rounding aside).
    ///
    /// Incoming: when the victim is an exact Ranger, IncomingMissileMultiplier scales every projectile
    /// hit relative to what an Archer would take (default 1.0 = untouched).
    /// </summary>
    public sealed unsafe class RangerRangedDamageRuntime : IDisposable
    {
        private readonly ManualLogSource log;
        private readonly Func<int, bool> isRanger;
        private readonly Func<bool> canMutate;
        private readonly object engineLock;
        private readonly bool batchDiagnostics;
        // projectile id -> (source unit id, Ranger global id) of the spawn that filled this slot.
        private readonly Dictionary<int, Shot> shots = new Dictionary<int, Shot>();
        private readonly List<IDisposable> subscriptions = new List<IDisposable>();
        private bool disposed, warnedFailure, warnedSourceMismatch;

        public long RangerArrowsSpawned { get; private set; }
        public long RangerArrowHits { get; private set; }
        public long RangerHeavyArrowHits { get; private set; }
        public long IncomingMissileHits { get; private set; }
        /// <summary>BAL-03: exact-ID Hobilar test, set by the plugin. A Hobilar is a Knight carrier but wears
        /// leather, so with [Balance] HeavyArmourExcludesHobilar (default true) it takes the normal multiplier.</summary>
        public Func<int, bool> IsHobilar { get; set; }

        private struct Shot { public int SourceUnitId; public uint ShooterGlobalId; }

        public RangerRangedDamageRuntime(ManualLogSource log, Func<int, bool> isRanger, Func<bool> canMutate)
        {
            this.log = log ?? throw new ArgumentNullException(nameof(log));
            this.isRanger = isRanger ?? throw new ArgumentNullException(nameof(isRanger));
            this.canMutate = canMutate ?? throw new ArgumentNullException(nameof(canMutate));
            batchDiagnostics = UnityEngine.Application.isBatchMode;
            engineLock = typeof(EngineInterface).GetField("threadLock", BindingFlags.Static | BindingFlags.NonPublic)?.GetValue(null)
                ?? throw new MissingFieldException("EngineInterface.threadLock");
            try
            {
                subscriptions.Add(ProjectileR3EventHooks.OnProjectileSpawn.Observable
                    .Where(args => args.Phase == EventHookPhase.Post).Subscribe(OnSpawned));
                subscriptions.Add(UnitR3EventHooks.OnUnitTakeProjectileDamageEx.Observable
                    .Where(args => args.Phase == EventHookPhase.Pre).Subscribe(OnDamage));
            }
            catch { Dispose(); throw; }
            log.LogInfo("Ranger ranged balance (BAL-02): exact-shooter arrows x" + RangerBalancePolicy.ArrowDamageMultiplier +
                " of the Archer's per-hit damage, x" + RangerBalancePolicy.ArrowHeavyArmourMultiplier + " against " +
                string.Join(", ", RangerBalancePolicy.HeavyArmourTypes) + "; incoming projectile damage x" +
                RangerBalancePolicy.IncomingMissileMultiplier + " of an Archer's; singleplayer only.");
        }

        private bool Enabled => !disposed && canMutate() && !GameNetworkAPI.IsMultiplayerGame();

        /// <summary>Called on map start/load/reset: in-flight projectiles from another session are not ours.</summary>
        public void Reset() { lock (engineLock) shots.Clear(); }

        private void OnSpawned(ProjectileSpawnEventArgs args)
        {
            if (disposed) return;
            try
            {
                long raw = args.ReturnValue;
                if (raw <= 0 || raw > int.MaxValue) return; // native returns 0 when no slot was allocated
                int projectileId = (int)raw;
                lock (engineLock)
                {
                    // Always clear first: this slot now holds a new projectile, whoever fired it.
                    shots.Remove(projectileId);
                    if (!Enabled || args.ProjectileType != ProjectileType.ArcherArrow || args.SourceUnitId <= 0 ||
                        !isRanger(args.SourceUnitId)) return;
                    var units = GameUnitManagerAPI.Instance;
                    if (!units.TryGetUnitById(args.SourceUnitId, out GameUnit* shooter) || shooter == null || shooter->r_GlobalId == 0) return;
                    shots[projectileId] = new Shot { SourceUnitId = args.SourceUnitId, ShooterGlobalId = shooter->r_GlobalId };
                    RangerArrowsSpawned++;
                }
            }
            catch (Exception error) { WarnOnce("Ranger arrow attribution failed; the arrow keeps Archer damage: " + error); }
        }

        private void OnDamage(UnitTakeDamageByProjectileExEventArgs args)
        {
            if (disposed || args.Damage <= 0) return;
            try
            {
                lock (engineLock)
                {
                    bool haveShot = shots.TryGetValue(args.ProjectileId, out Shot shot);
                    if (!Enabled) return;
                    var units = GameUnitManagerAPI.Instance;
                    if (args.AttackedUnitId <= 0 || !units.TryGetUnitById(args.AttackedUnitId, out GameUnit* victim) || victim == null)
                        return;
                    double factor = 1.0;
                    if (haveShot)
                    {
                        // Native reads the shooter from projectile+0xB6 (RVA 0x1927B2) into the slot SE
                        // reports as AttackingUnitId. A mismatch means the record is not this arrow's.
                        if (args.AttackingUnitId != shot.SourceUnitId)
                        {
                            if (!warnedSourceMismatch)
                            {
                                warnedSourceMismatch = true;
                                log.LogWarning("Ranger arrow record ignored: projectile " + args.ProjectileId + " source=" +
                                    args.AttackingUnitId + ", recorded=" + shot.SourceUnitId + ".");
                            }
                        }
                        else
                        {
                            Func<int, bool> hobilar = IsHobilar;
                            bool heavy = RangerBalancePolicy.IsHeavyArmour(victim->r_UnitChimp) &&
                                !(RangerModdedUnitSettings.HeavyArmourExcludesHobilar && hobilar != null && hobilar(args.AttackedUnitId));
                            factor *= heavy ? RangerBalancePolicy.ArrowHeavyArmourMultiplier : RangerBalancePolicy.ArrowDamageMultiplier;
                            RangerArrowHits++;
                            if (heavy) RangerHeavyArrowHits++;
                            if (batchDiagnostics && RangerArrowHits <= 4)
                                log.LogInfo("RANGER_ARROW_HIT projectile=" + args.ProjectileId + ", shooter=" + shot.SourceUnitId + "/" +
                                    shot.ShooterGlobalId + ", defender=" + victim->r_UnitChimp + ", archerDamage=" + args.Damage +
                                    ", factor=" + factor + (heavy ? " (heavy)" : ""));
                        }
                    }
                    if (victim->r_UnitChimp == eChimps.CHIMP_TYPE_ARCHER && RangerBalancePolicy.IncomingMissileMultiplier != 1.0 &&
                        isRanger(args.AttackedUnitId))
                    {
                        factor *= RangerBalancePolicy.IncomingMissileMultiplier;
                        IncomingMissileHits++;
                    }
                    if (factor == 1.0) return;
                    args.Damage = Scale(args.Damage, factor);
                }
            }
            catch (Exception error) { WarnOnce("Ranger projectile damage adjustment failed; native damage kept: " + error); }
        }

        /// <summary>Positive in, positive out: native treats nonpositive damage as "look it up".</summary>
        internal static int Scale(int damage, double factor)
        {
            double value = Math.Round(damage * factor, MidpointRounding.AwayFromZero);
            return (int)Math.Max(1, Math.Min(int.MaxValue, value));
        }

        private void WarnOnce(string message)
        {
            if (warnedFailure) return;
            warnedFailure = true;
            log.LogError(message);
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            foreach (IDisposable subscription in subscriptions) subscription.Dispose();
            subscriptions.Clear();
            lock (engineLock) shots.Clear();
        }
    }
}
