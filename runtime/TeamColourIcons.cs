using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using BepInEx.Logging;
using CrusaderDE;
using MonoMod.RuntimeDetour;
using Noesis;
using UnityEngine;

namespace RangerPrototype
{
    /// <summary>A team-colourable icon: the approved red original, its neutral base and team mask.</summary>
    public sealed class TeamIcon
    {
        public TeamIcon(string red, string neutral, string team) { Red = red; Neutral = neutral; Team = team; }
        public string Red { get; }
        public string Neutral { get; }
        public string Team { get; }
    }

    /// <summary>
    /// GUI-10. The author: "make sure the icon changes color in the editor and in the barracks where
    /// red is, there must be the team color."
    ///
    /// How native does it, traced in the installed build: portraits are never tinted at runtime. The
    /// game ships eight pre-painted copies of each UI portrait and <c>MainViewModel.UpdateUITroopSprites
    /// (colour, arabic)</c> re-points roughly 200 resource bindings whenever the player's colour is set -
    /// skirmish start, save load, multiplayer, and the map editor's player switch. The Ranger's icons are
    /// plain files the mod loads once, so they stayed red forever.
    ///
    /// This hooks that same method to learn the colour (so every path native covers, this covers), and
    /// tints the Ranger's neutral icon with the <b>game's own world-sprite team colour</b>, read from the
    /// Archer body material - the exact colour on the Ranger's tunic in the field - using the same
    /// formula the world sprite uses: <c>pixel = neutral x ((1 - m) + m x teamColour)</c>. Red players get
    /// the author's approved original file, byte for byte. Built by scripts/build-ranger-team-icons.py.
    /// </summary>
    public sealed class TeamColourIcons : IDisposable
    {
        private delegate void UpdateDelegate(MainViewModel self, int colour, bool arabic);
        // UI order (1 Red, 2 Orange, 3 Yellow, 4 Blue, 5 Black, 6 Purple, 7 Light Blue, 8 Green) to
        // the engine colour index the sprite materials use; the inverse of native's UIColourRemap.
        private static readonly int[] UiToEngine = { 1, 1, 3, 4, 2, 6, 5, 7, 8 };
        private readonly ManualLogSource log;
        private readonly Dictionary<string, ImageSource> cache = new Dictionary<string, ImageSource>();
        private readonly UpdateDelegate callback;
        private Hook hook;
        private UpdateDelegate original;
        private bool disposed, warned;

        public int UiColour { get; private set; } = 1;
        /// <summary>Tinted images produced so far; the headless editor gate requires this to move.</summary>
        public int TintCount { get; private set; }
        public event Action Changed;

        public TeamColourIcons(ManualLogSource log)
        {
            this.log = log ?? throw new ArgumentNullException(nameof(log));
            MethodInfo method = typeof(MainViewModel).GetMethod("UpdateUITroopSprites",
                BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic, null,
                new[] { typeof(int), typeof(bool) }, null) ?? throw new MissingMethodException("MainViewModel.UpdateUITroopSprites");
            callback = Detour;
            hook = new Hook(method, callback);
            original = hook.GenerateTrampoline<UpdateDelegate>();
            log.LogInfo("Ranger icons follow the player's team colour (UpdateUITroopSprites).");
        }

        private void Detour(MainViewModel self, int colour, bool arabic)
        {
            original(self, colour, arabic);
            try
            {
                int ui = colour >= 1 && colour <= 8 ? colour : 1;   // native's default case is red
                if (ui == UiColour) return;
                UiColour = ui;
                log.LogInfo($"RANGER_TEAM_ICONS colour ui={ui} engine={UiToEngine[ui]}");
                Changed?.Invoke();
            }
            catch (Exception error) { if (!warned) { warned = true; log.LogWarning("Team icon refresh failed: " + error.Message); } }
        }

        /// <summary>The icon in the current player colour, or null if its files are missing.</summary>
        public ImageSource Get(TeamIcon icon)
        {
            if (disposed || icon == null || !File.Exists(icon.Red)) return null;
            MainViewModel vm = MainViewModel.Instance;
            if (vm == null) return null;
            string key = icon.Red + "|" + UiColour;
            if (cache.TryGetValue(key, out ImageSource cached) && cached != null) return cached;
            ImageSource result = null;
            try
            {
                if (UiColour != 1 && File.Exists(icon.Neutral) && File.Exists(icon.Team) &&
                    TryTeamColour(out UnityEngine.Color colour))
                {
                    result = vm.LoadImageFile(Tint(icon, colour));
                    TintCount++;
                }
            }
            catch (Exception error)
            {
                if (!warned) { warned = true; log.LogWarning("Team icon tint failed, keeping red: " + error.Message); }
            }
            // Red players, and any failure, get the approved original exactly.
            if (result == null) result = vm.LoadImageFile(File.ReadAllBytes(icon.Red));
            cache[key] = result;
            return result;
        }

        private bool TryTeamColour(out UnityEngine.Color colour)
        {
            colour = default;
            spriteLoader loader = spriteLoader.instance;
            if (loader == null) return false;
            loader.GetGMMaterial(global::Enums.GM.GM_BODY_ARCHER, UiToEngine[UiColour], 0, out colour, 0);
            return true;
        }

        private static byte[] Tint(TeamIcon icon, UnityEngine.Color c)
        {
            Texture2D neutral = Load(icon.Neutral), team = Load(icon.Team), output = null;
            try
            {
                if (neutral.width != team.width || neutral.height != team.height)
                    throw new InvalidDataException("Neutral and team images differ in size: " + icon.Neutral);
                Color32[] n = neutral.GetPixels32(), m = team.GetPixels32();
                var o = new Color32[n.Length];
                for (int i = 0; i < n.Length; i++)
                {
                    float a = m[i].r / 255f;
                    o[i] = new Color32(Scale(n[i].r, (1 - a) + a * c.r), Scale(n[i].g, (1 - a) + a * c.g),
                                       Scale(n[i].b, (1 - a) + a * c.b), n[i].a);
                }
                output = new Texture2D(neutral.width, neutral.height, UnityEngine.TextureFormat.RGBA32, false);
                output.SetPixels32(o);
                output.Apply(false, false);
                return ImageConversion.EncodeToPNG(output);
            }
            finally
            {
                UnityEngine.Object.Destroy(neutral); UnityEngine.Object.Destroy(team);
                if (output != null) UnityEngine.Object.Destroy(output);
            }
        }

        private static byte Scale(byte value, float factor) =>
            (byte)Math.Max(0, Math.Min(255, (int)Math.Round(value * factor)));

        private static Texture2D Load(string path)
        {
            var texture = new Texture2D(2, 2, UnityEngine.TextureFormat.RGBA32, false);
            if (!ImageConversion.LoadImage(texture, File.ReadAllBytes(path), false))
                throw new InvalidDataException("Could not decode " + path);
            return texture;
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            hook?.Dispose();
            cache.Clear();
        }
    }
}
