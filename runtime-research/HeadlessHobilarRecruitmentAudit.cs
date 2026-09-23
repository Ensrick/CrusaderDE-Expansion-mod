using BepInEx.Logging;
using R3;
using SHCDESE.API;
using SHCDESE.EventAPI;
using SHCDESE.EventAPI.Units;
using SHCDESE.Interop;
using SHCDESE.Interop.Enums;
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Reflection;
using System.Text;

namespace RangerPrototype
{
    /// <summary>
    /// Opt-in batch observer for one stable-free (UNIT-05f) Hobilar purchase. The fixture
    /// supplies an ordinary Barracks and deliberately NO Stables; this class never builds,
    /// deletes, kills, saves or loads anything. It requests one recruit and proves: exactly
    /// 15 gold + one spear + one leather armour charged, the player's unused-horse count never
    /// changes, and the unit carries no stable link from reservation through Knight transformation.
    /// </summary>
    internal sealed unsafe class HeadlessHobilarRecruitmentAudit : IDisposable
    {
        private const int MaxTraceLines = 128;
        private const int CoreGraceTicks = 30;
        private const int MaxTickSpan = 5000;
        private const int MaxWallSeconds = 180;

        private readonly ManualLogSource log;
        private readonly NativeHobilarRecruitment recruitment;
        private readonly VariantIdentities identities;
        private readonly Action<bool, string> complete;
        private readonly object engineLock;
        private readonly List<IDisposable> subscriptions = new List<IDisposable>();
        private readonly List<int> stableIds = new List<int>();
        private readonly List<StableHorseObservation> stables = new List<StableHorseObservation>();
        private readonly List<string> trace = new List<string>();
        private readonly Stopwatch timer = new Stopwatch();
        private readonly bool autoCompleteCore;
        private HobilarRecruitmentReceipt receipt;
        private string lastSnapshot, failure;
        private int playerId, barracksId, currentUnitId, startTick, currentTick, coreProofTick = -1;
        private int latestUnusedHorses = -1, unusedHorsesAtStart = -1, knightTicks;
        private bool running, disposed, transformed, stableLinkObserved, horseCountChanged,
            deletedBeforeKnight, deletedAfterKnight, loadObserved, identityObservedAfterLoad,
            linkObservedAfterLoad, saveMarked, meleeKillEvent, projectileKillEvent;

        // Transformed, observed stable-free for the grace window, and never linked or charged a horse.
        internal bool CoreProofReady => transformed && knightTicks > 0 && !stableLinkObserved &&
            !horseCountChanged && receipt != null && failure == null;
        internal IReadOnlyList<string> Trace
        {
            get { lock (engineLock) return trace.ToArray(); }
        }

        internal HeadlessHobilarRecruitmentAudit(ManualLogSource log, NativeHobilarRecruitment recruitment,
            VariantIdentities identities, Action<bool, string> complete, bool autoCompleteCore = true)
        {
            this.log = log ?? throw new ArgumentNullException(nameof(log));
            this.recruitment = recruitment ?? throw new ArgumentNullException(nameof(recruitment));
            this.identities = identities ?? throw new ArgumentNullException(nameof(identities));
            this.complete = complete ?? throw new ArgumentNullException(nameof(complete));
            this.autoCompleteCore = autoCompleteCore;
            engineLock = typeof(global::EngineInterface)
                .GetField("threadLock", BindingFlags.Static | BindingFlags.NonPublic)?.GetValue(null)
                ?? throw new MissingFieldException("EngineInterface.threadLock");
        }

        /// <summary>
        /// Called by the headless fixture only after real gameplay starts. Any owned Stable, an
        /// unreadable horse count or a native refusal returns false without queuing a purchase.
        /// </summary>
        internal bool TryStart(int selectedBarracksId, int selectedPlayerId, out string diagnostic)
        {
            diagnostic = null;
            if (running || disposed) { diagnostic = "Hobilar stable-free audit already started or disposed."; return false; }
            string[] args = Environment.GetCommandLineArgs();
            if (!UnityEngine.Application.isBatchMode || !args.Contains("-batchmode") || !args.Contains("-nosound"))
            { diagnostic = "Hobilar stable-free audit requires silent Unity batch mode."; return false; }
            if (selectedBarracksId <= 0 || selectedPlayerId <= 0 || selectedPlayerId > 8 ||
                GameNetworkAPI.IsMultiplayerGame())
            { diagnostic = "Hobilar stable-free audit requires one local singleplayer Barracks."; return false; }
            lock (engineLock)
            {
                barracksId = selectedBarracksId;
                playerId = selectedPlayerId;
                if (GamePlayerManagerAPI.Instance.GetLocalPlayerId() != playerId)
                { diagnostic = "Hobilar stable-free audit must use the local player."; return false; }
                ReadStablesAndHorses();
                // UNIT-05f: the proof is that a Hobilar recruits with NO Stable built.
                if (stables.Count != 0 || latestUnusedHorses < 0)
                {
                    diagnostic = "Stable-free audit requires zero owned Stables and a readable horse count; no purchase requested. unusedHorses=" +
                        latestUnusedHorses + " " + DescribeStables();
                    return false;
                }
                unusedHorsesAtStart = latestUnusedHorses;
                if (!recruitment.CanRecruit(barracksId))
                {
                    diagnostic = "Knight availability rejected; no purchase requested. " +
                        recruitment.DescribeAvailabilityFailure(barracksId);
                    return false;
                }
                TraceSnapshot("before-request");
                recruitment.RecruitmentReserved += OnReserved;
                subscriptions.Add(UnitR3EventHooks.OnUnitTransition.Observable.Subscribe(OnTransition));
                subscriptions.Add(UnitR3EventHooks.OnUnitDelete.Observable.Subscribe(OnDelete));
                subscriptions.Add(UnitR3EventHooks.OnUnitKilledByMelee.Observable.Subscribe(args2 =>
                    ObserveKill(args2.Phase, args2.AttackedUnitId, "melee")));
                subscriptions.Add(UnitR3EventHooks.OnUnitKilledByProjectile.Observable.Subscribe(args2 =>
                    ObserveKill(args2.Phase, args2.AttackedUnitId, "projectile")));
                subscriptions.Add(MapLoaderR3EventHooks.OnLoadSave.Observable.Subscribe(args2 =>
                {
                    if (args2.Phase != EventHookPhase.Post || receipt == null) return;
                    lock (engineLock)
                    {
                        loadObserved = true;
                        log.LogInfo("HOBILAR_STABLE_FREE_AUDIT_LOAD_POST global=" + receipt.UnitGlobalId);
                    }
                }));
                GameTimeManagerAPI.Instance.OnTick += OnTick;
                running = true;
                timer.Start();
                if (!recruitment.RequestRecruitment(barracksId, 1))
                {
                    diagnostic = "Native Hobilar request was rejected after availability query; no purchase queued.";
                    Dispose();
                    return false;
                }
                log.LogInfo("HOBILAR_STABLE_FREE_AUDIT_START player=" + playerId + " barracks=" + barracksId +
                    " unusedHorses=" + latestUnusedHorses + " " + DescribeStables());
                return true;
            }
        }

        private void OnReserved(HobilarRecruitmentReceipt paid)
        {
            if (!running || paid.PlayerId != playerId || paid.BuildingId != barracksId) return;
            lock (engineLock)
            {
                if (receipt != null) { failure = "More than one Hobilar reservation reached a one-unit audit."; return; }
                receipt = paid;
                currentUnitId = paid.UnitId;
                if (!paid.GoldAndStockpilePaidExactly ||
                    !identities.IsUnit(paid.UnitGlobalId, VariantIdentities.HobilarKey))
                    failure = "Exact paid receipt or typed global-ID tag missing at reservation.";
                else if (paid.ExpectedGold != HobilarRecruitmentContract.GoldCost ||
                    paid.GoldBefore - paid.GoldAfter != HobilarRecruitmentContract.GoldCost)
                    failure = "Hobilar charge was " + (paid.GoldBefore - paid.GoldAfter) + "/" + paid.ExpectedGold +
                        " gold, not the UNIT-05f " + HobilarRecruitmentContract.GoldCost + ".";
                else if (!paid.NoHorseOrStableLink)
                    failure = "Reservation consumed a horse or wrote a stable link: unusedHorses=" +
                        paid.UnusedHorsesBefore + "->" + paid.UnusedHorsesAfter + " stable=" +
                        paid.LinkedStableBuildingIdAtReservation + "/" + paid.LinkedStableGlobalIdAtReservation + ".";
                if (!TryExactUnit(out GameUnit* unit) || unit->r_UnitChimp != eChimps.CHIMP_TYPE_PEASANT ||
                    unit->r_TransformIntoUnitOfType != eChimps.CHIMP_TYPE_KNIGHT)
                    failure = "Receipt does not identify the native peasant reserved to become a Knight.";
                ReadStablesAndHorses();
                TraceSnapshot("reservation");
                log.LogInfo("HOBILAR_STABLE_FREE_AUDIT_PAID global=" + paid.UnitGlobalId +
                    " gold=" + (paid.GoldBefore - paid.GoldAfter) + "/" + paid.ExpectedGold +
                    " spear=" + Delta(paid, eGoods.STORED_SPEARS) +
                    " leather=" + Delta(paid, eGoods.STORED_LEATHER_ARMOUR) +
                    " unusedHorses=" + paid.UnusedHorsesBefore + "->" + paid.UnusedHorsesAfter +
                    " stableAtReservation=" + paid.LinkedStableBuildingIdAtReservation + "/" +
                    paid.LinkedStableGlobalIdAtReservation);
            }
        }

        private static string Delta(HobilarRecruitmentReceipt paid, eGoods good)
        {
            int key = (int)good;
            if (!paid.StockpileBefore.TryGetValue(key, out int before) ||
                !paid.StockpileAfter.TryGetValue(key, out int after) ||
                !paid.ExpectedStockpile.TryGetValue(key, out int expected)) return "unavailable";
            return (before - after) + "/" + expected;
        }

        private void OnTick(int tick)
        {
            lock (engineLock)
            {
                if (!running || disposed) return;
                if (startTick == 0) startTick = tick;
                currentTick = tick;
                if (failure != null) { Finish(false, failure); return; }
                if (timer.Elapsed.TotalSeconds > MaxWallSeconds || tick - startTick > MaxTickSpan)
                { Finish(false, "Timed out awaiting stable-free Knight proof. " + Describe()); return; }
                ReadStablesAndHorses();
                if (receipt != null)
                {
                    bool exactUnit = TryExactUnit(out GameUnit* unit);
                    if (exactUnit)
                    {
                        if (unit->r_AliveState != AliveState.IsAlive)
                        {
                            if (transformed) deletedAfterKnight = true;
                            else deletedBeforeKnight = true;
                        }
                        transformed |= unit->r_UnitChimp == eChimps.CHIMP_TYPE_KNIGHT;
                        if (loadObserved && identities.IsUnit(receipt.UnitGlobalId, VariantIdentities.HobilarKey))
                            identityObservedAfterLoad = true;
                        // UNIT-05f: any link, on the unit or in any owned stable slot, fails.
                        bool linked = unit->r_LinkedStableBuildingId != 0 || unit->r_LinkedStableGlobalId != 0 ||
                            HobilarHorseAuditLogic.SlotsHoldingUnit(stables, currentUnitId, receipt.UnitGlobalId).Count > 0;
                        if (linked)
                        {
                            stableLinkObserved = true;
                            if (loadObserved) linkObservedAfterLoad = true;
                            failure = "Stable link observed on the stable-free Hobilar: stable=" +
                                unit->r_LinkedStableBuildingId + "/" + unit->r_LinkedStableGlobalId + " " + DescribeStables();
                        }
                        if (unit->r_UnitChimp == eChimps.CHIMP_TYPE_KNIGHT && unit->r_AliveState == AliveState.IsAlive)
                            knightTicks++;
                    }
                    if (latestUnusedHorses != unusedHorsesAtStart)
                    {
                        horseCountChanged = true;
                        failure = "Unused-horse count changed " + unusedHorsesAtStart + "->" + latestUnusedHorses + ".";
                    }
                    if (!exactUnit && !transformed && !loadObserved)
                    { Finish(false, "Reserved global ID disappeared before Knight transformation. " + Describe()); return; }
                }
                TraceSnapshot("tick");
                if (failure != null) { Finish(false, failure + " " + Describe()); return; }
                if (CoreProofReady)
                {
                    if (coreProofTick < 0) coreProofTick = tick;
                    if (autoCompleteCore && tick - coreProofTick >= CoreGraceTicks)
                        Finish(true, Describe());
                }
            }
        }

        /// <summary>Call from the future Plugin update driver to bound a stalled simulation too.</summary>
        internal void Poll()
        {
            if (!running || disposed) return;
            lock (engineLock)
                if (running && timer.Elapsed.TotalSeconds > MaxWallSeconds)
                    Finish(false, "Simulation stalled before stable-free Hobilar proof. " + Describe());
        }

        private bool TryExactUnit(out GameUnit* unit)
        {
            unit = null;
            if (receipt == null || receipt.UnitGlobalId <= 0) return false;
            var api = GameUnitManagerAPI.Instance;
            if (currentUnitId > 0 && api.TryGetUnitById(currentUnitId, out unit) && unit != null &&
                unit->r_GlobalId == unchecked((uint)receipt.UnitGlobalId) &&
                unit->r_ControllableForPlayerId == playerId) return true;
            var units = api.GetUnitsAsSpan();
            for (int i = 0; i < units.Length; i++)
                if (units[i].r_GlobalId == unchecked((uint)receipt.UnitGlobalId) &&
                    units[i].r_ControllableForPlayerId == playerId &&
                    api.TryGetUnitById(i + 1, out unit) && unit != null)
                { currentUnitId = i + 1; return true; }
            unit = null;
            return false;
        }

        private void ReadStablesAndHorses()
        {
            latestUnusedHorses = GamePlayerManagerAPI.Instance.TryGetPlayerResourcesById(
                playerId, out GamePlayerResources* resources) && resources != null
                ? resources->r_UnusedHorsesTotal : -1;
            stables.Clear();
            stableIds.Clear();
            var buildings = GameBuildingManagerAPI.Instance;
            buildings.GetAllBuildings(stableIds, AliveState.IsAlive, eStructs.STRUCT_STABLES,
                PlayerRelationship.Self, playerId);
            foreach (int id in stableIds)
            {
                if (!buildings.TryGetBuildingById(id, out GameBuilding* stable) || stable == null ||
                    stable->r_AliveState != AliveState.IsAlive || stable->r_PlayerIdOwner != playerId ||
                    stable->r_GlobalId == 0 || stable->r_GlobalId > int.MaxValue) continue;
                var slots = new HorseSlotObservation[4];
                // The four native ID fields are adjacent ushort values. Read them directly:
                // the SE GetStablesUnitIdLink accessor currently casts this region to int*.
                ushort* ids = &stable->r_UsedHorse1UnitId;
                uint* globals = &stable->r_UsedHorse1GlobalId;
                for (int slot = 0; slot < 4; slot++)
                    slots[slot] = new HorseSlotObservation(ids[slot], unchecked((int)globals[slot]));
                stables.Add(new StableHorseObservation(id, unchecked((int)stable->r_GlobalId),
                    stable->r_TotalHorses, stable->r_UsedHorses, slots));
            }
        }

        private string DescribeStables()
        {
            var text = new StringBuilder("stables=").Append(stables.Count);
            foreach (StableHorseObservation stable in stables)
            {
                text.Append(" [").Append(stable.BuildingId).Append('/').Append(stable.BuildingGlobalId)
                    .Append(" total=").Append(stable.TotalHorses).Append(" used=").Append(stable.UsedHorses);
                for (int slot = 0; slot < stable.Slots.Length; slot++)
                    text.Append(" s").Append(slot).Append('=')
                        .Append(stable.Slots[slot].UnitId).Append('/')
                        .Append(stable.Slots[slot].UnitGlobalId);
                text.Append(']');
            }
            return text.ToString();
        }

        private void TraceSnapshot(string stage)
        {
            string unitState = "unreserved";
            if (receipt != null)
                unitState = TryExactUnit(out GameUnit* unit)
                    ? currentUnitId + "/" + unit->r_GlobalId + " type=" + (int)unit->r_UnitChimp +
                      " target=" + (int)unit->r_TransformIntoUnitOfType + " alive=" + (int)unit->r_AliveState +
                      " stable=" + unit->r_LinkedStableBuildingId + "/" + unit->r_LinkedStableGlobalId
                    : "global=" + receipt.UnitGlobalId + " absent";
            string snapshot = "unit=" + unitState + " unusedHorses=" + latestUnusedHorses + " " + DescribeStables();
            if (snapshot == lastSnapshot) return;
            lastSnapshot = snapshot;
            string line = "tick=" + currentTick + " stage=" + stage + " " + snapshot;
            if (trace.Count < MaxTraceLines)
            {
                trace.Add(line);
                log.LogInfo("HOBILAR_STABLE_FREE_AUDIT_TRACE " + line);
            }
        }

        private void OnTransition(UnitTransitionEventArgs args)
        {
            if (!running || receipt == null || args.UnitId != currentUnitId) return;
            lock (engineLock)
            {
                if (!TryExactUnit(out _)) return;
                log.LogInfo("HOBILAR_STABLE_FREE_AUDIT_TRANSITION global=" + receipt.UnitGlobalId +
                    " phase=" + args.Phase + " source=" + args.Source + " next=" + args.NextUnitType);
            }
        }

        private void OnDelete(UnitDeleteEventArgs args)
        {
            if (!running || receipt == null || args.Phase != EventHookPhase.Pre ||
                args.UnitId != currentUnitId) return;
            lock (engineLock)
            {
                if (!TryExactUnit(out _)) return;
                if (transformed) deletedAfterKnight = true;
                else deletedBeforeKnight = true;
                log.LogInfo("HOBILAR_STABLE_FREE_AUDIT_DELETE_PRE global=" + receipt.UnitGlobalId +
                    " transformed=" + transformed + " tick=" + currentTick);
            }
        }

        private void ObserveKill(EventHookPhase phase, long attackedUnitId, string cause)
        {
            if (!running || receipt == null || phase != EventHookPhase.Pre ||
                attackedUnitId != currentUnitId) return;
            lock (engineLock)
            {
                if (!TryExactUnit(out _)) return;
                if (cause == "melee") meleeKillEvent = true;
                else projectileKillEvent = true;
                log.LogInfo("HOBILAR_STABLE_FREE_AUDIT_KILL_EVENT global=" + receipt.UnitGlobalId +
                    " cause=" + cause + " tick=" + currentTick);
            }
        }

        /// <summary>Read-only marker for a fixture about to invoke its existing native save path.</summary>
        internal bool MarkBeforeSave()
        {
            lock (engineLock)
            {
                if (!running || !CoreProofReady) return false;
                ReadStablesAndHorses();
                TraceSnapshot("before-save");
                saveMarked = true;
                log.LogInfo("HOBILAR_STABLE_FREE_AUDIT_SAVE_MARK global=" + receipt.UnitGlobalId);
                return true;
            }
        }

        /// <summary>For a fixture that explicitly exercises save/load or death after core proof.</summary>
        internal void CompleteAfterOptionalStages()
        {
            lock (engineLock)
            {
                if (!running) return;
                Finish(CoreProofReady, Describe());
            }
        }

        internal string Describe()
        {
            return "global=" + (receipt?.UnitGlobalId ?? 0) + " transformed=" + transformed +
                " knightTicks=" + knightTicks + " stables=" + stables.Count +
                " goldPaid=" + (receipt == null ? "none" : (receipt.GoldBefore - receipt.GoldAfter) + "/" + HobilarRecruitmentContract.GoldCost) +
                " spear=" + (receipt == null ? "none" : Delta(receipt, eGoods.STORED_SPEARS)) +
                " leather=" + (receipt == null ? "none" : Delta(receipt, eGoods.STORED_LEATHER_ARMOUR)) +
                " stableLinkObserved=" + stableLinkObserved + " horseCountChanged=" + horseCountChanged +
                " unusedHorses=" + unusedHorsesAtStart + "->" + latestUnusedHorses +
                " deletedBeforeKnight=" + deletedBeforeKnight +
                " deletedAfterKnight=" + deletedAfterKnight + " meleeKillEvent=" + meleeKillEvent +
                " projectileKillEvent=" + projectileKillEvent + " saveMarked=" + saveMarked +
                " loadPost=" + loadObserved + " identityAfterLoad=" + identityObservedAfterLoad +
                " linkAfterLoad=" + linkObservedAfterLoad + " traceLines=" + trace.Count +
                " last=" + (lastSnapshot ?? "none");
        }

        private void Finish(bool pass, string details)
        {
            if (!running) return;
            running = false;
            Dispose();
            log.LogInfo("HOBILAR_STABLE_FREE_AUDIT_" + (pass ? "PASS " : "FAIL ") + details);
            complete(pass, details);
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true; running = false;
            GameTimeManagerAPI.Instance.OnTick -= OnTick;
            recruitment.RecruitmentReserved -= OnReserved;
            foreach (IDisposable subscription in subscriptions) subscription.Dispose();
            subscriptions.Clear();
        }
    }
}
