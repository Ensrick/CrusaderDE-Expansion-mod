using System;
using System.Collections.Generic;

namespace RangerPrototype
{
    /// <summary>
    /// Pure transaction rules shared by the native Knight adapter and offline tests.
    /// UNIT-05f: the Hobilar is stable-free. Native purchase RVA 0x190CA0 checks and links a
    /// Stables horse only when the fourth goods slot is -1 (_SE_REQUIRE_HORSE); see
    /// runtime-research/native-decomp-190ca0.txt, the two `iVar3 == -1` branches that call
    /// FUN_1800ccf30 (horse count) and FUN_1800d4040 (stable slot link). The Hobilar goods
    /// therefore must never carry that marker in any slot.
    /// </summary>
    internal static class HobilarRecruitmentContract
    {
        // UNIT-05f (author, 2026-09-23): 15 gold + one spear + one leather armour, no horse.
        internal const int GoldCost = 15;

        internal static Dictionary<int, int> StockpileRequirements(int cost1, int cost2,
            int cost3, int cost4)
        {
            // SE's eGoods32 uses 0 for STORED_NULL and -1 for _SE_REQUIRE_HORSE.
            if (cost1 < 0 || cost2 < 0 || cost3 < 0 || cost4 < 0)
                throw new ArgumentException("A stable-free Hobilar never carries the horse marker or a negative good.");
            var result = new Dictionary<int, int>();
            foreach (int good in new[] { cost1, cost2, cost3, cost4 })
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
        // -1 means unavailable. A stable-free purchase must leave the player's unused-horse
        // count unchanged and write no stable link on the reserved unit.
        internal int UnusedHorsesBefore = -1, UnusedHorsesAfter = -1;
        internal int LinkedStableBuildingIdAtReservation, LinkedStableGlobalIdAtReservation;

        internal bool NoHorseOrStableLink =>
            UnusedHorsesBefore >= 0 && UnusedHorsesAfter == UnusedHorsesBefore &&
            LinkedStableBuildingIdAtReservation == 0 && LinkedStableGlobalIdAtReservation == 0;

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
