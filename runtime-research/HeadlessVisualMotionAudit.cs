using BepInEx.Logging;
using SHCDESE.API;
using SHCDESE.Interop;
using SHCDESE.Interop.Enums;
using System;
using System.Collections.Generic;
using System.Reflection;

namespace RangerPrototype
{
    /// <summary>
    /// Runs after the disposable recruitment/save and natural-combat audits. Observes actual
    /// managed sprite assignment while stock simulation advances. No AI/timer/HP/position writes.
    /// Lethal damage uses the real native melee API and an actual opposing Swordsman attacker.
    /// </summary>
    public sealed unsafe class HeadlessVisualMotionAudit : IDisposable
    {
        private readonly ManualLogSource log;
        private readonly PrivateSpriteRuntime sprites;
        private readonly Func<int, bool> isRanger;
        private readonly Action<bool, string> complete;
        private readonly bool requireSmoothAssets;
        private readonly RangerMeleeRecoveryRuntime recoveryRuntime;
        private readonly object engineLock;
        private readonly HashSet<int> primary = new HashSet<int>(), alternate = new HashSet<int>(), walk = new HashSet<int>();
        private readonly HashSet<int> rangerDeath = new HashSet<int>(), ordinaryDeath = new HashSet<int>();
        private readonly HashSet<int> walkingBanks = new HashSet<int>();
        private int rangerId, ordinaryId, attackerId, rangerTribe, stage, stageTick, startX, startY;
        private int meleeOpponent, meleeOpponentTribe, ordinaryTribe, controlTargetX, controlTargetY;
        private int walkTargetX, walkTargetY, walkingLegs, maxTravelFromStart;
        private int lastTick, maxTickGap, ordinaryRenderTick = -1, rangerRenderTick = -1;
        private long ordinaryRenderEvents, rangerRenderEvents;
        private float lastFrameTime, maxFrameGap;
        private int initialRangerHealth;
        private uint meleeOpponentGlobal;
        private eChimps meleeOpponentType;
        private uint rangerGlobal, ordinaryGlobal, attackerGlobal;
        private readonly uint expectedRangerGlobal, expectedOrdinaryGlobal;
        private bool rangerCorpse, ordinaryCorpse, started, done, disposed;
        private float deadline, nextLog;
        private string failure;
        private uint renderedAlternateStart, renderedAlternateLastClock, renderedFinalFirstClock;
        private int renderedAlternateLastSample = -1, completedRenderedRecoveryCycles, finalPoseObservedUpdates;
        private bool renderedAlternateActive, renderedAlternateMonotonic;
        private readonly HashSet<int> renderedAlternateSamples = new HashSet<int>();

        public HeadlessVisualMotionAudit(ManualLogSource log, PrivateSpriteRuntime sprites,
            Func<int, bool> isRanger, Action<bool, string> complete, bool requireSmoothAssets = true,
            int rangerUnitId = 0, int ordinaryUnitId = 0,
            uint rangerGlobalId = 0, uint ordinaryGlobalId = 0,
            RangerMeleeRecoveryRuntime recoveryRuntime = null)
        {
            if (!UnityEngine.Application.isBatchMode || Array.IndexOf(Environment.GetCommandLineArgs(), "-nosound") < 0)
                throw new InvalidOperationException("Visual motion audit requires isolated batch mode with -nosound.");
            this.log = log; this.sprites = sprites; this.isRanger = isRanger; this.complete = complete;
            this.requireSmoothAssets = requireSmoothAssets;
            this.recoveryRuntime = recoveryRuntime;
            rangerId = rangerUnitId; ordinaryId = ordinaryUnitId;
            expectedRangerGlobal = rangerGlobalId; expectedOrdinaryGlobal = ordinaryGlobalId;
            engineLock = typeof(EngineInterface).GetField("threadLock", BindingFlags.Static | BindingFlags.NonPublic).GetValue(null);
        }

        public void Start()
        {
            Require(!started && !disposed, "Visual audit already started/disposed.");
            Require(sprites != null && !GameNetworkAPI.IsMultiplayerGame() && !GamePlayerManagerAPI.Instance.IsInMapEditor(),
                "Visual audit requires the disposable singleplayer gameplay fixture.");
            Require(!requireSmoothAssets || (sprites.HasSmoothMelee && sprites.HasSmoothWalk), "Complete smooth visual assets are missing.");
            Require(!requireSmoothAssets || recoveryRuntime != null, "Full motion proof requires the measured alternate-recovery runtime.");
            lock (engineLock)
            {
                if (rangerId > 0 || ordinaryId > 0)
                {
                    Require(rangerId > 0 && ordinaryId > 0 && rangerId != ordinaryId, "Both exact original recruit IDs must be supplied.");
                    var api = GameUnitManagerAPI.Instance;
                    rangerGlobal = unchecked((uint)api.GetGlobalId(rangerId));
                    ordinaryGlobal = unchecked((uint)api.GetGlobalId(ordinaryId));
                    Require((expectedRangerGlobal == 0 || expectedRangerGlobal == rangerGlobal) &&
                        (expectedOrdinaryGlobal == 0 || expectedOrdinaryGlobal == ordinaryGlobal), "Original recruit slots were reused before visual audit.");
                    Require(Live(rangerId, rangerGlobal) && Live(ordinaryId, ordinaryGlobal) && isRanger(rangerId) && !isRanger(ordinaryId),
                        "Explicit original recruits are missing, dead, or have incorrect identities.");
                }
                else
                {
                var units = GameUnitManagerAPI.Instance.GetUnitsAsSpan();
                int rangerCount = 0, ordinaryCount = 0;
                for (int i = 0; i < units.Length; i++)
                {
                    ref GameUnit unit = ref units[i];
                    if (unit.r_AliveState != AliveState.IsAlive || unit.r_ControllableForPlayerId != 1 || unit.r_UnitChimp != eChimps.CHIMP_TYPE_ARCHER) continue;
                    if (isRanger(i + 1)) { rangerId = i + 1; rangerGlobal = unit.r_GlobalId; rangerCount++; }
                    else { ordinaryId = i + 1; ordinaryGlobal = unit.r_GlobalId; ordinaryCount++; }
                }
                Require(rangerCount == 1 && ordinaryCount == 1, "Visual audit needs the two exact surviving paid recruits.");
                }
            }
            sprites.VisualFrameObserved += Observe;
            started = true;
            deadline = UnityEngine.Time.realtimeSinceStartup + 60;
            lastFrameTime = UnityEngine.Time.realtimeSinceStartup;
            lastTick = Director.instance.getSimTickCount();
            initialRangerHealth = GameUnitManagerAPI.Instance.GetCurrentHealth(rangerId);
            if (!requireSmoothAssets) stage = 2;
            else
            {
                lock (engineLock)
                {
                    Require(GameUnitManagerAPI.Instance.TryGetUnitById(rangerId, out GameUnit* ranger), "Original Ranger disappeared during setup.");
                    GamePlayerManagerAPI.Instance.SetPlayerTeam(1, 1);
                    GamePlayerManagerAPI.Instance.SetPlayerTeam(2, 2);
                    FindClearTile(ranger->r_CurrentTilePositionX, ranger->r_CurrentTilePositionY, 1, 3, out int x, out int y);
                    int tile = GameTileManagerAPI.Instance.GetTileId(x, y);
                    meleeOpponentType = SelectRecoveryOpponent();
                    meleeOpponent = checked((int)GameUnitManagerAPI.Instance.CreateUnitLocal(2, 2, x, y,
                        GameTileManagerAPI.Instance.GetTileHeight(tile), meleeOpponentType));
                    meleeOpponentGlobal = unchecked((uint)GameUnitManagerAPI.Instance.GetGlobalId(meleeOpponent));
                    Require(meleeOpponent > 0 && meleeOpponentGlobal > 0, "Could not create stock visual-test melee opponent.");
                    stageTick = Director.instance.getSimTickCount(); stage = -1;
                }
            }
            log.LogInfo("RANGER_VISUAL_AUDIT started: Ranger=" + rangerId + "/" + rangerGlobal + ", ordinary=" + ordinaryId + "/" + ordinaryGlobal +
                ", fullMotion=" + requireSmoothAssets + ", nativeHz=" + Director.instance.EngineFrameRate +
                ", targetRenderHz=" + UnityEngine.Application.targetFrameRate + ", RangerHP=" + initialRangerHealth +
                ", recoveryOpponent=" + meleeOpponentType + ", liveOpponentToArcherDamage=" +
                GameUnitManagerAPI.Instance.GetMeleeDamageFromTo(meleeOpponentType, eChimps.CHIMP_TYPE_ARCHER) +
                "; actual simulation/render callbacks only.");
        }

        public void Tick()
        {
            if (!started || done || disposed) return;
            try
            {
                if (failure != null) throw new InvalidOperationException(failure);
                float now = UnityEngine.Time.realtimeSinceStartup;
                maxFrameGap = Math.Max(maxFrameGap, now - lastFrameTime); lastFrameTime = now;
                int currentTick = Director.instance.getSimTickCount();
                maxTickGap = Math.Max(maxTickGap, currentTick - lastTick); lastTick = currentTick;
                if (now > deadline) throw new TimeoutException("Visual motion audit timed out: " + Describe());
                lock (engineLock)
                {
                    if (stage != 4)
                        Require(Live(rangerId, rangerGlobal) && Live(ordinaryId, ordinaryGlobal), "A recruit died before the controlled native death stage.");
                    if (stage == 0)
                    {
                        Require(GameUnitManagerAPI.Instance.GetCurrentHealth(rangerId) > initialRangerHealth / 2,
                            "Visual recovery evidence was not collected before the real fight consumed half of Ranger health: " + Describe());
                        ObserveHeldRecoveryPose();
                    }
                    if (stage == -1 && Director.instance.getSimTickCount() >= stageTick + 8)
                    {
                        Require(Live(meleeOpponent, meleeOpponentGlobal), "Visual-test melee opponent failed to initialize.");
                        var tribes = GameTribeManagerAPI.Instance;
                        rangerTribe = checked((int)tribes.Create(1)); meleeOpponentTribe = checked((int)tribes.Create(2));
                        Require(rangerTribe > 0 && meleeOpponentTribe > 0 && tribes.AssignUnit(rangerTribe, rangerId) &&
                            tribes.AssignUnit(meleeOpponentTribe, meleeOpponent) &&
                            GameUnitManagerAPI.Instance.TryGetUnitById(rangerId, out GameUnit* rangerSquad) && rangerSquad->r_TribeId == rangerTribe &&
                            GameUnitManagerAPI.Instance.TryGetUnitById(meleeOpponent, out GameUnit* opponentSquad) && opponentSquad->r_TribeId == meleeOpponentTribe,
                            "Could not assign exact initialized visual-test squads.");
                        Require(tribes.AttackUnit(rangerTribe, meleeOpponent) && tribes.AttackUnit(meleeOpponentTribe, rangerId), "Stock reciprocal visual-test attack order failed.");
                        stage = 0;
                    }
                    if (stage == 0 && primary.Count >= 12 && alternate.Count >= 12 && primary.Contains(23) && alternate.Contains(23) && RecoveryProven())
                    {
                        // Combat opponents are expendable fixture entities. End their combat through
                        // native lethal damage so that a real move order can be observed without interruption.
                        if (Live(meleeOpponent, meleeOpponentGlobal))
                            GameUnitManagerAPI.Instance.DamageUnitMelee(ordinaryId, meleeOpponent, 1000000);
                        Require(GameUnitManagerAPI.Instance.TryGetUnitById(rangerId, out GameUnit* ranger), "Ranger disappeared before movement audit.");
                        startX = ranger->r_CurrentTilePositionX; startY = ranger->r_CurrentTilePositionY;
                        // Exactly the stock camera-target handler, scoped to this batch/nosound
                        // fixture. It updates the game camera and culling bounds, without OS input,
                        // sprite assignment, zoom, display preferences, or unit-state writes.
                        GameData.Instance.SetCameraFromGameState(new EngineInterface.PlayState {
                            camera_target_x = checked((short)startX), camera_target_y = checked((short)startY), camera_target_z = -123, camera_target_flat = 0
                        });
                        stageTick = Director.instance.getSimTickCount(); stage = 30;
                        log.LogInfo("RANGER_VISUAL_AUDIT stock camera target=" + startX + "," + startY + "; no zoom/config changes; " + ViewportStatus());
                    }
                    if (stage == 30 && Director.instance.getSimTickCount() >= stageTick + 2)
                    {
                        IssueWalkingLeg(); stage = 1;
                    }
                    if (stage == 1)
                    {
                        Require(GameUnitManagerAPI.Instance.TryGetUnitById(rangerId, out GameUnit* walkingRanger), "Ranger disappeared during native walking audit.");
                        maxTravelFromStart = Math.Max(maxTravelFromStart,
                            Math.Abs(walkingRanger->r_CurrentTilePositionX - startX) + Math.Abs(walkingRanger->r_CurrentTilePositionY - startY));
                        if (walk.Count >= 16 && maxTravelFromStart >= 4)
                        {
                            GameTribeManagerAPI.Instance.Stop(rangerTribe);
                            stage = 2;
                        }
                        else if (walkingRanger->r_CurrentTilePositionX == walkTargetX && walkingRanger->r_CurrentTilePositionY == walkTargetY)
                        {
                            Require(walkingLegs < 6, "Six native walking legs completed without full pose/travel evidence: " + Describe());
                            IssueWalkingLeg();
                        }
                    }
                    if (stage == 2)
                    {
                        // Paid recruits originally rally to different barracks, which may be on
                        // opposite sides of the viewport. Walk the exact ordinary control into
                        // the Ranger's area and require real render callbacks before both deaths.
                        Require(GameUnitManagerAPI.Instance.TryGetUnitById(rangerId, out GameUnit* ranger), "Ranger disappeared before control rendezvous.");
                        FindClearTile(ranger->r_CurrentTilePositionX, ranger->r_CurrentTilePositionY, 2, 3, out controlTargetX, out controlTargetY);
                        var tribes = GameTribeManagerAPI.Instance;
                        ordinaryTribe = checked((int)tribes.Create(1));
                        Require(ordinaryTribe > 0 && tribes.AssignUnit(ordinaryTribe, ordinaryId) && tribes.MoveTo(ordinaryTribe, controlTargetX, controlTargetY),
                            "Native ordinary-control rendezvous order was rejected.");
                        stageTick = Director.instance.getSimTickCount(); stage = 20;
                        log.LogInfo("RANGER_VISUAL_AUDIT walking exact ordinary control to " + controlTargetX + "," + controlTargetY + "; " + Describe());
                    }
                    if (stage == 20 && GameUnitManagerAPI.Instance.TryGetUnitById(ordinaryId, out GameUnit* ordinaryMoving) &&
                        ordinaryMoving->r_CurrentTilePositionX == controlTargetX && ordinaryMoving->r_CurrentTilePositionY == controlTargetY &&
                        ordinaryRenderTick >= stageTick && sprites.HasVisualBinding(rangerId))
                    {
                        GameTribeManagerAPI.Instance.Stop(ordinaryTribe);
                        Require(GameUnitManagerAPI.Instance.TryGetUnitById(rangerId, out GameUnit* ranger), "Ranger disappeared before death audit.");
                        FindClearTile(ranger->r_CurrentTilePositionX, ranger->r_CurrentTilePositionY, 4, 8, out int x, out int y);
                        int tile = GameTileManagerAPI.Instance.GetTileId(x, y);
                        attackerId = checked((int)GameUnitManagerAPI.Instance.CreateUnitLocal(2, 2, x, y,
                            GameTileManagerAPI.Instance.GetTileHeight(tile), eChimps.CHIMP_TYPE_SWORDSMAN));
                        attackerGlobal = unchecked((uint)GameUnitManagerAPI.Instance.GetGlobalId(attackerId));
                        Require(attackerId > 0 && attackerGlobal > 0, "Could not create the stock lethal-damage attacker.");
                        stageTick = Director.instance.getSimTickCount();
                        stage = 3;
                    }
                    if (stage == 3 && Director.instance.getSimTickCount() >= stageTick + 2)
                    {
                        Require(Live(attackerId, attackerGlobal), "Native lethal-damage attacker failed to initialize.");
                        var api = GameUnitManagerAPI.Instance;
                        Require(api.DamageUnitMelee(attackerId, rangerId, 1000000), "Native lethal melee did not kill Ranger.");
                        Require(api.DamageUnitMelee(attackerId, ordinaryId, 1000000), "Native lethal melee did not kill ordinary Archer.");
                        Require(api.TryGetUnitById(rangerId, out GameUnit* ranger) && ranger->r_CurrentHealth == 0 && ranger->r_AIState == 113 && isRanger(rangerId),
                            "Actual native Ranger death did not enter113 with identity retained.");
                        Require(api.TryGetUnitById(ordinaryId, out GameUnit* ordinary) && ordinary->r_CurrentHealth == 0 && ordinary->r_AIState == 113 && !isRanger(ordinaryId),
                            "Ordinary native death control did not enter113 unchanged.");
                        stage = 4;
                        log.LogInfo("RANGER_VISUAL_AUDIT actual lethal native melee: both units entered113; no direct state/HP/animation writes.");
                    }
                    if (stage == 4 && rangerCorpse && ordinaryCorpse)
                    {
                        Require(rangerDeath.Count >= 12 && rangerDeath.Contains(23), "Ranger did not display a multi-pose fall through the final donor frame.");
                        Require(ordinaryDeath.Count >= 12, "Ordinary control did not show its unchanged native death sequence.");
                        Finish(true, "Full donor-motion/native-death lifecycle observed; " + Describe());
                        return;
                    }
                    if (now >= nextLog) { log.LogInfo("RANGER_VISUAL_AUDIT waiting: " + Describe()); nextLog = now + 5; }
                }
            }
            catch (Exception error) { Finish(false, error.Message); }
        }

        private void Observe(int unitId, uint global, bool privateSprite, int state, int nativeIndex, int selectedIndex)
        {
            if (disposed || done) return;
            if (unitId == ordinaryId && global == ordinaryGlobal)
            {
                ordinaryRenderEvents++; ordinaryRenderTick = Director.instance.getSimTickCount();
                if (privateSprite || selectedIndex != nativeIndex) { failure = "Ordinary Archer acquired a custom visual frame."; return; }
                if (state == 113 && nativeIndex >= 1368 && nativeIndex <= 1559) ordinaryDeath.Add((nativeIndex - 1368) / 8);
                if (state == 110) ordinaryCorpse = true;
                return;
            }
            if (unitId != rangerId || global != rangerGlobal) return;
            rangerRenderEvents++; rangerRenderTick = Director.instance.getSimTickCount();
            if (!privateSprite) { failure = "Exact Ranger identity lost private art during state=" + state; return; }
            if (selectedIndex >= 3000 && selectedIndex < 3192) primary.Add((selectedIndex - 3000) / 8);
            if (selectedIndex >= 3200 && selectedIndex < 3392) alternate.Add((selectedIndex - 3200) / 8);
            if (stage == 0) ObserveRenderedRecovery(state, selectedIndex);
            if (selectedIndex >= 3400 && selectedIndex < 3528)
            {
                walk.Add((selectedIndex - 3400) / 8);
                if (nativeIndex >= 0 && nativeIndex < 256 && walkingBanks.Add(nativeIndex / 128))
                    log.LogInfo("RANGER_VISUAL_AUDIT native walking bank=" + (nativeIndex / 128) + ", nativeIndex=" + nativeIndex +
                        ", selected=" + selectedIndex + ", unit=" + unitId + "/" + global + "; " + UnitStatus(unitId));
            }
            if (state == 113)
            {
                if (selectedIndex < 1176 || selectedIndex > 1367 || selectedIndex != nativeIndex - 192)
                { failure = "Lethal melee did not route to the corresponding real donor death pose."; return; }
                rangerDeath.Add((selectedIndex - 1176) / 8);
            }
            if (state == 110)
            {
                if (selectedIndex < 1360 || selectedIndex > 1367) { failure = "Ranger fade did not retain the final corpse pose."; return; }
                rangerCorpse = true;
            }
        }

        private void ObserveRenderedRecovery(int state, int selectedIndex)
        {
            lock (engineLock)
            {
                if (!GameUnitManagerAPI.Instance.TryGetUnitById(rangerId, out GameUnit* unit) || unit == null || unit->r_GlobalId != rangerGlobal) return;
                byte* p = (byte*)unit;
                uint clock = *(uint*)(p + 0x3C), phaseClock = *(uint*)(p + 0x38);
                int phase = checked((int)unit->r_AnimationTimer);
                bool alternateFrame = state == 106 && *(ushort*)(p + 0x37C) == 1 && selectedIndex >= 3200 && selectedIndex < 3392;
                uint start = alternateFrame ? phaseClock - (uint)(phase < 4 ? phase * 4 : 16 + (phase - 4) * 16) : 0;
                if (renderedAlternateActive && (!alternateFrame || start != renderedAlternateStart))
                {
                    // Accept only a whole, ordered real-render cycle, ending at the native
                    // transition. Seeing frame23 once while still in recovery is insufficient.
                    if (renderedAlternateMonotonic && renderedAlternateSamples.Count == 24 && renderedAlternateLastSample == 23 &&
                        renderedAlternateLastClock >= renderedFinalFirstClock + sprites.ExpectedAlternateFinalPoseHoldUpdates - 1 &&
                        recoveryRuntime.TryGetMetrics(rangerGlobal, out RangerMeleeRecoveryMetrics metrics) &&
                        metrics.LastAlternateStartClock == renderedAlternateStart && metrics.LastAlternateTotalUpdates == 48 &&
                        metrics.LastAlternateRecoveryUpdates == 32 && metrics.LastAlternateEndClock <= clock)
                    {
                        completedRenderedRecoveryCycles++;
                        finalPoseObservedUpdates = (int)(renderedAlternateLastClock - renderedFinalFirstClock + 1);
                        log.LogInfo("RANGER_VISUAL_RECOVERY completed: ordered24 poses, total48/recovery32 updates, finalPoseObservedUpdates=" +
                            finalPoseObservedUpdates + ", expectedFinalPoseHold=" + sprites.ExpectedAlternateFinalPoseHoldUpdates +
                            ", atlasHitSample=" + sprites.AlternateMeleeHitSample + ", nativeCycle=" + renderedAlternateStart + ".." + metrics.LastAlternateEndClock);
                    }
                    else log.LogInfo("RANGER_VISUAL_RECOVERY incomplete render evidence: start=" + renderedAlternateStart +
                        ", poses=" + renderedAlternateSamples.Count + ", monotonic=" + renderedAlternateMonotonic +
                        ", last=" + renderedAlternateLastSample + ", finalObservedClockSpan=" +
                        (renderedAlternateLastClock >= renderedFinalFirstClock ? renderedAlternateLastClock - renderedFinalFirstClock : 0));
                    renderedAlternateActive = false;
                }
                if (!alternateFrame) return;
                int sample = (selectedIndex - 3200) / 8;
                if (!renderedAlternateActive)
                {
                    renderedAlternateActive = true; renderedAlternateStart = start;
                    renderedAlternateSamples.Clear(); renderedAlternateMonotonic = sample == 0;
                    renderedAlternateLastSample = -1; renderedFinalFirstClock = 0;
                }
                if (sample < renderedAlternateLastSample) renderedAlternateMonotonic = false;
                if (sample == 23 && renderedAlternateLastSample != 23) renderedFinalFirstClock = clock;
                renderedAlternateSamples.Add(sample); renderedAlternateLastSample = sample; renderedAlternateLastClock = clock;
            }
        }

        private void ObserveHeldRecoveryPose()
        {
            // Assignment callbacks intentionally fire only when a frame changes.
            // A held final pose is proven by reading the actual bound SpriteRenderer,
            // never by reassigning a sprite or forcing extra observer events.
            if (!renderedAlternateActive || renderedAlternateLastSample != 23 ||
                !sprites.TryGetAppliedVisualFrame(rangerId, rangerGlobal, out int selected) || selected < 3384 || selected >= 3392 ||
                !GameUnitManagerAPI.Instance.TryGetUnitById(rangerId, out GameUnit* unit) || unit == null || unit->r_GlobalId != rangerGlobal ||
                unit->r_AIState != 106 || *(ushort*)((byte*)unit + 0x37C) != 1 || unit->r_AnimationTimer != 5) return;
            uint clock = *(uint*)((byte*)unit + 0x3C);
            if (clock >= renderedAlternateLastClock) renderedAlternateLastClock = clock;
        }

        private bool RecoveryProven()
        {
            if (completedRenderedRecoveryCycles == 0 || !recoveryRuntime.TryGetMetrics(rangerGlobal, out RangerMeleeRecoveryMetrics m)) return false;
            Require(m.CompletedAlternates > 0 && m.LastAlternateTotalUpdates == 48 && m.LastAlternateRecoveryUpdates == 32,
                "Alternate recovery did not complete the native48/32-update schedule: " + RecoveryStatus());
            // Damage is produced by native195170, ahead of the animation FSM. Measure its
            // real event cadence during the stretched recovery and native ordinary combat.
            Require(m.RecoveryDamageIntervals >= 8 && m.BaselineDamageIntervals >= 8 && m.OrdinaryDamageIntervals >= 8,
                "Insufficient natural melee damage intervals for recovery/control comparison: " + RecoveryStatus());
            Require(m.RecoveryDamageMin == 1 && m.RecoveryDamageMax == 1 &&
                m.BaselineDamageMin == 1 && m.BaselineDamageMax == 1 && m.OrdinaryDamageMin == 1 && m.OrdinaryDamageMax == 1,
                "Native natural melee damage cadence changed or was not continuously observable: " + RecoveryStatus());
            return true;
        }

        private string RecoveryStatus()
        {
            if (recoveryRuntime == null || !recoveryRuntime.TryGetMetrics(rangerGlobal, out RangerMeleeRecoveryMetrics m)) return "unavailable";
            return "cycles=" + m.CompletedAlternates + ", renderedComplete=" + completedRenderedRecoveryCycles +
                ", lastTotal/Recovery=" + m.LastAlternateTotalUpdates + "/" + m.LastAlternateRecoveryUpdates +
                ", finalPoseObservedUpdates=" + finalPoseObservedUpdates + ", expectedFinalPoseHold=" + sprites.ExpectedAlternateFinalPoseHoldUpdates +
                ", atlasHitSample=" + sprites.AlternateMeleeHitSample + ", damageIntervals recovery=" + m.RecoveryDamageIntervals +
                ":" + m.RecoveryDamageMin + ".." + m.RecoveryDamageMax + ", baseline=" + m.BaselineDamageIntervals + ":" +
                m.BaselineDamageMin + ".." + m.BaselineDamageMax + ", ordinaryGlobal=" + m.OrdinaryControlGlobal + ":" +
                m.OrdinaryDamageIntervals + ":" + m.OrdinaryDamageMin + ".." + m.OrdinaryDamageMax;
        }

        private static bool Live(int id, uint global) => GameUnitManagerAPI.Instance.TryGetUnitById(id, out GameUnit* unit) &&
            unit != null && unit->r_GlobalId == global && unit->r_AliveState == AliveState.IsAlive && unit->r_CurrentHealth > 0;
        private eChimps SelectRecoveryOpponent()
        {
            var api = GameUnitManagerAPI.Instance;
            // A Swordsman deals100/update in the live defaults:96 animation updates
            // would legitimately consume over half of this wounded paid Ranger's HP.
            // Pick a real stock melee soldier using the live tables, keeping both
            // actors alive for a complete cycle. This never modifies either's stats.
            foreach (eChimps type in new[] { eChimps.CHIMP_TYPE_PIKEMAN, eChimps.CHIMP_TYPE_SPEARMAN })
            {
                int incoming = api.GetMeleeDamageFromTo(type, eChimps.CHIMP_TYPE_ARCHER);
                int outgoing = api.GetMeleeDamageFromTo(RangerBalancePolicy.MeleeDamageSource, type);
                if (incoming > 0 && (long)incoming * 128 < initialRangerHealth / 2 && outgoing > 0 &&
                    (long)outgoing * 128 < api.GetDefaultHealth(type))
                {
                    log.LogInfo("RANGER_VISUAL_AUDIT recovery opponent=" + type + ", nativeHP=" + api.GetDefaultHealth(type) +
                        ", incomingDamage=" + incoming + ", RangerDamage=" + outgoing + ";128-update survival budget, unchanged native stats.");
                    return type;
                }
            }
            throw new InvalidOperationException("No stock Pikeman/Spearman has a safe128-update recovery-proof budget under the current live balance tables.");
        }
        private static void FindClearTile(int originX, int originY, int min, int max, out int x, out int y)
        {
            var tiles = GameTileManagerAPI.Instance;
            for (int radius = min; radius <= max; radius++)
                for (int dx = -radius; dx <= radius; dx++)
                    for (int dy = -radius; dy <= radius; dy++)
                    {
                        if (Math.Max(Math.Abs(dx), Math.Abs(dy)) != radius) continue;
                        x = originX + dx; y = originY + dy;
                        if (!tiles.IsTileInsideMapBounds(x, y)) continue;
                        int tile = tiles.GetTileId(x, y);
                        if (tiles.IsTileWalkableAndUnoccupied(tile) && tiles.GetTileUnitId(tile) == 0) return;
                    }
            throw new InvalidOperationException("No clear tile for the bounded visual-motion fixture.");
        }
        private void IssueWalkingLeg()
        {
            Require(GameUnitManagerAPI.Instance.TryGetUnitById(rangerId, out GameUnit* ranger), "Ranger disappeared before walking order.");
            int x = ranger->r_CurrentTilePositionX, y = ranger->r_CurrentTilePositionY;
            FindVisibleWalkingTile(x, y, out walkTargetX, out walkTargetY);
            Require(GameTribeManagerAPI.Instance.MoveTo(rangerTribe, walkTargetX, walkTargetY), "Stock move command rejected.");
            walkingLegs++;
            log.LogInfo("RANGER_VISUAL_AUDIT native gait leg=" + walkingLegs + ", from=" + x + "," + y +
                ", destination=" + walkTargetX + "," + walkTargetY + "; " + ViewportStatus());
        }
        private static string ViewportStatus() => "screenCentre=" + GameMap.instance.ScreenCentreTileX + "," + GameMap.instance.ScreenCentreTileY +
            ", cachedRenderBounds=" + GameMap.instance.cachedRenderBoundsLeft + "," + GameMap.instance.cachedRenderBoundsRight + "," +
            GameMap.instance.cachedRenderBoundsTop + "," + GameMap.instance.cachedRenderBoundsBottom;

        private static void FindVisibleWalkingTile(int originX, int originY, out int x, out int y)
        {
            // Use the same read-only row/column bounds passed to DLL_RunTick for
            // native visual culling. Keep each short leg inside them; the stock
            // pathfinder chooses traversable steps (training grounds have building
            // IDs but are legitimately walkable, unlike generic spawn-clear tests).
            var map = GameMap.instance;
            var tiles = GameTileManagerAPI.Instance;
            int centerX = map.ScreenCentreTileX, centerY = map.ScreenCentreTileY;
            Require(tiles.IsTileInsideMapBounds(centerX, centerY), "Native viewport center is unavailable for the real-render movement test.");
            x = y = 0;
            int best = int.MaxValue;
            for (int dx = -8; dx <= 8; dx++)
                for (int dy = -8; dy <= 8; dy++)
                {
                    int steps = Math.Max(Math.Abs(dx), Math.Abs(dy));
                    if (steps < 4) continue;
                    int targetX = originX + dx, targetY = originY + dy;
                    if (!tiles.IsTileInsideMapBounds(targetX, targetY)) continue;
                    int targetTile = tiles.GetTileId(targetX, targetY);
                    if (!tiles.IsTileWalkableAndUnoccupied(targetTile) || tiles.GetTileUnitId(targetTile) != 0) continue;
                    int score = (targetX - centerX) * (targetX - centerX) + (targetY - centerY) * (targetY - centerY);
                    if (score >= best) continue;
                    bool clear = true;
                    for (int step = 1; step <= steps; step++)
                    {
                        int sx = originX + (int)Math.Round((double)dx * step / steps);
                        int sy = originY + (int)Math.Round((double)dy * step / steps);
                        if (!tiles.IsTileInsideMapBounds(sx, sy)) { clear = false; break; }
                        map.mapGameTileToTilemapCoord(sx, sy, out int mx, out int my);
                        var mapped = map.getMapTile(mx, my);
                        int margin = step == steps ? 2 : 0;
                        if (mapped == null || mapped.column < map.cachedRenderBoundsLeft + margin || mapped.column > map.cachedRenderBoundsRight - margin ||
                            mapped.row < map.cachedRenderBoundsTop + margin || mapped.row > map.cachedRenderBoundsBottom - margin)
                        { clear = false; break; }
                    }
                    if (clear) { best = score; x = targetX; y = targetY; }
                }
            Require(best != int.MaxValue, "No clear4–8tile destination inside actual native render bounds: origin=" + originX + "," + originY + "; " + ViewportStatus());
        }
        private string Describe() => "stage=" + stage + ", primary=" + primary.Count + "/last=" + primary.Contains(23) +
            ", alternate=" + alternate.Count + "/last=" + alternate.Contains(23) + ", gait=" + walk.Count + ", nativeWalkingBanks=" + string.Join(",", walkingBanks) +
            ", nativeWalkingLegs=" + walkingLegs + ", maxPhysicalTravel=" + maxTravelFromStart +
            ", recovery[" + RecoveryStatus() + "]" +
            ", RangerFall=" + rangerDeath.Count + ", ordinaryFall=" + ordinaryDeath.Count + ", corpses=" + rangerCorpse + "/" + ordinaryCorpse +
            ", nativeHz=" + Director.instance.EngineFrameRate + ", maxRenderGapMs=" + (maxFrameGap * 1000).ToString("F1") + ", maxNativeTickGap=" + maxTickGap +
            ", Ranger[" + UnitStatus(rangerId) + ", renders=" + rangerRenderEvents + ", renderTick=" + rangerRenderTick + ", " + sprites.DescribeVisualBinding(rangerId) + "]" +
            ", ordinary[" + UnitStatus(ordinaryId) + ", renders=" + ordinaryRenderEvents + ", renderTick=" + ordinaryRenderTick + ", " + sprites.DescribeVisualBinding(ordinaryId) + "]";
        private static string UnitStatus(int id)
        {
            if (!GameUnitManagerAPI.Instance.TryGetUnitById(id, out GameUnit* unit) || unit == null) return "missing";
            byte* p = (byte*)unit;
            return "global=" + unit->r_GlobalId + ", type=" + (int)unit->r_UnitChimp + ", hp=" + unit->r_CurrentHealth + ", ai=" + unit->r_AIState + ", phase=" + unit->r_AnimationTimer +
                ", variant=" + *(ushort*)(p + 0x37C) + ", clock=" + *(uint*)(p + 0x3C) + "/" + *(uint*)(p + 0x38) + "/delay=" + *(int*)(p + 0x40) +
                ", movementBankBase=" + *(uint*)(p + 0x04) + ", movementMode=" + *(uint*)(p + 0x2C) + ", gaitPhase=" + *(short*)(p + 0x37A) +
                ", movementInterval=" + (unit->r_CurrentSpeed2 + unchecked((short)unit->r_SpeedBonus) + unchecked((short)unit->r_PathPlanRelated1) + 1) +
                ", tile=" + unit->r_CurrentTilePositionX + "," + unit->r_CurrentTilePositionY;
        }
        private static void Require(bool ok, string message) { if (!ok) throw new InvalidOperationException(message); }
        private void Finish(bool success, string details)
        {
            if (done) return;
            done = true; log.LogInfo("RANGER_VISUAL_AUDIT_" + (success ? "PASS: " : "FAIL: ") + details);
            Dispose(); complete(success, details);
        }
        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            if (started) sprites.VisualFrameObserved -= Observe;
        }
    }
}
