# Ranger prototype for Crusader DE

Local singleplayer prototype using the user's Crusader 2 Ranger model, animations and voices. The plugin lives in BepInEx/plugins/RangerPrototype. Extracted and rendered game assets remain local, not a redistribution package.

**Current GUI: installed 0.2.6 GuiOnly; visible QA pending.** Ranger recruitment is inside the **ordinary Stone Barracks menu**, alongside the seven native units. The layout is **one horizontal row of fourteen slots total: native seven + Ranger + six planned units, with no reserved slots**. It uses resized and retiled original Barracks artwork. The native portraits share one scale and foot baseline, preserving their original relative sizes; the Ranger card uses a transparent, subtly outlined AI-adjusted lower-angle sword-and-bow portrait derived from the user's render. The final planned slot is **Champion**. The compact editor popup remains restricted to the European Units tab. There is no visible Ranger Barracks build card or separate Custom Buildings menu.

This is an isolated GUI build. The staged AI addon and new modded-unit configuration bridge are inactive. Approved world sprites, camera, scale, lighting, shadows, animation policies, balance and audio are retained. Read [QA_PLAN.md](QA_PLAN.md) before installation; future changes require separate QA handoffs. [ISSUES.md](ISSUES.md) and [EXPANSION_ROADMAP.md](EXPANSION_ROADMAP.md) track remaining work.

The installed 0.2.6 [recruitment run](output/headless-tests/20260921-191501-result.json) logged `RANGER_BARRACKS_UI_PASS` and `RANGER_BARRACKS_HOVER_PASS`: live Noesis layout at the Ranger's measured 31×58 size, portrait/hover sources, both bow/sword requirement highlights, hover cleanup, purchase, save/load and combat-audio stages passed. The combined run failed later in the visual-motion audit because both Ranger and ordinary Archer lacked a bound headless renderer. User-visible appearance and selected-unit portrait still require QA. The prior sixteen-slot candidate and **0.2.1** [recruitment](output/headless-tests/20260921-160618-result.json) and [editor](output/headless-tests/20260921-161038-result.json) runs are historical.

## User testing

The user launches and operates the game. Automated work must not control the desktop, send input, change focus, or launch visible applications. See [AGENTS.md](AGENTS.md).

1. In the map editor, select the native **European Units** tab. The small **Custom** popup contains one Ranger card; use its **+ / −** toggle to expand or collapse it. Switching to Buildings, Terrain or another troop category hides it and cancels an armed custom Ranger placement.
2. Place a Ranger from that card and an ordinary Archer from the original palette. Save and reload the test map, then check that they retain their distinct artwork. The editor uses its existing sprite-based icon; the new recruitment portrait is separate.
3. In normal singleplayer gameplay, build or select an **ordinary Stone Barracks**. The **Expanded** menu should show **exactly fourteen named entries in one row, with no reserved slots**, inside the existing Barracks panel; the final planned caption is **Champion**. Compact captions are abbreviated; hover for each full name. Check the complete soft shadow beneath Conscript in the first lower equipment recess, that the native units keep their relative sizes, and that the Ranger faces the camera at a level angle.
4. With **24 gold, one bow, one sword and an available peasant**, use the Ranger card. Check that the cost is charged once, the peasant becomes a Ranger, and the recruit reaches the selected Barracks' training grounds. Recruit an ordinary Archer from the same menu and confirm it remains ordinary with its native costs.
5. Hover Ranger: its full-body portrait should light up like a stock unit and **both bow and sword equipment boxes** should highlight. Move away and check that both boxes and the portrait return to normal. Hover a native unit afterward to check its own portrait and requirements, then use **Set rally point**. Switch to **Standard** for the original seven-unit interface and all original rally flags; switch back to Expanded.
6. Confirm that the six **Coming later** entries cannot recruit anything and there are no extra empty/reserved slots. Save and reload a disposable gameplay save and check the purchased units and their health.
7. Select a Ranger and an ordinary Archer separately. Check the Ranger's portrait changes without changing the ordinary Archer's. The helper is installed, but this visible check is not an established pass.

The placement ghost still follows the native Archer cursor path; that separate issue is not fixed by this GUI change. The reported fast/snapping crossed-arms idle is also separate. Normal user review is still needed for portrait readability, menu fit and audible voice/effect balance.

## Barracks roster and ordering

The expanded root is a direct child of the native RefBarracksPanel, retaining its **800 × 195** footprint. It contains **one row of fourteen 36 × 108 slots**, at **x = 11 + 39 × slot index, y = 29**, for indices 0–13. Portraits sit in **34 × 82** viewports, complete and bottom-aligned. Native source images all use the same 34/133 source-pixel scale, chosen to fit the widest Knight; the outlined Ranger portrait measures 31 × 58 in Noesis. The last slot ends at x = 554; all slots end at y = 137, above the equipment strip beginning at y = 143.

The GUI frame artwork comes entirely from deterministic cropping, resizing and retiling of the original extracted Barracks texture. The first lower equipment recess copies the adjacent original recess's interior to restore a missing half-shadow; the rest of the original equipment strip at **y = 143–195** and the right-hand panel artwork are preserved. No generated or redesigned decorations or generic green card background are used. The roster contains:

- **Available implementations:** Archer, Spearman, Maceman, Crossbowman, Pikeman, Swordsman, Knight and Ranger.
- **Disabled, Coming later:** Conscript, Men-at-Arms, Hobilar, Sergeant-at-Arms, Templar (mace), Champion (proposed Stronghold 3 sword source remains provisional).

Implemented units sort by **current configured gold cost**, then equipment requirement count, then stable key. Future units have no assigned/displayed price: Conscript is first; Men-at-Arms follows Pikeman; Sergeant-at-Arms follows Swordsman; Hobilar precedes Knight; Templar follows Knight and Champion anchors the last slot. Other future positions are provisional. There are no reserved entries.

Native slots retain their original recruitment commands, availability checks, quantity modifiers and rally commands. Expanded mode suppresses **only the seven old recruitment hitboxes, seven portrait ToggleButtons and seven rally buttons**. Equipment images/counts and native cost/help/peasant text keep their live bindings and receive no opacity or hit-testing assignments. The existing frame Image swaps to the retiled native source; **Standard**, deselection and disposal restore the original source and the owned controls' saved presentation. No opaque overlay covers the equipment. The editor popup contains only one Ranger card and consumes no native editor slots. See [ui-research/EUROPEAN_BARRACKS_MVP.md](ui-research/EUROPEAN_BARRACKS_MVP.md) for layout and diagnostic contracts.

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

Use the isolated GUI build for this handoff:

    dotnet build .\runtime\RangerPrototype.csproj -c Release -p:RangerBuildScope=GuiOnly
    dotnet run --project .\runtime-tests\RangerPrototype.Tests.csproj -c Release
    .\scripts\test-headless.ps1 -Editor -TimeoutSeconds 115
    .\scripts\test-headless.ps1 -Recruitment -TimeoutSeconds 250

The dedicated scripts/install-barracks-gui-qa.ps1 verifies the GUI-only build and corrected portrait, backs up previous files and refuses an existing game. Do not substitute the broad asset/build installer for this isolated GUI change.

The test runner requires Steam already running, refuses an existing game, disables the BepInEx console and launches only Unity batch mode. It sends no desktop input and changes no display settings. Graphics-enabled batch mode is required by the installed extender; -NoGraphics is an optional diagnostic, not a visible-launch fallback. Only the runner's identified process may be stopped. Results and unique disposable maps/saves are in output/headless-tests.

## Acceptance evidence and limits

**The following evidence applies to historical GUI 0.2.1, not the installed one-row 0.2.6 build.** The [20260921-160618 result](output/headless-tests/20260921-160618-result.json) and [log](output/headless-tests/20260921-160618-bepinex.log) distinguish completed stages from the failed downstream stage:

- **GUI/recruitment/gameplay passed:** sixteen slots, fourteen named entries, native seven commands/rally controls, actual expanded Archer/Ranger dispatch, missing-sword rejection without consumption, exact payments, native transformation, physical arrival at the selected ordinary Barracks' grounds, and gameplay save/load preserving wounds, identities, resources and recruitment origin. Layout checks inspect the real Noesis parent and bounds.
- **Balance and audio passed:** target-specific Swordsman melee comparisons, changed rows/downstream modifiers, health/movement checks, voice queue routing and four natural combat-audio pairings with ordinary controls.
- **Motion audit failed:** both original recruits were bound=False with zero rendered-frame observations. The real fight reached its health cutoff before visual evidence could be collected. Native recovery counters alone do not prove rendered recovery, gait or death. The combined result therefore correctly has pass:false; the renderer/fixture failure remains unresolved.

The separate [20260921-161038 editor result](output/headless-tests/20260921-161038-result.json) passed on 0.2.1, including the Ranger-only Units popup, no custom building, ordinary identities, sprite/palette isolation, fresh-editor audio and map save/load. Earlier baseline runs include [20260921-144150](output/headless-tests/20260921-144150-result.json) for Swordsman-row melee and [20260921-144341](output/headless-tests/20260921-144341-result.json) for editor regression. Historical asset validation checked all mappings, pixels, pivots, masks and clipping. These results do not establish 0.2.6 acceptance or subjective visual quality.

## Diagnostics and removal

The plugin logs under **Ranger Prototype** in BepInEx/LogOutput.log. Normal launches record observed Ranger frames in BepInEx/plugins/RangerPrototype/Diagnostics/ranger-frames.csv; headless runs write frame observations alongside their result JSON.

To disable the prototype, close the game and move its RangerPrototype folder outside BepInEx/plugins. Keep disposable test maps/saves separate. Without the plugin, the engine sees its carrier units and any legacy custom buildings as ordinary Archers and Stone Barracks.

