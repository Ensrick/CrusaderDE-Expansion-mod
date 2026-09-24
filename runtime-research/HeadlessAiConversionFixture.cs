using BepInEx.Logging;
using CrusaderDE;
using SHCDESE.API;
using SHCDESE.Interop;
using SHCDESE.Interop.Enums;
using System;
using System.Collections.Generic;
using System.Reflection;

namespace RangerPrototype
{
    /// <summary>
    /// AI-06 headless stage (`-ranger-ai-conversion-test`, scope `ai-carrier-conversion`; runner
    /// `scripts/test-headless-ai.ps1`). Starts a stock skirmish against two real AI lords whose
    /// AIC defensive rosters hold Archers and whose workshops make bows and swords (Richard:
    /// Archer, Archer, Pike; Rat: Spear, Spear, Archer, Archer; AI_LORDS.md 2.1/2.3), with an
    /// in-process policy override (Ranger share 0.5 = convert, keep, convert, keep). It observes
    /// only: PASS needs one AI purchase converted with an exact receipt, tagged, later transformed
    /// into an Archer that reads as a Ranger and still belongs to that AI, plus one ordinary AI
    /// Archer purchase left native (coexistence). It never buys, orders or seeds anything.
    /// </summary>
    internal sealed unsafe class HeadlessAiConversionFixture : IDisposable
    {
        internal const string Scope = "ai-carrier-conversion";
        internal const string Argument = "-ranger-ai-conversion-test";
        private const float DeadlineSeconds = 420;
        private const global::Enums.AILords LordA = global::Enums.AILords.SK_RICHARD;
        private const global::Enums.AILords LordB = global::Enums.AILords.SK_RAT;

        private readonly ManualLogSource log;
        private readonly AiCarrierConversionRuntime runtime;
        private readonly Func<int, bool> isRanger;
        private readonly Action<bool, string> complete;
        private readonly HeadlessStockSpriteReadiness stockSprites;
        private readonly object engineLock;
        private readonly object gate = new object();
        private readonly Dictionary<string, int> outcomes = new Dictionary<string, int>(StringComparer.Ordinal);
        private AiConversionReceipt receipt;
        private int nativeArcherPurchases;
        private float deadline, startAuditAt, nextLog;
        private int stage;
        private bool finished, transformed;

        internal HeadlessAiConversionFixture(ManualLogSource log, AiCarrierConversionRuntime runtime,
            Func<int, bool> isRanger, Action<bool, string> complete)
        {
            string[] args = Environment.GetCommandLineArgs();
            if (!UnityEngine.Application.isBatchMode || Array.IndexOf(args, "-batchmode") < 0 ||
                Array.IndexOf(args, "-nosound") < 0 || Array.IndexOf(args, Argument) < 0)
                throw new InvalidOperationException("AI conversion fixture requires its explicit silent Unity batch flag.");
            this.log = log ?? throw new ArgumentNullException(nameof(log));
            this.runtime = runtime ?? throw new ArgumentNullException(nameof(runtime));
            this.isRanger = isRanger ?? throw new ArgumentNullException(nameof(isRanger));
            this.complete = complete ?? throw new ArgumentNullException(nameof(complete));
            engineLock = typeof(global::EngineInterface).GetField("threadLock", BindingFlags.Static | BindingFlags.NonPublic)?.GetValue(null)
                ?? throw new MissingFieldException("EngineInterface.threadLock");
            stockSprites = new HeadlessStockSpriteReadiness(log, "AI conversion stock skirmish");
            deadline = UnityEngine.Time.realtimeSinceStartup + DeadlineSeconds;
            runtime.ConvertedUnit += OnConverted;
            runtime.PurchaseObserved += OnObserved;
        }

        /// <summary>Main-thread driver; the result is published only from here.</summary>
        internal void Tick()
        {
            if (finished) return;
            try
            {
                float now = UnityEngine.Time.realtimeSinceStartup;
                if (now > deadline) throw new TimeoutException("AI conversion fixture stage=" + stage + "; " + Describe());
                MainViewModel vm = MainViewModel.Instance;
                if (stage == 0)
                {
                    if (vm == null || !MainViewModel.viewModelLoaded || vm.FRONTMultiplayer == null || vm.HUDIngameMenu == null ||
                        Director.instance == null || EditorDirector.instance == null || GameMap.instance == null) return;
                    if (!stockSprites.Ready()) return;
                    if (Director.instance.SimRunning) throw new InvalidOperationException("Refusing to replace an existing running game.");
                    if (!runtime.Active) throw new InvalidOperationException("AI carrier conversion hook is not active: " + runtime.Diagnostic);
                    StartStockSkirmish(vm);
                    stage = 1;
                    startAuditAt = now + 0.5f;
                    return;
                }
                if (stage == 1)
                {
                    if (now < startAuditAt || !Director.instance.SimRunning || GameData.Instance == null || GameData.Instance.lastGameState == null) return;
                    if (GameNetworkAPI.IsMultiplayerGame()) throw new InvalidOperationException("Stock fixture unexpectedly created a network multiplayer session.");
                    var players = GamePlayerManagerAPI.Instance;
                    if (players.GetAILord(2) != LordA || players.GetAILord(3) != LordB || !players.IsAIPlayer(2) || !players.IsAIPlayer(3))
                        throw new InvalidOperationException("Stock skirmish failed to seat " + LordA + " (player 2) and " + LordB + " (player 3): " +
                            players.GetAILord(2) + "/" + players.GetAILord(3) + ".");
                    if (players.GetLocalPlayerId() != 1) throw new InvalidOperationException("Local player is " + players.GetLocalPlayerId() + ", expected 1.");
                    stage = 2;
                    nextLog = now;
                    log.LogInfo("AI_CONVERSION_FIXTURE_READY " + LordA + "(player 2) and " + LordB + "(player 3), standard deathmatch start; " +
                        "observing native AI purchases only.");
                    return;
                }
                AiConversionReceipt paid;
                int natives;
                lock (gate) { paid = receipt; natives = nativeArcherPurchases; }
                if (paid != null)
                {
                    if (!paid.PaidExactly)
                        throw new InvalidOperationException("Converted AI purchase did not charge the Ranger price exactly: gold " +
                            (paid.GoldBefore - paid.GoldAfter) + "/" + paid.ExpectedGold + ", goods " + paid.GoodsText() + ".");
                    lock (engineLock)
                    {
                        if (!GameUnitManagerAPI.Instance.TryGetUnitById(paid.UnitId, out GameUnit* unit) || unit == null ||
                            unit->r_GlobalId != unchecked((uint)paid.UnitGlobalId) || unit->r_AliveState != AliveState.IsAlive ||
                            unit->r_ControllableForPlayerId != paid.PlayerId)
                            throw new InvalidOperationException("The converted AI unit disappeared or changed owner before transformation; " + Describe());
                        if (!transformed && unit->r_UnitChimp == eChimps.CHIMP_TYPE_ARCHER && isRanger(paid.UnitId))
                        {
                            transformed = true;
                            log.LogInfo("AI_CONVERSION_FIXTURE_TRANSFORMED unit=" + paid.UnitId + "/" + paid.UnitGlobalId + " player=" + paid.PlayerId +
                                " lord=" + paid.Lord + " reads as a Ranger after the native peasant-to-Archer transformation.");
                        }
                    }
                    if (transformed && natives >= 1)
                    {
                        Finish(true, "Actual stock singleplayer skirmish; " + Describe() +
                            "; exact receipt, exact identity, native transformation and an ordinary AI Archer coexist; no fixture purchases or orders.");
                        return;
                    }
                }
                if (now >= nextLog)
                {
                    nextLog = now + 10;
                    log.LogInfo("AI_CONVERSION_FIXTURE_WAIT " + Describe());
                }
            }
            catch (Exception error) { Finish(false, error.ToString()); }
        }

        private void StartStockSkirmish(MainViewModel vm)
        {
            const string mapName = "Crossroads.map";
            FileHeader header = MapFileManager.Instance.GetHeaderFromFileNameMP(mapName);
            if (header == null || !header.builtinMap || header.mapType != 1)
                throw new InvalidOperationException("Bundled skirmish map header unavailable: " + mapName);
            // Frontend context flags only; the public RestartSkirmishGame path builds the lobby,
            // registers the players, uploads their real AIVs, loads the map and starts native simulation.
            FRONT_Multiplayer.skirmishGame = true;
            FRONT_Multiplayer.coopGame = false;
            EngineInterface.MultiplayerSetupData setup = EngineInterface.initMultiplayerGame(skirmishGame: true);
            setup.starting_goods_level = 3; // stock Deathmatch starting option, no injected inventory
            setup.fairness = 3;            // stock equal human/AI starting-gold option
            setup.starting_gamespeed = 90;
            setup.peacetime = 0;
            for (int i = 0; i < setup.start_keep_location_order.Length; i++) setup.start_keep_location_order[i] = i < 3 ? i : -10;
            var restart = new HUD_IngameMenu.RestartSkirmishMapInfo
            {
                selectedHeader = header, MPsetupData = setup, customisedExtremeTrail = false,
                customTestMission = false, customTrail = false,
                lordTypes = new List<int> { -1, EncodeLord(LordA), EncodeLord(LordB) },
                teams = new List<int> { 0, 0, 0 }, colours = new List<int> { 1, 2, 3 }, aivs = null
            };
            vm.FRONTMultiplayer.RestartSkirmishGame(restart);
            log.LogInfo("AI_CONVERSION_FIXTURE_STARTED stock RestartSkirmishGame map=" + header.filePath +
                "; encoded " + LordA + "=" + restart.lordTypes[1] + ", " + LordB + "=" + restart.lordTypes[2]);
        }

        // Restart's stock lord encoding: zeroBasedLord * 8 + subtype + 1, subtype 0 (HeadlessRangerAiFixture, 0.1.x).
        private static int EncodeLord(global::Enums.AILords lord) => ((int)lord - 1) * 8 + 1;

        private void OnConverted(AiConversionReceipt paid)
        {
            lock (gate)
            {
                if (receipt != null || paid == null || paid.VariantKey != VariantIdentities.RangerKey) return;
                if (paid.PlayerId != 2 && paid.PlayerId != 3) return;
                receipt = paid;
            }
            log.LogInfo("AI_CONVERSION_FIXTURE_PAID player=" + paid.PlayerId + " lord=" + paid.Lord + " unit=" + paid.UnitId + "/" + paid.UnitGlobalId +
                " gold=" + (paid.GoldBefore - paid.GoldAfter) + " goods=" + paid.GoodsText() + " paidExactly=" + paid.PaidExactly + ".");
        }

        private void OnObserved(int playerId, string lord, string variantKey, string outcome, int result)
        {
            lock (gate)
            {
                string key = playerId + ":" + variantKey + ":" + outcome;
                outcomes.TryGetValue(key, out int count);
                outcomes[key] = count + 1;
                if ((playerId == 2 || playerId == 3) && variantKey == VariantIdentities.RangerKey && result > 0 &&
                    outcome.StartsWith("native", StringComparison.Ordinal)) nativeArcherPurchases++;
            }
        }

        internal string Describe()
        {
            lock (gate)
            {
                var text = new System.Text.StringBuilder();
                foreach (KeyValuePair<string, int> pair in outcomes) text.Append(text.Length == 0 ? "" : ",").Append(pair.Key).Append('=').Append(pair.Value);
                return "stage=" + stage + "; paidGlobal=" + (receipt?.UnitGlobalId ?? 0) + "; transformed=" + transformed +
                    "; nativeArcherPurchases=" + nativeArcherPurchases + "; hookActive=" + runtime.Active +
                    "; observed=" + runtime.ObservedCount + " converted=" + runtime.ConvertedCount + " refused=" + runtime.RefusedCount +
                    " mismatches=" + runtime.MismatchCount + "; outcomes=" + (text.Length == 0 ? "none" : text.ToString());
            }
        }

        private void Finish(bool success, string details)
        {
            if (finished) return;
            finished = true;
            Dispose();
            log.LogInfo("AI_CONVERSION_FIXTURE_" + (success ? "PASS " : "FAIL ") + details);
            complete(success, details);
        }

        public void Dispose()
        {
            finished = true;
            runtime.ConvertedUnit -= OnConverted;
            runtime.PurchaseObserved -= OnObserved;
        }
    }
}
