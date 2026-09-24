# Release notes draft: Steam Workshop and Nexus description (REL-01)

**Draft for the author to edit. Nothing has been published.** Each feature below was checked
against the code and `RANGER_STATS.md` on 2026-09-24. A feature whose `ISSUES.md` row still says
"QA pending" is marked `[QA pending]` so that the author can cut it or confirm it in game before
publishing. Remove the markers and this header block before pasting.

Before publishing:
- **Which atlas ships.** `scripts/package-release.ps1` defaults to `output/ranger-atlas-approved-0.8.4`,
  the last atlas recorded as approved. The light-02 bake (ART-13/14/15/16, installed 0.8.47) is still
  QA pending; pass it with `-AtlasDirectory` once the author has verified it.
- **The code licence.** `release/LICENSE.txt` still has `TODO(author)`, so the package is labelled DRAFT.
- **PROC-01 goes first, or never.** The public GUID and folder would stay `RangerPrototype`. SE's
  Workshop updater tracks the mod by that folder and `_SE/<mod>.json`, so a rename after the first
  public upload is a migration for every subscriber. Decide before the first upload.
- **Nexus.** Nexus rules forbid uploading assets you do not have the rights to. `LEGAL-01` planned
  Workshop first and Nexus later. The author has now decided on both; the Firefly paragraph below is
  written to be accurate on either site.
- **The Barracks card for units that aren't released yet.** The release build contains no Hobilar
  code path. The expanded Barracks menu still shows its planned slots (the Hobilar and five future
  units) as "Coming later" cards, as the dev build does. Keep those cards as a roadmap teaser, or
  hide them in the public build (a small UI change, not made here).

---

## CrusaderDE Expansion - Ranger

The Ranger from **Stronghold Crusader 2** joins **Stronghold Crusader: Definitive Edition** as a new,
separately recruitable unit, drawn in DE's own 2.5D sprite style so he fits the original roster.
Singleplayer. Every original unit and building stays exactly as it was.

### Features

- **Recruit him from an ordinary Stone Barracks.** The Barracks menu gets an expanded layout with a
  Ranger card beside the seven native units, plus a toggle back to the original **Standard** menu.
  Cost: **40 gold, one bow, one sword** and a peasant, paid once, like any native unit.
- **A proper hybrid.** He shoots on the Archer's schedule and range, but his arrows hit **1.5x** as
  hard as an Archer's, and **2x** against Swordsmen, Knights and Arabian Swordsmen. Up close he
  draws a sword and fights with the Swordsman's damage. He still narrowly loses one-on-one to a
  Maceman or Pikeman, and clearly loses to an Arabian Swordsman or an Assassin.
- **Tough, not invincible.** **3.1x** an Archer's health. Arrows hurt him as they would an Archer,
  so he takes about three times as many to bring down. Melee hits him harder than an Archer, which
  leaves him about twice as durable up close.
- **Hard to see.** Like an Assassin, but weaker: a Ranger is hidden from enemies until he attacks or
  an enemy gets close (about twice the Assassin's range) `[STEALTH-01 verified]`. Hidden Rangers
  also stay off the enemy minimap `[STEALTH-02: QA pending]`.
- **His own look.** Rendered sprites in all eight directions for every animation the native Archer
  has, including sword melee and deaths, in your team colour. He has his own Barracks portrait,
  troop-bar button, selected-unit portrait and icons.
- **His own voice.** His Stronghold Crusader 2 voice lines when selected, ordered, attacking and
  hired, plus the recruit "tic" every native unit makes `[AUDIO-02: QA pending]`.
- **His own rally point.** Rangers gather at their own Barracks flag, separate from the Archers'
  `[RALLY-01: QA pending]`.
- **Selection that knows him.** He has his own group on the selection bar, and double-clicking a
  Ranger selects Rangers, not Archers `[HUD-01/02: check the ISSUES.md status]`.
- **Map editor.** Place Rangers from the European Units tab `[EDITOR-01 reopened: the placement
  preview still showed an Archer on 0.8.32]`.
- **Saved properly.** Every Ranger keeps his identity through saves and loads.
- **Tunable.** `BepInEx\config\RangerPrototype.cfg` has the balance multipliers,
  melee matchups, stealth and walk cadence.

### Requirements

- Stronghold Crusader: Definitive Edition (game versions 2.8.0.1 and 2.8.2 are declared supported).
- The community **Script Extender (SHCDE:SE)** with BepInEx: always the **latest** version. Built
  and tested against SE 2.8.0.

### Install

- **Steam Workshop:** subscribe and start the game. The Script Extender installs the mod and
  restarts the game once.
- **Nexus (manual):** extract the zip into the game folder so that `BepInEx\plugins\RangerPrototype\`
  exists. Use one method, not both.

### Known limits

- **Singleplayer only.** The mod switches itself off in multiplayer until replication is proven.
- **AI lords do not recruit Rangers yet** (planned: AI-02).
- Removing the mod from a save that contains Rangers has not been tested.
- The mod's folder and settings file are still named `RangerPrototype`.

### Credits and ownership

- **Firefly Studios** made the Ranger: his model, textures, animations and voice come from
  *Stronghold Crusader 2*, and the Barracks frame is *Stronghold Crusader: Definitive Edition*
  artwork, retiled to fit the extra slot. All of it belongs to Firefly Studios.
- **Firefly has not given written permission for this mod.** A request was sent on 2026-09-22 and
  is awaiting a reply. The mod is free, credits Firefly, and runs only inside a copy of the game
  you already own. **If Firefly objects in any way, it comes down immediately.**
- The mod is free and always will be: no paywall, no ads, no donation links.
- **Script Extender (SHCDE:SE)** and **BepInEx** by their authors, which make mods like this possible.
- Mod code, sprite rendering and packaging: **Ensrick**.
