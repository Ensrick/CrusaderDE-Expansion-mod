using BepInEx.Logging;
using PolyHook2.Managed;
using SHCDESE.API;
using SHCDESE.Interop;
using System;
using System.Collections.Generic;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.Cryptography;

namespace RangerPrototype
{
    /// <summary>
    /// RALLY-01. Gives every registered unit variant its own Barracks assembly point, distinct
    /// from its carrier's, the way a native troop category has one. Singleplayer only.
    ///
    /// Native facts, all verified on the audited CrusaderDE.dll
    /// (FBCB93195FC7EFCA9BDAC5204852EFDD76F9818F59A6711750D77C9CEF2831E2) with Ghidra 12.1.3
    /// headless on 2026-09-23 (xrefs + decompile of every referencing function):
    ///  - Rally flags live per player per troop category: <c>0x379D0B0 + player*0x583C + category*4</c>,
    ///    short x then short y, 0 = no flag. Read by the rally selector <c>0xBED20</c> and the flag
    ///    renderer <c>0xB8790</c>; written only by the command executor <c>0x19AF0</c> (below) and
    ///    the game-start player-block init <c>0xD3380</c>.
    ///  - Formation counters: <c>0x379F5FC + player*0x583C + category*4</c> (int). The Archer state
    ///    machine <c>0x13F540</c> bumps [0]; the Knight state machine <c>0x1493E0</c> bumps [5] and
    ///    [6]; reset only by <c>0xD4290</c> at game start.
    ///  - <c>FUN_180019AF0</c> is the "place assembly point" command handler. With
    ///    <c>0x85F8FEC == 1</c> it serialises the outgoing command; with 0 it decodes one byte
    ///    (category; 0-6 = the seven Barracks rows) and two shorts (tile x, y) into
    ///    <c>0x86C132C/0x86C1330/0x86C1334</c>, then writes the flag of the command's player
    ///    (<c>0x88E3D6C</c>), or (0,0) when the tile holds that player's own Barracks/grounds.
    ///  - <c>FUN_1800B8790</c> draws the local player's (<c>0x88E3D70</c>) seven flags while the
    ///    Barracks panel is up (<c>0x3665EDC == 1</c>): flag image 0xAC, frame
    ///    <c>0x60AD554 % 10 + 0x61</c>, offsets (0x12, -1), layer 0xA0022, then the row's badge from
    ///    the table at <c>0x2DD5D0</c> (image, frame, dx, dy per category; +0x29, -0x28), layer
    ///    0xC0006, both via <c>0x417A0(list 0x3A11DC0, image, frame, dx, dy, tile, layer)</c>, where
    ///    tile = x + rowOffsets[<c>0x402FF2C</c>][y*3].
    ///
    /// Mechanism: the HUD arms the carrier's own MAPPER_PLACE_ASSEMBLY_POINT mapper for a
    /// variant card; when the executor then writes that carrier's slot for the local player, the
    /// detour moves the decoded tile into the variant's store and restores the carrier's flag. At
    /// dispatch, the variant's flag is swapped into the carrier's slot around the selector call
    /// (from the recruiter's 0xBED20 detour), its own formation counters around the carrier's
    /// whole state-machine step, and the renderer detour draws the variant's flag beside the
    /// native seven. Every hook here is auxiliary: a failure degrades to the shared carrier flag
    /// and is logged; nothing gates recruitment.
    /// </summary>
    internal sealed unsafe class NativeVariantRally : IDisposable
    {
        internal const int RallySlotsRva = 0x379D0B0;
        internal const int CountersRva = 0x379F5FC;
        internal const int PlayerStride = 0x583C;
        internal const int CategoryCount = 7;
        private const int ExecutorRva = 0x19AF0, ExecutorLength = 0x5A8;
        private const string ExecutorSha256 = "384e21163314c0b24ac554c80e16a3b08f87c2c434b9542870a6a0b6260b8434";
        private const int ExecutorModeRva = 0x85F8FEC;
        private const int DecodedCategoryRva = 0x86C132C;
        private const int CommandPlayerRva = 0x88E3D6C;
        private const int LocalPlayerRva = 0x88E3D70;
        private const int DrawRva = 0xB8790, DrawLength = 0x5B9;
        private const string DrawSha256 = "1abe5f5a0f3ef1d8cb6d410e81d9d8c615d8e2fd10340bdc537b45bff65e87c1";
        private const int BuildingScreenRva = 0x3665EDC;
        private const int AnimationTickRva = 0x60AD554;
        private const int RowOffsetsRva = 0x402FF2C;
        private const int BadgeTableRva = 0x2DD5D0;
        private const int DrawListRva = 0x3A11DC0, DrawAppendRva = 0x417A0;
        private const int FlagImage = 0xAC, FlagFrameBase = 0x61, FlagFrames = 10, FlagDx = 0x12, FlagDy = -1;
        private const int FlagLayer = 0xA0022, BadgeLayer = 0xC0006, BadgeDx = 0x29, BadgeDy = -0x28;
        private const int KnightStateRva = 0x1493E0, KnightStateLength = 0xF4D;
        private const string KnightStateSha256 = "c26f70e1d540fd0e53aaea117e9b55a762382913ead1837ae8ab943d75ade8fc";
        private const int CurrentUnitRva = 0x9302C4;
        private const int MapSize = 800;
        private const int CaptureLifetimeMs = 5000;

        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate void VoidDelegate();
        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate void DrawAppendDelegate(IntPtr list, int image, int frame, int dx, int dy, int tile, int layer);

        private readonly ManualLogSource log;
        private readonly VariantRallyPoints points;
        private readonly Func<IReadOnlyList<UnitVariant>> variants;
        private readonly Func<int, UnitVariant> classify;
        private readonly Func<bool> canMutate;
        private readonly object engineLock;
        private readonly string saveKey;
        private readonly object captureGate = new object();
        private IntPtr module;
        private X64ManagedFunctionDetour<VoidDelegate> executorHook, drawHook, knightStateHook;
        private VoidDelegate executorCallback, drawCallback, knightStateCallback;
        private DrawAppendDelegate drawAppend;
        private string pendingKey;
        private int pendingPlayer, pendingCategory, pendingSince;
        private bool disposed, warnedExecutor, warnedDraw, warnedKnight, warnedKnightObserver;

        /// <summary>The HUD's currently armed variant rally, if any (belt to the click capture).</summary>
        internal Func<string> ArmedVariantKey { get; set; }
        /// <summary>True once the executor detour installed: variant flags can be set and are honoured.</summary>
        internal bool Active { get; private set; }
        internal bool FlagDrawingActive { get; private set; }
        internal bool KnightCounterIsolationActive { get; private set; }
        /// <summary>
        /// UNIT-05k. Called before each Knight state-machine step with the current unit ID; the
        /// returned action (if any) runs after the step. It must not change unit state; failures are logged once.
        /// </summary>
        internal Func<int, Action> KnightStepObserver { get; set; }
        internal string Diagnostic { get; private set; }

        internal NativeVariantRally(ManualLogSource log, VariantRallyPoints points,
            Func<IReadOnlyList<UnitVariant>> variants, Func<int, UnitVariant> classify,
            Func<bool> canMutate, string saveKey)
        {
            this.log = log ?? throw new ArgumentNullException(nameof(log));
            this.points = points ?? throw new ArgumentNullException(nameof(points));
            this.variants = variants ?? throw new ArgumentNullException(nameof(variants));
            this.classify = classify ?? throw new ArgumentNullException(nameof(classify));
            this.canMutate = canMutate ?? throw new ArgumentNullException(nameof(canMutate));
            this.saveKey = saveKey ?? throw new ArgumentNullException(nameof(saveKey));
            engineLock = typeof(global::EngineInterface).GetField("threadLock", BindingFlags.Static | BindingFlags.NonPublic)?.GetValue(null)
                ?? throw new MissingFieldException("EngineInterface.threadLock");
            ModSaveDataAPI.Instance.RegisterModDataHandler(saveKey,
                context => { byte[] data = points.Save(); log.LogInfo($"Saving variant rally points: {points.Count} flags."); return data; },
                (data, context) => { points.Load(data); log.LogInfo($"Loaded variant rally points: {points.Count} flags."); },
                () => { points.Clear(); ClearCapture(); });
        }

        /// <summary>Call with the original handle and image supplied by SHCDE-SE LibraryLoaded.</summary>
        internal void Initialize(IntPtr libraryHandle, ReadOnlySpan<byte> originalMappedImage)
        {
            if (disposed) throw new ObjectDisposedException(nameof(NativeVariantRally));
            if (libraryHandle == IntPtr.Zero) throw new InvalidOperationException("Variant rally: invalid module handle.");
            module = libraryHandle;
            // The executor detour is the one that matters: without it no variant flag can ever be
            // set, so the HUD keeps the shared carrier flag and dispatch stays native.
            try
            {
                Audit(originalMappedImage, ExecutorRva, ExecutorLength, ExecutorSha256, "assembly-point executor");
                executorCallback = ExecuteCommand;
                executorHook = InstallDetour(ExecutorRva, executorCallback, "assembly-point executor");
                Active = true;
            }
            catch (Exception error)
            {
                Active = false;
                Diagnostic = error.Message;
                try { executorHook?.Dispose(); } catch { }
                executorHook = null; executorCallback = null;
                log.LogWarning("VARIANT_RALLY degraded: the Ranger and Hobilar cards keep sharing their carrier's flag. Cause: " + error.Message);
                return;
            }
            try
            {
                Audit(originalMappedImage, DrawRva, DrawLength, DrawSha256, "rally flag renderer");
                drawAppend = Marshal.GetDelegateForFunctionPointer<DrawAppendDelegate>(IntPtr.Add(module, DrawAppendRva));
                drawCallback = DrawFlags;
                drawHook = InstallDetour(DrawRva, drawCallback, "rally flag renderer");
                FlagDrawingActive = true;
            }
            catch (Exception error)
            {
                FlagDrawingActive = false;
                try { drawHook?.Dispose(); } catch { }
                drawHook = null; drawCallback = null; drawAppend = null;
                log.LogWarning("VARIANT_RALLY flag drawing unavailable (flags still work, they are just not drawn): " + error.Message);
            }
            try
            {
                Audit(originalMappedImage, KnightStateRva, KnightStateLength, KnightStateSha256, "Knight state");
                knightStateCallback = UpdateKnightState;
                knightStateHook = InstallDetour(KnightStateRva, knightStateCallback, "Knight state");
                KnightCounterIsolationActive = true;
            }
            catch (Exception error)
            {
                KnightCounterIsolationActive = false;
                try { knightStateHook?.Dispose(); } catch { }
                knightStateHook = null; knightStateCallback = null;
                log.LogWarning("VARIANT_RALLY Knight formation counters stay shared with ordinary Knights: " + error.Message);
            }
            log.LogInfo($"VARIANT_RALLY active: executor rva 0x{ExecutorRva:X}, flag renderer {(FlagDrawingActive ? "0x" + DrawRva.ToString("X") : "off")}, " +
                $"Knight state {(KnightCounterIsolationActive ? "0x" + KnightStateRva.ToString("X") : "off")}; slots 0x{RallySlotsRva:X}, counters 0x{CountersRva:X}.");
        }

        private static void Audit(ReadOnlySpan<byte> image, int rva, int length, string expected, string what)
        {
            if (image.Length < rva + length) throw new InvalidOperationException($"Variant rally {what}: module image too small.");
            string hash;
            using (SHA256 sha = SHA256.Create())
                hash = BitConverter.ToString(sha.ComputeHash(image.Slice(rva, length).ToArray())).Replace("-", "").ToLowerInvariant();
            if (!string.Equals(hash, expected, StringComparison.Ordinal))
                throw new InvalidOperationException($"Variant rally {what} fingerprint differs: " + hash);
        }

        [DllImport("kernel32.dll", SetLastError = true)]
        private static extern bool VirtualProtect(IntPtr address, UIntPtr size, uint newProtect, out uint oldProtect);
        private const uint PageExecuteReadWrite = 0x40;

        // Same page re-protect as NativeRangerRecruitment.InstallDetour (SE gotcha #8), plus a
        // live-bytes check so another mod's hook on the same entry is refused, not stacked.
        private X64ManagedFunctionDetour<T> InstallDetour<T>(int rva, T callback, string what) where T : Delegate
        {
            IntPtr target = IntPtr.Add(module, rva);
            if (!VirtualProtect(target, (UIntPtr)32, PageExecuteReadWrite, out uint previous))
                log.LogWarning($"Variant rally {what} hook: could not raise page protection at 0x{target.ToInt64():X} " +
                    $"(win32 {Marshal.GetLastWin32Error()}); attempting the detour anyway.");
            var detour = new X64ManagedFunctionDetour<T>(unchecked((ulong)module.ToInt64()) + (ulong)rva, callback, true);
            if (!detour.IsHooked() || detour.Trampoline == null)
                throw new InvalidOperationException($"Variant rally {what} hook did not activate (rva 0x{rva:X}, offset-in-page 0x{rva & 0xFFF:X}).");
            return detour;
        }

        private bool Enabled => !disposed && Active && canMutate() && !GameNetworkAPI.IsMultiplayerGame();

        // ---- Setting a flag: the HUD click and the native command that follows it ----

        /// <summary>The HUD saw the map click for an armed variant rally (Unity thread). The
        /// native command executes on the simulation thread shortly after; keep the claim alive
        /// for that window only.</summary>
        internal void ExpectCapture(string variantKey, int player)
        {
            UnitVariant variant = UnitVariants.Find(variantKey);
            if (variant == null || variant.RallyCategory < 0 || player < 1 || player > 8) return;
            lock (captureGate)
            {
                pendingKey = variant.Key; pendingPlayer = player;
                pendingCategory = variant.RallyCategory; pendingSince = Environment.TickCount;
            }
        }

        internal void ClearCapture()
        {
            lock (captureGate) pendingKey = null;
        }

        private string ClaimCapture(int player, int category)
        {
            lock (captureGate)
            {
                if (pendingKey != null && unchecked(Environment.TickCount - pendingSince) > CaptureLifetimeMs) pendingKey = null;
                if (pendingKey != null && pendingPlayer == player && pendingCategory == category)
                {
                    string key = pendingKey;
                    pendingKey = null;
                    return key;
                }
            }
            string armed = ArmedVariantKey?.Invoke();
            UnitVariant variant = UnitVariants.Find(armed);
            return variant != null && variant.RallyCategory == category ? variant.Key : null;
        }

        private void ExecuteCommand()
        {
            int player = 0;
            int[] before = null;
            bool watching = false;
            try
            {
                if (Enabled && Marshal.ReadInt32(IntPtr.Add(module, ExecutorModeRva)) == 0)
                {
                    player = Marshal.ReadInt32(IntPtr.Add(module, CommandPlayerRva));
                    if (player >= 1 && player <= 8)
                    {
                        before = new int[CategoryCount];
                        IntPtr slots = SlotsOf(player);
                        for (int category = 0; category < CategoryCount; category++)
                            before[category] = Marshal.ReadInt32(IntPtr.Add(slots, category * 4));
                        watching = true;
                    }
                }
            }
            catch (Exception error) { WarnOnce(ref warnedExecutor, "assembly-point executor pre-step", error); watching = false; }
            executorHook.Trampoline();
            if (!watching) return;
            try
            {
                int category = Marshal.ReadInt32(IntPtr.Add(module, DecodedCategoryRva));
                if (category < 0 || category >= CategoryCount) return;
                if (player != Marshal.ReadInt32(IntPtr.Add(module, LocalPlayerRva))) return;
                string key = ClaimCapture(player, category);
                if (key == null) return;
                IntPtr slot = IntPtr.Add(SlotsOf(player), category * 4);
                int written = Marshal.ReadInt32(slot);
                short x = unchecked((short)(written & 0xFFFF)), y = unchecked((short)((written >> 16) & 0xFFFF));
                if (x < 0 || y < 0 || x >= MapSize || y >= MapSize) { Marshal.WriteInt32(slot, before[category]); return; }
                // The carrier's own flag stays exactly where it was; the tile becomes the variant's.
                Marshal.WriteInt32(slot, before[category]);
                points.Set(key, player, x, y);
                short oldX = unchecked((short)(before[category] & 0xFFFF)), oldY = unchecked((short)((before[category] >> 16) & 0xFFFF));
                log.LogInfo($"VARIANT_RALLY set: variant={key} player={player} category={category} flag={x},{y}" +
                    (x == 0 && y == 0 ? " (cleared: training grounds)" : string.Empty) + $"; carrier flag kept at {oldX},{oldY}.");
            }
            catch (Exception error) { WarnOnce(ref warnedExecutor, "assembly-point executor", error); }
        }

        private IntPtr SlotsOf(int player) => IntPtr.Add(module, RallySlotsRva + player * PlayerStride);
        private IntPtr CountersOf(int player) => IntPtr.Add(module, CountersRva + player * PlayerStride);

        // ---- Dispatch: the variant's flag in the carrier's slot for one selector call ----

        /// <summary>
        /// Runs the native rally selector with the variant's flag (or none) in the carrier's
        /// slot, restoring the carrier's flag afterwards. Caller holds the engine lock and has
        /// already matched the selector's category to the variant. Returns the native result.
        /// </summary>
        internal long SelectWithVariantFlag(UnitVariant variant, int player, Func<long> nativeSelector)
        {
            if (!Enabled || variant == null || variant.RallyCategory < 0 || player < 1 || player > 8) return nativeSelector();
            IntPtr slot = IntPtr.Add(SlotsOf(player), variant.RallyCategory * 4);
            int carrierFlag = Marshal.ReadInt32(slot);
            points.TryGet(variant.Key, player, out short x, out short y);
            Marshal.WriteInt32(slot, (x & 0xFFFF) | ((y & 0xFFFF) << 16));
            try { return nativeSelector(); }
            finally { Marshal.WriteInt32(slot, carrierFlag); }
        }

        /// <summary>The variant's flag for logging: false with (0,0) when it uses the grounds.</summary>
        internal bool TryGetFlag(UnitVariant variant, int player, out short x, out short y)
        {
            x = y = 0;
            return variant != null && points.TryGet(variant.Key, player, out x, out y);
        }

        // ---- GUI-07 headless fixture: read the native per-row flag and restore state after ----

        /// <summary>The native flag word (x | y &lt;&lt; 16, 0 = none) of one Barracks row for a player.</summary>
        internal int ReadCarrierFlag(int player, int category)
        {
            if (!Active || player < 1 || player > 8 || category < 0 || category >= CategoryCount)
                throw new InvalidOperationException("Variant rally is not active or the slot is out of range.");
            return Marshal.ReadInt32(IntPtr.Add(SlotsOf(player), category * 4));
        }

        /// <summary>Puts a native row flag back exactly as read by <see cref="ReadCarrierFlag"/>.</summary>
        internal void RestoreCarrierFlag(int player, int category, int flag)
        {
            if (!Active || player < 1 || player > 8 || category < 0 || category >= CategoryCount)
                throw new InvalidOperationException("Variant rally is not active or the slot is out of range.");
            Marshal.WriteInt32(IntPtr.Add(SlotsOf(player), category * 4), flag);
        }

        /// <summary>Restores a variant flag the fixture moved; (0,0) = training grounds.</summary>
        internal void RestoreVariantFlag(UnitVariant variant, int player, short x, short y)
        {
            if (variant != null) points.Set(variant.Key, player, x, y);
        }

        // ---- Dispatch: the variant's own formation counters for one state-machine step ----

        /// <summary>
        /// Runs one carrier state-machine step with the variant's formation counters swapped
        /// into the carrier's slots, exactly as native keeps a counter per troop category, then
        /// reads the bumped values back. False when the unit is not a registered variant (the
        /// caller then runs the native step untouched).
        /// </summary>
        internal bool RunStepWithVariantCounters(int unitId, eChimps carrier, Action nativeStep)
        {
            if (!Enabled) return false;
            UnitVariant variant;
            int player;
            lock (engineLock)
            {
                if (!GameUnitManagerAPI.Instance.TryGetUnitById(unitId, out GameUnit* unit) || unit == null ||
                    unit->r_UnitChimp != carrier || unit->r_GlobalId == 0) return false;
                variant = classify(unitId);
                if (variant == null || variant.Carrier != carrier || variant.RallyCategory < 0) return false;
                player = unit->r_ControllableForPlayerId;
                if (player < 1 || player > 8) return false;
                int[] indices = variant.RallyCounterIndices;
                IntPtr counters = CountersOf(player);
                int[] carrierValues = new int[indices.Length];
                int variantCounter = points.GetCounter(variant.Key, player);
                for (int i = 0; i < indices.Length; i++)
                {
                    carrierValues[i] = Marshal.ReadInt32(IntPtr.Add(counters, indices[i] * 4));
                    Marshal.WriteInt32(IntPtr.Add(counters, indices[i] * 4), variantCounter);
                }
                try { nativeStep(); }
                finally
                {
                    // The carrier's state machine bumps every listed counter by the same amount on
                    // a rally tick (the Knight bumps [5] and [6] together); the bumped value is the
                    // variant's counter from now on.
                    points.SetCounter(variant.Key, player, Marshal.ReadInt32(IntPtr.Add(counters, indices[0] * 4)));
                    for (int i = 0; i < indices.Length; i++)
                        Marshal.WriteInt32(IntPtr.Add(counters, indices[i] * 4), carrierValues[i]);
                }
            }
            return true;
        }

        private void UpdateKnightState()
        {
            // UNIT-05k: an observer around the whole Knight step (this is the only detour on 0x1493E0;
            // a second one would stack on this one). It runs outside the step and never changes it.
            Action afterStep = null;
            try
            {
                Func<int, Action> observer = KnightStepObserver;
                if (observer != null) afterStep = observer(Marshal.ReadInt32(IntPtr.Add(module, CurrentUnitRva)));
            }
            catch (Exception error) { WarnOnce(ref warnedKnightObserver, "Knight step observer", error); afterStep = null; }
            bool handled = false;
            try
            {
                if (Enabled)
                {
                    int unitId = Marshal.ReadInt32(IntPtr.Add(module, CurrentUnitRva));
                    handled = RunStepWithVariantCounters(unitId, eChimps.CHIMP_TYPE_KNIGHT, () => knightStateHook.Trampoline());
                }
            }
            catch (Exception error) { WarnOnce(ref warnedKnight, "Knight state", error); handled = false; }
            if (!handled) knightStateHook.Trampoline();
            if (afterStep == null) return;
            try { afterStep(); }
            catch (Exception error) { WarnOnce(ref warnedKnightObserver, "Knight step observer", error); }
        }

        // ---- Drawing: the variant's flag beside the native seven ----

        private void DrawFlags()
        {
            drawHook.Trampoline();
            try
            {
                if (!Enabled || drawAppend == null) return;
                if (Marshal.ReadInt32(IntPtr.Add(module, BuildingScreenRva)) != 1) return;
                int player = Marshal.ReadInt32(IntPtr.Add(module, LocalPlayerRva));
                if (player < 1 || player > 8) return;
                int frame = FlagFrameBase + Marshal.ReadInt32(IntPtr.Add(module, AnimationTickRva)) % FlagFrames;
                IntPtr list = IntPtr.Add(module, DrawListRva);
                foreach (UnitVariant variant in variants())
                {
                    if (variant.RallyCategory < 0 || !points.TryGet(variant.Key, player, out short x, out short y)) continue;
                    if (x < 0 || y < 0 || x >= MapSize || y >= MapSize) continue;
                    int tile = x + Marshal.ReadInt32(IntPtr.Add(module, RowOffsetsRva + y * 12));
                    IntPtr badge = IntPtr.Add(module, BadgeTableRva + variant.RallyCategory * 16);
                    drawAppend(list, FlagImage, frame, FlagDx, FlagDy, tile, FlagLayer);
                    drawAppend(list, Marshal.ReadInt32(badge), Marshal.ReadInt32(IntPtr.Add(badge, 4)),
                        Marshal.ReadInt32(IntPtr.Add(badge, 8)) + BadgeDx, Marshal.ReadInt32(IntPtr.Add(badge, 12)) + BadgeDy, tile, BadgeLayer);
                }
            }
            catch (Exception error) { WarnOnce(ref warnedDraw, "rally flag renderer", error); }
        }

        private void WarnOnce(ref bool flag, string what, Exception error)
        {
            if (flag) return;
            flag = true;
            log.LogWarning($"VARIANT_RALLY {what} step failed; native behaviour continues: " + error);
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            Active = false;
            knightStateHook?.Dispose(); knightStateHook = null;
            drawHook?.Dispose(); drawHook = null;
            executorHook?.Dispose(); executorHook = null;
            try { ModSaveDataAPI.Instance.UnregisterModDataHandler(saveKey); } catch { }
        }
    }
}
