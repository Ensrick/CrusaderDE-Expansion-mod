using System;

namespace RangerPrototype
{
    /// <summary>Uncompressed straight-alpha pixels. PNG decoding remains in the Unity adapter.</summary>
    public sealed class HobilarRgbaSurface
    {
        public readonly int Width, Height;
        public readonly byte[] Pixels;

        public HobilarRgbaSurface(int width, int height, byte[] pixels)
        {
            if (width <= 0 || height <= 0 || pixels == null ||
                (long)width * height * 4 != pixels.Length)
                throw new ArgumentException("RGBA dimensions and byte count differ.");
            Width = width;
            Height = height;
            Pixels = pixels;
        }
    }

    /// <summary>
    /// Tints only mask R. Neutral portrait luminance remains in both bright and shaded team
    /// cloth; every unmasked pixel, including the black outline, remains byte-identical.
    /// </summary>
    public static class HobilarTeamIconComposer
    {
        public static HobilarRgbaSurface Compose(HobilarRgbaSurface neutral,
            HobilarRgbaSurface mask, byte red, byte green, byte blue)
        {
            if (neutral == null || mask == null || neutral.Width != mask.Width ||
                neutral.Height != mask.Height)
                throw new ArgumentException("Neutral portrait and team mask dimensions differ.");
            byte[] colour = neutral.Pixels, selection = mask.Pixels;
            byte[] result = new byte[colour.Length];
            bool hasVisibleTeamPixel = false;
            for (int i = 0; i < result.Length; i += 4)
            {
                if (selection[i + 3] != colour[i + 3] ||
                    selection[i + 1] != 0 || selection[i + 2] != 0)
                    throw new ArgumentException("Team mask must have matching alpha and R-only selection.");
                byte strength = selection[i];
                if (strength != 0 && colour[i + 3] != 0) hasVisibleTeamPixel = true;
                result[i] = Blend(colour[i], red, strength);
                result[i + 1] = Blend(colour[i + 1], green, strength);
                result[i + 2] = Blend(colour[i + 2], blue, strength);
                result[i + 3] = colour[i + 3];
            }
            if (!hasVisibleTeamPixel)
                throw new ArgumentException("Team mask has no visible R selection.");
            return new HobilarRgbaSurface(neutral.Width, neutral.Height, result);
        }

        private static byte Blend(byte luminance, byte tint, byte strength)
        {
            // White neutral cloth becomes the palette colour; darker folds stay darker.
            int tinted = (luminance * tint + 127) / 255;
            return (byte)((luminance * (255 - strength) + tinted * strength + 127) / 255);
        }
    }

    public struct HobilarTeamIconPalette : IEquatable<HobilarTeamIconPalette>
    {
        public readonly int PlayerId, RemapOffset;
        public readonly byte Red, Green, Blue;

        public HobilarTeamIconPalette(int playerId, int remapOffset,
            byte red, byte green, byte blue)
        {
            PlayerId = playerId;
            RemapOffset = remapOffset;
            Red = red;
            Green = green;
            Blue = blue;
        }

        public bool Equals(HobilarTeamIconPalette other) => PlayerId == other.PlayerId &&
            RemapOffset == other.RemapOffset && Red == other.Red && Green == other.Green && Blue == other.Blue;
        public override bool Equals(object obj) => obj is HobilarTeamIconPalette other && Equals(other);
        public override int GetHashCode() => PlayerId ^ RemapOffset << 8 ^ Red << 16 ^ Green << 20 ^ Blue << 24;
    }

    /// <summary>Small pure state machine so owner, remap and actual RGB changes all invalidate art.</summary>
    public sealed class HobilarTeamIconRefresh
    {
        private HobilarTeamIconPalette last;
        public bool Ready { get; private set; }
        public int Revision { get; private set; }

        public bool NeedsRefresh(HobilarTeamIconPalette next) => !Ready || !last.Equals(next);

        public void Commit(HobilarTeamIconPalette palette)
        {
            if (!NeedsRefresh(palette)) return;
            last = palette;
            Ready = true;
            Revision++;
        }

        public void Invalidate() { Ready = false; }
    }

    /// <summary>A single group image can represent one owner's colour only.</summary>
    public static class HobilarTeamIconOwnerPolicy
    {
        public static bool TryUniformOwner(int[] ownerIds, out int owner)
        {
            owner = 0;
            if (ownerIds == null || ownerIds.Length == 0) return false;
            for (int i = 0; i < ownerIds.Length; i++)
            {
                int candidate = ownerIds[i];
                if (candidate < 1 || candidate > 8 || (owner != 0 && candidate != owner))
                {
                    owner = 0;
                    return false;
                }
                owner = candidate;
            }
            return true;
        }
    }
}
