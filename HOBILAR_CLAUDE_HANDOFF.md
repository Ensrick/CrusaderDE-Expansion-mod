# Hobilar hand-off: installed 0.8.8 candidate

Read `CLAUDE.md`, `AGENTS.md`, `ISSUES.md` (`UNIT-05a`/`UNIT-05b`/`UNIT-05c`), `installed.json`,
`HOBILAR_STATUS.md`, `HOBILAR_UI_ROUTE.md`, `HOBILAR_KNIGHT_TARGET_RENDER.md`,
`HOBILAR_KNIGHT_ATLAS_PACKING.md`, and `HOBILAR_RUNTIME_ROUTE.md`. `installed.json` is the authority:
the user currently has **0.8.8 GuiOnly**. Hobilar is installed on `dev`, while Ranger remains the
sole planned first public release. The user controls the desktop; never automate it or launch the
visible game.

## Exact stop point, 2026-09-23

The finished v2 Knight target contains **944 unique donor-rig renders** and **2,080 exact atlas
names**: 1,568 ordinary and 512 `x` aliases. It maps `lc_walk`, `lc_canter`, `lc_idle_1`,
`lc_stationary_attack`, and `lc_death`. The strict-packed private atlas is installed, along with all
**12** Hobilar neutral/mask GUI PNGs for the Barracks, editor, selected detail and selection shield.
The stopped pre-v2 bake is historical and must never be resumed or substituted.

The installed GUI has one 14-slot European Barracks row: seven native units, Ranger, Hobilar and
five planned entries. The small editor popup is 124×65 with side-by-side 56×57 Ranger and Hobilar
buttons and appears only on the European Units tab. Team art is composed from neutral images and
owner-aware R-selection masks. These routes and files are installed, but the user has not yet
visually accepted any Hobilar GUI or world-sprite result.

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

The 0.8.8 install preserved the approved Ranger atlas and Ranger audio files unchanged. Do not
regenerate, repack or replace them while continuing Hobilar work.

`output/headless-tests/20260923-034631-result.json` is **PASS** for scope
`editor-integration-combat`. In both a fresh and reloaded editor it proves exactly two custom cards,
Ranger and Hobilar, available only on the European Units tab and hidden/disabled on Buildings and
Terrain. It arms the typed Hobilar Knight ghost scope, then selects ordinary Knight and verifies that
the Hobilar scope clears. The same run passed the existing Ranger placement, Ranger/ordinary-Archer
identity and sprite isolation, Ranger map save/load, native team-palette, and combat/audio regression
checks. The prior `20260923-034021` failure was an obsolete one-card fixture assertion.

## What the passes do not prove

The `033459` result explicitly reports `saveMarked=False`, `loadPost=False`, `identityAfterLoad=False`, and
`linkAfterLoad=False`. Save/load was outside this run. It also did not prove:

- an ordinary Knight stays native during live Hobilar use;
- an actual Hobilar editor spawn, exact spawned-ID tag, placed-unit persistence or visible ghost pixels;
- visible Barracks/editor/detail/selection art or red/blue/yellow team colours;
- renderer-facing selection, animation cadence, death, shadow, cloth or other visible motion;
- final Hobilar cost or exact-ID combat balance; or
- AI recruitment, mounting/dismounting, multiplayer or extra donor actions.

Do not describe Hobilar as complete or user-verified. The hidden PASS proves the narrow native
purchase and horse receipt above; the editor PASS proves card gating and scoped ghost selection,
not a completed Hobilar spawn or rendered appearance.

## Next work for Claude

Keep one evidence goal per build and preserve the installed atlas, GUI art, Ranger atlas and Ranger
audio unless the active issue specifically changes one of them.

1. Extend the editor gate through an actual Hobilar spawn. Prove mapper 276 plus `sh2:hobilar`, exact
   spawned global-ID tagging, private placed-unit identity and safe disarm, while keeping ordinary
   Knight native. Pixel appearance remains the user's visible test.
2. Add or run a focused save/load gate for exact `sh2:hobilar` identity and the unit↔stable slot-0
   link. Require a result stamp that actually reaches post-load before claiming persistence.
3. Prove live ordinary-Knight isolation: recruit or create both types, then show only the exact
   Hobilar global ID receives private art/identity while the ordinary Knight keeps native art,
   classification and tables.
4. After those automated gates, hand the same installed build to the user for visible QA. Record the
   user's exact verdict before changing art or calling a surface verified.
5. Tune exact-ID balance only after visual/recruitment QA. AI hiring and mount/dismount remain later
   issues and must not be folded into this candidate.

Use only `scripts/test-headless.ps1` for automated game tests, only when no SHCDE process is running.
Do not take desktop control, start the ordinary game, or touch the user's running session.

## Next check for the user

In a normal singleplayer match where Knights are available, inspect one recruited Hobilar and one
ordinary Knight side by side. Check the Hobilar Barracks portrait/hover requirements, the exact
30-gold + spear + leather + horse purchase, team colours, private world art and five mapped motions,
while confirming the ordinary Knight still looks and behaves normally. Then check the small editor
popup, its Hobilar placement ghost pixels and an actual placed Hobilar on the European Units tab.
This is the first visible acceptance pass; the headless results do not predict the visual verdict.
