using BepInEx.Logging;
using R3;
using SHCDESE.API;
using SHCDESE.EventAPI;
using SHCDESE.Interop;
using SHCDESE.Interop.Enums;
using System;
using System.Collections.Generic;

namespace RangerPrototype
{
    /// <summary>Batch-only native damage acceptance. Four stock actors initialize normally,
    /// then the paid Ranger and a real Swordsman damage the same native defenders. Temporary
    /// matrix changes and the exact-actor event subscriber are restored even on failure.
    /// No direct health, type, position, AI, or animation writes.</summary>
    public sealed unsafe class HeadlessSwordsmanDamageAudit : IDisposable
    {
        private readonly ManualLogSource log;
        private readonly Func<int, bool> isRanger;
        private readonly List<Actor> temporary = new List<Actor>();
        private readonly List<Actor> targets = new List<Actor>();
        private Actor ranger, ordinary, swordsman;
        private int firstTick;
        private bool started, disposed;

        public HeadlessSwordsmanDamageAudit(ManualLogSource log, Func<int, bool> isRanger)
        {
            if (!UnityEngine.Application.isBatchMode || Array.IndexOf(Environment.GetCommandLineArgs(), "-nosound") < 0)
                throw new InvalidOperationException("Swordsman damage audit requires the isolated batch -nosound fixture.");
            this.log = log; this.isRanger = isRanger;
        }

        // The recruitment fixture owns EngineInterface.threadLock for all these methods.
        public void Start(int rangerId, int ordinaryId)
        {
            Require(!started && !disposed && !GameNetworkAPI.IsMultiplayerGame() && Director.instance.SimRunning,
                "Swordsman audit requires a new disposable singleplayer fixture.");
            ranger = ReadActor(rangerId); ordinary = ReadActor(ordinaryId);
            Require(isRanger(ranger.Id) && !isRanger(ordinary.Id) && ranger.Owner == ordinary.Owner &&
                ranger.Type == eChimps.CHIMP_TYPE_ARCHER && ordinary.Type == eChimps.CHIMP_TYPE_ARCHER,
                "Swordsman audit did not receive the two original paid recruits.");
            swordsman = Spawn(eChimps.CHIMP_TYPE_SWORDSMAN);
            foreach (eChimps type in new[] { eChimps.CHIMP_TYPE_ARCHER, eChimps.CHIMP_TYPE_SWORDSMAN, eChimps.CHIMP_TYPE_PIKEMAN })
                targets.Add(Spawn(type));
            firstTick = Director.instance.getSimTickCount(); started = true;
            log.LogInfo("RANGER_SWORDSMAN_DAMAGE_AUDIT waiting for four native actors to initialize; paid identities retained; no HP/type writes.");
        }

        public bool Ready => started && Director.instance.getSimTickCount() >= firstTick + 8;

        public Dictionary<uint, uint> Complete()
        {
            Require(Ready && !disposed, "Swordsman audit actors have not completed their initialization interval.");
            var api = GameUnitManagerAPI.Instance;
            uint originalRangerHealth = Live(ranger)->r_CurrentHealth, originalArcherHealth = Live(ordinary)->r_CurrentHealth;
            var archerRows = new Dictionary<eChimps, int>();
            var swordRows = new Dictionary<eChimps, int>();
            foreach (Actor target in targets)
            {
                Live(target);
                archerRows[target.Type] = api.GetMeleeDamageFromTo(eChimps.CHIMP_TYPE_ARCHER, target.Type);
                swordRows[target.Type] = api.GetMeleeDamageFromTo(eChimps.CHIMP_TYPE_SWORDSMAN, target.Type);
            }
            Live(swordsman);
            try
            {
                foreach (Actor target in targets)
                {
                    long ordinaryBefore = Hit(ordinary, target, 0);
                    int liveRow = swordRows[target.Type];
                    if (liveRow > 0)
                        Compare(target, 0, false, "live Sword row=" + liveRow);
                    else
                        Require(Hit(ranger, target, 0) == 0, "Nonpositive live Swordsman row fell back to Archer damage.");

                    // Different values prove target-specific lookup and live re-reading,
                    // rather than a cached row, universal constant, or Archer multiplier.
                    int configured = 137 + targets.IndexOf(target) * 16;
                    api.SetMeleeDamageFromTo(eChimps.CHIMP_TYPE_SWORDSMAN, target.Type, configured);
                    Require(api.GetMeleeDamageFromTo(eChimps.CHIMP_TYPE_SWORDSMAN, target.Type) == configured,
                        "Temporary native matrix setting did not take effect.");
                    Compare(target, 0, false, "configured Sword row=" + configured);
                    Compare(target, 0, true, "configured row plus downstream x1.75");
                    Compare(target, 23, false, "explicit positive23");
                    Compare(target, 23, true, "explicit positive23 plus downstream x1.75");
                    foreach (int disabled in new[] { 0, -1 })
                    {
                        api.SetMeleeDamageFromTo(eChimps.CHIMP_TYPE_SWORDSMAN, target.Type, disabled);
                        Require(Hit(ranger, target, 0) == 0,
                            "Nonpositive Swordsman row must skip native damage instead of resolving the Archer fallback: " + disabled);
                    }
                    // Explicit positive inputs remain meaningful even with a disabled row.
                    Compare(target, 23, false, "explicit positive23 with nonpositive Sword row");
                    api.SetMeleeDamageFromTo(eChimps.CHIMP_TYPE_SWORDSMAN, target.Type, liveRow);
                    Require(Hit(ordinary, target, 0) == ordinaryBefore,
                        "Ordinary Archer damage changed after the Ranger matrix tests: target=" + target.Type);
                    Require(api.GetMeleeDamageFromTo(eChimps.CHIMP_TYPE_ARCHER, target.Type) == archerRows[target.Type],
                        "Ranger damage changed an ordinary Archer matrix cell.");
                }

                Require(Live(ranger)->r_CurrentHealth == originalRangerHealth && Live(ordinary)->r_CurrentHealth == originalArcherHealth,
                    "Temporary damage targets changed one of the original paid recruits.");
                long ordinaryWound = Hit(ordinary, ranger, 0);
                long rangerWound = Hit(ranger, ordinary, 0);
                Require(ordinaryWound > 0 && rangerWound > 0 && Live(ranger)->r_CurrentHealth > 0 && Live(ordinary)->r_CurrentHealth > 0,
                    "Original recruits did not retain bounded native wounds for save/load acceptance.");
                var wounds = new Dictionary<uint, uint>
                {
                    [ranger.Global] = Live(ranger)->r_CurrentHealth,
                    [ordinary.Global] = Live(ordinary)->r_CurrentHealth
                };
                log.LogInfo("RANGER_SWORDSMAN_DAMAGE_AUDIT_PASS: actual native HP deltas match a real same-owner Swordsman against Archer/Swordsman/Pikeman; live and configured137/153/169 rows; downstream x1.75 exactly once; explicit23 retained; nonpositive rows fail closed; ordinary matrix/control unchanged; original paid recruits wounded natively for save/load: ordinaryDamage=" + ordinaryWound + ", RangerDamage=" + rangerWound + ".");
                return wounds;
            }
            finally
            {
                foreach (var row in swordRows) api.SetMeleeDamageFromTo(eChimps.CHIMP_TYPE_SWORDSMAN, row.Key, row.Value);
                foreach (var row in swordRows)
                    Require(api.GetMeleeDamageFromTo(eChimps.CHIMP_TYPE_SWORDSMAN, row.Key) == row.Value,
                        "Could not restore the native Swordsman damage matrix after acceptance.");
                Dispose();
            }
        }

        private void Compare(Actor target, int explicitDamage, bool multiply, string label)
        {
            var api = GameUnitManagerAPI.Instance;
            int rangerEvents = 0, swordEvents = 0, rangerInput = -1, swordInput = -1;
            IDisposable subscriber = null;
            try
            {
                if (multiply)
                    subscriber = UnitR3EventHooks.OnUnitTakeMeleeDamage.Observable.Subscribe(args =>
                    {
                        if (args.Phase != EventHookPhase.Pre || args.DamagedUnitId != target.Id ||
                            (args.AttackingUnitId != ranger.Id && args.AttackingUnitId != swordsman.Id)) return;
                        Actor attacker = args.AttackingUnitId == ranger.Id ? ranger : swordsman;
                        // Mirror a cooperating damage mod: consume positive published damage,
                        // otherwise resolve the real attacker's table, then multiply once.
                        int input = args.Damage > 0 ? args.Damage : api.GetMeleeDamageFromTo(attacker.Type, target.Type);
                        if (attacker == ranger) { rangerEvents++; rangerInput = input; }
                        else { swordEvents++; swordInput = input; }
                        args.Damage = checked((int)((long)input * 7 / 4));
                    });
                long rangerDamage = Hit(ranger, target, explicitDamage);
                long swordDamage = Hit(swordsman, target, explicitDamage);
                Require(rangerDamage > 0 && rangerDamage == swordDamage,
                    "Native melee differs from Swordsman: " + label + ", target=" + target.Type + ", Ranger=" + rangerDamage + ", Sword=" + swordDamage);
                if (multiply)
                    Require(rangerEvents == 1 && swordEvents == 1 && rangerInput > 0 && rangerInput == swordInput,
                        "Downstream modifier did not receive equivalent resolved damage exactly once: " + label +
                        ", Ranger=" + rangerInput + "/events" + rangerEvents + ", Sword=" + swordInput + "/events" + swordEvents);
                log.LogInfo("RANGER_SWORDSMAN_DAMAGE_AUDIT native health: target=" + target.Type + ", " + label +
                    ", Ranger=" + rangerDamage + ", Sword=" + swordDamage +
                    (multiply ? ", downstreamInput=" + rangerInput + ", applications=1each" : ""));
            }
            finally { subscriber?.Dispose(); }
        }

        private long Hit(Actor attacker, Actor target, int damage)
        {
            Live(attacker);
            uint before = Live(target)->r_CurrentHealth;
            GameUnitManagerAPI.Instance.DamageUnitMelee(attacker.Id, target.Id, damage);
            GameUnit* victim = Live(target);
            Require(victim->r_CurrentHealth > 0 && victim->r_CurrentHealth <= before,
                "Damage acceptance exhausted or increased a native target's health: " + target.Type);
            return (long)before - victim->r_CurrentHealth;
        }

        private Actor Spawn(eChimps type)
        {
            var api = GameUnitManagerAPI.Instance; var tiles = GameTileManagerAPI.Instance;
            for (int radius = 25; radius <= 65; radius += 5)
                for (int dx = -radius; dx <= radius; dx += 5)
                    for (int dy = -radius; dy <= radius; dy += 5)
                    {
                        if (Math.Max(Math.Abs(dx), Math.Abs(dy)) != radius) continue;
                        int x = 400 + dx, y = 400 + dy;
                        if (!tiles.IsTileInsideMapBounds(x, y)) continue;
                        int tile = tiles.GetTileId(x, y);
                        if (!tiles.IsTileWalkableAndUnoccupied(tile) || tiles.GetTileUnitId(tile) != 0) continue;
                        bool occupied = false;
                        foreach (Actor existing in temporary)
                            if (existing.X == x && existing.Y == y) { occupied = true; break; }
                        if (occupied) continue;
                        int id = checked((int)api.CreateUnitLocal(ranger.Owner, ranger.Owner, x, y, tiles.GetTileHeight(tile), type));
                        Require(id > 0, "Native damage fixture creation failed.");
                        Actor actor = ReadActor(id); actor.X = x; actor.Y = y;
                        Require(actor.Type == type && actor.Owner == ranger.Owner && !isRanger(id), "Native damage fixture has incorrect identity/type/owner.");
                        temporary.Add(actor); return actor;
                    }
            throw new InvalidOperationException("No clear tile for the temporary native damage fixture.");
        }

        private static Actor ReadActor(int id)
        {
            Require(id > 0 && GameUnitManagerAPI.Instance.TryGetUnitById(id, out GameUnit* unit) && unit != null && unit->r_GlobalId != 0,
                "Native damage fixture unit does not exist: " + id);
            GameUnitManagerAPI.Instance.TryGetUnitById(id, out GameUnit* actual);
            return new Actor { Id = id, Global = actual->r_GlobalId, Owner = actual->r_ControllableForPlayerId, Type = actual->r_UnitChimp };
        }
        private static GameUnit* Live(Actor actor)
        {
            Require(GameUnitManagerAPI.Instance.TryGetUnitById(actor.Id, out GameUnit* unit) && unit != null &&
                unit->r_GlobalId == actor.Global && unit->r_UnitChimp == actor.Type && unit->r_AliveState == AliveState.IsAlive &&
                unit->r_ControllableForPlayerId == actor.Owner, "Native damage fixture identity failed: " + actor.Id + "/" + actor.Global);
            return unit;
        }
        private static void Require(bool condition, string reason) { if (!condition) throw new InvalidOperationException(reason); }
        public void Dispose()
        {
            if (disposed) return; disposed = true;
            foreach (Actor actor in temporary)
                if (GameUnitManagerAPI.Instance.TryGetUnitById(actor.Id, out GameUnit* unit) && unit != null && unit->r_GlobalId == actor.Global)
                    GameUnitManagerAPI.Instance.DeleteUnit(actor.Id);
            temporary.Clear();
        }
        private sealed class Actor { public int Id, Owner, X, Y; public uint Global; public eChimps Type; }
    }
}
