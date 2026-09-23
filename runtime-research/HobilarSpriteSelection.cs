namespace RangerPrototype
{
    /// <summary>
    /// Pure index selection for the Knight carrier. Native state 3 requests every guard
    /// facing one slot late; other states (including the overlapping attack IDs) do not.
    /// Identity and carrier checks belong to the caller, before this selector is used.
    /// </summary>
    internal static class HobilarSpriteSelection
    {
        internal static int AtlasIndex(int nativeState, int nativeIndex)
        {
            if (nativeState == 3 &&
                ((nativeIndex >= 481 && nativeIndex <= 576) ||
                 (nativeIndex >= 1201 && nativeIndex <= 1296)))
                return nativeIndex - 1;
            return nativeIndex;
        }

        internal static bool NeedsRepaint(bool wasHobilar, bool isHobilar,
            uint previousGlobalId, uint currentGlobalId, int previousState, int currentState,
            int previousAtlasIndex, int nativeIndex)
        {
            if (wasHobilar != isHobilar) return true;
            return isHobilar && (previousGlobalId != currentGlobalId ||
                previousState != currentState ||
                previousAtlasIndex != AtlasIndex(currentState, nativeIndex));
        }
    }
}
