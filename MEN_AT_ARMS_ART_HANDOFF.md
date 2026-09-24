# Men-at-Arms art and asset handoff

Updated 2026-09-23 for `UNIT-02`. Codex/Astra owns the current 3D fitting and animation
preview while Claude is busy; Claude can resume implementation from the reproducible files.
The author is editing the team-colour cross mask. This is **offline preparation**, not an
installed Men-at-Arms build.
Use `installed.json` for the current installed game state. Keep source models/textures local and
ignored per `ASSETS.md`; do not commit the downloaded FBX or donor DDS files.

## Locked visual brief

- Use the actual Stronghold Crusader 2 `MAN_AT_ARMS` body. It is a distinct `man_of_arms`
  model, not the SC2 `spearman` body mentioned in an older roadmap note.
- Keep the torso visibly shaded white. Add a **team-coloured cross** on its front, plus
  team-coloured sleeves/arms and trouser legs in a darker shade that retains the cloth and
  mail detail. Preserve skin, leather straps, gloves, boots, metal and the white field.
- Carry one spear for throws and one-handed melee stabs. Fit the short/arming sword in a
  physical sheath when not in use, then draw it for **both a sword swing and a sword stab**.
  The sword is not a purchased good. Sound timing and runtime behavior come after art QA.
- Hold a kite shield with a white face and team-coloured cross in **all animations**,
  including idle, walk, throw, spear stab and both sword attacks. It must be a real attached
  prop before sprite rendering, not painted onto frames.
- Add a readable shield block with the spear and with the drawn sword. Keep the shield
  attached through the raise, hold and recovery.

## Animation-first shield gate (author clarification 2026-09-23)

Show the author the Men-at-Arms **model and animations before a production atlas**. The proof
must include a continuous, legible **one-handed spear thrust**, **sword swing**, **sword
stab**, and **shield block**, with the shield held in the off hand throughout. Show anticipation, contact and
recovery, plus idle, walk and spear throw with continuous equipment attachments. The spear
must return to the correct hand/pose after the throw; the sword must visibly leave and return
to its physical sheath without a one-frame teleport. Check shield/body/weapon clipping and
joint continuity. A single still image or isolated key pose does not establish this. If an
action fails, iterate on the rig/action and show the limitation explicitly; do not silently
remove the shield or sword action from the brief.

Start with a short, hidden-render animation preview for the author's visual verdict, then
adapt the remaining actions and eight facings. Do not include the unit in an installed QA
build until this gate passes.

The local texture editing pack is created with
`powershell -NoProfile -ExecutionPolicy Bypass -File scripts/export-men-at-arms-textures.ps1`.
It currently lives at `C:/Users/danjo/Downloads/MenAtArms_Textures_2026-09-23`; its
`body/edit/maa-team-uvmask.png` is the author's working cross mask. The script refuses to
overwrite an existing folder, and `manifest.json` pins the 22 source files by SHA-256.

For the offline motion proof, first run `py -3.13 scripts/maa_props_extract.py` to stage the
native spear locally, then run `py -3.13 scripts/maa_actions_audit.py`. When SHCDE and Blender
are both closed, run `powershell -NoProfile -ExecutionPolicy Bypass -File
scripts/run-men-at-arms-offline-proof.ps1 -Quality draft -Frames 9 -Actions
spear_thrust,spear_thrust_native_alt,sword_swing,sword_stab -Output
output/shc2-men-at-arms/action-proofs-draft-v1`; the wrapper starts only hidden Blender with
two CPU threads at BelowNormal priority and stops its own worker if the game starts. Compose
the review with `py -3.13 scripts/maa_actions_review.py --input
output/shc2-men-at-arms/action-proofs-draft-v1`. The render and review manifests record
donor clips, source hashes and limitations. The first draft checks geometry and motion;
run a later `-Quality full` proof in a new output folder for the body, cross and metal look.
Omit `-Actions` to cover every sequence including idle, walk, throw and sword-held variants.
Neither command launches SHCDE or installs the unit.

Current evidence as of 2026-09-23: the model has 23 bones and its animation donor has 33;
the shared names needed by the proof match. The generic stab begins 95.447 donor units from
native idle at the right prop socket and 73.006 at the left, so a 0.45 s blend is staged.
The alternate native attack joins idle with zero socket-position gap, but may read as a swing
until rendered. The SC2 Lord arm supplies candidate sword draw/sheath clips; their transfer
grip, shield clearance and draw-to-attack continuity remain unapproved. After the author's
game closed, guarded hidden Blender runs produced draft and full-color previews under ignored
`output/shc2-men-at-arms/`: `action-proofs-draft-v1`, `lighting-proof-v3`,
`draw-proof-full-v1`, `sheath-proof-full-v2`, and `team-blue-full-v1`. The sword's missing-FBX-
texture magenta was fixed by binding explicit metal/leather materials, and the sheath transfer
gap fell from 26.18 to 22.43 model units after a fitted adjustment. The visible shield remains
an **unapproved motion candidate**, and the spear-to-sword stow/rearm and draw-to-attack grip
are still unsolved. The red/blue previews are illustrative, not a DE palette validation.

### Equipment fit candidate after the author's 2026-09-23 review

The author found the first shield too small, detached from the forearm and
clipping the fist; the gold-trimmed vertical sheath also crowded the sword
guard. `scripts/maa_props_setup.py` now scales the shield 2.25x from that first
proof (75.23 wide by 188.87 high in 221-unit body space). **The author approved
this size on 2026-09-23: “That's perfect size!”** Keep `SHIELD_SCALE=18` locked.
The first fixed -12-degree pitch prevented the donor spear attack from
turning the shield into a horizontal shelf, but left it too far from the arm
and too square to the body. Its original shield-back leather
islands were sideways and above the fist; an exact 10-component topology check
removes only the five leather/backing islands, retaining all five shell/rim
components and the front texture/UVs.

The shield has two attachments: a leather grip
loop through the closed fist and a separate cuff around the left forearm. The
actual fist center is `Bip01 L Hand` bone-local `(8.15, 2.42, 2.65)`, not the
Prop2 socket at the wrist; that point follows skinned hand vertices across
sampled clips. The forearm cuff centers at `Bip01 L Forearm` bone-local
`(11.9, 2.5, -0.8)`, radius 10.2. The **earlier v13 candidate** recalculated
shield position, pitch and yaw from the elbow-to-hand direction each frame.
The fitted idle sample was close to the sleeve, but the author's block review
showed that the shield still appeared to move independently. The later rigid
mount below supersedes that placement method; the v13 figures are historical
comparison evidence, not current attachment behavior.

The arming sword is 15% longer than the first proof. Its authored sheath is
dark leather with neutral steel fittings, now suspended by two belt hangers on
the anatomical **left hip** at `(23, 4, 113)` instead of floating in front of
the body. Its current 5-degree outward/15-degree rearward lean points the hilt
slightly toward the three-quarter camera. The sheathed sword is rolled 90
degrees about its long axis; the cavity is deeper around the rotated blade and
the leather collar moved to the blade's narrow sides.
Blade and guard bounds determine a 79.14-unit cavity, 5 units of tip space and
3 units of guard clearance above its mouth; narrow leather tongues cover the
7.23-unit exposed blade stem while leaving the hilt and crossguard visible.

Reproduce the focused full-color proof with
`scripts/run-men-at-arms-offline-proof.ps1 -Quality full -Frames 5 -Actions
idle,walk,spear_thrust,spear_throw,sword_swing -View three_quarter -OrthoScale
350 -Output <new-versioned-output>` only when the game and Blender are closed.
For the grip use `-View rear_three_quarter -Focus left_forearm -OrthoScale 120`;
for a sheath-only diagnostic add `-HideShield -Focus left_hip -OrthoScale 150`.
Current ignored evidence is `output/shc2-men-at-arms/equipment-review-v8/`
with close grip views in `equipment-loop-detail-v8/` and
`equipment-arm-side-v8/`, plus the sheath detail in `equipment-sheath-detail-v7/`.
The newer full-color arm-follow strip is `equipment-arm-follow-v10/` (idle,
walk, spear thrust and sword swing); `equipment-sword-axis-v9/` shows the
intermediate sword-axis adjustment. These are review candidates, not accepted
art. The current sheath side/hip closeup is `equipment-sheath-detail-v12/`.
No Men-at-Arms build was installed.

**Blocking candidate:** SC2 Swordsman `soldier.swordsman.defend_front_02` at
1.11 seconds has a raised left-arm guard, but its complete clip moves the root
roughly 90 donor units backward. The offline proof therefore retargets only
left clavicle/upper arm/forearm/hand rotation changes onto the Men-at-Arms
idle and authors a stationary 0.15-second raise, 0.20-second hold, and
0.20-second recovery. The left-hand-to-Prop2 grip transform is preserved;
root, feet and right weapon remain Men-at-Arms. `shield_block` and
`sword_block` are staged in `scripts/maa_actions_render.py`. This is **not yet
an approved animation**, and it has no DE defensive gameplay hookup. A
guarded full-color render is in ignored `equipment-action-review-v13/`, with
four action GIFs, a contact sheet and a per-frame JSON manifest. Close arm
views are in `equipment-arm-close-v11/` and the tighter upright-tilt
candidate is in `equipment-grip-block-v12/`. The guard is a visible raise,
hold and return; cuff/hand contact and visual quality still need the author's
verdict. The tilt cap was tightened from -50 to -42 degrees after the first
rear view made the shield look too shelf-like.
The author also requested a slightly raised, front-guarding **resting left
arm**. That pose adjustment is still pending; a partial blend toward the
Swordsman guard key is a candidate, but must be checked across idle, walk,
thrust and throw before it replaces the native Men-at-Arms rest pose.

### Rigid shield attachment after the author's arm-motion review

The author reported that the preceding block showed the shield move without
visible arm movement and asked to secure it to the correct body part first.
The full-size shield hides much of the left arm in a front view, but the
previous implementation also calculated a new shield rotation and forward
safety shift every frame, stretching the procedural leather straps to reach
the arm. That was not a rigid mount.

`scripts/maa_props_setup.py` now calibrates one shield-to-`Bip01 L Forearm`
matrix in idle, then reuses that exact offset for the shell, cuff and grip in
every frame. The left wrist retains its fitted forearm-to-hand orientation so
the fist stays on the fixed handle; straps are not rebuilt per pose. The
approved `SHIELD_SCALE=18` remains unchanged. The final idle/walk rear-view
proof for this attachment pass is in ignored
`output/shc2-men-at-arms/forearm-mount-review-v18/`; the wider action check
is `forearm-rigid-actions-v17/`, and the final close rear grip inspection is
`forearm-mount-detail-v19/`. Across sampled idle/walk/throw/attack/
block frames, measured cuff and grip drift stay below **0.001 donor units**.
These are geometric mount checks, not visual approval or game installation.

This attachment check also exposes an animation fault honestly: the old
Swordsman-derived `shield_block` bends the left forearm forward, so the rigid
shield tilts about **81° from vertical** in its held pose. Several unmodified
throw/attack donor poses overturn it more. Do not bake these actions or call
the block finished. The mount aligned the kite's long axis almost exactly
with the downward forearm; merely bending the arm would lay the shield flat.

**Bent-guard candidate, awaiting author review:** The next offline
revision aims the left upper arm and forearm at an authored defensive pose:
elbow out from the torso, forearm about 6° above horizontal across the shield
back, and fist near the chest. The shell is fitted upright **once** in that
pose; its existing cuff-and-hand-loop design is rebuilt at those contact
points, then the whole shield/strap assembly stays rigidly forearm-mounted.
Idle holds the guard; walking keeps only 12% of the donor's original left-arm
swing. The approved shield size remains fixed. Guarded full-color proofs are
`guard-walk-front-v22/` (three-quarter idle/walk),
`guard-walk-rear-v23/` (close rear idle/walk), and `guard-arm-side-v24/`
(close side idle). The plate tilts 8° at neutral
and 9.8–15.5° in sampled walking; cuff/grip drift stays below 0.001 model
unit. In the rear proof, the bent sleeve visibly approaches the shield back
while the face stays upright. This pose changes only the offline preview for
idle/walk; spear, sword, throw and block poses still need their own continuous
left-arm motion. The old SC2 Swordsman block remains a rejected comparator,
not a finished block. Review the arm-to-strap contact and front shield
readability before baking any production sprites.
The author said the shield now looks good and requested a straight-on view;
`guard-front-direct-v28/` contains front idle and walk frames. This proof was
made with the shield rig unchanged.
The front walk review then revealed that the shield tip clips through the
moving legs. The offline renderer now records actual leg/shield triangle
overlaps and sampled vertex clearance after skinning, including thigh/hip
boundary faces. `guard-open-front-draft-v29/` (elbow X 19, wrist-from-elbow X
-17) still intersected for two mid-stride frames. `v30/` (20.5, -15) had no
intersections across 17 samples, but the 33-frame `v31/` check narrowed to only
0.86 model units at t=0.50 s. The accepted **idle/walk-only offline pose** is
(21.0, -13.5), retaining donor limb lengths and the same rigid forearm shield
mount. `guard-open-front-draft-v32/` covers 33 walk frames: **zero triangle
intersections**, minimum sampled leg/shield vertex distance **2.8682 model
units**, cuff drift at most **0.000172**, and grip drift at most **0.000259**.
`guard-open-side-draft-v33/` shows the shield held forward throughout the step
without visibly passing through the leg. The older `guard-front-direct-v28/`
remains a regression example, not an approved walk. Attack, throw, sword and
block poses still need separate left-arm review before a production sprite
bake or game install.
`guard-open-front-full-v35/` repeats all 33 walk frames in the textured proof
and reproduces the zero-overlap, 2.8682-unit minimum sampled gap. Its
mid-stride frames 014–016 show the shield tip outside the stepping leg.

The sheath/scabbard candidate separately increases its backward rake from
15° to 27°, so the hilt leans forward for the draw while the tip stays nearer
the left thigh. The author correctly identified a false length fix: the old
mouth stopped 7.23 model units below the blade shoulder, and two rectangular
leather tongues plus separate capped fittings made the top look like added
blocks. The new candidate scales the **continuous hollow leather body along
the blade axis** to the shoulder, removes those tongues and the extra upper
band/chape, and uses one thin dark mouth rim. The sword and sheath share the
same transform. Verify hilt/guard contact, full blade enclosure and thigh
clearance in side/left-hip views before accepting it. The guarded offline
left-hip proofs are `equipment-sheath-forward-v20/` (three-quarter) and
`equipment-sheath-side-v21/` (side). Their manifest measures a 0.5-unit mouth
overlap past the blade shoulder, 5 units of tip clearance, and an 8° neutral
shield tilt, with cuff/grip drift below 0.001. The older white rectangular
pieces are gone in those images. The thin dark rim and long leather shell
look continuous; final character-scale/animation review remains pending.
No Men-at-Arms assets are installed in the game.

**Raised sheath fit candidate:** After seeing the revised
scabbard, the author asked for the sword hilt a little higher and the assembly
turned a little more toward the front. The current offline constants raise the
sheathed sword **1.25 model units** and change the sheath rake **27° → 32°**.
The leather mouth now covers the blade shoulder by 0.10 rather than 0.50
unit, so the hilt reads less buried without exposing the blade.
`equipment-sheath-raised-side-v34/` is the full-color side/left-hip idle and
walk proof. The sheath is one continuous tapered body, the guard is visibly
clear of the mouth, and the walking leg does not visibly cut through it.
Its manifest records 72.89 units of inserted blade, a 78-unit cavity, and
5.11 units of tip clearance. These values are accepted as an offline fit
candidate; draw/sheath animation and in-game scale remain unverified.

The sword does have a loaded steel color texture. The old proof shader used a
pale map with fixed glossy roughness under bright lighting, making it look
nearly white. The next candidate applies the supplied roughness, metalness and
normal maps plus a cooler/darker neutral tint. The close drawn-blade proof is
`sword-steel-close-v27/`; the blade reads light grey/silver rather than blank
white under the same proof lighting. The earlier tint trials are v25/v26.
Compare this to native swords at game sprite scale before accepting the
material change.

**Larger sword and sheath candidate (2026-09-24):** The author found the
raised left-hip fit good but a little small, and said the sword looked white.
`scripts/maa_props_setup.py` now enlarges the arming sword and the scabbard's
cross-section by **8% together**; the scabbard length continues to follow the
blade's measured inserted length. The steel alone receives a darker neutral
tint. One broad bevel plane receives deeper steel shading to make the blade
ridge visible; both steel values retain the supplied color, roughness,
metalness, and normal maps. The donor color map is intrinsically pale and
nearly uniform, so this is a legibility adjustment, not a replacement
texture. Full-color offline proofs are `sword-larger-bevel-steel-v40/` (drawn
sword) and `sheath-larger-side-v37/` (left-hip idle and walk); v36/v38/v39
were intermediate metal comparisons. Their manifests report a
108.054-unit sword, 79.18 units of inserted blade, an 84.18-unit cavity,
5.0 units of tip space, 0.10 unit of blade-shoulder cover at the mouth, and
0.47 unit of width margin around the rolled blade. The walking side view
shows a continuous sheath with no obvious thigh intersection. These are
review images only; actual DE sprite-scale color, draw/sheath motion, and
game placement still require author QA.

**Drawn grip correction (2026-09-24):** The v40 drawn preview seated the
`Bip01 Prop1` right-hand socket just below the crossguard; the leather grip's
midpoint was 4.571 model units away. The drawn sword now puts the leather
midpoint at the socket and rolls the sword **+90° about its long axis**. The
previous drawn roll was 0°. The sheathed copy retains its accepted angle,
mouth clearance, and 8% size increase. `sword-grip-axial-v42/` contains the
full-quality five-frame `sword_idle` close proof and a frame-by-frame grip
audit in `manifest.json`. Across those frames, the leather midpoint is
less than 0.00001 units from Prop1 and 1.15–1.20 units from the deformed right-hand
skin centroid, versus 4.571 and 4.84–4.89 units for the former transform.
The handle visibly passes through the closed fist. Draw/sheath transfer and
game sprite-scale fit still need separate review.

**Crossguard thickness candidate (2026-09-24):** The downloaded `Box1401`
mesh holds a separate 10,352-vertex crossbar and 12,322 pommel vertices. Only
the crossbar changes: its front-to-back depth increases **2.297 → 2.573
model units** (+12%), and the vertical thickness of its central section
increases **1.357 → 2.055 units** by moving its opposing surfaces apart.
The bar remains 20.437 units wide; the curved tips still reach the same
5.831-unit upper height. Blade, leather grip, pommel, 8% equipment size, and
the drawn hand mount stay unchanged. Full-color drawn review is
`sword-crossguard-section-v47/`; `sheath-crossguard-section-v48/` shows the
shared guard seated above the accepted sheath through idle and walk. The
proof manifests retain identical sheath insertion, mouth, and tip-clearance
numbers to the earlier candidate, and the five drawn idle samples keep the
leather grip centered in the fist. A 1× native-scale proxy comparison is in
`sword-crossguard-section-v47/guard-1x-comparison.png`; final production
sprite readability remains an art QA step.

**Selected larger sword and leg-clear sheath (2026-09-24):** After reviewing
three guard versions, the author chose the middle, restrained crossguard and
asked for another **10% increase to the whole sword and matching scabbard**.
The sword target is now **118.8594 model units** (was 108.054). Scaling the
selected guard with it gives a **3.158-unit** front-to-back depth and
**2.890-unit** central vertical thickness; the crossbar width grows with
the sword from 20.437 to 22.481 units. The stronger v51 guard shape was
reviewed and rejected as warped. The leather midpoint remains centered on
the right-hand `Prop1` socket, and the drawn blade keeps its +90° roll.
The continuous scabbard grows to a **92.677-unit cavity** for 87.677 units
of inserted blade, leaving 5.0 units at the tip; its mouth retains 0.513
units of inner depth margin around the rolled blade and 0.10 unit of cover
over the blade shoulder. The longer scabbard initially intersected the left
leg. Its mouth now sits at the outer left hip `(28, 4, 113)` with the lower
tip canted 5° outward; belt hangers still connect at the waist. A BVH audit
of five idle and five walk samples reports **zero leg/scabbard triangle
intersections**, at least **0.93 model units** of sampled surface clearance,
and the scabbard tip at least **22.71 units** above world ground. The final
offline proofs are `sword-plus10-clear-v57/` (drawn),
`sheath-plus10-clear-side-v55/` and `sheath-plus10-clear-front-v56/`
(close fit), and `sheath-plus10-clear-side-full-v58/` plus
`sheath-plus10-clear-front-full-v59/` (full walking leg and tip). The joined
front/side sheet is `front-side-walk-contact.png` in v58. These previews are
not a production atlas or an installed game change.

**Narrower scabbard profile (2026-09-24):** The author found the selected
scabbard slightly wide from the front and its opening too round. Its main
leather shell now has **6% smaller local X radii** along the whole length,
and the mouth rim has **8% smaller local X radii**. The front-view opening's
outer X:Y aspect changes from **0.809 to 0.744**. Its Y radii, wall depth,
length, left-hip anchor, and sword/guard geometry are unchanged. The mouth's
inner X half-width is **2.920 units**, leaving **2.336 units** around the
rolled blade's X half-thickness; the tighter Y margin remains **0.513 units**.
The cavity still covers the blade shoulder and leaves **5.0 units** at the
tip. A fresh ten-frame BVH audit finds **zero main-shell/leg triangle overlaps**
in five idle and five walk samples, at least **1.2065 units** of sampled
left-leg vertex-to-surface distance, and a lowest tip height of **22.712**.
Full-quality front and side idle/walk proofs are in `sheath-narrow-front-close-v62/`
and `sheath-narrow-side-close-v63/`; their old/new A/B contact sheets are
`front-idle-walk-ab-full.png` and `side-idle-walk-ab-full.png` in
`sheath-narrow-front-full-v60/`. Full-height views are v60 (front) and
`sheath-narrow-side-full-v61/` (side). These remain offline review proofs.

**Swordsman sword-melee comparators:** `sword_swing_swordsman` and
`sword_stab_swordsman` use SC2 `soldier.swordsman.attack_side_01` and
`attack_front_01` as upper-body rotation donors while retaining Men-at-Arms
root/legs and hand-aligned weapon sockets. The current Men-at-Arms swing and
generic sword stab remain available as comparison actions; no final action
mapping was replaced. `equipment-action-review-v13/maa-actions-contact.png`
contains the first side-by-side proof. The swings are legible but the large
shield can obscure the head/weapon from some angles. Eight facings and
transition continuity still need assessment before a production atlas.
All 52 sampled `v13` frames have the forearm centerline at least 7 units
behind the shield shell and estimated fist clearance of at least 2 units;
pitch/yaw/roll remain within their configured limits. These geometric checks
do not establish visual acceptance or game behavior.

**Offline clip audit for the first test:** the donor's 23-bone Men-at-Arms mesh has `Bip01
Prop1` adjacent to the right hand and `Bip01 Prop2` coincident with the left hand across
sampled idle, melee and throw clips. Attach the spear to Prop1/right hand. The first shield
proof attached to Prop2, but the later proof follows the left forearm for a steadier held
silhouette. The best existing one-handed thrust donor in
`animations/characters/soldier_master.anim` is `soldier.generic.attack_stab` (108 keys,
2.46 s): its right hand drives forward while the left hand stays separate. Its animation
skeleton contains both prop joints. The dedicated Men-at-Arms melee clips are overhead or
lateral swings and several are cued as sword swishes in `definitions/animations.xml`;
the Pikeman's spear attacks appear to engage both hands. Try a shortened/blended generic
stab with the Men-at-Arms idle, then check spear grip, shield clearance and the handoff
to `soldier.spearman.spear_throw`. The left hand rises substantially in the throw, so
inspect that shield motion explicitly. **Rig compatibility is evidence for a test, not a
claim that the shield action already works.**

## Verified donor source

`source-assets/sc2-data/assets/definitions/models.xml` maps `MAN_AT_ARMS` to
`meshes/characters/man_of_arms/man_of_arms.high.model`, its medium/low LODs, and
`ManAtArms.*`, `Pikeman.*`, `Spearman.*`, `Soldier.*` animation families. `actors.xml` maps
`Manatarms` to that model. The high mesh has 1,616 vertices, 1,693 triangles and a 23-bone
rig with the same bone names/order as the Ranger, including `Bip01 Prop1/Prop2/Prop3`.
The installed `assets.v` archive contains the high model and
`animations/characters/soldier_master.anim`; the latter has 14 native Men-at-Arms clips
(six melee attacks, two defend, two movement, four idle) and the shared Spearman throw/end
pair. This is source availability, not a tested final action mapping.

The ultrahigh diffuse `textures/characters/man_of_arms/man_of_arms.colour.dds` is 1024×1024
RGBA; the model's `texture` surface has a `team` shader override and also reads a normal map.
The diffuse **already has a white torso**, leather straps and dark mail. Its alpha varies
across 247 values and has not been mapped to exact material semantics; preserve it during
2D edits. Crusader DE ultimately needs the chosen team regions in the rendered atlas mask's
**R channel**; mask G is terrain cutaway and unrelated to cloth tint.

Codex's reproducible offline extraction is `scripts/prepare-men-at-arms-2d-sources.py`.
The ignored candidate `output/shc2-men-at-arms/2d-sources-v1/` contains the untouched
diffuse and normal DDS files, `man_of_arms-unaltered-decode.png`, a labeled RGB/alpha contact
sheet and `manifest.json`. SHA-256 of the 1024×1024 RGBA decode:
`52962EFFB346CB31636AD28D50171BE6F3F90560B203762352A39F878724B4DA`.
The source DDS and contact hashes are in that manifest. None of these are a finished
white-cross or team-mask asset.

SC2 shield candidates in `assets.v` are `meshes/props/weapons/shield.high.MODEL` (roughly
82×117 native units, tapered bottom, but its declared `weapon_shield.colour.dds` is missing
from all texture PAKs) and
`meshes/props/weapons/crusader_swordsman_shield.high.model` (roughly 63×100, tapered,
with an available texture). The second is a practical **fallback 3D candidate** if the
author's downloaded kite shield does not fit the rig or sprite scale.
SC2 has no separately named scabbard/sheath source. Its `assassin_sword.high.model` is a
smaller sidearm alternative (about 94 native units overall versus 130 for the Swordsman
sword and 74 for its dagger) if the user's arming sword proves too prominent.

The author also supplied `Kite_Shield_FBX.fbx`, `Kite_Shield_OBJ.obj` and
`PBR_Textures_kite.zip` in Downloads. The OBJ has **767 vertices and 1,172 triangles**, an
exact match for the Kite variant on bucklerowe's
[“Wankel Coffin Kite medieval shields” listing](https://www.cgtrader.com/free-3d-models/military/armor/wankel-coffin-kite-medieval-shields).
Codex staged untouched FBX/OBJ and the 1K base-colour, normal, metallic, roughness and
height maps in ignored `output/shc2-men-at-arms/shield-source-v1/`; its `manifest.json`
records all source and staged SHA-256 hashes. The base-colour UV already depicts a **white
shield with a weathered red cross**, so it is a particularly good source for a neutral
white face plus team-cross mask. This is still optional until Claude proves the held pose.

The first **offline shield texture candidate** is
`output/shc2-men-at-arms/2d-candidates/shield-team-cross-v1/`. Run
`scripts/build-men-at-arms-shield-team-candidate.py` against the staged 1K BaseColor to
recreate it in a new versioned output directory. `kite-shield-neutral-basecolor.png`
neutralizes the large cross and two small motifs; `kite-shield-cross-team-mask.png` contains
their separate 8-bit team selection. The red/blue previews and contact sheet show the
intended result. The script selects three seeded red-pigment components, preserves wood,
straps, backing and unrelated stains, and checks that pixels outside the selection remain
unchanged. Its `manifest.json` pins the source and output hashes. The cross mask is an
**input to the eventual team-color render**, not a ready DE atlas mask; Claude must validate
UV edge seams, fitted pose, production lighting and owner palettes on the real shield.

## Author-supplied arming sword

The user's `C:/Users/danjo/Downloads/arming-sword-241012.zip` (SHA-256
`10FEBB70B21540EFD0C604011F790689E1D0576847EF5A59A24CDD4A75A333B8`) contains
one FBX (five meshes, about 39,000 source vertices) and seven 4K PBR JPGs. It has no
license or attribution file and no separately named sheath. Codex staged its untouched
contents and exact per-file hashes in ignored
`output/shc2-men-at-arms/sword-source-v1/manifest.json` using
`scripts/prepare-men-at-arms-sword-source.py`. Fit it as a drawn attacking weapon and a
sheathed sidearm; the sheath itself still needs fitting/authoring.

The [source model page](https://sketchfab.com/3d-models/arming-sword-241012-662316616b8045ba8157146acfc217cb)
identifies **“Arming Sword 241012” by leeeck** and lists **CC Attribution**. The
[model's Sketchfab API license record](https://api.sketchfab.com/v3/models/662316616b8045ba8157146acfc217cb)
resolves that to [CC BY 4.0 terms](https://creativecommons.org/licenses/by/4.0/), which allow adaptation with
credit, a license link and an indication of changes. Preserve that attribution with any
published render or mod that uses this model. Draft credit in the local sword manifest;
update its change description after Claude fits or modifies the asset.

The user-supplied shield's listing names **bucklerowe** and **Royalty Free License (no AI)**,
which is **not** the sword's CC BY license. The
[CGTrader terms](https://www.cgtrader.com/pages/terms-and-conditions) permit use in an
incorporated game product, prohibit sharing the raw model as a standalone asset, and its
No AI clause excludes machine-learning/training use. Keep the shield FBX and PBR maps local;
prepare its cross mask with deterministic UV/pixel edits, not image generation. Record
voluntary credit to bucklerowe with a link to the source listing in the mod's credits if
the shield is selected. Both entries and draft credit lines are in
`THIRD_PARTY_ASSET_CREDITS.md`.

## Current 2D candidate and remaining 3D proof

The deterministic build is `py -3.13 scripts/build-men-at-arms-2d-art.py` (NumPy and Pillow
required). On a clean local output directory it extracts the actual high model and original
1024px donor diffuse, parses the mesh, audits semantic UV islands and writes an immutable
guide and team-art candidate. On this machine, `--verify` validates existing files/hashes
without replacing them. It does not use Blender, the game, AI image generation or desktop UI.

`output/shc2-men-at-arms/uv-guide-v1/semantic-uv-guide.json` keys model face IDs to exact
source-resolution masks for front/back tunic, both sleeves and trouser legs, boots, gloves,
skin, cap, coif and the existing hip prop. Its contact sheet is
`semantic-uv-contact.png`. The high model is front-facing toward **negative Y**. The front
tunic has a distinct texture area from the back; the cross can be painted front-only.
The candidate's geometric cross spans model X +/-3.5, Z 140-170 vertically and X +/-16,
Z 153-160 horizontally, projecting around texture X 276-389, Y 692-830. The central dark
chest laces intersect that area and remain visible.

The first immutable review candidate is
`output/shc2-men-at-arms/2d-candidates/maa-team-source-v1/`:

| File | Purpose | SHA-256 |
| --- | --- | --- |
| `maa-neutral-diffuse.png` | White tunic retained; sleeves and trousers moved to neutral, detail-preserving cloth tones; original alpha unchanged | `12b81303a48cb5c5c6b272e8177cd4b59bad813aba71a2f6270156fb7f717717` |
| `maa-team-uvmask.png` | Front cross, both sleeves and trouser legs for owner color; no back cross | `8ffefe2402646725d8dbb7d6d3c550150a08a7d2c36389da9d77cc9c2f3eaa61` |
| `maa-team-review-contact.png` | Unlit front/back bind-pose UV projections for original, red and blue | `aed3489b0b5bcd9d0eedb8025b0725fabc6cef1c0a9c7b1fe153f278a4196206` |

The `manifest.json` records checks and remaining limits. Pixel audit found unchanged source
alpha, white tunic RGB, belt, boots, gloves, head and hip prop; the team mask excludes back
tunic. Red/blue are illustrative multipliers, **not proof of DE palette behavior**. The
chest laces visibly interrupt the cross's vertical bar, which might merit a later art
revision after a real lighting/pose preview.

Next, get the author's verdict on the narrower **left-hip** scabbard from the
focused offline proof above, and verify shield/forearm contact through moving
actions. Then complete the animation-first gate,
including throw, sword stab, draw/sheath and continuous transitions; inspect all eight
facings under the established DE camera/light/PPU82 recipe. Check normal-map response,
cross readability and sprite scale before these source masks feed a production atlas and
one user-QA build. Keep that 3D/render work and gameplay separate from this offline art
review.
