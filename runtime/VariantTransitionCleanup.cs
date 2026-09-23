using System;
using System.Collections.Generic;

namespace RangerPrototype
{
    /// <summary>
    /// Global IDs own variant identity; native unit slots do not. Observe a slot's global ID
    /// across transitions so a recycled slot also retires its previously observed identity.
    /// </summary>
    internal sealed class VariantTransitionCleanup
    {
        private readonly object gate = new object();
        private readonly Dictionary<int, int> lastGlobalBySlot = new Dictionary<int, int>();

        internal void Apply(VariantIdentities identities, int unitId, int globalId,
            int currentCarrier, int nextCarrier, int peasantCarrier, int archerCarrier, int knightCarrier)
        {
            if (identities == null) throw new ArgumentNullException(nameof(identities));
            if (unitId <= 0 || globalId <= 0) return;
            lock (gate)
            {
                if (lastGlobalBySlot.TryGetValue(unitId, out int previousGlobal) &&
                    previousGlobal != globalId)
                    identities.RemoveUnit(previousGlobal);
                lastGlobalBySlot[unitId] = globalId;
            }

            string key = identities.GetVariantKey(globalId);
            if (key == null) return;
            bool keep = key == VariantIdentities.RangerKey
                ? nextCarrier == archerCarrier // Matches the original Ranger cleanup exactly.
                : key == VariantIdentities.HobilarKey && nextCarrier == knightCarrier &&
                    (currentCarrier == peasantCarrier || currentCarrier == knightCarrier);
            if (!keep) identities.RemoveUnit(globalId);
        }

        internal void Reset()
        {
            lock (gate) lastGlobalBySlot.Clear();
        }
    }
}
