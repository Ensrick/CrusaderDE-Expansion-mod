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
    /// UNIT-05f: keeps every stable-free Hobilar recruited or placed in this session out of the
    /// Stables. The native purchase no longer links one (goods slot four is not -1, see
    /// NativeHobilarRecruitment.HobilarGoods), but CrusaderDETweaker's StableTracking links any
    /// Knight carrier to a free slot after OnUnitCreate Post or its deferred OnUnitTransition
    /// (crusader-de-tweaker Config/Core/StableTracking.cs TryLinkUnitToStable, wired in
    /// Config/Toml/ConfigLoader.cs:145-150; the write is StableTracking.cs:125) through SE
    /// GameBuildingManagerAPI.SetStablesUnitIdLink, which
    /// writes only the four slot ID/global-ID fields and the unit's r_LinkedStableBuildingId /
    /// r_LinkedStableGlobalId (SE 2.8.0 GameBuildingManagerAPI.cs:1602-1626). It never changes
    /// the stable's r_UsedHorses. This guard reverses exactly that with SE
    /// UnlinkStablesUnitIdLink (cs:1634-1660), which clears the same fields and nothing else.
    ///
    /// Why it matters: native death (RVA 0x16E440 and 0x17A590, state 0x6E) and the Knight
    /// branch at RVA 0x186D10 act on a stable only when the unit's link field (+0xA2E) is non-zero
    /// and its global matches; death then decrements that stable's in-use AND total horse bytes
    /// (DAT_1864cceb3/DAT_1864ccea3). A Hobilar with no link therefore never touches a Stable
    /// when it dies. Only units registered here are guarded: Hobilars bought by 0.8.12-0.8.16
    /// kept a real native horse link and are left to native cleanup.
    /// </summary>
    internal sealed unsafe class HobilarStableLinkGuard
    {
        private const int FullScanInterval = 64;
        private readonly ManualLogSource log;
        private readonly object engineLock;
        private readonly Dictionary<int, int> guarded = new Dictionary<int, int>(); // global -> unit id
        private readonly List<int> stableIds = new List<int>();
        private readonly List<int> retired = new List<int>();
        private int polls;

        internal HobilarStableLinkGuard(ManualLogSource log)
        {
            this.log = log ?? throw new ArgumentNullException(nameof(log));
            engineLock = typeof(global::EngineInterface)
                .GetField("threadLock", BindingFlags.Static | BindingFlags.NonPublic)?.GetValue(null)
                ?? throw new MissingFieldException("EngineInterface.threadLock");
        }

        internal int Count { get { lock (engineLock) return guarded.Count; } }

        internal void Add(int unitId, int unitGlobalId)
        {
            if (unitId <= 0 || unitGlobalId <= 0) return;
            lock (engineLock)
            {
                guarded[unitGlobalId] = unitId;
                Enforce(unitGlobalId, unitId, true);
            }
        }

        internal void Reset()
        {
            lock (engineLock) guarded.Clear();
        }

        /// <summary>Call from the native tick and the Unity update; cheap when nothing is linked.</summary>
        internal void Poll()
        {
            lock (engineLock)
            {
                if (guarded.Count == 0) return;
                bool fullScan = ++polls % FullScanInterval == 0;
                retired.Clear();
                foreach (KeyValuePair<int, int> entry in guarded)
                    if (!Enforce(entry.Key, entry.Value, fullScan)) retired.Add(entry.Key);
                foreach (int global in retired) guarded.Remove(global);
            }
        }

        // Caller holds engineLock. Returns false when the exact unit is gone (stop guarding it).
        private bool Enforce(int unitGlobalId, int unitId, bool scanSlots)
        {
            var units = GameUnitManagerAPI.Instance;
            if (!units.TryGetUnitById(unitId, out GameUnit* unit) || unit == null ||
                unit->r_GlobalId != unchecked((uint)unitGlobalId) ||
                unit->r_AliveState != AliveState.IsAlive) return false;
            bool unitLinked = unit->r_LinkedStableBuildingId != 0 || unit->r_LinkedStableGlobalId != 0;
            if (!unitLinked && !scanSlots) return true;

            int owner = unit->r_ControllableForPlayerId;
            int stableLink = unit->r_LinkedStableBuildingId;
            uint stableGlobalLink = unit->r_LinkedStableGlobalId;
            int cleared = 0;
            var buildings = GameBuildingManagerAPI.Instance;
            stableIds.Clear();
            if (owner >= 1 && owner <= 8)
                buildings.GetAllBuildings(stableIds, AliveState.IsAlive, eStructs.STRUCT_STABLES,
                    PlayerRelationship.Self, owner);
            foreach (int stableId in stableIds)
            {
                if (!buildings.TryGetBuildingById(stableId, out GameBuilding* stable) || stable == null) continue;
                // Read the adjacent ushort/uint slot fields directly: SE 2.8.0
                // GetStablesUnitIdLink casts the ushort region to int* (cs:1581-1589).
                ushort* ids = &stable->r_UsedHorse1UnitId;
                uint* globals = &stable->r_UsedHorse1GlobalId;
                for (int slot = 0; slot < 4; slot++)
                {
                    if (ids[slot] != unitId || globals[slot] != unchecked((uint)unitGlobalId)) continue;
                    buildings.UnlinkStablesUnitIdLink(stableId, slot, true);
                    cleared++;
                    log.LogInfo($"Hobilar stable-free guard removed a foreign stable link: unit={unitId}/{unitGlobalId}, stable={stableId}/{stable->r_GlobalId}, slot={slot}, usedHorses={stable->r_UsedHorses} (unchanged).");
                }
            }
            if (unit->r_LinkedStableBuildingId != 0 || unit->r_LinkedStableGlobalId != 0)
            {
                // A one-way unit link with no matching slot: clear only the unit side.
                unit->r_LinkedStableBuildingId = 0;
                unit->r_LinkedStableGlobalId = 0;
                log.LogInfo($"Hobilar stable-free guard cleared a one-way unit link: unit={unitId}/{unitGlobalId}, stable={stableLink}/{stableGlobalLink}, slotsCleared={cleared}.");
            }
            return true;
        }
    }
}
