using SHCDESE.API;
using SHCDESE.Interop;

namespace RangerPrototype
{
    /// <summary>Crusader DE hybrid balance, distinct from the donor's numbers.
    /// SHC2 rules.xml has Ranger HP7000/melee20/missile750/bow+sword, versus
    /// Archer HP3000/melee2/missile750. DE's Archer defaults to HP10000 and12gold;
    /// its Maceman has HP15000 and75melee versus an unarmoured Archer's10.
    /// The Ranger keeps Archer ranged behaviour and incoming-damage classification, has 2.5x
    /// the Archer's HP, uses the live Swordsman melee row against each target, and (BAL-02)
    /// fires arrows worth 1.5x an Archer's, 2x against the heavy-armour set. 40 gold.</summary>
    public static class RangerBalancePolicy
    {
        public static int GoldCost => RangerModdedUnitSettings.GoldCost;
        public static int HealthNumerator => RangerModdedUnitSettings.HealthNumerator;
        public const int HealthDenominator = RangerModdedUnitSettings.HealthDenominator;
        public static eChimps MeleeDamageSource => RangerModdedUnitSettings.MeleeSource;
        /// <summary>Native speed scale, 0..6, lower is faster. See RangerModdedUnitSettings.Speed.</summary>
        public static int Speed => RangerModdedUnitSettings.Speed;
        /// <summary>BAL-02. Multiples of an ordinary Archer's per-hit arrow damage to the same defender.</summary>
        public static double ArrowDamageMultiplier => RangerModdedUnitSettings.ArrowDamageMultiplier;
        public static double ArrowHeavyArmourMultiplier => RangerModdedUnitSettings.ArrowHeavyArmourMultiplier;
        public static eChimps[] HeavyArmourTypes => RangerModdedUnitSettings.HeavyArmourTypes;
        public static bool IsHeavyArmour(eChimps defender) => System.Array.IndexOf(HeavyArmourTypes, defender) >= 0;
        /// <summary>BAL-02. Damage an exact Ranger takes relative to an Archer; 1.0 = Archer.</summary>
        public static double IncomingMissileMultiplier => RangerModdedUnitSettings.IncomingMissileMultiplier;
        public static double IncomingMeleeMultiplier => RangerModdedUnitSettings.IncomingMeleeMultiplier;

        public static UnitGoodCosts RecruitmentGoods => RangerModdedUnitSettings.Goods;

        /// <summary>Fallback display check; the integrated HUD uses the exact native query.</summary>
        public static unsafe bool CanAfford(int playerId)
        {
            var players = GamePlayerManagerAPI.Instance;
            if (!RangerModdedUnitSettings.Enabled || playerId <= 0 ||
                !players.TryGetPlayerResourcesById(playerId, out GamePlayerResources* resources) || resources == null ||
                resources->r_ReadyPeasants <= 0 || players.GetPlayerGold(playerId) < GoldCost) return false;
            UnitGoodCosts costs = RecruitmentGoods;
            var counts = new System.Collections.Generic.Dictionary<eGoods32, int>();
            foreach (var good in new[] { costs.cost1, costs.cost2, costs.cost3, costs.cost4 })
            {
                if (good == eGoods32.STORED_NULL) continue;
                counts.TryGetValue(good, out int count); counts[good] = count + 1;
            }
            foreach (var requirement in counts)
                if (players.GetGoodAmount(playerId, (eGoods)requirement.Key) < requirement.Value) return false;
            return true;
        }
    }
}
