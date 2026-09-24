# Templar and Champion donor handoff (`UNIT-04`)

Read-only asset inventory and model-parser smoke test, 2026-09-24. **Nothing here is
installed or art-approved.** The ordinary DE Knight stays unchanged. The planned
SC2 mace unit is **Templar**; the SH3 sword unit is **Champion**. Both need mounted
and dismounted presentation. Their future horse is paid once at recruitment and
remains bound through mount/dismount, as already specified in `ISSUES.md:UNIT-04`.

## Reproduce the local evidence

Run from the repository root, with no game or Blender launch:

```powershell
py -3.13 scripts/inventory-knight-donors.py
py -3.13 scripts/stage-knight-donors.py
py -3.13 scripts/probe-knight-models.py
```

The first command reads the installed XOR-0x55 ZIP archives and Vision animation
banks without exporting donor binaries. It records the precise source paths, sizes,
SHA-256 hashes, model/actor definitions, Knight/Horse animation routes, decoded clip
lengths, voice event IDs and audio-bank locations in ignored
`output/knight-donor-audit/manifest.json`. The second copies **only** the enumerated
models, material XMLs, relevant DDS textures, rider/horse animation banks and SH3
`knight.lua` into ignored `output/knight-donor-audit/local-source/`; it verifies every
hash and refuses a mismatched existing file. Neither stages audio nor modifies the
installed games. All staged binaries and decoded model JSONs stay out of git per
`ASSETS.md`. These scripts can be rerun before a render to detect game updates.

`read_ranger_model.py` successfully parsed all seven staged high-detail body,
horse and weapon meshes. Its ignored JSON outputs are under
`output/knight-donor-audit/{sc2-rider,sc2-horse,sc2-mace,sh3-rider,sh3-horse,sh3-sword,sh3-shield}-model.json`.
The third command writes a compact `geometry-smoke.json` with mesh counts,
bounds and explicit model-bone/animation-bank gaps.
This verifies Vision geometry/weights, **not** skeleton motion, attachments, 3D
appearance or sprite quality.

## Exact donor components and observed geometry

| Unit | Body and horse in archive | Weapon/other prop | Parsed geometry |
|---|---|---|---|
| Templar, SC2 | `assets/assets.v`: `meshes/characters/knight_templar/knight_templar.high.model`; `meshes/characters/knight_horse/knight_horse.high.model` | `meshes/props/weapons/knight_templar_mace.high.model` | Rider 1,768 vertices / 2,301 triangles / 28 bones; horse 1,805 / 2,376 / 26; mace 146 / 184, rigid. |
| Champion, SH3 | `assets/core.v`: `meshes/characters/knight/knight.high.model`; `meshes/characters/knight_horse/knight_horse.high.model` | `meshes/props/weapons/sword.high.MODEL`; `meshes/props/weapons/shield.high.MODEL` | Rider 1,596 / 1,630 / 23; horse 1,957 / 2,376 / 26; sword 92 / 64 and shield 185 / 218, both rigid. |

SC2 `definitions/actors.xml` maps `Knight` to `TEMPLAR_KNIGHT`; SH3 maps it to
`KNIGHT`. Their `definitions/models.xml` entries supply the exact high LODs and
Knight/Horse animation families. The separate SC2 `THE_TEMPLAR` model is a lord
model; **do not mistake it for the Templar troop**. The mace's SC2 material points
to the rider's colour/normal maps. The horse's material override points to
`knight_templar_horse.colour.dds` and `.normals.dds`, giving the Templar its
authored horse barding. Use that override rather than the generic horse resource
path embedded in the model metadata.

SC2 rider and barded-horse textures are in ordinary ZIP
`assets/textures.ultrahigh.pak`; the selected diffuse/normal files are the 512px
tier. SH3 knight, horse and weapon textures are inside `assets/core.v`.
`manifest.json` gives all exact paths and hashes. SH3 sword and shield use shared
`textures/props/` sheets, while the knight and horse have colour plus reflection
maps. A staged file is an original donor asset, not a publishable mod output.

The SC2 rider's 28 model bone names are all present in its 40-bone hero animation
bank; its 26-bone horse matches the horse bank's 26 names. SH3 horse's 26 names
are all in its 40-bone horse bank. **SH3 rider exception:** the model includes
`Bip01 Spine1`, but its 40-bone hero bank does not; the 33-bone soldier bank does.
Do not silently assign a nonexistent hero track. Preserve that bone's bind pose
or demonstrate a retarget, then inspect torso deformation through every mounted,
foot and mount pose. The shipping game can resolve this through its own animation
binding; our Python/Blender pipeline must prove its equivalent.

## Native animation evidence and handoff choices

`definitions/animations.xml` exposes 26 SC2 Knight routes and 29 SH3 Knight routes.
The decoded Vision banks verify the named `hero.knight.*` clips and lengths.

| Needed visual state | SC2 evidence | SH3 evidence |
|---|---|---|
| Foot movement/idle | `hero.knight.walk_01`, `run_01`, `idle_01/02/03` | `hero.knight.walk`, `run`, `idle`; generic idle also routed |
| Mounted movement/idle | `horseback_walk`, `horseback_canter`, `horseback_idle_01/02` | `horseback_walk`, `horseback_canter`, `horseback_idle`, `_2` |
| Mounted attacks | `horseback_stand_attack_01/02/left`, `horseback_canter_attack`, `horseback_walk_attack` | corresponding `horseback_stand_attack`, `_2`, `_left`, canter/walk attacks |
| Foot attacks/defence | Knight XML routes several `hero.lord.attack_front/side` clips and `hero.knight.defend_01`; its bank also contains distinct `hero.knight.attack_front/side` sequences | Knight XML routes `hero.knight.attack_circle/hack`, `hero.lord.slash_1/2`, `hero.generic` combo/lunge/wield and defend clips |
| Mount/dismount | Both XML labels reference **one** `hero.knight.mount_horse` clip: 23 keys, 2.033 s | Same clip and length; second `hero.knight_mount_horse_2` variant is also 23 keys, 2.033 s |
| Horse movement/death | `animal.horse.walk_01`, `gallop`, idle, rear-up, `die` in 26-bone horse bank | same basic actions in 40-bone horse bank |
| Foot deaths | `Hero` and `Soldier` groups route shared arrow, hit and sword deaths from `soldier_master.anim` | same shared route pattern |

The **SH3 source script confirms dismount direction**: `scripts/actors/military/knight.lua`
plays `Animations.Knight.DISMOUNT_HORSE` and immediately calls
`ReverseAnimation(true, true)`. That XML label points to the same `mount_horse`
sequence as mounting. It holds a horse object, mounted/mounting flags and a
mounted-only shield; `OnSerialize` writes horse, flags and shield references.
Its `SetMounted(true)` positions the horse at the knight, adds the horse as a
damage proxy, attaches the shield and switches to running gait; dismount
reverses those choices. Non-gatehouse tunnel entry and ground-entity changes
force a dismount in that donor script, while automatic remount on exit is still
marked TODO there. These are observed SH3 mechanics, not yet DE capabilities.
This is donor-game evidence for the visual transition and state design, **not an
implementation in DE**. SC2 has the same XML mapping; reverse playback there is
inferred from SH3, because no matching SC2 `knight.lua` appears in `assets.v`.
The SH3 alternate mount clip is present but that script uses the first clip.

The SH3 actor script attaches generic `Models.SWORD` at `Bip01 Prop1` and a
`Models.SHIELD` at `Bip01 Prop2` only while mounted. Thus the installed donor is
a sword-bearing Knight, but the user's requested **two-handed Champion look is
not yet visually proved** by model names. Check foot attack poses and grip before
calling it a two-handed sword or changing its silhouette. Similarly, SC2 mace
attack clips must be checked for actual mace-to-hand alignment and readable
weight, not merely accepted because they are in the Knight family.

### Bounded static pose preview

Once no game **or other Blender** process is running, this guarded wrapper
produces four equal-scale original-donor stills and a labelled comparison:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/run-knight-donor-static.ps1 -Samples 8 -Size 448 -Output output/knight-donor-audit/static-preview-next -AttackCheck
```

The wrapper launches only hidden Blender (`--background`, two threads,
BelowNormal priority), refuses an existing game or Blender job, and stops only
its own worker if a game starts. It never installs a mod. The render script uses
the decoded Knight/Horse idle clips, raw Prop1 weapon socket, and SH3's
mounted-only Prop2 shield for first-pass attachment QA; `comparison.png` keeps
the same camera and pixels-per-world-unit in its four core cells. The optional
`-AttackCheck` also renders three SH3 foot hack moments for two-hand grip QA.
Use a new output name for each run; the wrapper refuses to overwrite previews.
SC2's horse animation bank root rests at the origin while its horse model root
rests at `(0,160,177)`; the proof rig aligns these rest frames before sampling
the native motion. This is a **pose
proof**: it approximates SH3's reflective and fabric submeshes with the source
reflection DDS, but does not reproduce the Vision material shader, donor normals,
finished team colour, shadows, action timing or a DE atlas. The rider diffuse
alpha marks head/crest UV regions, not a proved torso cross; both knight torsos
need an authored team-colour mask. `manifest.json` beside the output records
the hashes, pose times, camera, geometry bounds and known rig limitations.

Blender occupancy from Claude's concurrent Hobilar render queue may postpone
this proof. Do not bypass the wrapper's busy check to force it through.

## Voice and sound evidence

SC2 `assets/en.v` contains `sound/en/milspeech_knight_def.fsb` (1,784,256 bytes);
SH3 has loose `assets/sound/en/milspeech_knight.fsb` (1,787,264 bytes). Each game's
`scripts/sound_defs.lua` exposes 25 `Sound.Milspeech.Knight` event IDs, including
`MOUNT`, `DISMOUNT` and `NOTMOUNT`. The bank and complete event map are hashed in
the ignored manifest. This proves available voice sources, **not** decoded cue
contents or a DE speech hook. The animation XML also tags Knight footsteps and
armor movement around mount/dismount. Use the existing Ranger packed-audio path
only after verifying the event-to-clip mapping and avoiding conflicts with native
Knight/Swordsman combat SFX. No donor FSB or WAV belongs in git.

## Concrete next art and runtime gates for Claude

1. Make separate, headless, low-sample Templar and Champion **foot + mounted**
   pose strips from their own staged body, horse, weapon and textures. Start with
   native donor idle, walk/canter, one foot hit and one mounted hit. Verify prop
   sockets, horse saddle/root alignment, armour, mace/sword grip, barding, and
   the SH3 Spine1 bind fallback. Keep original donor proportions and one common
   ground pivot. Show the user these before full atlas rendering.
2. Preview the entire 2.033 s mount clip and its reversal beside the horse, plus
   start/end blends to foot and horseback idles. Check both sides in the eight
   facings. Do not render a one-frame mount toggle. Use paired rider/horse
   movement, death/corpse and sound-event timing; explicitly map unmounted vs
   mounted death art. Use `WORLD_GRAPHICS_PIPELINE.md` and Hobilar's proven
   Knight-carrier target as the first 30-degree world-camera, PPU82, ground
   pivot, team-mask and shadow baseline, then compare at native DE Knight
   relative size. Those numbers are a **visual starting preset**, not a
   guaranteed exact source-game camera for either new unit.
3. Create a semantic action-to-native-Knight-frame map for **both modes** before
   full baking. Current `HOBILAR_RUNTIME_ROUTE.md` and target atlas give the
   mounted Knight carrier mapping; they do not prove an unmounted DE Knight
   mapping. Inventory native DE dismounted visual states or design a controlled
   alternate carrier/state. Ensure attacks, death, corpse, selection and editor
   ghost all have art. Keep the ordinary Knight and Hobilar unaltered.
4. Design the mount command as a **separate runtime milestone**. Exact variant
   global ID and the same horse entitlement must survive mount/dismount,
   interruption, save/load, death, capture, selection and orders. Never charge
   another horse or heal on toggle. Check pathing and wall/tunnel access in each
   mode, and preserve singleplayer gating. Source SH3 `knight.lua` is a useful
   state-machine reference but cannot be copied into SHCDE as-is.
5. Freeze combat numbers only after separate balance tests: Templar mace
   specialises against heavy armour; Champion sword excels against light units
   while still doing Swordsman-equivalent damage to armoured units. The ordinary
   Knight remains the base unit. Share the 14-slot Barracks presentation route,
   with Champion in the final slot. Build and user-QA one change at a time.

This handoff covers **asset presence and parser compatibility**, not a complete
Blender rig, transition render, private atlas or gameplay unit. The next visible
deliverable is the mounted/dismounted pose and transition proof, not an install.
