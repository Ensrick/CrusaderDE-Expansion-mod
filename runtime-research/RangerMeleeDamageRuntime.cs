using BepInEx.Logging;
using MonoMod.RuntimeDetour;
using SHCDESE.API;
using SHCDESE.Interop;
using System;
using System.Collections.Generic;
using System.Reflection;
using Zhuqiaomon.Memory;

namespace RangerPrototype
{
    /// <summary>
    /// Resolves an exact Ranger's default outgoing melee from the live Swordsman
    /// damage row BEFORE the extender publishes its mutable Pre event. Downstream
    /// modifiers run once in their existing order; positive explicit damage stays explicit.
    /// </summary>
    public sealed unsafe class RangerMeleeDamageRuntime : IDisposable
    {
        private readonly ManualLogSource log;
        private readonly Func<int, bool> isRanger;
        private readonly Func<bool> canMutate;
        private readonly object engineLock;
        private readonly bool batchDiagnostics;
        private readonly HashSet<eChimps> warnedNonpositiveTargets = new HashSet<eChimps>();
        private readonly DamageDelegate callback;
        private Hook hook;
        private DamageDelegate original;
        private bool disposed, warnedResolution;

        private delegate long DamageDelegate(NativePointer<GameUnitManager> manager,
            int attackingUnitId, int damagedUnitId, int value);

        public long RemappedDefaultHits { get; private set; }
        public long MeleeStateResolvedHits { get; private set; }
        public long NonpositiveDefaultHits { get; private set; }
        public int LastReferenceDamage { get; private set; }
        public eChimps LastDefenderType { get; private set; }

        public RangerMeleeDamageRuntime(ManualLogSource log, Func<int, bool> isRanger, Func<bool> canMutate)
        {
            this.log = log ?? throw new ArgumentNullException(nameof(log));
            this.isRanger = isRanger ?? throw new ArgumentNullException(nameof(isRanger));
            this.canMutate = canMutate ?? throw new ArgumentNullException(nameof(canMutate));
            batchDiagnostics = UnityEngine.Application.isBatchMode;
            engineLock = typeof(EngineInterface).GetField("threadLock", BindingFlags.Static | BindingFlags.NonPublic)?.GetValue(null)
                ?? throw new MissingFieldException("EngineInterface.threadLock");

            // Audited directly in the installed SHCDESE.dll: this wrapper constructs
            // Pre args, publishes them, calls its native trampoline once, then publishes
            // Post. Hooking its managed boundary avoids a competing native199110 detour
            // and avoids depending on subscriber/plugin load order.
            Type owner = typeof(GameUnitManagerAPI).Assembly.GetType("SHCDESE.Detours.BulkUnitDetours", true);
            MethodInfo method = owner.GetMethod("c_game_unit_takedamage_melee_hook_impl",
                BindingFlags.Public | BindingFlags.Static, null,
                new[] { typeof(NativePointer<GameUnitManager>), typeof(int), typeof(int), typeof(int) }, null);
            if (method == null || method.ReturnType != typeof(long) || method.ContainsGenericParameters)
                throw new MissingMethodException("Audited SHCDE-SE melee dispatcher signature is unavailable.");
            callback = ResolveBeforeExtender;
            try
            {
                hook = new Hook(method, callback);
                original = hook.GenerateTrampoline<DamageDelegate>();
            }
            catch { hook?.Dispose(); throw; }
            log.LogInfo("Ranger melee source: live Swordsman row per defender, resolved before SE Pre modifiers; explicit positive damage unchanged; nonpositive reference rows blocked without Archer fallback.");
        }

        private long ResolveBeforeExtender(NativePointer<GameUnitManager> manager, int attackerId, int victimId, int value)
        {
            if (disposed || value > 0 || attackerId <= 0 || victimId <= 0 || !canMutate() || GameNetworkAPI.IsMultiplayerGame())
                return original(manager, attackerId, victimId, value);
            lock (engineLock)
            {
                bool exactRanger = false;
                int resolved = value;
                try
                {
                    exactRanger = isRanger(attackerId);
                    if (exactRanger)
                    {
                        var api = GameUnitManagerAPI.Instance;
                        if (!api.TryGetUnitById(attackerId, out GameUnit* attacker) || attacker == null ||
                            attacker->r_GlobalId == 0 || attacker->r_UnitChimp != eChimps.CHIMP_TYPE_ARCHER ||
                            !api.TryGetUnitById(victimId, out GameUnit* victim) || victim == null || victim->r_GlobalId == 0)
                            return 0;
                        eChimps defender = victim->r_UnitChimp;
                        resolved = api.GetMeleeDamageFromTo(RangerBalancePolicy.MeleeDamageSource, defender);
                        LastReferenceDamage = resolved;
                        LastDefenderType = defender;
                        if (resolved <= 0)
                        {
                            NonpositiveDefaultHits++;
                            if (warnedNonpositiveTargets.Add(defender))
                                log.LogWarning("Ranger default melee blocked for " + defender + ": live Swordsman row=" + resolved +
                                    ". Native/SE nonpositive damage means carrier-table lookup, so this call produces zero damage without publishing damage events; custom zero-row event/modifier semantics are unsupported.");
                            return 0;
                        }
                        RemappedDefaultHits++;
                        if (attacker->r_AIState == 106 && attacker->r_AttackingUnitId == victimId)
                        {
                            MeleeStateResolvedHits++;
                            // This is state/context evidence, not proof of the caller's
                            // origin by itself. The natural-order fixture supplies that.
                            if (batchDiagnostics && MeleeStateResolvedHits <= 4)
                                log.LogInfo("RANGER_MELEE_RESOLVED state106: attacker=" + attackerId + "/" + attacker->r_GlobalId +
                                    ", target=" + victimId + "/" + victim->r_GlobalId + ", defender=" + defender +
                                    ", source=" + RangerBalancePolicy.MeleeDamageSource + ", damage=" + resolved +
                                    ", originalInput=" + value + "; before SE Pre subscribers.");
                        }
                    }
                }
                catch (Exception error)
                {
                    if (!warnedResolution)
                    {
                        warnedResolution = true;
                        log.LogError("Ranger live melee-source resolution failed; exact Ranger defaults are blocked rather than using Archer damage: " + error);
                    }
                    if (exactRanger) return 0;
                }
                // Do not catch/retry the original: its native damage and event pipeline
                // must execute exactly once. It retains owner bonuses, health, death,
                // cancellation and all existing Pre/Post subscribers.
                return original(manager, attackerId, victimId, resolved);
            }
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            hook?.Dispose();
            warnedNonpositiveTargets.Clear();
        }
    }
}
