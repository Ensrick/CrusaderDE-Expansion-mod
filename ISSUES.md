# Local issue register

**User visual QA of 0.2.6 (2026-09-21 evening):** all art assets look good and are in place. Three small GUI defects reported, tracked below as GUI-01..03; they are the next cohesive change. No new feature before they are fixed and re-checked.

**0.2.8 installed (2026-09-21):** GUI-01 + GUI-03 fixed together (one sprite, one code path - shipping the shield without the size fix would have left an oversized Ranger on the new plate). GUI-02 is the next build. Awaiting the user's in-game look at a selected Ranger.

## User-reported defects (0.2.9 session, 2026-09-21)

| ID | Status | User report | Notes for the fix |
|---|---|---|---|
| GUI-05 | Installed 0.3.0; QA pending (`20260921-213513`) | **"I can't buy rangers, they stay greyed out, even when I have the required resources."** | **Not a resource check.** Their `LogOutput.log`: `Failed to apply auto-hook for x64 detour at ...AEFBF540` (`archerRva 0x13F540`) thrown out of `NativeRangerRecruitment.Initialize` *before* `initialized = true`; `CanRecruit` returns false whenever `initialized` is false. The detour pair only powers custom rally routing, so it no longer aborts Initialize - it degrades to native rally and logs why. `InstallDetour` also raises the page to RWX first (SE's `X64InlineHook` can leave a neighbouring page read-only - gotcha #8) and, on failure, logs the VA/RVA/offset-in-page plus a `VirtualQuery` dump. **Never reproduced headlessly** (4 clean runs); the proof is the user's next windowed session. |
| GUI-08 | Installed 0.3.3; QA pending (`20260921-232610`) | **"No sound upon being hired; I believe there is a SHC2 sound wav that plays on them being recruited."** | Substitution was never broken (`arch_s1.wav -> Ranger_S1.wav` in the play log). **DE plays no Archer voice on recruitment at all** - the installed Archer has 24 files (`StreamingAssets/EnglishSpeech/Troops/Arch_*.wav`) and none is a hire/ready line, so there was no native call to intercept. The donor's `milspeech.txt` defines 27 Ranger events (484-510) and also has **no** recruit event, so `CHEER` (491, 4 variants) is used as an inference - retune via `RangerAudioRuntime.RecruitEventKey`; `GUARD`/`AGGRESSIVE` are next closest. Raised from the new `RecruitmentCompleted` event, once per batch, `force:false` so it can never cut off other speech. |
| GUI-05a | **Resolved 2026-09-21** | Why the GUI-05 detour failed. | The user's 0.3.1 windowed session logs `RANGER_RALLY_ROUTING active` - the detour installs in the real game and custom rally routing is live. Whether the page re-protect fixed it or the original failure was intermittent is unproven; the degradation path stays as the safety net. Prior analysis retained below for the record. |
| GUI-05a-notes | Reference | Superseded analysis | **Why the GUI-05 detour failed.** 0.3.0's page-protection mitigation is **refuted** by the preserved failing session: of 497 logged hook addresses, none lands on the target page `0x183AEFBF000` and none straddles into it; the only straddler is `c_game_building_set_repair_costs_wood_hook` (rva `0xB6FFD`) spilling into the *gatehouse* page. Evidence: two windowed sessions in `output/play-sessions/`, identical plugin sets/versions and map - Ranger **0.2.5 installed both detours**, **0.2.9 failed**; batch mode never reproduces it. 0.2.6-0.2.9 changed no recruitment code, so intermittent allocation is at least as likely as a regression. Leading hypothesis: PolyHook trampoline allocation pressure near the module in a windowed process (the game embeds Chromium via Vuplex, plus D3D and the ImGui overlay). Next step: one 0.3.1 windowed launch - it now logs `RANGER_RALLY_ROUTING active`/`degraded` plus, on failure, the VA/RVA/offset-in-page and a `VirtualQuery` dump. Harmless either way: recruitment works regardless. |
| GUI-06 | Installed 0.3.0; QA pending (`20260921-213513`) | **"The rangers icon in the Barracks is positioned slightly too low."** | Side effect of GUI-02: the Ranger is now shorter than every native card (47.9 vs 48.1-61.1), so on the natives' exact shared foot baseline it hugs the bottom of its arch. Lifted `EuropeanBarracksCatalog.RangerFootLift = 3.6` logical px, putting its optical centre on the natives' mean (54.4 in the 82px viewport vs 58.1). Natives keep the exact baseline. Tune the one constant. |
| GUI-03b | Installed 0.4.0; QA pending (`20260921-233413`) | **Cards should carry no text; name + cost should appear on mouse-over instead.** Natives already do this; the Ranger and the six planned units do not. | Remove `CompactCaption`/`Label` from every card (`EuropeanBarracksView`, the `Implemented` and planned branches both add a caption). Then drive a hover popup for the Ranger and all six planned entries, matching the native right-hand detail behaviour that `RANGER_BARRACKS_HOVER_PASS` already exercises for the Ranger portrait. Costs must be shown for the planned units too, which means `BarracksEntryPrice` needs real values for them, not just provisional anchors. |
| GUI-07 | Open - next build | **The per-unit rally-point control is missing from the new Barracks screen.** Wanted **centred above each unit's icon**, in the space between the arch top and the icon; there is an existing icon for setting it. | The 14-slot layout deliberately suppresses the seven native rally controls (see `CLAUDE_HANDOFF.md`). Re-add one per card using the native rally sprite, centred horizontally over the portrait viewport. Note the card is 36x108 with a 34x82 portrait viewport starting at the top, so the free band is *above* the viewport - the lift from GUI-06 eats 3.6px of it, check they do not collide. Related but distinct from GUI-05's rally *hook*: with that hook degraded, a Ranger's rally falls back to native Archer behaviour even once the control exists. |
| UNIT-04a | Costs recorded 2026-09-21 | Templar and Champion costs, for the GUI-03b popups. | **Templar = 4 Heavy Armour + 1 Mace. Champion = 4 Heavy Armour + 1 Sword.** |
| UNIT-04b | Design recorded 2026-09-21 (FYI, not scheduled) | Mount/dismount for the two knight variants. | Needs a **stable with horses**. Mounting **costs a horse**; dismounting **returns that horse to the stable**. Unlike SHC2 the horse does **not** add to the unit's health and **cannot die**. Mounted stats are identical to foot except **higher speed - faster than foot, slightly slower than a regular Knight**. |

## Earlier user-reported GUI defects (0.2.6)

| ID | Status | User report | Notes for the fix |
|---|---|---|---|
| GUI-01 | Installed 0.2.8; QA pending (`20260921-204219`) | The **shield background** that native units show behind the portrait on the selected-unit HUD is missing when a Ranger is selected. | **Root cause found:** every `*Selected` button in `HUD_Troops.xaml` is 45x86 with `Sprite1` = native `UI-Buttons K<odd>` and `Sprite2`/`Sprite3` = `K<even>`, and each K sprite is a *single* 100x190 image holding the stone plate **and** the figure - the plate is not a separate layer. 0.2.6 replaced those with a transparent cut-out, deleting the plate. Fixed by compositing the Ranger onto a plate recovered from native art (`scripts/build-ranger-troop-shield.py`). Also stopped writing `Sprite4`, which the native XAML leaves unset. |
| GUI-02 | Installed 0.2.9; QA pending (`20260921-210355`) | The Ranger icon on the **Barracks screen** is a **tad too big** relative to the native portraits. | **Quantified:** natives size from real source dimensions x a shared `34/133` scale; at that scale native card *bodies* span 34.3 (Knight) to 45.2 (Spearman), mean 39.1, Archer 39.4 - while the hand-set `31x58` Ranger rendered its body at **47.7**, taller than every native. Now body-matched to the native Archer: **25.8 x 47.9**. Foot baseline unaffected (image is bottom-aligned in the 34x82 viewport). |
| GUI-03 | Installed 0.2.8; QA pending (`20260921-204219`) | The Ranger icon on the **troop selection bar** (selected-unit HUD) is a **good bit too big**. | Same root cause as GUI-01, so fixed together: a 112x208 full-body image uniform-fit into the 45x86 button rendered at ~45x84, nearly the whole button. Now composited at the native archer's own **body** height (measured body-to-body so the Ranger's raised bow does not eat its stature): **28.8 x 53.6** logical, body at the native 44.1. |

**Latest GUI state (2026-09-21):** Installed 0.2.6: 14 native-art slots in one horizontal row, exactly seven stock + Ranger + six planned, zero reserved. All stock portraits use one shared source-pixel scale and aligned feet; the Ranger Barracks button uses an AI-adjusted lower-angle portrait based on the user's render, with transparent background, subtle native-style silhouette outline and brighter hover variant. Its measured display size is 31×58. The first lower equipment recess has its missing half-shadow restored, Champion is the final planned slot, and Ranger hover activates both bow and sword highlights. `RANGER_BARRACKS_UI_PASS`, `RANGER_BARRACKS_HOVER_PASS`, recruitment, payment, save/load and audio stages passed `20260921-191501`; the overall run failed in the known headless no-renderer motion audit. Selected-unit art helper is installed but awaits manual QA. Earlier editor `20260921-165347` passed, with no editor behavior changed here. See CLAUDE_HANDOFF.md and runtime-research/SELECTED_UNIT_PORTRAIT_AUDIT.md.

**Historical 0.2.1 GUI:** Superseded by the installed 0.2.6 Barracks GUI. Follow QA_PLAN.md and CLAUDE_HANDOFF.md. AI/config/world-art refinements remain staged or pending. The temporary standalone editor layer is retired. No new feature before this QA.

Updated 2026-09-21. This is the active priority record; the workspace is a local git repo (no remote) since 2026-09-21. Stable local issue IDs preserve the complete request list and can be transferred to a remote tracker later. `EXPANSION_ROADMAP.md` retains the detailed roster and design decisions.

Status vocabulary (the column is the truth): `Open` -> `In progress` -> `Installed <version>; QA pending (<headless stamp>)` -> `Verified <version>` or `Reopened: <user's words>`. Only the user's in-game verdict moves a row to Verified.

## Report of 2026-09-22 (post 0.5.0). TRACKING ONLY unless marked FIX NOW

User instruction: track all of these; **fix only what has now been mentioned more than once**,
excluding anything needing image generation/editing (that is ChatGPT's). 3D geometry, materials,
animation sampling and code are mine.

| ID | Mentions | Status | Issue |
|---|---|---|---|
| ART-06 | **3rd** | **Root cause found; baking** | Idle still twitches back. The user has now given the cause precisely: **the poses do not play in REVERSE when he crosses his arms**, so the arms snap from crossed to uncrossed at the loop. My 0.5.0 fix made the 15 displayed slots evenly spaced, which removed the uneven gap but not the snap - an even one-way sweep still jumps when it wraps. Needs a ping-pong sample so the sequence returns to its own start. |
| ART-01a | **2nd** | **FIX NOW** | Bow does not bend **enough**. Wanted: a noticeable bend on **every frame after the initial attack frame**, not only at peak draw. Current peak 34.9 deg, and the bend decays fast through the loose. |
| ART-01b | **2nd** | **FIX NOW** | Bow still too **small**. x1.12 was not enough. |
| ART-01c | **2nd** (bow) | **FIX NOW** | Bow still too **dark**, and the **arrow** is dark too. Material/render, not a painted texture, so it is mine. |
| ART-01d | 1st | **FIX NOW** (bundled) | The drawn **arrow looks too small and black** - explicitly "the same issue we had and fixed with the sword", i.e. geometry scale plus a readable material. Bundled with the bow because it is the same bake. |
| ART-03 | **2nd** | **Blocked on evidence, not on work** | Needs a **separate death animation for dying to arrows**. The donor clip is already in the scene (`soldier.generic.death_arrow_1`, 69 frames / 2.27s), so the render side is ready. What is missing is **where it goes**: the native Archer index space currently maps one death block at **1176-1367** (8 directions x 24 frames) and nothing else. An arrow death needs its own native block, and the unmapped gaps (888-1175, 1368-2999) must not be guessed - guessing indices is banned for good reason. **Next step:** extend the frame-trace diagnostic to record `animationFrame` while a *native* Archer dies to an arrow, then read the block off the trace, exactly as indices 689-703 were read for the idle. That needs one play session with the diagnostic build installed. |
| ART-04 | **2nd** | Track | **No blood splats on the ground.** Previews exist for both melee and ranged deaths. |
| EDITOR-01 | **2nd** | Track | Editor **cursor preview shows an Archer frame**, and while placing, the unit is shown **walking up and to the right**. Cause known: the ghost is not a spawned unit so the sprite runtime never sees it. |
| HUD-01 | 1st | Track | Selecting a **Ranger and an Archer together shows two Archers** on the selection bar. Currently by design - a mixed selection keeps native art - but the user wants them distinguishable. |
| HUD-02 | 1st | Track | **Hovering the Ranger on the selection bar says "Select/Deselect Archers"** (author's exact wording, corrected 2026-09-22). So the string is the native *group-select verb* for the Archer row, not a bare unit name - the fix has to override that composed tooltip for a Ranger group, not just a name lookup. Same root as HUD-01. |
| AUDIO-01 | 1st | Track | Enemies killed by the Ranger **in melee use a stab death sound**, not the slicing/metallic sword death. The melee damage was switched to the Swordsman row; the **death** sound was not. |
| UNIT-05c | 1st | Track (blocking Hobilar) | **The Hobilar cannot be placed in the editor**, which is required. It is not yet a unit at all - see `HOBILAR_STATUS.md` for the seven stages. |
| AUDIO-02 | 1st | Track | **No recruit "tic" on a Ranger** - the short click every other unit makes when it pops out of the building. Almost certainly a separate native UI cue layered over the voice line rather than part of it: our recruitment plays `Ranger_S6.wav` on channel 2 directly, so whatever native call emits the tic is never reached. Find the native cue and fire it alongside, rather than baking a tic into the voice clip. |
| RALLY-01 | 1st | Track | **The Ranger's rally flag moves the Archers' rally point.** Expected: this is the known cost of `RangerHudAdapter.TrySetNativeRally`, which deliberately routes the Ranger card to the **Archer** assembly point because the Ranger has no native assembly slot of its own. It got the control on screen (GUI-07) at the price of sharing one point between the two rows. Needs a Ranger-owned assembly point, not a remap. |
| REL-01 | **2nd** | **Done (branches); build split pending** | **Dev branch and public branch.** `dev` is now the working branch on both remotes and `main` is the public branch, moved only by a release merge the author has confirmed in game. Policy written into `CLAUDE.md`. Still to do at release time: make a public build actually exclude dev-only diagnostics via `RangerBuildScope`. |

### What the three FIX NOW measurements found

Each of these was a wrong diagnosis on my side in 0.5.0, corrected by measuring instead of assuming.

**ART-06, the idle twitch.** I assumed uneven slot spacing and evened the 15 slots at 0.4s. The
clip is not evenly paced: `soldier.ranger.idle_01` crosses the arms in ~0.6s, **holds crossed for
~4.7s**, uncrosses in ~0.6s, and closes exactly on its own start (loop-closure arc 0.000001 of
19.6 total, so it is a true loop and needs no ping-pong). Even time put eleven of fifteen slots
inside the frozen hold. Motion per displayed frame ranged **0.059 to 5.58 - a 95x spread**. Slots
are now spaced by arc length in pose space (15% time blended back so the hold keeps a beat):
6 frames cross, 3 hold, 6 uncross, spread **2.4x**. The return leg genuinely runs back through the
motion, which is what "they don't play in reverse when he crosses his arms" was describing.
Measured by `scripts/measure-idle-motion.py`.

**ART-01a, the weak bow bend.** Not a tuning problem. `MAX_BEND_DEGREES` was **40**, and a pose
the solver cannot reach within that limit is *rejected* and rendered **dead flat**. So the
hardest-drawn frames were the flat ones. The same poses want 70-80 degrees. Cap raised to 95 -
a cap must be headroom, never a shaping parameter - and the bow is now **braced**: the string is
cut to 93% of the unstrung tip span, so the limbs carry **18.1 degrees on every frame of every
clip** and reach **69.8** at full draw. That is the "noticeable bend on each frame after the
initial attack frame" the author asked for. Coverage: draw poses 7/8 (was 5/8), string error 0.0000.

**ART-01b, the bow still too small.** Lengthening alone *flattens* the draw - a longer bow takes a
longer string, which then reaches the nock with less limb travel (measured: limb 1.30 unbraced
peaks at 51.6 degrees against 1.12's 70.6). The brace pays that back. Limbs now x1.30 length,
x1.22 cross section: strung span **212.5** against 0.5.0's 200.2, unstrung 228.5.

## Release scope (user decisions, 2026-09-22)

**Initial release is the RANGER ONLY.** Releases go one unit at a time. The gate is
**"when the Barracks is complete"** - the Barracks GUI finished and QA'd, not the whole roster.
Work on later units (SH2 Hobilar, Spearman) is groundwork and must not enter a release build.

| ID | Status | Item |
|---|---|---|
| REL-01 | Open | **Development build and a regular build.** Two streams, as in the author's other projects: a dev build for testing and a clean-versioned release build. Nothing exists yet - `RangerBuildScope` only toggles GuiOnly. Needs a `-dev` version suffix, separate install target or plugin folder so both can coexist, and a rule that only clean versions are packaged by `scripts/package-release.ps1`. |
| AI-02 | Open - required for release readiness? user to confirm | **Integrate the Ranger into AI lords' castle AIVs and their armies** where applicable. Distinct from MVP-04 (which only staged a Wolf/Bullseye recruitment addon): this covers the AIV castle layouts as well as army rosters. |
| AI-03 | Open | **AI lords need adequate bows and swords**, through production or trade, or they can never actually field Rangers. Must cover both: a lord whose economy makes neither weapon has to trade for them. Check each lord's AIC economy/trade settings before adding Rangers to its roster. |
| AI-04 | Roster captured 2026-09-22 | **Full AI lord list**, read from `AIVLoader.cs` rather than memory. 29 base lords: `abbot, baibars, baldwin, bullseye, caliph, canary, croc, emir, frederick, jewel, kahinah, lioness, marshal, nizar, nomad, phillip, pig, rat, richard, saladin, sentinel, sergeant, sheriff, snake, sultan, surgeon, trader, wazir, wolf`. Each also has `Evrey_<name>` and `Evrey_Hist_<name>` alternate AIV sets (61 tables total). **Open question for the user:** the Ranger is a European unit, so the Arabic lords (saladin, caliph, sultan, wazir, emir, nizar, baibars, kahinah, nomad) presumably should NOT field it - confirm before any roster edit. |

## Next unit groundwork (not in the initial release)

| ID | Status | Item |
|---|---|---|
| UNIT-05a | All listed donor clips import 2026-09-22; full motion/attachment open | The pinned Python-only `blendergranny` importer loaded SH2 Hobilar rider, horse, lance and shield; rider `lc_idle_1` and horse `horse_ha_idle_look` pose at frame 12. A hidden probe imported **all 13 rider clips, 13 separately animated flag files and seven horse clips**. The idle rider is 1–39 but idle flag is 1–79; matched walk/canter/rear/death durations are promising. **Synchronized motion, equipment attachment, visual QA across every clip, sprite atlas and gameplay integration are not proven.** See `HOBILAR_CLAUDE_HANDOFF.md`. |
| UNIT-05b | User-approved white appearance/front-only cross preview 2026-09-22; production masks open | The user supplied `Gemini_Generated_Image_x08t5nx08t5nx08t.png`. Headless front/back renders of the real imported rider show its white tabard, black sleeves/trousers, red cross on the front, and a separate back-only material that removes the cross from the back; the user said the result is perfect. The red paint is only a placement guide: **front cross and spear pennant still need DE team-mask R; back mask R must be zero**. SH2 DDS alpha is specular, not team tint. No Hobilar sprites or gameplay files are installed. See `HOBILAR_CLAUDE_HANDOFF.md`. |

## Process (PROC) items

| ID | Status | Item |
|---|---|---|
| PROC-01 | Deferred | Rename plugin GUID/folder `RangerPrototype` -> a `CrusaderDE-Expansion-mod` identity. It is a migration (plugin folder, BepInEx config keys, `installed.json` file set, save compatibility of any persisted identity keys must be checked), not a version bump. Do it as its own version when the user asks. |
| PROC-02 | Fixed in source, ships with 0.2.7 | BepInPlugin attribute version drifted (0.2.5) from `info.json` (0.2.6). `runtime/PluginInfo.cs` is now the single source; the installer's IL audit fails on any future drift. |
| PROC-03 | Done 2026-09-21 | Five ad-hoc install scripts replaced by `scripts/install.ps1` (build, zero-warning gate, IL audit, approved-asset validation, backup + hash-verified copy + rollback, `installed.json` manifest, `output/install-history.jsonl`). |
| PROC-04 | Done 2026-09-21 | Remotes created, both **private**: `origin` = GitLab `ensrick7/CrusaderDE-Expansion-mod`, `github` = GitHub `Ensrick/CrusaderDE-Expansion-mod`. Push both on every commit. History was rewritten to one clean root commit so the donor audio never existed in it; local paths and the user name are scrubbed. |
| ASSET-01 | **Closed 2026-09-21 - accepted risk, will not do** | The mod ships the donor audio as loose `RangerAudio\*.wav`. The author's call: "we'll have to risk loose audio files. It's not like loose wav voice files are going to cause a stir." Embedding was investigated and does not deliver what it promises - `MyAudioManager.PlaySpeech` takes a **file path**, so embedded clips must be unpacked to a runtime cache anyway, moving the loose files rather than removing them while risking a silent unit. **No longer a release gate.** Reopen only if Firefly or a platform objects. Original analysis: | 
| ASSET-01-notes | Reference | Ship the donor audio **compiled in, not as loose `.wav` a subscriber can copy out** (user instruction). **Blocking finding:** the audio cannot be played from memory - `RangerAudioRuntime.PlaySpeech` hands a **file path** to `MyAudioManager.Instance.PlaySpeech(channel, "*", path, ...)`, and the engine loads from disk. So "compiled in" has to mean embedded as assembly resources (or a single packed container) and **unpacked to a cache directory at first use**, which still puts real files on disk at runtime - just not in the shipped package. Decide that trade-off before implementing; it is a release gate, not a gameplay defect, and a mistake here silences the Ranger. Verifiable by the existing headless voice + combat-audio audits. |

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
