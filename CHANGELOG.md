# Changelog - CrusaderDE-Expansion-mod (plugin `RangerPrototype`)

Every installed build gets its own version and its own entry here, in the same change as the code
(`runtime/PluginInfo.cs` is the single version source; `scripts/install.ps1` refuses an install that
is not a version bump). Entry format: what the user will see, the ISSUES.md IDs it addresses, and the
QA verdict once the user has looked at it in game. "Installed" is not "verified".

## Unreleased

- Process scaffolding, no gameplay change (2026-09-21): local git repo, single-sourced version
  (`PluginInfo.cs`), canonical `scripts/install.ps1` with backup / hash manifest / rollback, this
  changelog, `CLAUDE.md` operating manual. The next build (0.2.7) also corrects the BepInPlugin
  attribute version, which 0.2.6 still reported as 0.2.5.
- Next planned: GUI-01, GUI-02, GUI-03 one at a time (see ISSUES.md).

## 0.2.6 - 2026-09-21 - Ranger Barracks icon, lower angle (MVP-03)

- AI-adjusted lower-angle, outlined, transparent Ranger portrait (normal + brighter hover pair) in
  the Barracks row at 31x58 logical px, sharing the native foot baseline.
- Installed via `scripts/install-ranger-ai15-icon.ps1` (superseded by `install.ps1`).
- User QA 2026-09-21 evening: **art approved and in place.** Defects: selected-unit HUD lacks the
  native shield background (GUI-01); Barracks icon a tad too big (GUI-02); troop-selection-bar icon
  a good bit too big (GUI-03).
- Known: DLL BepInPlugin attribute says 0.2.5 (info.json says 0.2.6); fixed in source for 0.2.7.

## 0.2.5 - 2026-09-21 - Barracks row polish (MVP-02, MVP-07)

- 14 slots in one row inside the native Barracks art; seven native portraits at one shared scale
  (34/133 logical px per source px) and one foot baseline, so the Pikeman keeps its relative size.
- Level-camera Ranger icon; first lower equipment-recess half-shadow repaired from native art;
  Champion in the final planned slot; Ranger hover lights portrait + bow + sword requirement boxes.
- Headless `RANGER_BARRACKS_UI_PASS` / `RANGER_BARRACKS_HOVER_PASS` (run 20260921-181840).

## 0.2.2 - 2026-09-21 - Ordinary-Barracks Ranger GUI (MVP-01, MVP-02 first cut)

- Ranger recruits from the ordinary European Stone Barracks; Ranger Barracks build card removed.
- One row of 14 native-art slots (seven stock, Ranger, six disabled planned, no reserved slots),
  full-body outlined donor Ranger button, compact Units-only editor popup, selected-unit portrait
  helper (`RangerSelectedUnitPortrait.cs`).

## 0.2.1 - 2026-09-21 - First expanded Barracks GUI (historical)

- Earlier card arrangement, superseded the same day. Headless runs 20260921-160618 / 161038.

## Earlier, unversioned in the docs (2026-09-20 .. 21)

- Ranger world sprites: SC2 Ranger rendered through Blender to the native Archer frame set,
  `balanced-v6` lighting, `readable-v3` sword, 2048x8192 atlas (`output/ranger-atlas-balanced`).
- 65 decoded donor voice/combat clips (`output/ranger-audio`).
- Balance: 24 gold + bow + sword + peasant; HP 1.5x Archer; movement 90%; melee = live
  Swordsman-vs-defender row before shared modifiers (MVP-06, accepted by headless 20260921-144150).
- Extended second-stab recovery (48/32 cycle) to remove the truncated recoil.
- Persistent exact Ranger identity by global unit ID on a native Archer carrier; native paid
  reservation hook at RVA 0x190CA0.
