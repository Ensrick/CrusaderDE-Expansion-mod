# Headless investigation (read-only, 2026-09-20)

No game, desktop application, or UI automation was launched during this investigation.

## Existing local scripts

An exhaustive hidden/ignored-file inventory of `crusader-de-tweaker` found two relevant scripts:

- `scripts/launch_game.ps1`: edits the fullscreen setting, launches through Steam, polls for the game, and invokes Win32 window minimization. **It is not a headless runner and is unsuitable for a no-desktop-interference constraint.**
- `scripts/test_initialization_order.ps1`: parses an existing BepInEx log to check config initialization. It does not start the game.

This is bounded to that local checkout, not a claim that another task or checkout has no headless helper.

## Installed managed assembly

Mono.Cecil scanning of every method body in the installed `Assembly-CSharp.dll` found:

- No operand reference to `Application.get_isBatchMode`.
- No `batchmode`, `nographics`, or `headless` strings.
- `Platform_Multiplayer.HandleCommandline` is the only caller of `Environment.GetCommandLineArgs`.

Unity player support for command-line flags is outside `Assembly-CSharp`. The absence of game-specific checks does not prove Unity batch mode cannot work, but it also does not establish a supported simulation-only test route.

## Verified runtime entry points

- `EditorDirector.LoadCampaignMap(int mission, int difficulty)` sends game/save paths, calls `EngineInterface.loadCampaignMap`, checks `retData.errorCode == 1`, and invokes `postLoading`.
- `EditorDirector.postLoading(...)` initializes `GameData`, rebuilds `GameMap`, accesses many Noesis HUD controls, maps sprites, and starts `Director.startSimThread()`.
- `EngineInterface.loadCampaignMap(...)` calls native preinit/load methods under `EngineInterface.threadLock`, but its private `loadMap` still accesses `Director`, `GameMap`, and `EditorDirector`.
- `Director.startSimThread()` enables the pre-existing native simulation loop. Its loop calls `EngineInterface.run` and `EditorDirector.updateTick`.

Therefore a plugin smoke test should first prove that Unity/Noesis/scene initialization completes under batch mode before calling an ordinary map-load entry point. Bypassing that initialization by calling native DLL methods directly would need a separate harness and verified native initialization sequence.

## Steam relaunch behavior

`SteamManager.Awake()` calls `SteamAPI.RestartAppIfNecessary(AppID)` before `SteamAPI.Init()`. A test that simply starts the executable can therefore relaunch through Steam. A no-visible-window harness must account for this rather than assume its original batch flags survive any relaunch.

## Startup destruction check

`Director`, `FatControler`, and `EditorDirector` contain calls to destroy their own duplicate game object. The inspected classes do not contain a general BepInEx-manager cleanup. `Director` and `FatControler` also call `DontDestroyOnLoad` on their own objects. This does not explain a plugin-specific `OnDestroy` by itself.

## Focus and pause checks

A further Mono.Cecil scan of all method bodies found no focus-to-gameplay-pause route. `MyAudioManager` is the only type with an `OnApplicationFocus` callback; calls to `Application.isFocused` occur in audio/SFX methods. `FatControler.Awake()` sets `Application.runInBackground = true`. `Director.startSimThread()` resets its managed pause flag to false.

Native `game_paused` and `editor_time_paused` are separate fields in `GameData.lastGameState`, so the recruitment fixture records both alongside `Director.Paused` and simulation tick counts. A running simulation thread alone does not prove native unit AI is advancing correctly.
