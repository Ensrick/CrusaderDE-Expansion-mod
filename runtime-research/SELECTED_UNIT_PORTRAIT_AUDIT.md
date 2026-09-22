# Selected-unit portrait: 0.2.2 handoff

Production presentation is implemented in `RangerSelectedUnitPortrait.cs`, but it has
**not passed an in-game selected-unit audit or visible manual QA**. The helper uses
the full-body `Assets/ranger-barracks-fullbody.png`. A missing file logs a warning and
uses the compact recruitment portrait as a diagnostic fallback.

On a complete native `PlayState` selection, it replaces the stock `ArchersSelected`
button's four image states only when every selected Archer carrier is an exact
Ranger. Other selected unit types do not affect that category. A mixed ordinary
Archer/Ranger category retains its native aggregate portrait, count and commands.
Original Noesis bindings are restored when the condition no longer applies. The
separate `ChimpPanel` receives a noninteractive portrait only for a live exact
Ranger in `PlayState.in_chimp`; that detail surface is also unverified.

## Failed batch fixture, not a portrait pass

`output/headless-tests/20260921-165048-bepinex.log` passed the 14-slot GUI, paid
recruitment, gameplay reload and voice checks. The subsequent optional portrait
audit timed out at stage 0 after requesting the Ranger through
`EngineInterface.TroopSelectionChanged`. No detailed selection diagnostic existed
in that run, so it does not identify whether the absent expected snapshot was due
to its selection IDs, state/type validation, or native mode.

Read-only examination establishes that the fixture used an insufficient API:

- Installed `DLL_TroopSelectionChanged` at RVA `0x87B20` calls `0x19A7E0`.
- `0x19A7E0` includes a requested unit in its chore bitset only if that unit is
  already selected (`unit + 0x30 != 0`), alive, and locally controlled. It does not
  establish a fresh selection or enter the troop HUD mode.
- `GameData` updates `EditorDirector`'s selected-unit list only in native
  `app_mode == 14` and `app_sub_mode == 61 || 62`. Calling the managed HUD display
  method alone does not establish those native conditions.
- `EngineInterface.CopyPlayStateStruct` correctly splits the native interleaved
  selection buffer into ID and type arrays; the helper's type validation matches
  that installed managed contract.

The optional `BeginHeadlessAudit` now reports bounded request/timeout diagnostics:
expected IDs, native snapshot count and first eight ID/type pairs, completeness
reason, exact fixture globals/type/alive/selected/tribe fields, native mode and
panel/button availability. It remains available for future fixture work but is
**not automatically called by the combined recruitment test**. The combined
result explicitly states that selected-unit portraits require manual QA; it does
not manufacture a pass or suppress any combat/visual test failure.

Next acceptance: select a real Ranger alone, an ordinary Archer alone, and both
together through normal gameplay. Check the portrait and restored native image,
hover/pressed states, counts and category click behavior; also inspect the
single-unit detail surface. If batch automation is resumed, establish selection
through the complete audited native selection route before reading `PlayState`.
Do not change production identity eligibility to compensate for this fixture.

Source references: installed decompiles `EngineInterface.cs` lines 5721–5733 and
7095–7114; `GameData.cs` lines 2316–2360; `EditorDirector.cs` lines 1761–1817;
native aggregate `semantic-decompiled-functions.c` lines 79244–79255 and
233702–233730 under `vendor/runtime-research/Serpens66/_inspect`.
