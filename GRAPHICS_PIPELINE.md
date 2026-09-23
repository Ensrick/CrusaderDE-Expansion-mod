# Graphics pipeline: start here

This is the production handoff for graphics in Stronghold Crusader DE. It is written for a human artist and for an AI coding agent. Ranger's detailed recipes are [world sprites](WORLD_GRAPHICS_PIPELINE.md) and [Barracks GUI graphics](GUI_GRAPHICS_PIPELINE.md); the SH2 Hobilar has its own [exact Knight target render guide](HOBILAR_KNIGHT_TARGET_RENDER.md) and [atlas packing guide](HOBILAR_KNIGHT_ATLAS_PACKING.md). Read [CLAUDE.md](CLAUDE.md), [ASSETS.md](ASSETS.md), [ISSUES.md](ISSUES.md) and [installed.json](installed.json) before changing an approved asset. `installed.json` is the installed-state authority; older research notes and previews may describe earlier versions.

| Deliverable | Current source of truth | Rebuild route | Review gate |
|---|---|---|---|
| Ranger world color/mask atlas | `output/ranger-atlas-balanced/{atlas.png,atlas_m.png,atlas.json}` | [World guide](WORLD_GRAPHICS_PIPELINE.md); `scripts/render-balanced.ps1 -CandidateName <name>` | Atlas and color validators, then user's visible in-game QA |
| SH2 Hobilar v2 world atlas | Completed strict pack in `output/sh2-hobilar/candidates/hobilar-knight-atlas-v2-20260923/`; its three hashes match the installed `HobilarAtlas` files recorded by `installed.json` | [Hobilar render guide](HOBILAR_KNIGHT_TARGET_RENDER.md), [target plan](HOBILAR_KNIGHT_TARGET_PLAN.md), [atlas packer](HOBILAR_KNIGHT_ATLAS_PACKING.md) | Offline 944-pose/2,080-name validation passed and `20260923-033459` proved private-sprite binding; visible motion/facing/scale still require user QA |
| 14-slot native Barracks frame | `ui-research/Assets/barracks-expanded-native.png` | [GUI guide](GUI_GRAPHICS_PIPELINE.md); local DE UI crop and `scripts/build-native-barracks.py` | Exact preservation checks, offline preview, then user's visible UI QA |
| Ranger Barracks normal/hover pair | `ui-research/Assets/ranger-barracks-fullbody*.png` | [GUI guide](GUI_GRAPHICS_PIPELINE.md); tracked derived AI checkpoint and `scripts/process-ranger-ai15-icon.py` | Alpha, outline, native-scale comparison, then user's visible UI QA |
| SH2 Hobilar GUI set | Twelve installed neutral/mask files under `ui-research/Assets/hobilar-*.png`, derived from the v2 upright-spear yaw-300°/phase-4 portrait and native Knight plates | [Hobilar icon guide](HOBILAR_GUI_ICON_CANDIDATE.md), `scripts/build-hobilar-barracks-icon-candidate.py`, and [selected-art guide](HOBILAR_SELECTED_ART_PIPELINE.md) | Structural/mask preflight and `20260923-034631` two-card/ghost routing passed; red/blue/yellow pixels, actual Hobilar placement, detail and selection visuals still require QA |
| Editor, compact recruitment and selected-troop graphics | `ui-research/Assets/` | Their producing scripts are listed in the GUI guide; treat each as a separate issue | Inspect the specific UI surface in game |

## What “reproduce” means here

The approved **outputs** are retained in this repository. The Ranger world atlas can be repacked and validated from this workstation's local intermediates, but a fresh clone does not contain the donor 3D model, textures, `.blend` scene, recovered mapping/plan files or sound. Those are deliberately ignored under [ASSETS.md](ASSETS.md). An agent on another machine must first restore those inputs from an owned game installation and the author's local intermediate archive. The [world guide](WORLD_GRAPHICS_PIPELINE.md) names the exact missing files and upstream scripts; it does not claim a one-command clean-clone rebuild.

The GUI art has two distinct reproducibility levels. The Barracks stone frame is deterministic from the same extracted DE texture crop, the tracked `ui-research/DerivedSources/barracks-hud-snapshot.json`, and a compatible Pillow version. The approved Ranger icon's **post-processing** is deterministic from the tracked `ui-research/DerivedSources/ranger-ai15-raw.png`; the prior image-model perspective edit is a creative checkpoint. Its exact prompt/seed were not saved and rerunning an image model cannot promise the same pixels. Keep that distinction in any handoff or review claim.

## Safe workflow for one change

1. Identify the relevant `ISSUES.md` ID and read the appropriate detailed guide. Verify input hashes and the current `installed.json` hashes before editing. Preserve a known-good candidate and do not overwrite the approved atlas or artwork during an experiment.
2. Produce a **new candidate** under ignored `output/candidates/<name>/`. For the world atlas, use the guarded two-thread `scripts/render-balanced.ps1` with `-DryRun` first. For the GUI, retain the approved PNGs and generate review files before copying a chosen pair into `ui-research/Assets/`.
3. Run the guide's deterministic validations and inspect at the **actual game logical size**. A contact sheet, successful build or headless load is not evidence of visual quality in a displayed game. Record the input files, settings, commands, tool versions and output SHA-256 in candidate provenance.
4. After the user chooses the candidate, follow the one-issue loop in `CLAUDE.md`: update the version and changelog, use only `scripts/install.ps1` with a closed game, check its manifest, then run only `scripts/test-headless.ps1` for automated game QA. The user controls all visible game testing. Do not use historical `install-*.ps1` scripts.
5. Record the user's visual verdict in `ISSUES.md`. A passing validator means the file structure/pixels match the authored contract; it does not mean the camera, proportions, animation or selected-unit UI look right in play.

## Invariants an AI agent must preserve

- Do not control the user's desktop or launch a visible game. Hidden Blender runs use `--background`, two CPU threads and BelowNormal priority. Only `scripts/test-headless.ps1` may launch SHCDE, and it refuses an existing game.
- Do not distribute donor 3D models, textures, archives or loose original audio. The transformed sprite/UI outputs and source scripts are the shareable artifacts under the project's asset policy.
- Keep original Archer and other native assets intact. Ranger-specific mapping is per exact unit identity; a visual atlas replacement must not change ordinary Archer frames.
- The **world sprites have no outline**. The warm dark silhouette stroke belongs to the GUI portrait only. Preserve the world atlas's team-tint mask, projected ground shadow, pivot, mapping count, timing metadata and palette behavior unless the chosen issue explicitly changes them.
- Label camera/light and native-animation interpretations as visually approved or provisional according to their evidence; do not claim that an approximate AI portrait has an exact measured camera angle.

The approved world atlas and current GUI outputs are immediately usable without a fresh render. For a new unit, treat the Ranger scripts and these guides as a template, then establish that unit's own donor extraction, skeleton/action map, native carrier behavior and user-reviewed art; changing a filename alone is not a unit port.
