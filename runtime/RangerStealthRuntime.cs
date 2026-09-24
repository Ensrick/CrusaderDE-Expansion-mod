using BepInEx.Configuration;
using BepInEx.Logging;
using PolyHook2.Managed;
using R3;
using SHCDESE.API;
using SHCDESE.EventAPI;
using SHCDESE.EventAPI.Projectiles;
using SHCDESE.Interop;
using SHCDESE.Interop.Enums;
using System;
using System.Collections.Generic;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.Cryptography;

namespace RangerPrototype
{
    /// <summary>
    /// STEALTH-01. Gives exact-ID Rangers the native Assassin concealment, weakened: enemies reveal
    /// them at a configurable multiple (default 2x) of the Assassin distance, and any attack reveals
    /// them for a grace period. Ordinary Archers are untouched. Singleplayer only.
    ///
    /// Native mechanism (audited CrusaderDE.dll FBCB9319..., Ghidra 12.1.3 headless, 2026-09-23;
    /// full audit in runtime-research/STEALTH_NATIVE_AUDIT.md). Per unit record (stride 0x490):
    ///  - +0x434 <c>r_NearestEnemyWorldTiles</c>: distance to the nearest enemy, written by the unit
    ///    loop 0x182B00 from the target scorer 0x18C160's output (manager+0x1C). The scorer starts at
    ///    100000 and lowers it only when the scanning unit is itself an Assassin/Ambusher, so a Ranger
    ///    always reads 100000 there (0.8.45 defect); the mod computes the scorer's own metric instead
    ///    (see <see cref="NativeDistance"/>). Initialised to 32000 by the type initialiser 0x19A240; set
    ///    to 0 ("spotted") by the AI-lord detector 0x7B060.
    ///  - +0x440 <c>r_StealthTimer</c>: passive-tick counter of the Assassin FSM 0x16CD70 (reset to 0 by
    ///    its action states and by melee/projectile damage 0x199110/0x192750).
    ///  - +0x2BC <c>r_AIState</c> 106/107 = melee attack (state - 0x6A &lt; 2 in every check).
    ///  - +0x64 <c>r_IsInvisible</c>: 1 = the draw pass appends no body entry (also SE SetIsInvisible).
    ///  - +0x32A: unit transparency 0..32 (32 = fully transparent), copied into the draw entry.
    /// The visibility rule for chimp type 0x49 (CHIMP_TYPE_ARAB_ASSASIN) is inlined identically at:
    ///    draw pass 0x41D60 (immediates 160 @0x43C7B and 120 @0x43CB9, SE's gAssassinDetectionRange /
    ///    gAssassinTransparencyThreshold): same team as the local player (0x37EDF3C[0x88E3D70]) or
    ///    reveal-all 0x3666080 != 0 -> drawn; nearest &lt;= 120 -> drawn; 120 &lt; nearest &lt;= 160 ->
    ///    drawn ghostly (transparency t -> 32 - (32 - t) / 2); farther -> attacking (106/107) ->
    ///    ghostly, else no draw entry at all (unless mode 0x8574B90 == 0 and +0x440 &gt; 2400).
    ///    unit target search 0x18E9A0 (called by every FSM incl. the Archer's 0x13F540), AI-lord
    ///    predicate 0xEE640 and detector 0x7B060, minimap 0xF4DF0, hover 0xF5A40: candidate of
    ///    type 0x49 is skipped unless nearest &lt;= 160, attacking, or the timer rule.
    /// No unit-level "hidden" flag exists: every site keys on the chimp type, so the lever is a
    /// swap around each detoured native call, restored before returning:
    ///  - draw pass: a hidden Ranger gets +0x64 = 1 (the native no-entry path, like a far Assassin);
    ///    a ghost-band Ranger gets the native halved transparency in +0x32A;
    ///  - target search / AI predicate / AI detector: a hidden Ranger is shaped as an Assassin the
    ///    native check hides (type 0x49, nearest 32000, timer 0), so the site skips it exactly as
    ///    it skips a far Assassin; the searching unit itself is never shaped.
    /// Visible and revealed Rangers are never touched, so they keep Archer targeting priority.
    ///  - minimap (STEALTH-02): the whole-map radar 0xF4DF0 (DLL_GetSaveRadar, save writer 0x52B0) and the
    ///    live radar 0xF5A40 (DLL_RunTick; also fills the radar's per-pixel tile grid) get the same
    ///    far-Assassin shaping, so a hidden Ranger has no enemy dot; native has no ghost band there, so a
    ///    ghost-band Ranger keeps its dot, as a 121-160 Assassin does. The owner check is native.
    /// Not mirrored: the +0x440 "2400 passive ticks -> visible" rule.
    /// </summary>
    public sealed unsafe class RangerStealthRuntime : IDisposable
    {
        public sealed class Settings
        {
            public bool Enabled = true;
            public double RevealRadiusMultiplier = DefaultRevealRadiusMultiplier;
            public int RevealGraceTicks = DefaultRevealGraceTicks;

            /// <summary>[Stealth] keys, read once at startup.</summary>
            public static Settings Bind(ConfigFile config, ManualLogSource log)
            {
                var s = new Settings();
                s.Enabled = config.Bind("Stealth", "Enabled", true,
                    "STEALTH-01: exact Rangers are concealed from enemies like native Assassins (rendering, unit targeting and " +
                    "AI-lord awareness), but easier to spot. Ordinary Archers are never affected. Singleplayer only.").Value;
                double multiplier = config.Bind("Stealth", "RevealRadiusMultiplier", DefaultRevealRadiusMultiplier,
                    "Enemies reveal a Ranger at this multiple of the native Assassin distances (game constants 160 hidden / 120 " +
                    "ghostly, read live from CrusaderDE.dll). 2.0 = Rangers are spotted at twice the Assassin range and fade to " +
                    "half transparency between 240 and 320. Range 0.25-10.").Value;
                int grace = config.Bind("Stealth", "RevealGraceTicks", DefaultRevealGraceTicks,
                    "Game updates a Ranger stays revealed after its last arrow or melee hit (attacks always reveal, as native " +
                    "Assassins are while in a melee state). Native has no post-attack grace, so this is the mod's own knob. " +
                    "Range 0-2000.").Value;
                s.RevealRadiusMultiplier = Math.Max(MinimumMultiplier, Math.Min(MaximumMultiplier, multiplier));
                if (s.RevealRadiusMultiplier != multiplier)
                    log.LogWarning($"[Stealth] RevealRadiusMultiplier={multiplier} is outside {MinimumMultiplier}-{MaximumMultiplier}; using {s.RevealRadiusMultiplier}.");
                s.RevealGraceTicks = Math.Max(0, Math.Min(MaximumGraceTicks, grace));
                if (s.RevealGraceTicks != grace)
                    log.LogWarning($"[Stealth] RevealGraceTicks={grace} is outside 0-{MaximumGraceTicks}; using {s.RevealGraceTicks}.");
                return s;
            }
        }

        public const double DefaultRevealRadiusMultiplier = 2.0;
        public const int DefaultRevealGraceTicks = 60;
        public const double MinimumMultiplier = 0.25, MaximumMultiplier = 10.0;
        public const int MaximumGraceTicks = 2000;

        // Native facts (RVAs into CrusaderDE.dll, see the class summary).
        private const int DrawRva = 0x41D60, DrawLength = 0x39EA;
        private const string DrawSha256 = "117ea99c4b545f5414c7a57d12334ce7b2d3ac3d2aa2231e12bc5916717e7266";
        private const int SearchRva = 0x18E9A0, SearchLength = 0xFEE;
        private const string SearchSha256 = "033ea2a7ff9139180fb1bda66bee2ef78420fc53985bb5fa0f223ff1b3f89e66";
        private const int AiPredicateRva = 0xEE640, AiPredicateLength = 0x1F6;
        private const string AiPredicateSha256 = "1d2ddb19c37b3ec505d426272421e57fe4336caa2bf9fa80be6f1143282c565d";
        private const int AiDetectorRva = 0x7B060, AiDetectorLength = 0x4B6;
        private const string AiDetectorSha256 = "3e9479b11e94f87c74d37b29dd924fe6976d3459592945f20f7d418c5d3eafce";
        private const int SaveRadarRva = 0xF4DF0, SaveRadarLength = 0xC06;
        private const string SaveRadarSha256 = "6093d4338237f918f9efaa000c9d82e2f481ad8cacc438d1a66d6cf5cb32b853";
        private const int LiveRadarRva = 0xF5A40, LiveRadarLength = 0x139E;
        private const string LiveRadarSha256 = "f994daacc858fe6793d348dac5072a5b0630ef0b8a44d006fa71dcccd71c4dd2";
        private const int DetectionRangeImmediateRva = 0x43C7B;       // 3D A0 00 00 00  cmp eax, 160
        private const int TransparencyThresholdImmediateRva = 0x43CB9; // 83 F8 78        cmp eax, 120
        private const int NativeDetectionRange = 160, NativeTransparencyThreshold = 120;
        private const int TeamTableRva = 0x37EDF3C, LocalPlayerRva = 0x88E3D70, RevealAllRva = 0x3666080;
        private const int UnitTransparencyOffset = 0x32A, UnitOwnerOffset = 0x92;
        private const ushort MeleeStateFirst = 106, MeleeStateLast = 107;
        private const uint FarDistance = 32000; // 0x7D00, the type initialiser's "no enemy" value
        private const uint NoEnemy = 100000;    // the scorer's own "no candidate" value (0x18C160 entry)
        private const int MaxPlayer = 8;
        // Scorer 0x18C160 candidate filters, mirrored: a candidate counts only while its +0x2A0 is nonzero,
        // and these non-combat types (healer/engineer-style, 0x27-0x29, 0x3A-0x3D, 0x4D) only while their
        // +0x3B0 counter is >= 1.
        private const int UnitTargetableOffset = 0x2A0, UnitNonCombatCounterOffset = 0x3B0;
        private static readonly HashSet<ushort> NonCombatTypes = new HashSet<ushort> { 0x27, 0x28, 0x29, 0x3A, 0x3B, 0x3C, 0x3D, 0x4D };

        private struct Candidate { public int X, Y, Team; }

        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate void DrawDelegate(IntPtr manager, int a, int b, int c, int d, int e);
        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate long SearchDelegate(IntPtr manager, int unitId);
        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate long AiPredicateDelegate(IntPtr context, int player, uint x, uint y, int radius, byte flag);
        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate long AiDetectorDelegate(IntPtr manager, int a, int player, int b, int mode);
        // 0xF4DF0(radar, flag): DLL_GetSaveRadar passes 0 in edx, the save writer a byte.
        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate long SaveRadarDelegate(IntPtr radar, long flag);
        // 0xF5A40: DLL_RunTick (call at 0x86B9B) passes 11 arguments (7 on the stack, rsp+0x20..0x50);
        // forwarded as 64-bit slots so every bit reaches the trampoline unchanged.
        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate void LiveRadarDelegate(IntPtr radar, long a2, long a3, long a4, long a5, long a6, long a7,
            long a8, long a9, long a10, long a11);

        public enum Concealment : byte { Visible, Ghost, Hidden, Revealed }

        private sealed class Track
        {
            public int UnitId;
            public uint GlobalId;
            public int LastAttackTick = int.MinValue / 2;
            public Concealment Mode;
            public uint Nearest = NoEnemy;
            public int LastLogTick = int.MinValue / 2;
            // Swap bookkeeping for the call in flight.
            public bool RenderSwapped, SimSwapped;
            public uint SavedInvisible, SavedNearest;
            public byte SavedTransparency, AppliedTransparency;
            public ushort SavedTimer;
        }

        private readonly ManualLogSource log;
        private readonly Func<int, bool> isRanger;
        private readonly Func<bool> canMutate;
        private readonly Settings settings;
        private readonly object engineLock;
        private readonly Dictionary<uint, Track> tracks = new Dictionary<uint, Track>();
        private readonly List<Track> hidden = new List<Track>();
        private readonly List<Track> ghost = new List<Track>();
        private readonly List<Track> swapped = new List<Track>();
        private readonly List<Track> rangersThisTick = new List<Track>();
        private readonly List<Candidate> candidates = new List<Candidate>();
        private readonly int[] teams = new int[MaxPlayer + 1];
        private readonly List<IDisposable> subscriptions = new List<IDisposable>();
        private bool immediatesTrusted;
        private int nextDistanceLogTick;
        private IntPtr module;
        private X64ManagedFunctionDetour<DrawDelegate> drawHook;
        private X64ManagedFunctionDetour<SearchDelegate> searchHook;
        private X64ManagedFunctionDetour<AiPredicateDelegate> aiPredicateHook;
        private X64ManagedFunctionDetour<AiDetectorDelegate> aiDetectorHook;
        private X64ManagedFunctionDetour<SaveRadarDelegate> saveRadarHook;
        private X64ManagedFunctionDetour<LiveRadarDelegate> liveRadarHook;
        private SaveRadarDelegate saveRadarCallback;
        private LiveRadarDelegate liveRadarCallback;
        private bool warnedMinimap;
        private long minimapSwapCalls;
        private DrawDelegate drawCallback;
        private SearchDelegate searchCallback;
        private AiPredicateDelegate aiPredicateCallback;
        private AiDetectorDelegate aiDetectorCallback;
        private bool disposed, enabledThisTick, warnedDraw, warnedSearch, warnedAi, warnedTick;
        private int lastTick, nextSummaryTick;
        private long hiddenTicks, ghostTicks, revealedTicks, searchSwaps, drawSwaps;

        public int RevealRadius { get; private set; }
        public int GhostRadius { get; private set; }
        public int NativeRevealRadius { get; private set; } = NativeDetectionRange;
        public int NativeGhostRadius { get; private set; } = NativeTransparencyThreshold;
        public bool RenderingActive { get; private set; }
        public bool TargetingActive { get; private set; }
        public bool AiAwarenessActive { get; private set; }
        public bool MinimapActive { get; private set; }
        public bool Active => RenderingActive || TargetingActive || AiAwarenessActive || MinimapActive;

        public RangerStealthRuntime(ManualLogSource log, Func<int, bool> isRanger, Func<bool> canMutate, Settings settings)
        {
            this.log = log ?? throw new ArgumentNullException(nameof(log));
            this.isRanger = isRanger ?? throw new ArgumentNullException(nameof(isRanger));
            this.canMutate = canMutate ?? throw new ArgumentNullException(nameof(canMutate));
            this.settings = settings ?? throw new ArgumentNullException(nameof(settings));
            engineLock = typeof(global::EngineInterface).GetField("threadLock", BindingFlags.Static | BindingFlags.NonPublic)?.GetValue(null)
                ?? throw new MissingFieldException("EngineInterface.threadLock");
            ApplyRadii(NativeDetectionRange, NativeTransparencyThreshold);
        }

        /// <summary>Call with the handle and load-time image supplied by SHCDE-SE LibraryLoaded.</summary>
        public void Initialize(IntPtr libraryHandle, ReadOnlySpan<byte> originalMappedImage)
        {
            if (disposed) throw new ObjectDisposedException(nameof(RangerStealthRuntime));
            if (libraryHandle == IntPtr.Zero) throw new InvalidOperationException("Ranger stealth: invalid module handle.");
            module = libraryHandle;
            if (!settings.Enabled)
            {
                log.LogInfo("Ranger stealth disabled by [Stealth] Enabled=false; Rangers stay visible like Archers.");
                return;
            }
            ReadNativeRadii(originalMappedImage);
            try
            {
                Audit(originalMappedImage, DrawRva, DrawLength, DrawSha256, "draw pass");
                drawCallback = Draw;
                drawHook = InstallDetour(DrawRva, drawCallback, "draw pass");
                RenderingActive = true;
            }
            catch (Exception error)
            {
                RenderingActive = false;
                try { drawHook?.Dispose(); } catch { }
                drawHook = null; drawCallback = null;
                log.LogWarning("RANGER_STEALTH rendering unavailable (enemy Rangers are drawn like Archers): " + error.Message);
            }
            try
            {
                Audit(originalMappedImage, SearchRva, SearchLength, SearchSha256, "unit target search");
                searchCallback = Search;
                searchHook = InstallDetour(SearchRva, searchCallback, "unit target search");
                TargetingActive = true;
            }
            catch (Exception error)
            {
                TargetingActive = false;
                try { searchHook?.Dispose(); } catch { }
                searchHook = null; searchCallback = null;
                log.LogWarning("RANGER_STEALTH unit targeting unavailable (enemy units target hidden Rangers): " + error.Message);
            }
            try
            {
                Audit(originalMappedImage, AiPredicateRva, AiPredicateLength, AiPredicateSha256, "AI-lord visibility predicate");
                Audit(originalMappedImage, AiDetectorRva, AiDetectorLength, AiDetectorSha256, "AI-lord detector");
                aiPredicateCallback = AiPredicate;
                aiPredicateHook = InstallDetour(AiPredicateRva, aiPredicateCallback, "AI-lord visibility predicate");
                aiDetectorCallback = AiDetector;
                aiDetectorHook = InstallDetour(AiDetectorRva, aiDetectorCallback, "AI-lord detector");
                AiAwarenessActive = true;
            }
            catch (Exception error)
            {
                AiAwarenessActive = false;
                try { aiDetectorHook?.Dispose(); } catch { }
                try { aiPredicateHook?.Dispose(); } catch { }
                aiDetectorHook = null; aiDetectorCallback = null; aiPredicateHook = null; aiPredicateCallback = null;
                log.LogWarning("RANGER_STEALTH AI-lord awareness unavailable (AI lords notice hidden Rangers): " + error.Message);
            }
            try
            {
                Audit(originalMappedImage, SaveRadarRva, SaveRadarLength, SaveRadarSha256, "whole-map radar");
                Audit(originalMappedImage, LiveRadarRva, LiveRadarLength, LiveRadarSha256, "live minimap");
                saveRadarCallback = SaveRadar;
                saveRadarHook = InstallDetour(SaveRadarRva, saveRadarCallback, "whole-map radar");
                liveRadarCallback = LiveRadar;
                liveRadarHook = InstallDetour(LiveRadarRva, liveRadarCallback, "live minimap");
                MinimapActive = true;
            }
            catch (Exception error)
            {
                MinimapActive = false;
                try { liveRadarHook?.Dispose(); } catch { }
                try { saveRadarHook?.Dispose(); } catch { }
                liveRadarHook = null; liveRadarCallback = null; saveRadarHook = null; saveRadarCallback = null;
                log.LogWarning("RANGER_STEALTH minimap unavailable (hidden enemy Rangers show on the minimap): " + error.Message);
            }
            log.LogInfo(RangerStealthRules.SelfTest());
            if (!Active)
            {
                log.LogWarning("RANGER_STEALTH inactive: no native hook installed; Rangers stay visible like Archers.");
                return;
            }
            try
            {
                subscriptions.Add(ProjectileR3EventHooks.OnProjectileSpawn.Observable
                    .Where(args => args.Phase == EventHookPhase.Post).Subscribe(OnProjectileSpawned));
            }
            catch (Exception error) { log.LogWarning("RANGER_STEALTH arrow reveal unavailable (melee still reveals): " + error.Message); }
            GameTimeManagerAPI.Instance.OnTick += OnTick;
            log.LogInfo($"RANGER_STEALTH active: draw {(RenderingActive ? "0x" + DrawRva.ToString("X") : "off")}, " +
                $"search {(TargetingActive ? "0x" + SearchRva.ToString("X") : "off")}, " +
                $"AI {(AiAwarenessActive ? "0x" + AiPredicateRva.ToString("X") + "/0x" + AiDetectorRva.ToString("X") : "off")}, " +
                $"minimap {(MinimapActive ? "0x" + SaveRadarRva.ToString("X") + "/0x" + LiveRadarRva.ToString("X") : "off")}; " +
                $"reveal radius {RevealRadius} (native Assassin {NativeRevealRadius} x {settings.RevealRadiusMultiplier}), " +
                $"ghost band above {GhostRadius} (native {NativeGhostRadius}), attack grace {settings.RevealGraceTicks} ticks; " +
                "exact Ranger IDs only, Archers untouched.");
        }

        private void ApplyRadii(int nativeReveal, int nativeGhost)
        {
            NativeRevealRadius = nativeReveal;
            NativeGhostRadius = nativeGhost;
            RevealRadius = Math.Max(1, (int)Math.Round(nativeReveal * settings.RevealRadiusMultiplier));
            GhostRadius = Math.Max(0, Math.Min(RevealRadius, (int)Math.Round(nativeGhost * settings.RevealRadiusMultiplier)));
        }

        /// <summary>
        /// The two Assassin constants are compare immediates in the draw pass. SE's gAssassinDetectionRange /
        /// gAssassinTransparencyThreshold (and CrusaderDETweaker's [Stealth] StealthDetectionRange /
        /// StealthTransparencyThreshold through them) patch those bytes, so they are read from the live module
        /// every tick after the opcodes were checked once against the load-time image; the audited 160 / 120
        /// are the fallback when the code differs.
        /// </summary>
        private void ReadNativeRadii(ReadOnlySpan<byte> image)
        {
            immediatesTrusted = image.Length > TransparencyThresholdImmediateRva + 3 && image[DetectionRangeImmediateRva] == 0x3D &&
                image[TransparencyThresholdImmediateRva] == 0x83 && image[TransparencyThresholdImmediateRva + 1] == 0xF8;
            if (!immediatesTrusted)
                log.LogWarning("RANGER_STEALTH draw-pass immediates differ from the audited build; using Assassin constants 160/120.");
            ReadLiveRadii(true);
        }

        private void ReadLiveRadii(bool announce)
        {
            if (!immediatesTrusted) { ApplyRadii(NativeDetectionRange, NativeTransparencyThreshold); return; }
            try
            {
                int liveReveal = Marshal.ReadInt32(IntPtr.Add(module, DetectionRangeImmediateRva + 1));
                int liveGhost = (sbyte)Marshal.ReadByte(IntPtr.Add(module, TransparencyThresholdImmediateRva + 2));
                if (liveReveal <= 0 || liveReveal >= (int)NoEnemy || liveGhost < 0 || liveGhost > liveReveal)
                {
                    if (announce) log.LogWarning($"RANGER_STEALTH native Assassin constants look wrong ({liveReveal}/{liveGhost}); using 160/120.");
                    ApplyRadii(NativeDetectionRange, NativeTransparencyThreshold);
                    return;
                }
                bool changed = liveReveal != NativeRevealRadius || liveGhost != NativeGhostRadius;
                ApplyRadii(liveReveal, liveGhost);
                if (changed && !announce)
                    log.LogInfo($"RANGER_STEALTH native Assassin constants now {liveReveal}/{liveGhost}: Ranger reveal {RevealRadius}, ghost above {GhostRadius}.");
            }
            catch (Exception error)
            {
                if (announce) log.LogWarning("RANGER_STEALTH could not read the native Assassin constants; using 160/120: " + error.Message);
                ApplyRadii(NativeDetectionRange, NativeTransparencyThreshold);
            }
        }

        /// <summary>
        /// The target scorer 0x18C160's distance (its candidate loop, 0x18C4C0..0x18C5A8): for dx, dy on the
        /// world positions +0x70E/+0x710, max + ((2 * min / 5) * min) / max in integer arithmetic. The scorer
        /// only stores it into +0x434 when the scanning unit is itself an Assassin or Ambusher
        /// ((type - 0x49) &amp; 0xFFF7 == 0), so every other type, the Ranger included, keeps its 100000
        /// "no candidate" value; the mod therefore computes the same distance for exact Rangers itself.
        /// </summary>
        internal static uint NativeDistance(int dx, int dy) => RangerStealthRules.NativeDistance(dx, dy);

        private static void Audit(ReadOnlySpan<byte> image, int rva, int length, string expected, string what)
        {
            if (image.Length < rva + length) throw new InvalidOperationException($"Ranger stealth {what}: module image too small.");
            string hash;
            using (SHA256 sha = SHA256.Create())
                hash = BitConverter.ToString(sha.ComputeHash(image.Slice(rva, length).ToArray())).Replace("-", "").ToLowerInvariant();
            if (!string.Equals(hash, expected, StringComparison.Ordinal))
                throw new InvalidOperationException($"Ranger stealth {what} fingerprint differs: " + hash);
        }

        [DllImport("kernel32.dll", SetLastError = true)]
        private static extern bool VirtualProtect(IntPtr address, UIntPtr size, uint newProtect, out uint oldProtect);
        private const uint PageExecuteReadWrite = 0x40;

        // Same page re-protect as NativeVariantRally.InstallDetour (SE gotcha #8).
        private X64ManagedFunctionDetour<T> InstallDetour<T>(int rva, T callback, string what) where T : Delegate
        {
            IntPtr target = IntPtr.Add(module, rva);
            if (!VirtualProtect(target, (UIntPtr)32, PageExecuteReadWrite, out uint previous))
                log.LogWarning($"Ranger stealth {what} hook: could not raise page protection at 0x{target.ToInt64():X} " +
                    $"(win32 {Marshal.GetLastWin32Error()}); attempting the detour anyway.");
            var detour = new X64ManagedFunctionDetour<T>(unchecked((ulong)module.ToInt64()) + (ulong)rva, callback, true);
            if (!detour.IsHooked() || detour.Trampoline == null)
                throw new InvalidOperationException($"Ranger stealth {what} hook did not activate (rva 0x{rva:X}, offset-in-page 0x{rva & 0xFFF:X}).");
            return detour;
        }

        public void Reset()
        {
            lock (engineLock) { tracks.Clear(); hidden.Clear(); ghost.Clear(); swapped.Clear(); enabledThisTick = false; nextSummaryTick = 0; }
        }

        // ---- Per-tick classification (simulation thread) ----

        private static bool IsMeleeState(ushort state) => state >= MeleeStateFirst && state <= MeleeStateLast;

        private void OnTick(int tick)
        {
            if (disposed || !Active) return;
            try
            {
                bool enabled = canMutate() && !GameNetworkAPI.IsMultiplayerGame();
                lock (engineLock)
                {
                    enabledThisTick = enabled;
                    lastTick = tick;
                    hidden.Clear(); ghost.Clear();
                    if (!enabled) { tracks.Clear(); return; }
                    ReadLiveRadii(false);
                    IntPtr teamTable = IntPtr.Add(module, TeamTableRva);
                    for (int player = 0; player <= MaxPlayer; player++) teams[player] = Marshal.ReadInt32(IntPtr.Add(teamTable, player * 4));
                    Span<GameUnit> units = GameUnitManagerAPI.Instance.GetUnitsAsSpan();
                    HashSet<uint> seen = (tick & 255) == 0 ? new HashSet<uint>() : null;
                    candidates.Clear(); rangersThisTick.Clear();
                    fixed (GameUnit* first = units)
                    {
                        // Pass 1: every alive unit is a detection candidate (the scorer's filters), and
                        // exact Rangers are tracked.
                        for (int index = 0; index < units.Length; index++)
                        {
                            GameUnit* unit = first + index;
                            if (unit->r_AliveState == 0) continue;
                            byte* record = (byte*)unit;
                            int owner = *(ushort*)(record + UnitOwnerOffset);
                            if (owner < 1 || owner > MaxPlayer) continue;
                            if (*(short*)(record + UnitTargetableOffset) != 0 &&
                                (!NonCombatTypes.Contains((ushort)unit->r_UnitChimp) || *(short*)(record + UnitNonCombatCounterOffset) >= 1))
                                candidates.Add(new Candidate { X = unit->r_CurrentWorldPositionX, Y = unit->r_CurrentWorldPositionY, Team = teams[owner] });
                            if (unit->r_GlobalId == 0 || unit->r_UnitChimp != eChimps.CHIMP_TYPE_ARCHER) continue;
                            int id = index + 1; // Native IDs are one-based; GetUnitsAsSpan is zero-based.
                            if (!isRanger(id)) continue;
                            seen?.Add(unit->r_GlobalId);
                            if (!tracks.TryGetValue(unit->r_GlobalId, out Track track))
                            {
                                track = new Track { GlobalId = unit->r_GlobalId };
                                tracks.Add(unit->r_GlobalId, track);
                            }
                            track.UnitId = id;
                            if (IsMeleeState(unit->r_AIState)) track.LastAttackTick = tick;
                            rangersThisTick.Add(track);
                        }
                        // Pass 2: the scorer's distance to the nearest unit of another team, per Ranger.
                        foreach (Track track in rangersThisTick)
                        {
                            GameUnit* unit = first + (track.UnitId - 1);
                            int owner = *(ushort*)((byte*)unit + UnitOwnerOffset);
                            int team = teams[owner], x = unit->r_CurrentWorldPositionX, y = unit->r_CurrentWorldPositionY;
                            uint nearest = NoEnemy;
                            for (int i = 0; i < candidates.Count; i++)
                            {
                                Candidate candidate = candidates[i];
                                if (candidate.Team == team) continue;
                                uint distance = NativeDistance(candidate.X - x, candidate.Y - y);
                                if (distance < nearest) nearest = distance;
                            }
                            Classify(ref *unit, track, tick, nearest);
                        }
                    }
                    if (tick < nextDistanceLogTick - 8192) nextDistanceLogTick = 0;
                    if (tick >= nextDistanceLogTick && rangersThisTick.Count > 0)
                    {
                        nextDistanceLogTick = tick + 512;
                        var parts = new List<string>();
                        foreach (Track track in rangersThisTick)
                        {
                            if (parts.Count == 12) { parts.Add("..."); break; }
                            parts.Add($"{track.UnitId}:{(track.Nearest == NoEnemy ? "none" : track.Nearest.ToString())}:{track.Mode}");
                        }
                        log.LogInfo($"RANGER_STEALTH distance candidates={candidates.Count} reveal>{RevealRadius} ghost>{GhostRadius} unit:nearest:mode {string.Join(" ", parts)}");
                    }
                    if (seen != null)
                    {
                        var stale = new List<uint>();
                        foreach (var pair in tracks) if (!seen.Contains(pair.Key)) stale.Add(pair.Key);
                        foreach (uint global in stale) tracks.Remove(global);
                    }
                    if (tick < nextSummaryTick - 8192) nextSummaryTick = 0; // tick counter restarted (new map)
                    if (tick >= nextSummaryTick)
                    {
                        nextSummaryTick = tick + 2048;
                        if (tracks.Count > 0)
                            log.LogInfo($"RANGER_STEALTH summary rangers={tracks.Count} hidden={hidden.Count} ghost={ghost.Count} " +
                                $"ticks(hidden/ghost/revealed)={hiddenTicks}/{ghostTicks}/{revealedTicks} swaps(draw/sim)={drawSwaps}/{searchSwaps} minimapCalls={minimapSwapCalls} " +
                                $"radius={RevealRadius} ghostAbove={GhostRadius} grace={settings.RevealGraceTicks}.");
                    }
                }
            }
            catch (Exception error)
            {
                if (!warnedTick) { warnedTick = true; log.LogWarning("RANGER_STEALTH tick failed; Rangers stay visible this tick: " + error); }
                lock (engineLock) { hidden.Clear(); ghost.Clear(); }
            }
        }

        private void Classify(ref GameUnit unit, Track track, int tick, uint nearest)
        {
            track.Nearest = nearest;
            bool revealed = unchecked(tick - track.LastAttackTick) <= settings.RevealGraceTicks;
            Concealment mode;
            if (revealed)
            {
                mode = Concealment.Revealed;
                revealedTicks++;
                // Native: an attacking Assassin beyond the ghost band is drawn ghostly, never hidden.
                if (nearest > (uint)GhostRadius) ghost.Add(track);
            }
            else switch (RangerStealthRules.Classify(nearest, GhostRadius, RevealRadius))
            {
                case RangerStealthRules.Band.Visible: mode = Concealment.Visible; break;
                case RangerStealthRules.Band.Ghost: mode = Concealment.Ghost; ghost.Add(track); ghostTicks++; break;
                default: mode = Concealment.Hidden; hidden.Add(track); hiddenTicks++; break;
            }
            if (mode != track.Mode)
            {
                Concealment previous = track.Mode;
                track.Mode = mode;
                if (unchecked(tick - track.LastLogTick) >= 64 || mode == Concealment.Revealed)
                {
                    track.LastLogTick = tick;
                    log.LogInfo($"RANGER_STEALTH unit={track.UnitId} global={track.GlobalId} {previous}->{mode} " +
                        $"nearestEnemy={(nearest == NoEnemy ? "none" : nearest.ToString())} state={unit.r_AIState} owner={unit.r_ControllableForPlayerId} " +
                        $"(reveal>{RevealRadius}, ghost>{GhostRadius}, native {NativeRevealRadius}/{NativeGhostRadius}).");
                }
            }
        }

        private void OnProjectileSpawned(ProjectileSpawnEventArgs args)
        {
            if (disposed) return;
            try
            {
                if (args.ReturnValue <= 0 || args.SourceUnitId <= 0) return;
                lock (engineLock)
                {
                    if (!enabledThisTick) return;
                    if (!GameUnitManagerAPI.Instance.TryGetUnitById(args.SourceUnitId, out GameUnit* shooter) || shooter == null ||
                        shooter->r_GlobalId == 0 || !tracks.TryGetValue(shooter->r_GlobalId, out Track track)) return;
                    track.LastAttackTick = lastTick;
                    if (track.Mode != Concealment.Revealed)
                    {
                        // Reveal now rather than on the next tick: the shot is the give-away.
                        hidden.Remove(track);
                        if (track.Nearest > (uint)GhostRadius && !ghost.Contains(track)) ghost.Add(track);
                        track.Mode = Concealment.Revealed;
                        log.LogInfo($"RANGER_STEALTH unit={track.UnitId} global={track.GlobalId} revealed by shot for {settings.RevealGraceTicks} ticks.");
                    }
                }
            }
            catch (Exception error) { if (!warnedTick) { warnedTick = true; log.LogWarning("RANGER_STEALTH shot reveal failed: " + error); } }
        }

        // ---- Draw pass: the native no-entry / ghostly paths for the local viewer ----

        private bool TryUnit(Track track, out GameUnit* unit)
        {
            unit = null;
            return GameUnitManagerAPI.Instance.TryGetUnitById(track.UnitId, out unit) && unit != null &&
                unit->r_GlobalId == track.GlobalId && unit->r_AliveState != 0 && unit->r_UnitChimp == eChimps.CHIMP_TYPE_ARCHER;
        }

        private bool HiddenFromLocalViewer(GameUnit* unit)
        {
            if (Marshal.ReadInt32(IntPtr.Add(module, RevealAllRva)) != 0) return false;
            int local = Marshal.ReadInt32(IntPtr.Add(module, LocalPlayerRva));
            int owner = *(ushort*)((byte*)unit + UnitOwnerOffset);
            if (local < 0 || local > MaxPlayer || owner < 0 || owner > MaxPlayer) return false;
            IntPtr teams = IntPtr.Add(module, TeamTableRva);
            return Marshal.ReadInt32(IntPtr.Add(teams, owner * 4)) != Marshal.ReadInt32(IntPtr.Add(teams, local * 4));
        }

        private void ApplyRenderSwaps()
        {
            foreach (Track track in hidden)
            {
                if (!TryUnit(track, out GameUnit* unit) || !HiddenFromLocalViewer(unit) || unit->r_IsInvisible != 0) continue;
                track.SavedInvisible = unit->r_IsInvisible;
                unit->r_IsInvisible = 1;
                track.RenderSwapped = true;
                swapped.Add(track);
                drawSwaps++;
            }
            foreach (Track track in ghost)
            {
                if (!TryUnit(track, out GameUnit* unit) || !HiddenFromLocalViewer(unit)) continue;
                byte* transparency = (byte*)unit + UnitTransparencyOffset;
                int t = (sbyte)*transparency;
                int halved = 0x20 - (0x20 - t) / 2; // the draw pass's own ghost formula
                if (halved == t) continue;
                track.SavedTransparency = *transparency;
                track.AppliedTransparency = unchecked((byte)halved);
                *transparency = track.AppliedTransparency;
                track.RenderSwapped = true;
                swapped.Add(track);
                drawSwaps++;
            }
        }

        private void RestoreSwaps()
        {
            foreach (Track track in swapped)
            {
                if (!GameUnitManagerAPI.Instance.TryGetUnitById(track.UnitId, out GameUnit* unit) || unit == null || unit->r_GlobalId != track.GlobalId)
                { track.RenderSwapped = track.SimSwapped = false; continue; }
                if (track.RenderSwapped)
                {
                    // Compare-and-restore: keep a value native rewrote during the call.
                    if (unit->r_IsInvisible == 1 && track.SavedInvisible != 1) unit->r_IsInvisible = track.SavedInvisible;
                    byte* transparency = (byte*)unit + UnitTransparencyOffset;
                    if (track.AppliedTransparency != track.SavedTransparency && *transparency == track.AppliedTransparency)
                        *transparency = track.SavedTransparency;
                    track.SavedInvisible = 0; track.AppliedTransparency = track.SavedTransparency = 0;
                    track.RenderSwapped = false;
                }
                if (track.SimSwapped)
                {
                    unit->r_UnitChimp = eChimps.CHIMP_TYPE_ARCHER; // always: the type must never stay shaped
                    if (unit->r_NearestEnemyWorldTiles == FarDistance) unit->r_NearestEnemyWorldTiles = track.SavedNearest;
                    // else native "spotted" the Ranger (0x7B060 writes 0): keep it, as for an Assassin.
                    if (unit->r_StealthTimer == 0) unit->r_StealthTimer = track.SavedTimer;
                    track.SimSwapped = false;
                }
            }
            swapped.Clear();
        }

        private void Draw(IntPtr manager, int a, int b, int c, int d, int e)
        {
            bool applied = false;
            try
            {
                if (!disposed && enabledThisTick && (hidden.Count > 0 || ghost.Count > 0))
                    lock (engineLock) { ApplyRenderSwaps(); applied = swapped.Count > 0; }
            }
            catch (Exception error) { WarnOnce(ref warnedDraw, "draw pass", error); }
            try { drawHook.Trampoline(manager, a, b, c, d, e); }
            finally
            {
                if (applied)
                {
                    try { lock (engineLock) RestoreSwaps(); }
                    catch (Exception error) { WarnOnce(ref warnedDraw, "draw pass restore", error); }
                }
            }
        }

        // ---- Simulation: shape hidden Rangers as far Assassins for one native call ----

        private void ApplySimSwaps(int searchingUnitId)
        {
            foreach (Track track in hidden)
            {
                if (track.UnitId == searchingUnitId || !TryUnit(track, out GameUnit* unit)) continue;
                track.SavedNearest = unit->r_NearestEnemyWorldTiles;
                track.SavedTimer = unit->r_StealthTimer;
                unit->r_UnitChimp = eChimps.CHIMP_TYPE_ARAB_ASSASIN;
                unit->r_NearestEnemyWorldTiles = FarDistance;
                unit->r_StealthTimer = 0;
                track.SimSwapped = true;
                swapped.Add(track);
                searchSwaps++;
            }
        }

        private bool BeginSimSwaps(int searchingUnitId, ref bool warned, string what)
        {
            try
            {
                if (disposed || !enabledThisTick || hidden.Count == 0) return false;
                lock (engineLock) { ApplySimSwaps(searchingUnitId); return swapped.Count > 0; }
            }
            catch (Exception error) { WarnOnce(ref warned, what, error); return false; }
        }

        private void EndSimSwaps(ref bool warned, string what)
        {
            try { lock (engineLock) RestoreSwaps(); }
            catch (Exception error) { WarnOnce(ref warned, what + " restore", error); }
        }

        private long Search(IntPtr manager, int unitId)
        {
            bool applied = BeginSimSwaps(unitId, ref warnedSearch, "unit target search");
            try { return searchHook.Trampoline(manager, unitId); }
            finally { if (applied) EndSimSwaps(ref warnedSearch, "unit target search"); }
        }

        private long AiPredicate(IntPtr context, int player, uint x, uint y, int radius, byte flag)
        {
            bool applied = BeginSimSwaps(0, ref warnedAi, "AI-lord visibility predicate");
            try { return aiPredicateHook.Trampoline(context, player, x, y, radius, flag); }
            finally { if (applied) EndSimSwaps(ref warnedAi, "AI-lord visibility predicate"); }
        }

        private long AiDetector(IntPtr manager, int a, int player, int b, int mode)
        {
            bool applied = BeginSimSwaps(0, ref warnedAi, "AI-lord detector");
            try { return aiDetectorHook.Trampoline(manager, a, player, b, mode); }
            finally { if (applied) EndSimSwaps(ref warnedAi, "AI-lord detector"); }
        }

        // ---- Minimap (STEALTH-02): same far-Assassin shaping; the native 0x49 case keeps own-team dots ----

        private long SaveRadar(IntPtr radar, long flag)
        {
            bool applied = BeginSimSwaps(0, ref warnedMinimap, "whole-map radar");
            if (applied) minimapSwapCalls++;
            try { return saveRadarHook.Trampoline(radar, flag); }
            finally { if (applied) EndSimSwaps(ref warnedMinimap, "whole-map radar"); }
        }

        private void LiveRadar(IntPtr radar, long a2, long a3, long a4, long a5, long a6, long a7, long a8, long a9, long a10, long a11)
        {
            bool applied = BeginSimSwaps(0, ref warnedMinimap, "live minimap");
            if (applied) minimapSwapCalls++;
            try { liveRadarHook.Trampoline(radar, a2, a3, a4, a5, a6, a7, a8, a9, a10, a11); }
            finally { if (applied) EndSimSwaps(ref warnedMinimap, "live minimap"); }
        }

        private void WarnOnce(ref bool flag, string what, Exception error)
        {
            if (flag) return;
            flag = true;
            log.LogWarning($"RANGER_STEALTH {what} step failed; native behaviour continues: " + error);
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            try { GameTimeManagerAPI.Instance.OnTick -= OnTick; } catch { }
            foreach (IDisposable subscription in subscriptions) { try { subscription.Dispose(); } catch { } }
            subscriptions.Clear();
            RenderingActive = TargetingActive = AiAwarenessActive = MinimapActive = false;
            liveRadarHook?.Dispose(); liveRadarHook = null;
            saveRadarHook?.Dispose(); saveRadarHook = null;
            aiDetectorHook?.Dispose(); aiDetectorHook = null;
            aiPredicateHook?.Dispose(); aiPredicateHook = null;
            searchHook?.Dispose(); searchHook = null;
            drawHook?.Dispose(); drawHook = null;
        }
    }
}
