using System;

namespace RangerPrototype
{
    /// <summary>
    /// Pure per-instance arithmetic. A Hobilar uses half the health that the native
    /// Knight actually received, including any live Tweaker health multiplier.
    /// </summary>
    internal static class HobilarCombatPolicy
    {
        internal static uint HalfHealth(uint nativeMaximum)
        {
            if (nativeMaximum == 0) throw new ArgumentOutOfRangeException(nameof(nativeMaximum));
            return Math.Max(1u, (uint)(((ulong)nativeMaximum + 1) / 2));
        }

        internal static uint PreserveWounds(uint nativeCurrent, uint nativeMaximum, uint hobilarMaximum)
        {
            if (nativeMaximum == 0 || hobilarMaximum == 0)
                throw new ArgumentOutOfRangeException(nameof(nativeMaximum));
            return (uint)Math.Min(hobilarMaximum,
                (ulong)Math.Min(nativeCurrent, nativeMaximum) * hobilarMaximum / nativeMaximum);
        }

        /// <summary>
        /// Choose live matrix coordinates without changing either unit's native carrier.
        /// Positive explicit damage bypasses this selection in the runtime.
        /// </summary>
        internal static (int Source, int Target, bool Remapped) MeleeRow(
            int attackerCarrier, int defenderCarrier, bool rangerAttacker,
            bool hobilarAttacker, bool hobilarDefender, int swordsman,
            int maceman, int arabHorseman)
        {
            int source = rangerAttacker ? swordsman : hobilarAttacker ? maceman : attackerCarrier;
            int target = hobilarDefender ? arabHorseman : defenderCarrier;
            return (source, target, rangerAttacker || hobilarAttacker || hobilarDefender);
        }
    }
}
