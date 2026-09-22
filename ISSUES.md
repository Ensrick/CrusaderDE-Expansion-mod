# Local issue register

**User visual QA of 0.2.6 (2026-09-21 evening):** all art assets look good and are in place. Three small GUI defects reported, tracked below as GUI-01..03; they are the next cohesive change. No new feature before they are fixed and re-checked.

**0.2.8 installed (2026-09-21):** GUI-01 + GUI-03 fixed together (one sprite, one code path - shipping the shield without the size fix would have left an oversized Ranger on the new plate). GUI-02 is the next build. Awaiting the user's in-game look at a selected Ranger.

## User-reported GUI defects (0.2.6) — next cohesive change

| ID | Status | User report | Notes for the fix |
|---|---|---|---|
| GUI-01 | Installed 0.2.8; QA pending (`20260921-204219`) | The **shield background** that native units show behind the portrait on the selected-unit HUD is missing when a Ranger is selected. | **Root cause found:** every `*Selected` button in `HUD_Troops.xaml` is 45x86 with `Sprite1` = native `UI-Buttons K<odd>` and `Sprite2`/`Sprite3` = `K<even>`, and each K sprite is a *single* 100x190 image holding the stone plate **and** the figure - the plate is not a separate layer. 0.2.6 replaced those with a transparent cut-out, deleting the plate. Fixed by compositing the Ranger onto a plate recovered from native art (`scripts/build-ranger-troop-shield.py`). Also stopped writing `Sprite4`, which the native XAML leaves unset. |
| GUI-02 | Installed 0.2.9; QA pending (`20260921-210355`) | The Ranger icon on the **Barracks screen** is a **tad too big** relative to the native portraits. | **Quantified:** natives size from real source dimensions x a shared `34/133` scale; at that scale native card *bodies* span 34.3 (Knight) to 45.2 (Spearman), mean 39.1, Archer 39.4 - while the hand-set `31x58` Ranger rendered its body at **47.7**, taller than every native. Now body-matched to the native Archer: **25.8 x 47.9**. Foot baseline unaffected (image is bottom-aligned in the 34x82 viewport). |
| GUI-03 | Installed 0.2.8; QA pending (`20260921-204219`) | The Ranger icon on the **troop selection bar** (selected-unit HUD) is a **good bit too big**. | Same root cause as GUI-01, so fixed together: a 112x208 full-body image uniform-fit into the 45x86 button rendered at ~45x84, nearly the whole button. Now composited at the native archer's own **body** height (measured body-to-body so the Ranger's raised bow does not eat its stature): **28.8 x 53.6** logical, body at the native 44.1. |

**Latest GUI state (2026-09-21):** Installed 0.2.6: 14 native-art slots in one horizontal row, exactly seven stock + Ranger + six planned, zero reserved. All stock portraits use one shared source-pixel scale and aligned feet; the Ranger Barracks button uses an AI-adjusted lower-angle portrait based on the user's render, with transparent background, subtle native-style silhouette outline and brighter hover variant. Its measured display size is 31×58. The first lower equipment recess has its missing half-shadow restored, Champion is the final planned slot, and Ranger hover activates both bow and sword highlights. `RANGER_BARRACKS_UI_PASS`, `RANGER_BARRACKS_HOVER_PASS`, recruitment, payment, save/load and audio stages passed `20260921-191501`; the overall run failed in the known headless no-renderer motion audit. Selected-unit art helper is installed but awaits manual QA. Earlier editor `20260921-165347` passed, with no editor behavior changed here. See CLAUDE_HANDOFF.md and runtime-research/SELECTED_UNIT_PORTRAIT_AUDIT.md.

**Historical 0.2.1 GUI:** Superseded by the installed 0.2.6 Barracks GUI. Follow QA_PLAN.md and CLAUDE_HANDOFF.md. AI/config/world-art refinements remain staged or pending. The temporary standalone editor layer is retired. No new feature before this QA.

Updated 2026-09-21. This is the active priority record; the workspace is a local git repo (no remote) since 2026-09-21. Stable local issue IDs preserve the complete request list and can be transferred to a remote tracker later. `EXPANSION_ROADMAP.md` retains the detailed roster and design decisions.

Status vocabulary (the column is the truth): `Open` -> `In progress` -> `Installed <version>; QA pending (<headless stamp>)` -> `Verified <version>` or `Reopened: <user's words>`. Only the user's in-game verdict moves a row to Verified.

## Process (PROC) items

| ID | Status | Item |
|---|---|---|
| PROC-01 | Deferred | Rename plugin GUID/folder `RangerPrototype` -> a `CrusaderDE-Expansion-mod` identity. It is a migration (plugin folder, BepInEx config keys, `installed.json` file set, save compatibility of any persisted identity keys must be checked), not a version bump. Do it as its own version when the user asks. |
| PROC-02 | Fixed in source, ships with 0.2.7 | BepInPlugin attribute version drifted (0.2.5) from `info.json` (0.2.6). `runtime/PluginInfo.cs` is now the single source; the installer's IL audit fails on any future drift. |
| PROC-03 | Done 2026-09-21 | Five ad-hoc install scripts replaced by `scripts/install.ps1` (build, zero-warning gate, IL audit, approved-asset validation, backup + hash-verified copy + rollback, `installed.json` manifest, `output/install-history.jsonl`). |
| PROC-04 | Done 2026-09-21 | Remotes created, both **private**: `origin` = GitLab `ensrick7/CrusaderDE-Expansion-mod`, `github` = GitHub `Ensrick/CrusaderDE-Expansion-mod`. Push both on every commit. History was rewritten to one clean root commit so the donor audio never existed in it; local paths and the user name are scrubbed. |
| ASSET-01 | Blocked on a design choice 2026-09-21 | Ship the donor audio **compiled in, not as loose `.wav` a subscriber can copy out** (user instruction). **Blocking finding:** the audio cannot be played from memory - `RangerAudioRuntime.PlaySpeech` hands a **file path** to `MyAudioManager.Instance.PlaySpeech(channel, "*", path, ...)`, and the engine loads from disk. So "compiled in" has to mean embedded as assembly resources (or a single packed container) and **unpacked to a cache directory at first use**, which still puts real files on disk at runtime - just not in the shipped package. Decide that trade-off before implementing; it is a release gate, not a gameplay defect, and a mistake here silences the Ranger. Verifiable by the existing headless voice + combat-audio audits. |

## Current MVP — supersedes the separate Ranger Barracks design

| ID | Status | Work and acceptance |
|---|---|---|
| MVP-01 | Installed; user QA 2026-09-21: art in place, see GUI-01/03 | Recruit Ranger from the **ordinary European Barracks**. Remove the Ranger Barracks build and editor cards. Retain the Ranger editor popup as **one small Ranger button, visible only on the actual Units tab**. Charge one bow, one sword, gold and a peasant exactly once; all seven original units remain available. Preserve old maps and units, including old prototype buildings. Test recruitment from the ordinary building and save/load. |
| MVP-02 | Installed; user QA 2026-09-21: layout approved | Exactly **14 slots in one row** within the native Barracks image: seven stock + Ranger + Conscript, Men-at-Arms, Hobilar, Sergeant-at-Arms, Templar, **Champion** disabled in the last slot. **No reserved slots.** Retile original stone arches; preserve equipment/right art apart from the first native recess shadow repair, live native bindings/rally. Implemented units use configured cost order; unpriced future units have provisional anchors. Headless measured layout/portrait-scale/purchase stages passed `20260921-181840`; in-game look remains user QA. |
| MVP-03 | Installed 0.2.6; user QA: art approved, size slightly large (GUI-02) | The user's downloaded Ranger portrait was the edit target for built-in image generation; the true 15° donor render was a camera reference. The result is an approximate lower-angle portrait, not a measured 15° 3D camera. `scripts/process-ranger-ai15-icon.py` removes faint color speckles from transparent edges, adds a restrained warm-dark silhouette outline and produces normal/hover icons. Installed at measured 31×58 inside the ordinary Barracks row; see `output/ranger-user-icon/ranger-ai15-native-comparison.png` and `output/ranger-ai15-icon-installed.json`. The full-resolution transparent master and 896×1200 match of the user's download are retained. The older level-camera and clean donor-15° sources remain fallback assets. Stock portraits retain their relative scale and aligned feet. |
| MVP-07 | Installed; visual QA pending | Ranger hover switches its portrait to a native-style brighter variant and highlights **both bow and sword** equipment requirements. Leaving Ranger or moving to Archer clears Ranger's highlights; stock portrait hover uses the native alternate sprites. `RANGER_BARRACKS_HOVER_PASS` in `20260921-181840` proves flags and image-source transitions; user should confirm visible behavior in game. |
| MVP-04 | Staged; inactive; acceptance pending | Provide an optional addon for existing AI lords, beginning with the requested Wolf and Bullseye integration. Use an explicit profile for each lord, real equipment and gold payment, and exact Ranger identity; preserve ordinary Archers. Prove that native AI recruits and commands Ranger, and that identity persists. Treat the AIV castle layout and unit roster as separate systems. |
| MVP-05 | Staged; inactive; integration pending | Extend CrusaderDETweaker with configuration files following existing conventions for **stable modded-unit IDs**, including SHC2 units and future packs. Preserve user configurations and native units. The implemented configuration MVP exposes `Enabled`, `GoldCost`, `HealthMultiplier`, `MovementPercent`, `MeleeSource` and `RecruitmentGoods`. Document those settings and test actual Ranger changes. Do not invent native enum values. Separate ranged-damage and incoming-damage matrices, multiplayer integration, trail integration and shareable profile work remain backlog. |
| MVP-06 | Done | Ranger melee uses the live Swordsman-to-defender damage row before shared modifiers. Installed and accepted by headless tests `20260921-144150` and `20260921-144341`; approved art unchanged. Structure damage remains separate and unchanged. |

## Ranger art refinements — parked at the user's MVP steering

| ID | Status | Request |
|---|---|---|
| ART-01 | Earlier preview ready; revised size pending | Make the bow **about 12% larger**, a lighter woody brown, with visible flex during the draw. The earlier 8% preview is not the revised target and is not installed. Preserve the approved camera, body, sharpness, lighting, team colours, shadow and native projectile phase. All eight facings, the full bake and runtime acceptance remain pending. |
| ART-02 | Identified; isolated preview | Make the actual hip sheath/scabbard **a little larger and thicker**: body component 10, with 11 vertices and 12 triangles, weighted to the Pelvis. The back quiver is a separate item; the optional quiver preview does not fulfil the sheath request. |
| ART-03 | Isolated preview ready | Make the chest arrow 15% larger. Add a brief reaction and backward fall using the actual `death_arrow_2` animation. Keep the approved melee fall. Ranged-only selection and corpse/save persistence remain pending. |
| ART-04 | Isolated preview ready | Add a native-style blood pool in the last one or two death poses and on the corpse, for **both the new ranged death and the approved melee death**. The existing melee comparison changes only the blood. |
| ART-05 | Observe | Investigate unspecified occasional animation twitchiness. The identified second-stab/recovery issue is already fixed; that fix does not establish that every action is correct. |
| ART-06 | Cause identified; fix pending | Slow and smooth the idle animations, especially the crossed-arms idle that snaps back to arms at the sides. The complete six-second donor clip exists; the current 16-pose sampling follows native Archer repeat/reverse tables and skips uncrossing motion. Preserve the full return motion and transitions. Separate QA change; no idle fix installed yet. |
| EDITOR-01 | Investigated 2026-09-21; needs its own build | The pre-placement mouse ghost is still an Archer. **Why it is not a quick fix:** `PrivateSpriteRuntime` binds each renderer through `TryReadContext`, which requires `TryGetUnitById` to return a unit with `r_GlobalId != 0`. The placement ghost is not a spawned unit, so it has no id and is never a remap candidate - there is no constant to change. The fix needs the native cursor/preview renderer located in the decompiled source, remapped only while Ranger placement is armed on the Units tab, and restored on disarm, without touching the ordinary Archer or any other cursor preview. Native RE, so a Fable-tier task per `CLAUDE.md`. |

## Expansion backlog

| ID | Scope | Required details retained |
|---|---|---|
| UNIT-01 | Conscript | Use the SC2 donor as an additional European unit. Costs and stats remain to be decided. |
| UNIT-02 | Men-at-Arms | Require **spear, leather armour and sword**. Make this sturdy, more expensive infantry with Swordsman melee damage, distinct from the Skirmisher. **Keep Spearmen useful** as cheap infantry. Use a team-coloured outfit with a fixed white cross. Thrown-spear behaviour remains to be decided. |
| UNIT-03 | Sergeant-at-Arms | Use the SC2 donor in a distinct roster slot. Any buff or healing mechanics need explicit rules. |
| UNIT-04 | Three Knight types | Preserve the ordinary Knight. Add the SC2 mace Templar as a specialist against heavy armour, and the SH3 two-handed sword **Champion** as a specialist against light units with Swordsman-equivalent damage against armoured units. Both new variants must mount and dismount. Champion is the user's chosen name and occupies the last planned Barracks slot. Toggling must not grant free horses or healing. |
| UNIT-05 | SH2 infantry and cavalry | Hobilar: spear, horse and leather armour. Optional SH2 Spearman skin. Prove the Granny import before claiming a working port. |
| UNIT-06 | Mounted bow and lance | Consider the SH2 Horse Archer for a Mongol-style unit, perhaps recruited at the Bedouin Stockade. A premium hybrid could use Hobilar animation and a lance if compatible. Assignment to the Khan remains undecided. Handle horse and rider motion separately, including shooting while moving. |
| UNIT-07 | Arabic units | Add the SC2 Slave Driver, Whirling Dervish and Sassanid Knight, **named Cataphract**. A whip buff, spinning area attack or charge each needs its own mechanics. |
| UNIT-08 | Brigand Camp units | Use the SH3 Outlaw as the Brigand: mace and spear, cheaper and weaker than Men-at-Arms, with spear/thrower behaviour. Consider an SH3 Ranger or Archer ranged variant and a possible Maceman. |
| UNIT-09 | Other candidates | Sapper; SC2, SH3 and Stronghold HD lord models; later SC2 versions of existing units as skins or variants. The HD Knight and Swordsman are explicitly deferred. |
| BUILD-01 | Brigand Camp | Optional player-built camp offering cheap mercenaries at a fear-factor cost. Define the penalty and its behaviour on undo, capture and save/load. |
| BUILD-02 | Economic structures | Inventory SC2 buildings missing from current DE and choose new production chains. Define workers, goods, costs, storage and pathing, plus custom build/editor pages. |
| AI-01 | SC2 lords and AIVs | Port all missing SC2 lords with new castles and unit rosters. Avoid duplicating existing DE lords. Treat portraits, voices, AIC and army logic separately from the AIV castle plan. |
| SIEGE-01 | Last phase | Implement Burning Oil and Burning Cart mechanics, plus a packable, movable Trebuchet. Cover crews, fire, deployment and saved identity. |
| API-01 | Shared compatibility | Provide an extensible registry with stable unit and building IDs, exact purchase context, shared HUD dispatch, and versioned, shareable Tweaker profiles and trail integration. Evaluate an APIShared adapter and Script Extender version compatibility; do not silently upgrade. Separate ranged-damage and incoming-damage matrices remain future configuration work. |
| NET-01 | Later gate | Prove multiplayer determinism and replication before enabling multiplayer support. The current prototype remains singleplayer. |

## Evidence links

- [Detailed roster and decisions](EXPANSION_ROADMAP.md)
- [Art preview handoff](RANGER_EQUIPMENT_DEATH_REVIEW.md)
- [Measured UI capacity and required APIs](UI_CAPACITY_RESEARCH.md)
- [SH2 import research](SH2_IMPORT_RESEARCH.md)
- [Current Ranger stats](RANGER_STATS.md)
- [Day-to-day implementation tracker](WORK_TRACKER.md)

Do not resume the paused overnight automation, launch visible applications, or discard pending requests when reprioritizing. A future-unit slot does not establish that its model or gameplay has been implemented.
