# Codex/Astra 2D art plan: Hobilar coats and team clothing

Updated 2026-09-23. This is Codex/Astra's offline art work while Claude owns the mounted-carry
3D fix (`UNIT-05l`). The author asked for the current horse coat plus black, grey and white
variants, all with black mane/tail (`UNIT-05m`), and for the rider's black sleeves/pants to use
a slightly darker team color while brown gloves/boots stay neutral (`UNIT-05n`). These are
**separate later QA issues**, not additions to the installed 0.8.14 build.

Read `HOBILAR_ART_COORDINATION.md` for exact request/delivery files and ownership. Source
donor textures stay local/ignored under `source-assets/` or `output/` per `ASSETS.md`; do not
put modified UV textures in git. Deliver new local candidate folders and record SHA-256 hashes
in `HOBILAR_CODEX_2D_DELIVERIES.md` so Claude can pin the exact art in a 3D render job.

## `UNIT-05m`: horse coats

1. Identify the actual horse diffuse, UV map, material assignments and separate mane/tail
   regions from the installed Hobilar render job. Retain the current coat as a control.
2. Make black, grey and white coats on the **same UV layout and dimensions**, preserving
   highlights, shadows, horse anatomy, face/leg markings and alpha. Every coat, including the
   current one if needed, must have a black mane and tail. Avoid a flat hue fill or a newly
   invented horse silhouette. Image generation may help refine a texture patch, but check every
   seam and UV island against the actual source; deterministic color work is preferable where
   it preserves the existing form more faithfully.
3. Provide neutral texture PNGs and a labeled contact sheet. Claude supplies/uses 3D turntable
   previews from the real model to check coat seams and all eight facings before any full bake.
   Once accepted, Claude owns complete sprite sets and a **per-unit, save/load-stable** random
   variant choice so a horse never changes color between animation frames.

## `UNIT-05n`: darker owner-colored sleeves and pants

1. Identify the real rider diffuse and UV islands for sleeves, pants, gloves and boots. Make
   a source-resolution region mask for only sleeves/pants. Keep the brown gloves/boots, white
   tabard, skin, horse, metal, cross and existing shield/pennant selections out of this mask.
2. Prepare a neutral base tone and proposed team-selection mask compatible with the current DE
   R-channel route. Test approximate red/blue/yellow owner previews at normal sprite scale,
   aiming for a readable **darker** team shade rather than black or a second bright cross.
   The actual DE shader result must still be checked by Claude's bake and the author's game.
3. Deliver neutral/mask PNGs at the original UV dimensions with hashes and a visual legend.
   Claude integrates UV face selection/materials and validates every action/facing without
   letting the mask spill onto gloves, boots, horse or equipment.

For both issues, a completed 2D candidate is **not an installed mod change**. The final
rendered 2.5D sprites, runtime choice/masks, headless checks and installation belong to Claude's
implementation work when each issue reaches its own QA slot. Codex/Astra remains available to
revise the versioned 2D candidate from Claude's preview findings; neither agent overwrites an
accepted candidate in place.
