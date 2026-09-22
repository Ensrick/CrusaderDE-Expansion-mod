using BepInEx.Logging;
using CrusaderDE;
using SHCDESE.API;
using System;
using System.Reflection;

namespace RangerPrototype
{
    /// <summary>
    /// Reproduces the fresh-editor sound bug before the first editor save/reload.
    /// Loading a saved editor map raises OnLoadSave and makes the gameplay session
    /// predicate true, masking the original defect; recreating a map does not reset it.
    /// </summary>
    public sealed class HeadlessEditorCombatAudit : IDisposable
    {
        private readonly ManualLogSource log;
        private readonly RangerHudAdapter hud;
        private readonly NativeRangerRecruitment recruitment;
        private readonly RangerCombatAudioRuntime audio;
        private readonly Func<int, bool> isRanger;
        private readonly Action<int> tagFixtureRanger;
        private readonly Func<bool> gameplayEnabled, editorEnabled;
        private readonly Action<bool, string> complete;
        private readonly object engineLock;
        private HeadlessCombatAudioAudit fights;
        private bool started, done, disposed;
        private int stage, minimumTick, editorRangerClashes;
        private float deadline;

        public HeadlessEditorCombatAudit(ManualLogSource log, RangerHudAdapter hud,
            NativeRangerRecruitment recruitment, RangerCombatAudioRuntime audio,
            Func<int, bool> isRanger, Action<int> tagFixtureRanger,
            Func<bool> gameplayEnabled, Func<bool> editorEnabled, Action<bool, string> complete)
        {
            if (!UnityEngine.Application.isBatchMode || Array.IndexOf(Environment.GetCommandLineArgs(), "-nosound") < 0)
                throw new InvalidOperationException("Fresh editor combat audit requires isolated batch mode with -nosound.");
            this.log = log; this.hud = hud; this.recruitment = recruitment; this.audio = audio;
            this.isRanger = isRanger; this.tagFixtureRanger = tagFixtureRanger;
            this.gameplayEnabled = gameplayEnabled; this.editorEnabled = editorEnabled; this.complete = complete;
            engineLock = typeof(EngineInterface).GetField("threadLock", BindingFlags.Static | BindingFlags.NonPublic).GetValue(null);
        }

        public void Start()
        {
            Require(!started && !disposed, "Fresh editor combat audit already started/disposed.");
            Require(MainViewModel.Instance != null && MainViewModel.Instance.IsMapEditorMode &&
                !GameNetworkAPI.IsMultiplayerGame(), "Fresh editor combat audit must follow the disposable editor test.");
            // Both are stock editor lifecycle operations. No session predicate or
            // native state is manually reset to manufacture the regression condition.
            EditorDirector.instance.stopGameSim();
            Director.instance.SetWaitCursor();
            EditorDirector.instance.createNewMap(160, global::Enums.GameModes.BUILD, false, false);
            started = true;
            deadline = UnityEngine.Time.realtimeSinceStartup + 85;
            audio.NativeEffectQueued += ObserveEffect;
            log.LogInfo("RANGER_EDITOR_COMBAT_AUDIT created fresh unsaved editor map through stock lifecycle; awaiting actual CanInteract=false/CanEdit=true.");
        }

        /// <summary>Run on the existing disposable editor fixture before any .map load.</summary>
        public void StartExistingFreshEditor()
        {
            Require(!started && !disposed, "Fresh editor combat audit already started/disposed.");
            Require(Director.instance.SimRunning && MainViewModel.Instance != null && MainViewModel.Instance.IsMapEditorMode &&
                GamePlayerManagerAPI.Instance.IsInMapEditor() && !GameNetworkAPI.IsMultiplayerGame(), "Existing fixture is not an active native singleplayer editor.");
            Require(!gameplayEnabled() && editorEnabled(), "Existing editor is not fresh: gameplay=" + gameplayEnabled() + ", editor=" + editorEnabled());
            started = true;
            deadline = UnityEngine.Time.realtimeSinceStartup + 65;
            minimumTick = Director.instance.getSimTickCount() + 2;
            stage = 1;
            audio.NativeEffectQueued += ObserveEffect;
            log.LogInfo("RANGER_EDITOR_COMBAT_AUDIT using existing unsaved HUD-created fixture BEFORE first save/load: CanInteract=false, CanEdit=true, nativeEditor=true, MEMode=" + MainViewModel.Instance.MEMode);
        }

        public void Tick()
        {
            if (!started || done || disposed) return;
            try
            {
                if (UnityEngine.Time.realtimeSinceStartup > deadline) throw new TimeoutException("Fresh editor combat audit timed out at stage " + stage);
                if (!Director.instance.SimRunning || MainViewModel.Instance == null) return;
                Require(MainViewModel.Instance.IsMapEditorMode && GamePlayerManagerAPI.Instance.IsInMapEditor(), "Combat test left actual native editor mode.");
                Require(!gameplayEnabled() && editorEnabled(), "Fresh-editor regression condition is absent: gameplay=" + gameplayEnabled() + ", editor=" + editorEnabled());
                if (stage == 0)
                {
                    MainViewModel.Instance.HUDmain.METoggleToBuildings(null, null);
                    MainViewModel.Instance.HUDmain.NewBuildScreenMETroops(null, null);
                    hud.Update();
                    Require(hud.CustomCatalogAttached && hud.BeginRangerUnitPlacement(), "Fresh editor Ranger tile did not arm.");
                    Place(385, 420);
                    EditorDirector.instance.placeBuildingInteraction(global::Enums.eMappers.MAPPER_PEOPLE_ARCHERS);
                    Place(415, 420);
                    MainControls.instance.StopAllPlacement();
                    minimumTick = Director.instance.getSimTickCount() + 8;
                    stage = 1;
                    log.LogInfo("RANGER_EDITOR_COMBAT_AUDIT actual gates: CanInteract=false, CanEdit=true, nativeEditor=true, MEMode=" + MainViewModel.Instance.MEMode + "; Ranger/ordinary units created by editor HUD path.");
                    return;
                }
                if (stage == 1)
                {
                    if (Director.instance.getSimTickCount() < minimumTick) return;
                    fights = new HeadlessCombatAudioAudit(log, recruitment, audio, isRanger,
                        (success, details) =>
                        {
                            if (success && (editorRangerClashes == 0 || gameplayEnabled() || !editorEnabled()))
                                Finish(false, "No verified Ranger steel clash under the actual fresh-editor gate condition.");
                            else Finish(success, "fresh unsaved native editor kept CanInteract=false/CanEdit=true; verified Ranger steel command16 records=" + editorRangerClashes + "; " + details);
                        }, tagFixtureRanger);
                    fights.Start();
                    stage = 2;
                }
                fights?.Tick();
            }
            catch (Exception error) { Finish(false, error.ToString()); }
        }

        private void Place(int x, int y)
        {
            Require(GameTileManagerAPI.Instance.IsTileInsideMapBounds(x, y), "Editor combat placement lies outside native map bounds.");
            lock (engineLock)
            {
                EngineInterface.PlaceMapperItem(270, x, y, 0, 1, false, true, 0);
                EngineInterface.PlaceMapperItem(270, x, y, 0, 1, false, false, 3);
            }
        }
        private void ObserveEffect(CombatAudioEvidence evidence)
        {
            if (done || disposed || !evidence.Custom || evidence.Step.UnitType != 22 ||
                (evidence.SoundId != 65 && evidence.SoundId != 66)) return;
            if (GamePlayerManagerAPI.Instance.IsInMapEditor() && !gameplayEnabled() && editorEnabled()) editorRangerClashes++;
        }
        private void Finish(bool success, string details)
        {
            if (done) return;
            done = true;
            log.LogInfo("RANGER_EDITOR_COMBAT_AUDIT_" + (success ? "PASS: " : "FAIL: ") + details);
            Dispose(); complete(success, details);
        }
        private static void Require(bool condition, string message) { if (!condition) throw new InvalidOperationException(message); }
        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            fights?.Dispose();
            if (started) audio.NativeEffectQueued -= ObserveEffect;
        }
    }
}
