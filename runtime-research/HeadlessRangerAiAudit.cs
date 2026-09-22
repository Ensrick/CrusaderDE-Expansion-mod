using BepInEx.Logging;
using R3;
using SHCDESE.API;
using SHCDESE.EventAPI;
using SHCDESE.Interop;
using SHCDESE.Interop.Enums;
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Reflection;

namespace RangerPrototype
{
    /// <summary>Observes an actual AI game; does not create troops, tribes, resources or orders.</summary>
    public sealed unsafe class HeadlessRangerAiAudit : IDisposable
    {
        private readonly ManualLogSource log;
        private readonly RangerAiAddon addon;
        private readonly NativeRangerRecruitment recruitment;
        private readonly Func<int, bool> isRanger;
        private readonly Action<bool, string> complete;
        private readonly object engineLock;
        private readonly int playerId;
        private readonly List<IDisposable> subscriptions = new List<IDisposable>();
        private readonly HashSet<uint> ordinaryGlobals = new HashSet<uint>();
        private readonly Stopwatch timer = new Stopwatch();
        private RangerRecruitmentReceipt receipt;
        private string failure;
        private bool running, disposed, transformed, assigned, ordered, moved;
        private int tribeId, orderX, orderY, orderTick, currentTick, lastLogTick;
        private uint tribeGlobal;
        private int orderCommand;
        public int ReservedGlobalId => receipt?.UnitGlobalId ?? 0;

        public HeadlessRangerAiAudit(ManualLogSource log, RangerAiAddon addon,
            NativeRangerRecruitment recruitment, Func<int, bool> isRanger,
            Action<bool, string> complete, int playerId = 2)
        {
            this.log = log; this.addon = addon; this.recruitment = recruitment;
            this.isRanger = isRanger; this.complete = complete; this.playerId = playerId;
            engineLock = typeof(EngineInterface).GetField("threadLock", BindingFlags.Static | BindingFlags.NonPublic)?.GetValue(null)
                ?? throw new MissingFieldException("EngineInterface.threadLock");
        }

        /// <summary>Invoke after the stock singleplayer skirmish loader has initialized a genuine AI opponent.</summary>
        public void Start()
        {
            if (disposed || running) throw new InvalidOperationException("AI audit cannot be started twice.");
            var args = Environment.GetCommandLineArgs();
            if (!args.Contains("-batchmode") || !args.Contains("-nosound"))
                throw new InvalidOperationException("AI audit requires silent batch mode.");
            lock (engineLock)
            {
                var players = GamePlayerManagerAPI.Instance;
                if (!addon.IsAllowedPlayer(playerId) || !players.IsAIPlayerInternal(playerId))
                    throw new InvalidOperationException("AI audit requires a real enabled Wolf/Bullseye opponent; setting a cosmetic lord name is insufficient.");
                var units = GameUnitManagerAPI.Instance.GetUnitsAsSpan();
                for (int index = 0; index < units.Length; index++)
                    if (units[index].r_AliveState == AliveState.IsAlive && units[index].r_ControllableForPlayerId == playerId &&
                        units[index].r_UnitChimp == eChimps.CHIMP_TYPE_ARCHER && !isRanger(index + 1))
                        ordinaryGlobals.Add(units[index].r_GlobalId);
                recruitment.RecruitmentReserved += OnReserved;
                subscriptions.Add(TribeR3EventHooks.OnTribeAssignUnit.Observable.Subscribe(args2 =>
                {
                    if (args2.Phase != EventHookPhase.Post || receipt == null || args2.UnitId != receipt.UnitId) return;
                    lock (engineLock)
                    {
                        if (TryExactUnit(out GameUnit* unit) && MatchesMembership(unit, args2.TribeId))
                        {
                            assigned = true;
                            tribeId = args2.TribeId;
                            GameTribeManagerAPI.Instance.TryGetTribeById(tribeId, out GameTribe* tribe);
                            tribeGlobal = tribe->r_GlobalId;
                        }
                    }
                }));
                subscriptions.Add(TribeR3EventHooks.OnTribeIssueOrderMoveHere.Observable.Subscribe(args2 =>
                {
                    if (args2.Phase == EventHookPhase.Post && args2.ReturnValue == 1)
                        ObserveNativeOrder(args2.TribeId, (int)TribeAICommand.MoveHerePosition);
                }));
                subscriptions.Add(TribeR3EventHooks.OnTribeIssueOrderWithTarget.Observable.Subscribe(args2 =>
                {
                    if (args2.Phase == EventHookPhase.Post && args2.ReturnValue == 1 &&
                        (args2.AICommand == TribeAICommand.AttackUnit || args2.AICommand == TribeAICommand.AttackBuilding ||
                         args2.AICommand == TribeAICommand.AttackTilePosition || args2.AICommand == TribeAICommand.ForceAttackBuilding))
                        ObserveNativeOrder(args2.TribeId, (int)args2.AICommand);
                }));
                GameTimeManagerAPI.Instance.OnTick += OnTick;
                running = true;
                timer.Start();
                log.LogInfo("RANGER_AI_AUDIT_START player=" + playerId + " lord=" + players.GetAILord(playerId) +
                    " internalAI=true ordinaryArchers=" + ordinaryGlobals.Count + "; no audit orders or squads will be issued.");
            }
        }

        private void OnReserved(RangerRecruitmentReceipt paid)
        {
            if (!running || paid.PlayerId != playerId || receipt != null) return;
            lock (engineLock)
            {
                if (!paid.PaidExactly) { failure = "AI Ranger native transaction did not charge its exact configured gold/equipment."; return; }
                receipt = paid;
                if (!TryExactUnit(out GameUnit* unit) || unit->r_UnitChimp != eChimps.CHIMP_TYPE_PEASANT ||
                    unit->r_TransformIntoUnitOfType != eChimps.CHIMP_TYPE_ARCHER)
                    failure = "AI receipt did not identify the exact native peasant reservation.";
                log.LogInfo("RANGER_AI_AUDIT_PAID player=" + paid.PlayerId + " unit=" + paid.UnitId + "/" + paid.UnitGlobalId +
                    " gold=" + (paid.GoldBefore - paid.GoldAfter) + " goods=" + string.Join(",", paid.ExpectedGoods.Select(x => x.Key + ":" + x.Value)));
            }
        }

        private bool TryExactUnit(out GameUnit* unit)
        {
            unit = null;
            return receipt != null && GameUnitManagerAPI.Instance.TryGetUnitById(receipt.UnitId, out unit) && unit != null &&
                unit->r_GlobalId == unchecked((uint)receipt.UnitGlobalId) && unit->r_AliveState == AliveState.IsAlive &&
                unit->r_ControllableForPlayerId == playerId;
        }

        private bool MatchesMembership(GameUnit* unit, int id)
        {
            if (id <= 0 || unit == null || unit->r_TribeId != id ||
                !GameTribeManagerAPI.Instance.TryGetTribeById(id, out GameTribe* tribe) || tribe == null ||
                tribe->r_GlobalId == 0 || tribe->r_AliveState != AliveState.IsAlive || tribe->r_PlayerIdOwner != playerId) return false;
            var members = new List<int>();
            return GameTribeManagerAPI.Instance.GetUnits(id, members) && members.Contains(receipt.UnitId);
        }

        private void ObserveNativeOrder(int id, int command)
        {
            if (!running || receipt == null || ordered) return;
            lock (engineLock)
            {
                if (!assigned || id != tribeId || !TryExactUnit(out GameUnit* unit) || !isRanger(receipt.UnitId) ||
                    !MatchesMembership(unit, id) || !GameTribeManagerAPI.Instance.TryGetTribeById(id, out GameTribe* tribe) ||
                    tribe->r_GlobalId != tribeGlobal) return;
                ordered = true; orderCommand = command; orderX = unit->r_TilePositionX; orderY = unit->r_TilePositionY; orderTick = currentTick;
                log.LogInfo("RANGER_AI_AUDIT_NATIVE_ORDER global=" + receipt.UnitGlobalId + " tribe=" + id + "/" + tribeGlobal + " command=" + command + ".");
            }
        }

        private void OnTick(int tick)
        {
            lock (engineLock)
            {
                if (!running || disposed) return;
                currentTick = tick;
                if (failure != null) { Finish(false, failure); return; }
                if (!addon.IsAllowedPlayer(playerId)) { Finish(false, "AI profile became unavailable during audit."); return; }
                if (timer.Elapsed.TotalSeconds > 240)
                { Finish(false, "AI audit timed out; " + Describe()); return; }
                if (receipt != null)
                {
                    if (!TryExactUnit(out GameUnit* unit)) { Finish(false, "Exact paid AI unit disappeared before native army-use proof; " + Describe()); return; }
                    transformed |= unit->r_UnitChimp == eChimps.CHIMP_TYPE_ARCHER && isRanger(receipt.UnitId);
                    if (ordered && tick > orderTick && MatchesMembership(unit, tribeId) &&
                        (unit->r_TilePositionX != orderX || unit->r_TilePositionY != orderY)) moved = true;
                    if (transformed && assigned && ordered && moved)
                    {
                        var units = GameUnitManagerAPI.Instance.GetUnitsAsSpan();
                        int ordinary = 0;
                        for (int index = 0; index < units.Length; index++)
                        {
                            ref GameUnit live = ref units[index];
                            if (ordinaryGlobals.Contains(live.r_GlobalId) && isRanger(index + 1))
                            { Finish(false, "An original ordinary AI Archer acquired Ranger identity."); return; }
                            if (live.r_AliveState == AliveState.IsAlive && live.r_ControllableForPlayerId == playerId &&
                                live.r_UnitChimp == eChimps.CHIMP_TYPE_ARCHER && !isRanger(index + 1)) ordinary++;
                        }
                        if (ordinary == 0) { Finish(false, "No ordinary AI Archer remains for coexistence control."); return; }
                        Finish(true, Describe() + "; ordinaryArchers=" + ordinary + "; native assignment+native order+actual travel proven, no addon army commands.");
                        return;
                    }
                }
                if (tick - lastLogTick >= 200)
                {
                    lastLogTick = tick;
                    log.LogInfo("RANGER_AI_AUDIT_WAIT " + Describe());
                }
            }
        }

        public string Describe()
        {
            return "player=" + playerId + "; paidGlobal=" + (receipt?.UnitGlobalId ?? 0) + "; transformed=" + transformed +
                "; assigned=" + assigned + "; ordered=" + ordered + "; moved=" + moved + "; tribe=" + tribeId + "/" + tribeGlobal +
                "; command=" + orderCommand + "; tick=" + currentTick;
        }

        private void Finish(bool success, string details)
        {
            running = false;
            Dispose();
            log.LogInfo("RANGER_AI_AUDIT_" + (success ? "PASS " : "FAIL ") + details);
            complete(success, details);
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true; running = false;
            GameTimeManagerAPI.Instance.OnTick -= OnTick;
            recruitment.RecruitmentReserved -= OnReserved;
            foreach (var subscription in subscriptions) subscription.Dispose();
            subscriptions.Clear();
        }
    }
}
