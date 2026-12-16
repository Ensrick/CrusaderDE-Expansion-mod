# CrusaderDE Expansion mod

New units for Stronghold Crusader Definitive Edition (Script Extender + BepInEx), drawn as 2.5D
sprites rendered from 3D models: the Ranger, the Hobilar and planned Men-at-Arms, Templar and Champion.

- **Licence:** MIT, free ([LICENSE](LICENSE)). Third-party art keeps its own licence: [CREDITS.md](CREDITS.md).
- **Art:** every rendered sprite, portrait and review image is under `output/`, the GUI art under `ui-research/Assets/`.
- **Building and testing:** [CLAUDE.md](CLAUDE.md) (operating manual), [GRAPHICS_PIPELINE.md](GRAPHICS_PIPELINE.md), [ISSUES.md](ISSUES.md).

The notes below are the development log.

---

# Ranger and Hobilar prototype for Crusader DE

Local singleplayer development prototype using the user's Crusader 2 Ranger and Stronghold 2 Hobilar assets. The plugin lives in `BepInEx/plugins/RangerPrototype`. Extracted donor files remain local and are not a redistribution package.

**Current installed dev-QA build: 0.8.12 GuiOnly; visible QA pending.** `installed.json` is the version authority. Ranger and the typed Hobilar candidate use the **ordinary Stone Barracks menu** alongside the seven native units. The layout is **one horizontal row of fourteen slots total: seven native units + Ranger + Hobilar + five disabled future units**, with no reserved slots. It uses resized and retiled original Barracks artwork. **Standard** restores the original seven-unit interface. The compact editor popup is restricted to the European Units tab and exposes Ranger plus Hobilar when the Hobilar route passes its atlas, runtime and GUI-art preflights. There is no visible Ranger or Hobilar Barracks build card and no separate Custom Buildings menu.

This is an installed development candidate, not a release or acceptance claim. Ranger's approved world sprites, camera, scale, lighting, shadows, animation policies, balance and audio are retained. Hobilar currently inherits provisional Knight-carrier combat behavior and a provisional 30-gold price; AI hiring and mount/dismount are inactive. Read [QA_PLAN.md](QA_PLAN.md) before testing. [HOBILAR_STATUS.md](HOBILAR_STATUS.md) and [HOBILAR_CLAUDE_HANDOFF.md](HOBILAR_CLAUDE_HANDOFF.md) own the changing Hobilar QA state; [ISSUES.md](ISSUES.md) and [EXPANSION_ROADMAP.md](EXPANSION_ROADMAP.md) track remaining work.

The installed manifest records the complete Hobilar atlas and all twelve Hobilar neutral/mask GUI files. Headless run **`20260923-033459` PASS** proves one native purchase with exact gold, spear, leather and horse payment, bidirectional stable link, peasant-to-Knight transformation, typed identity and private-sprite binding. Editor run **`20260923-034631` PASS** verifies the two-card Units popup, typed ghost arming and Ranger combat/audio regressions. The separate **`20260923-041302` PASS** places Hobilar and an ordinary Knight and verifies their distinct exact identities across native editor map save/reload; it excludes the combat audit. Displayed pixels, live motion, purchased-unit save/load and stable-link recovery remain unproved.

## User testing

The user launches and operates the game. Automated work must not control the desktop, send input, change focus, or launch visible applications. See [AGENTS.md](AGENTS.md).

1. In the map editor, select the native **European Units** tab. The small **Custom** popup should contain Ranger and Hobilar cards; use its **+ / −** toggle to expand or collapse it. Switching to Buildings, Terrain or another troop category must hide it and cancel either armed custom placement.
2. Place a Ranger beside an ordinary Archer, then a Hobilar beside an ordinary Knight. Check that each custom placement ghost and placed unit uses its own art while the carrier's original ghost and unit remain native. The hidden editor fixture proved typed identities across map save/reload; every visible placement path and its pixels still need user QA.
3. In normal singleplayer gameplay, build or select an **ordinary Stone Barracks**. The **Expanded** menu should show **exactly fourteen named entries in one row, with no reserved slots**, inside the existing Barracks panel; the final planned caption is **Champion**. Check the complete soft shadow beneath Conscript, the native units' relative sizes, the Ranger's level-facing portrait and the mounted Hobilar portrait.
4. With **24 gold, one bow, one sword and an available peasant**, use the Ranger card. Check that the cost is charged once, the peasant becomes a Ranger, and the recruit reaches the selected Barracks' training grounds. Recruit an ordinary Archer from the same menu and confirm it remains ordinary with its native costs.
5. Hover Ranger: its full-body portrait should light up like a stock unit and **both bow and sword equipment boxes** should highlight. Move away and check that both boxes and the portrait return to normal. Hover a native unit afterward to check its own portrait and requirements, then use **Set rally point**. Switch to **Standard** for the original seven-unit interface and all original rally flags; switch back to Expanded.
6. Hover Hobilar and check that its portrait changes and the spear, leather armour and horse requirements highlight. With the provisional configured gold, one spear, one leather armour, an available stable horse and a peasant, attempt one recruit; verify every resource changes once, the new unit keeps exact Hobilar identity and an ordinary Knight remains independently recruitable. This is a requested test, not a recorded PASS.
7. Confirm that the five **Coming later** entries cannot recruit anything and there are no extra empty/reserved slots. Save and reload a disposable gameplay save and check the purchased units and their identities without treating that observation as established until recorded.
8. Select Ranger/Archer and Hobilar/Knight separately and in mixed groups. Custom portraits must not replace either ordinary carrier's art. These visible checks remain pending.

The installed code has exact armed-variant placement-ghost routes for Ranger and Hobilar; their visible appearance and cleanup still need user QA. The reported fast/snapping Ranger idle is separate. Normal user review is still needed for portrait readability, menu fit, Hobilar motion and audible voice/effect balance.

## Barracks roster and ordering

The expanded root is a direct child of the native RefBarracksPanel, retaining its **800 × 195** footprint. It contains **one row of fourteen 36 × 108 slots**, at **x = 11 + 39 × slot index, y = 29**, for indices 0–13. Portraits sit in **34 × 82** viewports, complete and bottom-aligned. Native source images all use the same 34/133 source-pixel scale, chosen to fit the widest Knight; the outlined Ranger portrait measures 31 × 58 in Noesis. The last slot ends at x = 554; all slots end at y = 137, above the equipment strip beginning at y = 143.

The GUI frame artwork comes entirely from deterministic cropping, resizing and retiling of the original extracted Barracks texture. The first lower equipment recess copies the adjacent original recess's interior to restore a missing half-shadow; the rest of the original equipment strip at **y = 143–195** and the right-hand panel artwork are preserved. No generated or redesigned decorations or generic green card background are used. The roster contains:

- **Installed routes/art:** Archer, Spearman, Maceman, Crossbowman, Pikeman, Swordsman, Knight, Ranger and the Hobilar dev candidate. Hobilar still requires runtime readiness and QA.
- **Disabled, Coming later:** Conscript, Men-at-Arms, Sergeant-at-Arms, Templar (mace) and Champion. Champion's proposed Stronghold 3 sword source remains provisional.

Implemented units sort by **current configured gold cost**, then equipment requirement count, then stable key. Hobilar participates in that live sort with its configured price and three requirements whenever its runtime readiness preflight succeeds; otherwise its card fails closed. Future units have no assigned live price: Conscript is first; Men-at-Arms follows Pikeman; Sergeant-at-Arms follows Swordsman; Templar follows Knight and Champion anchors the last slot. Their positions remain provisional. There are no reserved entries.

Native slots retain their original recruitment commands, availability checks, quantity modifiers and rally commands. Expanded mode suppresses **only the seven old recruitment hitboxes, seven portrait ToggleButtons and seven rally buttons**. Equipment images/counts and native cost/help/peasant text keep their live bindings and receive no opacity or hit-testing assignments. The existing frame Image swaps to the retiled native source; **Standard**, deselection and disposal restore the original source and the owned controls' saved presentation. No opaque overlay covers the equipment. The editor popup adds Ranger and Hobilar controls without consuming native editor slots and stays restricted to European Units. See [ui-research/EUROPEAN_BARRACKS_MVP.md](ui-research/EUROPEAN_BARRACKS_MVP.md) for layout and diagnostic contracts.

## Ranger behavior

The carrier remains the native Archer; the prototype assigns persistent Ranger identities by global ID rather than extending native enum/table bounds. Recruitment captures the exact peasant inside the native reservation call and records the selected ordinary Barracks as its origin. Per-unit sprite selection preserves ordinary Archer artwork.

The GUI-only build retains these accepted defaults:

| Property | Ranger behavior |
| --- | --- |
| Recruitment | 24 gold, one bow, one sword, one peasant |
| Maximum health | 1.5 × the live Archer baseline; 15,000 with the unmodified 10,000 baseline |
| Unit melee | The **live Swordsman damage row for the actual defender type**, including native/downstream modifiers |
| Movement | Targets 90% of the live ordinary Archer movement rate |
| Bow damage, range, firing schedule | Inherited native Archer behavior and live configuration |
| Incoming damage classification | Archer; Swordsman outgoing melee does not grant Swordsman armour |

Melee is **not the former four-times-Archer multiplier**. Default unit damage resolves the current Swordsman-to-target entry; explicit positive scripted damage remains explicit. Structure attacks remain a separate inherited Archer path. See [RANGER_STATS.md](RANGER_STATS.md) for engine units, measured comparisons and edge cases.

Ordinary Archer tables are restored after each scoped Ranger purchase. The separate balance save payload prevents repeated health application or healing after load. Multiplayer changes are disabled. Custom native recruitment retains engine resource/peasant checks; additional managed Tweaker recruit-cap hooks are not applied. Native binary fingerprint guards disable incompatible hooks after a game update.

Old Ranger Barracks identities, map/save payloads and native routing support remain for **legacy compatibility and explicit regression fixtures only**. There is no new-building requirement in the current workflow. Hidden legacy placement methods are not exposed by the GUI. Earlier custom-building coexistence, deletion and paid-construction tests concern that previous prototype path, not the current ordinary-Barracks interface.

## Artwork and audio

The retained atlas has **1,392 mapped entries / 1,232 semantic poses** for movement, bow actions, resting, melee and standard death. It uses the approved 30-degree camera, PPU 82, team-colored cross/sleeves, posed-mesh shadows and outline-free rendering. The GUI revision retains the approved world art; its Barracks icon is the donor `attack_front_01` render at rig yaw 0° with a **0° portrait-camera elevation**. The compact recruitment detail portrait remains the reviewed `B_raised` render. The separate selected-unit portrait helper has not yet passed visible acceptance checks.

Walking follows the native movement clock with sixteen poses per gait, supporting both native movement banks. Each melee variant has twenty-four forward poses. The accepted alternate stab uses a 48-update cycle with 32 updates of recovery and sixteen recovery poses; it retains the native impact point and unit-damage cadence. Standard grounded deaths use the existing twenty-four-pose authored fall and corpse, not a new ragdoll. Missing sitting/kneeling poses use standing idle, downward shots use level-shot poses, and rare/falling actions remain approximations.

The private voice pack contains 65 actual SC2 English clips mapped to supported native Archer events. Stock DE Swordsman swish/clash effects are routed only for Rangers; bow and arrow effects remain inherited. Silent tests verify event routing and queued effects, not audible playback quality.

See [FOLLOWUP_REVIEW.md](FOLLOWUP_REVIEW.md), [COLOUR_REFINEMENT_NOTES.md](COLOUR_REFINEMENT_NOTES.md) and [ANIMATION_SMOOTHNESS_AUDIT.md](output/color-detail-review/ANIMATION_SMOOTHNESS_AUDIT.md) for historical art/timing evidence. Extraction/render details are in [ASSET_PROGRESS.md](ASSET_PROGRESS.md) and [RESEARCH.md](RESEARCH.md); native findings are in [RUNTIME_FINDINGS.md](RUNTIME_FINDINGS.md).

## Build and background checks

Build and test the current development candidate through the canonical paths:

    dotnet build .\runtime\RangerPrototype.csproj -c Release -p:RangerBuildScope=GuiOnly
    dotnet run --project .\runtime-tests\RangerPrototype.Tests.csproj -c Release
    dotnet run --project .\ui-tests\HobilarUi.Tests.csproj -c Release
    .\scripts\test-headless.ps1 -HobilarRecruitment
    .\scripts\test-headless.ps1 -Editor

`scripts/install.ps1` is the only current installer. It audits, backs up and verifies the selected assets and refuses an existing game. Historical `install-*.ps1` and `build-install.ps1` scripts must not be used.

The test runner requires Steam already running, refuses an existing game, disables the BepInEx console and launches only Unity batch mode. It sends no desktop input and changes no display settings. Graphics-enabled batch mode is required by the installed extender; -NoGraphics is an optional diagnostic, not a visible-launch fallback. Only the runner's identified process may be stopped. Results and unique disposable maps/saves are in output/headless-tests.

## Acceptance evidence and limits

**The following evidence applies to historical GUI 0.2.1, not the installed Hobilar candidate.** The [20260921-160618 result](output/headless-tests/20260921-160618-result.json) and [log](output/headless-tests/20260921-160618-bepinex.log) distinguish completed stages from the failed downstream stage:

- **GUI/recruitment/gameplay passed:** sixteen slots, fourteen named entries, native seven commands/rally controls, actual expanded Archer/Ranger dispatch, missing-sword rejection without consumption, exact payments, native transformation, physical arrival at the selected ordinary Barracks' grounds, and gameplay save/load preserving wounds, identities, resources and recruitment origin. Layout checks inspect the real Noesis parent and bounds.
- **Balance and audio passed:** target-specific Swordsman melee comparisons, changed rows/downstream modifiers, health/movement checks, voice queue routing and four natural combat-audio pairings with ordinary controls.
- **Motion audit failed:** both original recruits were bound=False with zero rendered-frame observations. The real fight reached its health cutoff before visual evidence could be collected. Native recovery counters alone do not prove rendered recovery, gait or death. The combined result therefore correctly has pass:false; the renderer/fixture failure remains unresolved.

The separate [20260921-161038 editor result](output/headless-tests/20260921-161038-result.json) passed on 0.2.1, including the Ranger-only Units popup, no custom building, ordinary identities, sprite/palette isolation, fresh-editor audio and map save/load. Earlier baseline runs include [20260921-144150](output/headless-tests/20260921-144150-result.json) for Swordsman-row melee and [20260921-144341](output/headless-tests/20260921-144341-result.json) for editor regression. Historical asset validation checked all mappings, pixels, pivots, masks and clipping. These results do not establish 0.2.6 acceptance or subjective visual quality.

## Diagnostics and removal

The plugin logs under **Ranger Prototype** in BepInEx/LogOutput.log. Normal launches record observed Ranger frames in BepInEx/plugins/RangerPrototype/Diagnostics/ranger-frames.csv; headless runs write frame observations alongside their result JSON.

To disable the prototype, close the game and move its RangerPrototype folder outside `BepInEx/plugins`. Keep disposable test maps/saves separate. Without the plugin, the engine sees Ranger carriers as ordinary Archers, Hobilar carriers as ordinary Knights and legacy custom buildings as Stone Barracks.

