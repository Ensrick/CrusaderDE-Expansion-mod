# Hobilar hand-off: installed 0.8.12 candidate

Read `CLAUDE.md`, `AGENTS.md`, `ISSUES.md` (`UNIT-05a`/`UNIT-05b`/`UNIT-05c`), `installed.json`,
`HOBILAR_STATUS.md`, `HOBILAR_UI_ROUTE.md`, `HOBILAR_KNIGHT_TARGET_RENDER.md`,
`HOBILAR_KNIGHT_ATLAS_PACKING.md`, and `HOBILAR_RUNTIME_ROUTE.md`. `installed.json` is the authority:
the user currently has **0.8.12 GuiOnly**. Hobilar is installed on `dev`, while Ranger remains the
sole planned first public release. The user controls the desktop; never automate it or launch the
visible game.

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

**Latest priority:** the user reports that both world sprites are too small, especially the
Hobilar's horse, and wants one change per visible QA pass. `UNIT-05h` is first: a new PPU70
Hobilar-only atlas candidate is ready offline in
`output/sh2-hobilar/candidates/hobilar-knight-atlas-v2-ppu70-20260923`; review
`output/sh2-hobilar/scale-review-ppu70-20260923.png`. It enlarges 17.1% while preserving the
beauty pixels, team R selection, alpha, action mapping and ground pivots; the G terrain-cutaway
channel was regenerated. **It is not installed.** `ART-12` tracks the Ranger scale separately
(initial PPU74 target). After the scale passes, correct the idle upright spear and attack lance
motion in their own QA changes; the user explicitly reaffirmed both.
When the game is closed, pass **both** `-HobilarAtlasDirectory` for this candidate and
`-AtlasDirectory output/ranger-atlas-approved-0.8.4` to `scripts/install.ps1`: its historical
default Ranger atlas is a different hash and would unintentionally replace approved Ranger art.
The installer refuses to run while the game is open; do not stop or disturb the user's process.
`HOBILAR_BALANCE_CANDIDATE.md` captures the later stats/economy proposal and its untested
assumptions; keep that separate from the scale, animation and portrait QA builds.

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

The 0.8.12 install preserved the approved Ranger atlas and Ranger audio files unchanged. Do not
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

1. Add a focused **purchased-unit** save/load gate for exact `sh2:hobilar` identity and the
   unit↔stable slot-0 link. Require a result stamp that actually reaches post-load before claiming
   purchase persistence. The editor map pass does not cover this gate.
2. Prove live ordinary-Knight **recruitment** isolation: buy both types, then show only the exact
   Hobilar global ID receives private art/identity while the ordinary Knight keeps native art,
   classification and tables. Editor placement isolation is already proved.
3. Hand the installed build to the user for visible QA now. Record the
   user's exact verdict before changing art or calling a surface verified.
4. Tune exact-ID balance only after visual/recruitment QA. AI hiring and mount/dismount remain later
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
