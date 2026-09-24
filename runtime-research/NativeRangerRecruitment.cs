using BepInEx.Logging;
using PolyHook2.Managed;
using R3;
using SHCDESE.API;
using SHCDESE.EventAPI;
using SHCDESE.EventAPI.Units;
using SHCDESE.Interop;
using SHCDESE.Interop.Enums;
using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Threading;

namespace RangerPrototype
{
    public sealed class RangerRecruitmentReceipt
    {
        public int PlayerId, UnitId, UnitGlobalId, BuildingId, BuildingGlobalId;
        public int GoldBefore, GoldAfter, ExpectedGold;
        public readonly Dictionary<eGoods, int> GoodsBefore = new Dictionary<eGoods, int>();
        public readonly Dictionary<eGoods, int> GoodsAfter = new Dictionary<eGoods, int>();
        public readonly Dictionary<eGoods, int> ExpectedGoods = new Dictionary<eGoods, int>();
        public bool PaidExactly
        {
            get
            {
                if (GoldBefore - GoldAfter != ExpectedGold) return false;
                foreach (var item in ExpectedGoods)
                    if (GoodsBefore[item.Key] - GoodsAfter[item.Key] != item.Value) return false;
                return true;
            }
        }
    }
    /// <summary>
    /// Singleplayer recruitment using the original native purchase operation on a simulation tick.
    /// Identity is captured inside that exact operation, never inferred from proximity or a timer.
    /// The original purchase ignores its third arg. A separate native rally hook uses persisted
    /// unit-global to building-global identity to select that custom Barracks' training grounds.
    /// </summary>
    public sealed unsafe class NativeRangerRecruitment : IDisposable
    {
        // Audited installed CrusaderDE.dll SHA256:
        // FBCB93195FC7EFCA9BDAC5204852EFDD76F9818F59A6711750D77C9CEF2831E2.
        // Function bytes are checked against the original mapped image passed by LibraryLoaded.
        private const int PurchaseRva = 0x190CA0;
        private const int PurchaseLength = 0x3AA;
        private const string PurchaseSha256 = "8f397249e08a12338327322581cc17f0b9fe6507a426d2b2a29079a102471c6b";
        private static readonly byte[] Prologue = {
            0x89,0x54,0x24,0x10,0x53,0x55,0x41,0x54,0x41,0x55,0x41,0x56,0x41,0x57,0x48,0x83,0xEC,0x38,0x4C,0x8D,0x1D
        };

        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate int PurchaseDelegate(IntPtr unitManager, int troopType, int unusedBuildingId, int playerId, int queryOnly);
        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate long RallyDelegate(IntPtr buildingManager, int playerId, int category, int unitId);
        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate void ArcherStateDelegate();

        private readonly ManualLogSource log;
        private readonly Func<int, bool> isRangerBarracks;
        private readonly Func<bool> canMutate;
        private readonly Func<bool> canObserveUnitState;
        private readonly Action<int, int, int, int> onReserved;
        private readonly ConcurrentQueue<Request> requests = new ConcurrentQueue<Request>();
        private readonly object engineLock;
        private readonly Func<int, int> originForUnitGlobal;
        private readonly NativeRangerPlacement placement;
        private readonly Dictionary<int, int> rallyCounts = new Dictionary<int, int>();
        private X64ManagedFunctionDetour<RallyDelegate> rallyHook;
        private RallyDelegate rallyCallback;
        private X64ManagedFunctionDetour<ArcherStateDelegate> archerStateHook;
        private ArcherStateDelegate archerStateCallback;
        private IntPtr libraryModule;
        private PurchaseDelegate purchase;
        private IDisposable transitionSubscription;
        private Scope activeScope;
        private bool initialized, disposed;
        private int pendingCount;
        /// <summary>Successful native route selection: unit global ID, origin building global ID, tile X, tile Y.</summary>
        public event Action<int, int, int, int> RallyDestinationSelected;
        /// <summary>Exact native Archer unit ID immediately before its FSM executes on the simulation thread.</summary>
        public event Action<int> ArcherStateExecuting;
        public event Action<int> ArcherStateExecuted;
        public event Action<RangerRecruitmentReceipt> RecruitmentReserved;
        /// <summary>(buildingId, reservedCount) once per completed batch. Presentation only.</summary>
        public event Action<int, int> RecruitmentCompleted;
        internal Func<int, bool> AiPlayerAllowed { get; set; }

        /// <param name="onReserved">Receives unit ID, unit global ID, barracks ID and barracks global ID.
        /// Called on the simulation thread after native payment/reservation succeeds. The unit is
        /// still a peasant with an Archer transformation target. Persist its identity immediately.</param>
        public NativeRangerRecruitment(ManualLogSource log, Func<int, bool> isRangerBarracks,
            Func<bool> canMutate, Action<int, int, int, int> onReserved,
            Func<int, int> originForUnitGlobal = null, NativeRangerPlacement placement = null,
            Func<bool> canObserveUnitState = null)
        {
            this.log = log ?? throw new ArgumentNullException(nameof(log));
            this.isRangerBarracks = isRangerBarracks ?? throw new ArgumentNullException(nameof(isRangerBarracks));
            this.canMutate = canMutate ?? throw new ArgumentNullException(nameof(canMutate));
            this.canObserveUnitState = canObserveUnitState ?? canMutate;
            this.onReserved = onReserved ?? throw new ArgumentNullException(nameof(onReserved));
            this.originForUnitGlobal = originForUnitGlobal;
            this.placement = placement;
            engineLock = typeof(global::EngineInterface).GetField("threadLock", BindingFlags.Static | BindingFlags.NonPublic)?.GetValue(null)
                ?? throw new MissingFieldException("EngineInterface.threadLock");
        }

        /// <summary>Call with the original handle and image supplied by SHCDE-SE LibraryLoaded.</summary>
        public void Initialize(IntPtr libraryHandle, ReadOnlySpan<byte> originalMappedImage)
        {
            if (disposed) throw new ObjectDisposedException(nameof(NativeRangerRecruitment));
            if (initialized) return;
            if (libraryHandle == IntPtr.Zero || originalMappedImage.Length < PurchaseRva + PurchaseLength)
                throw new InvalidOperationException("Native Ranger recruitment: invalid module image.");
            byte[] function = originalMappedImage.Slice(PurchaseRva, PurchaseLength).ToArray();
            string hash;
            using (SHA256 sha = SHA256.Create())
                hash = BitConverter.ToString(sha.ComputeHash(function)).Replace("-", "").ToLowerInvariant();
            if (!string.Equals(hash, PurchaseSha256, StringComparison.Ordinal))
                throw new InvalidOperationException("Native Ranger recruitment is unavailable for this game binary; audited function fingerprint differs: " + hash);

            // Also guard the actual loaded entry point against another mod replacing the function.
            byte[] live = new byte[Prologue.Length];
            Marshal.Copy(IntPtr.Add(libraryHandle, PurchaseRva), live, 0, live.Length);
            for (int i = 0; i < live.Length; i++)
                if (live[i] != Prologue[i])
                    throw new InvalidOperationException("Native Ranger recruitment entry point was changed by another hook.");
            purchase = Marshal.GetDelegateForFunctionPointer<PurchaseDelegate>(IntPtr.Add(libraryHandle, PurchaseRva));
            libraryModule = libraryHandle;
            // The rally pair below is an ENHANCEMENT: it routes a recruited Ranger to its own
            // Barracks' training grounds. Buying a Ranger does not need it - that runs through
            // the purchase delegate resolved above. So a rally-hook failure must never abort
            // Initialize: doing so left `initialized` false, which makes CanRecruit return false
            // and greys the Barracks card out permanently, whatever the player owns. Observed in
            // a real windowed session while all four headless runs installed the same hook fine:
            //   Failed to apply auto-hook for x64 detour at ...AEFBF540  (archerRva 0x13F540)
            // Degrade to native rally instead, and say so in the log.
            if (originForUnitGlobal != null && placement != null)
            {
                try
                {
                    const int rallyRva = 0xBED20;
                    const string expected = "57fd78279cde18e178853c9053563e734423cee63c134f205bb05b0e0ce25d2f";
                    byte[] audited = originalMappedImage.Slice(rallyRva, 256).ToArray();
                    using (SHA256 sha = SHA256.Create())
                        hash = BitConverter.ToString(sha.ComputeHash(audited)).Replace("-", "").ToLowerInvariant();
                    if (hash != expected) throw new InvalidOperationException("Ranger native rally function fingerprint differs: " + hash);
                    byte[] entry = new byte[16];
                    Marshal.Copy(IntPtr.Add(libraryHandle, rallyRva), entry, 0, entry.Length);
                    for (int i = 0; i < entry.Length; i++)
                        if (entry[i] != audited[i]) throw new InvalidOperationException("Ranger native rally entry point is already hooked.");
                    // PolyHook2.NET does not retain the callback delegate; this field must stay rooted.
                    rallyCallback = SelectRallyDestination;
                    rallyHook = InstallDetour<RallyDelegate>(libraryHandle, rallyRva, rallyCallback, "rally destination");
                    const int archerRva = 0x13F540;
                    audited = originalMappedImage.Slice(archerRva, 256).ToArray();
                    using (SHA256 sha = SHA256.Create())
                        hash = BitConverter.ToString(sha.ComputeHash(audited)).Replace("-", "").ToLowerInvariant();
                    if (hash != "d7168944e4e524bbe78669ca0437ca2519612afda1e17ef702adbf18ccd9e497")
                        throw new InvalidOperationException("Ranger native Archer state function fingerprint differs: " + hash);
                    Marshal.Copy(IntPtr.Add(libraryHandle, archerRva), entry, 0, entry.Length);
                    for (int i = 0; i < entry.Length; i++)
                        if (entry[i] != audited[i]) throw new InvalidOperationException("Ranger native Archer state entry point is already hooked.");
                    archerStateCallback = UpdateArcherState;
                    archerStateHook = InstallDetour<ArcherStateDelegate>(libraryHandle, archerRva, archerStateCallback, "Archer state");
                    RallyRoutingActive = true;
                    // State one way or the other on every launch, so a single windowed session
                    // settles whether the failure is environmental or a regression. A windowed
                    // 0.2.5 session installed these fine and 0.2.9 did not, with an identical
                    // plugin set, and batch mode has never reproduced it.
                    log.LogInfo($"RANGER_RALLY_ROUTING active: custom rally routing installed " +
                        $"(rally rva 0x{rallyRva:X}, Archer state rva 0x{archerRva:X}).");
                }
                catch (Exception error)
                {
                    RallyRoutingActive = false;
                    RallyRoutingDiagnostic = error.Message;
                    // Drop a half-installed pair so no trampoline is left dangling.
                    try { archerStateHook?.Dispose(); } catch { }
                    try { rallyHook?.Dispose(); } catch { }
                    archerStateHook = null; rallyHook = null;
                    archerStateCallback = null; rallyCallback = null;
                    log.LogWarning("RANGER_RALLY_ROUTING degraded: custom rally routing is unavailable; recruitment " +
                        "and every other Ranger feature stay ENABLED and rally falls back to native Archer " +
                        "behaviour. Cause: " + error.Message);
                }
            }
            transitionSubscription = UnitR3EventHooks.OnUnitTransition.Observable.Subscribe(OnTransition);
            GameTimeManagerAPI.Instance.OnTick += OnTick;
            initialized = true;
            log.LogInfo("Native Ranger recruitment resolved against audited function RVA 0x190CA0; exact reservation capture enabled.");
        }

        /// <summary>True when the custom rally pair installed; false means native rally.</summary>
        public bool RallyRoutingActive { get; private set; }
        public string RallyRoutingDiagnostic { get; private set; }
        /// <summary>
        /// RALLY-01. When set and active, a registered variant (Ranger on this carrier) is
        /// dispatched to its own flag through the same 0xBED20 detour, with its own formation
        /// counter across the whole Archer state-machine step. Null keeps the shared Archer flag.
        /// </summary>
        internal NativeVariantRally VariantRally { get; set; }

        [DllImport("kernel32.dll", SetLastError = true)]
        private static extern bool VirtualProtect(IntPtr address, UIntPtr size, uint newProtect, out uint oldProtect);
        [DllImport("kernel32.dll", SetLastError = true)]
        private static extern int VirtualQuery(IntPtr address, out MemoryBasicInformation buffer, UIntPtr length);

        [StructLayout(LayoutKind.Sequential)]
        private struct MemoryBasicInformation
        {
            public IntPtr BaseAddress, AllocationBase;
            public uint AllocationProtect;
            public IntPtr RegionSize;
            public uint State, Protect, Type;
        }

        private const uint PageExecuteReadWrite = 0x40;

        /// <summary>
        /// Install a PolyHook detour, first making the target page writable ourselves.
        /// SHCDE-SE's X64InlineHook restores the FIRST page's protection across its whole range,
        /// so a hook whose 14-byte patch straddles a page boundary can leave a neighbouring page
        /// PAGE_EXECUTE_READ - and a later detour there then cannot be written. That is the
        /// documented cause of the gatehouse crash class, and the most likely reason this same
        /// hook installs in batch mode but not in a windowed session. Re-protecting the page
        /// before patching costs nothing when it was already writable.
        /// On failure, record the page state so the next occurrence arrives as evidence.
        /// </summary>
        private X64ManagedFunctionDetour<T> InstallDetour<T>(IntPtr libraryHandle, int rva, T callback, string what)
            where T : Delegate
        {
            IntPtr target = IntPtr.Add(libraryHandle, rva);
            uint previous = 0;
            bool reprotected = VirtualProtect(target, (UIntPtr)32, PageExecuteReadWrite, out previous);
            if (!reprotected)
                log.LogWarning($"Ranger {what} hook: could not raise page protection at 0x{target.ToInt64():X} " +
                    $"(win32 {Marshal.GetLastWin32Error()}); attempting the detour anyway.");
            try
            {
                var detour = new X64ManagedFunctionDetour<T>(
                    unchecked((ulong)libraryHandle.ToInt64()) + (ulong)rva, callback, true);
                if (!detour.IsHooked() || detour.Trampoline == null)
                    throw new InvalidOperationException($"Ranger native {what} hook did not activate.");
                return detour;
            }
            catch (Exception)
            {
                string page = "unavailable";
                if (VirtualQuery(target, out MemoryBasicInformation info,
                        (UIntPtr)Marshal.SizeOf(typeof(MemoryBasicInformation))) != 0)
                    page = $"base=0x{info.BaseAddress.ToInt64():X} size=0x{info.RegionSize.ToInt64():X} " +
                           $"protect=0x{info.Protect:X} allocProtect=0x{info.AllocationProtect:X} state=0x{info.State:X}";
                log.LogWarning($"Ranger {what} hook failed at 0x{target.ToInt64():X} (rva 0x{rva:X}, " +
                    $"offset-in-page 0x{rva & 0xFFF:X}). Page: {page}. Our re-protect " +
                    (reprotected ? $"succeeded (old protect 0x{previous:X})" : "failed") + ".");
                throw;
            }
        }

        private void UpdateArcherState()
        {
            if (!initialized || disposed || GameNetworkAPI.IsMultiplayerGame())
            { archerStateHook.Trampoline(); return; }
            int unitId = Marshal.ReadInt32(IntPtr.Add(libraryModule, 0x9302C4));
            if (!GameUnitManagerAPI.Instance.TryGetUnitById(unitId, out GameUnit* unit) || unit == null ||
                unit->r_UnitChimp != eChimps.CHIMP_TYPE_ARCHER || unit->r_GlobalId == 0)
            { archerStateHook.Trampoline(); return; }
            // Editor test fights also execute the native FSM. Observers may read those
            // exact instances even while purchases and recruitment rally changes remain
            // forbidden by the separate gameplay mutation predicate.
            try { if (canObserveUnitState()) ArcherStateExecuting?.Invoke(unitId); }
            catch (Exception error) { log.LogError("Ranger Archer-state observer failed: " + error); }
            uint global = unit->r_GlobalId;
            try { ExecuteArcherStateWithRally(unitId, unit); }
            finally
            {
                try
                {
                    if (canObserveUnitState() && GameUnitManagerAPI.Instance.TryGetUnitById(unitId, out GameUnit* after) &&
                        after != null && after->r_GlobalId == global && after->r_UnitChimp == eChimps.CHIMP_TYPE_ARCHER)
                        ArcherStateExecuted?.Invoke(unitId);
                }
                catch (Exception error) { log.LogError("Ranger Archer-state post-observer failed: " + error); }
            }
        }

        private void ExecuteArcherStateWithRally(int unitId, GameUnit* unit)
        {
            if (!canMutate()) { archerStateHook.Trampoline(); return; }
            int buildingGlobal = originForUnitGlobal(unchecked((int)unit->r_GlobalId));
            int player = unit->r_ControllableForPlayerId;
            if (player < 1 || player > 8) { archerStateHook.Trampoline(); return; }
            // Only historical separate-building saves use the isolated per-building counter.
            // A demolished/replaced ordinary origin is still an ordinary recruit. A saved
            // origin alone must never make it consume a private formation counter.
            if (buildingGlobal == 0 || placement == null || !placement.IsLiveCustomOrigin(buildingGlobal, player))
            {
                // RALLY-01: a variant on this carrier (an ordinary-Barracks or editor Ranger)
                // keeps its own formation counter for the whole step, like a native category.
                NativeVariantRally variantRally = VariantRally;
                if (variantRally != null &&
                    variantRally.RunStepWithVariantCounters(unitId, eChimps.CHIMP_TYPE_ARCHER, () => archerStateHook.Trampoline()))
                    return;
                archerStateHook.Trampoline();
                return;
            }
            lock (engineLock)
            {
                // The Archer FSM increments its formation counter after BED20 returns and on
                // state-105 ticks that never call BED20. Isolate the entire FSM invocation so
                // Ranger formation occupancy cannot consume ordinary Archer formation slots.
                IntPtr count = IntPtr.Add(libraryModule, 0x379F5FC + player * 0x583C);
                int ordinaryCount = Marshal.ReadInt32(count);
                rallyCounts.TryGetValue(buildingGlobal, out int customCount);
                Marshal.WriteInt32(count, customCount);
                try { archerStateHook.Trampoline(); }
                finally
                {
                    rallyCounts[buildingGlobal] = Marshal.ReadInt32(count);
                    Marshal.WriteInt32(count, ordinaryCount);
                }
            }
        }

        private long SelectRallyDestination(IntPtr manager, int playerId, int category, int unitId)
        {
            if (!initialized || disposed || !canMutate() || GameNetworkAPI.IsMultiplayerGame() ||
                !GameUnitManagerAPI.Instance.TryGetUnitById(unitId, out GameUnit* unit) || unit == null ||
                unit->r_GlobalId == 0 || unit->r_ControllableForPlayerId != playerId)
                return rallyHook.Trampoline(manager, playerId, category, unitId);
            lock (engineLock)
            {
                int unitGlobal = unchecked((int)unit->r_GlobalId);
                if (category == 0 && unit->r_UnitChimp == eChimps.CHIMP_TYPE_ARCHER)
                {
                    int buildingGlobal = originForUnitGlobal(unitGlobal);
                    // Historical separate-building saves: that building's own training grounds.
                    if (buildingGlobal != 0 && placement != null && placement.IsLiveCustomOrigin(buildingGlobal, playerId))
                    {
                        rallyCounts.TryGetValue(buildingGlobal, out int index);
                        long custom = placement.SelectRecruitRallyTarget(buildingGlobal, playerId, index,
                            () => rallyHook.Trampoline(manager, playerId, category, unitId), out bool bound);
                        if (bound && custom != 0)
                        {
                            int x = Marshal.ReadInt32(manager, 0x31B7D0);
                            int y = Marshal.ReadInt32(manager, 0x31B7D4);
                            log.LogInfo($"Ranger native rally exact: unit={unitId}/{unitGlobal}, barracksGlobal={buildingGlobal}, destination={x},{y}, formationIndex={index}.");
                            try { RallyDestinationSelected?.Invoke(unitGlobal, buildingGlobal, x, y); }
                            catch (Exception error) { log.LogError("Ranger rally observer failed: " + error); }
                        }
                        return custom;
                    }
                }
                // RALLY-01: a registered variant of this carrier is dispatched to ITS flag (or its
                // Barracks' training grounds when it has none), never to the carrier's flag. The
                // selector's category is the carrier's own (Archer 0, Knight 6), verified against
                // the variant so no other category is ever touched.
                NativeVariantRally variantRally = VariantRally;
                UnitVariant variant = variantRally != null && variantRally.Active ? UnitVariants.Classify(unitId) : null;
                if (variant == null || variant.Carrier != unit->r_UnitChimp || variant.RallyCategory != category)
                    return rallyHook.Trampoline(manager, playerId, category, unitId);
                long result = variantRally.SelectWithVariantFlag(variant, playerId,
                    () => rallyHook.Trampoline(manager, playerId, category, unitId));
                if (result != 0)
                {
                    int x = Marshal.ReadInt32(manager, 0x31B7D0);
                    int y = Marshal.ReadInt32(manager, 0x31B7D4);
                    bool flagged = variantRally.TryGetFlag(variant, playerId, out short flagX, out short flagY);
                    int origin = originForUnitGlobal(unitGlobal);
                    log.LogInfo($"VARIANT_RALLY route: variant={variant.Key} unit={unitId}/{unitGlobal} player={playerId} category={category} " +
                        (flagged ? $"flag={flagX},{flagY}" : "flag=none (training grounds)") + $" destination={x},{y}.");
                    if (category == 0)
                    {
                        // The Ranger's exact-destination observers (headless arrival proof) stay fed.
                        try { RallyDestinationSelected?.Invoke(unitGlobal, origin, x, y); }
                        catch (Exception error) { log.LogError("Ranger rally observer failed: " + error); }
                    }
                }
                return result;
            }
        }

        /// <summary>
        /// Queues a selected-barracks request. Each click may request 1, Shift 5 or Ctrl up to 1000.
        /// Do not also invoke GameAction(MakeTroop), which would purchase a second ordinary batch.
        /// </summary>
        public bool RequestRecruitment(int barracksId, int amount = 1)
        {
            if (!initialized || disposed) return false;
            return RequestForPlayer(barracksId, GamePlayerManagerAPI.Instance.GetLocalPlayerId(), amount);
        }

        internal bool RequestAiRecruitment(int barracksId, int playerId, int amount = 1)
        {
            if (!initialized || disposed || playerId == GamePlayerManagerAPI.Instance.GetLocalPlayerId() ||
                AiPlayerAllowed == null || !AiPlayerAllowed(playerId)) return false;
            return RequestForPlayer(barracksId, playerId, amount);
        }

        private bool IsPermittedRecruitingPlayer(int playerId)
        {
            if (playerId < 1 || playerId > 8) return false;
            return playerId == GamePlayerManagerAPI.Instance.GetLocalPlayerId() ||
                (AiPlayerAllowed != null && AiPlayerAllowed(playerId));
        }

        private bool RequestForPlayer(int barracksId, int playerId, int amount)
        {
            if (!initialized || disposed || !RangerModdedUnitSettings.Enabled || amount < 1 || amount > 1000) return false;
            lock (engineLock)
            {
                if (!canMutate() || GameNetworkAPI.IsMultiplayerGame() || !isRangerBarracks(barracksId)) return false;
                if (!GameBuildingManagerAPI.Instance.TryGetBuildingById(barracksId, out GameBuilding* building) ||
                    building == null || building->r_AliveState != AliveState.IsAlive || building->r_GlobalId == 0 ||
                    building->r_BuildingType != eStructs.STRUCT_BARRACKS_STONE) return false;
                if (!IsPermittedRecruitingPlayer(playerId) || building->r_PlayerIdOwner != playerId) return false;
                if (!CanRecruitForPlayer(barracksId, playerId)) return false;
                if (Interlocked.Increment(ref pendingCount) > 64)
                {
                    Interlocked.Decrement(ref pendingCount);
                    return false;
                }
                requests.Enqueue(new Request(barracksId, building->r_GlobalId, playerId, amount));
                return true;
            }
        }

        /// <summary>Exact native availability query with the Ranger's own price and equipment.
        /// queryOnly=1 is the stock UI call and performs no payment or reservation.</summary>
        public bool CanRecruit(int barracksId)
        {
            if (!initialized || disposed) return false;
            return CanRecruitForPlayer(barracksId, GamePlayerManagerAPI.Instance.GetLocalPlayerId());
        }

        internal bool CanRecruitForPlayer(int barracksId, int playerId)
        {
            if (!initialized || disposed || !RangerModdedUnitSettings.Enabled || !MissionAllowsRecruitment()) return false;
            lock (engineLock)
            {
                if (!canMutate() || GameNetworkAPI.IsMultiplayerGame() || !isRangerBarracks(barracksId) ||
                    !GameBuildingManagerAPI.Instance.TryGetBuildingById(barracksId, out GameBuilding* building) ||
                    building == null || building->r_AliveState != AliveState.IsAlive || building->r_GlobalId == 0 ||
                    building->r_BuildingType != eStructs.STRUCT_BARRACKS_STONE) return false;
                if (!IsPermittedRecruitingPlayer(playerId) || building->r_PlayerIdOwner != playerId) return false;
                IntPtr manager = (IntPtr)GameUnitManagerAPI.Instance.GetUnitManager().Pointer;
                return manager != IntPtr.Zero && WithRangerCosts(() =>
                    purchase(manager, (int)eChimps.CHIMP_TYPE_ARCHER, barracksId, playerId, 1)) > 0;
            }
        }

        private static bool MissionAllowsRecruitment()
        {
            // Until custom mission permissions exist, follow the Ranger's Archer carrier's
            // mission restriction. This is independent of Archer price/affordability.
            var available = GameData.Instance?.lastGameState?.troop_types_available;
            return available != null && available.Length > 0 && available[0] > 0;
        }

        // Caller holds the same monitor as native simulation and normal UI queries. The
        // carrier table exists only for this synchronous query/purchase and is restored even
        // when another mod's callback throws. Ordinary Archer prices/equipment stay intact.
        // NativePurchaseGuard marks the call as the mod's own so the AI-06 conversion detour on
        // the same entry point (AiCarrierConversionRuntime) passes it straight through.
        private int WithRangerCosts(Func<int> action)
        {
            var units = GameUnitManagerAPI.Instance;
            const eChimps carrier = eChimps.CHIMP_TYPE_ARCHER;
            int ordinaryGold = units.GetUnitGoldCost(carrier);
            UnitGoodCosts ordinaryGoods = units.GetUnitGoodCosts(carrier);
            try
            {
                units.SetUnitGoldCost(carrier, RangerBalancePolicy.GoldCost);
                units.SetUnitGoodCosts(carrier, RangerBalancePolicy.RecruitmentGoods);
                return NativePurchaseGuard.Run(action);
            }
            finally
            {
                try { units.SetUnitGoodCosts(carrier, ordinaryGoods); }
                finally { units.SetUnitGoldCost(carrier, ordinaryGold); }
            }
        }

        private void OnTick(int tick)
        {
            // The queue is drained only by the native simulation tick. The same game lock also
            // protects UI-thread reads, matching EngineInterface's own synchronization.
            lock (engineLock)
            {
                if (!initialized || disposed) return;
                rallyCounts.Clear();
                if (!canMutate() || GameNetworkAPI.IsMultiplayerGame()) { ClearPending(); return; }
                int processed = 0;
                while (processed++ < 16 && requests.TryDequeue(out Request request))
                {
                    Interlocked.Decrement(ref pendingCount);
                    try { Execute(request, tick); }
                    catch (Exception ex) { log.LogError("Ranger recruitment request failed: " + ex); }
                }
            }
        }

        private void Execute(Request request, int tick)
        {
            if (!RangerModdedUnitSettings.Enabled || !MissionAllowsRecruitment() || !IsPermittedRecruitingPlayer(request.PlayerId)) return;
            if (!isRangerBarracks(request.BuildingId) ||
                !GameBuildingManagerAPI.Instance.TryGetBuildingById(request.BuildingId, out GameBuilding* building) ||
                building == null || building->r_GlobalId != request.BuildingGlobalId ||
                building->r_AliveState != AliveState.IsAlive || building->r_PlayerIdOwner != request.PlayerId ||
                building->r_BuildingType != eStructs.STRUCT_BARRACKS_STONE)
            {
                log.LogInfo("Ranger recruitment cancelled because the requested barracks no longer exists or changed owner.");
                return;
            }
            IntPtr manager = (IntPtr)GameUnitManagerAPI.Instance.GetUnitManager().Pointer;
            if (manager == IntPtr.Zero) return;
            int recruited = 0;
            for (int i = 0; i < request.Amount; i++)
            {
                Scope scope = new Scope(request.PlayerId, Thread.CurrentThread.ManagedThreadId);
                // Capture synchronously while holding the simulation monitor. AI economy and
                // other game ticks cannot make an enqueue-time snapshot look like payment.
                var receipt = new RangerRecruitmentReceipt { PlayerId = request.PlayerId,
                    BuildingId = request.BuildingId, BuildingGlobalId = unchecked((int)request.BuildingGlobalId),
                    ExpectedGold = RangerBalancePolicy.GoldCost,
                    GoldBefore = GamePlayerManagerAPI.Instance.GetPlayerGold(request.PlayerId) };
                UnitGoodCosts requirements = RangerBalancePolicy.RecruitmentGoods;
                foreach (var good in new[] { requirements.cost1, requirements.cost2, requirements.cost3, requirements.cost4 })
                {
                    if (good == eGoods32.STORED_NULL) continue;
                    eGoods key = (eGoods)good;
                    receipt.ExpectedGoods.TryGetValue(key, out int count);
                    receipt.ExpectedGoods[key] = count + 1;
                    receipt.GoodsBefore[key] = GamePlayerManagerAPI.Instance.GetGoodAmount(request.PlayerId, key);
                }
                int unitId;
                activeScope = scope;
                try
                {
                    // Native code checks and spends24gold, onebow, onesword and oneidlepeasant.
                    // Restore the ordinary Archer's exact live tables before exposing the result.
                    unitId = WithRangerCosts(() => purchase(manager, (int)eChimps.CHIMP_TYPE_ARCHER,
                        request.BuildingId, request.PlayerId, 0));
                }
                finally { activeScope = null; }
                if (unitId <= 0) break;
                receipt.GoldAfter = GamePlayerManagerAPI.Instance.GetPlayerGold(request.PlayerId);
                foreach (var good in receipt.ExpectedGoods.Keys)
                    receipt.GoodsAfter[good] = GamePlayerManagerAPI.Instance.GetGoodAmount(request.PlayerId, good);
                if (scope.Count != 1 || scope.UnitId != unitId || scope.GlobalId == 0 ||
                    !GameUnitManagerAPI.Instance.TryGetUnitById(unitId, out GameUnit* unit) ||
                    unit == null || unit->r_GlobalId != scope.GlobalId || unit->r_ControllableForPlayerId != request.PlayerId ||
                    unit->r_TransformIntoUnitOfType != eChimps.CHIMP_TYPE_ARCHER)
                {
                    // Payment has happened, so never delete the user's purchased unit. Leave its
                    // original Archer behavior intact and stop this batch on unexpected evidence.
                    log.LogError($"Ranger reservation identity mismatch after native purchase: returned={unitId}, captured={scope.UnitId}, count={scope.Count}. Paid recruit remains ordinary.");
                    break;
                }
                onReserved(unitId, unchecked((int)scope.GlobalId), request.BuildingId, unchecked((int)request.BuildingGlobalId));
                receipt.UnitId = unitId; receipt.UnitGlobalId = unchecked((int)scope.GlobalId);
                try { RecruitmentReserved?.Invoke(receipt); }
                catch (Exception error) { log.LogError("Ranger recruitment receipt observer failed: " + error); }
                recruited++;
                log.LogInfo($"Ranger reservation exact: tick={tick}, barracks={request.BuildingId}/{request.BuildingGlobalId}, unit={unitId}/{scope.GlobalId}.");
            }
            log.LogInfo($"Ranger recruitment completed: requested={request.Amount}, reserved={recruited}, barracks={request.BuildingId}.");
            // Raised once per completed batch, not per unit, so a hire of several Rangers is one
            // acknowledgement. Presentation only: a throwing subscriber must not affect payment.
            if (recruited > 0)
            {
                try { RecruitmentCompleted?.Invoke(request.BuildingId, recruited); }
                catch (Exception error) { log.LogWarning("Ranger recruitment-completed observer failed: " + error.Message); }
            }
        }

        private void OnTransition(UnitTransitionEventArgs args)
        {
            Scope scope = activeScope;
            if (scope == null || scope.ThreadId != Thread.CurrentThread.ManagedThreadId ||
                args.Phase != EventHookPhase.Pre || args.Source != UnitTransitionSource.EuropeanBarracks ||
                args.PlayerOwnerId != scope.PlayerId || args.NextUnitType != eChimps.CHIMP_TYPE_ARCHER || args.UnitId <= 0) return;
            scope.Count++;
            if (!GameUnitManagerAPI.Instance.TryGetUnitById(args.UnitId, out GameUnit* unit) || unit == null) return;
            scope.UnitId = args.UnitId;
            scope.GlobalId = unit->r_GlobalId;
        }

        public void ClearPending()
        {
            while (requests.TryDequeue(out Request ignored)) Interlocked.Decrement(ref pendingCount);
            rallyCounts.Clear();
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            if (initialized) GameTimeManagerAPI.Instance.OnTick -= OnTick;
            transitionSubscription?.Dispose();
            transitionSubscription = null;
            ClearPending();
            archerStateHook?.Dispose(); archerStateHook = null;
            rallyHook?.Dispose(); rallyHook = null;
            purchase = null;
        }

        private sealed class Scope
        {
            internal readonly int PlayerId, ThreadId;
            internal int Count, UnitId;
            internal uint GlobalId;
            internal Scope(int playerId, int threadId) { PlayerId = playerId; ThreadId = threadId; }
        }

        private sealed class Request
        {
            internal readonly int BuildingId, PlayerId, Amount;
            internal readonly uint BuildingGlobalId;
            internal Request(int buildingId, uint globalId, int playerId, int amount)
            { BuildingId = buildingId; BuildingGlobalId = globalId; PlayerId = playerId; Amount = amount; }
        }
    }
}
