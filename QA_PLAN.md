# Ranger GUI QA plan

Updated 2026-09-21. Installed **0.2.8 GuiOnly** (GUI-01 + GUI-03). Read `CLAUDE.md` for the loop and
`ISSUES.md` for the tracker. GUI-02 and the ART-* backlog are deliberately untouched here.

## What to look at (0.2.8)

**Select a Ranger, then look at the troop-selection bar at the bottom of the HUD.**

1. **The stone shield is behind the Ranger.** This is the fix. In 0.2.6 the shield vanished, because
   each native troop button is one image holding the plate *and* the figure, and we replaced the whole
   thing with a transparent cut-out. Compare the Ranger's button against the Spearman / Swordsman /
   Knight buttons: same plate, same gold rivets, same drop shadow.
2. **The Ranger is now native-sized on that button**, not filling it. It renders about 28.8 x 53.6
   logical px, with its body at the native archer's 44.1. Previously about 45 x 84 - nearly the whole
   button.
3. **Hover it.** The plate should brighten to the native hover stone, and the Ranger must not change
   size or shift position (hover is deliberately composited at the normal pose's box).
4. **Press and hold it.** Pressed uses the same image as hover, as the native XAML does.
5. **Select a Ranger and an ordinary Archer together.** The button must fall back to the plain native
   Archer art - a mixed selection keeps native presentation.
6. **Select an ordinary Archer alone.** Completely native, no Ranger art anywhere.
7. **Select one Ranger and open the single-unit detail.** The large ChimpPanel portrait is unchanged
   in this build (still the plateless full-body art); it is not part of GUI-01/03.

Offline comparison at real button size, native units beside the Ranger:
[`output/ranger-troop-shield/button-preview.png`](output/ranger-troop-shield/button-preview.png).
It is an offline composition, **not a game screenshot**.

## Known and deliberate

- **The Barracks-screen icon is still a touch too big** (GUI-02). Not addressed here; it is a different
  widget and gets its own build.
- A faint mottle can remain at the centre of the recovered plate where almost every native unit paints
  something, so no sample ever shows bare stone there. The Ranger's body covers it; say so if you can
  see it around the figure.
- If the shield sprites were ever missing, the button is left **entirely native** rather than showing a
  plateless portrait.

## Evidence

- Installed manifest `installed.json`; backup `output/backups/0.2.7-20260921-204210`
  (roll back with `scripts/install.ps1 -Rollback <that dir>`, game closed).
- Build: zero warnings, zero errors. IL audit passed: attribute version matches, no AI addon, no
  modded-unit settings in a GuiOnly build.
- Headless `20260921-204219`: `RANGER_BARRACKS_UI_PASS` and `RANGER_BARRACKS_HOVER_PASS`, plus
  recruitment, payment, rejection, save/load, melee and audio stages. **No** shield-sprite warnings, so
  both new sprites loaded and decoded; no Ranger errors.
- **The selected-unit portrait itself cannot be proven headlessly.** The batch fixture cannot build the
  required PlayState selection, so that stage logs `RANGER_SELECTED_PORTRAIT_MANUAL_QA` and is skipped.
  Items 1-7 above are genuinely yours to eyeball.
- The run's overall verdict is FAIL in the trailing visual-motion audit (`renders=0, bound=False`):
  the known batch-mode limitation with no bound renderer, present on every run including 0.2.6, not a
  regression. Every stage before it passed.
- Plate/scale provenance: `output/ranger-troop-shield/provenance.json`.

Only `scripts/test-headless.ps1` may launch a game, and only when none is running. Do not resume the
paused automation.
