using System;
using System.Reflection;
using BepInEx.Logging;
using CrusaderDE;
using Noesis;
using SHCDESE.API;
using SHCDESE.Interop;
using SHCDESE.Interop.Enums;

namespace RangerPrototype
{
    /// <summary>
    /// Optional single-unit detail overlay for a typed variant. It does not alter a native troop
    /// group button; VariantSelectionBar owns that surface. Current Plugin does not instantiate
    /// this helper, so the approved Ranger panel and all stock Knights are unchanged.
    /// </summary>
    public sealed unsafe class VariantSelectedUnitDetailPortrait : IDisposable
    {
        private readonly ManualLogSource log;
        private readonly Func<int, bool> ownsExactVariant;
        private readonly Func<bool> canPresent;
        private readonly eChimps carrier;
        private readonly HobilarNoesisTeamPair teamArt;
        private readonly object engineLock;
        private HUD_Buildings panel;
        private Image detailImage;
        private bool disposed, warned, artFailed;

        /// <summary>Current selection has a composed image for that exact unit owner's palette.</summary>
        public bool TeamArtReady
        {
            get
            {
                if (disposed || !teamArt.Ready) return false;
                try
                {
                    if (!canPresent()) return false;
                    lock (engineLock)
                    {
                        int id = GameData.Instance?.lastGameState?.in_chimp ?? 0;
                        return id > 0 && GameUnitManagerAPI.Instance.TryGetUnitById(id, out GameUnit* unit) &&
                            unit != null && unit->r_GlobalId != 0 &&
                            unit->r_AliveState == AliveState.IsAlive && unit->r_UnitChimp == carrier &&
                            unit->r_ControllableForPlayerId == teamArt.ReadyOwner && ownsExactVariant(id);
                    }
                }
                catch (Exception) { return false; }
            }
        }

        public VariantSelectedUnitDetailPortrait(ManualLogSource log, Func<int, bool> ownsExactVariant,
            Func<bool> canPresent, eChimps carrier, string neutralPath, string teamMaskPath)
        {
            this.log = log ?? throw new ArgumentNullException(nameof(log));
            this.ownsExactVariant = ownsExactVariant ?? throw new ArgumentNullException(nameof(ownsExactVariant));
            this.canPresent = canPresent ?? throw new ArgumentNullException(nameof(canPresent));
            this.carrier = carrier;
            if (carrier != eChimps.CHIMP_TYPE_KNIGHT)
                throw new ArgumentException("This selected portrait uses the native Knight team palette.", nameof(carrier));
            teamArt = new HobilarNoesisTeamPair(neutralPath, teamMaskPath);
            engineLock = typeof(global::EngineInterface).GetField("threadLock", BindingFlags.Static | BindingFlags.NonPublic)?.GetValue(null)
                ?? throw new MissingFieldException("EngineInterface.threadLock");
        }

        /// <summary>Call from the Unity/Noesis thread after the ordinary HUD update.</summary>
        public void Update()
        {
            if (disposed) return;
            try
            {
                MainViewModel vm = MainViewModel.Instance;
                if (vm == null || !canPresent()) { Hide(); return; }
                if (!ReferenceEquals(panel, vm.HUDBuildingPanel)) Attach(vm.HUDBuildingPanel);
                bool show;
                int id, owner = 0;
                lock (engineLock)
                {
                    id = GameData.Instance?.lastGameState?.in_chimp ?? 0;
                    GameUnit* unit = null;
                    show = id > 0 && vm.Show_HUD_Building && panel?.RefChimpPanel?.Visibility == Visibility.Visible &&
                        GameUnitManagerAPI.Instance.TryGetUnitById(id, out unit) && unit != null &&
                        unit->r_GlobalId != 0 && unit->r_AliveState == AliveState.IsAlive &&
                        unit->r_UnitChimp == carrier && ownsExactVariant(id);
                    if (show) owner = unit->r_ControllableForPlayerId;
                }
                if (!show || artFailed) { Hide(); return; }
                bool ready;
                try { ready = teamArt.TryRefresh(vm, owner); }
                catch (Exception error)
                {
                    artFailed = true;
                    teamArt.Invalidate();
                    if (!warned) { warned = true; log.LogWarning("Variant detail team art disabled: " + error.Message); }
                    Hide();
                    return;
                }
                if (!ready) { Hide(); return; }
                // Selection can change on the simulation thread while PNG composition runs.
                // Do not expose a former owner's portrait over a newly selected Knight.
                bool stillSame;
                lock (engineLock)
                {
                    stillSame = (GameData.Instance?.lastGameState?.in_chimp ?? 0) == id &&
                        GameUnitManagerAPI.Instance.TryGetUnitById(id, out GameUnit* current) &&
                        current != null && current->r_AliveState == AliveState.IsAlive &&
                        current->r_UnitChimp == carrier && current->r_ControllableForPlayerId == owner &&
                        ownsExactVariant(id);
                }
                if (!stillSame) { Hide(); return; }
                if (detailImage != null)
                {
                    detailImage.Source = teamArt.Source;
                    detailImage.Visibility = Visibility.Visible;
                }
            }
            catch (Exception ex)
            {
                Hide();
                if (!warned) { warned = true; log.LogWarning("Variant detail portrait unavailable this update: " + ex.Message); }
            }
        }

        private void Attach(HUD_Buildings next)
        {
            if (detailImage != null && panel?.RefChimpPanel != null)
                panel.RefChimpPanel.Children.Remove(detailImage);
            panel = next;
            detailImage = null;
            if (panel?.RefChimpPanel == null) return;
            // Match the approved Ranger detail portrait's placement without touching its image.
            detailImage = new Image
            {
                Source = teamArt.Source, Width = 116, Height = 118,
                Margin = new Thickness(12, 32, 0, 0),
                HorizontalAlignment = HorizontalAlignment.Left,
                VerticalAlignment = VerticalAlignment.Top,
                Stretch = Stretch.Uniform,
                IsHitTestVisible = false,
                Visibility = Visibility.Collapsed
            };
            panel.RefChimpPanel.Children.Add(detailImage);
        }

        private void Hide()
        {
            if (detailImage != null) detailImage.Visibility = Visibility.Collapsed;
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            Hide();
            if (detailImage != null && panel?.RefChimpPanel != null)
                panel.RefChimpPanel.Children.Remove(detailImage);
            detailImage = null;
            panel = null;
        }
    }
}
