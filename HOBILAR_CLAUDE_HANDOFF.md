# Hobilar hand-off: installed 0.8.14 candidate

Read `CLAUDE.md`, `AGENTS.md`, `ISSUES.md` (`UNIT-05a`/`UNIT-05b`/`UNIT-05c`), `installed.json`,
`HOBILAR_STATUS.md`, `HOBILAR_UI_ROUTE.md`, `HOBILAR_KNIGHT_TARGET_RENDER.md`,
`HOBILAR_KNIGHT_ATLAS_PACKING.md`, and `HOBILAR_RUNTIME_ROUTE.md`. For the new ownership split,
read `HOBILAR_ART_COORDINATION.md` and the immediate `HOBILAR_MOUNTED_CARRY_CLAUDE_HANDOFF.md`.
`installed.json` is the authority:
the user currently has **0.8.14 GuiOnly**. Hobilar is installed on `dev`, while Ranger remains the
sole planned first public release. The user controls the desktop; never automate it or launch the
visible game.

**Current one-change QA:** `UNIT-05a` is installed in 0.8.14. The pennant now attaches to the
**back/6 o'clock side** of the 62° upright idle spear's wooden shaft below the tip. Offline
packing **PASS** replaced 96 idle sources/384 aliases while keeping all 1,696 non-idle aliases
pixel-identical, including masks and pivots. Hidden editor `20260923-134734` **PASS** preserved
the two-card Units popup and placed Hobilar/Knight identities through map save/reload. Hidden
recruitment `20260923-134915` **PASS** confirmed a native horse receipt for this install. The
user's visible judgement of the pennant side, idle flag and loop is pending. The prior 0.8.13
along-shaft/12 o'clock candidate had editor
`20260923-130830` and recruitment `20260923-130948` PASS results, but its placement was
superseded by this 6 o'clock install. See `HOBILAR_IDLE_SPEAR_PROOF.md` for the original
upright-spear proof, `HOBILAR_FLAG_SIDE_PROOF.md` for the current side/render/scope proof,
and `QA_PLAN.md` for visible checks.

**New user-visible QA, 2026-09-23:** the Hobilar's idle spear should point up, and its rider-lance
attack motion is incorrect. The installed attack atlas uses only `lc_stationary_attack`; many spear
poses were pitched upward by the ground-clearance clamp, so compare alternative donor actions and
mounting before rebuilding. The Barracks portrait is too high and faces too far the wrong way;
a 20°/yaw 35° offline trial was also too high and made the horse too small. The pennant should
attach to the spear's rear shaft below the tip, and its team cross should reach the cloth edges.
The user has the current cross mask/UV guide in `Downloads/Hobilar_Pennant_Edit_20260923` for editing.
The shield **does** use team color in game, so leave that mask alone. They prefer a small white
team-cross flank drape on the existing light-cavalry horse rather than a full Knight mount.
No SH2 `Cavalry_*` speech is routed yet; keep speech and later horse sound work separate from the
animation fix. See `ISSUES.md` UNIT-05a/b/d/e and `HOBILAR_STATUS.md`.

**Latest priority:** the user compared the native Horse Archer and confirmed the installed Hobilar
size is **perfect**; Ranger size also remains unchanged. `UNIT-05h` and `ART-12` are closed with
**no scale install**. A PPU70 candidate exists offline only and must not be substituted for the
installed PPU82 atlas. The installed single-change build is `UNIT-05a`: back/6 o'clock idle
pennant on the upright spear.
`UNIT-05j` is the separate later attack-lance correction. The user reaffirmed both, but wants
one issue per install and visible QA pass. The game is currently under the user's control; do
not stop it or render/launch while it runs. For any eventual atlas install, explicitly pass
`-AtlasDirectory output/ranger-atlas-approved-0.8.4`; the installer's historical default Ranger
atlas has a different hash and would unintentionally replace approved Ranger art.

**2026-09-23 coordination update:** Claude owns implementation and 3D model/pose/render/atlas
work. Codex/Astra owns 2D textures, masks and GUI art finishing. The user's new `UNIT-05l`
target is an upright spear through idle/walk/canter and a pennant blown toward the horse's rear
in every facing, even while still. Current movement is nearly horizontal and current idle cloth
points forward, so the installed 0.8.14 art does not meet this new target. Claude should follow
`HOBILAR_MOUNTED_CARRY_CLAUDE_HANDOFF.md` for exact measurements and proof gates, then use the
request/delivery docs in `HOBILAR_ART_COORDINATION.md` for any 2D dependency. Codex/Astra will
prepare `UNIT-05m` horse coats and `UNIT-05n` darker team-colored sleeves/pants separately.

The balance design also changed after this handoff began: **15 gold, one spear, one leather
armour; no Stable requirement or horse slot/payment.** The light-cavalry Hobilar spawns mounted.
Target health is a little **above Maceman**, with melee damage only a little **above Spearman**.
This supersedes the earlier Camel-Lancer-damage and narrow-Maceman-win proposal. The installed
0.8.14 recruiter still consumes a Stable horse and charges 30 gold; `UNIT-05f` will change it
in its own later QA build. `HOBILAR_BALANCE_CANDIDATE.md` must be revised to these latest targets.

## Exact stop point, 2026-09-23

The finished v2 Knight target contains **944 unique donor-rig renders** and **2,080 exact atlas
names**: 1,568 ordinary and 512 `x` aliases. It maps `lc_walk`, `lc_canter`, `lc_idle_1`,
`lc_stationary_attack`, and `lc_death`. The strict-packed private atlas is installed, along with all
**12** Hobilar neutral/mask GUI PNGs for the Barracks, editor, selected detail and selection shield.
The stopped pre-v2 bake is historical and must never be resumed or substituted.

The installed GUI has one 14-slot European Barracks row: seven native units, Ranger, Hobilar and
five planned entries. The small editor popup is 124×65 with side-by-side 56×57 Ranger and Hobilar
buttons and appears only on the European Units tab. Team art is composed from neutral images and
owner-aware R-selection masks. These routes and files are installed. The user accepted the
Hobilar's current **world scale** after comparison with native Horse Archer; other GUI art and
world motions remain under visual QA.

`output/headless-tests/20260923-033459-result.json` is **PASS** for scope
`hobilar-native-horse-recruitment`. Its accompanying log proves one request:

- deducted exactly **30 gold**, **one spear**, and **one leather armour**;
- changed unused stable horses from **1 to 0**;
- reserved a peasant and transformed it into native Knight carrier type 28;
- tagged exact Hobilar global ID **16**;
- retained the bidirectional unit/stable link to stable **15/15**, slot **0**; and
- applied the private Hobilar sprite route to that exact unit.

The batch fixture maintained Knight mission permission across generated-map state refreshes and
restored all **580** captured arrays afterward. That hook is fixture-only; it does not grant Knights
or Hobilars in ordinary scenarios. The 30-gold price remains provisional, and the carrier still uses
native Knight health, damage, armour and speed.

The 0.8.14 install preserved the approved Ranger atlas and Ranger audio files unchanged. Do not
regenerate, repack or replace them while continuing Hobilar work.

`output/headless-tests/20260923-034631-result.json` is **PASS** for scope
`editor-integration-combat`. In both a fresh and reloaded editor it proves exactly two custom cards,
Ranger and Hobilar, available only on the European Units tab and hidden/disabled on Buildings and
Terrain. It arms the typed Hobilar Knight ghost scope, then selects ordinary Knight and verifies that
the Hobilar scope clears. The same run passed the existing Ranger placement, Ranger/ordinary-Archer
identity and sprite isolation, Ranger map save/load, native team-palette, and combat/audio regression
checks. The prior `20260923-034021` failure was an obsolete one-card fixture assertion.

`output/headless-tests/20260923-041302-result.json` is **PASS** for the separate
`hobilar-editor-identity-save-load` scope. Its `-HobilarEditor` fixture placed a typed Hobilar on
native Knight mapper 276 and an ordinary Knight beside Ranger and Archer controls. The four units
had distinct exact global IDs; the placed Hobilar was **10**, and the ordinary Knight was **12**.
The private sprite route applied to the Hobilar. After a native editor map save/reload, the same
four identities survived, with the ordinary Knight still untagged. The fixture also rechecked the
two-card Units-only popup and native Ranger/Archer sprite/palette isolation. It deliberately did
**not** run the Ranger combat/audio audit; the separate 0.8.8 editor PASS above remains that
regression's evidence. Headless tests do not inspect rendered ghost pixels.

## What the passes do not prove

The purchase result `033459` explicitly reports `saveMarked=False`, `loadPost=False`,
`identityAfterLoad=False`, and `linkAfterLoad=False`. Purchased-unit save/load and horse-link
recovery were outside that run. The editor pass proves *placed-unit* identity across map reload;
the evidence still does not prove:

- an ordinary Knight stays native during live **recruitment** beside a purchased Hobilar;
- visible placement ghost pixels or a user-visible Hobilar editor spawn;
- visible Barracks/editor/detail/selection art or red/blue/yellow team colours;
- renderer-facing selection, animation cadence, death, shadow, cloth or other visible motion;
- final Hobilar cost or exact-ID combat balance; or
- AI recruitment, mounting/dismounting, multiplayer or extra donor actions.

Do not describe Hobilar as complete or user-verified. The hidden passes prove one native purchase,
editor placement and placed-unit map save/load. They do not prove visible appearance or purchased
Hobilar save/load.

## Next work for Claude

Keep one evidence goal per build and preserve the installed atlas, GUI art, Ranger atlas and Ranger
audio unless the active issue specifically changes one of them.

1. `UNIT-05a`: await the user's visible QA of installed 0.8.14 back/6 o'clock idle pennant.
   Inspect several facings and the animation loop. Do not mark it verified from the passing
   offline atlas validator, install receipt or headless editor/recruitment tests alone.
2. `UNIT-05j`: compare donor attack actions and correct rider-lance motion in a separate later
   atlas/build. The pennant, portrait, voice and final balance also have separate rows in `ISSUES.md`.
3. Preserve a focused **purchased-unit** save/load gate for exact `sh2:hobilar` identity and the
   current unit↔stable link until `UNIT-05f` removes that link; also prove ordinary-Knight live
   recruitment isolation. The editor map pass does not cover purchased-unit persistence.
4. When `UNIT-05f` is active, implement 15 gold + spear + leather without a Stable or horse slot,
   health slightly above Maceman and damage slightly above Spearman. Test Tweaker's Knight-carrier
   Stable auto-link and ordinary Knights. AI hiring and mount/dismount remain later issues.

Use only `scripts/test-headless.ps1` for automated game tests, only when no SHCDE process is running.
Do not take desktop control, start the ordinary game, or touch the user's running session.

## Next check for the user

Check one Hobilar standing still from multiple facings, especially side views. The pennant
should appear on the back/6 o'clock side of the wooden shaft and remain attached below the tip
as it hangs and flutters. The spear should point up throughout the idle/guard loop and stay in
the hand. Watch idle→walk and idle→attack transitions for a snap. Its accepted world
scale, attack motion, GUI, sounds and current provisional recruitment/balance should stay
unchanged in this pass. Later visible passes will cover each separate issue.
