using System;
using CrusaderDE;
using Noesis;

namespace RangerPrototype
{
    /// <summary>
    /// Lazy selected-unit/group image. Unlike the Barracks card, its palette comes from the
    /// actual selected unit owner, which may be an enemy or another map-editor player.
    /// </summary>
    internal sealed class HobilarNoesisTeamPair
    {
        private readonly string neutralPath, maskPath;
        private readonly HobilarTeamIconRefresh refresh = new HobilarTeamIconRefresh();
        private HobilarRgbaSurface neutral, mask;
        private bool sourcesLoaded;

        internal ImageSource Source { get; private set; }
        internal bool Ready => Source != null && refresh.Ready;
        internal int ReadyOwner { get; private set; }
        internal int Revision => refresh.Revision;

        internal HobilarNoesisTeamPair(string neutralPath, string maskPath)
        {
            this.neutralPath = neutralPath;
            this.maskPath = maskPath;
        }

        /// <summary>Decode and validate art before exposing a recruitable Hobilar card.
        /// Palette/owner-specific Noesis composition still occurs on selection.</summary>
        internal static void Preflight(string neutralPath, string maskPath)
        {
            HobilarRgbaSurface neutral = HobilarNoesisTeamIcons.Decode(neutralPath);
            HobilarRgbaSurface mask = HobilarNoesisTeamIcons.Decode(maskPath);
            HobilarTeamIconComposer.Compose(neutral, mask, 255, 255, 255);
        }

        internal bool TryRefresh(MainViewModel vm, int unitOwner)
        {
            if (vm == null || string.IsNullOrWhiteSpace(neutralPath) ||
                string.IsNullOrWhiteSpace(maskPath) ||
                !HobilarNoesisTeamIcons.TryNativePaletteForOwner(unitOwner,
                    out HobilarTeamIconPalette palette))
            {
                Invalidate();
                return false;
            }
            if (!refresh.NeedsRefresh(palette)) return Ready;
            if (!sourcesLoaded)
            {
                neutral = HobilarNoesisTeamIcons.Decode(neutralPath);
                mask = HobilarNoesisTeamIcons.Decode(maskPath);
                sourcesLoaded = true;
            }
            HobilarRgbaSurface image = HobilarTeamIconComposer.Compose(neutral, mask,
                palette.Red, palette.Green, palette.Blue);
            ImageSource source = HobilarNoesisTeamIcons.Encode(vm, image);
            if (source == null)
                throw new InvalidOperationException("Noesis rejected a composited selected-unit image.");
            Source = source;
            refresh.Commit(palette);
            ReadyOwner = unitOwner;
            return true;
        }

        internal void Invalidate()
        {
            Source = null;
            ReadyOwner = 0;
            refresh.Invalidate();
        }
    }
}
