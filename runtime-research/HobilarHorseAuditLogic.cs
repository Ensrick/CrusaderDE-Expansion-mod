using System;
using System.Collections.Generic;

namespace RangerPrototype
{
    internal readonly struct HorseSlotObservation
    {
        internal readonly int UnitId, UnitGlobalId;
        internal HorseSlotObservation(int unitId, int unitGlobalId)
        { UnitId = unitId; UnitGlobalId = unitGlobalId; }
    }

    internal sealed class StableHorseObservation
    {
        internal readonly int BuildingId, BuildingGlobalId, TotalHorses, UsedHorses;
        internal readonly HorseSlotObservation[] Slots;

        internal StableHorseObservation(int buildingId, int buildingGlobalId,
            int totalHorses, int usedHorses, HorseSlotObservation[] slots)
        {
            if (slots == null || slots.Length != 4) throw new ArgumentException("A stable has four horse slots.", nameof(slots));
            BuildingId = buildingId; BuildingGlobalId = buildingGlobalId;
            TotalHorses = totalHorses; UsedHorses = usedHorses; Slots = slots;
        }
    }

    internal static class HobilarHorseAuditLogic
    {
        internal static bool HasCandidateHorse(int unusedHorses, IReadOnlyList<StableHorseObservation> stables)
        {
            if (unusedHorses <= 0 || stables == null) return false;
            foreach (StableHorseObservation stable in stables)
                if (stable != null && stable.BuildingId > 0 && stable.BuildingGlobalId > 0)
                    foreach (HorseSlotObservation slot in stable.Slots)
                        if (slot.UnitId <= 0 && slot.UnitGlobalId <= 0) return true;
            return false;
        }

        /// <summary>
        /// UNIT-05f: every stable slot that names this exact unit ID + global ID. Used by the
        /// stable-free guard and the headless "no stable link" assertion.
        /// </summary>
        internal static List<KeyValuePair<int, int>> SlotsHoldingUnit(
            IReadOnlyList<StableHorseObservation> stables, int unitId, int unitGlobalId)
        {
            var result = new List<KeyValuePair<int, int>>();
            if (stables == null || unitId <= 0 || unitGlobalId <= 0) return result;
            foreach (StableHorseObservation stable in stables)
            {
                if (stable == null) continue;
                for (int slot = 0; slot < stable.Slots.Length; slot++)
                    if (stable.Slots[slot].UnitId == unitId && stable.Slots[slot].UnitGlobalId == unitGlobalId)
                        result.Add(new KeyValuePair<int, int>(stable.BuildingId, slot));
            }
            return result;
        }

        internal static bool TryExactBidirectionalLink(IReadOnlyList<StableHorseObservation> stables,
            int unitId, int unitGlobalId, int linkedStableId, int linkedStableGlobalId,
            out int linkedSlot)
        {
            linkedSlot = -1;
            if (stables == null || unitId <= 0 || unitGlobalId <= 0 ||
                linkedStableId <= 0 || linkedStableGlobalId <= 0) return false;
            foreach (StableHorseObservation stable in stables)
            {
                if (stable == null || stable.BuildingId != linkedStableId ||
                    stable.BuildingGlobalId != linkedStableGlobalId) continue;
                for (int slot = 0; slot < stable.Slots.Length; slot++)
                    if (stable.Slots[slot].UnitId == unitId &&
                        stable.Slots[slot].UnitGlobalId == unitGlobalId)
                    {
                        linkedSlot = slot;
                        return true;
                    }
            }
            return false;
        }
    }
}
