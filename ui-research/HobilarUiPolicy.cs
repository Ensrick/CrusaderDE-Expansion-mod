using System;

namespace RangerPrototype
{
    [Flags]
    public enum HobilarHoverEquipment
    {
        None = 0,
        Spear = 1,
        LeatherArmour = 2,
        Horse = 4
    }

    /// <summary>
    /// An opt-in UI contract. The host must supply an exact, typed Knight recruiter and editor
    /// placement scope; no ordinary Knight command is a fallback. Paths point at approved final
    /// art, not at a development preview. An omitted or incomplete route leaves Hobilar disabled.
    /// </summary>
    public sealed class HobilarUiRoute
    {
        public Func<bool> IsRuntimeReady { get; set; }
        /// <summary>Must stay false until icon selection/composition tracks the local team.</summary>
        public Func<bool> TeamColourIconsReady { get; set; }
        public Func<int> GetGoldCost { get; set; }
        public Func<int, bool> CanRecruit { get; set; }
        public Func<bool> CanEdit { get; set; }
        public Action<int> Recruit { get; set; }
        public Action<Action> RunEditorPlacement { get; set; }
        public string BarracksIconPath { get; set; }
        public string BarracksHoverIconPath { get; set; }
        public string EditorIconPath { get; set; }

        public bool IsConfigured => IsRuntimeReady != null && TeamColourIconsReady != null && GetGoldCost != null &&
            CanRecruit != null && CanEdit != null && Recruit != null && RunEditorPlacement != null &&
            !string.IsNullOrWhiteSpace(BarracksIconPath) &&
            !string.IsNullOrWhiteSpace(BarracksHoverIconPath) &&
            !string.IsNullOrWhiteSpace(EditorIconPath);

        public bool ServicesReady
        {
            get
            {
                if (!IsConfigured) return false;
                try { return IsRuntimeReady() && TeamColourIconsReady() && GetGoldCost() >= 0; }
                catch (Exception) { return false; }
            }
        }
    }

    /// <summary>Pure gate shared by the HUD adapter and offline tests.</summary>
    public static class HobilarUiPolicy
    {
        // SHCDE's native Knight editor mapper. It is NOT sufficient evidence of Hobilar identity.
        public const int KnightMapper = 276;
        public const int EquipmentRequirementCount = 3;
        public const int RangerOnlyPopupWidth = 64, WithHobilarPopupWidth = 124, PopupHeight = 65;
        public const HobilarHoverEquipment HoverEquipment = HobilarHoverEquipment.Spear |
            HobilarHoverEquipment.LeatherArmour | HobilarHoverEquipment.Horse;

        public static bool IsEuropeanEditorUnitsTab(bool isEditor, int meMode, int subMode, int buildScreenId)
            => isEditor && meMode == 1 && subMode == 26 && buildScreenId == 16;

        public static bool ShouldRouteEditorPlacement(string armedVariantKey, int armedMapper,
            int requestedMapper, bool inGameNotEditor, bool constructingOnly, int mouseState,
            bool unitsTabActive, bool canEdit, bool routeReady)
            => StringComparer.Ordinal.Equals(armedVariantKey, EuropeanBarracksCatalog.HobilarKey) &&
                armedMapper == KnightMapper && requestedMapper == KnightMapper &&
                !inGameNotEditor && !constructingOnly && mouseState == 3 &&
                unitsTabActive && canEdit && routeReady;
    }
}
