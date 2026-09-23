using System;
using System.Collections.Generic;

namespace RangerPrototype
{
    /// <summary>
    /// GUI-13. What a selection-bar group click hands to the native selection export.
    ///
    /// <c>EngineInterface.TroopSelectionChanged(int[])</c> DESELECTS the IDs it is given; it does not
    /// narrow the selection to them. Traced in the installed CrusaderDE.dll (SHA-256 FBCB9319...):
    /// <c>DLL_TroopSelectionChanged</c> (RVA 0x87B20) calls 0x19A7E0, which clears the unit manager's
    /// bitset at +0x74, sets the bit of every given ID that is alive, locally owned and selected, then
    /// queues game message 0x6C. The message table at RVA 0x2C7A30 maps 0x6C to 0x10A50, which reads
    /// that bitset and calls 0x19A700: for every owned unit whose bit is set it clears the selection
    /// word (+0x70A, <c>GameUnit</c> +0xAE) and decrements the player's selected count.
    ///
    /// So "keep only these" must pass the complement: every selected ID that is not kept.
    /// </summary>
    public static class VariantSelectionPolicy
    {
        /// <summary>The selected IDs to hand to the native deselect export so that exactly the
        /// kept IDs remain. Empty means nothing to do.</summary>
        public static int[] IdsToDeselect(IReadOnlyList<int> selectedIds, Func<int, bool> keepAt)
        {
            if (selectedIds == null) throw new ArgumentNullException(nameof(selectedIds));
            if (keepAt == null) throw new ArgumentNullException(nameof(keepAt));
            var drop = new List<int>();
            for (int i = 0; i < selectedIds.Count; i++)
                if (!keepAt(i)) drop.Add(selectedIds[i]);
            return drop.ToArray();
        }
    }
}
