# Ranger color, lighting and team-marking refinement

**Historical overnight revision:** the later selected lighting, blade and recoil changes are documented in [FOLLOWUP_REVIEW.md](FOLLOWUP_REVIEW.md). Current installed art is `output/ranger-atlas-balanced`; the measurements and reproduction steps below describe the earlier `ranger-atlas-final` revision.

2026-09-21. Full asset generation and validation are complete, and the new art is installed. Final runtime checks passed; see MORNING_REVIEW.md and WORK_TRACKER.md for results. The user rejected the earlier soft, yellow/cream preview. This document describes its replacement, not an approved visual result.

## Source and material correction

The original Ranger has white upper-sleeve panels and a chest cross, with inverse diffuse alpha identifying their team tint. Blender had treated that independent alpha as image transparency. Setting `CHANNEL_PACKED` restores the underlying RGB independently of the mask. A matched earlier experiment changed team-cloth luma from40.98 to156.81 without altering lighting.

The new candidate also uses the actual512×512 diffuse from SC2 `textures.ultrahigh.pak`; previous renders used256×256. A semantic cloth-only neutral/cool shoulder curve removes the rejected yellow cast and lifts white highlights. Original512alpha is retained exactly. Skin, hands, face, boots, bow and most leather are outside the selector. A few neutral buckle pixels are included, as documented in `output/team-color-audit/proposals/README-512.md`. Original extracted files are unchanged.

Selected texture: `output/team-color-audit/proposals/ranger-neutral-cloth-512-shoulder20-cool.png`. The stronger shoulder28 variant was not selected. Actual512normal data was extracted and bounded candidates tested, but its exact tangent/Z convention remains unverified and the benefit was minor. The final candidate therefore uses diffuse-only shading.

## Lighting, detail and retained geometry

The key is a broad frontal area light at(-170,-360,480), energy2,500,000,size240. Fill at(260,-80,300) has energy850,000,size400. Ambient strength.32; Standard view, exposure0,gamma1. This is an artistic fit to native sprites, not a recovered Firefly rig.

CPU Cycles uses64samples, no denoising, and a.75pixel filter. Body finishing uses gamma1, saturation1.1, and interior-only luminance sharpening: strength.8,radius.7,threshold2bytes,max8bytes. It does not expand alpha or add an outline. Team masks and shadows are not color-graded or sharpened.

Camera30°, PPU82, facing relation(3-nativeDirection)%8 and pixels/world192/366 remain fixed. The old720semantic poses retain their canvas/pivot and approved shadow geometry. Fresh antialiasing and higher-resolution masks can change edge pixels without changing geometry. New melee/gait poses use the same scale and shadow method, with a larger transparent canvas where swords need room. The shadow remains a filled posed-mesh triangle union with projection(.035,-.09) and alpha149/255.

## Native comparison

Read-only extraction sampled46 military/mount/lord/siege families in8facings:368original color/mask pairs. Swordsman references isolate the actual white cloth and team-colored crosses. The earlier broad neutral-pixel metric mixed cloth with armour and must not be used to claim a match.

The stricter front-cloth comparison at game-relative scale gives:

| Measurement | Native Swordsman | Rejected Ranger | Selected Ranger |
|---|---:|---:|---:|
| Median byte luma |203.51|168.30|197.97|
| Median red minus blue |−8|+20|−6|
| Brightest cloth quartile RGB |236/236/245|214/207/194|235/235/241|
| Darkest cloth quartile RGB |140/141/147|156/150/141|171/170/175|
| Adjacent luma difference |8.814|5.860|8.318|

These support a clearer, cleaner candidate, not an exact native material match. The donor's deepest folds remain lighter; authored folds differ. The representative four-facing review found no white-clipped strict front-cloth pixels, but up to.46% of opaque whole-sprite pixels have RGB≥254. Do not claim zero highlight clipping globally. Full-export metrics are separate.

See `output/ultra-cloth-review/REVIEW.md`, `metrics.json`, and `swordsman-ultra-cloth20-team-strip.png`. These are offline source-pixel comparisons, not screenshots of visible gameplay. Native player palette/remapping is retained by calling the original SpriteMapping before substituting only the Ranger sprite/material. MaskR controls tint; maskG independently encodes feet cutaway.

## Animation and death

The private atlas expands to1392mappings /1232semantic poses. Each melee variant has24samples over its full donor attack and recovery; walking has16samples per cycle. Runtime selection follows the native simulation clock rather than wall time, without changing damage, attack cadence or movement balance. The bow's short authored release and native projectile phase remain synchronized; adding earlier forward release poses would make the arrow leave visually too soon.

A real authored shared SC2 death clip exists. Native melee death states113/114 previously missed its atlas block and fell straight to the corpse fallback. They now route to the24existing falling poses, ending at the same corpse. No ragdoll was created or installed. A new ragdoll would still require the user's approval.

Detailed evidence: `output/color-detail-review/ANIMATION_SMOOTHNESS_AUDIT.md` and `runtime-research/COMBAT_AUDIO_AUDIT.md`. Natural combat, animation and death acceptance are recorded separately from asset checks.

## Reproduce

1. Hidden Blender background, CPU,2threads,BelowNormal: `render_ranger_refinement.py --output output/ranger-final-raw --mapping output/color-detail-review/ranger-smooth-visual-mapping.json --extra-plan output/color-detail-review/ranger-smooth-visual-plan.json --reuse-shadows output/ranger-refined-raw-merged/frames.json --samples 64 --no-denoise --pixel-filter .75 --colour-texture output/team-color-audit/proposals/ranger-neutral-cloth-512-shoulder20-cool.png --resume`.
2. `finish_ranger_refinement.py --update-icon` writes `output/ranger-final-frames`.
3. `pack_ranger_atlas.py --input output/ranger-final-frames --output output/ranger-atlas-final --mapping output/color-detail-review/ranger-smooth-visual-mapping.json --pixels-per-unit 82`.
4. Run `validate_ranger_refinement.py` and `validate_ranger_colour.py`; generate anchored animation reviews with `make_ranger_animation_review.py`.
5. With no running game, install through `scripts/build-install.ps1 -AtlasDirectory output/ranger-atlas-final`.
6. Only `scripts/test-headless.ps1` may launch automated tests. It uses batchmode/nosound, identifies its owned process, and refuses any existing game. Editor and recruitment/motion runs are separate.

Full-export validation passed all 1,232 semantic poses and 1,392 atlas entries. The packed color/mask textures are 2,048×8,192. All 720 prior pose anchors and shadow geometries are exact; all 512 additional poses preserve scale and have no clipping. Final color/mask alpha and packed pixels/pivots match exactly, with no added outline or silhouette flags.

Across the complete export, the maximum fully-white body fraction is 2.0815% and near-white fraction 2.1258%, in elevated volley poses. The worst pose was inspected: limited shoulder/cloth highlights, rather than broad loss of body detail. The four-facing 0.46% value above is a representative preview statistic, not the full-export maximum. All eight representative preview color/mask images were confirmed byte-for-byte equal to final assets.

Installed hashes are recorded in `output/overnight-installed-manifest.json`. Final gameplay result20260921-014818 passed all recruitment/audio/motion/death checks; final-art editor result20260921-014457 passed palette, coexistence, fresh-editor combat and save/load checks. Subjective animation quality and audible mixing remain for the user's normal gameplay review.


