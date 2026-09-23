using System;
using System.IO;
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
        private readonly string artPath;
        private readonly object engineLock;
        private HUD_Buildings panel;
        private Image detailImage;
        private ImageSource portrait;
        private bool disposed, warned;

        public VariantSelectedUnitDetailPortrait(ManualLogSource log, Func<int, bool> ownsExactVariant,
            Func<bool> canPresent, eChimps carrier, string artPath)
        {
            this.log = log ?? throw new ArgumentNullException(nameof(log));
            this.ownsExactVariant = ownsExactVariant ?? throw new ArgumentNullException(nameof(ownsExactVariant));
            this.canPresent = canPresent ?? throw new ArgumentNullException(nameof(canPresent));
            this.carrier = carrier;
            this.artPath = artPath ?? throw new ArgumentNullException(nameof(artPath));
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
                if (portrait == null)
                {
                    if (!File.Exists(artPath)) { Hide(); return; }
                    portrait = vm.LoadImageFile(File.ReadAllBytes(artPath));
                    if (portrait == null) { Hide(); return; }
                }
                if (!ReferenceEquals(panel, vm.HUDBuildingPanel)) Attach(vm.HUDBuildingPanel);
                bool show = false;
                lock (engineLock)
                {
                    int id = GameData.Instance?.lastGameState?.in_chimp ?? 0;
                    show = id > 0 && vm.Show_HUD_Building && panel?.RefChimpPanel?.Visibility == Visibility.Visible &&
                        GameUnitManagerAPI.Instance.TryGetUnitById(id, out GameUnit* unit) && unit != null &&
                        unit->r_GlobalId != 0 && unit->r_AliveState == AliveState.IsAlive &&
                        unit->r_UnitChimp == carrier && ownsExactVariant(id);
                }
                if (detailImage != null) detailImage.Visibility = show ? Visibility.Visible : Visibility.Collapsed;
            }
            catch (Exception ex)
            {
                Hide();
                if (!warned) { warned = true; log.LogWarning("Variant detail portrait disabled: " + ex.Message); }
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
                Source = portrait, Width = 116, Height = 118,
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
