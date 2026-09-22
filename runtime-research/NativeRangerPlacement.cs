using BepInEx.Logging;
using PolyHook2.Managed;
using R3;
using SHCDESE.API;
using SHCDESE.EventAPI;
using SHCDESE.EventAPI.Buildings;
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
    /// <summary>
    /// Places a paid stone-barracks variant on a simulation tick and identifies only the building
    /// created within that exact native call. Singleplayer only; this is not a network command.
    /// </summary>
    public sealed unsafe class NativeRangerPlacement : IDisposable
    {
        private const int BarracksScale = 5;
        private readonly ManualLogSource log;
        private readonly Func<bool> canMutate;
        private readonly Func<bool> canEdit;
        private readonly Func<int, bool> isRangerBarracks;
        private readonly Func<int, bool> hasLegacyBuildingIdentity;
        private readonly Action<int, int> onPlaced;
        private readonly ConcurrentQueue<Request> requests = new ConcurrentQueue<Request>();
        private readonly object engineLock;
        private IDisposable spawnSubscription;
        private Scope activeScope;
        private bool initialized, disposed;
        private int pendingCount;

        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate void RegisterDelegate(IntPtr playerManager, int buildingId, int playerId, int category);
        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate int FindDelegate(IntPtr buildingManager, int playerId, int structure);
        [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
        private delegate void FormationsDelegate(IntPtr buildingManager, int playerId);
        private X64ManagedFunctionDetour<RegisterDelegate> registrationHook;
        private X64ManagedFunctionDetour<FindDelegate> finderHook;
        private X64ManagedFunctionDetour<FormationsDelegate> formationsHook;
        // Retain callbacks explicitly for the entire native hook lifetime. A function pointer
        // alone cannot keep a reverse-P/Invoke delegate alive through Unity's asset-unload GC.
        private RegisterDelegate registrationCallback;
        private FindDelegate finderCallback;
        private FormationsDelegate formationsCallback;
        private bool registrationTraced, finderTraced, formationsTraced;
        private IntPtr libraryModule;

        /// <param name="onPlaced">Receives the exact native building ID and global ID, on the
        /// simulation thread after paid, validated placement. Persist this identity immediately.</param>
        public NativeRangerPlacement(ManualLogSource log, Func<bool> canMutate, Action<int, int> onPlaced,
            Func<bool> canEdit = null, Func<int, bool> isRangerBarracks = null,
            Func<int, bool> hasLegacyBuildingIdentity = null)
        {
            this.log = log ?? throw new ArgumentNullException(nameof(log));
            this.canMutate = canMutate ?? throw new ArgumentNullException(nameof(canMutate));
            this.canEdit = canEdit ?? (() => false);
            this.isRangerBarracks = isRangerBarracks ?? throw new ArgumentNullException(nameof(isRangerBarracks));
            this.hasLegacyBuildingIdentity = hasLegacyBuildingIdentity;
            this.onPlaced = onPlaced ?? throw new ArgumentNullException(nameof(onPlaced));
            engineLock = typeof(global::EngineInterface).GetField("threadLock", BindingFlags.Static | BindingFlags.NonPublic)?.GetValue(null)
                ?? throw new MissingFieldException("EngineInterface.threadLock");
        }

        /// <summary>Call after the Script Extender's native library has initialized.</summary>
        public void Initialize(IntPtr libraryHandle, ReadOnlySpan<byte> originalMappedImage)
        {
            if (disposed) throw new ObjectDisposedException(nameof(NativeRangerPlacement));
            if (initialized) return;
            if (BuildingScales.ScaleByMapper[eMappers.MAPPER_BARRACKS_STONE] != BarracksScale)
                throw new InvalidOperationException("The installed barracks footprint differs from the audited placement layout.");
            // Ordinary European barracks are a native singleton. Registration bulldozes the old
            // building; rebuilding formations also scans every stone barracks' training grounds.
            // All three entry points must match before any hook or placement is enabled.
            VerifyEntry(libraryHandle, originalMappedImage, 0xD0630,
                "b8ba99a9aacc090ffff0ab607f1bd3dd160fa62b88deb7703c82533c404c7eb8");
            VerifyEntry(libraryHandle, originalMappedImage, 0xBD320,
                "250135dcccfc401a9a33a62eda7206c08e8656c9d25b0ede77468e56a30fb9e8");
            VerifyEntry(libraryHandle, originalMappedImage, 0xC0880,
                "74d86ba6c9838dfb2fc1e7fda6433f0c8ba7f28a33661ad93f5d223fe432091c");
            try
            {
                ulong imageBase = unchecked((ulong)libraryHandle.ToInt64());
                registrationCallback = RegisterBuilding;
                finderCallback = FindOrdinaryBuilding;
                formationsCallback = RebuildOrdinaryFormations;
                registrationHook = new X64ManagedFunctionDetour<RegisterDelegate>(imageBase + 0xD0630, registrationCallback, true);
                finderHook = new X64ManagedFunctionDetour<FindDelegate>(imageBase + 0xBD320, finderCallback, true);
                formationsHook = new X64ManagedFunctionDetour<FormationsDelegate>(imageBase + 0xC0880, formationsCallback, true);
                if (!registrationHook.IsHooked() || !finderHook.IsHooked() || !formationsHook.IsHooked())
                    throw new InvalidOperationException("Native barracks isolation hooks did not activate.");
                if (registrationHook.Trampoline == null || finderHook.Trampoline == null || formationsHook.Trampoline == null)
                    throw new InvalidOperationException("Native barracks isolation trampoline unavailable.");
                libraryModule = libraryHandle;
                spawnSubscription = BuildingR3EventHooks.OnBuildingSpawn.Observable.Subscribe(OnSpawn);
                GameTimeManagerAPI.Instance.OnTick += OnTick;
                initialized = true;
                log.LogInfo("Native Ranger barracks placement ready: exact spawn capture and ordinary barracks registry/formation isolation.");
            }
            catch
            {
                formationsHook?.Dispose(); formationsHook = null;
                finderHook?.Dispose(); finderHook = null;
                registrationHook?.Dispose(); registrationHook = null;
                throw;
            }
        }

        private static void VerifyEntry(IntPtr module, ReadOnlySpan<byte> image, int rva, string expected)
        {
            if (module == IntPtr.Zero || image.Length < rva + 256)
                throw new InvalidOperationException("Native barracks isolation: invalid module image.");
            byte[] audited = image.Slice(rva, 256).ToArray();
            string hash;
            using (SHA256 sha = SHA256.Create())
                hash = BitConverter.ToString(sha.ComputeHash(audited)).Replace("-", "").ToLowerInvariant();
            if (hash != expected)
                throw new InvalidOperationException($"Native barracks isolation fingerprint differs at RVA 0x{rva:X}: {hash}.");
            byte[] live = new byte[16];
            Marshal.Copy(IntPtr.Add(module, rva), live, 0, live.Length);
            for (int i = 0; i < live.Length; i++)
                if (live[i] != audited[i])
                    throw new InvalidOperationException($"Native barracks isolation entry RVA 0x{rva:X} was changed by another hook.");
        }

        /// <summary>Read-only audited native European Barracks registry, for acceptance checks.</summary>
        public int GetOrdinaryBarracksId(int playerId)
        {
            if (!initialized || disposed || playerId < 1 || playerId > 8) return 0;
            lock (engineLock)
                return Marshal.ReadInt32(IntPtr.Add(libraryModule, 0x379AF2C + playerId * 0x583C));
        }

        internal bool IsRegisteredOrdinaryOrigin(int buildingGlobalId, int playerId)
        {
            if (!initialized || disposed || buildingGlobalId <= 0 || playerId < 1 || playerId > 8) return false;
            lock (engineLock)
            {
                int id = GetOrdinaryBarracksId(playerId);
                return id > 0 && GameBuildingManagerAPI.Instance.TryGetBuildingById(id, out GameBuilding* building)
                    && building != null && building->r_GlobalId == unchecked((uint)buildingGlobalId)
                    && building->r_AliveState == AliveState.IsAlive && building->r_PlayerIdOwner == playerId
                    && building->r_BuildingType == eStructs.STRUCT_BARRACKS_STONE && !IsCustom(id);
            }
        }

        internal bool IsLiveCustomOrigin(int buildingGlobalId, int playerId)
        {
            if (!initialized || disposed || buildingGlobalId <= 0 || playerId < 1 || playerId > 8 ||
                (hasLegacyBuildingIdentity != null && !hasLegacyBuildingIdentity(buildingGlobalId))) return false;
            lock (engineLock)
            {
                var buildings = GameBuildingManagerAPI.Instance.GetBuildingsAsSpan();
                for (int index = 0; index < buildings.Length; index++)
                    if (buildings[index].r_GlobalId == unchecked((uint)buildingGlobalId))
                        return buildings[index].r_AliveState == AliveState.IsAlive && buildings[index].r_PlayerIdOwner == playerId &&
                            buildings[index].r_BuildingType == eStructs.STRUCT_BARRACKS_STONE && IsCustom(index + 1);
                return false;
            }
        }

        private void RegisterBuilding(IntPtr manager, int buildingId, int playerId, int category)
        {
            if (!registrationTraced) { registrationTraced = true; log.LogInfo($"Ranger native register first call: building={buildingId}, player={playerId}, category={category}."); }
            Scope scope = activeScope;
            // At this point the building spawn has written its exact owner, global ID and type;
            // its public post-spawn event has not run yet. Only this scoped native create is exempt.
            if (category == 5 && scope != null && scope.ThreadId == Thread.CurrentThread.ManagedThreadId &&
                playerId == scope.Request.PlayerId &&
                GameBuildingManagerAPI.Instance.TryGetBuildingById(buildingId, out GameBuilding* building) &&
                building != null && building->r_BuildingType == eStructs.STRUCT_BARRACKS_STONE &&
                building->r_PlayerIdOwner == playerId && building->r_GlobalId != 0 &&
                building->r_TilePositionXBegin == scope.Request.X && building->r_TilePositionYBegin == scope.Request.Y)
            {
                scope.IsolatedBuildingId = buildingId;
                return;
            }
            registrationHook.Trampoline(manager, buildingId, playerId, category);
        }

        private bool IsCustom(int id)
        {
            Scope scope = activeScope;
            return (scope != null && scope.ThreadId == Thread.CurrentThread.ManagedThreadId && scope.IsolatedBuildingId == id)
                || isRangerBarracks(id);
        }

        private int FindOrdinaryBuilding(IntPtr manager, int playerId, int structure)
        {
            if (!finderTraced) { finderTraced = true; log.LogInfo($"Ranger native finder first call: player={playerId}, structure={structure}."); }
            if (GameNetworkAPI.IsMultiplayerGame() || structure != (int)eStructs.STRUCT_BARRACKS_STONE)
                return finderHook.Trampoline(manager, playerId, structure);
            // Exact equivalent of the audited native first-alive-building scan, with the
            // additional identity exclusion. The native manager bounds its 4,000 slots at +0x50.
            int upper = Math.Min(4000, Marshal.ReadInt32(manager, 0x50));
            for (int id = 1; id < upper; id++)
                if (GameBuildingManagerAPI.Instance.TryGetBuildingById(id, out GameBuilding* building) &&
                    building != null && building->r_AliveState != (AliveState)0 && building->r_AliveState != (AliveState)3 &&
                    building->r_PlayerIdOwner == playerId && building->r_BuildingType == eStructs.STRUCT_BARRACKS_STONE &&
                    !IsCustom(id)) return id;
            return 0;
        }

        private void RebuildOrdinaryFormations(IntPtr manager, int playerId)
        {
            if (!formationsTraced) { formationsTraced = true; log.LogInfo($"Ranger native formations first call: player={playerId}."); }
            if (GameNetworkAPI.IsMultiplayerGame())
            { formationsHook.Trampoline(manager, playerId); return; }
            // The audited formation builder tests the main parent's struct type before adding
            // its three training grounds. It performs no simulation while scanning. Mask only
            // known custom parents for this synchronous calculation, then restore in finally.
            // EngineInterface holds this same monitor during game ticks and editor actions.
            lock (engineLock)
            {
                List<IntPtr> hidden = new List<IntPtr>();
                try
                {
                    int upper = Math.Min(4000, Marshal.ReadInt32(manager, 0x50));
                    for (int id = 1; id < upper; id++)
                        if (GameBuildingManagerAPI.Instance.TryGetBuildingById(id, out GameBuilding* building) &&
                            building != null && building->r_PlayerIdOwner == playerId &&
                            building->r_BuildingType == eStructs.STRUCT_BARRACKS_STONE && IsCustom(id))
                        {
                            hidden.Add((IntPtr)building);
                            building->r_BuildingType = eStructs.STRUCT_NULL;
                        }
                    formationsHook.Trampoline(manager, playerId);
                }
                finally
                {
                    foreach (IntPtr address in hidden)
                        ((GameBuilding*)address)->r_BuildingType = eStructs.STRUCT_BARRACKS_STONE;
                }
            }
        }

        /// <summary>
        /// Runs the native European rally selector with the formation generated from this exact
        /// custom Barracks, restoring all player-wide ordinary state before returning. No unit
        /// position or path fields are written here; the Archer FSM consumes the native result.
        /// </summary>
        internal long SelectRecruitRallyTarget(int buildingGlobalId, int playerId, int formationIndex,
            Func<long> nativeSelector, out bool boundToRequestedBuilding)
        {
            boundToRequestedBuilding = false;
            if (!initialized || disposed || buildingGlobalId == 0 || playerId < 1 || playerId > 8 ||
                GameNetworkAPI.IsMultiplayerGame()) return nativeSelector();
            lock (engineLock)
            {
                if (IsRegisteredOrdinaryOrigin(buildingGlobalId, playerId))
                {
                    // Keep the native player-selected Archer rally point and formation list.
                    boundToRequestedBuilding = true;
                    return nativeSelector();
                }
                IntPtr manager = (IntPtr)GameBuildingManagerAPI.Instance.GetBuildingManager().Pointer;
                int upper = Math.Min(4000, Marshal.ReadInt32(manager, 0x50));
                int selectedId = 0;
                for (int id = 1; id < upper; id++)
                    if (GameBuildingManagerAPI.Instance.TryGetBuildingById(id, out GameBuilding* building) &&
                        building != null && building->r_GlobalId == unchecked((uint)buildingGlobalId) &&
                        building->r_AliveState == AliveState.IsAlive && building->r_PlayerIdOwner == playerId &&
                        building->r_BuildingType == eStructs.STRUCT_BARRACKS_STONE && IsCustom(id))
                    { selectedId = id; break; }
                if (selectedId == 0) return nativeSelector();

                // Exact globals referenced by audited C0880 and BED20 in this game binary.
                int playerOffset = checked(playerId * 0x583C);
                IntPtr registry = IntPtr.Add(libraryModule, 0x379AF2C + playerOffset);
                IntPtr formations = IntPtr.Add(libraryModule, 0x379B328 + playerOffset);
                IntPtr archerRally = IntPtr.Add(libraryModule, 0x379D0B0 + playerOffset);
                IntPtr archerCount = IntPtr.Add(libraryModule, 0x379F5FC + playerOffset);
                int oldRegistry = Marshal.ReadInt32(registry);
                int oldRally = Marshal.ReadInt32(archerRally);
                int oldCount = Marshal.ReadInt32(archerCount);
                byte[] oldFormations = new byte[0x6C4]; // six 72-coordinate lists plus entry count
                Marshal.Copy(formations, oldFormations, 0, oldFormations.Length);
                List<IntPtr> hidden = new List<IntPtr>();
                try
                {
                    for (int id = 1; id < upper; id++)
                        if (id != selectedId && GameBuildingManagerAPI.Instance.TryGetBuildingById(id, out GameBuilding* building) &&
                            building != null && building->r_PlayerIdOwner == playerId &&
                            building->r_BuildingType == eStructs.STRUCT_BARRACKS_STONE)
                        {
                            hidden.Add((IntPtr)building);
                            building->r_BuildingType = eStructs.STRUCT_NULL;
                        }
                    Marshal.WriteInt32(registry, selectedId);
                    // Call the trampoline deliberately: the normal hook excludes custom grounds.
                    formationsHook.Trampoline(manager, playerId);
                    Marshal.WriteInt32(archerRally, 0); // select this Barracks' native training grounds
                    Marshal.WriteInt32(archerCount, formationIndex);
                    boundToRequestedBuilding = true;
                    return nativeSelector();
                }
                finally
                {
                    Marshal.Copy(oldFormations, 0, formations, oldFormations.Length);
                    Marshal.WriteInt32(registry, oldRegistry);
                    Marshal.WriteInt32(archerRally, oldRally);
                    Marshal.WriteInt32(archerCount, oldCount);
                    foreach (IntPtr address in hidden)
                        ((GameBuilding*)address)->r_BuildingType = eStructs.STRUCT_BARRACKS_STONE;
                }
            }
        }

        /// <summary>
        /// Queue the raw cursor tile from the custom barracks' committed MapAction click. Suppress
        /// that click's original MapAction; invoking it as well would place a second ordinary building.
        /// Preview calls must continue using the original MapAction unchanged. Clear pending work on
        /// map unload or load so coordinates cannot carry over into another scenario.
        /// </summary>
        public bool RequestPlacement(int cursorTileX, int cursorTileY, int playerId)
        {
            if (!initialized || disposed) return false;
            lock (engineLock)
            {
                if (!canMutate() || GameNetworkAPI.IsMultiplayerGame() || playerId <= 0 ||
                    playerId != GamePlayerManagerAPI.Instance.GetLocalPlayerId()) return false;
                // Installed DLL_MapAction's generic building path subtracts floor(scale / 2)
                // from both cursor axes before queueing the native build command (RVA 0x9179E).
                int x = cursorTileX - BarracksScale / 2;
                int y = cursorTileY - BarracksScale / 2;
                int mapSize = GameTileManagerAPI.Instance.GetCurrentMapSize();
                if (!InBounds(x, y, mapSize)) return false;
                if (Interlocked.Increment(ref pendingCount) > 64)
                {
                    Interlocked.Decrement(ref pendingCount);
                    return false;
                }
                requests.Enqueue(new Request(x, y, playerId, mapSize, false));
                return true;
            }
        }

        /// <summary>
        /// Editor-only committed placement, synchronously under the engine lock. Calls the same
        /// validated native prefab operation with its explicit free-placement flag. The custom
        /// editor click must suppress its original MapAction, which can defer creation too.
        /// </summary>
        public bool PlaceEditor(int cursorTileX, int cursorTileY, int playerId)
        {
            if (!initialized || disposed) return false;
            lock (engineLock)
            {
                if (!canEdit() || GameNetworkAPI.IsMultiplayerGame() || playerId < 1 || playerId > 8) return false;
                int x = cursorTileX - BarracksScale / 2;
                int y = cursorTileY - BarracksScale / 2;
                int mapSize = GameTileManagerAPI.Instance.GetCurrentMapSize();
                if (!InBounds(x, y, mapSize)) return false;
                return Execute(new Request(x, y, playerId, mapSize, true), -1);
            }
        }

        private static bool InBounds(int x, int y, int mapSize)
        {
            // Native tiles live in a fixed 800x800 grid. A smaller scenario is a diamond
            // centered on (400,400), not a rectangle running from zero to mapSize.
            if (mapSize < BarracksScale || x < 0 || y < 0 || x > 800 - BarracksScale || y > 800 - BarracksScale)
                return false;
            for (int row = 0; row < BarracksScale; row++)
                for (int col = 0; col < BarracksScale; col++)
                    if (!GameTileManagerAPI.Instance.IsTileInsideMapBounds(x + col, y + row)) return false;
            return true;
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
                    catch (Exception ex) { log.LogError("Ranger barracks placement failed: " + ex); }
                }
            }
        }

        private bool Execute(Request request, int tick)
        {
            int mapSize = GameTileManagerAPI.Instance.GetCurrentMapSize();
            bool allowed = request.IsEditor ? canEdit() : canMutate();
            if (!allowed || GameNetworkAPI.IsMultiplayerGame() ||
                (!request.IsEditor && request.PlayerId != GamePlayerManagerAPI.Instance.GetLocalPlayerId()) ||
                request.MapSize != mapSize || !InBounds(request.X, request.Y, mapSize)) return false;
            Scope scope = new Scope(request, Thread.CurrentThread.ManagedThreadId);
            long result;
            activeScope = scope;
            try
            {
                // Same high-level native routine as the game build chore: normal placement
                // validation, native resource costs, and normal associated building state.
                result = GameBuildingManagerAPI.Instance.CreatePrefab(request.PlayerId, request.X, request.Y,
                    eMappers.MAPPER_BARRACKS_STONE, BarracksScale, 0, request.IsEditor, false);
            }
            finally { activeScope = null; }

            if (scope.Count == 0)
            {
                log.LogInfo($"Ranger barracks placement was not completed: tick={tick}, topLeft={request.X},{request.Y}, result={result}.");
                return false;
            }
            if (scope.Count != 1 || scope.BuildingId <= 0 || scope.IsolatedBuildingId != scope.BuildingId ||
                !GameBuildingManagerAPI.Instance.TryGetBuildingById(scope.BuildingId, out GameBuilding* building) ||
                building == null || building->r_GlobalId == 0 ||
                (building->r_AliveState != AliveState.IsAlive && building->r_AliveState != AliveState.NeedsInit) ||
                building->r_PlayerIdOwner != request.PlayerId || building->r_BuildingType != eStructs.STRUCT_BARRACKS_STONE ||
                building->r_TilePositionXBegin != request.X || building->r_TilePositionYBegin != request.Y)
            {
                // Do not delete/refund an already placed building if another hook changes the
                // expected native result. Its isolated registration now requires investigation;
                // assigning an arbitrary tag or claiming ordinary registry behavior is unsafe.
                log.LogError($"Ranger barracks identity mismatch: captured={scope.BuildingId}, isolated={scope.IsolatedBuildingId}, count={scope.Count}, result={result}. Any paid building remains unclassified.");
                return false;
            }
            onPlaced(scope.BuildingId, unchecked((int)building->r_GlobalId));
            log.LogInfo($"Ranger barracks exact: tick={tick}, building={scope.BuildingId}/{building->r_GlobalId}, topLeft={request.X},{request.Y}, result={result}.");
            return true;
        }

        private void OnSpawn(BuildingSpawnEventArgs args)
        {
            Scope scope = activeScope;
            if (scope == null || scope.ThreadId != Thread.CurrentThread.ManagedThreadId ||
                args.Phase != EventHookPhase.Post || args.PlayerId != scope.Request.PlayerId ||
                args.TileX != scope.Request.X || args.TileY != scope.Request.Y ||
                args.Building != eStructs.STRUCT_BARRACKS_STONE || args.BuildingScale != BarracksScale ||
                args.ReturnValue <= 0 || args.ReturnValue > int.MaxValue) return;
            scope.Count++;
            scope.BuildingId = (int)args.ReturnValue;
        }

        public void ClearPending()
        {
            while (requests.TryDequeue(out Request ignored)) Interlocked.Decrement(ref pendingCount);
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            if (initialized) GameTimeManagerAPI.Instance.OnTick -= OnTick;
            spawnSubscription?.Dispose();
            spawnSubscription = null;
            ClearPending();
            formationsHook?.Dispose(); formationsHook = null;
            finderHook?.Dispose(); finderHook = null;
            registrationHook?.Dispose(); registrationHook = null;
        }

        private sealed class Request
        {
            internal readonly int X, Y, PlayerId, MapSize;
            internal readonly bool IsEditor;
            internal Request(int x, int y, int playerId, int mapSize, bool isEditor)
            { X = x; Y = y; PlayerId = playerId; MapSize = mapSize; IsEditor = isEditor; }
        }

        private sealed class Scope
        {
            internal readonly Request Request;
            internal readonly int ThreadId;
            internal int Count, BuildingId, IsolatedBuildingId;
            internal Scope(Request request, int threadId) { Request = request; ThreadId = threadId; }
        }
    }
}
