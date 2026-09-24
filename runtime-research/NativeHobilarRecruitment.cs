using BepInEx.Logging;
using R3;
using SHCDESE.API;
using SHCDESE.EventAPI;
using SHCDESE.EventAPI.Units;
using SHCDESE.Interop;
using SHCDESE.Interop.Enums;
using System;
using System.Collections.Concurrent;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Threading;

namespace RangerPrototype
{
    /// <summary>
    /// Opt-in Knight-carrier purchase route for sh2:hobilar, used by the Plugin's Hobilar UI
    /// and headless fixture. It reuses the audited native European Barracks purchase function,
    /// without detouring it or changing Ranger recruitment.
    /// </summary>
    internal sealed unsafe class NativeHobilarRecruitment : IDisposable
    {
        // Same installed CrusaderDE.dll function fingerprint as NativeRangerRecruitment.
        private const int PurchaseRva = 0x190CA0;
        private const int PurchaseLength = 0x3AA;
        private const string PurchaseSha256 = "8f397249e08a12338327322581cc17f0b9fe6507a426d2b2a29079a102471c6b";
        private static readonly byte[] Prologue = {
            0x89,0x54,0x24,0x10,0x53,0x55,0x41,0x54,0x41,0x55,0x41,0x56,0x41,0x57,0x48,0x83,0xEC,0x38,0x4C,0x8D,0x1D
        };
        // UNIT-05f: spear + leather armour only. Slot four is STORED_NULL (0), not
        // _SE_REQUIRE_HORSE (-1): in RVA 0x190CA0 only `cost4 == -1` runs the unused-horse gate
        // (FUN_1800ccf30 recount, then DAT_18379d022[player] < 1 -> failure reason 2) and the
        // Stables slot link FUN_1800d4040 (RVA 0xD4040), which fills a stable slot, increments
        // that stable's in-use byte (DAT_1864cceb3) and is written back to the unit's link
        // fields (+0xA2E/+0xA38 in the unit array = SE GameUnit r_LinkedStableBuildingId 0x3D2 /
        // r_LinkedStableGlobalId 0x3DC). Goods with id 0 are skipped by the `0 < good` stockpile
        // checks. Source: runtime-research/native-decomp-190ca0.txt and the baseline export.
        internal static readonly UnitGoodCosts HobilarGoods = new UnitGoodCosts(
            eGoods32.STORED_SPEARS, eGoods32.STORED_LEATHER_ARMOUR,
            eGoods32.STORED_NULL, eGoods32.STORED_NULL);
        private static readonly System.Collections.Generic.Dictionary<int, int> ExpectedStockpile =
            HobilarRecruitmentContract.StockpileRequirements(
                (int)HobilarGoods.cost1, (int)HobilarGoods.cost2,
                (int)HobilarGoods.cost3, (int)HobilarGoods.cost4);

        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate int PurchaseDelegate(IntPtr unitManager, int troopType,
            int unusedBuildingId, int playerId, int queryOnly);

        private readonly ManualLogSource log;
        private readonly VariantIdentities identities;
        private readonly Func<int, bool> isBarracks;
        private readonly Func<bool> canMutate;
        private readonly Func<int> goldCost;
        private readonly object engineLock;
        private readonly ConcurrentQueue<Request> requests = new ConcurrentQueue<Request>();
        private PurchaseDelegate purchase;
        private IDisposable transitionSubscription;
        private Scope activeScope;
        private int pendingCount;
        private bool initialized, disposed;

        /// <summary>Raised only after one exact paid Knight reservation is tagged by global ID.</summary>
        internal event Action<HobilarRecruitmentReceipt> RecruitmentReserved;
        /// <summary>
        /// UNIT-05q. (buildingId, reservedCount) once per completed batch, like the Ranger's
        /// NativeRangerRecruitment.RecruitmentCompleted. Presentation only (tic + hire voice).
        /// </summary>
        internal event Action<int, int> RecruitmentCompleted;

        internal NativeHobilarRecruitment(ManualLogSource log, VariantIdentities identities,
            Func<int, bool> isBarracks, Func<bool> canMutate, Func<int> goldCost = null)
        {
            this.log = log ?? throw new ArgumentNullException(nameof(log));
            this.identities = identities ?? throw new ArgumentNullException(nameof(identities));
            this.isBarracks = isBarracks ?? throw new ArgumentNullException(nameof(isBarracks));
            this.canMutate = canMutate ?? throw new ArgumentNullException(nameof(canMutate));
            this.goldCost = goldCost ?? (() => HobilarRecruitmentContract.GoldCost);
            engineLock = typeof(global::EngineInterface)
                .GetField("threadLock", BindingFlags.Static | BindingFlags.NonPublic)?.GetValue(null)
                ?? throw new MissingFieldException("EngineInterface.threadLock");
        }

        /// <summary>Call only with the original mapped image supplied by SE LibraryLoaded.</summary>
        internal void Initialize(IntPtr libraryHandle, ReadOnlySpan<byte> originalMappedImage)
        {
            if (disposed) throw new ObjectDisposedException(nameof(NativeHobilarRecruitment));
            if (initialized) return;
            if (libraryHandle == IntPtr.Zero || originalMappedImage.Length < PurchaseRva + PurchaseLength)
                throw new InvalidOperationException("Native Hobilar purchase: invalid module image.");
            byte[] function = originalMappedImage.Slice(PurchaseRva, PurchaseLength).ToArray();
            string hash;
            using (SHA256 sha = SHA256.Create())
                hash = BitConverter.ToString(sha.ComputeHash(function)).Replace("-", "").ToLowerInvariant();
            if (!string.Equals(hash, PurchaseSha256, StringComparison.Ordinal))
                throw new InvalidOperationException("Native Hobilar purchase unavailable for this game binary; audited function fingerprint differs: " + hash);
            byte[] live = new byte[Prologue.Length];
            Marshal.Copy(IntPtr.Add(libraryHandle, PurchaseRva), live, 0, live.Length);
            for (int i = 0; i < live.Length; i++)
                if (live[i] != Prologue[i])
                    throw new InvalidOperationException("Native Hobilar purchase entry point was changed by another hook.");

            purchase = Marshal.GetDelegateForFunctionPointer<PurchaseDelegate>(IntPtr.Add(libraryHandle, PurchaseRva));
            transitionSubscription = UnitR3EventHooks.OnUnitTransition.Observable.Subscribe(OnTransition);
            GameTimeManagerAPI.Instance.OnTick += OnTick;
            initialized = true;
            log.LogInfo("Native Hobilar purchase resolved against audited European Barracks function.");
        }

        internal bool RequestRecruitment(int barracksId, int amount = 1)
        {
            if (!initialized || disposed || amount < 1 || amount > 1000) return false;
            int playerId = GamePlayerManagerAPI.Instance.GetLocalPlayerId();
            lock (engineLock)
            {
                if (!CanRecruitForPlayer(barracksId, playerId, out uint buildingGlobalId)) return false;
                if (Interlocked.Increment(ref pendingCount) > 64)
                {
                    Interlocked.Decrement(ref pendingCount);
                    return false;
                }
                requests.Enqueue(new Request(barracksId, buildingGlobalId, playerId, amount));
                return true;
            }
        }

        internal bool CanRecruit(int barracksId)
        {
            if (!initialized || disposed) return false;
            int playerId = GamePlayerManagerAPI.Instance.GetLocalPlayerId();
            lock (engineLock) return CanRecruitForPlayer(barracksId, playerId, out _);
        }

        // Called only by the batch audit after CanRecruit returns false, under the same
        // engine monitor. Native result fields are meaningful only if every wrapper gate passed.
        internal string DescribeAvailabilityFailure(int barracksId)
        {
            lock (engineLock)
            {
                var players = GamePlayerManagerAPI.Instance;
                int playerId = players.GetLocalPlayerId();
                byte[] available = GameData.Instance?.lastGameState?.troop_types_available;
                int knightPermission = available != null && available.Length > 6 ? available[6] : -1;
                bool mutable = canMutate();
                bool multiplayer = GameNetworkAPI.IsMultiplayerGame();
                bool routeBarracks = isBarracks(barracksId);
                bool validPlayer = playerId >= 1 && playerId <= 8;
                bool foundBuilding = GameBuildingManagerAPI.Instance.TryGetBuildingById(
                    barracksId, out GameBuilding* building) && building != null;
                bool eligibleBuilding = foundBuilding &&
                    building->r_AliveState == AliveState.IsAlive &&
                    building->r_BuildingType == eStructs.STRUCT_BARRACKS_STONE &&
                    building->r_PlayerIdOwner == playerId &&
                    building->r_GlobalId > 0 && building->r_GlobalId <= int.MaxValue;
                int cost = goldCost();
                GameUnitManager* manager = GameUnitManagerAPI.Instance.GetUnitManager().Pointer;
                bool nativeQueried = initialized && !disposed && mutable && !multiplayer &&
                    knightPermission > 0 && routeBarracks && validPlayer && eligibleBuilding &&
                    cost >= 0 && manager != null;
                int gold = validPlayer ? players.GetPlayerGold(playerId) : -1;
                int spears = validPlayer ? players.GetGoodAmount(playerId, eGoods.STORED_SPEARS) : -1;
                int leather = validPlayer ? players.GetGoodAmount(playerId, eGoods.STORED_LEATHER_ARMOUR) : -1;
                GamePlayerResources* resources = null;
                bool hasResources = validPlayer && players.TryGetPlayerResourcesById(
                    playerId, out resources) && resources != null;
                int readyPeasants = hasResources ? (int)resources->r_ReadyPeasants : -1;
                int unusedHorses = hasResources ? resources->r_UnusedHorsesTotal : -1;
                string buildingState = foundBuilding
                    ? "type=" + (int)building->r_BuildingType + ",alive=" + (int)building->r_AliveState +
                        ",owner=" + building->r_PlayerIdOwner + ",global=" + building->r_GlobalId
                    : "missing";
                return "gates initialized=" + initialized + ",disposed=" + disposed +
                    ",canMutate=" + mutable + ",multiplayer=" + multiplayer +
                    ",KnightPermission=" + knightPermission + ",routeBarracks=" + routeBarracks +
                    ",player=" + playerId + ",barracks=" + barracksId + "(" + buildingState + ")" +
                    ",cost=" + cost + ",manager=" + (manager != null) +
                    "; resources gold=" + gold + ",spears=" + spears + ",leather=" + leather +
                    ",readyPeasants=" + readyPeasants + ",unusedHorses=" + unusedHorses +
                    "; nativeQueryReached=" + nativeQueried +
                    ",nativeReason=" + (nativeQueried ? manager->r_RecruitmentResultFailureReason : -1) +
                    ",nativeMissingGood=" + (nativeQueried ? manager->r_RecruitmentResultMissingGoodId : -1) + ".";
            }
        }

        private bool CanRecruitForPlayer(int barracksId, int playerId, out uint buildingGlobalId)
        {
            buildingGlobalId = 0;
            if (!initialized || disposed || !canMutate() || GameNetworkAPI.IsMultiplayerGame() ||
                !MissionAllowsKnight() || !isBarracks(barracksId) || playerId < 1 || playerId > 8 ||
                playerId != GamePlayerManagerAPI.Instance.GetLocalPlayerId() ||
                !GameBuildingManagerAPI.Instance.TryGetBuildingById(barracksId, out GameBuilding* building) ||
                building == null || building->r_AliveState != AliveState.IsAlive ||
                building->r_BuildingType != eStructs.STRUCT_BARRACKS_STONE ||
                building->r_PlayerIdOwner != playerId || building->r_GlobalId == 0 ||
                building->r_GlobalId > int.MaxValue) return false;
            int cost = goldCost();
            if (cost < 0) return false;
            IntPtr manager = (IntPtr)GameUnitManagerAPI.Instance.GetUnitManager().Pointer;
            if (manager == IntPtr.Zero) return false;
            buildingGlobalId = building->r_GlobalId;
            bool allowed = WithKnightCosts(cost, () => purchase(manager, (int)eChimps.CHIMP_TYPE_KNIGHT,
                barracksId, playerId, 1)) > 0;
            RecordNativeAvailability(allowed, (GameUnitManager*)manager);
            return allowed;
        }

        // UNIT-05f diagnosis: a disabled Hobilar card previously left no log line at all.
        // Log the native refusal once per distinct reason. RVA 0x190CA0 writes the reason to
        // the unit manager's result field: 1 = gold, 2 = a missing good (id in the next field)
        // or, only with a -1 horse marker, no unused horse; 3 = no free peasant.
        private string lastNativeRefusal;

        private void RecordNativeAvailability(bool allowed, GameUnitManager* manager)
        {
            string refusal = allowed || manager == null ? null :
                "reason=" + manager->r_RecruitmentResultFailureReason +
                " missingGood=" + manager->r_RecruitmentResultMissingGoodId;
            if (refusal == lastNativeRefusal) return;
            lastNativeRefusal = refusal;
            if (refusal != null)
                log.LogInfo("Hobilar recruit query refused by native purchase: " + refusal +
                    " (1=gold, 2=goods, 3=no free peasant).");
            else
                log.LogInfo("Hobilar recruit query accepted by native purchase (stable-free costs).");
        }

        private static bool MissionAllowsKnight()
        {
            // European Barracks mission permissions are Archer..Knight (indices 0..6).
            var available = GameData.Instance?.lastGameState?.troop_types_available;
            return available != null && available.Length > 6 && available[6] > 0;
        }

        private int WithKnightCosts(int customGold, Func<int> action)
        {
            // Caller owns EngineInterface.threadLock. Both the native query and payment are
            // synchronous; ordinary Knights get their live gold/goods table back in finally.
            var units = GameUnitManagerAPI.Instance;
            const eChimps knight = eChimps.CHIMP_TYPE_KNIGHT;
            // NativePurchaseGuard: the mod's own call, so the AI-09 conversion detour on the same
            // entry point (AiCarrierConversionRuntime) passes it straight through.
            return HobilarRecruitmentContract.WithTemporaryCosts(
                () => units.GetUnitGoldCost(knight), value => units.SetUnitGoldCost(knight, value),
                () => units.GetUnitGoodCosts(knight), value => units.SetUnitGoodCosts(knight, value),
                customGold, HobilarGoods, () => NativePurchaseGuard.Run(action));
        }

        private void OnTick(int tick)
        {
            lock (engineLock)
            {
                if (!initialized || disposed) return;
                if (!canMutate() || GameNetworkAPI.IsMultiplayerGame()) { ClearPending(); return; }
                int processed = 0;
                while (processed++ < 16 && requests.TryDequeue(out Request request))
                {
                    Interlocked.Decrement(ref pendingCount);
                    try { Execute(request, tick); }
                    catch (Exception error) { log.LogError("Hobilar recruitment request failed: " + error); }
                }
            }
        }

        private void Execute(Request request, int tick)
        {
            if (!MissionAllowsKnight() || request.PlayerId != GamePlayerManagerAPI.Instance.GetLocalPlayerId() ||
                !isBarracks(request.BuildingId) ||
                !GameBuildingManagerAPI.Instance.TryGetBuildingById(request.BuildingId, out GameBuilding* building) ||
                building == null || building->r_AliveState != AliveState.IsAlive ||
                building->r_BuildingType != eStructs.STRUCT_BARRACKS_STONE ||
                building->r_PlayerIdOwner != request.PlayerId ||
                building->r_GlobalId != request.BuildingGlobalId) return;
            int customGold = goldCost();
            if (customGold < 0) return;
            IntPtr manager = (IntPtr)GameUnitManagerAPI.Instance.GetUnitManager().Pointer;
            if (manager == IntPtr.Zero) return;
            int recruited = 0;
            try { recruited = ExecutePurchases(request, tick, customGold, manager); }
            finally
            {
                // Raised once per batch, not per unit, and only when at least one exact Hobilar was
                // tagged. A throwing subscriber must not affect payment or identity.
                if (recruited > 0)
                {
                    try { RecruitmentCompleted?.Invoke(request.BuildingId, recruited); }
                    catch (Exception error) { log.LogWarning("Hobilar recruitment-completed observer failed: " + error.Message); }
                }
            }
        }

        private int ExecutePurchases(Request request, int tick, int customGold, IntPtr manager)
        {
            int recruited = 0;
            for (int i = 0; i < request.Amount; i++)
            {
                var receipt = new HobilarRecruitmentReceipt {
                    PlayerId = request.PlayerId, BuildingId = request.BuildingId,
                    BuildingGlobalId = unchecked((int)request.BuildingGlobalId),
                    ExpectedGold = customGold,
                    GoldBefore = GamePlayerManagerAPI.Instance.GetPlayerGold(request.PlayerId),
                    UnusedHorsesBefore = ReadUnusedHorses(request.PlayerId)
                };
                RecordStockpileBefore(receipt);
                var scope = new Scope(request.PlayerId, Thread.CurrentThread.ManagedThreadId);
                int unitId;
                activeScope = scope;
                try
                {
                    unitId = WithKnightCosts(customGold, () => purchase(manager,
                        (int)eChimps.CHIMP_TYPE_KNIGHT, request.BuildingId, request.PlayerId, 0));
                }
                finally { activeScope = null; }
                if (unitId <= 0) break;
                receipt.GoldAfter = GamePlayerManagerAPI.Instance.GetPlayerGold(request.PlayerId);
                receipt.UnusedHorsesAfter = ReadUnusedHorses(request.PlayerId);
                RecordStockpileAfter(receipt);

                bool found = GameUnitManagerAPI.Instance.TryGetUnitById(unitId, out GameUnit* unit) && unit != null;
                if (found)
                {
                    receipt.LinkedStableBuildingIdAtReservation = unit->r_LinkedStableBuildingId;
                    receipt.LinkedStableGlobalIdAtReservation = unchecked((int)unit->r_LinkedStableGlobalId);
                }
                if (!found ||
                    !HobilarRecruitmentContract.IsExactReservation(unitId, scope.Count, scope.UnitId,
                        scope.GlobalId, unit->r_GlobalId,
                        request.PlayerId, unit->r_ControllableForPlayerId,
                        unit->r_TransformIntoUnitOfType == eChimps.CHIMP_TYPE_KNIGHT) ||
                    !receipt.GoldAndStockpilePaidExactly || !receipt.NoHorseOrStableLink)
                {
                    // The native purchase may already have charged the player. Never remove or
                    // retype the purchased unit on a failed proof; leave it an ordinary Knight.
                    log.LogError($"Hobilar reservation proof failed after native purchase: returned={unitId}, captured={scope.UnitId}/{scope.GlobalId}, transitions={scope.Count}, stockpilePaid={receipt.GoldAndStockpilePaidExactly}, stableFree={receipt.NoHorseOrStableLink}. Paid recruit remains ordinary.");
                    break;
                }

                receipt.UnitId = unitId;
                receipt.UnitGlobalId = unchecked((int)scope.GlobalId);
                try { identities.AddUnit(receipt.UnitGlobalId, VariantIdentities.HobilarKey, receipt.BuildingGlobalId, receipt.PlayerId); }
                catch (Exception error)
                {
                    log.LogError("Hobilar typed identity could not be stored after paid purchase; recruit remains ordinary: " + error);
                    break;
                }
                recruited++;
                try { RecruitmentReserved?.Invoke(receipt); }
                catch (Exception error) { log.LogWarning("Hobilar receipt observer failed: " + error.Message); }
                log.LogInfo($"Hobilar reservation exact: tick={tick}, barracks={request.BuildingId}/{request.BuildingGlobalId}, unit={unitId}/{scope.GlobalId}, unusedHorses={receipt.UnusedHorsesBefore}->{receipt.UnusedHorsesAfter}, stableAtReservation={receipt.LinkedStableBuildingIdAtReservation}/{receipt.LinkedStableGlobalIdAtReservation}.");
            }
            return recruited;
        }

        private static int ReadUnusedHorses(int playerId)
        {
            return GamePlayerManagerAPI.Instance.TryGetPlayerResourcesById(playerId, out GamePlayerResources* resources) &&
                resources != null ? resources->r_UnusedHorsesTotal : -1;
        }

        private static void RecordStockpileBefore(HobilarRecruitmentReceipt receipt)
        {
            // Spear and leather only; the stable-free Hobilar carries no horse marker.
            foreach (var requirement in ExpectedStockpile)
            {
                receipt.ExpectedStockpile[requirement.Key] = requirement.Value;
                receipt.StockpileBefore[requirement.Key] = GamePlayerManagerAPI.Instance.GetGoodAmount(
                    receipt.PlayerId, (eGoods)requirement.Key);
            }
        }

        private static void RecordStockpileAfter(HobilarRecruitmentReceipt receipt)
        {
            foreach (int key in receipt.ExpectedStockpile.Keys)
                receipt.StockpileAfter[key] = GamePlayerManagerAPI.Instance.GetGoodAmount(receipt.PlayerId, (eGoods)key);
        }

        private void OnTransition(UnitTransitionEventArgs args)
        {
            Scope scope = activeScope;
            if (scope == null || scope.ThreadId != Thread.CurrentThread.ManagedThreadId ||
                args.Phase != EventHookPhase.Pre || args.Source != UnitTransitionSource.EuropeanBarracks ||
                args.PlayerOwnerId != scope.PlayerId || args.NextUnitType != eChimps.CHIMP_TYPE_KNIGHT ||
                args.UnitId <= 0) return;
            scope.Count++;
            if (!GameUnitManagerAPI.Instance.TryGetUnitById(args.UnitId, out GameUnit* unit) || unit == null) return;
            scope.UnitId = args.UnitId;
            scope.GlobalId = unit->r_GlobalId;
        }

        internal void ClearPending()
        {
            while (requests.TryDequeue(out Request ignored)) Interlocked.Decrement(ref pendingCount);
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            if (initialized) GameTimeManagerAPI.Instance.OnTick -= OnTick;
            transitionSubscription?.Dispose();
            transitionSubscription = null;
            ClearPending();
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
