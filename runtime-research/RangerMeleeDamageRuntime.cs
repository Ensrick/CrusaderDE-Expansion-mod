using BepInEx.Logging;
using MonoMod.RuntimeDetour;
using SHCDESE.API;
using SHCDESE.Interop;
using System;
using System.Collections.Generic;
using System.Reflection;
using RedBird.Core.Memory; // SE 2.8.0: NativePointer<> moved here from Zhuqiaomon.Memory

namespace RangerPrototype
{
    /// <summary>
    /// Resolves an exact Ranger's default outgoing melee from the live Swordsman
    /// damage row BEFORE the extender publishes its mutable Pre event, and (BAL-02) scales
    /// default melee an exact Ranger receives. Downstream modifiers run once in their
    /// existing order; positive explicit damage stays explicit.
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
        private bool disposed, warnedResolution, warnedCarrierRestore;

        private delegate long DamageDelegate(NativePointer<GameUnitManager> manager,
            int attackingUnitId, int damagedUnitId, int value);

        public long RemappedDefaultHits { get; private set; }
        public long MeleeStateResolvedHits { get; private set; }
        public long NonpositiveDefaultHits { get; private set; }
        /// <summary>BAL-02: default melee hits on an exact Ranger scaled by IncomingMeleeMultiplier.</summary>
        public long IncomingMeleeHits { get; private set; }
        /// <summary>BAL-03: exact-ID Hobilar test (Knight carrier), set by the plugin; null = no Hobilar melee rules.</summary>
        public Func<int, bool> IsHobilar { get; set; }
        /// <summary>BAL-04: exact Hobilar with a pennant (melee dealt x PennantDamageMultiplier).</summary>
        public Func<int, bool> IsPennantHobilar { get; set; }
        public long HobilarMeleeHits { get; private set; }
        /// <summary>AUDIO-01: completed attacker carrier swaps, swapped and restored.</summary>
        public long MeleeCarrierSwaps { get; private set; }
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
                // AUDIO-01: set when the attacker's carrier type must be swapped for the duration
                // of the native call. See the comment above that call.
                uint swapGlobalId = 0;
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
                        // BAL-02 final: the author's "A ranger shouldn't be able to beat a maceman or pikeman in
                        // melee 1v1" - Swordsman-level melee everywhere else, scaled down against these two.
                        double vsDefender = RangerModdedUnitSettings.MeleeScaleAgainst(defender);
                        if (vsDefender != 1.0) resolved = RangerRangedDamageRuntime.Scale(resolved, vsDefender);
                        RemappedDefaultHits++;
                        swapGlobalId = attacker->r_GlobalId;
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
                    // BAL-02. Incoming: an exact Ranger victim takes IncomingMeleeMultiplier times what an
                    // Archer would take from this attacker. Native 199110 uses a positive input verbatim
                    // (RVA 0x199153) and otherwise reads table[attacker][defender] (RVA 0x199187); both
                    // paths then pass through the owner-player modifier call 0x180560, so resolving the
                    // default here and scaling it keeps every native modifier and SE Pre subscriber once.
                    double incoming = RangerBalancePolicy.IncomingMeleeMultiplier;
                    if (incoming != 1.0 && isRanger(victimId))
                    {
                        var api = GameUnitManagerAPI.Instance;
                        int basis = resolved;
                        if (!exactRanger)
                        {
                            basis = 0;
                            if (api.TryGetUnitById(attackerId, out GameUnit* ordinary) && ordinary != null &&
                                api.TryGetUnitById(victimId, out GameUnit* rangerVictim) && rangerVictim != null)
                                basis = api.GetMeleeDamageFromTo(ordinary->r_UnitChimp, rangerVictim->r_UnitChimp);
                        }
                        // A nonpositive row keeps native's own lookup; never turn it into explicit damage.
                        if (basis > 0)
                        {
                            resolved = RangerRangedDamageRuntime.Scale(basis, incoming);
                            IncomingMeleeHits++;
                        }
                    }
#if !RANGER_RELEASE
                    // BAL-03. Exact-ID Hobilar melee, both directions. The defender column is the
                    // Hobilar's IncomingMeleeAs type instead of the Knight carrier's; the attacker row is
                    // the attacker's own (a Ranger's is its Swordsman source). A Hobilar attacker scales
                    // that value by MeleeDamageMultiplier and its per-defender multiplier; a Hobilar
                    // victim by IncomingMeleeMultiplier. Default hits only, resolved before SE Pre.
                    Func<int, bool> hobilar = IsHobilar;
                    if (hobilar != null)
                    {
                        bool hobilarAttacker = !exactRanger && hobilar(attackerId), hobilarVictim = hobilar(victimId);
                        var api = GameUnitManagerAPI.Instance;
                        if ((hobilarAttacker || hobilarVictim) &&
                            api.TryGetUnitById(attackerId, out GameUnit* hobilarA) && hobilarA != null &&
                            api.TryGetUnitById(victimId, out GameUnit* hobilarV) && hobilarV != null)
                        {
                            eChimps defenderAs = hobilarVictim ? HobilarCombatSettings.IncomingMeleeAs : hobilarV->r_UnitChimp;
                            eChimps attackerRow = exactRanger ? RangerBalancePolicy.MeleeDamageSource : hobilarA->r_UnitChimp;
                            int basis = api.GetMeleeDamageFromTo(attackerRow, defenderAs);
                            if (basis > 0)
                            {
                                double factor = 1.0;
                                if (hobilarAttacker)
                                {
                                    factor *= HobilarCombatSettings.MeleeDamageMultiplier * HobilarCombatSettings.DefenderMultiplier(defenderAs);
                                    Func<int, bool> pennant = IsPennantHobilar;
                                    if (pennant != null && pennant(attackerId)) factor *= HobilarCombatSettings.PennantDamageMultiplier;
                                }
                                if (hobilarVictim)
                                {
                                    factor *= HobilarCombatSettings.IncomingMeleeMultiplier;
                                    if (exactRanger) factor *= HobilarCombatSettings.IncomingMeleeMultiplierFromRanger;
                                }
                                else if (isRanger(victimId)) factor *= RangerBalancePolicy.IncomingMeleeMultiplier; // keep BAL-02 once
                                resolved = RangerRangedDamageRuntime.Scale(basis, factor);
                                HobilarMeleeHits++;
                            }
                        }
                    }
#endif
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
                // AUDIO-01. The victim's death sound is not chosen from the damage: the native
                // melee routine reads the ATTACKER's own carrier type and switches on it. An
                // Archer carrier lands in the spear/stab case (FX_DEATH_SPEAR 118, or 153 when
                // the victim is armoured, playing fx\speardth_*), while a Swordsman lands in the
                // sword case (FX_DEATH_SWORD 119 / 154, fx\swdth_*). So setting the damage from
                // the Swordsman row - which this method already does - was never going to change
                // the sound, and the author is right that enemies die with a stab.
                //
                // The carrier type cannot be changed permanently: Ranger identity, sprite
                // substitution, HUD, recruitment and AI all key off CHIMP_TYPE_ARCHER. It is
                // instead swapped for exactly the span of this one native call and restored in a
                // finally. That is safe precisely here and nowhere else: this site already holds
                // the engine lock, already rejects multiplayer, and calls the original exactly
                // once. The same switch also picks the non-fatal hit sound, so those become the
                // sword's too, which is what a sword strike should sound like.
                //
                // Restoration re-resolves the unit rather than reusing the raw pointer, and
                // checks the global id, so a recycled slot can never be written to.
                bool swapped = false;
                if (swapGlobalId != 0)
                {
                    var api = GameUnitManagerAPI.Instance;
                    if (api.TryGetUnitById(attackerId, out GameUnit* melee) && melee != null &&
                        melee->r_GlobalId == swapGlobalId && melee->r_UnitChimp == eChimps.CHIMP_TYPE_ARCHER)
                    {
                        melee->r_UnitChimp = RangerBalancePolicy.MeleeDamageSource;
                        swapped = true;
                    }
                }
                try
                {
                    // Do not catch/retry the original: its native damage and event pipeline
                    // must execute exactly once. It retains owner bonuses, health, death,
                    // cancellation and all existing Pre/Post subscribers.
                    return original(manager, attackerId, victimId, resolved);
                }
                finally
                {
                    if (swapped)
                    {
                        try
                        {
                            var api = GameUnitManagerAPI.Instance;
                            if (api.TryGetUnitById(attackerId, out GameUnit* restore) && restore != null &&
                                restore->r_GlobalId == swapGlobalId &&
                                restore->r_UnitChimp == RangerBalancePolicy.MeleeDamageSource)
                            {
                                restore->r_UnitChimp = eChimps.CHIMP_TYPE_ARCHER;
                                MeleeCarrierSwaps++;
                            }
                            else if (!warnedCarrierRestore)
                            {
                                warnedCarrierRestore = true;
                                log.LogError("Ranger melee carrier swap could not be restored for attacker " +
                                    attackerId + "/" + swapGlobalId + "; the unit is gone or already changed.");
                            }
                        }
                        catch (Exception error)
                        {
                            if (!warnedCarrierRestore)
                            {
                                warnedCarrierRestore = true;
                                log.LogError("Ranger melee carrier restore failed: " + error);
                            }
                        }
                    }
                }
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
