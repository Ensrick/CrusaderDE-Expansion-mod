using BepInEx.Logging;
using SHCDESE.API;
using SHCDESE.Interop;
using SHCDESE.Interop.Enums;
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text;
using System.Text.Json;

namespace RangerPrototype
{
    /// <summary>
    /// Small singleplayer recruitment supplement. It leaves native Archer recruitment,
    /// economy, armies, AIC and AIV behaviour intact. Army adoption is separately observable.
    /// </summary>
    public sealed unsafe class RangerAiAddon : IDisposable
    {
        public sealed class Profile
        {
            public string Lord { get; set; }
            public bool Enabled { get; set; } = true;
            public int MaxRangers { get; set; } = 8;
            public int CooldownTicks { get; set; } = 600;
            public int MinimumGoldReserve { get; set; } = 100;
            public int MinimumReadyPeasants { get; set; } = 1;
        }

        public sealed class Configuration
        {
            public int SchemaVersion { get; set; } = 1;
            public bool Enabled { get; set; } = true;
            public int ScanIntervalTicks { get; set; } = 60;
            public Profile[] Profiles { get; set; } =
            {
                new Profile { Lord = "SK_WOLF" },
                new Profile { Lord = "SK_BULLSEYE" }
            };
        }

        public sealed class Reservation
        {
            public int PlayerId { get; internal set; }
            public string Lord { get; internal set; }
            public int UnitId { get; internal set; }
            public int UnitGlobalId { get; internal set; }
            public int BarracksId { get; internal set; }
            public int BarracksGlobalId { get; internal set; }
            public int Tick { get; internal set; }
        }

        private sealed class PlayerState
        {
            internal int LastRequestTick = int.MinValue;
            internal bool Queued;
        }

        private readonly ManualLogSource log;
        private readonly NativeRangerRecruitment recruitment;
        private readonly Func<int, bool> isRanger;
        private readonly Func<bool> canMutate;
        private readonly object engineLock;
        private readonly string configPath;
        private readonly Dictionary<global::Enums.AILords, Profile> profiles = new Dictionary<global::Enums.AILords, Profile>();
        private readonly Dictionary<int, PlayerState> players = new Dictionary<int, PlayerState>();
        private readonly Dictionary<int, Reservation> transforming = new Dictionary<int, Reservation>();
        private Configuration configuration;
        private bool initialized, disposed;
        private int lastTick = -1, lastScan = -1;
        public int QueuedRecruitments { get; private set; }
        public int ObservedReservations { get; private set; }
        public string ConfigurationDiagnostic { get; private set; }
        public bool ConfigurationEnabled => configuration != null && configuration.Enabled;
        public event Action<Reservation> ReservationObserved;

        public RangerAiAddon(ManualLogSource log, NativeRangerRecruitment recruitment,
            Func<int, bool> isRanger, Func<bool> canMutate, string configPath)
        {
            this.log = log ?? throw new ArgumentNullException(nameof(log));
            this.recruitment = recruitment ?? throw new ArgumentNullException(nameof(recruitment));
            this.isRanger = isRanger ?? throw new ArgumentNullException(nameof(isRanger));
            this.canMutate = canMutate ?? throw new ArgumentNullException(nameof(canMutate));
            this.configPath = configPath ?? throw new ArgumentNullException(nameof(configPath));
            engineLock = typeof(EngineInterface).GetField("threadLock", BindingFlags.Static | BindingFlags.NonPublic)?.GetValue(null)
                ?? throw new MissingFieldException("EngineInterface.threadLock");
        }

        public void Initialize()
        {
            if (disposed) throw new ObjectDisposedException(nameof(RangerAiAddon));
            if (initialized) return;
            LoadConfiguration(); // File I/O and enum validation only; no native calls before a map exists.
            GameTimeManagerAPI.Instance.OnTick += OnTick;
            initialized = true;
            log.LogInfo("Ranger AI addon: " + ConfigurationDiagnostic);
        }

        private void LoadConfiguration()
        {
            try
            {
                if (!File.Exists(configPath))
                {
                    Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(configPath)));
                    using (var stream = new FileStream(configPath, FileMode.CreateNew, FileAccess.Write, FileShare.Read))
                    using (var writer = new StreamWriter(stream, new UTF8Encoding(false)))
                        writer.Write(JsonSerializer.Serialize(new Configuration(), new JsonSerializerOptions { WriteIndented = true }));
                }
                if (new FileInfo(configPath).Length > 65536) throw new FormatException("AI configuration exceeds64KiB.");
                var candidate = JsonSerializer.Deserialize<Configuration>(File.ReadAllText(configPath));
                if (candidate == null || candidate.SchemaVersion != 1 || candidate.ScanIntervalTicks < 1 || candidate.ScanIntervalTicks > 36000 || candidate.Profiles == null)
                    throw new FormatException("Expected schema1, valid ScanIntervalTicks and explicit Profiles array.");
                foreach (Profile profile in candidate.Profiles)
                {
                    // A name lookup is intentional: adding/removing lords cannot silently retarget a player slot.
                    if (profile == null || string.IsNullOrEmpty(profile.Lord) || !profile.Lord.StartsWith("SK_", StringComparison.Ordinal) ||
                        !Enum.TryParse(profile.Lord, false, out global::Enums.AILords lord) || !Enum.IsDefined(typeof(global::Enums.AILords), lord) ||
                        lord == global::Enums.AILords.SK_NULL || profile.Lord.StartsWith("SK_X", StringComparison.Ordinal) || profile.Lord == "SK_TEMP")
                    {
                        log.LogWarning("Ranger AI profile ignored: unknown/custom lord name " + (profile?.Lord ?? "<null>") + ". No numeric-slot fallback.");
                        continue;
                    }
                    if (profile.MaxRangers < 0 || profile.MaxRangers > 1000 || profile.CooldownTicks < 1 || profile.CooldownTicks > 360000 ||
                        profile.MinimumGoldReserve < 0 || profile.MinimumGoldReserve > 100000000 || profile.MinimumReadyPeasants < 1 || profile.MinimumReadyPeasants > 1000)
                        throw new FormatException("Invalid quota, cooldown or reserve in " + profile.Lord + ".");
                    if (profiles.ContainsKey(lord)) throw new FormatException("Duplicate AI lord profile: " + profile.Lord);
                    profiles.Add(lord, profile);
                }
                configuration = candidate;
                ConfigurationDiagnostic = "schema1; enabled=" + candidate.Enabled + "; profiles=" + string.Join(",", profiles.Keys) +
                    "; paid recruitment only; native army adoption requires separate verification.";
            }
            catch (Exception ex)
            {
                profiles.Clear();
                configuration = new Configuration { Enabled = false, Profiles = Array.Empty<Profile>() };
                ConfigurationDiagnostic = "disabled because configuration could not be validated: " + ex.Message + "; original file retained.";
            }
        }

        public bool IsAllowedPlayer(int playerId)
        {
            lock (engineLock)
            {
                if (!initialized || disposed || !ConfigurationEnabled || !RangerModdedUnitSettings.Enabled ||
                    !canMutate() || GameNetworkAPI.IsMultiplayerGame() || playerId < 1 || playerId > 8) return false;
                var api = GamePlayerManagerAPI.Instance;
                if (playerId == api.GetLocalPlayerId() || !api.IsAIPlayer(playerId)) return false;
                return profiles.TryGetValue(api.GetAILord(playerId), out Profile profile) && profile.Enabled && profile.MaxRangers > 0;
            }
        }

        private void OnTick(int tick)
        {
            lock (engineLock)
            {
                if (!initialized || disposed) return;
                if (lastTick >= 0 && tick < lastTick) ResetSession();
                lastTick = tick;
                if (!ConfigurationEnabled || !canMutate() || GameNetworkAPI.IsMultiplayerGame()) return;
                if (lastScan >= 0 && tick - lastScan < configuration.ScanIntervalTicks) return;
                lastScan = tick;
                PruneReservations();
                for (int player = 1; player <= 8; player++)
                {
                    try { TryQueueForPlayer(player, tick, out _); }
                    catch (Exception ex) { log.LogError("Ranger AI recruitment failed for player " + player + ": " + ex.Message); }
                }
            }
        }

        /// <summary>Uses exactly the automatic quota, cooldown, ownership and affordability gates.</summary>
        public bool TryQueueForPlayer(int playerId, int tick, out string diagnostic)
        {
            lock (engineLock)
            {
                diagnostic = "Player is not an enabled named AI profile in active singleplayer gameplay.";
                if (!IsAllowedPlayer(playerId)) return false;
                Profile profile = profiles[GamePlayerManagerAPI.Instance.GetAILord(playerId)];
                if (!players.TryGetValue(playerId, out PlayerState state)) players.Add(playerId, state = new PlayerState());
                if (state.LastRequestTick != int.MinValue && (long)tick - state.LastRequestTick < profile.CooldownTicks)
                { diagnostic = "AI recruitment cooldown."; return false; }
                // A previously queued request that failed to reserve has expired by the next full cooldown.
                state.Queued = false;
                PruneReservations();
                if (CountRangers(playerId) >= profile.MaxRangers)
                { diagnostic = "AI Ranger quota reached (including exact in-flight reservations)."; return false; }
                var api = GamePlayerManagerAPI.Instance;
                if (!api.TryGetPlayerResourcesById(playerId, out GamePlayerResources* resources) || resources == null ||
                    resources->r_WinLossState != WinLossState.None || resources->r_IsPaused != 0 || resources->r_KeepId == 0 ||
                    resources->r_ReadyPeasants < profile.MinimumReadyPeasants ||
                    (long)api.GetPlayerGold(playerId) < (long)RangerBalancePolicy.GoldCost + profile.MinimumGoldReserve)
                { diagnostic = "AI lacks a live economy, spare peasant, or configured gold reserve."; return false; }

                // This is the actual native registered European Barracks, not a nearest-building guess.
                int barracksId = unchecked((int)resources->r_EuroMercPostId);
                if (barracksId <= 0 || !GameBuildingManagerAPI.Instance.TryGetBuildingById(barracksId, out GameBuilding* barracks) ||
                    barracks == null || barracks->r_GlobalId == 0 || barracks->r_AliveState != AliveState.IsAlive ||
                    barracks->r_PlayerIdOwner != playerId || barracks->r_BuildingType != eStructs.STRUCT_BARRACKS_STONE)
                { diagnostic = "AI does not own a live registered European Barracks."; return false; }
                if (!recruitment.CanRecruitForPlayer(barracksId, playerId) || !recruitment.RequestAiRecruitment(barracksId, playerId, 1))
                { diagnostic = "Native paid recruitment query/request rejected; no addon resources were created."; return false; }
                state.LastRequestTick = tick;
                state.Queued = true;
                QueuedRecruitments++;
                diagnostic = "Queued one paid Ranger for " + profile.Lord + " player=" + playerId + ", barracks=" + barracksId + ".";
                log.LogInfo(diagnostic);
                return true;
            }
        }

        /// <summary>Call only from the recruitment adapter's exact successful reservation callback after identity tagging.</summary>
        public void ObserveReservation(int unitId, int unitGlobalId, int barracksId, int barracksGlobalId)
        {
            lock (engineLock)
            {
                if (!initialized || disposed || unitGlobalId <= 0 || !GameUnitManagerAPI.Instance.TryGetUnitById(unitId, out GameUnit* unit) ||
                    unit == null || unit->r_GlobalId != unchecked((uint)unitGlobalId) || !IsAllowedPlayer(unit->r_ControllableForPlayerId)) return;
                int player = unit->r_ControllableForPlayerId;
                var record = new Reservation
                {
                    PlayerId = player, Lord = GamePlayerManagerAPI.Instance.GetAILord(player).ToString(),
                    UnitId = unitId, UnitGlobalId = unitGlobalId, BarracksId = barracksId, BarracksGlobalId = barracksGlobalId, Tick = lastTick
                };
                transforming[unitGlobalId] = record;
                if (players.TryGetValue(player, out PlayerState state)) state.Queued = false;
                ObservedReservations++;
                log.LogInfo("RANGER_AI_RESERVED lord=" + record.Lord + " player=" + player + " unit=" + unitId + "/" + unitGlobalId + ".");
                try { ReservationObserved?.Invoke(record); }
                catch (Exception ex) { log.LogError("Ranger AI reservation observer failed: " + ex); }
            }
        }

        public int CountRangers(int playerId)
        {
            lock (engineLock)
            {
                var globals = new HashSet<uint>();
                var units = GameUnitManagerAPI.Instance.GetUnitsAsSpan();
                for (int index = 0; index < units.Length; index++)
                {
                    ref GameUnit unit = ref units[index];
                    if (unit.r_AliveState == AliveState.IsAlive && unit.r_GlobalId != 0 &&
                        unit.r_ControllableForPlayerId == playerId && isRanger(index + 1)) globals.Add(unit.r_GlobalId);
                }
                foreach (var record in transforming.Values)
                    if (record.PlayerId == playerId) globals.Add(unchecked((uint)record.UnitGlobalId));
                return globals.Count;
            }
        }

        private void PruneReservations()
        {
            foreach (var pair in transforming.ToArray())
            {
                Reservation record = pair.Value;
                if (!GameUnitManagerAPI.Instance.TryGetUnitById(record.UnitId, out GameUnit* unit) || unit == null ||
                    unit->r_GlobalId != unchecked((uint)record.UnitGlobalId) || unit->r_ControllableForPlayerId != record.PlayerId ||
                    unit->r_AliveState != AliveState.IsAlive || isRanger(record.UnitId) ||
                    (unit->r_UnitChimp != eChimps.CHIMP_TYPE_ARCHER && unit->r_TransformIntoUnitOfType != eChimps.CHIMP_TYPE_ARCHER))
                    transforming.Remove(pair.Key);
            }
        }

        public void ResetSession()
        {
            lock (engineLock) { players.Clear(); transforming.Clear(); lastTick = lastScan = -1; }
        }

        public void Dispose()
        {
            lock (engineLock)
            {
                if (disposed) return;
                disposed = true;
                if (initialized) GameTimeManagerAPI.Instance.OnTick -= OnTick;
                ResetSession();
                ReservationObserved = null;
            }
        }
    }
}
