using BepInEx.Logging;
using SHCDESE.API;
using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;

namespace RangerPrototype
{
    /// <summary>Silent stock skirmish fixture. It never impersonates AI by writing lord/control flags.</summary>
    public sealed class HeadlessRangerAiFixture : IDisposable
    {
        private readonly ManualLogSource log;
        private readonly RangerAiAddon addon;
        private readonly NativeRangerRecruitment recruitment;
        private readonly Func<int, bool> isRanger;
        private readonly Action<bool, string> complete;
        private readonly HeadlessStockSpriteReadiness stockSprites;
        private readonly Dictionary<int, string> results = new Dictionary<int, string>();
        private readonly List<HeadlessRangerAiAudit> audits = new List<HeadlessRangerAiAudit>();
        private readonly float deadline;
        private int stage;
        private float startAuditsAt;
        public bool Finished { get; private set; }
        public bool Passed { get; private set; }
        public string Details { get; private set; }

        public HeadlessRangerAiFixture(ManualLogSource log, RangerAiAddon addon,
            NativeRangerRecruitment recruitment, Func<int, bool> isRanger, Action<bool, string> complete)
        {
            this.log = log; this.addon = addon; this.recruitment = recruitment;
            this.isRanger = isRanger; this.complete = complete;
            stockSprites = new HeadlessStockSpriteReadiness(log, "AI stock skirmish");
            deadline = Time.realtimeSinceStartup + 300;
            var args = Environment.GetCommandLineArgs();
            if (!args.Contains("-batchmode") || !args.Contains("-nosound"))
                throw new InvalidOperationException("AI skirmish fixture requires silent batch mode.");
        }

        public void Tick()
        {
            if (Finished) return;
            try
            {
                if (Time.realtimeSinceStartup > deadline)
                    throw new TimeoutException("AI fixture stage=" + stage + "; " + string.Join(" | ", audits.Select(x => x.Describe())));
                var vm = MainViewModel.Instance;
                if (stage == 0)
                {
                    if (vm == null || !MainViewModel.viewModelLoaded || vm.FRONTMultiplayer == null || vm.HUDIngameMenu == null ||
                        Director.instance == null || EditorDirector.instance == null || GameMap.instance == null) return;
                    if (!stockSprites.Ready()) return;
                    if (Director.instance.SimRunning) throw new InvalidOperationException("Refusing to replace an existing running game.");
                    StartStockSkirmish(vm);
                    stage = 1;
                    startAuditsAt = Time.realtimeSinceStartup + 0.5f;
                    return;
                }
                if (stage == 1)
                {
                    if (Time.realtimeSinceStartup < startAuditsAt || !Director.instance.SimRunning ||
                        GameData.Instance == null || GameData.Instance.lastGameState == null) return;
                    if (GameNetworkAPI.IsMultiplayerGame()) throw new InvalidOperationException("Stock fixture unexpectedly created a network multiplayer session.");
                    var players = GamePlayerManagerAPI.Instance;
                    if (players.GetAILord(2) != global::Enums.AILords.SK_WOLF || players.GetAILord(3) != global::Enums.AILords.SK_BULLSEYE ||
                        !players.IsAIPlayerInternal(2) || !players.IsAIPlayerInternal(3))
                        throw new InvalidOperationException("Stock skirmish failed to initialize genuine Wolf and Bullseye controllers.");
                    if (!addon.IsAllowedPlayer(2) || !addon.IsAllowedPlayer(3))
                        throw new InvalidOperationException("AI config or Ranger creation is disabled for the two required audit profiles.");
                    stage = 2;
                    for (int playerId = 2; playerId <= 3; playerId++)
                    {
                        int player = playerId;
                        var audit = new HeadlessRangerAiAudit(log, addon, recruitment, isRanger,
                            (passed, detail) => OnAuditFinished(player, passed, detail), player);
                        audits.Add(audit);
                        audit.Start();
                    }
                    log.LogInfo("RANGER_AI_FIXTURE_READY actual Wolf(player2) and Bullseye(player3); standard deathmatch starting resources; no seeded troops/goods/AI flags.");
                }
            }
            catch (Exception ex) { Finish(false, ex.ToString()); }
        }

        private void StartStockSkirmish(MainViewModel vm)
        {
            const string mapName = "Crossroads.map";
            FileHeader header = MapFileManager.Instance.GetHeaderFromFileNameMP(mapName);
            if (header == null || !header.builtinMap || header.mapType != 1)
                throw new InvalidOperationException("Bundled skirmish map header unavailable: " + mapName);
            // These are frontend context flags, not native AI identity/control flags. The
            // public RestartSkirmishGame path constructs the lobby, registers players,
            // uploads their actual AIVs, loads the map and starts the native simulation.
            FRONT_Multiplayer.skirmishGame = true;
            FRONT_Multiplayer.coopGame = false;
            EngineInterface.MultiplayerSetupData setup = EngineInterface.initMultiplayerGame(skirmishGame: true);
            setup.starting_goods_level = 3; // Existing Deathmatch starting option, not custom injected inventory.
            setup.fairness = 3;            // Stock equal human/AI starting-gold option.
            setup.starting_gamespeed = 90;
            setup.peacetime = 0;
            for (int i = 0; i < setup.start_keep_location_order.Length; i++) setup.start_keep_location_order[i] = i < 3 ? i : -10;
            var restart = new HUD_IngameMenu.RestartSkirmishMapInfo
            {
                selectedHeader = header, MPsetupData = setup, customisedExtremeTrail = false,
                customTestMission = false, customTrail = false,
                lordTypes = new List<int> { -1, EncodeLord(global::Enums.AILords.SK_WOLF), EncodeLord(global::Enums.AILords.SK_BULLSEYE) },
                teams = new List<int> { 0, 0, 0 }, colours = new List<int> { 1, 2, 3 }, aivs = null
            };
            // AIVLoader/RegisterSkirmishUser use zero-based lord types. Restart's stock
            // encoding is zeroBasedLord*8 + subtype +1; subtype0 gives Wolf25/Bullseye209.
            vm.FRONTMultiplayer.RestartSkirmishGame(restart);
            log.LogInfo("RANGER_AI_FIXTURE_STARTED stock RestartSkirmishGame map=" + header.filePath +
                "; encodedWolf=" + restart.lordTypes[1] + "; encodedBullseye=" + restart.lordTypes[2]);
        }

        private static int EncodeLord(global::Enums.AILords lord) => ((int)lord - 1) * 8 + 1;

        private void OnAuditFinished(int player, bool success, string detail)
        {
            if (Finished) return;
            if (!success) { Finish(false, "AI player=" + player + " failed: " + detail); return; }
            results[player] = detail;
            if (results.Count == 2)
                Finish(true, "Actual stock singleplayer skirmish; " + string.Join(" | ", results.OrderBy(x => x.Key).Select(x => x.Value)));
        }

        private void Finish(bool success, string detail)
        {
            if (Finished) return;
            Finished = true; Passed = success; Details = detail;
            foreach (var audit in audits) audit.Dispose();
            log.LogInfo("RANGER_AI_FIXTURE_" + (success ? "PASS " : "FAIL ") + detail);
            complete(success, detail);
        }

        public void Dispose()
        {
            Finished = true;
            foreach (var audit in audits) audit.Dispose();
        }
    }
}
