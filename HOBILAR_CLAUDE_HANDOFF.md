# Hobilar hand-off: first complete in-game sprite candidate

Read `CLAUDE.md`, `ISSUES.md` (`UNIT-05a`/`UNIT-05b`), `installed.json`, `HOBILAR_PREVIEW.md`, `SH2_IMPORT_RESEARCH.md`, and `WORLD_GRAPHICS_PIPELINE.md` before editing. This document is the immediate task list, not evidence that the unit already works in game. The user approved the latest white, ribbed Hobilar appearance and the **front-only** cross preview on 2026-09-22. The first release remains Ranger-only; Hobilar work belongs in an isolated candidate/dev build until separate user QA.

## What Claude should do next, in order

1. **Prove the complete donor assembly and motion offline.** Import SH2 `light_cavalry.high.GR2`, `horse_light_cavalry.GR2`, the lance, shield, and action-specific flag/pennant mesh. Resolve attachment transforms; the current still **hides** lance and shield because their imported origins are detached from the rider's hands. Sample idle, walk, canter, lowered-lance movement, attacks, rear-up, and death over time. Confirm rider/horse/flag phase alignment, ground contact, weapon position, no clipping, and a stable corpse/end pose. Do not infer complete motion from the frame-12 still.
2. **Make the approved appearance production-ready.** The user's latest source is `C:\Users\danjo\Downloads\Gemini_Generated_Image_x08t5nx08t5nx08t.png` (1024×1024; SHA-256 `4C1442A4223FC0847C034013ADA336C13D8CD5D591CEAC4EE263E526D20D606F`). `scripts/prepare-hobilar-user-atlas.py` made the local 256×256 preview input `output/sh2-hobilar/user-previews/gemini-x08t5n-20260922-020314-native.png` (SHA-256 `1955EC901C090C03CE7B8EF87E306A358AECECCB1C15733CC1693B6FD954F14C`), restoring the original DDS specular alpha. Preserve the user's white folds, black sleeves/trousers, horse, and face. Keep originals and intermediate images out of git per `ASSETS.md`.
3. **Separate color from player selection.** The red paint on the approved cross is a *placement guide*, not final red diffuse. Create neutral, shaded cross pixels in the beauty pass and a separate red-channel team-selection mask **on the front torso only**. The back torso has no cross and mask R=0. The rider's original SH2 DDS alpha encodes specular information; do **not** invert it as was done for the SC2 Ranger. Render the small fabric pennant on the spear and give its fabric a team-color selection too; leave the spear shaft/metal and non-fabric attachments unselected. Verify red, blue and another palette color before packing.
4. **Render the complete eight-facing action set.** Use a fixed orthographic camera and rotating rig, compare at equal in-game scale with native DE cavalry (especially Knight), and retune the provisional 30°/light/PPU values for this mounted donor. For every mapped game action, produce ordered frames, timing/hit/recovery markers, a common ground pivot, color image, matching RGBA mask, and shadow. Account for all 13 rider clips, seven horse clips and 13 action-specific flag files in a coverage table; some may be alternates, but no used state may silently fall back to Archer/Knight art or freeze. Flag/pennant motion and its team mask must survive all relevant poses.
5. **Pack and validate a candidate atlas offline.** Follow `WORLD_GRAPHICS_PIPELINE.md` for native mask channels, cutaway green, alpha agreement, pivot-preserving crop, projected black shadow, and Unity atlas metadata. Build to a new ignored candidate folder; never overwrite `output/ranger-atlas-balanced/`. Produce a frame/action coverage report and small proof sheet for idle, movement, attack, death, front/back team color, and a banner in motion. Verify no missing frames or clips, wrong-direction snaps, detached weapon, unmasked banner, red tint on the back, or clipped horse/lance.
6. **Only then attempt an in-game dev QA build.** A sprite atlas is not itself a functioning new mounted unit. Choose and verify a native mounted carrier and exact global unit identity; preserve ordinary Knights and all existing units. Check recruitment/payment (`spear + horse + leather armour` is the user's intent), selection, orders, save/load and rendering before claiming a working Hobilar. The current 14-slot Barracks shows Hobilar as a disabled future entry. If a dev build is attempted, follow `CLAUDE.md`'s single-issue version/install/headless gate, and let the user perform visible game QA. Do not put Hobilar into the Ranger-only release stream merely because the atlas renders.

## Donor files and action coverage

Installed SH2 root: `C:\Program Files (x86)\Steam\steamapps\common\Stronghold 2\meshes\units\`.

- Rider: `models/light_cavalry.high.GR2` and `models/light_cavalry.dds`.
- Horse: `animals/horse_light_cavalry.GR2` and `animals/horse_light_cavalry.dds` (also `_2` through `_5` diffuse variants; choose intentionally).
- Equipment: `models/light_cavalry_lance.GR2`, `models/light_cavalry_shield.GR2`, and **13** `models/lc_*_flag.GR2` files. A hidden Blender smoke import of `lc_idle_1_flag.GR2` proved that one flag file contains a skinned mesh `LC_lance02` (22 vertices, 18 faces, 8-bone armature) and an embedded `lc_idle_flag.max` action over frames 1–79. Its `LIGHT CAVALRY SUB` material resolved to a blue-ish diffuse color but no texture image in this importer. This is **not** proof of correct spear attachment, of synchronized timing, or that every face is fabric. Inspect geometry before selecting team-colored faces; do not tint the shaft by applying one mask to the whole component.
- Rider clips under `animations/soldier/`: `lc_idle_1`, `lc_walk`, `lc_canter`, `lc_canter_lower_lance`, `lc_canter_lance_down`, `lc_canter_raise_lance`, `lc_canter_attack`, `lc_stationary_attack`, `lc_stationary_attack_left`, `lc_stationary_attack_right`, `lc_walk_attack`, `lc_rear_up`, `lc_death` (`.GR2` each).
- Horse clips under `animals/`: `horse_ha_walk`, `horse_ha_canter`, `horse_ha_idle_sneeze`, `horse_ha_idle_look`, `horse_ha_idle_hoof`, `horse_ha_rear_up`, `horse_ha_death` (`.GR2` each). The `.aml` uses the same horse death file for multiple death labels; it does not prove the mounted pair is synchronized.
- Flag components under `models/`: `lc_canter_atk_flag`, `lc_canter_flag`, `lc_canter_lance_atk_flag`, `lc_canter_lance_dn_flag`, `lc_canter_lance_up_flag`, `lc_death_flag`, `lc_idle_1_flag`, `lc_rear_up_flag`, `lc_stat_atk_lft_flag`, `lc_stat_atk_right_flag`, `lc_stationary_atk_flag`, `lc_walk_atk_flag`, `lc_walk_flag` (`.GR2` each). Inspect each embedded action and pair it with the matching rider state by pose and timing, not name alone.

All 13 rider clips, all 13 flag components with embedded actions, and all seven horse clips **decoded and imported** in a hidden Blender probe. The durable local log is `output/sh2-hobilar/gr2-smoke/all-actions-import-20260922.log` (SHA-256 `692E11D739AE23E34356AC261D8CE7B4375E7E5C493186DD5468F2BC90A941A9`). This proves file readability and frame ranges, **not** synchronized motion or correct attachment. The verified importer ranges provide the first pairing table below; names are listed without `.GR2` for brevity.

| Rider clip | Flag component | Importer ranges (rider / flag) | Horse candidate |
|---|---|---|---|
| `lc_idle_1` | `lc_idle_1_flag` | **1–39 / 1–79 (mismatch)** | one of `horse_ha_idle_look` 1–441, `idle_sneeze` 1–201, `idle_hoof` 1–65; choose and resample deliberately |
| `lc_walk` | `lc_walk_flag` | 1–81 / 1–81 | `horse_ha_walk` 1–81 |
| `lc_canter` | `lc_canter_flag` | 1–39 / 1–39 | `horse_ha_canter` 1–39 |
| `lc_canter_lower_lance` | `lc_canter_lance_dn_flag` | 1–39 / 1–39 | `horse_ha_canter` candidate |
| `lc_canter_lance_down` | `lc_canter_lance_atk_flag` | 1–39 / 1–39 | `horse_ha_canter` candidate |
| `lc_canter_raise_lance` | `lc_canter_lance_up_flag` | 1–39 / 1–39 | `horse_ha_canter` candidate |
| `lc_canter_attack` | `lc_canter_atk_flag` | 1–39 / 1–39 | `horse_ha_canter` candidate |
| `lc_stationary_attack` | `lc_stationary_atk_flag` | 1–81 / 1–81 | stable horse pose; no dedicated horse attack clip found |
| `lc_stationary_attack_left` | `lc_stat_atk_lft_flag` | 1–49 / 1–49 | stable horse pose |
| `lc_stationary_attack_right` | `lc_stat_atk_right_flag` | 1–81 / 1–81 | stable horse pose |
| `lc_walk_attack` | `lc_walk_atk_flag` | 1–81 / 1–81 | `horse_ha_walk` candidate |
| `lc_rear_up` | `lc_rear_up_flag` | 1–141 / 1–141 | `horse_ha_rear_up` 1–141 |
| `lc_death` | `lc_death_flag` | 1–79 / 1–79 | `horse_ha_death` 1–79 |

These are **test pairings, not recovered SH2 synchronization**. Inspect roots and sample poses, especially idle and attack states, then choose the actual resampling and transition rules before sprite export. Record whether a unique hit reaction or ranged-death pose exists; the current inventory proves only one named rider death clip, so any reuse must be explicit. Check the actual DE carrier action table for additional mandatory slots.

## Approved visual proof and its limits

The latest no-back-cross preview is:

- Front: `output/sh2-hobilar/candidates/hobilar-gemini-front-nocross-test1-neutral.png`.
- Back: `output/sh2-hobilar/candidates/hobilar-gemini-back-nocross-test1-neutral.png`.

`scripts/preview-hobilar.py --back-crossless-preview --team neutral` assigns a separate material to 44 back-facing torso polygons (`normal.y > 0.05` and torso UV island). It neutralizes red paint in the **back material only**; the front remained visually unchanged (9 of 589,824 render pixels differed, each by at most 1 channel value). The imported front and back share the same torso UV island, so removing red from the single atlas would erase it on both sides. This is a **preview technique**. Production must create neutral beauty shading and a front-only team mask, with zero team mask on the back, through every action and facing. The current flag is not included in these stills.

The successful stills use the real donor GR2 meshes and idle pose, not a fabricated 2D character. `scripts/preview-hobilar.py` sets Blender image alpha mode to `CHANNEL_PACKED` because the torso can have DDS alpha zero while its RGB is visible. It runs hidden Blender 5.2, two threads, BelowNormal priority. The local Python-only importer is `output/hobilar-gr2-importer/` at commit `aec91bbd8e244d82277d1f5435dc20feff3086f9`; it is ignored and must be present locally. The previous `HOBILAR_PREVIEW.md` explains the exact still-render command and camera. Its preview light rig re-aims the fill and is **not** the byte-identical approved Ranger world rig.

## Mask and animation acceptance for the first in-game attempt

- DE mask **R** selects team tint on front cross and pennant fabric only; **R=0** on back, horse, shaft, metal, ordinary white cloth and shadow-only pixels. Mask **G** follows the native height/cutaway convention, **B=0**, and **A** equals the final color sprite alpha. Do not copy Ranger's donor-alpha rule to this SH2 asset. See `WORLD_GRAPHICS_PIPELINE.md` for the measured gradient, shadow and atlas contract.
- All eight facings retain the centered front cross, plain back, team-colored moving banner, stable hand/lance attachment, horse/rider synchronization, and coherent scale/lighting. Test at least red and blue player colors; neither should leave baked red on the front or back.
- Every action needed by the chosen in-game carrier has an explicit frame range and mapping. Walking and attacks should not snap between unrelated poses; death must finish in a usable corpse frame. A clip filename alone is not evidence of adequate animation coverage.
- Keep the Ranger approved atlas/audio and currently installed files unchanged during art development (`installed.json` recorded version 0.4.3 when this hand-off was written; check it again before work). No visible game/app launches; only `scripts/test-headless.ps1` may start the game, and the user handles visual QA.

The first in-game rendering attempt is reasonable **after** the offline motion/attachment and atlas gates above. It remains an experiment until the user confirms the result in game. Keep unresolved issues and candidate hashes in `ISSUES.md`/the candidate manifest so the next iteration can target one defect at a time.
