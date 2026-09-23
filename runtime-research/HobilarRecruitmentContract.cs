using System;
using System.Collections.Generic;

namespace RangerPrototype
{
    /// <summary>
    /// Pure transaction rules shared by the native Knight adapter and offline tests. The horse
    /// marker is a stable requirement, not a stockpile good; its timing is recorded separately.
    /// </summary>
    internal static class HobilarRecruitmentContract
    {
        // Provisional, below SE's documented native Knight default of 40 gold. The future
        // typed unit configuration supplies an editable value to the service's gold provider.
        internal const int ProvisionalGoldCost = 30;

        internal static Dictionary<int, int> StockpileRequirements(int cost1, int cost2,
            int cost3, int cost4)
        {
            // SE's eGoods32 uses 0 for STORED_NULL and -1 for _SE_REQUIRE_HORSE.
            if (cost4 != -1 || cost1 < 0 || cost2 < 0 || cost3 < 0)
                throw new ArgumentException("A mounted European recruit requires the horse marker only in slot four.");
            var result = new Dictionary<int, int>();
            foreach (int good in new[] { cost1, cost2, cost3 })
            {
                if (good == 0) continue;
                result.TryGetValue(good, out int count);
                result[good] = count + 1;
            }
            return result;
        }

        internal static T WithTemporaryCosts<T, TGoods>(Func<int> getGold, Action<int> setGold,
            Func<TGoods> getGoods, Action<TGoods> setGoods, int customGold, TGoods customGoods,
            Func<T> action)
        {
            if (customGold < 0) throw new ArgumentOutOfRangeException(nameof(customGold));
            int ordinaryGold = getGold();
            TGoods ordinaryGoods = getGoods();
            try
            {
                setGold(customGold);
                setGoods(customGoods);
                return action();
            }
            finally
            {
                try { setGoods(ordinaryGoods); }
                finally { setGold(ordinaryGold); }
            }
        }

        internal static bool IsExactReservation(int returnedId, int transitionCount, int capturedId,
            uint capturedGlobalId, uint liveGlobalId, int expectedPlayerId, int livePlayerId,
            bool targetIsKnight)
        {
            return returnedId > 0 && transitionCount == 1 && capturedId == returnedId &&
                capturedGlobalId > 0 && capturedGlobalId <= int.MaxValue &&
                liveGlobalId == capturedGlobalId && livePlayerId == expectedPlayerId && targetIsKnight;
        }
    }

    internal sealed class HobilarRecruitmentReceipt
    {
        internal int PlayerId, UnitId, UnitGlobalId, BuildingId, BuildingGlobalId;
        internal int ExpectedGold, GoldBefore, GoldAfter;
        internal readonly Dictionary<int, int> ExpectedStockpile = new Dictionary<int, int>();
        internal readonly Dictionary<int, int> StockpileBefore = new Dictionary<int, int>();
        internal readonly Dictionary<int, int> StockpileAfter = new Dictionary<int, int>();
        // Native may reserve a horse now or link one when the peasant transforms later.
        // -1 means unavailable; neither field is an inferred stockpile charge.
        internal int UnusedHorsesBefore = -1, UnusedHorsesAfter = -1;
        internal int LinkedStableBuildingIdAtReservation, LinkedStableGlobalIdAtReservation;

        internal bool GoldAndStockpilePaidExactly
        {
            get
            {
                if (GoldBefore - GoldAfter != ExpectedGold) return false;
                foreach (KeyValuePair<int, int> item in ExpectedStockpile)
                {
                    if (!StockpileBefore.TryGetValue(item.Key, out int before) ||
                        !StockpileAfter.TryGetValue(item.Key, out int after) ||
                        before - after != item.Value) return false;
                }
                return true;
            }
        }
    }
}
