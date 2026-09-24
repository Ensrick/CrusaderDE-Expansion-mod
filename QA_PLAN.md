# Ranger and Hobilar GUI QA plan

## 0.8.55 Barracks GUI check (GUI-14, UNIT-05e)

Select an ordinary European Barracks and open **Expanded**. The fourteen arches must stay in this
left-to-right order: **Conscript, Spearman, Archer, Crossbowman, Maceman, Man-at-Arms, Pikeman,
Hobilar, Ranger, Swordsman, Sergeant-at-Arms, Knight, Templar Knight, Knight Champion**. Hover
the Hobilar: its normal and brighter hover icon should show the complete upright spear, shield,
horse and team-coloured pennant, with no rally button over the spear. The Hobilar must remain in
slot 8 even if costs differ in your Tweaker config. Please judge the actual in-game pixels; the
offline proof is not visible-game QA. Editor and selected-unit Hobilar portraits were not changed
in this build.

## Morning QA for 0.8.50 - everything installed, not yet verified

One line each: the one thing to look at. Ranger first (the release blocker - REL-01 ships the
Ranger alone); Hobilar is ongoing `dev`-only work. Full evidence, log lines and history for every
ID are in `ISSUES.md`; the older 0.2-0.7 GUI/art issues are not relisted here - none has been
reopened since they installed, and their checklists remain further down this file.

## 0.8.54 morning decision: AI lords fielding Rangers and Hobilars (AI-05..AI-09, OFF by default)

Built overnight from `AI_LORDS.md` design A; not installed (lead installs 0.8.54); not headless-tested.
Nothing changes in game until you switch it on, and the hook is not even installed while it is off.

1. **Enable:** in `BepInEx/config/RangerPrototype.cfg` (the `[AI]` keys appear on the first run of
   0.8.54) set `Enabled = true` and `RangerShares = SK_WOLF=0.5, SK_RICHARD=0.5` (any lords you want;
   unlisted lords never convert, so the Arabic lords stay out unless you list them). Optional:
   `HobilarShares = SK_FREDERICK=0.5, SK_MARSHAL=0.5` (only lords whose AIC buys Knights), and for
   Bullseye, who has no Archer in any roster,
   `RosterEdits = SK_BULLSEYE.defensive_troops2=22;SK_BULLSEYE.blacksmiths_make=-999;SK_BULLSEYE.fletchers_make=-999`.
   Restart the game: the section is read at startup.
2. **Load:** `LogOutput.log` shows `AI_VARIANTS active: detour on RVA 0x190CA0 ... policy enabled;
   shc2:ranger: ... SK_WOLF=0.5(V-)` (or `AI_VARIANTS disabled: [AI] Enabled=false`). With
   `RosterEdits`, `AI_ROSTER_EDIT map start: SK_BULLSEYE.defensive_troops2 (+0x18C) 0 -> 22` at map start.
3. **Play a skirmish** against a listed lord (Wolf or Richard) for 10-15 minutes at normal speed.
   Expect `AI_VARIANT_CONVERTED lord=SK_WOLF player=2 ... gold=40/40 goods=STORED_BOWS:1,STORED_SWORDS:1
   paidExactly=True` and, in game, Rangers (our sprite, 3.1x HP, stealthy) standing on that lord's walls
   and patrols among his ordinary Archers, later in his raids and sieges. `AI_VARIANT_REFUSED ... reason=2
   missingGood=22` means he had no sword and kept the Archer; `reason=1` no gold for a Ranger.
4. **Your own units unchanged:** buy a Ranger and a Hobilar from your Barracks; the usual
   `Ranger reservation exact` / `Hobilar reservation exact` lines, same price, no `AI_VARIANT_*` line.
5. **Save and reload** mid-game: the AI's Rangers stay Rangers (identity by global ID, same as yours).
6. **Off again:** `Enabled = false` (or empty shares); AIC edits are restored when the game exits.
   If anything looks wrong, send `LogOutput.log`; every decision is on an `AI_VARIANT_*` line.

**Ranger:**

1. **STEALTH-01/STEALTH-02 (0.8.46/0.8.50)** - STEALTH-01 is already verified (Rangers hide like a
   weaker Assassin, revealed by attacking). New this build: an enemy-owned Ranger also has no
   minimap dot while hidden. Place one for player 2 in the editor, play as player 1, watch the dot.
2. **RALLY-01 / GUI-07 (0.8.32/0.8.49)** - the flag button above the Ranger card sets only the
   Ranger's own rally point (Archer badge for now), and above the Hobilar card only its own,
   without moving the Archer's/Knight's flag.
3. **EDITOR-01 (0.8.43)** - the map-editor placement preview under the cursor shows the Ranger or
   Hobilar, not the Archer, when their card is armed.
4. **HUD-01/02 (0.8.3)** - Rangers get their own selection-bar group/shield, tooltip
   "Select/Deselect Rangers", and double-click selects only Rangers (same for Hobilar/Archer-Knight).
5. **AUDIO-02 (0.8.3)** - the native recruit "tic" plays alongside the Ranger's hire voice line.
6. **AUDIO-03 (0.8.29)** - Ranger/Hobilar voice no longer goes silent after a mixed-type selection.
7. **BAL-01 (0.8.3)** - Ranger movement reads as Crossbowman/Pikeman pace, not Archer pace.
8. **ART-11 (0.8.3)** - walking feet cycle at 1.5 strides per native cycle, not double-time.
9. **BAL-02 (0.8.43 final)** - 40 gold; noticeably tankier than an Archer (3.1x vs ranged, 2x in
   melee); loses to a Maceman/Pikeman but beats an Assassin and an Arabian Swordsman.
10. **GUI-10 (0.8.4)** - Barracks/HUD/editor portraits follow the player's team colour; red is
    unchanged.
11. **GUI-11 (0.8.24)** - hovering the Ranger or Hobilar card shows the native name/cost popup.
12. **GUI-13 (0.8.24)** - left-click a Ranger (or Hobilar) group selects only that group;
    right-click drops only that group.
13. **ART-13/14/15/16 (0.8.47)** - bow thicker and brighter with visible bend on every frame;
    quiver and sheathed sword brighter, sword seated in the scabbard; light matched to native
    upper-left.

**Hobilar (dev-only, not a release gate):**

14. **UNIT-05d/UNIT-05q (0.8.24, hire line 0.8.28)** - Hobilar speaks SH2 cavalry lines, plays the
    recruit tic and hire line `Cavalry_S5.wav`.
15. **BAL-03/UNIT-05f (0.8.28)** - 15 gold, no Stable; 1v1 combat vs Maceman/Arabian
    Swordsman/Camel Lancer/Archers/Horse Archers per `QA_PLAN.md` BAL-03 detail below.
16. **UNIT-05k (0.8.43)** - Hobilar melee sounds like a Camel Lancer (axe-death, no swing/clang),
    not a Knight.
17. **UNIT-05o (0.8.43)** - a Hobilar ordered beside a Knight pulls about 20% ahead, in the editor
    too.
18. **BAL-04 (0.8.43)** - a pennant Hobilar is noticeably tougher and hits harder than a plain one.
19. **UNIT-05j/UNIT-05r/UNIT-05s (0.8.48)** - two straight spear-thrust attacks (no flick/aim-low),
    shield strapped to the forearm not the elbow, shaded (not flat white) pennant.

Not yet visually checkable: **UNIT-05m/UNIT-05p** (0.8.43/0.8.45 installed the coat/pennant cycling
logic and counters) have no coloured-coat atlas installed yet, so every Hobilar still renders from
the single base atlas - nothing to look at until that bake ships.

## Per-issue detail (superseded by the checklist above; kept for log lines and exact wording)

### RALLY-01 0.8.32 own rally flags

In a skirmish, open a Barracks (Expanded panel): click the flag button above the **Ranger** card
and drop the flag somewhere; then the flag button above the **Archer** card and drop it somewhere
else. Two flags should stand (the Ranger's shows the Archer badge for now), and neither move
should have moved the other. Recruit one Ranger and one Archer: each walks to its own flag. Do the
same for the Hobilar against the Knight. Save, reload, recruit again: the flags must still be
honoured. Log evidence: `VARIANT_RALLY active` at load, `VARIANT_RALLY set: variant=shc2:ranger ...`
on the drop, `VARIANT_RALLY route: ... flag=x,y destination=...` on the recruit. If the log says
`VARIANT_RALLY degraded`, send it: the flag button then still moves the carrier's flag.

### UNIT-05l 0.8.32 upright-carry Hobilar (verified 0.8.32)

Place or recruit a Hobilar and watch him stand, walk and canter in several facings: the spear
should stay upright (62 deg, like a Knight's lance) in all three, with no snap into a forward
riding pose when he starts moving, and the pennant should hang or stream behind him. Attack and
death are unchanged from the previous atlas (`UNIT-05j` is still open).

### UNIT-05d/05q 0.8.23-0.8.28 Hobilar voice and recruit sound

With sound on:

1. Recruit one Hobilar. You should hear the recruit tick, as a Ranger hire does, plus the hire
   line `Cavalry_S5.wav`. If that line does not fit, set `[Hobilar] RecruitVoiceClip` in
   `RangerPrototype.cfg`.
2. Click the Hobilar, move it and order an attack. Each should answer with a Stronghold 2 cavalry
   voice, not the DE Knight voice.
3. Click an ordinary Knight. It should still use the DE Knight voice.
4. Select Rangers, Archers, Knights and Hobilars together and give orders. A Ranger line should
   only come from a Ranger and a cavalry line only from a Hobilar.
5. For AUDIO-03, say whether any voice goes silent afterwards, and send `LogOutput.log`. The
   `RANGER_VOICE_DECISION carrier=knight` and `HOBILAR_VOICE_READY` lines are the evidence.

### GUI-13 0.8.24 selection-bar group clicks

Select Rangers, ordinary Archers and Spearmen together. Left-click the Ranger group:
only the Rangers stay selected. Reselect, right-click the Ranger group: the Rangers drop, Archers
and Spearmen stay. Left-click the Archer group with Rangers in the selection: only ordinary Archers
stay; right-click it: only ordinary Archers drop. Repeat with Hobilars and Knights. A plain
Spearmen/Archers selection with no Ranger must behave exactly as before.

### GUI-12 0.8.22 troop-bar hover glow (verified 0.8.24)

Select a few Rangers with some Archers, then a few Hobilars with some Knights. Hover
each group button on the selection bar. The Ranger and Hobilar shields should light up exactly like
the Archer and Knight next to them: a thin cream outline hugging the figure, with no speckled
dirt around the torso. Repeat as a non-red player (editor player switch): the tunic follows the
team colour, the outline stays cream. Red must look exactly as before when not hovered.

### GUI-11 0.8.19/0.8.24 Barracks hover name/cost popup

Open an ordinary Barracks, expand the catalog and hover the Ranger card, then the
Hobilar card. Each should show the same popup a native card shows: the unit name box with a small
line under it, and the "Cost:" box with the gold amount and gold icon. Ranger gold must match the
configured Ranger price (40 after BAL-02) with "1 bow + 1 sword + 1 peasant"; Hobilar gold must
match `[Hobilar] RecruitGoldCost` with "1 spear + 1 set of leather armour + 1 peasant" and no
horse. Moving to a native card must show that card's popup; moving off must hide it.

### BAL-03 0.8.25-0.8.28 Hobilar combat

1v1 a Hobilar against a Maceman and an Arabian Swordsman (should narrowly lose),
a Swordsman or Knight (should lose clearly), a Camel Lancer (narrow Hobilar win), a Heavy Camel,
Archers and Horse Archers (clear wins). Order a Hobilar, a Knight and a Horse Archer together:
the Hobilar should pull about 20% ahead. Send `LogOutput.log` (`Hobilar combat (BAL-03)` line).

### BAL-02 0.8.18-0.8.43 Ranger balance

A new Ranger costs **40 gold**; a fresh Ranger shows 3.1x an Archer's HP vs ranged, 2x in melee. In a
skirmish, have Rangers and ordinary Archers shoot the same Swordsmen/Knights and the same
Spearmen: Rangers should kill noticeably faster (2x the Archer's damage per arrow on Swordsmen,
Knights and Arabian Swordsmen, 1.5x on others), and ordinary Archers should behave exactly as
before. Rangers should lose to a Maceman or Pikeman in melee but beat an Assassin or Arabian
Swordsman. Tuning lives in `[Balance]` of `BepInEx/config/RangerPrototype.cfg`. Send
`LogOutput.log`; the startup line `Ranger ranged balance (BAL-02)` shows the active values.

### AUDIO-03 0.8.16-0.8.29 voice fix

In the map editor select a Ranger together with other unit types (the known former trigger), then
keep selecting single Rangers and also a Swordsman or Knight. Say whether any unit's voice goes
silent afterwards (it should not) and send `BepInEx/LogOutput.log` if it does. Diagnostics
(`RANGER_VOICE_CHANNEL_STUCK`, `RANGER_VOICE_SPEECH_PAUSED`, `RANGER_VOICE_ANOMALY`) still fire if
the channel gets stuck again.

## Installed Hobilar 0.8.14 dev candidate

`installed.json` records the 0.8.14 GuiOnly install. The current pack validation is
`output/sh2-hobilar/candidates/hobilar-knight-idle-opposite-back-flagonly-v1/validation.json`.
Offline packing **PASS** checked 96 idle sources and 384 aliases while preserving 848 non-idle
sources and 1,696 aliases pixel-identical, including masks and pivots. Hidden
`-HobilarEditor` run **`20260923-134734` PASS** preserved
Hobilar/Knight identity and private sprite binding through editor map save/reload. Hidden
`-HobilarRecruitment` run **`20260923-134915` PASS** confirmed the native horse receipt for
this install. Offline validation, installation and both headless passes cannot judge the visible
pennant, idle loop or exact DE palette. The user's displayed-game verdict is required before
marking `UNIT-05a` verified. Voice, attack, portrait and final balance remain separate issues.

## Historical Hobilar 0.8.13 dev candidate

The 0.8.13 manifest recorded the earlier idle-only atlas overlay, with the pennant attached
along the shaft's 12 o'clock side. Its packed validation checked 96 new idle sources and 384
aliases while keeping 848 non-idle sources and 1,696 aliases pixel-identical, including masks
and pivots. Hidden `-HobilarEditor` run **`20260923-130830` PASS** preserved Hobilar/Knight
identity and private sprite binding through editor map save/reload. Hidden
`-HobilarRecruitment` run **`20260923-130948` PASS** proved one native purchase and private
sprite binding. The user requested the subsequent back/6 o'clock attachment; this prior
candidate was superseded before visible `UNIT-05a` approval.

## Historical Hobilar 0.8.12 dev candidate

The 0.8.12 manifest recorded a GuiOnly build with the validated v2 Hobilar atlas and all twelve Hobilar
GUI files. Headless run **`20260923-033459` PASS** proves one native purchase with exact gold, spear,
leather and horse payment, bidirectional stable link, peasant-to-Knight transformation, typed identity
and private-sprite binding. Editor run **`20260923-034631` PASS** verifies the two-card Units popup
before and after reload, typed Hobilar Knight-ghost arming, ordinary Knight disarm isolation and the
existing Ranger placement/save-load/palette/combat regressions. The separate hidden
**`20260923-041302` PASS** (`-HobilarEditor`, scope `hobilar-editor-identity-save-load`) placed a
Hobilar and an ordinary Knight, kept their exact global IDs distinct, and verified both after a
native editor map save/reload. It deliberately excluded the Ranger combat audit. None of these
runs inspects visible pixels, a purchased Hobilar after save/load, or a stable link after load.
Do not use `-EditorUi`: its earlier `initialization-only` result did not exercise the popup and
the runner rejects that unsupported mode. See `HOBILAR_STATUS.md` and
`HOBILAR_CLAUDE_HANDOFF.md` for the latest run state. The user's displayed-game verdict remains
pending.

In game, inspect Hobilar beside a native Knight at normal scale through idle, both movement gaits,
attack, death and the editor ghost; check direction, timing, ground contact and pennant motion.
Judge whether the 15% smaller boots and smoothed geometry look natural at 1× scale.
Switch team colour and inspect the front tabard cross, both pennant sides, shield face, Barracks card
and hover, editor button, selected-unit detail and troop shield. The back tabard and horse should stay
neutral. Recruit one Hobilar from an ordinary European Barracks with a spear, leather armour, stable
horse and the configured provisional gold cost; confirm those resources change once and an ordinary
Knight remains independently recruitable. Place Hobilar and Knight separately in the editor. Combat
balance is **provisional Knight-carrier health, damage, armour and speed**; this check does not approve
final balance or AI hiring.

The versioned Ranger sections below preserve earlier acceptance checklists. They are historical
unless the installed-build section above explicitly reuses them. Read `CLAUDE.md` for the loop,
`installed.json` for the current version and `ISSUES.md` for the tracker.

## 0.8.x re-test - the author asked to redo all of it on 2026-09-23, then check the log

Installed build runs on SHCDE-SE 2.8.0. Test in a normal windowed game, then have Claude read
`BepInEx/LogOutput.log` for any `Ranger Prototype` / `SHCDE-SE` errors, warnings or exceptions.

1. **Selection bar:** select Rangers and Archers together - two separate groups, Ranger group shows
   the Ranger shield, own count, tooltip "Select/Deselect Rangers". Left-click each group keeps only
   that kind; right-click drops only that kind.
2. **Double-click** a Ranger: only Rangers selected. Double-click an Archer: only Archers.
3. **Recruit tic** plays when hiring a Ranger, alongside the voice line.
4. **Speed 2** (Crossbowman/Pikeman pace) feels right; `[Balance] Speed` in
   `BepInEx/config/RangerPrototype.cfg` if not (1 = Archer pace).
5. **Walking feet** at 1.5 strides per cycle; `[Visual] GaitStridesPerNativeCycle` to tune.
6. **SE-01:** ordinary Archers walk at normal speed under SE 2.8.0 (the headless test says they
   crawl even with the mod's hooks off - this decides whether that is headless-only).
7. **Icons take team colour** (GUI-10, installed 0.8.4): pick a non-red colour and check the red
   cross and sleeves follow it on the Barracks card (and its hover), the Barracks detail portrait, the
   editor placement button, the unit detail panel and the troop-bar shield. Red must look exactly as
   before. In the editor, switching the editor player should switch the colour too.
8. Everything accepted in 0.7.0 still holds: bow bend, sheathed sword, idles, team colour, editor ghost.

## Next build (bow, arrow, idle) - check this first

Four things, all in the world sprite, none in the GUI. Everything below is measured; what is not
known is how it reads to you on screen, which is the only thing that decides it.

**1. Watch a Ranger stand still.** The idle should now cross the arms and *come back out through
the same motion* rather than snapping. The clip was never the problem - it loops exactly. The
problem was that it crosses in 0.6s, holds for 4.7s, then uncrosses, and sampling that evenly in
time put eleven of the fifteen displayed frames inside the motionless hold. Frames are now spaced
by how much the pose actually moves: six crossing, three holding, six uncrossing.

**2. Watch him shoot.** Every frame should now show a bent bow, including the follow-through after
the loose, because the bow is **braced** - strung shorter than its own limbs, so it is curved even
at rest. At full draw it bends about four times as far as it does at rest.

**3. The flat frames should be gone.** This was the actual bug behind "does not bend enough": the
limb travel was capped at 40 degrees and any pose needing more was *rejected and drawn dead
straight* - so the hardest-drawn frames were the flat ones. Seven of the eight draw poses now bend,
where five did.

**4. Look at his hip whenever he is not fighting.** The sword should now be **in** the scabbard,
hilt standing proud of the mouth and lined up with it. Before this build the scabbard was always
empty - the sword only existed in his hand during melee. During a melee attack the scabbard is
empty again, which is correct: there is one sword, and it is in his hand.

Worth knowing: the scabbard had to grow to make this honest. The blade measures 117.5 and the
donor scabbard was 107.5, so it could never have held it. It is now 121.7. If the scabbard now
reads as too big, that is the trade and I can rebalance it against the blade.

**5. The bow and the arrow should read lighter, and the arrow thicker.** The arrow shaft was about
one pixel wide at render density; it is now twice as thick, with the fletching up by half, and both
bow and arrow carry the same wood lift. **If they are still too dark, say so and stop there** -
past this point it is a texture job, which is yours and ChatGPT's, not mine.

Not in that historical build: blood splats, the arrow-death animation, the editor cursor preview,
the melee death sound, the selection-bar naming and the rally flag. Later versions changed some of
these; use `installed.json` and `ISSUES.md` rather than this old checklist as current status.

## 0.4.0 - check this first

**Open the Barracks.** No card should carry any text now - just artwork, like the stock cards. The
five still-planned units are bare arches. Hobilar has its own installed candidate portrait.

**Hover each card in turn.** Every one of the fourteen should name itself and show its cost in the
detail area, including Ranger, Hobilar and the planned units. Templar and Champion show
`Planned: 4 Heavy Armour + 1 Mace` and `... + 1 Sword`; the other three planned units show a name and
no cost, because none is decided yet. "Per unit:" means a live price, "Planned:" means an intention.

**Still to come (GUI-07):** the per-unit rally control above each icon is not in this build.

## 0.3.3 - check this first

**Hire a Ranger and listen.** He should now say a line. If you hear nothing, the log tells me which
half failed - `RANGER_HIRE_VOICE: clip=Ranger_cheerN` means the mod asked the game to play it (so
the problem is downstream: channel busy, volume, or the clip itself), while no such line means the
recruitment event never reached the voice pack.

**This line is an inference, so judge it by ear.** DE plays no Archer voice on hire at all, and the
SC2 Ranger bank has no recruit event either - `CHEER` is simply the only one of its 27 events that
reads as a new soldier speaking up. If it sounds wrong, say so and I will switch the event; `GUARD`
and `AGGRESSIVE` are the next closest, and it is a one-constant change.

It should never talk over itself: hiring several at once plays at most one line, and it can never
interrupt a selection or order acknowledgement.

## 0.3.1 - check this first

**Buy a Ranger.** The card should no longer be greyed out. Recruiting now works whether or not the
detour that caused GUI-05 installs, so this should pass either way.

**No need to send me anything** - one windowed launch is enough and I will read the logs myself.
`scripts/test-headless.ps1` now copies the live BepInEx log and Unity's `Player.log` into
`output/play-sessions/` *before* launching, so a test run can no longer wipe your session evidence.
That is exactly what happened to the 0.2.9 log: the live log turned out byte-identical to my own
test run's copy, so what looked like your session was mine.

That one launch also decides GUI-05a. The log will carry exactly one of:
- `RANGER_RALLY_ROUTING active: custom rally routing installed` - the detour installed, and a
  recruited Ranger walks to its own Barracks' training grounds.
- `RANGER_RALLY_ROUTING degraded: ... recruitment and every other Ranger feature stay ENABLED` -
  recruiting works and rally falls back to native Archer behaviour, plus a `Page:` dump naming the
  target VA, RVA and page state. That is the root-cause evidence I still lack.

**The Barracks card icon** should sit 3.6 logical px higher than the natives' foot line, centred in
its arch rather than hugging the bottom. Say if it is now too high.

## Launch verification (asked for 2026-09-21)

The game was launched twice, headless, against 0.2.9 - no visible window, no desktop interaction:

- `-Editor` run `20260921-210517`: **PASS, exit 0.** Full end-to-end: game started, plugin
  `Loading [Ranger Prototype 0.2.9]`, editor integration and combat stages all passed, clean exit.
- `-Recruitment` run `20260921-210355`: all stages passed - `RANGER_BARRACKS_UI_PASS`,
  `RANGER_BARRACKS_HOVER_PASS`, recruitment, payment, rejection, save/load, melee, audio - with no
  Ranger errors and no portrait-size assertion failure. Its overall verdict is FAIL only in the
  trailing visual-motion audit (`renders=0, bound=False`), the known batch-mode limitation with no
  bound renderer, present on every run including 0.2.6.

So: the game starts and loads the mod cleanly. What it cannot prove is how any of this *looks*.

## What to look at - GUI-02 (Barracks screen, new in 0.2.9)

Open the European Stone Barracks. **The Ranger card portrait is smaller than before.** It was
rendering its body at 47.7, taller than every native card (natives span 34.3-45.2); it now matches
the native Archer's 39.4, displayed at 25.8 x 47.9. Check it reads as one of the row rather than
looming over it, and that its feet still sit on the shared baseline with the other seven.
Offline comparison, natives beside the old and new Ranger:
[`output/ranger-troop-shield/barracks-card-preview.png`](output/ranger-troop-shield/barracks-card-preview.png).

If it is now a touch *too small*, that is one constant: `nativeArcherBody` in
`EuropeanBarracksCatalog.PortraitDimensions` (and the matching headless assertion).

## What to look at - GUI-01 + GUI-03 (0.2.8)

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

- **EDITOR-01 code is installed, visible QA pending.** `20260923-034631` verifies the two-card Units
  popup and typed ghost arming/disarm isolation in the real `-Editor` scope. It does not place an
  actual Hobilar or inspect pixels. The user's displayed-game check remains required. See `ISSUES.md`.
- **ASSET-01 (audio compiled in, not loose) is not in this build.** The engine takes a file path, so it
  needs a runtime-unpack design decision first. See ISSUES.md.
- A faint mottle can remain at the centre of the recovered plate where almost every native unit paints
  something, so no sample ever shows bare stone there. The Ranger's body covers it; say so if you can
  see it around the figure.
- If the shield sprites were ever missing, the button is left **entirely native** rather than showing a
  plateless portrait.

## Historical Ranger evidence

- Historical 0.2.8 backup `output/backups/0.2.7-20260921-204210`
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
