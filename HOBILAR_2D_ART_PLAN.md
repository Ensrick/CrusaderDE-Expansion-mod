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

The installed horse uses Stronghold 2 `meshes/units/animals/horse_light_cavalry.dds` on one
493-vertex/405-triangle mesh and one material. Matching native 256×256 RGBA coat textures
already exist: base **brown**, `_2` **black**, `_3` **grey**, `_5` **white** (`_4` is tan and is
outside this request). All share the same UV layout, so begin with these genuine variants
rather than generating a new horse or moving UV islands. The full set and unedited decodes
are local under `C:/Users/danjo/Downloads/Hobilar_Vanilla_Textures_2026-09-22/`.
The copied, hash-recorded `ART-HOB-001` source set is in
`output/sh2-hobilar/2d-candidates/unit-05m-native-coats-v1/`; it is explicitly **not** the
finished black-hair delivery.
The later `ART-HOB-004` candidate in `unit-05m-black-tail-v2/` supplies all four coats with
UV-correct black tails, including the otherwise blue native tail-tip triangle. It awaits a
real-model preview and is not installed. The neck crest is armored and has no separate
visible mane UV island; Claude should check that on the rendered horse.

1. Retain the current base coat as a control; make local decoded candidates from base,
   `_2`, `_3` and `_5`, preserving each alpha/specular channel and the unchanged normal map.
2. Make black, grey and white coats on the **same UV layout and dimensions**, preserving
   highlights, shadows, horse anatomy, face/leg markings and alpha. Every coat, including the
   current one if needed, must have a black mane and tail. Avoid a flat hue fill or a newly
   invented horse silhouette. Image generation may help refine a texture patch, but check every
   seam and UV island against the actual source; the matching donor coat artwork is preferable
   to a newly generated texture where it already supplies the requested color. The visible
   base/grey/white tails are pale; `_2` supplies dark hair detail. The main hanging tail UV
   occupies roughly x24–59,y171–253; one small tail-tip triangle maps x177–212,y20–35 in a
   blue-painted patch. A mesh UV audit found **no geometry overlap** at that triangle, including
   two pixels of padding, so a face-specific dark tail-tip patch is safe; copying the black
   donor at the same UV would leave it blue. The neck crest is armored on this mesh, with no
   separate visible mane UV island. Retain the armor and ask Claude to check the actual model
   render for any exposed mane before claiming a black-mane treatment.
3. Provide neutral texture PNGs and a labeled contact sheet. Claude supplies/uses 3D turntable
   previews from the real model to check coat seams and all eight facings before any full bake.
   Once accepted, Claude owns complete sprite sets and a **per-unit, save/load-stable** random
   variant choice so a horse never changes color between animation frames.

## `UNIT-05n`: darker owner-colored sleeves and pants

The current source is `output/sh2-hobilar/team-source-gemini-x08t5n-v1/hobilar-neutral-diffuse.png`
and `hobilar-front-cross-uvmask.png`, both **256×256**. Diffuse alpha stores packed specular
data: preserve it exactly. The current front-cross mask is applied only to 64 selected torso
faces; adding pixels to that mask alone will **not** team-color sleeves/pants. The lower UV
islands mix dark cloth with glove, boot and skin regions. Existing UV JSON does not identify
semantic sleeve/pants faces, so Claude must export a face-ID/UV guide from the actual high GR2
before Codex can certify a precise mask.

1. Use that semantic guide to make
   a source-resolution region mask for only sleeves/pants. Keep the brown gloves/boots, white
   tabard, skin, horse, metal, cross and existing shield/pennant selections out of this mask.
2. Prepare a neutral base tone and proposed team-selection mask compatible with the current DE
   R-channel route. Test approximate red/blue/yellow owner previews at normal sprite scale,
   aiming for a readable **darker** team shade rather than black or a second bright cross.
   Current black cloth averages about RGB (29,29,34); it must be brightened while retaining
   folds for multiplication by the team palette to show at all.
   The actual DE shader result must still be checked by Claude's bake and the author's game.
3. Deliver neutral/mask PNGs at the original UV dimensions with hashes and a visual legend.
   Claude integrates UV face selection/materials and validates every action/facing without
   letting the mask spill onto gloves, boots, horse or equipment. The six installed GUI
   neutral/mask pairs are rendered from the old pose; Claude must regenerate them when the
   new clothing selection is baked, rather than changing world color alone.

For both issues, a completed 2D candidate is **not an installed mod change**. The final
rendered 2.5D sprites, runtime choice/masks, headless checks and installation belong to Claude's
implementation work when each issue reaches its own QA slot. Codex/Astra remains available to
revise the versioned 2D candidate from Claude's preview findings; neither agent overwrites an
accepted candidate in place.
