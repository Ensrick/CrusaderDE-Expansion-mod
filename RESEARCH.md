# Ranger sprite prototype: evidence and calibration

Date: 2026-09-20. Target: Stronghold Crusader Definitive Edition, installed SHCDE-SE 1.44.0.

## Current state

- Donor games are installed. The actual Crusader 2 Ranger mesh, rig, bow and 15 animation clips have been extracted and converted; see ASSET_PROGRESS.md.
- Blender 5.2 is installed at `C:/Program Files/Blender Foundation/Blender 5.2/blender.exe`.
- UnityPy 1.25.3 is installed locally under `.deps` (not into the game's Python or a system environment).
- `probe_de.py` successfully reads DE's `resources.assets`: 135,354 Sprite objects total; 1,960 names matching `body_archer`, including alternate `x` frames. This count does not establish the number of animation directions.
- Exported frame metadata and 16 reference images are under `output/de-reference`. Metadata includes original rectangles, normalized pivots, offsets and pixels per unit. Observed sample PPU: 64.
- The isolated RangerPrototype plugin is installed for local testing. Its initialization now passes a windowless batch-mode test. No visible desktop testing is performed; the user controls any visible game test. Full gameplay/visual success is not yet claimed.
- The custom map-editor catalog and custom-building catalog compile without replacing native buttons. Ranger selection uses a real donor idle-animation frame. Rendering has 216 semantic frames, with native index mapping and camera/light calibration still in progress.

## Closest public precedent

Suschis_World posted a video proof of concept on 2026-03-24:
https://www.reddit.com/r/stronghold/comments/1s2iexq/so_ive_heard_some_of_you_might_be_interested_in/

The author says the model, props and animations were extracted/reverse engineered from Crusader 2. Their comment says replacements must match the base unit's frame count and discusses per-lord variants and GUI/script integration. The retrieved text does not publish camera elevation, light transforms, an importer, or a Blender scene. The video itself has not been independently inspected here.

The same author later explicitly describes a pipeline for Crusader 2, Stronghold 3 and Warlords models/animations to SHCDE sprite atlases:
https://www.reddit.com/r/stronghold/comments/1vq1f1x/working_on_a_europe_mod_for_crusader_de_currently/

This is firsthand evidence of an existing workflow, not a reproducible public rendering preset. A reply asks for the files/atlases; no usable download was obtained in this investigation.

## Public target-side tooling

https://gitlab.com/rawra-stronghold-crusader/shcde-sprite-previewer

README lists packed Unity sprite previews, extraction and mask support. The public projects in the rawra-stronghold-crusader GitLab group were inventoried; no separately published Blender rendering pipeline appeared in that group listing.

https://rawra-stronghold-crusader.gitlab.io/shcde-script-extender/docs/guides/asset-api.html

Local source additionally implements experimental atlas overrides. The prototype should preserve all expected frame indices and alternate frames. Local GameAtlasManagerAPI sizes replacement arrays by maximum supplied frame index, so partial replacement should not assume all higher original indices survive.

## Related, reproducible workflows (not SHCDE presets)

KeeperFX provides a downloadable Blender scene, specified viewing angle, multi-camera rendering and sprite metadata workflow:
https://keeperfx.net/wiki/adding-or-using-custom-sprites

Its angle, palette and lighting recommendations belong to Dungeon Keeper and must not be used as evidence for Stronghold's settings.

General Blender sprite pipeline with orthographic camera and preset lighting:
https://www.namegoeshere.blog/gamedev/2026/01/25/converting-3d-models-to-isometric-sprite-sheets.html

## Calibration plan (proposed, not yet measured)

1. Recover the target ground projection from known flat tile vertices or the game renderer. For a square ground tile under orthographic projection with 45-degree azimuth and no extra image scaling, H/W = sin(camera elevation). A measured 2:1 diamond would imply 30 degrees above horizontal, not 35.264 degrees. This is a conditional geometric relationship, not an established SHCDE setting.
2. Validate unit foreshortening independently. The ground projection and the historical art camera may differ; an in-game Unity camera need not expose the original 3D rendering camera used to bake sprites.
3. Determine direction order and animation ranges from runtime mappings and reference contact sheets, not total sprite count.
4. Fit orthographic scale and ground anchor from original unit pivots. Preserve ground/root position through animations and compensate cropping numerically.
5. Calibrate light direction, shadow softness, ambient fill, exposure and materials against multiple vanilla units and facings. No exact authoring light rig has been recovered. Fixed camera/light with the character rotated gives stable screen-space lighting; verify the game's actual convention before rendering all directions.
6. Include team-mask, alpha, alternate frame, clipping and shadow behavior in the first in-game comparison.

Do not describe a generic isometric preset or an eyeballed light setup as exact or proven for this game.

## User-supplied resources inspected

AtlasBuilder 1.0.4:
https://github.com/Serpens66/Stronghold-Crusader-DE-Mods/releases/tag/AtlasBuilder_1.0.4

The tagged USAGE.md explicitly requires SHCDE-SE 2.4.0 or later. It packs already-created PNGs, retains pixel anchors, reads target names/PPU from installed metadata, validates masks and supports partial atlases. It does not render 3D models or specify the original camera/light rig. The material contract includes Plain, TeamColour and Foliage. Do not assume the installed 1.44.0 implements this newer contract. The guide's trailing-frame preservation statement supersedes the earlier observed local implementation only for the newer supported extender.

Drive file supplied by the user:
https://drive.google.com/file/d/1Ie4oqcJ2T09bYNzyXM_eLupsP7vaGCPq/view

Downloaded to output/Stronghold1Textures.zip (167,997,263 bytes). Archive inspection: 25 atlas groups, 34 PNGs, 26 JSONs, no Blender files or executable/scripts. info.json identifies author LordSmokelot, GUID Stronghold1Textures, version 1.0.0, asset-only Manifest 0. This contains terrain/building/tree replacements, not character model rendering settings. It has not been installed.

Crusader 2 finished installing during this inspection. Its assets/assets.v is a ZIP container XORed bytewise with 0x55. probe_shc2.py creates a decoded workspace copy and successfully inventories it. Ranger model and bow entries exist. The Ranger resource metadata references animations/characters/soldier_master.anim and worker_master.anim, plus textures/characters/ranger/ranger.colour.dds and ranger.normals.dds. textures.high.pak is an ordinary ZIP. The model begins VBIN and contains Vision-engine chunks; Blender import remains to be implemented/validated.

## Donor extraction progress

extract_ranger.py now extracts the Ranger, referenced material/texture inputs, soldier/worker animation archives and game definitions into source-assets. definitions/animations.xml is more authoritative than stale model resource metadata: Ranger walk/run/idle/shoot/melee sequences are in soldier_master_02.anim. The Ranger model also inherits Archer.* and Soldier.* animation groups.

The public Vision-engine reader at https://github.com/iankona/io_scene_zhufile was cloned into vendor; the bundled V2.6.5 RAR contains the parser sources omitted from its loose source tree. No addon was installed into Blender. The generic material parser fails on Crusader 2; only HSMV, LEKS, THGW and MBUS readers were used, with textures resolved from the game's XML.

read_ranger_model.py recovered 1,379 vertices, 1,852 triangles, 23 bones, and 1,379 weight groups. Checks passed for index bounds, finite positions, bone-index bounds and weight sums (0.9999237..1.0).

build_ranger_scene.py successfully produced output/ranger-source.blend in Blender 5.2 with mesh, packed diffuse texture, skeleton and weights. This is an unanimated bind-pose scene and has not been visually verified. It deliberately contains no proposed final camera or light rig. Animation archive inspection found Ranger-specific walk, run, idle, shooting, melee and defense clips; their keyframe decoding remains outstanding. No sprite replacement has been installed and no in-game success is claimed.
