# Stronghold 2 donor import research

Initial read-only investigation: 21 September 2026. The import trial below followed on 22 September. No game was launched and no native Granny DLL was called.

**22 September import proof:** The Python-only [blendergranny importer](https://github.com/Rasetsuu/blendergranny) at commit `aec91bbd8e244d82277d1f5435dc20feff3086f9` loaded the user's actual SH2 `light_cavalry.high.GR2` in hidden, two-thread Blender 5.2. The rider has 1,050 vertices, 1,340 faces and a 30-bone armature. Separate smoke imports succeeded for the horse (493 vertices, 405 faces, 36 bones), lance (28 vertices, 18 faces), and shield (50 vertices, 62 faces). `lc_idle_1.GR2` produced an action with 210 F-curves over frames 1–39; `horse_ha_idle_look.GR2` produced 252 F-curves over frames 1–441. Logs are local under `output/sh2-hobilar/gr2-smoke/`. A first rider-and-horse still was rendered using `scripts/preview-hobilar.py`, proving their static coordinates align plausibly. This is **not** proof of synchronized motion, weapon attachment, all actions, gameplay integration, or final isometric sprites. The importer source stays in ignored `output/hobilar-gr2-importer/` until its use and redistribution are reviewed.

**Original 21 September conclusion:** the installed game contains the complete-looking component sets needed to attempt a Hobelar/light cavalry, Horse Archer, and Spearman render. The 22 September trial above has since proved a static Hobilar mesh/skeleton/idle import; attachments and synchronized rider/horse motion remain untested. Sprite export is still a separate task.

## Installed evidence

Asset root used throughout this document:

`C:\Program Files (x86)\Steam\steamapps\common\Stronghold 2\meshes\units`

The current SC2/SH3 importer is a different format: `read_ranger_model.py` uses Vision readers, and `read_ranger_animations.py:78` requires the VBIN header. `build_ranger_scene.py:44` also applies a Vision-specific quaternion convention. Those readers and transforms cannot simply be pointed at GR2 files.

| Intended unit | Actual model components relative to asset root | Texture and assembly evidence |
|---|---|---|
| Hobelar candidate, using SH2 light cavalry | `models/light_cavalry.high.GR2` (42,970 bytes), `models/light_cavalry_lance.GR2` (10,553), `models/light_cavalry_shield.GR2` (15,110), `animals/horse_light_cavalry.GR2` (35,134) | `light_cavalry.uni` names the rider, lance, shield and separate action-specific flag GR2s. `models/light_cavalry.dds` and `animals/horse_light_cavalry.dds` are 256×256 DXT3. |
| Horse Archer | `models/horse_archer.high.GR2` (41,822), `models/horse_archer_bow.GR2` (10,547), `models/archer_arrow.GR2` (8,434), `animals/horse_horse_archer.GR2` (26,058) | `horse_archer.uni` names rider, bow and arrow. Rider DDS is 512×512 DXT3; horse DDS is 256×256 DXT3. |
| Spearman | `models/spearman.high.GR2` (41,792), `models/spear_lo.GR2` (9,060) | `spearman.uni` names the body and spear; `models/spearman.dds` is 256×256 DXT3. |

All three rider/infantry bodies also have ordinary `.GR2`, `.low.GR2`, and `.low1.GR2` versions. Start with `.high.GR2` for offline renders, then verify its skeleton compatibility with the clips; naming alone is not proof. “Hobelar” is the intended new unit identity, not a discovered donor filename.

The `.uni`, `.aml` and `AnimList.anl` files are binary. Null-terminated names in observed fixed fields are useful evidence, but arbitrary printable strings include stale trailing bytes and disabled slots. This investigation has not fully decoded their schemas or treated every printable fragment as a live attachment.

### Actual animation inputs

Rider/infantry clips are under `animations/soldier/`. `AnimList.anl` contains adjacent filename and action-label fields:

| Unit/action | Verified file(s) |
|---|---|
| Light cavalry movement/idle | `lc_walk.GR2`, `lc_canter.GR2`, `lc_idle_1.GR2` |
| Light cavalry lance preparation/attack | `lc_canter_lower_lance.GR2`, `lc_canter_lance_down.GR2`, `lc_canter_raise_lance.GR2`, `lc_canter_attack.GR2` |
| Light cavalry close combat/death | `lc_stationary_attack.GR2`, `lc_stationary_attack_left.GR2`, `lc_stationary_attack_right.GR2`, `lc_walk_attack.GR2`, `lc_death.GR2`, `lc_rear_up.GR2` |
| Horse Archer | `ha_walk.GR2`, `ha_canter.GR2`, `ha_idle_1.GR2`, `ha_idle_2.GR2`, `ha_stationary_attack.GR2`, `ha_walk_attack.GR2`, `ha_canter_attack.GR2`, `ha_death.GR2`, `ha_rear_up.GR2` |
| Spearman locomotion/idle | `soldier_walk_weapon_long.GR2` = `WALK SPEAR`; `soldier_run_weapon_long.GR2` = `RUN SPEAR`; `soldier_idle_weapon_long.GR2` = `IDLE SPEAR`; `idle_pike_spear.GR2` = `IDLE SPEAR 2` |
| Spearman combat | `soldier_attack_weapon_long.GR2` and `_2.GR2` = `ATK SPEAR` / `ATK SPEAR 2`; `attack_pike_spear.GR2`, `_2.GR2`, `_3.GR2`, `_4.GR2` = attacks 3–6; `defend_pike_spear.GR2` = attack 7; `attack_pike_spear_up.GR2` / `_down.GR2` = corresponding up/down actions |

Horse Archer firing families additionally contain `_2` through `_8` and `_e` variants. These filenames do **not** establish camera headings, elevation semantics, release time, or matching horse phases. Inspect the decoded tracks and poses before assigning those meanings.

Both `animals/horse_light_cavalry.aml` and `animals/horse_horse_archer.aml` explicitly name **the same horse animation filenames**: `horse_ha_walk.GR2`, `horse_ha_canter.GR2`, `horse_ha_idle_sneeze.GR2`, `horse_ha_idle_look.GR2`, `horse_ha_idle_hoof.GR2`, `horse_ha_rear_up.GR2`, and `horse_ha_death.GR2`, all in `animals/`. This is useful evidence for native horse-clip reuse across these two donors; it does not establish that a rider can be freely swapped or that frame rates/durations already match.

The light cavalry also supplies all 13 referenced `models/lc_*_flag.GR2` files, including `lc_walk_flag.GR2` and `lc_canter_lance_atk_flag.GR2`. Their role may include animated pennant geometry; do not assume the lance alone reproduces the complete weapon appearance.

### GR2 header check

Eleven representative body, horse, weapon and animation files were inspected as bytes. Every sample had:

- Signature `b867b0caf86db10f84728c7e5e19001e`, identified as little-endian 32-bit GR2 version 6 by [LSLib's format definitions](https://github.com/Norbyte/lslib/blob/master/LSLib/Granny/GR2/Format.cs#L198).
- Version `6`, eight sections, compression identifiers `[2,2,2,2,2,0,2,2]`; each section's stored payload bounds fit the file.
- Compression identifier 2 is named Oodle1 by the candidate importer's [constants](https://github.com/Rasetsuu/blendergranny/blob/aec91bbd8e244d82277d1f5435dc20feff3086f9/io_scene_gr2/gr2/constants.py). Header recognition does not validate decompression or animation curves.

Representative reproducibility hashes, SHA-256:

| File | Hash |
|---|---|
| `models/light_cavalry.high.GR2` | `78b5f7aed6f800598594430ea8b6ae92009d5a6c53472ec5d29bd855e56e1cea` |
| `models/horse_archer.high.GR2` | `7f63435b7e951a81feb8c47a6d746ec4b02cb143b93c23f9a703191f46936ffb` |
| `models/spearman.high.GR2` | `d3531d7d3e6fc9f3ae9d7e9110ee29c24d1fcb9616d4112005304c1dc2d5c9a9` |
| `animals/horse_light_cavalry.GR2` | `0de166837d976dbe5e0eaf7ca42dc031f8df39cde54c24a0b7bbc4dad7f3d0b1` |
| `animals/horse_horse_archer.GR2` | `f65edefec1d7799e09676080981c72a4c7414326632df5ab800874ff4d3502e1` |

## Published conversion options

1. **First candidate: Rasetsuu/blendergranny.** The author publishes a Python-only Blender importer for geometry, armatures, weights, textures, and embedded or separate animation GR2s, without Granny DLLs. Its source explicitly recognizes this old GR2 magic and dispatches Oodle1. Source inspected at commit `aec91bbd8e244d82277d1f5435dc20feff3086f9`; add-on metadata says version 0.1.43 and Blender minimum 3.6. The README reports Linux testing, pending Windows smoke testing, and further animation visual QA. This is a concrete compatibility candidate, **not published proof of these SH2 files**. [Project](https://github.com/Rasetsuu/blendergranny), [header parser](https://github.com/Rasetsuu/blendergranny/blob/aec91bbd8e244d82277d1f5435dc20feff3086f9/io_scene_gr2/gr2/file.py).

2. **Fallback research route: Norbyte/LSLib.** Published tools convert meshes and animations to/from GR2, primarily for Divinity and Baldur's Gate. The reader accepts GR2 versions 6/7 and handles compressed sections, but this alone does not prove SH2 schemas/curves will convert. Its supported project scope is not SH2. Assess the actual dependency and output path before running a converter. [Project](https://github.com/Norbyte/lslib), [reader](https://github.com/Norbyte/lslib/blob/master/LSLib/Granny/GR2/Reader.cs).

3. **Blender 5 bridge, secondary:** harpoonlobotomy's GR2 importer combines separate animation/armature inputs and avoids reliance on Blender's removed Collada importer. It depends on Divine/Granny components and its author reports testing BG3 assets, with animation/retargeting work still developing. It is less suitable for the first dependency-free SH2 trial. [Author's project](https://github.com/harpoonlobotomy/GR2_importer_for_blender_5).

4. **Exclude the popular SWTOR-specific GR2 add-on:** its authors explicitly state that its GR2 variant is incompatible with other games. Matching file extensions are insufficient. [SWTOR importer README](https://github.com/SWTOR-Slicers/Granny2-Plug-In-Blender-2.8x/blob/master/README.md).

RAD's own [customer list](https://www.radgametools.com/granny/customers.html) confirms Stronghold 2 as a Granny title. At the 21 September research stage, no SH2-specific Blender mesh-plus-skeletal-animation success had been established; the local trial recorded at the top of this document now supplies that bounded proof. An old community “GR2 converter” listing could not be inspected successfully and is not evidence of a working Blender export.

## Bounded next implementation

1. Pin and review the Python importer source, then run an isolated offline parse/import trial on **Spearman high body + its own idle/walk + spear**. It avoids the rider/horse assembly variable. Emit counts, bone names/parents, inverse bind matrices, weight sums, material bindings, duration/track metadata and missing-track diagnostics; save the converted result outside the installed game.
2. Require meaningful pose evidence: rest pose, several walk samples, and a complete spear attack. Check finite transforms, valid indices, normalized skin weights, stable feet, unbroken elbows, and weapon attachment across the whole action. Do not silently discard unknown curve types or missing bones.
3. Import light cavalry and its horse separately, using their own LC and horse-HA clips. Recover attachment/placement transforms from decoded data or demonstrated donor assembly evidence. Validate shared coordinates, scale, saddle position, root motion and synchronized times before combining them. First mounted proof should include idle, walk, lance lowering, attack, and death.
4. Repeat with Horse Archer, its bow/arrow, and its own horse. Validate hand-to-bow alignment, arrow nock/release, rider aiming while the horse moves, and synchronized death. Track names and root transforms must be checked; do not infer clip directions from `_2`–`_8` suffixes.
5. Only after those proofs, adapt the imported scene to the existing approved isometric camera/light/render and atlas pipeline. Keep unit scale/ground contact appropriate to each donor. Native DE action timing, mounted carrier behavior, frame indexing and additive identities are separate tasks from asset conversion.

**Mixing remains unproven:** SH2 Spearman animations cannot be assumed compatible with the SC2 Ranger rig, and a humanoid model cannot simply be placed on a horse and called a mounted animation. Even related SH2 riders may differ in bind transforms, saddle/root offsets, attachments or track names. The lowest-risk first deliverable uses each donor's existing body, equipment, skeleton and native clips together; substitutions or retargeting come after measurable baseline success.
