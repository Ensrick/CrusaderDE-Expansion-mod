using System;
using System.IO;
using CrusaderDE;
using Noesis;
using SHCDESE.API;
using UnityEngine;

namespace RangerPrototype
{
    /// <summary>
    /// Main-thread bridge from the game's Knight body palette to three Noesis icon surfaces.
    /// No PNG is considered team-ready until its neutral/mask pair has decoded and composited.
    /// </summary>
    internal sealed class HobilarNoesisTeamIcons
    {
        private readonly HobilarUiRoute route;
        private readonly HobilarTeamIconRefresh refresh = new HobilarTeamIconRefresh();
        private HobilarRgbaSurface barracksNeutral, barracksMask;
        private HobilarRgbaSurface hoverNeutral, hoverMask;
        private HobilarRgbaSurface editorNeutral, editorMask;
        private bool sourcesLoaded;

        internal ImageSource Barracks { get; private set; }
        internal ImageSource Hover { get; private set; }
        internal ImageSource Editor { get; private set; }
        internal bool Ready => refresh.Ready && Barracks != null && Hover != null && Editor != null;
        internal int Revision => refresh.Revision;

        internal HobilarNoesisTeamIcons(HobilarUiRoute route) { this.route = route; }

        internal bool TryRefresh(MainViewModel vm)
        {
            if (route?.IsConfigured != true || vm == null || !TryNativePalette(vm, out HobilarTeamIconPalette palette))
            {
                Invalidate();
                return false;
            }
            if (!refresh.NeedsRefresh(palette)) return Ready;
            if (!sourcesLoaded) LoadSources();
            ImageSource barracks = Encode(vm, HobilarTeamIconComposer.Compose(
                barracksNeutral, barracksMask, palette.Red, palette.Green, palette.Blue));
            ImageSource hover = Encode(vm, HobilarTeamIconComposer.Compose(
                hoverNeutral, hoverMask, palette.Red, palette.Green, palette.Blue));
            ImageSource editor = Encode(vm, HobilarTeamIconComposer.Compose(
                editorNeutral, editorMask, palette.Red, palette.Green, palette.Blue));
            if (barracks == null || hover == null || editor == null)
                throw new InvalidDataException("Noesis rejected a composited Hobilar icon.");
            Barracks = barracks;
            Hover = hover;
            Editor = editor;
            refresh.Commit(palette);
            return true;
        }

        internal void Invalidate()
        {
            Barracks = Hover = Editor = null;
            refresh.Invalidate();
        }

        private void LoadSources()
        {
            barracksNeutral = Decode(route.BarracksNeutralIconPath);
            barracksMask = Decode(route.BarracksTeamMaskPath);
            hoverNeutral = Decode(route.BarracksHoverNeutralIconPath);
            hoverMask = Decode(route.BarracksHoverTeamMaskPath);
            editorNeutral = Decode(route.EditorNeutralIconPath);
            editorMask = Decode(route.EditorTeamMaskPath);
            sourcesLoaded = true;
        }

        private static bool TryNativePalette(MainViewModel vm, out HobilarTeamIconPalette palette)
        {
            palette = default;
            int owner;
            try
            {
                owner = vm.IsMapEditorMode
                    ? EditorDirector.instance?.ActivePlayerID ?? 0
                    : GamePlayerManagerAPI.Instance.GetLocalPlayerId();
            }
            catch (Exception) { return false; }
            return TryNativePaletteForOwner(owner, out palette);
        }

        internal static bool TryNativePaletteForOwner(int owner, out HobilarTeamIconPalette palette)
        {
            palette = default;
            // During menu/map transitions these game singletons can be incomplete. That is a
            // transient unavailable palette, not a malformed PNG and not a permanent art error.
            try
            {
                spriteLoader loader = spriteLoader.instance;
                if (loader == null || !loader.spritesLoaded) return false;
                int[] remap = SpriteMapping.remapColours;
                if (remap == null || owner < 1 || owner > 8 || owner >= remap.Length) return false;
                int offset = remap[owner];
                if (offset < 1 || offset > 8) return false;
                var file = global::Enums.GM.GM_BODY_KNIGHT;
                if (loader.GetGMSprite(file, 0) == null) return false;
                Material nativeMaterial = loader.GetGMMaterial(file, offset, 0,
                    out UnityEngine.Color tint, 0);
                if (nativeMaterial?.shader?.name != "Unlit/TeamColour" ||
                    nativeMaterial.GetTexture("_TeamMask") == null) return false;
                Color32 rgb = tint;
                palette = new HobilarTeamIconPalette(owner, offset, rgb.r, rgb.g, rgb.b);
                return true;
            }
            catch (Exception) { return false; }
        }

        internal static HobilarRgbaSurface Decode(string path)
        {
            if (!File.Exists(path)) throw new FileNotFoundException("Approved Hobilar icon is missing.", path);
            Texture2D texture = new Texture2D(2, 2, UnityEngine.TextureFormat.RGBA32, false);
            try
            {
                if (!texture.LoadImage(File.ReadAllBytes(path)))
                    throw new InvalidDataException("Hobilar icon is not a decodable PNG: " + path);
                Color32[] pixels = texture.GetPixels32();
                byte[] bytes = new byte[pixels.Length * 4];
                for (int i = 0, n = 0; i < pixels.Length; i++, n += 4)
                {
                    bytes[n] = pixels[i].r;
                    bytes[n + 1] = pixels[i].g;
                    bytes[n + 2] = pixels[i].b;
                    bytes[n + 3] = pixels[i].a;
                }
                return new HobilarRgbaSurface(texture.width, texture.height, bytes);
            }
            finally { UnityEngine.Object.Destroy(texture); }
        }

        internal static ImageSource Encode(MainViewModel vm, HobilarRgbaSurface surface)
        {
            Texture2D texture = new Texture2D(surface.Width, surface.Height,
                UnityEngine.TextureFormat.RGBA32, false);
            try
            {
                Color32[] pixels = new Color32[surface.Width * surface.Height];
                for (int i = 0, n = 0; i < pixels.Length; i++, n += 4)
                    pixels[i] = new Color32(surface.Pixels[n], surface.Pixels[n + 1],
                        surface.Pixels[n + 2], surface.Pixels[n + 3]);
                texture.SetPixels32(pixels);
                texture.Apply(false, false);
                return vm.LoadImageFile(texture.EncodeToPNG());
            }
            finally { UnityEngine.Object.Destroy(texture); }
        }
    }
}
