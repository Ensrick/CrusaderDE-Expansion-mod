using BepInEx.Logging;
using SHCDESE.API;
using SHCDESE.Interop;
using SHCDESE.Interop.Enums;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;

namespace RangerPrototype
{
    /// <summary>
    /// Destructive, silent extension of the disposable fixture AFTER its save/economy
    /// assertions. Stock spawn, tribe and attack APIs create four natural fight pairs.
    /// Never writes AI state, animation phase, location or HP. Queue evidence is read
    /// back from the native command buffer; this is not an audible playback test.
    /// </summary>
    public sealed unsafe class HeadlessCombatAudioAudit : IDisposable
    {
        private readonly ManualLogSource log;
        private readonly NativeRangerRecruitment recruitment;
        private readonly RangerCombatAudioRuntime audio;
        private readonly Func<int, bool> isRanger;
        private readonly Action<bool, string> complete;
        private readonly Action<int> tagFixtureRanger;
        private readonly object engineLock;
        private readonly Dictionary<int, Actor> actors = new Dictionary<int, Actor>();
        private readonly List<Pair> pairs = new List<Pair>();
        private int stage, firstTick;
        private float deadline, nextLog;
        private string failure;
        private bool started, disposed, done;
        private uint originalRangerHealth, originalOrdinaryHealth;
        public int OriginalRangerId { get; private set; }
        public int OriginalOrdinaryArcherId { get; private set; }
        public uint OriginalRangerGlobal { get; private set; }
        public uint OriginalOrdinaryArcherGlobal { get; private set; }

        public HeadlessCombatAudioAudit(ManualLogSource log, NativeRangerRecruitment recruitment,
            RangerCombatAudioRuntime audio, Func<int, bool> isRanger, Action<bool, string> complete,
            Action<int> tagFixtureRanger = null)
        {
            if (!UnityEngine.Application.isBatchMode || Array.IndexOf(Environment.GetCommandLineArgs(), "-nosound") < 0)
                throw new InvalidOperationException("Combat audio audit requires an isolated Unity batch run with -nosound.");
            this.log = log; this.recruitment = recruitment; this.audio = audio;
            this.isRanger = isRanger; this.complete = complete; this.tagFixtureRanger = tagFixtureRanger;
            engineLock = typeof(global::EngineInterface).GetField("threadLock", BindingFlags.Static | BindingFlags.NonPublic).GetValue(null);
        }

        public void Start()
        {
            if (started || disposed) throw new InvalidOperationException("Combat audit already started or disposed.");
            if (recruitment == null || audio == null || tagFixtureRanger == null)
                throw new InvalidOperationException("Combat audio runtimes or batch-only Ranger identity callback are unavailable.");
            if (GameNetworkAPI.IsMultiplayerGame() || !Director.instance.SimRunning)
                throw new InvalidOperationException("Combat audit requires the disposable running singleplayer fixture.");
            lock (engineLock)
            {
                var units = GameUnitManagerAPI.Instance.GetUnitsAsSpan();
                int rangerId = 0, ordinaryId = 0, customCount = 0, ordinaryCount = 0;
                for (int i = 0; i < units.Length; i++)
                {
                    var unit = units[i];
                    if (unit.r_AliveState != AliveState.IsAlive || unit.r_UnitChimp != eChimps.CHIMP_TYPE_ARCHER || unit.r_ControllableForPlayerId != 1) continue;
                    if (isRanger(i + 1)) { rangerId = i + 1; customCount++; }
                    else { ordinaryId = i + 1; ordinaryCount++; }
                }
                Require(customCount == 1 && ordinaryCount == 1, "Combat audit expects exactly the two original fixture Archers, one tagged Ranger.");
                GamePlayerManagerAPI.Instance.SetPlayerTeam(1, 1);
                GamePlayerManagerAPI.Instance.SetPlayerTeam(2, 2);
                Require(!GamePlayerManagerAPI.Instance.IsPlayerAlliedTo(1, 2), "Combat fixture could not establish opposing teams.");
                OriginalRangerId = rangerId; OriginalOrdinaryArcherId = ordinaryId;
                Require(units.Length >= Math.Max(rangerId, ordinaryId), "Original native unit IDs are outside the array.");
                OriginalRangerGlobal = units[rangerId - 1].r_GlobalId;
                OriginalOrdinaryArcherGlobal = units[ordinaryId - 1].r_GlobalId;
                originalRangerHealth = units[rangerId - 1].r_CurrentHealth;
                originalOrdinaryHealth = units[ordinaryId - 1].r_CurrentHealth;
                int first = SpawnDistant(1, true);
                AddPair("Ranger-Swordsman", first, SpawnNear(first, 2, false));
                first = SpawnDistant(1, false, eChimps.CHIMP_TYPE_ARCHER);
                AddPair("Archer-Swordsman", first, SpawnNear(first, 2, false));
                first = SpawnDistant(1, true);
                AddPair("Ranger-Ranger", first, SpawnNear(first, 2, true));
                first = SpawnDistant(1, false);
                AddPair("Swordsman-Swordsman", first, SpawnNear(first, 2, false));
                firstTick = Director.instance.getSimTickCount();
            }
            audio.StateObserved += ObserveState;
            audio.NativeEffectQueued += ObserveNativeEffect;
            started = true;
            deadline = UnityEngine.Time.realtimeSinceStartup + 55;
            log.LogInfo("RANGER_COMBAT_AUDIO_AUDIT started: four isolated natural fight pairs; native command16 readback; -nosound; native spawn/tribe/attack APIs only. " + Describe());
        }

        public void Tick()
        {
            if (!started || done || disposed) return;
            try
            {
                if (failure != null) throw new InvalidOperationException(failure);
                float now = UnityEngine.Time.realtimeSinceStartup;
                if (now > deadline) throw new TimeoutException("Combat audio pair audit timed out: " + Describe());
                lock (engineLock)
                {
                    if (stage == 0)
                    {
                        if (Director.instance.getSimTickCount() < firstTick + 8) return;
                        foreach (Actor actor in actors.Values)
                            Require(IsLive(actor), "A native combat fixture soldier failed to initialize: " + actor.Id);
                        var tribes = GameTribeManagerAPI.Instance;
                        // Native initialization can assign a unit's initial tribe. Build
                        // our explicit squads afterward, then verify membership before orders.
                        foreach (Actor actor in actors.Values)
                        {
                            Require(GameUnitManagerAPI.Instance.TryGetUnitById(actor.Id, out GameUnit* unit), "Combat soldier disappeared before orders.");
                            actor.Tribe = checked((int)tribes.Create(unit->r_ControllableForPlayerId));
                            Require(actor.Tribe > 0 && tribes.AssignUnit(actor.Tribe, actor.Id) && unit->r_TribeId == actor.Tribe,
                                "Could not establish the exact initialized combat squad: " + actor.Id);
                        }
                        foreach (Pair pair in pairs)
                        {
                            Require(tribes.AttackUnit(pair.Left.Tribe, pair.Right.Id) && tribes.AttackUnit(pair.Right.Tribe, pair.Left.Id),
                                "Native attack order was rejected for " + pair.Name);
                        }
                        stage = 1;
                    }
                    if (actors.Values.All(Passed))
                    {
                        VerifyOriginals();
                        // These eight actors were created only by this disposable audit.
                        // Remove them by the native deletion API after collecting evidence,
                        // so later visual tests inherit the original paid recruits untouched.
                        string evidence = Describe();
                        foreach (Actor actor in actors.Values)
                            if (IsLive(actor)) GameUnitManagerAPI.Instance.DeleteUnit(actor.Id);
                        Finish(true, "four natural fight pairs verified against actual native positional sound records: Ranger/Swordsman, Ranger/Ranger, stock Swordsman/Swordsman, ordinary Archer control; repeated swish145 phase4 and stock clang65/66 timing (extended Ranger alternate: phase4+4nativeupdates); ordinary-versus-ordinary has zero custom effects; original paid identities/HP preserved; eight disposable actors deleted natively; " + evidence);
                        return;
                    }
                    if (now >= nextLog)
                    {
                        log.LogInfo("RANGER_COMBAT_AUDIO_AUDIT waiting: " + Describe());
                        nextLog = now + 5;
                    }
                }
            }
            catch (Exception error) { Finish(false, error.Message); }
        }

        private bool Passed(Actor actor)
        {
            if (actor.MeleeSteps < 6) return false;
            if (actor.Type == 22 && !actor.Ranger) return actor.Custom == 0 && actor.OrdinaryDelayChecks > 0;
            if (actor.Swishes < 2) return false;
            Actor target = actors[actor.TargetId];
            bool steel = target.Ranger || target.Type == 27;
            return !steel || (actor.Clashes >= 2 && actor.Clang65 > 0 && actor.Clang66 > 0 &&
                (!actor.ExtendedRecoverySeen || actor.RecoveryClashes > 0));
        }

        private void ObserveState(CombatAudioStep step)
        {
            if (disposed || done || stage == 0 || !actors.TryGetValue(step.UnitId, out Actor actor) || step.Global != actor.Global || step.State != 106) return;
            if (step.TargetId != actor.TargetId || step.TargetGlobal != actors[actor.TargetId].Global)
            { failure = "Natural fight switched to an unintended target: " + actor.Id + " -> " + step.TargetId; return; }
            // The first entry into106 can still carry the previous state's delay
            // until its first FSM call. Positive phases must retain stock delay3.
            if (actor.Type == 22 && !actor.Ranger && step.Counter > 0)
            {
                if (step.AnimationDelay != 3)
                { failure = "Ordinary Archer's native melee delay changed: " + step.AnimationDelay; return; }
                actor.OrdinaryDelayChecks++;
            }
            if (actor.Ranger && step.Variant == 1 && (step.Counter == 4 || step.Counter == 5) && step.AnimationDelay == 15)
                actor.ExtendedRecoverySeen = true;
            if (!step.Advanced) return;
            actor.MeleeSteps++;
            if (step.Counter == 4) actor.Phase4++;
            if (step.Counter == 5) actor.Phase5++;
        }

        private void ObserveNativeEffect(CombatAudioEvidence evidence)
        {
            if (disposed || done || stage == 0) return;
            CombatAudioStep step = evidence.Step;
            if (!actors.TryGetValue(step.UnitId, out Actor actor))
            {
                if (evidence.Custom) failure = "Custom combat effect escaped the fixture's exact Ranger pairs: " + step.UnitId;
                return;
            }
            if (step.Global != actor.Global || step.TargetId != actor.TargetId || step.TargetGlobal != actors[actor.TargetId].Global)
            { failure = "Native sound identity/target differs from its exact fight pair."; return; }
            bool recoveryTiming = evidence.RecoveryTiming && evidence.Custom && actor.Ranger && step.UnitType == 22 &&
                step.Variant == 1 && step.Counter == 4 && step.AnimationDelay == 15 && step.AnimationElapsed == 4 && evidence.SoundId == 66;
            if (evidence.RecoveryTiming && !recoveryTiming)
            { failure = "Extended recovery sound lacks the exact Ranger/native clock context."; return; }
            if (step.State != 106 || (!step.Advanced && !recoveryTiming) || evidence.TileX != step.TileX || evidence.TileY != step.TileY)
            { failure = "Native sound record escaped the actual melee animation step or tile."; return; }
            Actor target = actors[actor.TargetId];
            bool permittedCustom = actor.Ranger || (actor.Type == 27 && target.Ranger && evidence.SoundId != 145);
            if (evidence.Custom != permittedCustom)
            { failure = "Unexpected custom/stock classification for " + actor.Id + " -> " + target.Id + ", sound=" + evidence.SoundId; return; }
            if (evidence.SoundId == 145 && step.Counter == 4) actor.Swishes++;
            else if ((evidence.SoundId == 65 || evidence.SoundId == 66) && (step.Counter == 5 || recoveryTiming))
            {
                actor.Clashes++;
                if (recoveryTiming) actor.RecoveryClashes++;
                if (actor.Ranger && step.Variant == 1 && step.Counter == 5 && step.AnimationDelay == 15)
                { failure = "Delayed alternate recovery emitted an extra phase5 clang."; return; }
                if (evidence.SoundId == 65) actor.Clang65++; else actor.Clang66++;
            }
            else { failure = "Unexpected native sound/phase pair: sound=" + evidence.SoundId + ", phase=" + step.Counter; return; }
            if (evidence.Custom) actor.Custom++; else actor.Stock++;
            log.LogInfo("RANGER_COMBAT_AUDIO_AUDIT native command16: source=" + actor.Id + "/" + actor.Global + ", target=" + target.Id + "/" + target.Global +
                ", sound=" + evidence.SoundId + ", nativePhase=" + step.Counter + ", variant=" + step.Variant + ", delay=" + step.AnimationDelay +
                ", elapsed=" + step.AnimationElapsed + ", recoveryTiming=" + evidence.RecoveryTiming +
                ", queueIndex=" + evidence.QueueIndex + ", tile=" + evidence.TileX + "," + evidence.TileY + ", custom=" + evidence.Custom +
                ", tick=" + Director.instance.getSimTickCount());
        }

        private void AddPair(string name, int left, int right)
        {
            Actor a = AddActor(left), b = AddActor(right);
            a.TargetId = right; b.TargetId = left;
            pairs.Add(new Pair { Name = name, Left = a, Right = b });
        }
        private Actor AddActor(int id)
        {
            Require(GameUnitManagerAPI.Instance.TryGetUnitById(id, out GameUnit* unit) && unit != null && unit->r_GlobalId != 0, "Native combat actor was not created.");
            var actor = new Actor { Id = id, Global = unit->r_GlobalId, Type = (int)unit->r_UnitChimp, Ranger = isRanger(id) };
            actors.Add(id, actor);
            return actor;
        }

        private int SpawnNear(int anchorId, int owner, bool ranger)
        {
            Require(GameUnitManagerAPI.Instance.TryGetUnitById(anchorId, out GameUnit* anchor) && anchor != null, "Combat anchor disappeared.");
            for (int radius = 1; radius <= 4; radius++)
                for (int dx = -radius; dx <= radius; dx++)
                    for (int dy = -radius; dy <= radius; dy++)
                    {
                        if (Math.Max(Math.Abs(dx), Math.Abs(dy)) != radius) continue;
                        int x = anchor->r_CurrentTilePositionX + dx, y = anchor->r_CurrentTilePositionY + dy;
                        if (ClearTile(x, y)) return Spawn(owner, x, y, ranger);
                    }
            throw new InvalidOperationException("No clear nearby terrain for native combat opponent.");
        }
        private int SpawnDistant(int owner, bool ranger, eChimps ordinaryType = eChimps.CHIMP_TYPE_SWORDSMAN)
        {
            // The native map is centered on400,400, including160-tile test maps.
            // Seek distinct open ground, never teleport a soldier into a fight.
            for (int radius = 30; radius <= 70; radius += 5)
                for (int dx = -radius; dx <= radius; dx += 5)
                    for (int dy = -radius; dy <= radius; dy += 5)
                    {
                        if (Math.Max(Math.Abs(dx), Math.Abs(dy)) != radius) continue;
                        int x = 400 + dx, y = 400 + dy;
                        if (!ClearTile(x, y) || !ClearTile(x + 1, y) || !ClearTile(x, y + 1)) continue;
                        bool distant = true;
                        // Include ALL peasants, lords and prior new actors. An enemy
                        // spawned near the settlement can auto-acquire a peasant before
                        // its explicit attack order, invalidating the intended pair.
                        var existing = GameUnitManagerAPI.Instance.GetUnitsAsSpan();
                        for (int i = 0; i < existing.Length; i++)
                        {
                            ref GameUnit unit = ref existing[i];
                            if (unit.r_GlobalId == 0 || (unit.r_AliveState != AliveState.IsAlive && unit.r_AliveState != AliveState.NeedsInit)) continue;
                            if (Math.Max(Math.Abs(x - unit.r_CurrentTilePositionX), Math.Abs(y - unit.r_CurrentTilePositionY)) < 35)
                            { distant = false; break; }
                        }
                        if (distant) return Spawn(owner, x, y, ranger, ordinaryType);
                    }
            throw new InvalidOperationException("No separate clear terrain for the additional combat pair.");
        }
        private static bool ClearTile(int x, int y)
        {
            var tiles = GameTileManagerAPI.Instance;
            if (!tiles.IsTileInsideMapBounds(x, y)) return false;
            int tile = tiles.GetTileId(x, y);
            return tiles.IsTileWalkableAndUnoccupied(tile) && tiles.GetTileUnitId(tile) == 0;
        }
        private int Spawn(int owner, int x, int y, bool ranger, eChimps ordinaryType = eChimps.CHIMP_TYPE_SWORDSMAN)
        {
            var units = GameUnitManagerAPI.Instance;
            var tiles = GameTileManagerAPI.Instance;
            int id = checked((int)units.CreateUnitLocal(owner, owner, x, y, tiles.GetTileHeight(tiles.GetTileId(x, y)),
                ranger ? eChimps.CHIMP_TYPE_ARCHER : ordinaryType));
            Require(id > 0 && units.GetGlobalId(id) > 0, "Native opponent creation failed.");
            if (ranger)
            {
                tagFixtureRanger(id);
                Require(isRanger(id), "Batch fixture identity callback did not tag its exact native Archer.");
            }
            return id;
        }
        private static bool IsLive(Actor actor) => GameUnitManagerAPI.Instance.TryGetUnitById(actor.Id, out GameUnit* unit) &&
            unit != null && unit->r_GlobalId == actor.Global && unit->r_AliveState == AliveState.IsAlive;

        private void VerifyOriginals()
        {
            var api = GameUnitManagerAPI.Instance;
            Require(api.TryGetUnitById(OriginalRangerId, out GameUnit* ranger) && ranger != null &&
                ranger->r_GlobalId == OriginalRangerGlobal && ranger->r_AliveState == AliveState.IsAlive && isRanger(OriginalRangerId) &&
                ranger->r_CurrentHealth == originalRangerHealth, "Original paid Ranger was changed by unrelated audio fixture combat.");
            Require(api.TryGetUnitById(OriginalOrdinaryArcherId, out GameUnit* ordinary) && ordinary != null &&
                ordinary->r_GlobalId == OriginalOrdinaryArcherGlobal && ordinary->r_AliveState == AliveState.IsAlive && !isRanger(OriginalOrdinaryArcherId) &&
                ordinary->r_CurrentHealth == originalOrdinaryHealth, "Original paid Archer was changed by unrelated audio fixture combat.");
        }

        private string Describe()
        {
            return string.Join("; ", pairs.Select(pair => pair.Name + "[" + DescribeActor(pair.Left) + " | " + DescribeActor(pair.Right) + "]"));
        }
        private static string DescribeActor(Actor actor)
        {
            string result = actor.Id + "/" + actor.Global + ":melee=" + actor.MeleeSteps + ",pre4/5=" + actor.Phase4 + "/" + actor.Phase5 +
                ",swish=" + actor.Swishes + ",clang65/66=" + actor.Clang65 + "/" + actor.Clang66 + ",custom/stock=" + actor.Custom + "/" + actor.Stock + ",extendedRecovery=" + actor.ExtendedRecoverySeen + ",recoveryClangs=" + actor.RecoveryClashes + ",ordinaryDelayChecks=" + actor.OrdinaryDelayChecks;
            if (GameUnitManagerAPI.Instance.TryGetUnitById(actor.Id, out GameUnit* unit) && unit != null)
                result += ",alive=" + (int)unit->r_AliveState + ",AI=" + unit->r_AIState + ",phase=" + unit->r_AnimationTimer + ",target=" + unit->r_AttackingUnitId + ",tribe=" + unit->r_TribeId + ",tile=" + unit->r_CurrentTilePositionX + "," + unit->r_CurrentTilePositionY;
            return result;
        }
        private static void Require(bool condition, string reason) { if (!condition) throw new InvalidOperationException(reason); }
        private void Finish(bool success, string details)
        {
            if (done) return;
            done = true;
            log.LogInfo("RANGER_COMBAT_AUDIO_AUDIT_" + (success ? "PASS: " : "FAIL: ") + details);
            Dispose(); complete(success, details);
        }
        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            if (started)
            {
                audio.StateObserved -= ObserveState;
                audio.NativeEffectQueued -= ObserveNativeEffect;
            }
        }
        private sealed class Actor
        {
            public int Id, Type, Tribe, TargetId, MeleeSteps, Phase4, Phase5, Swishes, Clashes, Clang65, Clang66, Custom, Stock, RecoveryClashes, OrdinaryDelayChecks;
            public uint Global;
            public bool Ranger, ExtendedRecoverySeen;
        }
        private sealed class Pair { public string Name; public Actor Left, Right; }
    }
}
