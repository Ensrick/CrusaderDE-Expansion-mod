using BepInEx.Logging;
using MonoMod.RuntimeDetour;
using R3;
using SHCDESE.API;
using SHCDESE.EventAPI;
using SHCDESE.EventAPI.Units;
using SHCDESE.Interop;
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Text.Json;
using UnityEngine;

namespace RangerPrototype
{
    /// <summary>
    /// Private Ranger frames and an optional Hobilar Knight atlas selected by concrete unit
    /// identity. Never registers a global atlas override. Initialize/Refresh/Dispose must run
    /// on the Unity thread.
    /// The owning runtime must keep this object rooted for the process lifetime.
    /// </summary>
    /// <summary>UNIT-05m/p appearance lookup by exact global unit ID.</summary>
    public delegate bool HobilarAppearanceLookup(int globalId, out byte appearance);

    public sealed class PrivateSpriteRuntime : IDisposable
    {
        private delegate void SetBodySpriteDelegate(SpriteRenderer renderer, int file, int image,
            int colour, bool alternate, int chopFeet, int transparency);

        private readonly ManualLogSource log;
        private readonly Func<int, bool> isRanger;
        private readonly Func<int, bool> isHobilar;
        private readonly object engineLock;
        private readonly Dictionary<SpriteRenderer, Binding> bindings =
            new Dictionary<SpriteRenderer, Binding>(RendererReferenceComparer.Instance);
        private readonly Dictionary<int, Sprite> normal = new Dictionary<int, Sprite>();
        private readonly Dictionary<int, Sprite> alternate = new Dictionary<int, Sprite>();
        private readonly List<IDisposable> subscriptions = new List<IDisposable>();
        private readonly List<UnityEngine.Object> ownedAssets = new List<UnityEngine.Object>();
        private readonly HashSet<int> missingFrames = new HashSet<int>();
        private readonly HashSet<int> missingHobilarFrames = new HashSet<int>();
        private readonly Material[] materials = new Material[7];
        private HobilarAtlas hobilar;
        private HobilarVariantAtlases hobilarVariants;
        private Hook hook;
        private SetBodySpriteDelegate original;
        private bool initialized;
        private bool disposed;
        private bool loggedApplied;
        private bool loggedFailure;
        private bool loggedHobilarApplied;
        private bool smoothMelee;
        private bool smoothWalk;
        private int alternateMeleeHitSample = 16;
        private StreamWriter frameTrace;
        private bool traceVanillaArchers;
        private readonly HashSet<string> tracedFrames = new HashSet<string>();
        // EDITOR-01. The map editor's placement ghost is not a unit: GameMap draw-record case 5
        // paints a pooled "simpleSprite" cursor through the same SpriteMapping.SetBodySprite this
        // class already hooks, but with no unit id, no global id and colour 0. So it never reaches
        // the per-unit binding dictionary and the native carrier art stands. These few fields let
        // the ghost be repainted by renderer identity instead, and only while the corresponding
        // typed placement is armed. Keying on the carrier alone would repaint ordinary ghosts.
        private static readonly FieldInfo CursorGameObjectField =
            typeof(GameMap).GetField("mouseCursorGO", BindingFlags.Instance | BindingFlags.NonPublic);
        private static readonly FieldInfo SecondCursorGameObjectField =
            typeof(GameMap).GetField("mouseCursorGO2", BindingFlags.Instance | BindingFlags.NonPublic);
        private SpriteRenderer ghostRenderer;
        private Sprite ghostNativeSprite;
        private Material ghostNativeMaterial;
        private bool ghostOwned;
        // Bounded EDITOR-01 diagnostics: the 0.8.32 log had no ghost line at all, so every armed
        // session now reports whether the native cursor paint reached this hook and what it chose.
        private const int GhostDiagnosticLimit = 24;
        private int ghostDiagnosticLines;
        private int ghostSessionCursorPaints;
        private int ghostSessionRepaints;
        private readonly SortedSet<int> ghostSessionFiles = new SortedSet<int>();

        public PrivateSpriteRuntime(ManualLogSource log, Func<int, bool> isRanger)
            : this(log, isRanger, null)
        {
        }

        /// <summary>
        /// The optional predicate must identify a live, typed Hobilar by global unit ID.
        /// Supplying it alone changes nothing; Initialize must also receive HobilarAtlas.
        /// </summary>
        public PrivateSpriteRuntime(ManualLogSource log, Func<int, bool> isRanger, Func<int, bool> isHobilar)
        {
            this.log = log ?? throw new ArgumentNullException(nameof(log));
            this.isRanger = isRanger ?? throw new ArgumentNullException(nameof(isRanger));
            this.isHobilar = isHobilar;
            engineLock = typeof(EngineInterface).GetField("threadLock", BindingFlags.Static | BindingFlags.NonPublic).GetValue(null);
        }

        public int NormalFrameCount => normal.Count;
        public int AlternateFrameCount => alternate.Count;
        public int HobilarNormalFrameCount => hobilar?.Normal.Count ?? 0;
        public int HobilarAlternateFrameCount => hobilar?.Alternate.Count ?? 0;
        public bool HasHobilarAtlas => hobilar != null;
        public event Action<int, uint, bool, int, int, int> VisualFrameObserved;

        /// <summary>
        /// EDITOR-01. Set by the HUD adapter: true only while the mod's own Ranger placement is
        /// armed on the editor Units tab. While it is true, the map editor's placement ghost is
        /// repainted from the Ranger atlas; while it is false, nothing about the cursor changes.
        /// Left null, the ghost behaves exactly as it always has.
        /// </summary>
        public Func<bool> EditorGhostArmed { get; set; }

        /// <summary>
        /// Optional typed Hobilar editor placement key. The future HUD adapter must return true
        /// only while Hobilar placement is armed on the editor Units tab. File 44 by itself cannot
        /// identify a Hobilar because the pooled cursor has no live unit/global ID.
        /// Left null, Knight placement ghosts retain native art.
        /// </summary>
        public Func<bool> HobilarEditorGhostArmed { get; set; }

        /// <summary>
        /// UNIT-05m/p. Returns the stored coat/pennant byte of an exact Hobilar global ID
        /// (<see cref="RangerPrototype.HobilarAppearance"/>). Null, false, or a missing variant
        /// atlas all fall back to the single base Hobilar atlas, so a build without variant art
        /// behaves exactly as before.
        /// </summary>
        public HobilarAppearanceLookup HobilarAppearance { get; set; }

        /// <summary>Variant colour atlases found next to the base atlas (0 = base atlas only).</summary>
        public int HobilarVariantFileCount => hobilarVariants?.FileCount ?? 0;

        /// <summary>
        /// ART-11. Donor strides shown per native 16-step gait cycle. 2.0 is the old behaviour;
        /// lower slows the legs without changing how fast the unit actually travels. Bound to the
        /// plugin's BepInEx config so it can be tuned in game without a rebuild.
        /// </summary>
        public double GaitStridesPerNativeCycle { get; set; } = 1.5;

        private sealed class GaitState
        {
            internal uint GlobalId;
            internal int LastPhase;
            internal double Accumulator;
        }

        // Unity thread only, under the engine lock like every other selector read.
        private readonly Dictionary<int, GaitState> gait = new Dictionary<int, GaitState>();
        public bool HasSmoothMelee => smoothMelee;
        public bool HasSmoothWalk => smoothWalk;
        public int AlternateMeleeHitSample => alternateMeleeHitSample;
        public int ExpectedAlternateFinalPoseHoldUpdates => alternateMeleeHitSample == 8 ? 2 : 4;

        /// <summary>
        /// Opt-in calibration trace. Records each distinct unit/direction/state/frame combination
        /// once; disabled by default. Enable before entering a map. CSV never changes game state.
        /// </summary>
        public void EnableFrameTrace(string csvPath, bool includeVanillaArchers = false)
        {
            frameTrace?.Dispose();
            tracedFrames.Clear();
            traceVanillaArchers = includeVanillaArchers;
            string directory = Path.GetDirectoryName(Path.GetFullPath(csvPath));
            Directory.CreateDirectory(directory);
            frameTrace = new StreamWriter(csvPath, false) { AutoFlush = true };
            frameTrace.WriteLine("unitId,globalId,isRanger,file,image,atlasIndex,alternate,direction,movementDirection,aiState,animationFrame,spriteAnimationFrame,animationTimer,aliveState,linkedProductionBuildingId,workerTargetGlobalId");
            log.LogInfo("Ranger frame trace enabled: " + Path.GetFullPath(csvPath));
        }

        /// <summary>
        /// Reads atlas.png, atlas.json, and optional atlas_m.png. JSON uses the SE frame schema:
        /// {pixelsPerUnit:64,frames:[{name:"body_archer-0",rect:{x,y,w,h},pivot:{x,y}}]}.
        /// Rectangles use bottom-left texture coordinates. Missing poses use a clearly logged
        /// Ranger-only approximation until that action receives its own authored frames.
        /// </summary>
        public void Initialize(string atlasDirectory) => Initialize(atlasDirectory, null);

        /// <summary>
        /// A separate Knight atlas is opt-in. The existing Ranger-only call leaves the route
        /// inert, and a Knight atlas cannot be enabled without a typed identity predicate.
        /// </summary>
        public void Initialize(string atlasDirectory, string hobilarAtlasDirectory)
        {
            if (disposed) throw new ObjectDisposedException(nameof(PrivateSpriteRuntime));
            if (initialized) throw new InvalidOperationException("Private sprite runtime is already initialized.");
            if (hobilarAtlasDirectory != null && isHobilar == null)
                throw new InvalidOperationException("HobilarAtlas requires a typed isHobilar predicate.");
            try
            {
                Texture2D colourTexture = LoadTexture(Path.Combine(atlasDirectory, "atlas.png"));
                string maskPath = Path.Combine(atlasDirectory, "atlas_m.png");
                Texture2D mask;
                if (File.Exists(maskPath))
                {
                    mask = LoadTexture(maskPath);
                    if (mask.width != colourTexture.width || mask.height != colourTexture.height)
                        throw new InvalidDataException("Ranger colour and team-mask dimensions differ.");
                }
                else
                {
                    // An all-black team mask preserves source colours while retaining the game's
                    // terrain/feet cutoff shader. It does not pretend to supply team markings.
                    mask = Own(new Texture2D(2, 2, TextureFormat.RGBA32, false));
                    mask.SetPixels(new[] { Color.black, Color.black, Color.black, Color.black });
                    mask.Apply(false, true);
                    log.LogWarning("Ranger atlas has no team mask; team markings are unavailable.");
                }

                ReadFrames(Path.Combine(atlasDirectory, "atlas.json"), colourTexture);
                smoothMelee = HasRange(3000, 192) && HasRange(3200, 192);
                smoothWalk = HasRange(3400, 128);
                log.LogInfo($"Ranger visual tracks: full melee={smoothMelee},16-pose gait={smoothWalk}, alternate hitSample={alternateMeleeHitSample}; selector follows live per-unit clocks.");
                Shader shader = Shader.Find("Unlit/TeamColour");
                if (shader == null) throw new InvalidOperationException("Game TeamColour shader is unavailable.");
                for (int index = 0; index < materials.Length; index++)
                {
                    Material material = Own(new Material(shader));
                    material.name = "RangerPrototype_Chop" + index;
                    material.SetTexture("_TeamMask", mask);
                    material.SetFloat("_SpriteCutoff", index == 0 ? 0f : (index + 4f) / 20f);
                    materials[index] = material;
                }

                if (hobilarAtlasDirectory != null)
                {
                    hobilar = LoadHobilarAtlas(hobilarAtlasDirectory, shader);
                    hobilarVariants = HobilarVariantAtlases.Discover(Path.Combine(hobilarAtlasDirectory, "variants"), shader);
                    if (hobilarVariants != null)
                        log.LogInfo($"Hobilar variant atlases found: {hobilarVariants.FileCount} of {HobilarAppearanceCount}; each loads on first use, missing ones use the base atlas.");
                }

                MethodInfo method = typeof(SpriteMapping).GetMethod(nameof(SpriteMapping.SetBodySprite),
                    BindingFlags.Public | BindingFlags.Static, null,
                    new[] { typeof(SpriteRenderer), typeof(int), typeof(int), typeof(int), typeof(bool), typeof(int), typeof(int) }, null);
                if (method == null) throw new MissingMethodException("SpriteMapping.SetBodySprite");
                hook = new Hook(method, (SetBodySpriteDelegate)SetBodySprite);
                original = hook.GenerateTrampoline<SetBodySpriteDelegate>();
                subscriptions.Add(UnitR3EventHooks.OnUnitUnityVisualSpawn.Observable.Subscribe(OnSpawn));
                subscriptions.Add(UnitR3EventHooks.OnUnitUnityVisualInterpolate.Observable.Subscribe(OnInterpolate));
                subscriptions.Add(UnitR3EventHooks.OnUnitUnityVisualRemove.Observable.Subscribe(OnRemove));
                initialized = true;
                log.LogInfo($"Ranger private sprite runtime ready: {normal.Count} normal, {alternate.Count} alternate frames. Vanilla atlas arrays unchanged.");
                if (hobilar != null)
                    log.LogInfo($"Hobilar private Knight atlas ready: {hobilar.Normal.Count} normal, {hobilar.Alternate.Count} alternate frames. Vanilla atlas arrays unchanged.");
            }
            catch
            {
                Dispose();
                throw;
            }
        }

        private Texture2D LoadTexture(string path, string assetPrefix = "RangerPrototype_", bool markNonReadable = false)
        {
            Texture2D texture = Own(new Texture2D(2, 2, TextureFormat.RGBA32, false));
            // Variant atlases pass markNonReadable: Unity then frees the CPU copy after upload.
            if (!texture.LoadImage(File.ReadAllBytes(path), markNonReadable))
                throw new InvalidDataException("Cannot decode private sprite texture: " + path);
            texture.name = assetPrefix + Path.GetFileName(path);
            texture.filterMode = FilterMode.Point;
            texture.wrapMode = TextureWrapMode.Clamp;
            return texture;
        }

        private sealed class HobilarAtlas
        {
            internal readonly Dictionary<int, Sprite> Normal = new Dictionary<int, Sprite>();
            internal readonly Dictionary<int, Sprite> Alternate = new Dictionary<int, Sprite>();
            internal readonly Material[] Materials = new Material[7];
        }

        private const int HobilarAppearanceCount = RangerPrototype.HobilarAppearance.Count;

        /// <summary>
        /// UNIT-05m/p variant layout under HobilarAtlas/variants/: one shared geometry file
        /// atlas.json (identical rects/pivots for all eight), two team masks mask-pennant.png and
        /// mask-plain.png, and colour atlases named HobilarAppearance.Name, e.g. grey-plain.png.
        /// Only file existence is checked at start-up; each colour atlas is decoded when the first
        /// Hobilar with that appearance is painted.
        /// </summary>
        private sealed class HobilarVariantAtlases
        {
            internal string Directory;
            internal Shader Shader;
            internal readonly bool[] Present = new bool[HobilarAppearanceCount];
            internal readonly HobilarAtlas[] Loaded = new HobilarAtlas[HobilarAppearanceCount];
            internal readonly bool[] Failed = new bool[HobilarAppearanceCount];
            internal readonly Texture2D[] Masks = new Texture2D[2];
            internal int FileCount;

            internal static HobilarVariantAtlases Discover(string directory, Shader shader)
            {
                if (!System.IO.Directory.Exists(directory) || !File.Exists(Path.Combine(directory, "atlas.json")))
                    return null;
                var set = new HobilarVariantAtlases { Directory = directory, Shader = shader };
                for (byte value = 0; value < HobilarAppearanceCount; value++)
                {
                    bool pennant = RangerPrototype.HobilarAppearance.HasPennant(value);
                    set.Present[value] = File.Exists(set.ColourPath(value)) && File.Exists(set.MaskPath(pennant));
                    if (set.Present[value]) set.FileCount++;
                }
                return set.FileCount == 0 ? null : set;
            }

            internal string ColourPath(byte value) => Path.Combine(Directory, RangerPrototype.HobilarAppearance.Name(value) + ".png");
            internal string MaskPath(bool pennant) => Path.Combine(Directory, pennant ? "mask-pennant.png" : "mask-plain.png");
        }

        /// <summary>
        /// The atlas for one exact Hobilar: its coat/pennant variant when that art is installed and
        /// valid, otherwise the base atlas. A variant that fails to load is logged once and never retried.
        /// </summary>
        private HobilarAtlas ResolveHobilarAtlas(uint globalId)
        {
            HobilarVariantAtlases set = hobilarVariants;
            HobilarAppearanceLookup lookup = HobilarAppearance;
            if (set == null || lookup == null || globalId == 0 || globalId > int.MaxValue) return hobilar;
            if (!lookup((int)globalId, out byte value) || !RangerPrototype.HobilarAppearance.IsValid(value) ||
                !set.Present[value] || set.Failed[value]) return hobilar;
            if (set.Loaded[value] != null) return set.Loaded[value];
            var clock = System.Diagnostics.Stopwatch.StartNew();
            string name = RangerPrototype.HobilarAppearance.Name(value);
            try
            {
                bool pennant = RangerPrototype.HobilarAppearance.HasPennant(value);
                int maskSlot = pennant ? 1 : 0;
                Texture2D colour = LoadTexture(set.ColourPath(value), "HobilarPrototype_", markNonReadable: true);
                Texture2D mask = set.Masks[maskSlot] ?? (set.Masks[maskSlot] =
                    LoadTexture(set.MaskPath(pennant), "HobilarPrototype_", markNonReadable: true));
                if (mask.width != colour.width || mask.height != colour.height)
                    throw new InvalidDataException("Hobilar variant colour and team-mask dimensions differ.");
                var atlas = new HobilarAtlas();
                ReadHobilarFrames(Path.Combine(set.Directory, "atlas.json"), colour, atlas);
                if (atlas.Normal.Count != 1568 || atlas.Alternate.Count != 512)
                    throw new InvalidDataException($"Incomplete Hobilar variant atlas: {atlas.Normal.Count} normal, {atlas.Alternate.Count} alternate; expected 1568/512.");
                for (int index = 0; index < atlas.Materials.Length; index++)
                {
                    Material material = Own(new Material(set.Shader));
                    material.name = "HobilarPrototype_" + name + "_Chop" + index;
                    material.SetTexture("_TeamMask", mask);
                    material.SetFloat("_SpriteCutoff", index == 0 ? 0f : (index + 4f) / 20f);
                    atlas.Materials[index] = material;
                }
                set.Loaded[value] = atlas;
                log.LogInfo($"Hobilar variant atlas {name} loaded for global {globalId} in {clock.ElapsedMilliseconds} ms.");
                return atlas;
            }
            catch (Exception ex)
            {
                set.Failed[value] = true;
                log.LogError($"Hobilar variant atlas {name} rejected; base atlas used: {ex}");
                return hobilar;
            }
        }

        private HobilarAtlas LoadHobilarAtlas(string directory, Shader shader)
        {
            // A partial Atlas is useful for art QA but cannot be routed in-game: both native
            // Knight parity families and all movement x midpoints must be present together.
            string maskPath = Path.Combine(directory, "atlas_m.png");
            if (!File.Exists(maskPath))
                throw new InvalidDataException("HobilarAtlas requires its own team mask: " + maskPath);
            Texture2D colour = LoadTexture(Path.Combine(directory, "atlas.png"), "HobilarPrototype_");
            Texture2D mask = LoadTexture(maskPath, "HobilarPrototype_");
            if (mask.width != colour.width || mask.height != colour.height)
                throw new InvalidDataException("Hobilar colour and team-mask dimensions differ.");
            var atlas = new HobilarAtlas();
            ReadHobilarFrames(Path.Combine(directory, "atlas.json"), colour, atlas);
            if (atlas.Normal.Count != 1568 || atlas.Alternate.Count != 512)
                throw new InvalidDataException($"Incomplete Hobilar Knight atlas: {atlas.Normal.Count} normal, {atlas.Alternate.Count} alternate; expected 1568/512.");
            for (int index = 0; index < atlas.Materials.Length; index++)
            {
                Material material = Own(new Material(shader));
                material.name = "HobilarPrototype_Chop" + index;
                material.SetTexture("_TeamMask", mask);
                material.SetFloat("_SpriteCutoff", index == 0 ? 0f : (index + 4f) / 20f);
                atlas.Materials[index] = material;
            }
            return atlas;
        }

        private void ReadHobilarFrames(string path, Texture2D texture, HobilarAtlas atlas)
        {
            using (JsonDocument document = JsonDocument.Parse(File.ReadAllText(path)))
            {
                JsonElement root = document.RootElement;
                float defaultPpu = root.TryGetProperty("pixelsPerUnit", out JsonElement globalPpu) ? globalPpu.GetSingle() : 64f;
                foreach (JsonElement frame in root.GetProperty("frames").EnumerateArray())
                {
                    string name = frame.GetProperty("name").GetString();
                    const string prefix = "body_knight-";
                    if (string.IsNullOrEmpty(name) || !name.StartsWith(prefix, StringComparison.Ordinal))
                        throw new InvalidDataException("Expected body_knight-N or body_knight-Nx: " + name);
                    bool isAlternate = name.EndsWith("x", StringComparison.Ordinal);
                    string suffix = name.Substring(prefix.Length);
                    if (isAlternate) suffix = suffix.Substring(0, suffix.Length - 1);
                    if (!int.TryParse(suffix, NumberStyles.None, CultureInfo.InvariantCulture, out int index) ||
                        !IsRequiredHobilarIndex(index, isAlternate))
                        throw new InvalidDataException("Unexpected Hobilar Knight frame: " + name);
                    Dictionary<int, Sprite> target = isAlternate ? atlas.Alternate : atlas.Normal;
                    if (target.ContainsKey(index)) throw new InvalidDataException("Duplicate Hobilar Knight frame: " + name);
                    JsonElement rect = frame.GetProperty("rect");
                    JsonElement pivot = frame.GetProperty("pivot");
                    float x = rect.GetProperty("x").GetSingle(), y = rect.GetProperty("y").GetSingle();
                    float w = rect.GetProperty("w").GetSingle(), h = rect.GetProperty("h").GetSingle();
                    float px = pivot.GetProperty("x").GetSingle(), py = pivot.GetProperty("y").GetSingle();
                    float ppu = frame.TryGetProperty("pixelsPerUnit", out JsonElement localPpu) ? localPpu.GetSingle() : defaultPpu;
                    if (!Finite(x) || !Finite(y) || !Finite(w) || !Finite(h) || !Finite(px) || !Finite(py) || !Finite(ppu) ||
                        x < 0 || y < 0 || w <= 0 || h <= 0 || ppu <= 0 || x + w > texture.width || y + h > texture.height)
                        throw new InvalidDataException("Invalid Hobilar frame geometry: " + name);
                    Sprite sprite = Own(Sprite.Create(texture, new Rect(x, y, w, h), new Vector2(px, py), ppu, 0, SpriteMeshType.FullRect));
                    sprite.name = "HobilarPrototype_" + name;
                    target.Add(index, sprite);
                }
            }
        }

        private static bool IsRequiredHobilarIndex(int index, bool alternate)
        {
            return alternate ? (index >= 0 && index <= 255) || (index >= 720 && index <= 975) :
                (index >= 0 && index <= 255) || (index >= 384 && index <= 975) ||
                (index >= 1104 && index <= 1823);
        }

        private T Own<T>(T asset) where T : UnityEngine.Object
        {
            asset.hideFlags = HideFlags.HideAndDontSave;
            UnityEngine.Object.DontDestroyOnLoad(asset);
            ownedAssets.Add(asset);
            return asset;
        }

        private void ReadFrames(string path, Texture2D texture)
        {
            using (JsonDocument document = JsonDocument.Parse(File.ReadAllText(path)))
            {
                JsonElement root = document.RootElement;
                alternateMeleeHitSample = root.TryGetProperty("alternateMeleeHitSample", out JsonElement hitSample) ? hitSample.GetInt32() : 16;
                if (alternateMeleeHitSample != 8 && alternateMeleeHitSample != 16)
                    throw new InvalidDataException("Unsupported alternateMeleeHitSample; expected8 or16.");
                float defaultPpu = root.TryGetProperty("pixelsPerUnit", out JsonElement globalPpu) ? globalPpu.GetSingle() : 64f;
                foreach (JsonElement frame in root.GetProperty("frames").EnumerateArray())
                {
                    string name = frame.GetProperty("name").GetString();
                    const string prefix = "body_archer-";
                    if (string.IsNullOrEmpty(name) || !name.StartsWith(prefix, StringComparison.Ordinal))
                        throw new InvalidDataException("Expected body_archer-N or body_archer-Nx: " + name);
                    bool isAlternate = name.EndsWith("x", StringComparison.Ordinal);
                    string suffix = name.Substring(prefix.Length);
                    if (isAlternate) suffix = suffix.Substring(0, suffix.Length - 1);
                    if (!int.TryParse(suffix, NumberStyles.None, CultureInfo.InvariantCulture, out int index) || index < 0 || index > 65535)
                        throw new InvalidDataException("Invalid Ranger frame index: " + name);
                    Dictionary<int, Sprite> target = isAlternate ? alternate : normal;
                    if (target.ContainsKey(index)) throw new InvalidDataException("Duplicate Ranger frame: " + name);
                    JsonElement rect = frame.GetProperty("rect");
                    JsonElement pivot = frame.GetProperty("pivot");
                    float x = rect.GetProperty("x").GetSingle(), y = rect.GetProperty("y").GetSingle();
                    float w = rect.GetProperty("w").GetSingle(), h = rect.GetProperty("h").GetSingle();
                    float px = pivot.GetProperty("x").GetSingle(), py = pivot.GetProperty("y").GetSingle();
                    float ppu = frame.TryGetProperty("pixelsPerUnit", out JsonElement localPpu) ? localPpu.GetSingle() : defaultPpu;
                    if (!Finite(x) || !Finite(y) || !Finite(w) || !Finite(h) || !Finite(px) || !Finite(py) || !Finite(ppu) ||
                        x < 0 || y < 0 || w <= 0 || h <= 0 || ppu <= 0 || x + w > texture.width || y + h > texture.height)
                        throw new InvalidDataException("Invalid Ranger frame geometry: " + name);
                    Sprite sprite = Own(Sprite.Create(texture, new Rect(x, y, w, h), new Vector2(px, py), ppu, 0, SpriteMeshType.FullRect));
                    sprite.name = "RangerPrototype_" + name;
                    target.Add(index, sprite);
                }
                if (normal.Count == 0) throw new InvalidDataException("Ranger atlas has no normal frames.");
            }
        }

        private static bool Finite(float value) => !float.IsNaN(value) && !float.IsInfinity(value);

        private bool HasRange(int first, int count)
        {
            for (int i = first; i < first + count; i++) if (!normal.ContainsKey(i)) return false;
            return true;
        }

        private void OnSpawn(UnitUnityVisualSpawnEventArgs args)
        {
            if (args != null && args.UnitId > 0 && args.SpriteRenderer != null)
                bindings[args.SpriteRenderer] = new Binding { UnitId = args.UnitId };
        }

        private void OnInterpolate(UnitUnityVisualInterpolateEventArgs args)
        {
            Chimp chimp = args?.Chimp;
            if (chimp == null || chimp.objectID <= 0 || chimp.sprRenderer == null) return;
            try
            {
                bool ranger = isRanger(chimp.objectID);
                int hobilarState = -1;
                uint hobilarGlobalId = 0;
                bool hobilarUnit = chimp.file1 == (int)SHCDESE.Interop.GM.GM_BODY_KNIGHT &&
                    TryReadHobilarContext(chimp.objectID, out hobilarGlobalId, out hobilarState);
                bool repaint = !bindings.TryGetValue(chimp.sprRenderer, out Binding binding) ||
                    binding.UnitId != chimp.objectID || binding.WasRanger != ranger || !binding.HasFrame;
                if (binding == null || binding.UnitId != chimp.objectID)
                    bindings[chimp.sprRenderer] = binding = new Binding { UnitId = chimp.objectID };
                repaint |= HobilarSpriteSelection.NeedsRepaint(binding.WasHobilar, hobilarUnit,
                    binding.GlobalId, hobilarGlobalId, binding.LastAppliedState, hobilarState,
                    binding.LastAppliedIndex, chimp.image1 - 1);
                binding.WasRanger = ranger;
                binding.WasHobilar = hobilarUnit;
                if (ranger && binding.HasFrame && TryVisualIndex(binding.UnitId, binding.Frame.Image - 1, out int visualIndex))
                    repaint |= visualIndex != binding.LastAppliedIndex;
                if (repaint)
                    SpriteMapping.SetBodySprite(chimp.sprRenderer, chimp.file1, chimp.image1, chimp.colour1,
                        chimp.altFrame1Set, chimp.chopFeet, chimp.transparency);
            }
            catch (Exception ex) { LogFailure(ex); }
        }

        private void OnRemove(UnitUnityVisualRemoveEventArgs args)
        {
            SpriteRenderer renderer = args?.Chimp?.sprRenderer;
            if (!ReferenceEquals(renderer, null)) bindings.Remove(renderer);
        }

        private void SetBodySprite(SpriteRenderer renderer, int file, int image, int colour, bool alt, int chopFeet, int transparency)
        {
            original(renderer, file, image, colour, alt, chopFeet, transparency);
            if (renderer == null) return;
            if (ghostOwned && ReferenceEquals(ghostRenderer, renderer))
            {
                // Native has just repainted the pooled cursor. Discard the prior ghost ownership
                // without restoring an older native frame; a new overlay captures this draw below.
                ForgetEditorGhostOwnership();
            }
            // EDITOR-01 (0.8.38). The pooled cursor is decided BEFORE the per-unit bindings: it
            // is never a unit, and a binding left on its pooled renderer by an earlier unit would
            // otherwise send the ghost down the unit path, which silently keeps native art.
            if (TryPaintEditorGhost(renderer, file, image, alt, chopFeet)) return;
            if (file == (int)SHCDESE.Interop.GM.GM_BODY_KNIGHT && hobilar != null)
            {
                // Unbound file-44 renderers keep native art; the editor cursor was handled above.
                if (bindings.ContainsKey(renderer))
                    PaintHobilar(renderer, file, image, colour, alt, chopFeet, transparency);
                return;
            }
            if (file != (int)SHCDESE.Interop.GM.GM_BODY_ARCHER) return;
            if (!bindings.TryGetValue(renderer, out Binding binding)) return;
            binding.Frame = new FrameRequest(file, image, colour, alt, chopFeet, transparency);
            binding.HasFrame = true;
            binding.Replaced = false;
            try
            {
                binding.WasRanger = isRanger(binding.UnitId);
                TraceFrame(binding.UnitId, binding.WasRanger, file, image, alt);
                if (!binding.WasRanger)
                {
                    if (TryReadContext(binding.UnitId, out uint ordinaryGlobal, out _, out int ordinaryState))
                        VisualFrameObserved?.Invoke(binding.UnitId, ordinaryGlobal, false, ordinaryState, image - 1, image - 1);
                    return;
                }
                int index = image - 1; // The game's getBodyImage maps image IDs to zero-based slots.
                int replacementIndex = index;
                Sprite replacement = null;
                if (alt) alternate.TryGetValue(index, out replacement);
                if (replacement == null) normal.TryGetValue(index, out replacement);
                bool hasContext = TryReadContext(binding.UnitId, out uint globalId, out int direction, out int state);
                if (!hasContext || binding.GlobalId != globalId)
                {
                    // A pooled renderer/native slot must never inherit another entity's corpse pose.
                    binding.LastDeathSprite = null;
                    binding.LastDeathIndex = -1;
                    binding.GlobalId = hasContext ? globalId : 0;
                }
                // Native lethal melee selects death113/114, whereas the original authored
                // atlas contains death111. These native blocks share the SAME24-phase table.
                // Reuse the actual donor falling sequence, not its final corpse fallback.
                if (hasContext && state >= 110 && state <= 116)
                {
                    int mappedDeath = index >= 1368 && index <= 1559 ? index - 192 :
                        index >= 1560 && index <= 1751 ? index - 384 : index;
                    if (mappedDeath >= 1176 && mappedDeath <= 1367 && normal.TryGetValue(mappedDeath, out Sprite death))
                    {
                        replacement = death;
                        replacementIndex = mappedDeath;
                    }
                }
                if (hasContext && TryVisualIndex(binding.UnitId, index, out int visual) && normal.TryGetValue(visual, out Sprite smooth))
                {
                    replacement = smooth;
                    replacementIndex = visual;
                }
                if (replacement == null)
                {
                    string approximation = "direction-matched neutral Ranger";
                    if (hasContext && state >= 110 && state <= 116)
                    {
                        // Native110 is corpse fading: if the request is unsupported, use the
                        // authored final pose rather than freezing an earlier cached fall pose.
                        if (state == 110 && normal.TryGetValue(1360 + direction, out replacement))
                            replacementIndex = 1360 + direction;
                        if (replacement == null && binding.LastDeathSprite != null && binding.LastDeathDirection == direction)
                        {
                            replacement = binding.LastDeathSprite;
                            replacementIndex = binding.LastDeathIndex;
                        }
                        if (replacement == null && normal.TryGetValue(1360 + direction, out replacement))
                            replacementIndex = 1360 + direction;
                        approximation = "standard Ranger death pose";
                    }
                    if (replacement == null && normal.TryGetValue(direction, out replacement)) replacementIndex = direction;
                    if (replacement == null && normal.TryGetValue(0, out replacement)) replacementIndex = 0;
                    if (missingFrames.Add(index))
                        log.LogWarning($"Ranger frame {index} is not authored; using approximate {approximation} (state {state}, direction {direction}).");
                    if (replacement == null) return; // Invalid/incomplete atlas with no neutral pose.
                }
                if (hasContext && replacementIndex >= 1176 && replacementIndex <= 1367)
                {
                    binding.LastDeathSprite = replacement;
                    binding.LastDeathDirection = direction;
                    binding.LastDeathIndex = replacementIndex;
                }
                renderer.sprite = replacement;
                renderer.sharedMaterial = materials[Math.Min(6, Math.Max(0, chopFeet / 4))];
                // The original call already applied player colour, transparency and sorting state.
                binding.Replaced = true;
                binding.LastAppliedIndex = replacementIndex;
                VisualFrameObserved?.Invoke(binding.UnitId, globalId, true, state, index, replacementIndex);
                if (!loggedApplied)
                {
                    loggedApplied = true;
                    log.LogInfo($"Ranger private sprite applied to unit {binding.UnitId}, frame {index}.");
                }
            }
            catch (Exception ex) { LogFailure(ex); }
        }

        private void PaintHobilar(SpriteRenderer renderer, int file, int image, int colour,
            bool alt, int chopFeet, int transparency)
        {
            // An unbound file-44 renderer can be a native editor ghost. Never repaint it
            // merely because it uses the Knight carrier; a typed live identity is required.
            if (!bindings.TryGetValue(renderer, out Binding binding)) return;
            binding.Frame = new FrameRequest(file, image, colour, alt, chopFeet, transparency);
            binding.HasFrame = true;
            binding.Replaced = false;
            try
            {
                binding.WasHobilar = TryReadHobilarContext(binding.UnitId, out uint globalId, out int state);
                if (!binding.WasHobilar) return;
                if (binding.GlobalId != globalId)
                {
                    binding.LastDeathSprite = null;
                    binding.LastDeathIndex = -1;
                    binding.GlobalId = globalId;
                }
                int nativeIndex = image - 1;
                int atlasIndex = HobilarSpriteSelection.AtlasIndex(state, nativeIndex);
                HobilarAtlas atlas = ResolveHobilarAtlas(globalId);
                Sprite replacement = null;
                if (alt) atlas.Alternate.TryGetValue(atlasIndex, out replacement);
                if (replacement == null) atlas.Normal.TryGetValue(atlasIndex, out replacement);
                if (replacement == null)
                {
                    if (missingHobilarFrames.Add(atlasIndex))
                        log.LogError($"Hobilar Knight frame {atlasIndex} is missing (native={nativeIndex}, state={state}); stock sprite retained.");
                    return;
                }
                renderer.sprite = replacement;
                renderer.sharedMaterial = atlas.Materials[Math.Min(6, Math.Max(0, chopFeet / 4))];
                // The original call supplied owner colour, transparency and sort order.
                binding.Replaced = true;
                binding.LastAppliedIndex = atlasIndex;
                binding.LastAppliedState = state;
                if (!loggedHobilarApplied)
                {
                    loggedHobilarApplied = true;
                    log.LogInfo($"Hobilar private Knight sprite applied to unit {binding.UnitId}, native={nativeIndex}, selected={atlasIndex}, state={state}.");
                }
            }
            catch (Exception ex) { LogFailure(ex); }
        }

        /// <summary>
        /// EDITOR-01. Repaint the map editor's placement cursor from the armed variant's atlas.
        ///
        /// GameMap draw-record case 5 paints the pooled <c>mouseCursorGO</c> through
        /// <c>SpriteMapping.SetBodySprite(renderer, file, image, 0, false, 0, transparency)</c>
        /// with no unit id, direction or AI state, so the index the game asks for is translated
        /// into the variant's own frame at that index and the pose choice stays native. Returns
        /// true when <paramref name="renderer"/> is the cursor during an armed variant session,
        /// so the caller never treats the cursor as a unit, whatever a pooled binding claims.
        /// </summary>
        private bool TryPaintEditorGhost(SpriteRenderer renderer, int file, int image, bool alt, int chopFeet)
        {
            bool rangerArmed = Armed(EditorGhostArmed);
            bool hobilarArmed = hobilar != null && Armed(HobilarEditorGhostArmed);
            if (!rangerArmed && !hobilarArmed) return false;
            try
            {
                if (!IsEditorCursorRenderer(renderer))
                {
                    if ((file == (int)SHCDESE.Interop.GM.GM_BODY_ARCHER || file == (int)SHCDESE.Interop.GM.GM_BODY_KNIGHT) &&
                        !bindings.ContainsKey(renderer))
                        NoteGhostDiagnostic($"EDITOR_GHOST unbound non-cursor paint file={file} image={image} " +
                            $"object={renderer.gameObject.name}; native art kept.");
                    return false;
                }
                // The cursor is pooled: a binding on it can only be a stale unit binding.
                bool staleBinding = bindings.Remove(renderer);
                ghostSessionCursorPaints++;
                ghostSessionFiles.Add(file);
                string route = "native";
                if (rangerArmed && file == (int)SHCDESE.Interop.GM.GM_BODY_ARCHER)
                {
                    int index = image - 1;
                    int chosen = index;
                    if (!normal.TryGetValue(index, out Sprite replacement))
                    {
                        chosen = 0;
                        normal.TryGetValue(0, out replacement);
                    }
                    if (replacement != null)
                    {
                        CaptureEditorGhostNative(renderer);
                        renderer.sprite = replacement;
                        renderer.sharedMaterial = materials[Math.Min(6, Math.Max(0, chopFeet / 4))];
                        route = "ranger:" + chosen;
                    }
                }
                else if (hobilarArmed && file == (int)SHCDESE.Interop.GM.GM_BODY_KNIGHT)
                {
                    int index = image - 1;
                    Sprite replacement = null;
                    if (alt) hobilar.Alternate.TryGetValue(index, out replacement);
                    if (replacement == null) hobilar.Normal.TryGetValue(index, out replacement);
                    if (replacement != null)
                    {
                        CaptureEditorGhostNative(renderer);
                        renderer.sprite = replacement;
                        renderer.sharedMaterial = hobilar.Materials[Math.Min(6, Math.Max(0, chopFeet / 4))];
                        route = "hobilar:" + index;
                    }
                }
                if (route != "native") ghostSessionRepaints++;
                LastEditorGhostRoute = route;
                if (staleBinding || ghostSessionCursorPaints == 1)
                    NoteGhostDiagnostic($"EDITOR_GHOST cursor paint file={file} image={image} rangerArmed={rangerArmed} " +
                        $"hobilarArmed={hobilarArmed} staleBinding={staleBinding} route={route}");
            }
            catch (Exception ex) { LogFailure(ex); }
            return true;
        }

        private static bool Armed(Func<bool> armed)
        {
            return armed != null && armed();
        }

        private void NoteGhostDiagnostic(string line)
        {
            if (ghostDiagnosticLines >= GhostDiagnosticLimit) return;
            ghostDiagnosticLines++;
            log.LogInfo(line + (ghostDiagnosticLines == GhostDiagnosticLimit ? " (EDITOR_GHOST diagnostic limit reached)" : ""));
        }

        /// <summary>
        /// EDITOR-01 diagnostic. Summarises and resets the current armed session's cursor paints:
        /// zero cursor paints means native never drew the placement cursor through the hook.
        /// </summary>
        public string TakeEditorGhostSessionSummary()
        {
            string files = ghostSessionFiles.Count == 0 ? "-" : string.Join("/", ghostSessionFiles);
            string summary = $"cursorPaints={ghostSessionCursorPaints} repainted={ghostSessionRepaints} files={files} last={LastEditorGhostRoute}";
            ghostSessionCursorPaints = 0;
            ghostSessionRepaints = 0;
            ghostSessionFiles.Clear();
            return summary;
        }

        /// <summary>Last route chosen for the editor cursor: "native", "ranger:N" or "hobilar:N".</summary>
        public string LastEditorGhostRoute { get; private set; } = "native";

        /// <summary>
        /// Batch-only EDITOR-01 fixture. Repeats GameMap case 5's exact call on the real pooled
        /// cursor renderer, through the hooked entry point, and returns the route chosen for it.
        /// Throws when the native cursor object does not exist yet.
        /// </summary>
        public string ProbeEditorGhost(int file, int image)
        {
            if (!Application.isBatchMode) throw new InvalidOperationException("Editor ghost probe is batch-only.");
            SpriteRenderer cursor = EditorCursorRenderer();
            if (cursor == null) throw new InvalidOperationException("GameMap.mouseCursorGO has no SpriteRenderer yet.");
            LastEditorGhostRoute = "native";
            SpriteMapping.SetBodySprite(cursor, file, image, 0, false, 0, 0);
            string route = LastEditorGhostRoute;
            string sprite = cursor.sprite != null ? cursor.sprite.name : "<null>";
            bool ours = sprite.StartsWith("RangerPrototype_", StringComparison.Ordinal) ||
                sprite.StartsWith("HobilarPrototype_", StringComparison.Ordinal);
            if (ours != (route != "native"))
                throw new InvalidOperationException($"Editor ghost route {route} disagrees with cursor sprite {sprite}.");
            return route + "|" + sprite;
        }

        private static SpriteRenderer EditorCursorRenderer()
        {
            GameMap map = GameMap.instance;
            if (map == null || CursorGameObjectField == null) return null;
            return CursorGameObjectField.GetValue(map) is GameObject cursor && cursor != null
                ? cursor.GetComponent<SpriteRenderer>() : null;
        }

        private void CaptureEditorGhostNative(SpriteRenderer renderer)
        {
            // Called only after the game's original paint, so these are its current native values.
            ghostRenderer = renderer;
            ghostNativeSprite = renderer.sprite;
            ghostNativeMaterial = renderer.sharedMaterial;
            ghostOwned = true;
        }

        private void ForgetEditorGhostOwnership()
        {
            ghostOwned = false;
            ghostRenderer = null;
            ghostNativeSprite = null;
            ghostNativeMaterial = null;
        }

        private bool IsEditorCursorRenderer(SpriteRenderer renderer)
        {
            GameMap map = GameMap.instance;
            if (map == null || CursorGameObjectField == null) return false;
            // Unity identity (instance ID), not managed reference identity: the renderer handed to
            // SetBodySprite and the one read back here are compared as the same native object.
            if (CursorGameObjectField.GetValue(map) is GameObject first && first != null &&
                first.GetComponent<SpriteRenderer>() == renderer) return true;
            return SecondCursorGameObjectField != null &&
                SecondCursorGameObjectField.GetValue(map) is GameObject second && second != null &&
                second.GetComponent<SpriteRenderer>() == renderer;
        }

        /// <summary>
        /// EDITOR-01. Restore the cursor renderer exactly as the game last painted it. The HUD
        /// adapter calls this when it disarms, because native draw data may stop arriving before
        /// the next <see cref="SetBodySprite"/> would notice - and the cursor object is pooled, so
        /// a stale Ranger or Hobilar sprite left on it could surface somewhere else entirely.
        /// </summary>
        public void ReleaseEditorGhost()
        {
            if (!ghostOwned) return;
            SpriteRenderer renderer = ghostRenderer;
            Sprite nativeSprite = ghostNativeSprite;
            Material nativeMaterial = ghostNativeMaterial;
            ForgetEditorGhostOwnership();
            try
            {
                if (!ReferenceEquals(renderer, null) && renderer != null)
                {
                    renderer.sprite = nativeSprite;
                    renderer.sharedMaterial = nativeMaterial;
                }
            }
            catch (Exception ex) { LogFailure(ex); }
        }

        private unsafe bool TryReadContext(int unitId, out uint globalId, out int direction, out int state)
        {
            lock (engineLock)
            {
            globalId = 0;
            direction = 0;
            state = -1;
            if (!GameUnitManagerAPI.Instance.TryGetUnitById(unitId, out GameUnit* unit) ||
                unit == null || unit->r_GlobalId == 0) return false;
            globalId = unit->r_GlobalId;
            direction = (int)unit->r_Direction & 7;
            state = unit->r_AIState;
            return true;
            }
        }

        private unsafe bool TryReadHobilarContext(int unitId, out uint globalId, out int state)
        {
            globalId = 0;
            state = -1;
            if (hobilar == null || isHobilar == null || unitId <= 0) return false;
            lock (engineLock)
            {
                if (!GameUnitManagerAPI.Instance.TryGetUnitById(unitId, out GameUnit* unit) ||
                    unit == null || unit->r_GlobalId == 0 ||
                    unit->r_UnitChimp != eChimps.CHIMP_TYPE_KNIGHT || !isHobilar(unitId)) return false;
                globalId = unit->r_GlobalId;
                state = unit->r_AIState;
                return true;
            }
        }

        /// <summary>
        /// Presentation only: native animation counter and elapsed native updates, never wall time.
        /// This continues through repeated/reversed carrier image IDs without changing combat AI.
        /// The common native loop uses (last+delay&lt;current), so an interval is delay+1 updates.
        /// GameUnit+38/+3C/+40 are native manager+694/+698/+69C; counter is GameUnit+2AC.
        /// </summary>
        private unsafe bool TryVisualIndex(int unitId, int nativeIndex, out int index)
        {
            // Native simulation runs on a separate thread. Sample a single coherent phase,
            // including its current/last clocks and interval, before touching Unity objects.
            lock (engineLock) return TryVisualIndexLocked(unitId, nativeIndex, out index);
        }

        private unsafe bool TryVisualIndexLocked(int unitId, int nativeIndex, out int index)
        {
            index = nativeIndex;
            if (!GameUnitManagerAPI.Instance.TryGetUnitById(unitId, out GameUnit* unit) || unit == null || unit->r_GlobalId == 0)
                return false;
            int state = unit->r_AIState;
            if (smoothMelee && (state == 106 || state == 107))
            {
                byte* pointer = (byte*)unit;
                uint current = *(uint*)(pointer + 0x3C), last = *(uint*)(pointer + 0x38);
                int delay = *(int*)(pointer + 0x40);
                if (delay < 0 || delay > 100 || current < last) return false;
                double fraction = Math.Min(.999, (double)(current - last) / (delay + 1));
                double phase = unit->r_AnimationTimer + fraction;
                bool alternateAttack = state == 106 && *(ushort*)(pointer + 0x37C) == 1;
                // Both art contracts use the same192 private IDs. Only metadata from
                // this exact atlas may opt into the new source-time distribution.
                double visualPhase = !alternateAttack ? phase * 2 : alternateMeleeHitSample == 8
                    ? (phase < 4 ? phase * 2 : 8 + (phase - 4) * 8)
                    : phase * 4;
                int sample = Math.Min(23, Math.Max(0, (int)Math.Floor(visualPhase)));
                // Native requested image carries the camera-relative attack facing. Unit direction
                // can be a movement heading or absolute attack-facing value; do not substitute it.
                int direction = nativeIndex & 7;
                index = (alternateAttack ? 3200 : 3000) + sample * 8 + direction;
                return true;
            }
            if (smoothWalk && nativeIndex >= 0 && nativeIndex < 256 &&
                (*(uint*)((byte*)unit + 0x04) == 1 || *(uint*)((byte*)unit + 0x04) == 129) &&
                *(uint*)((byte*)unit + 0x2C) == 16 &&
                (unit->r_PathPlanStateBitFlags == 2 || unit->r_PathPlanStateBitFlags == 4) &&
                (state == 2 || state == 101 || state == 105 || state == 123 || state == 124 || state == 125))
            {
                // Native182B00 increments manager+9D6 once per successful movement step
                // and case16 composes image=base+direction+phase*8. Archer13F540
                // selects base1 OR129 in actual movement states2/101/123; both share
                // this exact16-phase clock. The original0..127 check missed the latter.
                // Movement remainder
                // uses manager+9AC-current/+9A8-last with activeSpeed+bonus+pathDelay+1.
                // Two visual subdivisions keep the requested2x gait cadence but supply
                // all16 distinct donor samples instead of repeating8 coarse poses.
                int phase = *(short*)((byte*)unit + 0x37A);
                int interval = unit->r_CurrentSpeed2 + unchecked((short)unit->r_SpeedBonus) +
                    unchecked((short)unit->r_PathPlanRelated1) + 1;
                uint elapsed = unchecked(unit->r_AliveTicks2 - unit->r_AliveTicks1);
                if (phase < 0 || phase > 15 || interval < 1 || interval > 100 || elapsed >= interval) return false;
                // ART-11. The old mapping was `(phase * 2 + half) % 16`: two passes through our
                // 16-pose stride per native 16-step gait cycle, i.e. two strides per cycle. The donor
                // walk measures exactly 1.0 stride per clip, and the author reports the feet moving
                // too fast. An integer multiplier is the only thing that loops cleanly with that
                // formula - 1.5 would jump at every native wrap - so it was stuck at 2x or 1x.
                // A continuous per-unit accumulator removes the limit: advance by the native steps
                // actually taken, times poses-per-step, and wrap on OUR stride rather than the
                // native counter. At 2.0 this reproduces the old frames exactly.
                double posesPerStep = Math.Max(.25, Math.Min(4, GaitStridesPerNativeCycle));
                if (!gait.TryGetValue(unitId, out GaitState g) || g.GlobalId != unit->r_GlobalId)
                    gait[unitId] = g = new GaitState { GlobalId = unit->r_GlobalId, LastPhase = phase,
                                                      Accumulator = phase * posesPerStep % 16 };
                int stepped = (phase - g.LastPhase + 16) % 16;
                g.Accumulator = (g.Accumulator + stepped * posesPerStep) % 16;
                g.LastPhase = phase;
                double within = (double)elapsed / interval * posesPerStep;
                int pose = ((int)Math.Floor(g.Accumulator + within)) % 16;
                index = 3400 + pose * 8 + (nativeIndex & 7);
                return true;
            }
            return false;
        }

        private void LogFailure(Exception ex)
        {
            if (loggedFailure) return;
            loggedFailure = true;
            log.LogError("Ranger private sprite operation failed: " + ex);
        }

        /// <summary>Read-only render diagnostics for isolated tests; does not create a visual or force a frame.</summary>
        public bool HasVisualBinding(int unitId)
        {
            foreach (var pair in bindings)
                if (pair.Value.UnitId == unitId && pair.Key != null && pair.Value.HasFrame) return true;
            return false;
        }

        public string DescribeVisualBinding(int unitId)
        {
            foreach (var pair in bindings)
                if (pair.Value.UnitId == unitId && pair.Key != null)
                    return "bound=True, enabled=" + pair.Key.enabled + ", visible=" + pair.Key.isVisible +
                        ", file=" + pair.Value.Frame.File + ", image=" + pair.Value.Frame.Image + ", selected=" + pair.Value.LastAppliedIndex;
            return "bound=False";
        }

        private unsafe void TraceFrame(int unitId, bool ranger, int file, int image, bool alt)
        {
            if (frameTrace == null || (!ranger && !traceVanillaArchers)) return;
            if (!GameUnitManagerAPI.Instance.TryGetUnitById(unitId, out GameUnit* unit) || unit == null) return;
            string key = $"{unitId}:{unit->r_GlobalId}:{file}:{image}:{alt}:{(int)unit->r_Direction}:{unit->r_AIState}";
            if (!tracedFrames.Add(key)) return;
            frameTrace.WriteLine(string.Join(",", new object[] {
                unitId, unit->r_GlobalId, ranger ? 1 : 0, file, image, image - 1, alt ? 1 : 0,
                // SE 2.8.0 dropped r_AttackTargetFacing from GameUnit; the column now carries
                // r_MovementDirection and is renamed to say so. Diagnostic only.
                (int)unit->r_Direction, (int)unit->r_MovementDirection, unit->r_AIState,
                unit->r_AnimationFrame, unit->r_CurrentSpriteAnimationFrame, unit->r_AnimationTimer,
                (int)unit->r_AliveState, unit->r_LinkedProductionBuildingId, unit->r_WorkerTargetContextEntityGlobalId
            }));
        }

        /// <summary>Exercise real frame selection in an owned headless fixture and restore its requests.</summary>
        public string AuditSpriteCoverage()
        {
            if (!Application.isBatchMode) throw new InvalidOperationException("Sprite audit is batch-only.");
            if (spriteLoader.instance == null || !spriteLoader.instance.spritesLoaded)
                throw new InvalidOperationException("Stock sprite loading is incomplete; a private atlas cannot substitute for the native control assets.");
            int rangerChecks = 0, ordinaryChecks = 0, paletteChecks = 0;
            var nativePalette = new HashSet<Color>();
            var indices = new[] { 0, 128, 256, 320, 328, 384, 448, 544, 640, 688, 704, 719, 792, 864, 1176, 1360 };
            GameObject auditObject = null;
            try
            {
                auditObject = new GameObject("RangerPrototype.NativePaletteAudit");
                auditObject.hideFlags = HideFlags.HideAndDontSave;
                SpriteRenderer reference = auditObject.AddComponent<SpriteRenderer>();
                reference.enabled = false;
                foreach (var pair in new List<KeyValuePair<SpriteRenderer, Binding>>(bindings))
                {
                    if (pair.Key == null || !pair.Value.HasFrame) continue;
                    bool ranger = isRanger(pair.Value.UnitId);
                    if (ranger ? rangerChecks > 0 : ordinaryChecks > 0) continue;
                    FrameRequest saved = pair.Value.Frame;
                    try
                    {
                        foreach (int index in indices)
                        foreach (bool alt in new[] { false, true })
                        foreach (int chop in new[] { 0, 12, 24 })
                        {
                            SpriteMapping.SetBodySprite(pair.Key, (int)SHCDESE.Interop.GM.GM_BODY_ARCHER,
                                index + 1, saved.Colour, alt, chop, saved.Transparency);
                            Sprite sprite = pair.Key.sprite;
                            if (sprite == null || sprite.texture == null)
                                throw new InvalidDataException($"Missing actual sprite/texture for unit={pair.Value.UnitId}, frame={index}, alternate={alt}, ranger={ranger}.");
                            bool privateSprite = sprite != null && sprite.name.StartsWith("RangerPrototype_", StringComparison.Ordinal);
                            if (privateSprite != ranger)
                                throw new InvalidDataException($"Sprite isolation failed unit={pair.Value.UnitId} frame={index} alternate={alt} ranger={ranger}.");
                            if (ranger)
                            {
                                if (pair.Key.sharedMaterial != materials[Math.Min(6, chop / 4)])
                                    throw new InvalidDataException("Ranger chop-feet material was not preserved.");
                                rangerChecks++;
                            }
                            else ordinaryChecks++;
                        }
                        if (ranger)
                        {
                            // Use the installed game's live remapping/material palette and a
                            // genuinely unbound renderer. No palette constants or renderer colors
                            // are injected, so the reference exercises the original mapping path.
                            for (int owner = 1; owner <= 8; owner++)
                            foreach (int transparency in new[] { 0, 16, 32 })
                            foreach (bool alt in new[] { false, true })
                            foreach (int chop in new[] { 0, 12, 24 })
                            {
                                int file = (int)SHCDESE.Interop.GM.GM_BODY_ARCHER;
                                SpriteMapping.SetBodySprite(reference, file, 1, owner, alt, chop, transparency);
                                SpriteMapping.SetBodySprite(pair.Key, file, 1, owner, alt, chop, transparency);
                                Color expected = reference.color;
                                if (reference.sprite == null || reference.sprite.texture == null || reference.sharedMaterial == null ||
                                    reference.sharedMaterial.shader == null || reference.sharedMaterial.shader.name != "Unlit/TeamColour")
                                    throw new InvalidDataException("Native Archer palette reference lacks its actual stock sprite, texture or TeamColour material.");
                                if (!pair.Key.color.Equals(expected) ||
                                    !Mathf.Approximately(expected.a, (32f - transparency) / 32f))
                                    throw new InvalidDataException($"Ranger native palette/transparency mismatch: owner={owner}, transparency={transparency}, alternate={alt}, chop={chop}, native={expected}, Ranger={pair.Key.color}.");
                                if (pair.Key.sprite == null || !pair.Key.sprite.name.StartsWith("RangerPrototype_", StringComparison.Ordinal) ||
                                    pair.Key.sharedMaterial != materials[Math.Min(6, chop / 4)])
                                    throw new InvalidDataException($"Ranger private sprite/material lost in native palette case owner={owner}.");
                                if (reference.sprite != null && reference.sprite.name.StartsWith("RangerPrototype_", StringComparison.Ordinal))
                                    throw new InvalidDataException("Unbound native palette reference acquired a Ranger sprite.");
                                if (transparency == 0) nativePalette.Add(expected);
                                paletteChecks++;
                            }
                        }
                    }
                    finally
                    {
                        SpriteMapping.SetBodySprite(pair.Key, saved.File, saved.Image, saved.Colour,
                            saved.Alternate, saved.ChopFeet, saved.Transparency);
                    }
                }
                if (rangerChecks == 0 || ordinaryChecks == 0)
                    throw new InvalidOperationException("Sprite audit needs bound Ranger and ordinary Archer renderers.");
                if (nativePalette.Count <= 1)
                {
                    var palette = new List<string>();
                    for (int offset = 0; offset <= 8; offset++)
                    {
                        var material = spriteLoader.instance.GetGMMaterial(global::Enums.GM.GM_BODY_ARCHER, offset, 0, out Color colour, 0);
                        palette.Add(offset + "=" + colour + "/" + (material != null ? material.name : "null"));
                    }
                    throw new InvalidOperationException("Native team palette has no distinct live owner colors; refusing an all-white reference pass. remap=[" +
                        string.Join(",", SpriteMapping.remapColours) + "], installed native offsets=[" + string.Join(";", palette) + "].");
                }
                return $"spriteIsolation={rangerChecks} Ranger/{ordinaryChecks} ordinary frame-alternate-cutaway cases; nativeTeamPalette={paletteChecks} owner-transparency-alternate-cutaway cases, owners=1..8, distinctNativeRGB={nativePalette.Count}";
            }
            finally
            {
                if (auditObject != null) UnityEngine.Object.Destroy(auditObject);
            }
        }

        /// <summary>Read-only verification of the actual bound private sprite, including unchanged held poses.</summary>
        public unsafe bool TryGetAppliedVisualFrame(int unitId, uint globalId, out int selectedIndex)
        {
            selectedIndex = -1;
            if (disposed || unitId <= 0 || globalId == 0) return false;
            lock (engineLock)
            {
                if (!GameUnitManagerAPI.Instance.TryGetUnitById(unitId, out GameUnit* unit) || unit == null || unit->r_GlobalId != globalId)
                    return false;
                foreach (KeyValuePair<SpriteRenderer, Binding> pair in bindings)
                {
                    Binding binding = pair.Value;
                    if (pair.Key == null || !pair.Key.enabled || binding.UnitId != unitId || !binding.Replaced || !binding.HasFrame) continue;
                    if (normal.TryGetValue(binding.LastAppliedIndex, out Sprite applied) && pair.Key.sprite == applied)
                    { selectedIndex = binding.LastAppliedIndex; return true; }
                }
            }
            return false;
        }

        /// <summary>Forces bound renderers to reevaluate variant identity without waiting for an animation change.</summary>
        public void Refresh()
        {
            foreach (KeyValuePair<SpriteRenderer, Binding> pair in new List<KeyValuePair<SpriteRenderer, Binding>>(bindings))
            {
                if (pair.Key == null || !pair.Value.HasFrame) continue;
                bool ranger = isRanger(pair.Value.UnitId);
                bool changed = ranger != pair.Value.WasRanger;
                int hobilarState = -1;
                uint hobilarGlobalId = 0;
                bool hobilarUnit = pair.Value.Frame.File == (int)SHCDESE.Interop.GM.GM_BODY_KNIGHT &&
                    TryReadHobilarContext(pair.Value.UnitId, out hobilarGlobalId, out hobilarState);
                changed |= HobilarSpriteSelection.NeedsRepaint(pair.Value.WasHobilar, hobilarUnit,
                    pair.Value.GlobalId, hobilarGlobalId, pair.Value.LastAppliedState, hobilarState, pair.Value.LastAppliedIndex,
                    pair.Value.Frame.Image - 1);
                if (ranger && TryVisualIndex(pair.Value.UnitId, pair.Value.Frame.Image - 1, out int visual))
                    changed |= visual != pair.Value.LastAppliedIndex;
                if (!changed) continue;
                FrameRequest f = pair.Value.Frame;
                SpriteMapping.SetBodySprite(pair.Key, f.File, f.Image, f.Colour, f.Alternate, f.ChopFeet, f.Transparency);
            }
        }

        /// <summary>Call when the map unloads. Loaded textures and hooks remain available for the next map.</summary>
        public void ClearBindings()
        {
            ReleaseEditorGhost();
            bindings.Clear();
            tracedFrames.Clear();
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            ReleaseEditorGhost();
            frameTrace?.Dispose();
            frameTrace = null;
            foreach (IDisposable subscription in subscriptions) subscription.Dispose();
            subscriptions.Clear();
            foreach (KeyValuePair<SpriteRenderer, Binding> pair in bindings)
            {
                if (pair.Key == null || !pair.Value.HasFrame || !pair.Value.Replaced || original == null) continue;
                FrameRequest f = pair.Value.Frame;
                original(pair.Key, f.File, f.Image, f.Colour, f.Alternate, f.ChopFeet, f.Transparency);
            }
            bindings.Clear();
            hook?.Dispose();
            hook = null;
            original = null;
            for (int i = ownedAssets.Count - 1; i >= 0; i--)
                if (ownedAssets[i] != null) UnityEngine.Object.Destroy(ownedAssets[i]);
            ownedAssets.Clear();
            normal.Clear();
            alternate.Clear();
            hobilar?.Normal.Clear();
            hobilar?.Alternate.Clear();
            hobilar = null;
        }

        private sealed class Binding
        {
            internal int UnitId;
            internal int LastAppliedIndex = -1;
            internal uint GlobalId;
            internal Sprite LastDeathSprite;
            internal int LastDeathIndex = -1;
            internal int LastDeathDirection;
            internal int LastAppliedState = -1;
            internal bool WasRanger, WasHobilar, HasFrame, Replaced;
            internal FrameRequest Frame;
        }

        private struct FrameRequest
        {
            internal int File, Image, Colour, ChopFeet, Transparency;
            internal bool Alternate;
            internal FrameRequest(int file, int image, int colour, bool alternate, int chopFeet, int transparency)
            { File = file; Image = image; Colour = colour; Alternate = alternate; ChopFeet = chopFeet; Transparency = transparency; }
        }

        private sealed class RendererReferenceComparer : IEqualityComparer<SpriteRenderer>
        {
            internal static readonly RendererReferenceComparer Instance = new RendererReferenceComparer();
            public bool Equals(SpriteRenderer x, SpriteRenderer y) => ReferenceEquals(x, y);
            public int GetHashCode(SpriteRenderer obj) => RuntimeHelpers.GetHashCode(obj);
        }
    }
}
