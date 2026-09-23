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
    /// placement scope; no ordinary Knight command is a fallback. Every neutral icon needs an
    /// R-channel team mask with identical dimensions and alpha. An omitted or incomplete route
    /// leaves Hobilar disabled; actual palette composition is checked by the HUD adapter.
    /// </summary>
    public sealed class HobilarUiRoute
    {
        public Func<bool> IsRuntimeReady { get; set; }
        public Func<int> GetGoldCost { get; set; }
        public Func<int, bool> CanRecruit { get; set; }
        public Func<bool> CanEdit { get; set; }
        public Action<int> Recruit { get; set; }
        public Action<Action> RunEditorPlacement { get; set; }
        public string BarracksNeutralIconPath { get; set; }
        public string BarracksTeamMaskPath { get; set; }
        public string BarracksHoverNeutralIconPath { get; set; }
        public string BarracksHoverTeamMaskPath { get; set; }
        public string EditorNeutralIconPath { get; set; }
        public string EditorTeamMaskPath { get; set; }

        public bool IsConfigured => IsRuntimeReady != null && GetGoldCost != null &&
            CanRecruit != null && CanEdit != null && Recruit != null && RunEditorPlacement != null &&
            !string.IsNullOrWhiteSpace(BarracksNeutralIconPath) &&
            !string.IsNullOrWhiteSpace(BarracksTeamMaskPath) &&
            !string.IsNullOrWhiteSpace(BarracksHoverNeutralIconPath) &&
            !string.IsNullOrWhiteSpace(BarracksHoverTeamMaskPath) &&
            !string.IsNullOrWhiteSpace(EditorNeutralIconPath) &&
            !string.IsNullOrWhiteSpace(EditorTeamMaskPath);

        public bool ServicesReady
        {
            get
            {
                if (!IsConfigured) return false;
                try { return IsRuntimeReady() && GetGoldCost() >= 0; }
                catch (Exception) { return false; }
            }
        }
    }

    /// <summary>Pure gate shared by the HUD adapter and offline tests.</summary>
    public static class HobilarUiPolicy
    {
        // SHCDE's native Knight editor mapper. It is NOT sufficient evidence of Hobilar identity.
        public const int KnightMapper = 276;
        // UNIT-05f: spear + leather armour; no Stable horse.
        public const int EquipmentRequirementCount = 2;
        public const int RangerOnlyPopupWidth = 64, WithHobilarPopupWidth = 124, PopupHeight = 65;
        public const HobilarHoverEquipment HoverEquipment = HobilarHoverEquipment.Spear |
            HobilarHoverEquipment.LeatherArmour;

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
