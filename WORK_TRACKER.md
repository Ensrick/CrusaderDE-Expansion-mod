# Ranger request tracker — Ranger refinements and expansion, 2026-09-21

> **HISTORICAL as of 2026-09-21 evening.** Its "Current result" describes 0.2.2. The live tracker is
> `ISSUES.md`, the installed build is `installed.json`, the process is `CLAUDE.md`. Kept for the
> art-pipeline history (lighting, sword, stab-recovery decisions) that ART-* issues reference.
>
> **Current pointer, 2026-09-23:** `installed.json` records 0.8.12 GuiOnly with the Hobilar private
> atlas, twelve GUI files, ordinary-Barracks route and two-button Units-tab popup. Isolated native
> purchase/horse/link/transform/private-sprite audit `20260923-033459` passed; two-card popup and typed
> ghost arming/isolation passed `20260923-034631`. Actual Hobilar editor placement and exact-ID map
> save/load passed `20260923-041302`; visible-game acceptance and purchased-unit save/load remain
> pending. Use `HOBILAR_STATUS.md` and `HOBILAR_CLAUDE_HANDOFF.md`, not the history
> below, for the active state.

Read AGENTS.md before further work. The user controls their desktop; use only hidden background tools and scripts/test-headless.ps1 for silent windowless game checks. Never attach to or stop their game. The overnight automation remains paused; current work is explicitly requested follow-up.

## Historical 0.2.2 result

**Installed 0.2.2 GUI, awaiting user visual QA and Claude handoff.** Ordinary Barracks has one row of 14 native-art slots (seven native, Ranger, six planned, no reserves), full-body outlined donor Ranger button, compact Units-only editor popup and selected-unit portrait helper. See CLAUDE_HANDOFF.md. World atlas/audio/Tweaker unchanged. Build zero warnings; editor `20260921-165347` PASS. Recruitment/UI/payment/save/load/audio stages in `20260921-165731` PASS; combined result FAIL in known headless no-renderer motion audit. Selected portrait remains manual QA after invalid optional batch selection setup. Hold for user QA; no next feature.

Historical sections below refer to superseded 16-slot or custom-building prototypes.

**Historical MVP steering:** Ranger must recruit at the ordinary Barracks and remain in the editor popup; no new Ranger Barracks entry. The current installed candidate also adds Hobilar to those shared surfaces. Existing-AI integration and generic modded-unit configuration for CrusaderDETweaker remain separate tracked work.

User approves the Ranger's selected appearance and behavior. Preserve those assets while preparing separate bow, optional quiver/sheath and arrow-death/blood previews. Latest requested balance change is complete: Swordsman-equivalent unit melee installed after the user's game closed, with both silent gameplay and editor acceptance passing. See RANGER_STATS.md and output/swordsman-melee-update-status.json. Full expansion scope and the user's clarified Men-at-Arms role are in EXPANSION_ROADMAP.md.

- [x] Replace outgoing unit-melee x4 policy with live Swordsman-to-target damage before SE publishes Pre modifiers; explicit positive damage remains explicit; nonpositive source rows fail closed with an honest edge-case diagnostic.
- [x] Actual native Swordsman equivalence checks passed across unarmoured/armoured targets, changed live rows, downstream x1.75, explicit positive damage, ordinary controls and wounded save/load. Release build passed with zero warnings/errors.
- [x] Record current editor Rangers at75,000HP from actual logs, base15,000HP, costs, movement, bow, defenses and configured damage matrices in RANGER_STATS.md. Building attacks use the separate unchanged Archer path.
- [x] Installed through scripts/build-install.ps1 without replacing the atlas. Silent gameplay20260921-144150 and editor20260921-144341 both PASS. Actual natural RANGER_MELEE_RESOLVED state106 logs show50againstSwordsman and100againstArcher before SE Pre events.
- [x] Preserve approved atlas/icon hashes; previous DLL/info and art hashes are in output/pre-swordsman-melee-install. Headless jobs finished and stopped only their own test processes.

## New requests: isolated Ranger previews and expansion

- [ ] Review slightly larger, lighter woody bow with visible draw flex; preserve hand/arrow/release timing and approved body/light.
- [ ] Identify the perceived small sheath; donor back shell is a quiver, so its optional enlargement must be labelled separately.
- [ ] Review separate authored arrow-death2 backward fall, chest-attached1.15x donor arrow and late blood pool. Preserve existing melee motion.
- [ ] Add blood-only comparison for the approved melee fall's final two poses/corpse.
- [ ] If selected, bake all8facings and integrate ranged/melee death selection and corpse persistence; current previews are not installed or runtime-validated.
- [ ] Extend recruitment/catalog architecture beyond the hardcoded7native buttons; inspect compact/paged comparison and implement exact selected-building purchase routing with shared registration.
- [x] Record complete requested unit, structure, AI/AIV, profile and siege scope in EXPANSION_ROADMAP.md. User confirmed Men-at-Arms cost spear+leather+sword and remain more expensive/sturdy while Spearmen retain a useful cheap role.
- [x] Read-only actual donor inventory for SC2/SH3/SH2, including high-detail cavalry/horse/weapon sources. At this historical checkpoint SH2 Granny import was unproven; the later installed Hobilar candidate proves that path for `light_cavalry`, without proving every SH2 donor.

Installed private plugin: `C:/Program Files (x86)/Steam/steamapps/common/Stronghold Crusader Definitive Edition/BepInEx/plugins/RangerPrototype`.

Current final art: `output/ranger-balanced-raw`, `output/ranger-balanced-frames`, `output/ranger-atlas-balanced`: 1,232 semantic poses, 1,392 mapped entries, 2,048×8,192 atlas, PPU82. All asset checks passed. Selected `balanced-v6` lighting, `readable-v3` sword and hit8 alternate-melee metadata are installed with the matching runtime and icon. Both native movement banks remain supported. The selected512 cloth source is `output/team-color-audit/proposals/ranger-neutral-cloth-512-shoulder20-cool.png`; no normal map.

Historical Ranger handoff: FOLLOWUP_REVIEW.md. Historical overnight handoff: MORNING_REVIEW.md; detailed overnight history and failed-test diagnoses: WORK_LOG_2026-09-21.md. The earlier cream/soft preview was rejected and was never installed. For current Hobilar work use the status/handoff documents named above.

## Follow-up: cloth contrast review

The user liked the sharper overnight preview but found it too white, with less shadow/texture than the Swordsman. The following bounded trials preceded the selected final bake; they are retained as history.

Two bounded, four-facing material previews are in `output/cloth-contrast-review`: `gentle` and `moderate`. Both keep the existing lighting, sharpness, camera, native team mask and ground shadow. Only the existing cloth material curve changes: shaded and middle tones deepen; upper material tones remain exact. `prepare_ranger_cloth_contrast.py` reproduces the source variants, and `review_ranger_cloth_contrast.py` builds comparisons and validation. These are review candidates, not a full export or installed update. The prior gameplay/audio/save-load results still describe the installed overnight version.

The cloth-only adjustment proved too subtle. A further `directional` preview lowers fill/ambient and slightly narrows the frontal key; shaded cloth is visibly stronger while whites remain clean. All preview alpha, masks, pivots and ground shadows are exact. See the comparison script/report for the allowed lighting changes.

Latest user decision supersedes those trials: **between installed lighting and the65-degree higher-light preview, with slightly deeper outfit shadows**. Selected `balanced-v6`: key(-195,-280,615),energy3,250,000,size160; fill700,000; ambient.18. Sharpening stays unchanged. The four-facing candidate is verified between both endpoints; shaded cloth141/140/144 and bright223/223/228. Full bake target is `output/ranger-balanced-raw`, `output/ranger-balanced-frames`, `output/ranger-atlas-balanced`. Earlier partial `ranger-followup-raw` and `ranger-overhead-raw` were deliberately stopped after user steering; they are not final assets.

## Follow-up: second attack and sword readability

The user reports other occasional twitchiness, specifically a much shorter second attack with a truncated-looking post-stab recoil. They also want the blade clearly visible: slightly thicker, with metallic shine and distinct light/dark faces like the native Swordsman's. Preserve body size/camera; body enlargement is not needed to fix the blade.

- [x] Extend exact Ranger alternate post-stab recovery. Root cause: only8 native updates for recovery versus primary32. The16-update wind-up now leads into32 recovery updates; full alternate48 equals primary. Installed runtime passes gameplay120947 and editor121216.
- [x] Verify damage cadence, ordinary-unit isolation, recovery duration/continuity, death-delay restoration and actual clash records. Gameplay120947 proves completed48/32 cycle,24 ordered poses, finalpose held4 updates with the older hit16 art, recovery/baseline/ordinary damage intervals30/62/98 all1 update, and native death delay2. Editor121216 also passes fresh-editor audio and identity/palette/save checks.
- [x] Smooth the extended recoil by redistributing its existing24 samples: hit16→8, eight wind-up plus16 recovery poses, all held2 updates. Final-art gameplay123309 proves a completed48/32 cycle and actual finalpose held2updates. Damage, impact and sound timing remain unchanged. Atlas metadata gates the selector, and old hit16 metadata remains supported.
- [x] Review and install blade-only Y1.45/X1.20 widening with original length/grip/guard and a separate material using the actual512 sword texture. Selected `readable-v3` improves bright/dark facets; full geometry audit confirms only the blade/shadow changed.
- [ ] Retain unspecified occasional twitchiness as a future observation item; do not claim every animation is fixed based only on the identified stab.

`output/stab-recovery-review` contains old/extended offline timing models at an explicitly assumed40Hz. They are not gameplay captures or evidence that the runtime change is installed.

Final sword choice is `readable-v3`: blade-only width1.45/thickness1.20, unchanged length/grip/guard, actual512 source, neutral/cool reflectance and a less rough surface. True-metal-heavy candidates darkened some facings; the selected treatment gives clearer bright/dark facets without clipped pixels in the bounded blade samples. Renderer preserves per-polygon material slots across beauty/mask swaps. New blade geometry recomputes its shadow, retaining the approved projection style; all non-blade shadow geometry remains exact.

## Every request

- [x] Additive Ranger and separate Ranger Barracks, preserving original units/buildings; exact global identities and recruitment origins survive editor/game saves.
- [x] Compact custom editor/unit/building/recruitment GUI; real animation-frame icon. Separate expandable custom catalogs remain available.
- [x] Preserve approved30° camera, facing(3-nativeDirection)%8,PPU82 and192/366pixels/world scale.
- [x] Preserve approved geometric shadow: posed-mesh union, projection(.035,-.09),alpha149. Anchors and non-blade shadow geometry remain exact; the widened blade has its correctly recomputed shadow.
- [x] Remove outline; fuller/direct lighting, cleaner white cloth, more color and interior sharpening. Actual512source replaces earlier256texture. Complete1232pose validation passes.
- [x] Native-compatible team-colored cross and upper sleeves. Packed donor alpha corrected; actual native palette retained.144live palette cases across8owners passed.
- [x] Sample native units, especially Swordsman:46families×8facings=368native color/mask pairs, strict cloth comparison and final matching preview pixels saved.
- [x] Smoother melee:24forward samples per variant include full donor recovery. Final natural-combat test observed all24primary+24alternate samples including23.
- [x] Brisk16-pose gait at2cycles/native cycle. Both native movement banks supported. Final test observed all16poses and4tiles of real travel in one native move leg.
- [x] Shooting timing researched: preserve the8draw poses and short3-key donor release, synchronized to native projectile phase. More early-release poses would desynchronize the shot.
- [x] Steel clashes in Ranger–Swordsman and Ranger–Ranger. Actual positional native145/65/66 records passed in gameplay AND a fresh editor with CanInteract=false/CanEdit=true. Ordinary controls unchanged.
- [x] Actual death fall before corpse. Authored shared SC2 death clip exists; route actual113/114 death blocks correctly. Final test observed24Ranger+24ordinary poses through both110corpse/fade states. No ragdoll introduced.
- [x] Balance/equipment retained:24gold+bow+sword+peasant; tested default15,000HP,4×Archer melee,~90%movement. Native bow stats. Missing-sword rejection, exact payment, wounds and save/load passed.
- [x]65original English Ranger voice clips retained; exact delayed/group/mixed-selection native routing passed. Native bow effects retained. No audible playback was performed.
- [x] Overnight work persisted with a durable checklist and continuation. The heartbeat is PAUSED; no more background work is needed unless the user requests changes.
- [ ] User visual/audio review of installed candidate. This is subjective acceptance, not a blocker for completed authorized implementation.

## Current final evidence

- `output/headless-tests/20260921-123309-result.json`: PASS final hit8 gameplay/recruitment/audio/motion/death. Complete48/32 alternate cycle,24ordered poses, finalhold2; damage intervals30/63/98 all1update; both24pose deaths/corpses/native delay2.
- `output/headless-tests/20260921-123448-result.json`: PASS final editor/identity/palette/fresh-editor audio/save/deletion;144palette cases across8owners and96+96sprite-isolation cases.
- `output/ranger-atlas-balanced/validation.json`: exact packed pixels,pivots,mapping,mask/cutaway,no clipping,hit8metadata/actualsource-time agreement.
- `output/ranger-balanced-frames/colour-validation.json`: all1232poses; nooutline; original512texturealpha; exactnon-blade shadows. Seven silhouette flags independently resolved as blade-only enlargement, not body drift.
- `output/ranger-balanced-review/`: compact final native/previous/selected comparison and palette strip; all192alternate times exactnewplan and1040other times unchanged.
- `output/balanced-risk-audit/`: blade/silhouette and worst-highlight review; maximum1.672%fully-white/1.895%near-white bodypixels, localizedclothhighlights.
- `output/ranger-balanced-animation-review/`: primary/alternate front/side GIFs and contacts; assumed50Hz, offline only.
- `output/followup-installed-manifest.json`: all72installed/source files hash-equal, including65originalvoiceclips; final test/evidence hashes.
- `output/pre-stab-recovery-install`: earlier DLL/info/atlas backup; `output/pre-overnight-install` retains full earlier assets/icon.

## Historical overnight evidence

- `output/headless-tests/20260921-014818-result.json`:PASS full gameplay/recruitment/audio/motion/death with final atlas and runtime.
- `output/headless-tests/20260921-014457-result.json`:PASS final-art editor/identity/palette/fresh-editor audio/save/deletion. Only gameplay-test harness camera/path setup changed afterward; production code/art unchanged.
- `output/ranger-atlas-final/validation.json`:exact packed pixels,pivots,mapping,mask/cutaway,no clipping.
- `output/ranger-final-frames/colour-validation.json`:nooutline,exact original512alpha,all720prior geometry/shadow references,all1232final body+shadow alpha/masks; zero silhouette flags. Maximum fully-white body2.0815%,near-white2.1258% in elevated volley poses; inspected and recorded honestly.
- `output/color-detail-review/visual-schedule-geometry.json`:all512new frames preserve scale/anchor and have no clipping.
- `output/overnight-installed-manifest.json`:installed/source hashes and final test pointers.
- Original installed DLL/atlas/icon/info backup: `output/pre-overnight-install`.

## Known limits to retain

Singleplayer only; native Archer and Stone Barracks per-instance carriers rather than new enum/table entries. Ranger Barracks still has native Stone Barracks art. Crouching, height-fall and certain rare actions remain approximations. Normal-map orientation remains unverified and normals are not installed. User-approved camera/size/shadow stay fixed. Any NEW ragdoll is preview-only until user approval. Do not claim audible listening or visible gameplay testing.

## Continuation

No duplicate render or test is needed. Hourly heartbeat id `ranger-overnight-refinement` is PAUSED. If the user requests refinements, preserve all prior requirements and use the retained sources/previews/evidence rather than restarting extraction. Do not touch other projects or automations.
