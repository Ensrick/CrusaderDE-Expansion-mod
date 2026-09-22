using BepInEx.Logging;
using R3;
using SHCDESE.API;
using SHCDESE.EventAPI;
using SHCDESE.Interop;
using System;
using System.Collections.Generic;
using System.Reflection;
using System.Runtime.InteropServices;

namespace RangerPrototype
{
    /// <summary>Bounded read-only fixture diagnostics; installs no native detours and writes no game state.</summary>
    public sealed unsafe class HeadlessNativeUnitTrace : IDisposable
    {
        private readonly ManualLogSource log;
        private readonly object engineLock;
        private readonly IntPtr module;
        private readonly List<IDisposable> subscriptions = new List<IDisposable>();
        private readonly Dictionary<uint, Snapshot> observed = new Dictionary<uint, Snapshot>();
        private int emitted, firstTick = -1;

        public static HeadlessNativeUnitTrace CreateForHeadless(ManualLogSource log, IntPtr module)
        {
            if (!UnityEngine.Application.isBatchMode ||
                Array.IndexOf(Environment.GetCommandLineArgs(), "-ranger-smoke-test") < 0) return null;
            return new HeadlessNativeUnitTrace(log, module);
        }

        private HeadlessNativeUnitTrace(ManualLogSource log, IntPtr module)
        {
            this.log = log;
            this.module = module;
            engineLock = typeof(global::EngineInterface).GetField("threadLock", BindingFlags.Static | BindingFlags.NonPublic).GetValue(null);
            GameTimeManagerAPI.Instance.OnTick += OnTick;
            subscriptions.Add(MapLoaderR3EventHooks.OnUnloadMap.Observable.Subscribe(args =>
            { observed.Clear(); emitted = 0; firstTick = -1; }));
            subscriptions.Add(UnitR3EventHooks.OnUnitDelete.Observable.Subscribe(args =>
            {
                if (args.UnitId <= 4 && emitted < 240)
                {
                    log.LogInfo($"RANGER_NATIVE_TRACE delete phase={args.Phase}, unit={args.UnitId}, skip={args.SkipOriginalFunction}.");
                    emitted++;
                }
            }));
            subscriptions.Add(UnitR3EventHooks.OnUnitTransition.Observable.Subscribe(args =>
            {
                if (args.UnitId <= 4 && emitted < 240)
                {
                    log.LogInfo($"RANGER_NATIVE_TRACE transition phase={args.Phase}, source={args.Source}, unit={args.UnitId}, next={args.NextUnitType}.");
                    emitted++;
                }
            }));
            log.LogInfo("RANGER_NATIVE_TRACE enabled: first four native slots, 1200 ticks per map, 240 messages maximum; read-only.");
        }

        private void OnTick(int tick)
        {
            if (emitted >= 240) return;
            lock (engineLock)
            {
                for (int id = 1; id <= 4; id++)
                {
                    if (!GameUnitManagerAPI.Instance.TryGetUnitById(id, out GameUnit* unit) || unit == null || unit->r_GlobalId == 0) continue;
                    if (firstTick < 0) firstTick = tick;
                    if (tick - firstTick > 1200) return;
                    byte* raw = (byte*)unit;
                    Snapshot now = new Snapshot { Alive = (int)unit->r_AliveState, Type = (int)unit->r_UnitChimp,
                        State = unit->r_AIState, Counter = unit->r_TimeSinceDeathTicker,
                        Target = (int)unit->r_TransformIntoUnitOfType, Recruit = *(ushort*)(raw + 0x36E) };
                    bool seen = observed.TryGetValue(unit->r_GlobalId, out Snapshot old);
                    bool changed = !seen || now.Alive != old.Alive || now.Type != old.Type || now.State != old.State ||
                        now.Target != old.Target || now.Recruit != old.Recruit;
                    bool boundary = seen && (now.State == 109 || now.State == 110) &&
                        (now.Counter < old.Counter || now.Counter == 31 || now.Counter == 32 || now.Counter == 33);
                    observed[unit->r_GlobalId] = now;
                    if (!changed && !boundary) continue;
                    int tileId = unchecked((int)unit->r_CurrentPositionTileId);
                    int path = tileId >= 0 && tileId < 0x4E520
                        ? Marshal.ReadInt16(IntPtr.Add(module, 0x50EC690 + tileId * 2)) : -1;
                    ulong fsm = unchecked((ulong)Marshal.ReadInt64(IntPtr.Add(module, 0x321CB0 + now.Type * 8)));
                    log.LogInfo($"RANGER_NATIVE_TRACE tick={tick}, unit={id}/{unit->r_GlobalId}, type={now.Type}, alive={now.Alive}, ai={now.State}, nextAI={*(ushort*)(raw + 0x2BE)}, counter={now.Counter}, transform={now.Target}, fade={*(sbyte*)(raw + 0x32A)}/{*(sbyte*)(raw + 0x32B)}, recruit={now.Recruit}, tile={unit->r_CurrentTilePositionX},{unit->r_CurrentTilePositionY}, tileId={tileId}, path={path}, health={unit->r_CurrentHealth}, fsm=0x{fsm:X}.");
                    if (++emitted >= 240) return;
                }
            }
        }

        public void Dispose()
        {
            GameTimeManagerAPI.Instance.OnTick -= OnTick;
            foreach (IDisposable subscription in subscriptions) subscription.Dispose();
            subscriptions.Clear();
        }

        private struct Snapshot
        {
            public int Alive, Type, State, Counter, Target, Recruit;
        }
    }
}
