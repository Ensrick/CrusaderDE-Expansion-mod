# SH2 Hobilar: where it actually stands

Updated 2026-09-22 after the mounted motion and DE-style mask proofs. Read this before believing any screenshot. The short version:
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
5. **The actual mounted assembly and action-specific pennant work in bounded motion.** The lance
   points horse-forward, the shield mounts on the left forearm, and the moving 18-face pennant
   is translated onto the spear every frame. Thirteen rider and pennant actions and seven horse
   actions import; a provisional 16 fps plan contains 1,960 semantic frames. See
   `HOBILAR_FLAG_ATTACHMENT.md`, `HOBILAR_MOTION_PROOF.md` and `HOBILAR_BATCH_RENDER.md`.
6. **A three-frame finished mask/shadow proof passes.** Canter attack, stationary attack and
   final death at one facing have byte-matched beauty/mask alpha, selected front cross and cloth
   pennant, native-style cutaway G, B=0, compact black shadow, and preserved pivot. It is at
   `output/sh2-hobilar/finished-proof-compact-20260922-225743/`; the validator reports PASS.
7. **A real two-facing hidden production smoke passes.** At provisional PPU82 and 64 samples,
   d00 front and d02 flank idle frames were rendered through the resumable path; the independent
   `smoke-validation.json` reports PASS for both. See
   `output/sh2-hobilar/candidates/hobilar-first-pass-smoke-20260922-v2/`. The driver rejects a
   full 1,960-frame semantic bake while the exact 2,080-slot Knight route is built.
8. **The exact Knight phase path passes a two-pose smoke.** `body_knight-0` and its halfway
   `body_knight-0x` rendered as distinct walk poses at rational phases 0 and 1/32; four native
   names alias those two exact renders across parity families. The independent validator reports
   PASS at `output/sh2-hobilar/candidates/hobilar-knight-target-smoke-20260922/`. A partial alias
   manifest is deliberately un-packable; no game atlas exists.

That is a real result: it says this process can reach a game that never had a remaster.

## What it is NOT

The original eight-facing sheet is **eight stills of one frozen pose** (idle frame 12). Later
motion and finished proofs are also bounded samples. None is a complete sprite set or installed
unit. The 1,960-frame semantic Hobilar set has not been rendered; the 2,080-slot Knight mapping
and its **944-unique-pose** direct target plan are offline candidates. The first target two-pose
smoke passed, but atlas packing, recruitment, editor placement and in-game QA remain open.

## Lighting and scale in the current candidate

The early preview made the steel helmet appear nearly white in several facings. Its face-region
texture is byte-identical to the original SH2 file, so this is a lighting/material issue rather
than a retexture error. The later bounded render uses a 30° orthographic camera, a +45° mounted
flank proof, compact shadows and PPU 82. `output/sh2-hobilar/native-scale-audit-20260922/` compares
it at equal displayed PPU 64 with native Horse Archer and Knight; it reads as light cavalry rather
than Knight-sized. `output/sh2-hobilar/lighting-ab-20260922/` compares Medium High Contrast with
Look None. The brown donor horse is naturally darker than the native gray and white cavalry, so
an absolute brightness match would flatten its material. The current higher-contrast look keeps
more metal/white detail; final game-scale visual QA is still needed.

## Hand attachment: measured, 2026-09-22

Stage 2 below was the stated blocker - "the lance and shield import, but their donor origins are
detached from the rider's hands". `scripts/probe-hobilar-attachment.py` measures why, and the
answer is better than feared: **nothing is broken, the props are simply authored in their own
local space and expect to be parented to bones.**

* The rider's armature is `Bip01`, 30 bones, 213.2 units tall, and it carries a dedicated prop
  socket: **`Bip01 Prop1`**, head `(-33.99, -34.14, 222.41)`, tail `(-33.87, -30.15, 222.34)`.
  It sits on the **right** side, beside `Bip01 R Hand` at `(-38.62, -27.50, 230.29)`, and points
  along **+Y** (forward). That is the lance socket, named as such by the donor rig.
* The **lance** is one mesh, `LC_lance02`, 28 vertices, spanning **z -153.4 to +286.8** with x and
  y centred on `(0.21, 0.79)`. So it lies along its **own local Z**, centred on its own origin -
  which sits 153 units from the butt and 287 from the tip, the natural couched grip. It is not
  posed into rider space at all, which is why world-space proximity finds nothing nearer than a toe.
* The **shield** is one mesh, `Object01`, 50 vertices, an 87x87 disc extruded 28.8, with its origin
  **13 units in from one edge** rather than at the centre - an arm-strap position, not a boss.
  Nearest bone in world space is ~100 units away, the same local-space story.

So the mount is a parent plus a rest transform, not a solve: seat the lance's origin on
`Bip01 Prop1` with its local +Z along that bone's axis, and strap the shield to the left arm
(`Bip01 L Forearm` head `(36.86, -6.76, 245.72)` / `Bip01 L Hand` head `(35.39, -30.49, 229.02)`).
Raw numbers in `output/sh2-hobilar/attachment-probe.json`.

**Later result:** `hobilar_flag_mount.py` fixes the spearhead direction, and `hobilar_mount.py`
straps the shield to the left forearm. The 15-frame broadside attack/death sample shows a
continuous attached pennant when registered by translation only; forced pennant rotation had
caused a visible spike. Full-clip and eight-facing clipping checks remain for the batch bake.

## What remains before this is a unit

Roughly in order, each a real stage rather than a tweak:

1. **Timed animation — sampled, full bake open.** All 13 rider/pennant actions and seven horse
   clips import. A 1,960-frame semantic plan and bounded motion sheet exist. Idle rider repeats
   twice over the longer flag cycle provisionally; the horse idle is stretched. Render and inspect
   every source action and eight facings before treating the timing as settled.
2. **Hand attachment — bounded proof done.** The lance, shield and moving pennant are mounted in
   the diagnostic scenes. Verify all frames in the full candidate for intersection and drifting.
3. **Production lighting and camera — candidate selected.** Start at 30° elevation, 45° flank,
   PPU 82, Medium High Contrast and 64 Cycles samples; compare the result at native game scale.
4. **Shadow and mask reconstruction — three-frame proof done.** Shadow projects rider, horse and
   shield only. Mask R selects the **front cross and team-colored pennant fabric**; back cloth,
   horse, shaft, metal and shadow stay R=0. Mask G follows the native cutaway gradient, B=0 and
   A exactly matches beauty. Extend the validated rules over the full batch.
5. **Native mapping and atlas packing — candidate only.** Knight is the mounted carrier candidate.
   Its sparse 1,568 normal plus 512 `x` frame inventory and native request ranges are recorded in
   `HOBILAR_RUNTIME_ROUTE.md`. `runtime-research/hobilar-knight-atlas-candidate.json` expands to
   all 2,080 names, including both parity-selected weapon families. The direct-evaluation plan
   from `scripts/plan-hobilar-knight-target.py` needs 944 unique `(clip, exact fraction, facing)`
   renders; identical slots can reuse those rendered images. Direction sign and several action
   assignments remain provisional. The 16 fps/1,960-frame semantic plan cannot be used as a
   direct nearest-frame atlas source: native 18/24-phase actions and `x` movement midpoints need
   fresh target-time poses or a sufficiently higher-rate source.
6. **Runtime integration — open.** Hobilar identity by global unit ID, spear + horse + leather
   recruitment, balance, sound, Barracks and editor controls, selection and save/load still need
   their own dev build; the user performs visible in-game QA.
7. **Mount/dismount design — open.** If a Hobilar dismount mechanic is part of the final roster,
   specify horse return, equipment and health behavior before implementation. Do not inherit the
   Templar/Champion rules by accident.

## Reproducing the current proof

```powershell
.\scripts\run-hobilar-team-proof.ps1 -Name hobilar-new-proof -Team red -Rotation 45
py -3.13 scripts\validate-hobilar-finished-proof.py `
  output\sh2-hobilar\finished-proof-compact-20260922-225743
py -3.13 scripts\prepare-hobilar-production.py `
  --plan output\sh2-hobilar\batch-plan-20260922-v3.json `
  --candidate output\sh2-hobilar\candidates\hobilar-new-candidate
```

The final command is a **dry run** and does not bake frames. `HOBILAR_BATCH_RENDER.md` lists the
production gates and per-action wrapper. Prerequisites, all local and ignored: Stronghold 2
installed, Blender 5.2, and the pinned GR2 importer clone. A fresh clone has none of them; see
`ASSETS.md`. All Blender wrappers use hidden `--background --factory-startup --threads 2` at
BelowNormal priority; none starts the game.
