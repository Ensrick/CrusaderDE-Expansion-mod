# Ranger donor asset pipeline

Updated 2026-09-20. Filesystem/background conversion only; no game files installed or modified by this pipeline. No in-game success is claimed.

## Recovered and validated

- Source: the user's installed Stronghold Crusader 2 assets, decoded/extracted into this workspace. No donor assets are intended for redistribution.
- Ranger mesh: 1,379 vertices, 1,852 triangles, 23 weighted bones, original diffuse UVs. Weights sum to approximately one; indices and floating-point values validate.
- Corrected a skeleton bug in the earlier bind-pose scene: Vision quaternions require conjugation when converted to Blender's convention. Accumulated bind matrices multiplied by the file's inverse-bind matrices now differ from identity by at most **0.0006453**, rather than errors exceeding 200.
- `read_ranger_animations.py` independently decodes the observed uncompressed Vision VBIN/ANIM/BANI format. It validates chunk closing tags/lengths, the version, bone counts, strictly increasing key times, finite values, and unit quaternions.
- `soldier_master_02.anim` contains **15 Ranger clips**, decoded into `output/ranger-animations.json`. It has a 28-bone source skeleton; the importer maps the Ranger mesh's 23 bones by name.
- `output/ranger-animated.blend` contains all 15 native Ranger actions. Walk, bow drawing, and melee were rendered and visually inspected: the model moves coherently and its skinning and UVs look correct.
- The donor's separate Ranger bow was recovered (54 vertices, 76 triangles). Its attachment to `Bip01 Prop2` is inferred and visually plausible; comparison with the donor game remains outstanding.
- The donor arrow was recovered (49 vertices, 20 triangles), with its original weapons texture. `definitions/animations.xml` explicitly attaches `ARROW` to `Bip01 Prop1` for the Ranger shooting action; `add_ranger_arrow.py` implements that attachment. Directional draw/aim/release previews now contain this prop.

## Artifacts and scripts

| Path | Purpose |
| --- | --- |
| `read_ranger_model.py` | Uses the existing unmodified third-party Vision mesh readers; now accepts optional model/output paths for rigid props. |
| `read_ranger_animations.py` | Validated standalone native-animation decoder. |
| `build_ranger_scene.py` | Mesh, packed texture, corrected skeleton and weights. |
| `build_ranger_animations.py` | Imports all 15 actions and creates diagnostic renders. |
| `export_ranger_frames.py` | Configurable orthographic, directional, semantic frame rendering; optional candidate team masks. |
| `validate_ranger_frames.py` | Checks alpha bounds, masks, counts and image sizes; creates a labeled contact sheet. |
| `pack_ranger_atlas.py` | Crops sprites, preserves ground anchors, packs PNGs and writes the extender's multi-frame JSON schema. Native names require an explicit supplied mapping. |
| `add_ranger_arrow.py` | Adds the actual donor arrow at its XML-specified joint, initially hidden. |
| `prepare_native_expansion.py` | Writes explicit native coverage and donor retiming plans, then merges source frame manifests. |
| `validate_native_expansion.py` | Checks all expanded renders and optional packed atlas, including exact source pixels and pivots; creates the expansion contact sheet. |
| `output/ranger-animated.blend` | Animated donor Ranger with original packed texture. |
| `output/animation-preview/` | Nine 512px diagnostic renders and bind/action validation JSON. |
| `output/ranger-frames/` | Semantic 8-direction idle, walking, bow-draw, release and melee frames, plus candidate masks. |
| `output/ranger-direction-contact-sheet.png` | Diagnostic contact sheet, explicitly labeled provisional. |
| `output/ranger-atlas-semantic/` | Packed semantic atlas; its names do not target any native sprite group. |

The vendor parser remains under `vendor/zhufile-release` with its original MIT/public-domain dual-license notice. No vendor code was copied into the new animation decoder or modified.

## Rendering contract

The camera is a **provisional 30-degree elevation**, orthographic, with the character turned in eight 45-degree steps and the camera/lights fixed. This is a diagnostic candidate, **not the verified original Crusader DE camera or lighting**.

The first 160px render pass clipped 16 raised-bow frames. The final export uses a 192px square, orthographic scale 366, and target height 120 to add transparent margins without changing the character's pixels-per-world-unit. Ground anchors are measured with Blender's camera projection and retained through cropping. Frame rectangles in packed JSON use Unity's bottom-left coordinate convention; PNGs retain ordinary top-left image storage. The semantic atlas initially used PPU 64, matching the extracted DE reference metadata; native prototype atlases use **PPU 82** to match apparent body size, as explained below.

Each direction contains one idle frame, eight walk samples, eight bow-draw samples, two release samples and eight melee samples: **216 color frames plus 216 mask frames**. Gaits omit a duplicate final looping sample; attacks include both ends. This sampling is provisional and must be resampled to DE's actual animation ranges and attack timing once mapped.

The candidate team mask is `1 - diffuse alpha`: the source alpha isolates the shoulder panels and chest cross. This is strong visual evidence for a team-color channel, but the donor game's shader behavior has not been verified. Mask images show white tint regions, black untinted mesh and transparent background.

## Remaining work before usable game sprites

1. Complete DE's native frame ranges and separate alternate poses. The verified primary subsets are described below. The runtime tries an alternate entry first, then the corresponding primary donor entry; only indices lacking both fall back to the original sprite.
2. Calibrate angle, apparent size and lighting against DE references. The 30-degree view is explicitly provisional.
3. Confirm the bow prop transform and locate/attach the melee sword. The shooting arrow is now attached; the melee action currently moves an empty sword hand.
4. Complete death, injury and other inherited Soldier/Archer animation states and align attack events. The bounded standard-death expansion is described below.
5. Verify the team-mask interpretation and integrate materials with the additive unit renderer.
6. Test the completed sprites on Ranger instances alongside unchanged vanilla units in-game.

## Reproduction (headless)

Use Blender's background mode only. No desktop control or visible Blender launch is required.

```powershell
py -3.13 .\read_ranger_animations.py
& 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe' --background --python .\build_ranger_scene.py
& 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe' --background --python .\build_ranger_animations.py
& 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe' --background --python .\export_ranger_frames.py -- --mask
python .\validate_ranger_frames.py
python .\pack_ranger_atlas.py
```

These paths are specific to this workstation. Generation outputs, extracted source assets and vendor dependencies remain ignored by the workspace `.gitignore`.

## Offline native mapping milestone

All **1,960** original DE archer sprites (1,752 primary plus 208 alternate) were extracted read-only into `output/de-archer-ordered/` using `inspect_de_archer_frames.py`. Ordered contact sheets establish:

- Primary indices **0–127**: 16 walk phases, eight interleaved facings per phase.
- Primary indices **128–255**: run poses; observed but excluded from the first native subset.
- Primary indices **688–703**: a front-facing idle/look-around sequence.
- For the eight-direction blocks, donor direction is `(3 - nativeIndex % 8) mod 8`: original slot 3 faces front, slot 1 right, slot 7 back and slot 5 left. Enlarged original frames were inspected to establish this; enum numbering alone was insufficient.

`inspect_native_archer.py` finds the installed native unit dispatch table using the extender's existing AOB. Table RVA **0x321CB0**, entry 22, points to `ArcherUpdate` at RVA **0x13F540**. In its state-8 idle branch, table RVAs **0x32D890/0x32D8D0** contain phases 1–16; instruction RVA **0x1412CC** adds 0x2B0. The managed sprite renderer subtracts one from the native image ID, establishing indices 688–703. Disassembly evidence remains in `output/native-archer/`.

**Direction caveat:** the extender's `Dircs` enum labels North=1 through NW=8, but native rotation function RVA **0x197BC0** wraps headings to **0–7**, writes the sprite-facing field at unit offset 0x50, subtracts camera rotation and wraps negative values. Do not treat the exposed enum's labels as proof of sprite-facing indices.

The requested first native subset is now packed under `output/ranger-atlas-native-prototype/`:

- `atlas.png` and `atlas_m.png`: **2048 × 512**, matching alpha geometry.
- `atlas.json`: **144 primary entries**, exactly 0–127 and 688–703; no unverified ranges or alternate entries.
- Walk sampling intentionally uses `floor(nativePhase/2)` to map 16 native phases to the eight rendered donor samples.
- All 16 native idle poses intentionally use the single front-facing donor idle sample. The original look-around movement is not reproduced yet.
- All mapped frames use **PPU 82**. Manual head-to-boot measurements, excluding raised bows/quivers/shadows, are about 82px for vanilla front walk frame 3, 79px for vanilla idle 688 and 102px for donor idle D0. PPU 82 scales the donor by 64/82 ≈ 0.7805 to match that approximate human size. This remains a provisional silhouette calibration, not an exact camera or anatomical match. See `output/ranger-scale-comparison.png`.

`map_ranger_native_subset.py` writes `output/ranger-native-subset-mapping.json`, including evidence and intentional resampling. Repack using:

```powershell
py -3.13 .\map_ranger_native_subset.py
python .\pack_ranger_atlas.py --mapping .\output\ranger-native-subset-mapping.json --output .\output\ranger-atlas-native-prototype --pixels-per-unit 82
```

Rectangle bounds, the 144-entry mapping, PPU, exclusion of alternates and exact color/mask alpha equality passed offline checks. The packed subset is for the additive renderer to apply only to identified Rangers, retaining its fallback for unsupported frames. This asset work does not claim an in-game test.

## Expanded native prototype (408 entries)

`output/ranger-atlas-native-expanded/` is ready for the runtime owner to install separately. This asset pipeline has **not installed** it. Both PNGs are **2048 × 2048**, with 344 referenced semantic frame records and **408 native primary entries**, all at **PPU 82**:

| Native indices | Behavior | Donor sampling |
| --- | --- | --- |
| 0–127 | Walk, 16 phases × 8 facings | Existing eight donor walk samples, `floor(nativePhase/2)`. |
| 128–255 | Run, 16 phases × 8 facings | 16 evenly spaced samples of `run_01`; loop endpoint omitted. |
| 256–319 | Draw, eight phases × 8 facings | Eight samples of `shoot_bow_01`, from 0.25s to 1.5333334s. The initial previous-shot recovery pose is omitted. |
| 320–327 | Normal aim, one phase × 8 facings | `shoot_bow_end_01` at 0s, holding the arrow. |
| 384–447 | Normal release, eight phases × 8 facings | First five phases hold at 0s. Phase six uses 0.03s and hides the arrow; the final two use 0.065s and 0.1s. |
| 688–703 | Front-facing idle, 16 phases | 16 samples across the six-second `idle_01` loop, facing front. This replaces the first subset's single static pose. |

The native draw table at RVA **0x32D298** provides phases 1–8 and the normal aim table at **0x32D478** provides phase 1. `ArcherUpdate` calculates draw image IDs as `0xF9 + phase*8 + direction` and normal aim as `0x139 + phase*8 + direction`; subtracting one gives the listed atlas ranges. The release table at **0x32D860** provides phases 1–8 with longer repeated holds; image IDs use `0x179 + phase*8 + direction`. At RVA **0x140C77**, the native release branch compares against **phase six** before the projectile path. The donor XML puts its release event at **0.03s** in `shoot_bow_end_01`. The explicit plan therefore aligns the donor arrow disappearance with that native phase. This is deliberate retiming, not proof that the donor and original animation poses match exactly.

`output/native-archer/animation-table-evidence.json` records these tables and the installed DLL's SHA-256 (`fbcb93195fc7efca9bdac5204852efdd76f9818f59a6711750d77c9cef2831e2`). The initial parent-owned headless trace, `output/headless-tests/ranger-frames.csv`, observed Ranger indices **0 and 690**, with vanilla archer idle **688**. These observations support the first subset; they do not validate firing, release timing, or all expanded states in a running game.

The expansion rendered **280 color frames and 280 masks**, using only Blender background mode. Validation passed for all frame counts, dimensions, strict non-clipped alpha bounds, identical color/mask alpha, and exact planned sample times/arrow visibility. The packed atlas also passed its 408-entry whitelist, PPU, rectangle bounds, exact source pixel comparison, and ground-pivot reconstruction. `output/ranger-native-expansion-contact-sheet.png` was visually inspected: run, draw, loaded aim and release look coherent. The camera, lighting and silhouette size remain provisional, and the donor sprites currently omit the original sprites' baked ground shadows.

In this 408-entry atlas, unsupported primary indices retain fallback: **328–383**, angled aim/release **448–639**, other directional idle/gesture sequences **640–687**, crouch and subsequent states **704+**, including melee/deaths. No separate alternate `x` poses are supplied. The runtime tries the alternate entry, then the corresponding primary donor entry, so alternate requests for supported primary indices still show the Ranger pose. Only indices lacking both entries visibly revert to vanilla archer graphics. The later standard-death atlas extends this coverage separately.

Reproduce after the earlier scene/animation build (which overwrites the scene and therefore must precede arrow attachment):

```powershell
py -3.13 .\extract_ranger.py
& 'C:\Program Files\Blender Foundation\Blender 5.2\5.2\python\bin\python.exe' .\read_ranger_model.py .\source-assets\meshes\projectiles\arrow.high.model .\output\ranger-arrow.json
& 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe' --background --python .\add_ranger_arrow.py
py -3.13 .\prepare_native_expansion.py
& 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe' --background --python .\export_ranger_frames.py -- --mask --plan .\output\ranger-native-expansion-plan.json --output output/ranger-expansion-renders
py -3.13 .\prepare_native_expansion.py --merge
python .\pack_ranger_atlas.py --input .\output\ranger-expanded-frames --mapping .\output\ranger-native-expanded-mapping.json --output .\output\ranger-atlas-native-expanded --pixels-per-unit 82
python .\validate_native_expansion.py --atlas
```

## Standard-death expansion (600 entries, installed by runtime owner)

The new **`output/ranger-atlas-death-expanded/`** preserves all 408 preceding mappings and adds **1176–1367**, the 24-phase, eight-direction standard Archer death in native state 111. It contains **600 native entries**, 536 distinct semantic records, **2048 × 4096** color/mask PNGs and **PPU 82**. The runtime owner reviewed the contact sheet and validation, then successfully installed it through `build-install`; that owner is checking the installed atlas with the headless editor integration test. The previous `ranger-atlas-native-expanded/` directory remains separate. The generation-time validation report's `installed:false` records the asset task's hand-off state before the runtime owner installed it.

Native evidence is saved under `output/art-coverage-research/`. ArcherFSM RVA **0x13F540**, case 111, reads table RVA **0x32D1F8**: phases 1–23 occur once each, phase 24 repeats four entries, then zero terminates the sequence. Its image expression is `1169 + 8*phase + direction`; the renderer subtracts one, yielding `1176 + 8*(phase-1) + direction`. At completion it retains the last pose, primary **1360–1367**, while native state 110 dissolves the corpse. Original local contact sheets confirm the fall, corpse and eight facing slots. Other death states 112–116 use different blocks and remain unsupported.

The donor `RANGER` model explicitly includes `Soldier.*` in `source-assets/definitions/models.xml`. `soldier.generic.death_arrow_1`, from `soldier_master.anim`, is a real 69-key, **2.266667-second** Soldier death clip. Its skeleton has all 23 Ranger mesh bones with matching names and parents. Shared Soldier and Ranger rest dimensions differ, so `build_ranger_shared_actions.py` transfers **local rest-relative motion** to preserve Ranger dimensions. This retargeting is explicit and has not been compared with the donor game's runtime. The separate `output/ranger-shared-actions.blend` retains the prior Ranger actions and adds this shared action. The donor death is evenly resampled into the 24 native poses; this is intentional retiming, not identical source/native timing.

The export created 192 color/mask pairs. A 256px transparent canvas still clipped 36 late fall poses, so those poses were rendered again at 384px; their orthographic scales are respectively 488 and 732, keeping **exactly the same 192/366 pixels per donor world unit** as the earlier sprites. Cropping retains the projected unit ground anchor. The atlas uses only the final unclipped versions, and the larger canvases do not enlarge the unit.

Root motion was checked rather than removed to hide the clipping. The donor root moves at most **169.25 world units** horizontally from its first pose, a projected upper bound of **88.79 sprite pixels**, approximately **0.87** of the measured 102px standing human height. The root drops from z116.31 to z7.31 during the forward fall. Source and target root rest rotations match, preserving this distance after retargeting. `output/ranger-death-expansion-contact-sheet.png` uses a consistent image scale and cyan crosses at the fixed unit ground anchor; the forward fall and corpse poses were visually inspected. This is under one body height of root movement, not several body lengths of unexplained sliding.

`output/ranger-death-renders/validation.json` records passing checks for all 192 final poses: nonempty/non-clipped alpha, matching color/mask alpha, exact planned times, unchanged render pixel scale, preservation of the 408 prior mappings, the exact 600-entry whitelist, PPU 82, source color/mask pixel equality and reconstructed ground pivots. The death artwork has **offline validation only**; its death behavior has not yet been observed in a running game. Installation or a successful editor loading test does not verify death-state playback. Camera elevation, light, team-mask interpretation, bow attachment and absent baked ground shadows remain provisional.

Directional idle remains intentionally unresolved. The authored atlas visibly has a 12-phase, four-direction gesture at **640–687**, but native state 7's verified formula requests **643–690** for positive phases and **640–643** at termination. Both machine instructions and decompilation agree, and no correcting managed offset was found. Do not shift that formula or overwrite the established front-idle frames 688–690 without an actual state-7 frame/direction trace. Melee is also excluded: available donor melee actions are real, but the sword prop and native melee frame mapping are incomplete.

Reproduce this new candidate from the existing 408-entry assets:

```powershell
py -3.13 .\prepare_death_expansion.py
& 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe' --background --threads 4 --python .\build_ranger_shared_actions.py
& 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe' --background --threads 4 --python .\export_ranger_frames.py -- --scene output/ranger-shared-actions.blend --animations output/ranger-shared-death-animations.json --output output/ranger-death-renders --plan output/ranger-death-expansion-plan.json --size 256 --ortho-scale 488 --threads 4 --mask
python .\prepare_death_padding.py
& 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe' --background --threads 4 --python .\export_ranger_frames.py -- --scene output/ranger-shared-actions.blend --animations output/ranger-shared-death-animations.json --output output/ranger-death-padding-renders --plan output/ranger-death-padding-plan.json --size 384 --ortho-scale 732 --threads 4 --mask
py -3.13 .\prepare_death_expansion.py --merge
python .\pack_ranger_atlas.py --input output/ranger-death-expanded-frames --mapping output/ranger-native-death-mapping.json --output output/ranger-atlas-death-expanded --pixels-per-unit 82
python .\validate_death_expansion.py
```

All rendering used Blender background mode. The exporter now defaults to two CPU threads and permits an explicit small thread count; the repair pass used four. No desktop control, game launch or asset installation was performed by this asset task.

## User-approved scale, vanilla style research, sword and original voices

The user subsequently confirmed the **30° camera, current facings and PPU82 size** are close to correct. Preserve those values. They remain an approved visual match, not recovered original-authoring settings. The runtime owner's installed 600-entry editor test `20260920-214608-result.json` passed atlas loading, private sprite application, map save/reload, both barracks creation orders and custom deletion isolation. That test did not exercise actual death playback.

`output/vanilla-style-reference/VANILLA_STYLE_FINDINGS.md` records the new read-only native sprite/shader analysis and links to published primary-source tools. It includes 35 actual color/mask references, measurements from 144 Archer images and disassembled `Unlit/TeamColour` shader equations. Native ground-shadow core opacity is **149/255**, pure black, with compact silhouette geometry. Mask red is team tint; green is the screen-row cutaway gradient, not physical mesh height. The report gives the exact measured gradient conversion for PPU82 and a proposed near-overhead shadow projection. Root owns the new lighting/shadow/outline renderer and final refined atlas; this report does not claim its installation or final visual acceptance.

`extract_ranger_sword.py` and `build_ranger_sword_scene.py` created the separate `output/ranger-sword-actions.blend`. It contains the actual donor SWORD mesh/material, all previous actions and a hidden-by-default `RangerSword` object constrained to Prop1. Eight attack samples were rendered and visually checked in `output/ranger-sword-preview/contact-sheet.png`. Prop1 attachment is an explicitly documented inference from hand/prop motion; the XML names the sword and sound events but not the attachment joint. The original bow remains on Prop2, with the arrow hidden for melee. Earlier scenes are preserved.

`extract_ranger_audio.py` silently decoded the original English SC2 Ranger bank into **65 mono 44.1kHz PCM16 WAV files**, totaling **118.7004 seconds**, under `output/ranger-audio`. The script explicitly uses FMOD NOSOUND and makes no playback call. All WAV formats and SHA256 hashes passed `validation.json`; `manifest.json` preserves the source provenance, durations, RMS and peaks. The accompanying `AUDIO_FINDINGS.md` documents the donor's 27 event groups.

The new `runtime/RangerAudioRuntime.cs` routes concrete Ranger speech through a short native queued marker and the game's existing absolute-WAV speech player. Exact unit selection takes precedence; mixed group commands use the native first eligible selected Archer order anchor. Ordinary speech passes through. All 24 installed Archer voice filenames resolve to original Ranger clips: 23 match event suffixes directly and `ATKH` intentionally uses Ranger `ATKM` as a generic attack acknowledgement because the donor Ranger has no ATKH event. Only this documented alias crosses event names. Batch mode records private speech routes without playing them. Root/native runtime owners handle integration, installation and silent end-to-end tests separately. No global voice bank or shared bow/arrow sound is changed by this helper.

## Installed refinement and native audio proof: 2026-09-21

The runtime owner completed and installed **`output/ranger-atlas-refined/`**, containing **880 native entries and 720 rendered semantic poses** in matching 2048×4096 color/mask atlases. Its `validation.json` passes clipping, color/mask geometry, the measured green cutaway gradient, red-only team tint, and exact atlas pixels/ground pivots. Camera elevation remains **30°** and PPU remains **82**. Three wide alternate-melee poses were rerendered on a 384px canvas with proportional orthographic scale, preserving the pixel/world ratio and body size. The two-cycle donor walk resampling affects visual cadence, not native movement speed.

The combined runtime test **`output/headless-tests/20260921-000107-result.json` passed** in silent Unity batch mode. Its matching BepInEx log confirms 880 private atlas entries loaded (line 940) and all 65 original Ranger voice clips loaded with silent mode enabled (line 948).

The actual native voice audit passed at log line 2048: Ranger unit 3/global 21 and ordinary Archer unit 2/global 20 used native selection and the native filename queue; a retained Ranger marker still resolved to **Ranger_S1.wav after ordinary selection**. Ranger-only and ordinary-only group acknowledgements passed. Mixed selection correctly chose ordinary unit 2 as its native first eligible Archer anchor and produced no custom voice marker. Managed consumption was checked without audible playback.

The same run exercised natural melee using native spawn, tribe and attack APIs. The Ranger entered native state 106 and queued the stock Swordsman **145 swish at pre-FSM phase 4**, followed by the observed **65 clash at phase 5** (log line 2410). It recorded one swish and one clash. The ordinary Archer also entered native melee for seven observed steps and received **zero custom effects**. Shared bow and projectile audio remains inherited.

Paid custom construction/recruitment, ordinary costs, per-Ranger balance and gameplay save/reload also passed in this combined run. Audio decoding and route isolation are verified; audible quality has deliberately not been auditioned. The representative refined sprite review is in `output/ranger-refined-review/REVIEW.md`, with unclipped equal-world-scale contact sheets. Final visual preference and audible quality still require the user's normal game review.

The final installed **880-entry editor regression also passed**, recorded in `output/headless-tests/20260921-000313-result.json`. It verified **96 Ranger and 96 ordinary Archer frame/alternate/cutaway cases**, editor placement and map save/reload, both custom/ordinary Barracks placement orders, and custom-building deletion while preserving the ordinary registry. This closes the pending editor regression; it does not substitute for subjective visual or audible review.
