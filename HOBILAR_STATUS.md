# SH2 Hobilar: where it actually stands

Written 2026-09-22, overnight. Read this before believing any screenshot. The short version:
**the donor pipeline is proven, the unit is not built.** Nothing Hobilar is installed, and nothing
here belongs in a Ranger release - the author's decision is Ranger-only for 1.0, one unit per
release.

## What is genuinely proven

1. **Granny GR2 import works.** This was the blocker that made SH2 look impossible: every SH2 mesh
   is `.GR2` and the SC2/SH3 Vision reader cannot open one. Solved with a pinned clone of
   `blendergranny` in ignored `output/hobilar-gr2-importer/`. Rider, horse, lance, shield and idle
   clips all import.
2. **Textures were never the problem.** `light_cavalry.dds`, `spearman.dds` and
   `horse_light_cavalry.dds` are ordinary 256x256 DXT3 and decode directly.
3. **The white tabard with a team-coloured cross works**, via a separate UV mask rather than the
   diffuse alpha, with red and blue proofs.
4. **Eight facings render consistently** - `output/sh2-hobilar/hobilar-eight-facings.png`, rendered
   at 45 degree steps from the same rider, horse and idle frame. This is the facing layout a DE
   atlas needs, and it is the first evidence the donor turntable holds up all the way round.

That is a real result: it says this process can reach a game that never had a remaster.

## What it is NOT

The eight facings are **eight stills of one frozen pose** (idle frame 12). They are not a sprite
set and must not be installed. For scale, the Ranger's atlas is **1,232 posed frames** across walk,
run, idle, draw, release, melee and death, in eight directions.

## Known issue in the current renders

The rider's head reads as a bright white blob in several facings. **Measured, not guessed:** the
face region of the texture (texels 8,8-64,92) is byte-identical between the original SH2 file and
both retextures - mean RGB (165,129,130), 1% white pixels in all three. So the texture is innocent.
The cause is the preview lighting: `preview-hobilar.py` re-aims the fill and uses a Medium High
Contrast look, which its own documentation states is **not** the approved `balanced-v6` rig. The
steel helmet blows out under it. Rendering through the production rig should resolve it; if it does
not, the helmet material needs its own look.

## What remains before this is a unit

Roughly in order, each a real stage rather than a tweak:

1. **Timed animation.** Import the donor action set (`lc_walk`, `lc_canter`, `lc_idle_1`,
   `lc_stationary_attack`, `lc_death`, ...) and sample poses per clip, as
   `prepare_native_expansion.py` does for the Ranger. Rider and horse animate separately and must
   be synchronised - that is not established yet.
2. **Hand attachment.** The lance and shield import, but their donor origins are detached from the
   rider's hands, so the preview hides them. They need mounting to hand bones before any bake.
3. **Production lighting and camera.** Move off the preview rig onto `balanced-v6`, 30 degree
   camera, 192/366 render density, and pick a PPU by comparing against a native mounted unit at
   game-relative scale - the Ranger's 82 was chosen that way and is not automatically right here.
4. **Shadow and mask reconstruction.** Projected ground shadow at the measured native opacity, and
   mask R for team tint plus mask G for the wall/feet cutaway gradient. The cross must sit at the
   never-tinted end so it stays white under every player colour.
5. **Native mapping and atlas packing.** A mounted unit has no Archer-shaped carrier: the native
   animation block to ride on has to be chosen and its index layout mapped explicitly. Guessing
   indices is banned.
6. **Runtime integration.** Identity by global unit ID, recruitment and cost, balance, voice,
   HUD/Barracks presence, save/load. This is the bulk of the Ranger's plugin code.
7. **Mount/dismount rules** the author specified: needs a stable with horses, mounting costs a
   horse, dismounting returns it, the horse adds no health and cannot die, stats as foot but
   faster - slower than a Knight.

## Reproducing tonight's work

```powershell
py -3.13 scripts\build-hobilar-white-teamcross-v2.py
# then, per facing i in 0..7 at rotation i*45:
#   blender --background --factory-startup --threads 4 --python scripts\preview-hobilar.py -- `
#     --name hobilar-facing-dNN --team neutral --rotation <deg> --exposure 0
py -3.13 scripts\compose-hobilar-facings.py
```

Prerequisites, all local and ignored: Stronghold 2 installed, Blender 5.2, and the pinned GR2
importer clone. A fresh clone has none of them; see `ASSETS.md`.
