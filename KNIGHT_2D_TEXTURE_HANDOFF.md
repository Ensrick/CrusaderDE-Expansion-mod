# Templar and Champion 2D texture / team-colour handoff

Offline donor inspection, 2026-09-24. This is **not** a production diffuse, DE mask,
approved palette, or installed asset. The original DDS files remain in ignored
`output/knight-donor-audit/local-source/`; conversion-only inspection sheets are
`output/knight-donor-audit/texture-audit-repro-v3/diffuse-sheet.png` and
`alpha-sheet.png`. Recreate donor inputs with `scripts/inventory-knight-donors.py`
and `scripts/stage-knight-donors.py`, then run
`py -3.13 scripts/inspect-knight-donor-textures.py --out <fresh-output-folder>`
to regenerate the sheets and hashed alpha statistics. `KNIGHT_DONOR_HANDOFF.md`
records the model and animation sources.

| Donor diffuse | Alpha below 128 | Visible shape in the alpha inspection sheet |
| --- | ---: | --- |
| SC2 `textures/characters/knight_templar/knight_templar.colour.dds` (512²) | 3,805 pixels / 1.45% | A cross-shaped UV island (371 pixels), a larger lower-right island (3,389 pixels), and a tiny island. Direct-V UV probes put the first two sample centers at `(37.5,3.3,207.2)` and `(2.2,22.9,244.3)` in model space (height 259); these are high and the cross is lateral, not a confirmed chest emblem. |
| SC2 `textures/characters/knight_horse/knight_templar_horse.colour.dds` (512²) | 26,892 / 10.26% | Alternating barding checks. |
| SH3 `textures/characters/knight/knight.colour.dds` (256²) | 1,040 / 1.59% | A crest/plume-shaped UV island mapped near Z 232 of 254; no broad torso selection. |
| SH3 `textures/characters/knight_horse/knight_horse.colour.dds` (512²) | 27,098 / 10.34% | Alternating barding checks; the SC2 and SH3 horse alpha silhouettes overlap about 95.6% by intersection-over-union at this threshold. |
| SH3 `textures/props/weapon_shield.colour.dds` (256²) | 5,659 / 8.63% | Two shield quarters. |

Every corresponding material XML declares `transparency="opaque"`. Its diffuse
alpha therefore is **not** an instruction to cut out those pixels. As with the
Ranger, inverted donor alpha is a plausible team-tint source for selected
head decoration, barding and shield, but this table does not prove a visible
chest cross. Verify on a posed model rendered with the donor's correct
material assignments and under red,
blue and yellow DE palette simulation. Preserve the color beneath alpha-zero
texels when loading the DDS in Blender (`CHANNEL_PACKED`), or white patches can
turn transparent. Keep DE world-mask R/G/A semantics, ground shadow and pivots
from `WORLD_GRAPHICS_PIPELINE.md` separate from donor texture alpha.

Neither rider has a proven torso tint region in its donor alpha. If the
mounted and foot previews confirm weak team readability, author a **separate
UV mask** for chosen cloth/armour areas while keeping the source diffuse and
metal reflection detail intact. Do not recolor either whole knight by
inverting alpha indiscriminately. Horse barding on both donors
can start from the same mask workflow. The SH3 `knight.high.model` has both
`reflection` and `texture` material slots; its `knight.reflection.dds` and
per-surface specular settings must be restored before judging final metal
shine. The initial low-sample pose proof uses the source reflection DDS as an
approximation, not the complete Vision material shader or a final metal grade.

`output/knight-donor-audit/texture-audit/map_uv.py` reproduces the sampled
UV-to-mesh lookups above. One flipped-V lookup for the SC2 lower-right island
also reaches a lower mesh position, so inspect the actual textured pose before
freezing a tint boundary. These sparse probes are evidence against assuming a
torso cross, not a complete UV semantic map.

Next art gate: compare mounted and dismounted poses at equal screen scale with
the vanilla DE Knight, then show red/blue/yellow team-preview contact sheets.
Only after the author chooses a tint placement and overall look should this
become a production atlas or Barracks portrait. No source DDS or inspection
sheet belongs in git or in the game's live mod folder.
