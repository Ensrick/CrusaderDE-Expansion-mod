# Changelog - CrusaderDE-Expansion-mod (plugin `RangerPrototype`)

Every installed build gets its own version and its own entry here, in the same change as the code
(`runtime/PluginInfo.cs` is the single version source; `scripts/install.ps1` refuses an install that
is not a version bump). Entry format: what the user will see, the ISSUES.md IDs it addresses, and the
QA verdict once the user has looked at it in game. "Installed" is not "verified".

## 0.8.55 - 2026-09-24 - Fixed Barracks order and 75° Hobilar card (GUI-14, UNIT-05e)

The expanded Barracks now keeps the author's exact fourteen-slot left-to-right sequence regardless
of configured troop prices: Conscript, Spearman, Archer, Crossbowman, Maceman, Man-at-Arms,
Pikeman, Hobilar, Ranger, Swordsman, Sergeant-at-Arms, Knight, Templar Knight, Knight Champion.
The five planned slots remain disabled; recruitment routes and costs are unchanged. A temporary
Spearman price-change gate checks that the price readback updates while all card positions stay fixed.

The Hobilar Barracks card and hover/detail art now use the author-selected actual Stronghold 2
idle render at yaw 35°, elevation 6°, 75° perspective FOV, with the full upright spear and visible
shield. Its paired neutral/team-mask PNGs remain tintable. The card displays the 133×300 source at
the native Knight's 34/133 scale (34×76.7 logical px), and its rally button moves to the right edge
of its arch to clear the spear. Editor, selected-unit, world atlas, voices and balance are unchanged.
In-game appearance and click/hover QA remain pending the author's review.
Installed by the canonical script with the same Ranger and Hobilar world atlases as 0.8.54:
six changed files (DLL, version info and four Hobilar Barracks PNGs), 32 unchanged. Offline UI
tests passed; headless `20260924-130940` passed `RANGER_BARRACKS_UI_PASS`,
`RANGER_BARRACKS_FIXED_ORDER_PASS`, hover and rally checks. The full recruitment suite later
failed at stage 14 on a Ranger-vs-Pikeman melee audit (`Ranger=45`, current Swordsman row `100`),
outside this GUI change. Visible Barracks QA remains pending.

## 0.8.54 - 2026-09-24 - AI lords can field Rangers and Hobilars: purchase-level conversion (AI-05/06/08/09)

AI_LORDS.md design A, built overnight. Everything lives under `[AI]` in `BepInEx/config/RangerPrototype.cfg`
and is **off by default** (`Enabled = false` installs no hook and edits nothing); the author decides in the
morning (`QA_PLAN.md`). Built only; not installed (lead installs); not headless-tested (blender was running
all night and the new stage needs this build installed).

- Mechanism: one detour on the European Barracks purchase `c_game_player_buy_eu_mercenary` (RVA `0x190CA0`,
  0x3AA bytes, fingerprint `8f397249...`, the function both player cards already call). Every AI recruiter
  ends there: bodyguard `0x40230`, economy guard `0x40430`, defend/raid/siege recruiter `0x40740` (decomp
  37050/37113/37448, `queryOnly` 0). For an AI player (never the local player, never the mod's own guarded
  calls, never a `queryOnly` query) buying an Archer or Knight, the lord's share decides; a conversion runs
  the same native call under the variant's price tables (Ranger: `[Balance]`/Tweaker gold + bow + sword;
  Hobilar: `[Hobilar] RecruitGoldCost` + spear + leather, no horse), captures the unit from SE's transition
  event inside that call and tags it by exact global ID (`identities.AddUnit`), so sprite, balance, stealth,
  speed, voice, selection bar and the per-player pennant/coat cycle apply unchanged. The AI assigns role and
  tribe itself afterwards (`0x291F0` walls, `0x29430` patrol, `0x292F0` raid, `0x294B0` siege; decomp
  37470-37486): placement and attacks are native.
- Cannot pay the variant price: retried once at the native price, so the lord keeps its Archer/Knight and
  never loses a recruit. Optional `ReportMissingGoods` instead hands the reason-2 refusal back so the AI's own
  `buy_weapons` market order fires for the sword/leather (decomp 37451-37466).
- Shares are exact repeating cycles per player and variant (the pennant-split generator), not random:
  `RangerShares = SK_WOLF=0.5, SK_RICHARD=1/3`, `HobilarShares`, `DefaultRangerShare`/`DefaultHobilarShare`
  (unlisted lords, 0), `RangerMaxAlive`/`HobilarMaxAlive` (0 = none), `CustomLordsFollowParent` (SK_X slots
  use `extendedLordParent`, +0x450). Lord names are the `AILords` enum names; SK_NULL/SK_X*/SK_TEMP refused.
- AI-08 `RosterEdits`: per-lord `InternalAIC` field edits through `GameAIManagerAPI.GetAICArray()`
  (`gAILordManager`, RVA `0x404C950`, 0x5E4 bytes per lord), applied at map start and save load, original
  snapshotted, written only while the field still holds it, restored at unload (AIAttackTest cooperative
  rule). Documented example: Bullseye has no Archer in any roster, so
  `SK_BULLSEYE.defensive_troops2=22;SK_BULLSEYE.blacksmiths_make=-999;SK_BULLSEYE.fletchers_make=-999`.
- Log lines: `AI_VARIANTS active|disabled`, `AI_VARIANTS policy`, `AI_VARIANT_CONVERTED` (player, lord, unit
  id/global, gold and goods paid, `paidExactly`), `AI_VARIANT_REFUSED`, `AI_VARIANT_SHORTAGE`,
  `AI_VARIANT_MISMATCH` (paid recruit stays native), `AI_ROSTER_EDIT`, per-map `AI_VARIANTS session` totals.
- Player cards unchanged: `NativeRangerRecruitment`/`NativeHobilarRecruitment` mark their calls with
  `NativePurchaseGuard` and the detour passes them through; the hook installs after both adapters (their
  pre-hook guard) and fails closed if another mod already hooked the entry.
- Not done: which of the three AI callers bought is not attributed (no return address in a managed detour),
  so a share applies to defenders, raiders, siege troops, bodyguards and economy guards alike (AI-07 open).
- New headless stage `scripts/test-headless-ai.ps1` (`-ranger-ai-conversion-test`, scope
  `ai-carrier-conversion`; Richard + Rat, Ranger share 0.5 forced in-process): a separate runner, the SE-01
  harness untouched. Offline `runtime-tests` PASS (new AI group: shares, cycles, caps, roster-edit parsing).
  Zero warnings in the GuiOnly and Release scopes; Release carries the Ranger conversion only.

## 0.8.53 - 2026-09-24 - Headless gates run at full speed again under SE 2.8.0 (SE-01)

No gameplay change; everything here is compiled out of the Release scope and inert outside
`-ranger-smoke-test`.
- Root cause (run `20260924-034419`, probe from 0.8.51): the Unity main thread ran at ~1 frame/s
  (`frames=+5` per 5s, longest frame 1.0-1.8s) while the sim thread was idle (`tickCost=0.3ms`,
  `backlog=0`, `engineHz=60`, `lowFpsLevel=1`). `Director.Update` frees at most three of the six render
  buffers per frame and `EngineInterface.run` returns without `DLL_RunTick` when none is free, so the
  native engine advanced exactly three ticks per frame (`nativeTicks=+15` per 5 frames, `buffers[free=0
  ready=6]`). Why ~1 frame/s: `BepInEx\crashdumps` received one `.log` + one ~188 MB `.dmp` every
  ~996 ms (371 files, 32.8 GB after the run). SE 2.8.0's native crash handler is a first-position
  vectored exception handler (`CrashHandler.cpp`, `AddVectoredExceptionHandler(1, ...)`) that writes a
  full minidump for every access violation, and the game's own FPS overlay
  (`CodeStage.AdvancedFPSCounter.AFPSCounter.Update -> ProcessHotKey -> AFPSInputProxy.GetHotKeyDown`)
  throws a NullReferenceException every frame in batch mode (no keyboard device); every managed NRE
  starts as an access violation. SE 1.44 had no crash handler, hence 58 ticks/s then. Same on 0.8.2 and
  in native control (no mod hooks), so none of Tweaker, RALLY-01, STEALTH-01/02 or HobilarSpeedRuntime.
  Re-applying `SetEngineFrameRate(60)` (experiment A) and lifting the 30 FPS cap (B) changed nothing.
- Fix, headless only: `runtime-research/HeadlessBatchModeGuard.cs` disables the AFPSCounter component in
  batch mode from the first frame (`RANGER_BATCH_GUARD` line), so the crash handler never fires. SE's
  config and files are untouched; SE trims the dump folder to `MaxNativeCrashDumpFiles` on its next start.
- Hardening: `RANGER_TICK_PACING` now carries `crashDumps=N (+delta)` and warns `degraded` after three
  samples below 5 frames/s on a running map; `test-headless.ps1` reports files SE wrote during the run and
  warns above ten. The editor gate's 180s budget is now armed at stage 0 (after the 46-57s stock sprite
  load), like the recruitment gate; `20260923-011727` timed out at stage 4 for that reason alone.
- For play, not changed here: with `EnableNativeCrashHandler = true` (SE default) any first-chance access
  violation in a windowed session, including a caught managed NullReferenceException, costs a ~1s stall
  and ~188 MB on disk. Worth reporting to the SE author; the switch lives in `000shcdese.cfg`.

## 0.8.52 - 2026-09-24 - Public Ranger-only build scope and release packaging (REL-01)

No change to what a dev (GuiOnly) build does: the new code is behind `RANGER_RELEASE`, which only the
new `Release` scope defines. Built only; not installed, not headless-tested, and nothing uploaded.
- `RangerBuildScope=Release` (`RANGER_GUI_QA` + `RANGER_RELEASE`): the Ranger alone. Compiled out:
  every headless stage (`Headless*`), the AUDIO-03 voice diagnostics (a no-op under the flag), the AI
  addon, and every Hobilar runtime service (recruitment, combat, speed, appearance config, stable
  guard, detail portrait); `Plugin` constructs, registers and binds nothing Hobilar. DLL 322 KB vs
  568 KB for GuiOnly. The GuiOnly and Full scopes still build with 0 warnings.
- `scripts/audit-release-dll.ps1`: the Cecil IL audit for that scope, run by `install.ps1 -Scope
  Release` and by the packager. It passes on the Release DLL and fails on the GuiOnly one, as it
  should. A Release install carries no `hobilar-*.png` and refuses `-HobilarAtlasDirectory`.
- `scripts/package-release.ps1`, rewritten (the old one shipped 65 loose `.wav` files, which ASSET-01
  retired): builds the Release scope in isolation, audits it, and writes the Nexus drag-and-drop zip
  and the SHCDE-SE Workshop package layout (`info.json` Manifest 1, the logo at
  `Override/Assets/GUI/Sprites/RangerPrototype.png`, which silences SE's "Mod has no sprite logo")
  to `output/release/<version>/`. It uses `RangerVoices.dat` only. No upload.
- `HISTORY_PURGE_PLAN.md` (plan only, nothing rewritten) and `RELEASE_NOTES_DRAFT.md`.

## 0.8.51 - 2026-09-24 - Headless tick-pacing witness (SE-01 diagnosis build)

No gameplay change: the probe exists only under `-ranger-smoke-test`. Purpose: prove why the headless
gates slowed under SE 2.8.0 before changing anything.
- Evidence that motivated it (`RANGER_NATIVE_TRACE`, which SE raises from inside the native update
  loop): a spawning peasant's fade counter needs one native update per step. Under SE 1.44 it went 0->31
  in 31 Director ticks (`20260922-221320`, ticks 2->33); under 2.8.0 it needed 167 ticks
  (`20260922-225151`, 2->169) and 184 ticks (`20260923-190836`, 1058->1242). So in 2.8.0 batch mode
  only ~1 of every 5.5 counted ticks reaches `DLL_RunTick`, and counted ticks fell from ~58/s
  (`nativeHz=60`) to ~20/s. Same in native control (no mod hooks): `20260922-225535/225948`.
- `runtime-research/HeadlessTickPacingProbe.cs`: every 5s logs `RANGER_TICK_PACING` with counted
  Director ticks, native updates (SE `OnTick`), Unity frames, `game_time`, the Director's private pacing
  state (engine Hz, fixed-timer period, low-FPS skip level, frame backlog, tick cost) and the six-slot
  render buffer pool that `EngineInterface.run` must find a free entry in before it calls `DLL_RunTick`.
- `scripts/test-headless.ps1 -PacingExperiment` (`-ranger-pacing-experiment`): once a map runs, the probe
  steps through logged mitigations 45s apart: A re-applies `SetEngineFrameRate(Settings_GameSpeed)`,
  B lifts the harness's 30 FPS render cap, C restores it (control).

## 0.8.50 - 2026-09-24 - Hidden Rangers are off the enemy minimap too (STEALTH-02)

STEALTH-01's documented gap: a hidden Ranger still showed on the enemy's minimap. Built only; not
installed (lead installs); not headless-tested.

- Native, verified in Ghidra/capstone: `0xF4DF0` renders the whole-map radar (`DLL_GetSaveRadar`, save
  thumbnail writer `0x52B0`), `0xF5A40` the live minimap from `DLL_RunTick` (also its per-pixel tile
  grid). Both drop an Assassin's (type 0x49) dot unless it is on the local player's team, within 160
  (`+0x434 < 0xA1`), in melee (106/107) or idle past 2400 ticks; there is no ghost band on the minimap.
- The mod now shapes hidden Rangers as far Assassins around both calls, the same swap used for the target
  search and AI-lord sites (restored before return). Result: an enemy Ranger has no minimap dot beyond
  2x the Assassin distance (320 at default constants and multiplier), keeps it in the ghost band and
  while revealed by an attack; your own Rangers always keep their dots. Ordinary Archers untouched.
- `RANGER_STEALTH active` names `minimap 0xF4DF0/0xF5A40` (or `off`, with a warning, if either
  fingerprint differs); the 2048-tick summary counts `minimapCalls`; at load one line
  `RANGER_STEALTH selftest PASS 17/17 ...` from the new `runtime/RangerStealthRules.cs`.
- Offline test `scripts/test-stealth-rules.ps1` (no game): rules selftest plus the six hooked functions'
  SHA256 against the installed CrusaderDE.dll. Zero warnings.

## 0.8.49 - 2026-09-24 - Per-card rally control: native parity audit and headless proof (GUI-07)

- The control the report asked for has been on every live card since 0.4.1 (19x19, 1px inset,
  `BTN_Image`, from 0.4.2), and since 0.8.30 (RALLY-01) the Ranger and Hobilar cards set their
  own flags. The tracker row was never moved off "Open". This build audits it against native and
  adds the missing automated proof. The in-game controls do not change.
- Native control, cited: `HUD_Buildings.xaml` "assembly points" block, seven 19x19 `Button`s,
  `Style=BTN_Image`, `PropEx.Sprite1/4 = UI-Buttons L018`, `Sprite2/3 = L019`,
  `Command={Binding ButtonCreateTroopCommand}`, `CommandParameter=MAPPER_PLACE_ASSEMBLY_POINT1..7`
  (Archer = 1, Knight = 7). `MainViewModel.ButtonCreateTroop` sends mappers 332-338 to
  `EditorDirector.placeBuildingInteraction`, which arms the flag cursor (`MainControls` action 5).
  Mapper n maps to Barracks row n-1 (`Enums.eMappers`, `NativeVariantRally` slot table).
- Our cards: all 7 natives, the Ranger and a live Hobilar each carry the control, centred above
  the portrait and using the harvested native sprites and style. Planned cards get none because
  they have no unit to rally. Natives fire their own command. The Ranger (Archer row 0) and the
  Hobilar (Knight row 6) arm their carrier's cursor, and the click is captured into their own flag
  (RALLY-01).
- New headless stages 45-49 in `-Recruitment` (`RANGER_BARRACKS_RALLY_PASS`) run after the
  Barracks UI stages. They press the real per-card `Button`s (`RangerHudAdapter.TryPressCardRally`
  raises `Click`) and drop flags through the in-game `PlaceMapperItem` preview/commit pair. The
  checks: the Ranger flag lands in the Ranger's own variant flag and the native Archer row does not
  move. The Archer card moves only the native Archer row. When Knights are allowed, the Hobilar
  flag lands in its own flag and the Knight row does not move. All flags are then restored.
  `VerifyExpandedBarracksUi` also asserts that every live card has the control, that it is visible
  exactly when usable, and that it uses native art, is centred and sits above the portrait.
- Test-only helpers: `NativeVariantRally.ReadCarrierFlag` / `RestoreCarrierFlag` /
  `RestoreVariantFlag`. No gameplay change.

## 0.8.48 - 2026-09-24 - Hobilar v5 art for morning QA (UNIT-05j/05r/05s, ART-15)

Code unchanged; installs the Hobilar v5 atlas `output/sh2-hobilar/candidates/hobilar-knight-atlas-rebake-v5-two-attacks-v1`
(Ranger light-02 atlas as in 0.8.47). What the author will see:
- UNIT-05j: two new procedural spear attacks. A (underhand, even unit slots) and B (overhand, odd unit slots);
  the spear lowers from the upright carry, then slides straight along one line to the horse head top and back,
  twice per attack cycle, no twist, pennant never touching the horse.
- UNIT-05r: shield strapped on the forearm (author approved the position).
- UNIT-05s: shaded banner. ART-15: light matched to native (upper left).
- Unchanged: the approved upright carry for idle/walk/canter and the death motion.
Installer: the Hobilar gate now also accepts a split-attack pack (1,088 sources, odd attack block on
its own overhand sources) proven by `scripts/validate-hobilar-rebake-pack.py`. QA pending (author's morning verdict).

## 0.8.47 - 2026-09-24 - Art install for morning QA: Ranger light-02 (Hobilar v5 held back)

Code unchanged; installs two offline-reviewed atlases for the author's in-game verdict (the author
asked to "assume what you made works well enough for now" and give the final say in the morning).
- Ranger `output/candidates/ranger-bowdraw-light-02/atlas`: ART-15 upper-left light matched to native
  (LIGHTING.md), ART-14 bow thicker and brighter with 15% less depth along the draw axis and no
  thickening at full draw, 7 string-pull poses, ART-13 brighter/larger quiver and brighter sword,
  ART-16 sword centred and seated in the scabbard. Previous approved atlas: ranger-atlas-approved-0.8.4.
- NOT installed: Hobilar v5 failed the installer's 2,080-slot full-validation gate (no
  fullTargetValidation block; nonAttackGeometryGate lists canter alpha mismatches). Held for re-validation.
  Candidate `output/sh2-hobilar/candidates/hobilar-knight-atlas-rebake-v5-two-attacks-v1`: UNIT-05j two
  procedural straight-line thrusts (A underhand, B overhand, by attack parity), UNIT-05r shield on the
  forearm (author approved the position), UNIT-05s shaded banner, ART-15 matched light; approved
  upright carry unchanged. Previous: hobilar-knight-atlas-carry-upright-rear-v1.
Rollback: `scripts/install.ps1 -Rollback` with the backup named in installed.json.

## 0.8.46 - 2026-09-23 - Rangers now get a real nearest-enemy distance; live Assassin constants (STEALTH-01 reopen)

User on 0.8.45: "the Rangers are 100% invisible except when attacking and directly walked into. ... I
wanted them to be detectable within double the distance the assassin is hidden from them in." Built
only; not installed; not headless-tested.

- Cause, from LogOutput.log: all 76 `RANGER_STEALTH` transitions carried `nearestEnemy=100000`. That is
  the target scorer's no-candidate value: `0x18C160` starts `manager+0x1C` at 100000 and lowers it only
  when the scanning unit is itself an Assassin or Ambusher (`(type - 0x49) & 0xFFF7 == 0`), so a
  Ranger's +0x434 never held a distance and nothing but a shot could reveal it.
- Fix: the mod computes the scorer's own distance for each exact Ranger every tick - the nearest unit of
  another team, `max(dx,dy) + ((2*min/5)*min)/max` on the world positions `+0x70E/+0x710`, with the
  scorer's candidate filters (+0x2A0 nonzero; healer-type units only while +0x3B0 >= 1). Hidden->Ghost
  at <= 2x160, Ghost->Visible at <= 2x120 now fire as enemies approach.
- The Assassin constants (160/120) are read live from the draw-pass immediates every tick, so SE's
  `gAssassinDetectionRange` / `gAssassinTransparencyThreshold` and CrusaderDETweaker's `[Stealth]
  StealthDetectionRange` / `StealthTransparencyThreshold` carry through at the multiplier; a change is
  logged. Transitions log the real distance; `RANGER_STEALTH distance` lists every Ranger's nearest
  enemy and mode every 512 ticks (`none` = no enemy unit alive).

## 0.8.45 - 2026-09-23 - Rangers hide like Assassins, spotted at twice the range, revealed by attacks (STEALTH-01)

Author: "I'd like to give Rangers a stealth mechanic like assassins, but not nearly as effective, they
should also be visible when attacking/shooting. Their visibility should fade at about double the
assassin range." Built only; not installed; not headless-tested.

- Native Assassin concealment, keyed on the exact Ranger ID: an enemy sees a Ranger only within
  `[Stealth] RevealRadiusMultiplier` (default **2.0**) times the Assassin distances - fully within 240
  (Assassin 120), half-transparent 241-320 (Assassin 121-160), not drawn beyond 320 (Assassin 160). The
  constants are read live from CrusaderDE.dll (SE's gAssassinDetectionRange/Threshold move them too).
- Hidden Rangers are skipped by the native unit target search (`0x18E9A0`, every combat FSM) and by the
  AI-lord visibility predicate/detector (`0xEE640`/`0x7B060`) exactly like a far Assassin: shaped as one
  for the duration of each native call, restored after. Visible Rangers keep Archer priority.
- Any arrow or melee state reveals the Ranger (drawn half-transparent beyond 240, targetable) for
  `[Stealth] RevealGraceTicks` (default **60** game updates; native has no post-attack grace).
- The owner (same team as the local player) always sees their Rangers; `[Stealth] Enabled` (true)
  switches everything off; singleplayer only; ordinary Archers untouched.
- Log: `RANGER_STEALTH active` at load, `RANGER_STEALTH unit=.. Visible->Hidden nearestEnemy=..` on
  every change, `revealed by shot`, and a summary every 2048 ticks. Known gaps: enemy Rangers still
  show on the minimap and hover (no AI recruits Rangers yet); the Assassin's 2400-tick idle reveal is
  not mirrored. Native audit in `runtime-research/STEALTH_NATIVE_AUDIT.md`. Zero warnings.

## 0.8.42 - 2026-09-23 - Pennant Hobilars: +25% HP and melee damage (BAL-04)

- Exact Hobilars whose saved appearance has a pennant get max HP x1.25 (once, proportional,
  saved; `[Hobilar] PennantHealthMultiplier`) and melee dealt x1.25 (`PennantDamageMultiplier`).
  Plain Hobilars unchanged. Pennant duels flip to wins against the Maceman (1.42) and the
  Arabian Swordsman (1.39); table in `HOBILAR_STATS.md`. Nothing else retuned.
- Zero warnings; not installed; not headless-tested.

## 0.8.44 - 2026-09-23 - Hobilars are brown, with exactly 1 in 4 of each pennant group coloured (UNIT-05m)

User: "exactly 1 in 4 with a pennant gets a horse color and 1 in 4 without a pennant gets a horse
color." Built only; the lead installs. Still nothing visible until the variant atlases are baked.

- Native brown is now the default coat. The pennant cycle is unchanged (none, pennant, none,
  pennant, none: 2 in 5). Each player keeps two separate coat counters, one for pennant Hobilars
  and one for plain ones: every 4th Hobilar **within its group** gets a special coat, the next of
  grey, white, black (its own rotation per group, so both groups see all three); the other 3 are
  brown. So 25% of each group is coloured and 75% brown, deterministically.
- Config: `[Hobilar] SpecialCoatEvery` = `4` (0 = all brown) and `SpecialCoatOrder` =
  `grey,white,black`; `PennantChance` stays `0.4`. `CoatWeights` is no longer read.
- Saves: identity format **v6** stores each player's total, pennant and plain counts, so a loaded
  game continues exactly. A 0.8.43 (v5) save's single total is converted to both group counts;
  every Hobilar that already has a saved look keeps it.
- Offline `runtime-tests`: the first 20 hires match the table below; over 240 hires exactly 96
  pennant / 144 plain, exactly 1 in 4 of each group coloured and each special coat 1 in 12 of its
  group; per-player independence, v6 resume, v5 conversion, malformed counters. Build 0 warnings.

First 20 hires of one player with the defaults:

| Hire | Pennant | Group count | Coat |
| --- | --- | --- | --- |
| 1 | no | plain #1 | brown |
| 2 | yes | pennant #1 | brown |
| 3 | no | plain #2 | brown |
| 4 | yes | pennant #2 | brown |
| 5 | no | plain #3 | brown |
| 6 | no | plain #4 | **grey** |
| 7 | yes | pennant #3 | brown |
| 8 | no | plain #5 | brown |
| 9 | yes | pennant #4 | **grey** |
| 10 | no | plain #6 | brown |
| 11 | no | plain #7 | brown |
| 12 | yes | pennant #5 | brown |
| 13 | no | plain #8 | **white** |
| 14 | yes | pennant #6 | brown |
| 15 | no | plain #9 | brown |
| 16 | no | plain #10 | brown |
| 17 | yes | pennant #7 | brown |
| 18 | no | plain #11 | brown |
| 19 | yes | pennant #8 | **white** |
| 20 | no | plain #12 | **black** |

## 0.8.43 - 2026-09-23 - Hobilar coats and pennants cycle exactly, not randomly (UNIT-05m, UNIT-05p)

User: "It should be pretty exact too, not super random. Literally cycling with each hire to match
those numbers exactly." Also the pennant share is flipped: **60% have no pennant, 40% do**.
Built only; not installed. Still nothing visible until the variant atlases are baked.

- Each player's Hobilars (Barracks recruits and editor placements alike) now take their look from
  two fixed repeating cycles that advance once per new Hobilar: pennant **none, pennant, none,
  pennant, none** (exactly 2 in every 5) and coat **brown, grey, white, black**. The cycles run
  together, so all eight looks appear within 20 Hobilars.
- The cycles are derived from `[Hobilar] PennantChance` (default now **0.4**) and `CoatWeights`
  (`25,25,25,25`): the smallest cycle that matches exactly, up to 20 steps for the pennant and 100
  for coats, with a log warning and the closest cycle when no exact one exists. The log prints
  both cycles at start-up.
- The per-player counters are saved with the identities (format **v5**), so a loaded game
  continues its sequence. Hobilars that already have a saved look keep it; 0.8.21-0.8.42 saves
  had no counters, so their players' cycles start from brown/no pennant. The owner comes from
  the purchase receipt or, for editor placement, `GameUnit.r_ControllableForPlayerId` (+0x92).
- Offline: `runtime-tests` check exact counts (every run of 5 has 2 pennants, every run of 4 has
  all four coats, 8 of 20 pennants, 5 of 20 per coat), per-player independence, v5 save/resume and
  malformed-counter rejection. Build 0 warnings.

## 0.8.40 - 2026-09-23 - Hobilar attacks with the Camel Lancer's melee sounds (UNIT-05k)

- Author, 2026-09-23: "The sound effects for attack are still also Knights, they need the melee
  sound effects that the camel lancers have."
- Native, from Ghidra 12.1.3 on the audited CrusaderDE.dll: the per-type state-machine table at
  `0x321CB0` gives Knight [28] = `0x1493E0` and Camel Lancer [78] = `0x1731F0`. In state 106 the
  Knight plays `FX_SWISH` 145 at animation counter 4/13 (call `0x149D4D`) and `FX_STEEL1` 65 at 5/14
  against mask `0xA00008000001F` (call `0x149D07`). The Camel Lancer plays **neither** (its only
  sound calls are the building hit 163/164, 245 camel die and 91 fall). The melee routine `0x199110`
  picks the kill sound from the **attacker's** type (switches `0x1992F6` and `0x199652`): the Knight
  is in the sword case, 119 `FX_DEATH_SWORD`/154 plus weapon hit 188 `FX_SWORD_HIT`. The Camel Lancer
  is in the pike case (shared with the Pikeman): 240/241 (`fx\axedeath_*`, which the managed enum
  names `FX_LORD_KILL`/`FX_ARAB_LORD_KILL`) plus weapon hit 186 `FX_PIKE_HIT` (`fx\pikebasic_*`).
  The Camel Lancer's melee set is therefore **no swing, no clash, axe-death kill, pike-basic hit**.
- Mechanism: `UnitVariant.MeleeSoundsAs` plus the `UnitVariants.MeleeSoundsOf` profiles. The Hobilar
  registers `CHIMP_TYPE_BEDOUIN_CAMEL_LANCER`. The Ranger leaves it null, so its path is untouched.
  The new `VariantMeleeSoundRuntime` reuses the combat-audio command16 queue readback. Right after
  native queues a cue for an exact-ID variant attacker, it rewrites that record's sound ID to the
  Camel Lancer cue for the same role. The Knight's swing and clash become 0 (`FX_NULL`, an all-"Null"
  SFX row that `SFXManager.playSound` skips); the Knight's kill and hit cues map 119/154/188 to
  240/241/186. Swing and clash are observed around the one existing Knight-step detour (RALLY-01).
  Kills are observed between SE's Pre and Post of `0x199110`. Records are matched by ID and
  attacker/victim tile. No unit type, damage, timer or native code changes, so the Tweaker's melee
  multiplier still sees a Knight. Ordinary Knights are never touched. Singleplayer only.
- Horse sounds: neither native attack set contains any, so hooves and whinnies are unchanged.
- Correction to the old UNIT-05k note: 187 `FX_SPEAR_HIT` is the Archer/Spearman-group weapon hit, not the
  Camel Lancer's. Also, `0x199110` plays no sound on a non-fatal hit, so the Knight's sounds during a
  fight come from its own state machine. The victim's pain grunt `0x196D30` is chosen by the victim and
  stays as it is.
- Zero warnings; not installed; no headless run.

## 0.8.39 - 2026-09-23 - Assassin beats the Ranger, not easily (BAL-02)

- New `[Balance] MeleeDamageVsAssassin` **0.46**. Native Assassin: 15,000 HP, 80 melee vs Archer
  (x1.55 = 124 on the Ranger), Swordsman row vs Assassin 100. Before: Ranger won, 150 vs 250
  updates. Now the Ranger hits for 46 and needs 327; the Assassin needs 250: ratio 1.31.
  Zero warnings; not installed.

## 0.8.38 - 2026-09-23 - EDITOR-01 reopened: the editor cursor is matched before unit bindings; ghost diagnostics

User on 0.8.32: "When going to place the ranger in the map editor, the placement preview still
shows the archer walking up to the right, when it should show the ranger."

- Evidence (LogOutput.log session 20:41): arming and placement worked (`Ranger editor unit placed`
  x5, `Hobilar editor unit placed` x20, both reachable only while the keyed mapper is armed), yet
  neither once-per-session `... editor placement ghost repainted` line appears, there or in any
  headless log. GameMap draw-record case 5 (`SpriteMapping.SetBodySprite(mouseCursorGO renderer,
  file, image, 0, false, 0, transparency)`, `GameMap.cs` 1223-1231 of the BC8B6A39 assembly the
  game runs) therefore never got past the substitution gates in our `SetBodySprite` hook. There
  was no arm line either, so the log could not say which gate.
- Two gates could reject it silently, for Ranger (file 18) and Hobilar (file 44) alike: the
  per-unit `bindings` lookup ran **before** the cursor check, so a pooled `simpleSprite` renderer
  (the cursor comes from the same pool 0 as unit sprites) carrying a unit binding took the unit
  path and kept native art; and the cursor was matched by managed reference instead of Unity
  object identity. Which one fired is not proven: the new diagnostics will say.
- Fix: while a keyed Ranger or Hobilar placement is armed, the cursor is decided first, any binding
  on it is discarded, and it is matched with Unity `==`. File 18 under the Ranger key takes the
  Ranger frame at the native index, file 44 under the Hobilar key the Hobilar frame; any other
  file, and every ordinary Archer/Knight cursor, stays native.
- Diagnostics (bounded): `EDITOR_GHOST armed key=... unitsTab=... rangerGhost=... hobilarGhost=...`
  on each arm; `EDITOR_GHOST cursor paint file=... route=...` on the first cursor paint (and on any
  stale binding); `EDITOR_GHOST disarmed key=... cursorPaints=N repainted=M files=...` on disarm;
  `EDITOR_GHOST unbound non-cursor paint ...` if an Archer/Knight body paint lands on another
  unbound renderer. `cursorPaints=0` would mean the preview is not drawn through case 5 at all.
- Headless `-Editor`: `VerifyEditorCatalog` repeats case 5's exact call on the real cursor renderer
  and requires `hobilar:` (Hobilar armed, file 44) and `ranger:` (Ranger armed, file 18), and native
  for ordinary Knight/Archer and the crossed files. Batch mode renders no pixels, so the asserted
  observable is the chosen atlas route plus the cursor's sprite name.
- Built with zero warnings; not installed (the game was running).

## 0.8.37 - 2026-09-23 - Arabian Swordsman beats the Ranger fairly easily (BAL-02)

- New `[Balance] MeleeDamageVsArabianSwordsman` **0.5**: Ranger melee on an Arabian Swordsman
  100 -> 50 (native Swordsman row). Arabian Swordsman (20,000 HP, native 100 vs Archer x1.55 = 155)
  kills the Ranger in 200 updates; the Ranger needs 400: ratio 2.0 (Swordsman 2.5). Without the
  scale it was a 200-200 tie. Zero warnings; not installed.

## 0.8.35 - 2026-09-23 - Ranger final durability: 3.1x vs ranged, 2x in melee; loses to Maceman/Pikeman (BAL-02)

Author: "The rangers are a bit too durable. Let's make it 3.1x against ranged, but only 2x the
archer in melee." and "A ranger shouldn't be able to beat a maceman or pikeman in melee 1v1."

- HP 2.5x -> **3.1x** (31,000); `[Balance] IncomingMissileMultiplier` 0.70 -> **1.0** (fire and
  siege already Archer-rate); `IncomingMeleeMultiplier` 0.35 -> **1.55** (2.0x Archer melee
  durability). Cfg values still at the old defaults are migrated at startup.
- New `[Balance] MeleeDamageVsMaceman` **0.51** and `MeleeDamageVsPikeman` **0.45** (Swordsman row
  elsewhere): Maceman wins 268 vs 295 updates, Pikeman 1,000 vs 1,112 (both about 1.1).
- `[Hobilar] IncomingMeleeMultiplierFromRanger` 0.83 -> **0.46** (old default migrated): Hobilar still
  narrowly beats the Ranger, 250 vs 276 updates.
- Kept: 40 gold, arrows 1.5x / 2x heavy, Hobilars excluded from heavy. Saved Rangers keep their
  recorded HP. Zero warnings; offline tests pass; not installed; not headless-tested.

## 0.8.33 - 2026-09-23 - Hobilar speed now applies in the map editor; measured against Knights (UNIT-05o reopen)

User on 0.8.32: "They also aren't noticeably faster than Knights. They should be just 20% faster."
Built only; not installed.

- Cause, from LogOutput.log session 20:41: 20 editor-placed Hobilars, speed runtime enabled at
  120%, but no `HOBILAR_SPEED tracking` line. The runtime was gated on gameplay only
  (`CanInteract`, false in the editor, `canEdit=True inMap=False`), unlike the Hobilar/Ranger
  balance runtimes. It now uses the same gate (`CanInteract() || CanEdit()`, still singleplayer
  only). Identity is checked every tick, so recruited, editor-placed, loaded and transitioned
  Hobilars all qualify.
- New `HOBILAR_SPEED measure` line (about every 2048 ticks once a Hobilar has moved 200 updates):
  sub-steps per unit-clock update for exact Hobilars and, read-only, for ordinary Knights moving
  in the same session, plus their ratio against the 1.20 target. Sub-steps come from
  `r_CurrentWorldPositionX/Y` (+70E/+710, moved once per sub-step by `0x1855A0`), updates from
  the unit clock +9AC (`r_AliveTicks2`) that the `0x182B00` step gate compares.
- The periodic summary no longer stops after the first map (tick counter restarts per map).
- Lever unchanged: shortening +9A2 by one update on 2 of 3 steps gives 3 sub-steps per 3.33
  updates versus the Knight's 3 per 4 on flat ground (1.20x); the measure line is the proof.

## 0.8.32 - UNIT-05l upright-carry Hobilar atlas installed; RALLY-01 headless gate prices the live Hobilar card

- **UNIT-05l.** The author approved the upright-carry pose ("By default ... the spear up like the
  Knights do", pennant behind him at rest), so this install switches the Hobilar atlas to
  `output/sh2-hobilar/candidates/hobilar-knight-atlas-carry-upright-rear-v1` (spear 62 deg up in
  idle, walk and canter; pennant projected rearward 0.98-1.00 in horse space; 336 frozen
  attack/death sources plus 608 validated carry sources, 2,080 native aliases). The installer's
  `validation.json` hash checks passed. Replaces the idle-only `flagonly-v1` overlay.
- The 0.8.31 run (`20260923-190302`) got past the count check and hit the next stale stage-41
  expectations: the Hobilar card's price was read back from the Knight row (it prices from its
  typed route since UNIT-05f: `RangerHudAdapter.TryGetHobilarPrice`), and its position was pinned
  beside the Knight although a live card is ordered by cost like every other live entry. Test
  code plus one internal accessor; no gameplay change.

## 0.8.31 - RALLY-01 headless gate: stage 41 expects the live Hobilar card

- The 0.8.30 `-Recruitment` run (`20260923-190009`) installed every RALLY-01 hook (`VARIANT_RALLY
  active: executor rva 0x19AF0, flag renderer 0xB8790, Knight state 0x1493E0`) and then failed at
  stage 41 on a stale expectation: `VerifyExpandedBarracksUi` still wanted 8 implemented / 6
  planned entries, which has been 9 / 5 since the Hobilar card went live (0.8.12). The gate now
  derives those counts from the live Hobilar entry. Test code only; no gameplay change.

## 0.8.30 - RALLY-01: the Ranger and the Hobilar get their own rally flags

- Reported: "The rally flag for the Rangers doesn't work right, it seems to affect archers." It did:
  since GUI-07 the Ranger card's flag button armed the Archer's assembly point, because native
  keeps one flag per player per Barracks row (`0x379D0B0 + player*0x583C + row*4`, short x/y,
  0 = none) and the Ranger had no row of its own.
- Now every registered unit variant owns a flag per player, kept by the mod
  (`VariantRallyPoints`) and saved under `RangerPrototype.rally`, so it survives save/load.
  Built on the `UnitVariants` registry: the Ranger (Archer row 0) and the Hobilar (Knight row 6)
  both get it; a live Hobilar card now shows the flag button too.
- Mechanism (`NativeVariantRally`, all RVAs verified in Ghidra on the audited CrusaderDE.dll):
  the card still arms the carrier's native flag cursor and command; a detour on the
  assembly-point command handler `0x19AF0` moves the decoded tile into the variant's flag and
  restores the carrier's, so setting a Ranger flag never moves the Archer's and vice versa. At
  recruitment the existing `0xBED20` selector detour swaps the variant's flag into the carrier's
  slot for that one call (no flag = the Barracks training grounds, like a native row), and the
  variant keeps its own formation counter (`0x379F5FC` block) across the whole Archer
  (`0x13F540`) or Knight (`0x1493E0`, new detour) state-machine step. A detour on the flag
  renderer `0xB8790` draws the variant's flag the way native draws its seven (same flag sprite;
  the Ranger's carries the Archer badge, the Hobilar's the Knight badge) while the Barracks
  panel is open. Dropping a flag on the player's own Barracks clears it, as native does.
- Every hook is auxiliary and degrades on failure: `VARIANT_RALLY active` or `VARIANT_RALLY
  degraded` in the log; degraded = the pre-0.8.30 shared carrier flag, recruitment untouched.
  Singleplayer only. Offline `runtime-tests` cover the store (isolation, save/load, clear,
  malformed input). No headless assertion sets a flag (there is no fixture for a map click).
- Follow-up (not in this build): a badge of the unit's own on the flag; native has no Ranger or
  Hobilar badge sprite, so the flag shows the carrier's.

## 0.8.29 - AUDIO-03 fix: voices no longer go silent

- Root cause, from the author's 0.8.24 log (`RANGER_VOICE_ANOMALY stage=clip-unusable ... cache=hit
  samples=0 ch=0`): after a Ranger or Hobilar line plays, the game's audio manager empties that
  AudioClip. The voice pack cached and re-served the emptied clip, so every later use of that line
  was silent, and with enough lines used the unit went quiet for the rest of the session.
- The voice pack now reuses a cached clip only while it still has samples, and rebuilds an emptied
  one (`cache=rebuilt-emptied` in the diagnostics). Applies to Ranger and Hobilar speech and to
  both hire lines. All AUDIO-03 diagnostics stay.

## 0.8.28 - UNIT-05q Hobilar hire line

- The Hobilar's recruit voice line is now `Cavalry_S5.wav`, chosen by the author by ear from the
  52 SH2 cavalry clips (was `Cavalry_S1.wav`, picked by event type). `[Hobilar] RecruitVoiceClip`
  still overrides it. The FX_BUILD_UNIT tic is unchanged.

## Unreleased

- Offline art candidate, no build, nothing installed: `ART-14` (bow) and `ART-13` (quiver and
  sheathed sword) baked as `output/candidates/ranger-bowdraw-01/`. The stave is thicker (2.91 -> 4.22 px)
  and brighter at the same length. It bends less at rest (18.1 -> 13.7 deg) and more at full draw
  (31.5 -> 52.7 deg). The 17 native attack slots now carry 14 distinct draw poses instead of 9,
  with 7 in the string pull instead of 2. The back quiver is 15% larger and brighter, and the hilt
  and scabbard are brighter. Both validators pass. The review sheet is at `review/bow-draw-gear-review.png`.
  New scripts: `measure-draw-motion.py`, `build-draw-pacing-plan.py`,
  `probe-quiver-clipping.py`, `render-part-masks.py`, `make-bow-draw-review.py`, and the module
  `ranger_gear_readability.py`. `render-balanced.ps1` gains the matching switches and refuses to
  render while the game runs.
- Offline, nothing installed: `ART-15` lighting. The light measured in native DE sprites comes from
  the screen's upper-left at about 135°. The installed Ranger measures 93°. Candidate rig
  `native-v7` measures 132.6° at the same brightness. `ranger-bowdraw-light-01` is ART-13/14 plus
  this light; both validators pass. Findings are in `LIGHTING.md`, and the sheet is at
  `review/lighting-review.png`.
- Offline, nothing installed: `ranger-bowdraw-light-02` has the same light as -01. Bow depth is now
  x1.445 against width x1.70 (ART-14 revision: limbs were too thick along the draw axis). The
  sheathed sword is centred on the scabbard tube with the guard seated in the mouth (ART-16),
  cutting visible blade from 529 to 17 px over 272 sampled poses. Bake finished after a resume; both validators pass; sheet `review/bow-sword-review.png`.
- Docs only, no build: `LEGAL-01` opened. Firefly's published asset policy located and quoted in
  `FIREFLY_PERMISSION.md`; permission request sent to pr@fireflyworlds.com 2026-09-22. Public
  release is gated on their written answer. ASSETS.md corrected to point at the policy.
- Next: ART-03 (arrow-death animation) is blocked on one frame trace of a native Archer dying to an
  arrow - the donor clip is ready, but the arrow-death native index block is unknown and guessing
  indices is banned. ART-04 (ground blood) turned out to be a drawing job, not code. Then the
  remaining selection-bar naming (HUD-01/02), the shared rally point (RALLY-01), the recruit tic
  (AUDIO-02), and AI integration (AI-02/03/04).

## 0.8.27 - 2026-09-23 - Hobilar: 30 arrows, 8 bolts; Arabian/Horse Archer arrows covered (BAL-03)

- `[Hobilar] IncomingArrowDamage` 400 -> **534** (30 Archer arrows; Ranger 801, 20 arrows) and
  `IncomingBoltDamage` 8000 -> **2000** (8 bolts; Maceman and Arabian Swordsman die to 3).
- The arrow override now applies to every shot from an Archer, Arabian Archer or Horse Archer
  whatever its native projectile type (their shared fire helper `0x1883B0` passes a computed
  type not resolved from source); `HOBILAR_PROJECTILE_TYPE` logs each shooter/type pair once.
- Zero warnings; not installed; not headless-tested.

## 0.8.26 - 2026-09-23 - Hobilar projectile resistances and Ranger interactions (BAL-03)

- Hobilar projectile damage taken is now set per type (`[Hobilar] IncomingArrowDamage` 400,
  `IncomingBoltDamage` 8000, `IncomingSlingDamage` 300, `IncomingJavelinDamage` 400, native table
  scale), replacing `IncomingMissileAs/Multiplier`. Arrows: below Maceman 1000, a little above
  Arabian Swordsman 300 (40 arrows to kill). Bolts equal the Arabian Swordsman's 8000; note this
  is weaker than the Maceman's 5000, which the request also asked to beat.
- Ranger arrows no longer give Hobilars the heavy-armour 2.0x (`[Balance] HeavyArmourExcludesHobilar`,
  default true): 600 per arrow, 27 to kill (20 with the bonus).
- New `[Hobilar] IncomingMeleeMultiplierFromRanger` 0.83: the Hobilar narrowly beats the Ranger in
  melee under each pending BAL-02 option (A/B/C, ratio 1.10-1.12, its closest ranged matchup); the
  Ranger still wins at 0.8.18 values and at plain 3.1x HP.
- Gold cost suggestion (30) recorded in `HOBILAR_STATS.md`; 15 unchanged. Zero warnings; not
  installed; not headless-tested.

## 0.8.25 - 2026-09-23 - Hobilar combat balance and 20% speed (BAL-03)

Hobilar only, by exact global ID; ordinary Knights unchanged; singleplayer only. Cost unchanged
(15 gold + spear + leather). Numbers and the duel table: `HOBILAR_STATS.md`.

- HP **80% of a Knight** (16,000), once per Hobilar, wounds preserved, saved.
- Melee dealt: the Knight's live row (80 vs light units, 50 vs Swordsman/Knight), x1.75 against
  the Arabian Swordsman. Melee taken: as a Camel Lancer x1.25 instead of Knight armour.
- Arrows/bolts/sling/javelins taken: as a Horse Archer x0.6 (arrow 750: 22 arrows to kill versus
  Horse Archer 8, Knight 134). Fire/siege stay Knight-native.
- Speed default **120%** of a Knight (was 112); a cfg still at 112 is migrated. Knight and Horse
  Archer are both tier 1 with FSM run bonus 2 (0.75 steps/update), so the Hobilar's 0.90 is 20%
  faster than both.
- Duel (equal-cadence assumption): wins easily vs Archer/Arabian Archer/Horse Archer, narrowly vs
  Camel Lancer, clearly vs Heavy Camel; loses closely to Maceman and Arabian Swordsman, easily to
  Swordsman and Knight.
- New `[Hobilar]` keys: `HealthPercentOfKnight`, `MeleeDamageMultiplier`, `MeleeDefenderMultipliers`,
  `IncomingMeleeAs`, `IncomingMeleeMultiplier`, `IncomingMissileAs`, `IncomingMissileMultiplier`.
- Built with zero warnings; offline runtime tests pass. Not installed; not headless-tested.

## 0.8.24 - 2026-09-23 - Ranger/Hobilar group clicks select and deselect like native (GUI-13)

User: "when I click the Select/Deselect Rangers it doesn't select them like it does for spearmen.
Clicking should select them, Right-Clicking should deselect." Same for the Hobilar. Built only;
not installed (the game was running).

- Native group buttons: `LeftClickSelectedTroopCommand` -> `TroopsLeftClickCommand` ->
  `EditorDirector.removeSelectedChimpTypes(type, 0)` = `Troops_DeSelectExceptType`; right-click
  -> mode 1 = `Troops_DeSelectType`. Both skip while `Director.instance.Paused`.
- Cause: our variant buttons (and the Archer/Knight group while a variant is selected) called
  `EngineInterface.TroopSelectionChanged(keptIds)`, assuming it narrows the selection. It
  **deselects** the IDs it is given. Installed CrusaderDE.dll (FBCB9319): `DLL_TroopSelectionChanged`
  (RVA 0x87B20) -> 0x19A7E0 sets a bitset of the given alive, owned, selected IDs and queues message
  0x6C; the message table (RVA 0x2C7A30) maps 0x6C to 0x10A50 -> 0x19A700, which clears the
  selection of every unit in the bitset. So left-click removed the Rangers and right-click kept only
  them.
- Fix: new `VariantSelectionPolicy.IdsToDeselect` passes the complement, every selected ID not kept.
  Left-click keeps exactly the variant's IDs, right-click drops exactly them; the Archer/Knight group
  keeps or drops only ordinary Archers/Knights. Keeping nothing still uses native deselect-by-type.
  Native groups with no variant selected are untouched.
- Offline test `runtime-tests` covers all four clicks. No headless in-game assertion: the fixture
  cannot establish a native selection (`runtime-research/SELECTED_UNIT_PORTRAIT_AUDIT.md`).

## 0.8.23 - 2026-09-23 - Hobilar SH2 voice, recruit tic and hire line (UNIT-05d, UNIT-05q)

User: "There's no sound effect when recruited, they should play a voice wav and the tick sound for
recruiting like Rangers. They also need their native Stronghold 2 voice." Built only; not installed
(the lead installs combined builds while the game is closed).

- **UNIT-05q recruit sound.** `NativeHobilarRecruitment` now raises `RecruitmentCompleted` once per
  batch, like the Ranger's. It plays the native `FX_BUILD_UNIT` tic and one hire line on speech
  channel 2 with `force:false`. It uses the Ranger's 1.25 s debounce, tracked per variant. The hire
  line is `[Hobilar] RecruitVoiceClip`, default `Cavalry_S1.wav`. SH2 has no recruit event and no
  speech subtitles (`fx/sh2_speech.csv` names files only; `i18n/en-us.xml` has no speech text),
  so the line was picked from the SELECT family. It was not auditioned. Log markers:
  `HOBILAR_HIRE_VOICE` and `RANGER_RECRUIT_TIC`.
- **UNIT-05d SH2 voice.** The SH2 install has `fx/sh2_speech.csv` lines 458-480: 23
  `FXT_CAVALRY_*` events naming 52 clips, the same 52 `fx/military speech/Cavalry_*.mp3` files.
  `scripts/extract-hobilar-audio.py` decodes them with FMOD in NOSOUND mode, with no playback, and
  writes `output/hobilar-audio/manifest.json`. The 52 clips come to 90.0 s. Next,
  `build-voice-pack.py --glob` packs `HobilarVoices.dat` in the same RNGRVOX1 container. Both stay
  out of git.
- **Knight -> SH2 map** (`VariantVoiceTable.HobilarKnightEvents`, closed). CrusaderDE.dll names six
  Knight families. The mapping: `S` -> `FXT_CAVALRY_SELECT` (10), `M` -> `MOVE` (10), `ATKS` ->
  `ATTACK_STRONGER` (4), `ATKW` -> `ATTACK_WEAKER` (4), `DISBAND` -> `DISBAND` (1), `MOAT` ->
  `DIG_MOAT` (3). Any other Knight event keeps the native Knight line. The remaining 17 SH2 events
  are packed but nothing triggers them.
- **Per-variant voice registry.** The Ranger speech hooks now read a `VariantVoiceDefinition` per
  `UnitVariant`, not Ranger constants. The Ranger bank is required and unchanged: same clips, ATKH
  alias, markers, loose fallback, messages and counters. The Hobilar bank is optional. If its pack
  is missing, it logs an error and the Hobilar keeps the Knight voice. It uses separate `hobilar:`
  and `hobilarpack://` markers.
- **Speaker per carrier (AUDIO-03 unchanged, still open).** `SelectedSpeaker` scans the carrier that
  native is speaking as: Archer for the Ranger, Knight for the Hobilar. So in a mixed selection a
  Knight line can only become a Hobilar line, and an Archer line only a Ranger line. The
  `RANGER_VOICE_*` diagnostics now cover Knight decisions too. They add `carrier=knight` with the
  reasons `hobilar`, `speaker-not-hobilar` and `no-selected-local-knight`, and the counters
  `knightSpeech`, `knightQueued`, `hobilarSelect` and `hobilar.*`. Archer lines are unchanged. This
  does not fix AUDIO-03.
- Installer: with `-HobilarAtlasDirectory`, it requires `HobilarAudio\HobilarVoices.dat` (52 clips,
  hash-checked against `HobilarVoices.json`; `-HobilarAudioDirectory` overrides the folder). It
  installs the file and records its SHA-256 in `installed.json`.
- Offline: `dotnet run --project runtime-voice-tests -- output/hobilar-audio/manifest.json` PASS
  (Ranger map unchanged; each Knight family resolves to exactly its SH2 event).

## 0.8.22 - 2026-09-23 - Ranger and Hobilar troop-bar hover glows like native (GUI-12)

User: "When I mouse over the Ranger or the Hobilar on the unit selection bar, it doesn't glow
outline them like it does for native units, instead I see some weirdly dirty effect behind them."
Art only, no code change. Built only; not installed (the game was running).

- Native: `HUD_Troops.xaml` binds each `*Selected` button's `PropEx.Sprite2/Sprite3` to
  `UI-Buttons K<even>` (Archer `K024`, Knight `K028`); style `BTN_Image` just swaps four stacked
  Images (`SpriteInactive`/`SpriteMouseOver`/...) on `IsMouseOver`/`IsPressed`. No Effect or overlay:
  the glow is baked into the hover sprite, a ~4 px cream outline (core RGB ~249,235,181) outside
  the figure, with figure and plate unchanged.
- Ours: the hover sprite was our figure brightened 1.19x on `plate-hover.png`, a plate recovered
  from all 34 native hover sprites. Their glows survived that recovery as scattered cream and brown
  specks around the torso (the "dirty effect"), and our figure had no outline.
- New `scripts/build-troop-hover-glow.py` makes hover = the normal sprite + the glow profile fitted
  from seven native normal/hover pairs, drawn only outside the figure silhouette, with the plate
  residue inpainted in the hover sprite. Figure and team pixels are untouched: the red Ranger stays
  byte-identical to the approved art, and other team colours tint only the team regions, never the
  glow. Replaced: `ranger-troop-hover.png`, `ranger-troop-hover-neutral.png`,
  `hobilar-troop-hover-neutral.png`, `hobilar-troop-hover-mask.png` (R selection = the normal's, alpha
  = the new hover's, as `HobilarTeamIconComposer` requires). Normal sprites unchanged.
- Review: `output/gui12-hover-glow/GUI-12-before-after.png` (native pairs; Ranger and Hobilar
  normal / old hover / new hover / new hover blue) and `GUI-12-crops-old-new.png`.

## 0.8.21 - 2026-09-23 - Random Hobilar horse coat and pennant, chosen once per unit (UNIT-05m, UNIT-05p)

User: "Like the Arabian Horse Archer, he needs to have random horse colors when spawned. ...
make it 60/40 whether each of these variants has a pennant or not." Confirmed odds: 60% pennant,
each coat 25%, independent. Built only; not installed. **Nothing visible changes yet**: no
variant atlases exist until the 8-variant bake on the approved UNIT-05l pose, and without them
every Hobilar keeps using the single installed atlas.

- Each new Hobilar (Barracks recruit or editor placement) rolls a coat (brown, grey, white,
  black: the four `ART-HOB-004` textures with black tails) and pennant yes/no once, when its
  exact global ID is tagged. Config `[Hobilar] CoatWeights` = `25,25,25,25` and
  `[Hobilar] PennantChance` = `0.6`. Ordinary Knights never get a roll.
- The choice is saved in the mod save data: identity format **v4** adds one byte per unit
  (bits 0-1 coat, bit 2 pennant). v1-v3 saves still load; a Hobilar from an older save gets a
  deterministic per-global-ID choice, so reloading that save shows the same horse. Rolling back
  to 0.8.20 or earlier cannot read a v4 save's identities.
- The sprite route looks for `HobilarAtlas/variants/` (`atlas.json`, `mask-pennant.png`,
  `mask-plain.png`, `<coat>-<pennant|plain>.png`) and loads each colour atlas only when the first
  Hobilar with that look appears, non-readable to save memory. Missing or invalid variant files
  fall back to the base atlas, with one log line.
- Native reference (read-only disassembly of the installed CrusaderDE.dll): the Horse Archer
  (chimp 74, update RVA `0x16E440`) sets `unit+0x0C` to `slot & 7` every tick
  (`0x16E4EE`-`0x16E506`), which `GetGMMaterial` turns into a `knightColours` tint for GM 199.
  Native Knights have no coat variation. The Hobilar keeps the "one fixed coat per unit" rule but
  keys it to the global ID, because slots are recycled and the odds are the user's.
- Offline: `runtime-tests` pass (roll-once, v4 round trip, legacy stability, 60%/25% over
  200,000 rolls); build 0 warnings. Bake tools: `scripts/hobilar_variants.py`,
  `scripts/render-hobilar-variant-preview.py`, `scripts/pack-hobilar-variant-atlases.py`.

## 0.8.20 - 2026-09-23 - Hobilar moves 12% faster than a Knight (UNIT-05o)

User: "Let's make his speed bonus from being mounted more than the knight if we can, just a bit
faster." Supersedes UNIT-05f's "Knight movement speed". Built only; not installed (the game was
running).

- From the installed DLL: a unit steps when its clock passes active speed (+9A2) + run bonus
  (+916) + path delay (+74C) (unit loop `0x182B00`), and each attempt advances +916 + 1 sub-tile
  steps (`0x1855A0`). The Knight's mounted speed is not only its tier-1 table value: its FSM
  `0x1493E0` writes run bonus **2** at `0x1496BA` (Archer: 1 at `0x13FD0A`), so a Knight moves
  3 steps per 4 updates. Tier 0 would be 3 per 3, **+33%**, too coarse.
- New `HobilarSpeedRuntime`: for exact Hobilar IDs only, it shortens the active-speed delay +9A2
  by one update on a share of steps (credit = interval x (1 - 100/percent)); native `0x19B260`
  restores +9A2 after every step. Default `[Hobilar] SpeedPercentOfKnight = 112`: on flat ground
  3 steps per 3.57 updates on average, **1.12x a Knight**. Range 100-133. Ordinary Knights, the
  Knight type tables and the run bonus are untouched; singleplayer only. `HOBILAR_SPEED` log lines
  report measured native/observed update ratio.

## 0.8.19 - 2026-09-23 - Native name/cost hover popup for the Ranger and Hobilar cards (GUI-11)

User: "The cost and name doesn't popup in the GUI like it does for other units, same for the
hobilar." Built only; not installed (the game was running).

- Hovering the Ranger or Hobilar Barracks card now shows DE's own hover popup: the name box
  (`HUD_Buildings.RefTroopNameText`, XAML `TroopNameText`) and the cost box
  (`RefTroopCostsText`, XAML `TroopCostsText`: "Cost:" + gold + gold icon). Same TextBlocks
  and bound properties native `MainViewModel.setCreateTroopText` writes (`TroopNameCostText`,
  `TroopCostText`, `TroopNameCostText2`), so the style is native by construction.
- Gold is the purchase's own value, re-read every frame: `RangerBalancePolicy.GoldCost` for the
  Ranger, the `[Hobilar] RecruitGoldCost` config delegate for the Hobilar. The small second
  line (native's Shift/Ctrl hint line) lists the goods from the same tables the purchase pays:
  Ranger bow + sword + 1 peasant, Hobilar spear + leather armour + 1 peasant, no horse.
- Leaving the card hides both boxes. The headless Ranger hover stage now also requires the popup
  and its configured gold (not yet run).

## 0.8.18 - 2026-09-23 - Ranger balance: 40 gold, 2.5x HP, 1.5x/2x arrows, SC2-level durability (BAL-02)

Author's words: 40 gold; arrows "1.5x the archers damage", "2x the Archers damage" against heavy
armour such as Arabian Swordsmen, Knights and Swordsmen; "2.5x the archer's health"; and "at a
minimum make it as durable and strong as it is in Stronghold Crusader 2".

- Gold 24 -> **40**; HP multiplier 1.5x -> **2.5x** of the unit's own maximum at first balance
  application (Archer 10,000 -> 25,000 vanilla). Wounds are preserved and each saved balance record
  still applies once, so Rangers already balanced in a save keep their recorded HP. Neither value
  is a `RangerPrototype.cfg` key: the live cfg only has `[Balance] Speed`, `[Hobilar]` and
  `[Visual]` keys, so nothing needed migrating.
- Outgoing arrows (new `RangerRangedDamageRuntime`): an arrow counts as a Ranger's only when native
  `c_game_projectile_spawn` (RVA `0x9B2B0`) filled that projectile slot for an exact Ranger; the slot
  id is native's return value (`0x9BA14`) and every reuse replaces or clears the record, so ordinary
  Archers are untouched. The factor is applied in SE `OnUnitTakeProjectileDamageEx` Pre (context site
  `0x19307E`), where native already holds its final per-hit damage (arrow table `0x322990`, owner
  modifier `0x180560`). **1.5x**, or **2.0x** against `HeavyArmourTypes` (default Swordsman, Knight,
  Arabian Swordsman). Tweaker's ranged multiplier multiplies the same value once; the products
  commute.
- Incoming: an exact Ranger now takes **0.70x** the projectile damage and **0.35x** the default
  melee damage an Archer would (SC2: 0.75x and 0.375x). Fire keeps the Archer's native value.
  Explicit positive scripted melee stays explicit.
- New `[Balance]` keys: `ArrowDamageMultiplier` 1.5, `ArrowHeavyArmourMultiplier` 2.0,
  `HeavyArmourTypes`, `IncomingMissileMultiplier` 0.70, `IncomingMeleeMultiplier` 0.35. Tweaker's
  schema-1 modded-unit registry rejects unknown keys, so these have no bridge key; the bridge's
  provider defaults are now 40 gold / 2.5x.
- Singleplayer only, like the other balance paths. Built with zero warnings; offline runtime
  tests pass. **Not installed and not headless-tested**: no headless fixture fires a Ranger arrow,
  so the arrow and incoming paths are untested until the author plays.

## 0.8.17 - 2026-09-23 - Stable-free Hobilar: 15 gold + spear + leather (UNIT-05f cost only)

The Hobilar no longer needs a Stable or a horse. It recruits mounted for **15 gold, one spear
and one leather armour**; the Barracks card and hover now show only those two goods. Ordinary
Knights keep their own live cost table and Stables horse exactly as before.

- Why the user could not recruit (0.8.14; from source, as that build logged nothing for a disabled
  card): the Hobilar goods carried `_SE_REQUIRE_HORSE` (-1) in
  slot four, so native purchase RVA `0x190CA0` refused with reason 2 whenever the player had no
  unused Stables horse (`FUN_1800ccf30` recount, `DAT_18379d022[player] < 1`). The card then showed
  "Currently unavailable" and wrote nothing to the log. Slot four is now `STORED_NULL`, which also
  skips the stable-slot link `FUN_1800d4040` (RVA `0xD4040`).
- Gold: new cfg key `[Hobilar] RecruitGoldCost` (default 15). The old `GoldCost = 30` key already
  in `RangerPrototype.cfg` is no longer read.
- New `HobilarStableLinkGuard`: CrusaderDETweaker's StableTracking links any Knight carrier to a
  free Stables slot after recruitment or spawn. For Hobilars bought or placed in this session the
  guard removes that link with SE `UnlinkStablesUnitIdLink` (slot IDs and the unit's link fields
  only; the stable's horse counts are untouched, as Tweaker never changed them). Native death
  (RVA `0x16E440`/`0x17A590`) touches a stable only through that link, so a Hobilar's death can
  no longer take a horse from a Stable. Hobilars bought with 0.8.12-0.8.14 keep their real
  horse link and native cleanup.
- A disabled Hobilar card now logs the native refusal once per reason
  (`Hobilar recruit query refused by native purchase: reason=...`).
- Headless `-HobilarRecruitment` is now the stable-free fixture (scope
  `hobilar-stable-free-recruitment`): no Stable on the map, asserts 15 gold + 1 spear + 1 leather
  charged, unused horses unchanged and no stable link through Knight transformation.
- HP and melee changes from UNIT-05f are not in this build. Built with zero warnings; offline
  runtime and UI tests pass. Not installed because the game was running.

## 0.8.16 - 2026-09-23 - Speech-channel stuck watchdog (AUDIO-03)

No behaviour change, and no fix: the silent path could not be proven from source. Native unit
speech only starts a new line while both of the game's speech channels are idle (GenerateSpeech
`3BC0` at `4033-405B`, busy flags refreshed each tick by `DLL_RunTick` `86680` from
`MyAudioManager.isSpeechPlaying`). A channel that stays "busy" without playing would therefore
silence every unit until restart, which matches the persistent silence the user saw after a mixed
selection. New `RANGER_VOICE_CHANNEL_STUCK` and `RANGER_VOICE_SPEECH_PAUSED` warnings report that
state with the channel's mode, clip and pause flag, plus the ring dump. All 0.8.15 diagnostics
stay. Built with zero warnings; not installed because the game was running.

## 0.8.15 - 2026-09-23 - Ranger voice diagnostics (AUDIO-03)

No behaviour change. The Ranger voice went silent partway through a map-editor session and the
log could not say why, because every per-line voice message was Debug level. Each stage is now
recorded in a bounded ring buffer and followed to the end: native speech decision (speaker, owner,
local player, editor context), capture, consumption, the in-memory clip load (cache state,
samples, length, load state, peak), and whether MyAudioManager's speech channel is actually
playing that clip. An event that stops short logs one `RANGER_VOICE_ANOMALY` line with the
channel state, and the first few also dump the ring. Normal play adds only a few first-seen
`RANGER_VOICE_DECISION`/`RANGER_VOICE_OK` lines, `RANGER_VOICE_CONTEXT` on change and a
`RANGER_VOICE_STATS` line at most once a minute. Built with zero warnings; not installed because
the game was running.

## 0.8.14 - 2026-09-23 - Attach Hobilar idle pennant to back of spear (UNIT-05a)

The pennant root moves from the spear's 12 o'clock wood edge to its actual opposite 6 o'clock
wood edge below the tip. Its approved 62° idle spear, downward hang, flutter, team mask and
PPU82 scale remain. A flag-only composition preserves every approved 0.8.13 color and mask pixel
outside the old/new pennant area in all 96 idle sources; all 1,696 non-idle aliases also remain
pixel-identical. The separate attack motion, audio, GUI, recruitment and balance do not change.
Offline validation and hidden editor `20260923-134734`/recruitment `20260923-134915`
checks passed; visible in-game QA is pending.

## 0.8.13 - 2026-09-23 - Raise Hobilar idle spear and attach its pennant (UNIT-05a)

The Hobilar holds its lance at 62° while idle. Its pennant's two-sided cloth root is attached
along the wooden shaft below the spearhead, with the loose cloth bent downward while retaining
the donor's frame-by-frame flutter. Only the 96 unique idle poses changed; 384 idle aliases were
rebuilt at the accepted PPU82 scale, and all 1,696 non-idle aliases retain identical decoded
pixels, masks and pivots. The other actions, Ranger art, GUI, audio, recruitment and balance are
unchanged. Offline atlas validation passed; visible in-game QA is pending.

## 0.8.12 - 2026-09-23 - Prove Hobilar editor placement and map persistence (UNIT-05c)

Installed as a dev GuiOnly build. The hidden `-HobilarEditor` fixture runs the editor identity and
save/load route independently of the Ranger combat-audio fixture; `-Editor` retains its full Ranger
regression. Run `20260923-041302` **passed**: the Units-only Ranger + Hobilar popup armed the typed
Knight ghost, placed a Hobilar beside an ordinary Knight, bound the private Hobilar sprite, and
preserved both distinct global identities after native map save/reload. The ordinary Barracks stayed
untagged, and Ranger/ordinary sprite and owner-palette isolation passed. This build changes no
production art, purchase logic, or combat rules; the user's visible sprite/animation verdict is
still pending. The 0.8.7 native-horse purchase and 0.8.8 Ranger combat-editor passes remain the
separate baseline evidence.

## 0.8.11 - 2026-09-23 - Isolate mounted editor controls after Ranger combat (UNIT-05c)

Installed as a dev GuiOnly build. The editor fixture keeps the original Ranger/Archer map through
its combat-audio check, then places Hobilar and an ordinary Knight before saving and reloading.
Hidden `20260923-040607` again timed out in the Ranger combat-audio subtest **before either
mounted control was added**, so it does not test Hobilar persistence. The separate 0.8.8 editor
run remains the passing Ranger combat baseline; no production unit, art or recruitment route changed.

## 0.8.10 - 2026-09-23 - Bound editor renderer readiness (UNIT-05c)

Installed as a dev GuiOnly build. The headless editor fixture retries only the known initial
renderer-binding delay for up to 20 seconds and allows the full suite 180 seconds. Hidden run
`20260923-040018` placed a typed Hobilar and an ordinary Knight with distinct global IDs and
applied the private Hobilar sprite, then the separate Ranger combat-audio subtest timed out
before map reload. No production unit, art or recruitment logic changed.

## 0.8.9 - 2026-09-23 - Add mounted editor identity controls (UNIT-05c)

Installed as a dev GuiOnly build. The headless editor fixture places a Hobilar and ordinary
Knight alongside its Ranger and Archer controls and includes their IDs in the save/reload check.
Hidden `20260923-035350` confirmed distinct Hobilar/Knight IDs and the private sprite but hit
the former 90-second runner limit; `20260923-035549` found a renderer-readiness race before the
combat/reload stage. Those runs do not prove persistence. Production logic and art were unchanged.

## 0.8.8 - 2026-09-23 - Two-card editor headless QA (EDITOR-01, UNIT-05c)

Installed as a dev GuiOnly build. The editor fixture now expects the actual Ranger + Hobilar
Units-tab popup, checks both cards and the typed Hobilar Knight ghost, and confirms that leaving
Units or selecting an ordinary Knight clears the custom placement scope. Hidden run
`20260923-034631` **passed** in a fresh and reloaded editor; the existing Ranger placement,
identity/save-load, palette and combat-audio checks passed too. This fixture does not place a
Hobilar or inspect rendered ghost pixels, so those and the visible GUI still need the user's QA.
The approved Ranger/Hobilar art and production recruitment route are unchanged from 0.8.7.

## 0.8.7 - 2026-09-23 - Keep batch Knight permission through map refresh (UNIT-05c)

Installed as a dev GuiOnly build. The headless-only fixture now scopes Knight permission on each
managed play-state refresh, then restores the original bytes and removes its hook on completion.
The `20260923-033459` hidden audit passed: a real Stables horse and a ready peasant supported one
ordinary-Barracks purchase; the receipt recorded 30/30 gold, 1/1 spear, 1/1 leather armour,
unused horses 1→0, exact typed global-ID identity, Knight transformation, the bidirectional stable
link, and private Hobilar art after transformation. The fixture restored all 580 scoped permission
snapshots. Ranger/Hobilar art and ordinary Knight recruitment logic are unchanged. Save/load,
ordinary Knight live isolation, editor placement, and visible art/motion still await QA.

## 0.8.6 - 2026-09-23 - Headless Hobilar fixture permission (UNIT-05c)

Installed as a dev GuiOnly build. The isolated freebuild fixture temporarily enables Knight
permission and reports all recruitment gates if a native purchase cannot start. The
`20260923-032137` hidden run found that the test map replaces its managed play state after setup,
resetting permission to zero before the horse arrived. Its one horse, ten peasants, gold, spear and
leather were present; no purchase was requested. This build makes no changes to the Ranger or
Hobilar art and is not a successful recruitment proof or visible in-game acceptance.

## 0.8.5 - 2026-09-23 - Dev Hobilar visual and recruitment candidate (UNIT-05a/b/c)

Installed on `dev` as a GuiOnly user-QA candidate, not a public release. The validated v2 Knight
atlas contains all 2,080 native names from 944 direct SH2 donor poses; the twelve neutral/mask
Hobilar GUI images are installed. Live art, animation timing and gameplay still need the user's
in-game verdict.

- Typed `sh2:hobilar` identity selects a private Knight file-44 sprite route while ordinary Knights
  keep their own art. The existing fourteen-slot Barracks can show a live Hobilar card, and the editor
  Units popup can place one through a typed Knight route. Owner-aware neutral/mask portraits are staged
  for Barracks, editor, selected-unit detail and selection bar. All twelve UI PNGs are present in source;
  their appearance in game is unverified.
- The recruitment route uses one spear, one leather armour, one stable horse and a
  **provisional 30 gold**. Its exact-global-ID receipt and horse-link fixture are wired in source.
  The `20260923-030506` hidden run stopped before the native query because this test map did not
  allow Knights; no purchase was requested. The Hobilar still inherits Knight
  combat health, damage, armour and speed; tune those by exact identity after visual/recruitment QA.
- Offline art/target validation and strict atlas packing pass. The exact render recipe is in
  `HOBILAR_KNIGHT_TARGET_RENDER.md`. AI hiring, mount/dismount and final balance are later work.

## 0.8.4 - 2026-09-23 - GUI-10: Ranger portraits take the player's team colour

The author: "make sure the icon changes color in the editor and in the barracks where red is, there
must be the team color."

- **How native does it:** portraits are never tinted at runtime. The game ships eight pre-painted copies
  of each UI portrait and `MainViewModel.UpdateUITroopSprites(colour, arabic)` re-points ~200 bindings
  whenever the player's colour is set - skirmish start, save load, multiplayer, and the editor's player
  switch. The Ranger's portraits were plain files loaded once, so they stayed red.
- **What this does:** hooks that same method, so every path native covers is covered, and tints the
  Ranger's portraits with the game's **own world-sprite team colour** read from the Archer body material
  - the exact colour on his tunic in the field - using the world sprite's formula
  `pixel = neutral x ((1 - m) + m x teamColour)`. **Red players get the author's approved original file,
  byte for byte.** Covers the Barracks card and its hover, the Barracks detail portrait, the editor
  placement button, the single-unit detail panel, and the troop-bar shield.
- **The art is the author's and is not replaced.** The Barracks icon is `ranger-ai15`, an image-gen edit
  of the author's own portrait. A first attempt rebuilt it from a fresh render; that would have swapped
  the author's picture for a different one, and was abandoned before install. Instead the team mask is
  taken from the icon's **own red**: its saturated pixels form two clean hue clusters - team red near
  -3 deg and the bow wood, boots and skin at 20-25 deg, with a 67-pixel valley between - so the mask
  takes the cross and sleeves and leaves browns, the white tabard, steel and skin alone. The detail
  portrait has a pinker red (peak near -12 deg) and gets its own measured window.
- The troop-bar shield placement was reproduced and proven byte-exact against the installed shields
  before any shield mask was written.
- Headless: the editor gate now switches the colour to Blue through the game's own method, requires the
  card, hover and editor button to receive new tinted images, then restores Red.

## 0.8.3 - 2026-09-22 - Headless harness: recruitment budget starts after the game loads

Test harness only; no gameplay change. Under SE 2.8.0 the recruitment gate failed - and so did native
control, which installs **none** of the mod's hooks, so the cause was not the mod. Both runs show the
same native rate (`nativeHz=85`); what changed is that the test's single 180s budget was armed in its
constructor, before the ~46s stock-sprite load, which now consumed a quarter of it. The budget is now
armed at stage 0 once stock sprites are ready; the load keeps its own 600s hang limit.

## 0.8.2 - 2026-09-22 - Ranger speed 2: one below the fastest real tier

BAL-01, settled by the logged table rather than by recollection. `RANGER_SPEED_TABLE` (headless
`20260922-224713`) shows the game's own 0-6 scale, lower is faster:

| speed | units |
|---|---|
| 0 | none - only `CHIMP_NUM_TYPES`, an enum sentinel |
| 1 | Archer, Spearman, Maceman, Knight, Ladderman, Engineer, peasants, most Arab/Bedouin troops |
| 2 | Crossbowman, Pikeman, Monk, Lord |
| 4 | Swordsman |

The Archer is already at the fastest real tier, so the author's rule "one below the max speed" is
**2** - Crossbowman/Pikeman speed, about 67% of an Archer (0.7.0 ran him at 90%). 0.8.0/0.8.1 had 1,
on the earlier assumption that 0 was a real tier. Exposed in `BepInEx/config/RangerPrototype.cfg` as
`[Balance] Speed`, so it is one number to change if "Archer speed" (1) was meant.

## 0.8.1 - 2026-09-22 - Ported to SHCDE-SE 2.8.0

The author upgraded SHCDE-SE 1.44 -> 2.8.0 deliberately ("We must always be on the latest version!");
the old 1.44 pin in `CLAUDE.md` is retracted. Four API changes, no behaviour change:

- `NativePointer<>` moved from Zhuqiaomon to `RedBird.Core.Memory` (SE's new hooking library); the
  project now references `RedBird.Core.dll`.
- `CrusaderLibrary.LibraryLoaded` now passes a `CrusaderLibraryLoadContext`. Its `Memory` is still the
  load-time snapshot of CrusaderDE.dll, so every hook fingerprint checks against the same bytes.
- `GameUnit.r_AttackTargetFacing` is gone; the frame-trace diagnostic column now records
  `r_MovementDirection` and is renamed to say so.
- `GameBuilding.r_TilePositionXEnd/YEnd` are gone; the editor test's tile search uses a bounded window
  checked against the native tile map, which is exact.

Headless harness: the stock-sprite wait was 45s. Under 2.8.0 the batch-mode stock load measured
**45.7s** - just past the limit, so healthy runs failed twice. (An earlier note here claimed it ran ten
times slower, read off the loader's progress figure of 13% at 45s; that figure is not linear - the load
finished moments later - so the claim was wrong and is withdrawn.) The limit is now 600s, still a hang
detector, and the real load time is logged as `RANGER_STOCK_SPRITES_READY`. Editor gate PASS
`20260922-224713`.

## 0.8.0 - 2026-09-22 - Rangers stop being Archers: own selection group, double-click, speed, recruit tic

The author's 0.7.0 verdict was "Perfect", and the ask was the non-render features for a feature-complete
Ranger - above all the places where the game still treats Rangers as Archers. It is also the first build
on the unit framework (`UNIT_FRAMEWORK.md`): the new surfaces read a variant registry instead of naming
the Ranger or the Archer, so the Hobilar gets them by registering.

- **HUD-01/02, the selection bar.** Rangers are now their own group, with their own shield portrait,
  count, tooltip ("Select/Deselect Rangers") and clicks. Cause, traced in the installed build: the bar
  is laid out from one count per chimp type and a Ranger's type is the Archer's; the tooltip is one
  fixed localised string per button, not composed from a name; and a group click deselects by type.
  The bar is re-laid out after native with each variant straight after its carrier, using native's own
  helpers and paging rule. Group clicks select by unit ID while a variant is present; native otherwise.
  The tooltip reuses native's own Archer line with the plural swapped, so it reads like its neighbours.
- **HUD-01, double-click.** Double-clicking a Ranger now selects only Rangers, and an Archer only
  Archers. Native's select-all-of-type reads a list of on-screen unit IDs that managed code builds; its
  on-screen flag has exactly one reader, so the original is handed a copy with the other variant's
  same-carrier units removed. No native detour.
- **AUDIO-02, the recruit tic.** Every native unit plays `FX_BUILD_UNIT` (181, `fx\metpush15`) when
  hired, from the MakeTroop handler the Ranger's direct native purchase bypasses. Now raised on the
  recruitment event, through the game's UI sound path so it respects the "UI sounds" setting.
- **BAL-01, speed on the game's own scale.** `Speed` replaces `MovementPercent`: 0-6, lower is faster,
  documented in the Tweaker's SE reference. Default **1** here, later corrected to 2 in 0.8.2. Applied as a signed
  per-step offset from the Archer's default, so faster-than-Archer is now expressible. Every unit's real
  default is logged once as `RANGER_SPEED_TABLE`, so "which is the fastest ground unit" is a fact in the
  log rather than a recollection. The movement code's own measurement puts the Archer at 1, which would
  make the Ranger match Archer speed where 0.7.0 ran him at 90%.
- **ART-11, feet too fast.** The gait selector hardcoded two donor strides per native gait cycle, and an
  integer was the only thing that looped cleanly with its formula. A per-unit accumulator removes that
  limit. Default **1.5** strides per cycle - legs 25% slower - and tunable in
  `BepInEx/config/RangerPrototype.cfg` (`GaitStridesPerNativeCycle`) without a rebuild. 2.0 is the old look.

Not in this build: RALLY-01 (the rally point is stored per player *per troop category*, not per
Barracks, so a Ranger-owned point needs one new native detour on the command executor), GUI-10 (team
colour on the Barracks icon needs a neutral icon plus mask), and AI integration.

## 0.7.0 - 2026-09-22 - Archer-matched team colour, the second idle, editor button portrait

The author's 0.6.0 verdict was "almost 100% perfect". This is what remained of that list.

- **ART-10, the arms read pink/salmon.** Measured against the native Archer's own tinted tunic, and
  it is **not a hue problem** - ours sat at 349.5 degrees against the Archer's 350.5, and hue is
  pinned by the palette entry anyway. Red at high value with low saturation simply *is* pink. Two
  independent causes, isolated by substituting one input for the other on the real atlas pixels:
  **Value +40.3%** came entirely from the cloth texture, **Saturation -13.0%** entirely from the
  mask. Both are fixed in one texture, so the renderer is untouched and the 64-253 cutaway gradient
  band is unaffected: linear **x(0.5043, 0.5038, 0.4670)** per channel - the lower blue term is what
  removes the cool bias, and a flat factor would have kept it - plus the team alpha driven to 0 so
  `maskR` reaches **0.987** instead of ceilinging at **0.875**. The donor alpha there averaged
  27.85/255, which was leaking 12.5% of near-white cloth into every tinted pixel.

  Result, against the Archer: base RGB **(131.8, 131.4, 130.8)** against **(131.45, 131.08, 130.70)**;
  tinted red **(105.39, 15.56, 29.85) S 85.2 V 41.3** against **(105.66, 16.53, 30.58) S 84.4 V 41.4**,
  where 0.6.0 sat at S 73.4 **V 58.5**. Confirmed palette-independent - under team blue we land
  (8.95, 75.74, 109.38) against the Archer's (10.01, 76.06, 109.03).
- **ART-08, the head-turn idle.** It is the `rest_feedback` track, sourceClip `idle_02`, on native
  indices 704-719, and it never got the ART-06 treatment. Same defect for the same reason: a true
  loop (closure 0.000002 of 8.807 arc) whose motion is lopsided, so even-time sampling gave a
  **25.7x** spread in motion per displayed frame. Motion pacing brings it to **1.57x**. Both idles
  are now checked independently by the validator, so neither can mask the other.
- **GUI-09, the editor placement button** now uses the Barracks card portrait rather than the small
  flat icon, so it carries team colour like the unit it places.

Known and not fixed here, with the reasons in `ISSUES.md`: ART-09 (both idles play a little fast -
rate, not evenness, and needs an idle equivalent of the per-unit selector the melee and gait tracks
use), ART-11 (walking feet too fast - the gait selector deliberately runs a 2x cadence against a
donor measured at exactly 1.0 stride), BAL-01 (movement should use the game's documented 0-6 scale
where lower is faster, not a percentage), GUI-10 (the Barracks icon has team red baked in because it
is a static Noesis image with no mask), and HUD-01/02 (double-click and the hover verb both treat
Rangers as Archers, because they share the carrier).

## 0.6.0 - 2026-09-22 - Braced bow, readable arrow, sheathed sword, motion-paced idle

The author's report after 0.5.0 was "almost no progress on the Ranger". Three of the fixes in that
build were aimed at the wrong thing; each is replaced here by a measurement rather than a guess, and
two defects found along the way are fixed with them.

- **ART-06, the idle twitch.** 0.5.0 evened the 15 displayed slots at 0.4s and the twitch stayed.
  The clip is not evenly paced: the arms cross in ~0.6s, **hold for ~4.7s**, then uncross, and the
  clip closes exactly on its own start (loop-closure arc 0.000001 of 19.6, so it is a true loop and
  needs no ping-pong). Even time spent eleven of fifteen slots inside the frozen hold - motion per
  displayed frame ranged **0.059 to 5.58, a 95x spread**. Slots are now spaced by arc length in
  pose space with 15% time blended back: **6 frames crossing, 3 holding, 6 uncrossing**, spread
  **2.4x**. The return leg runs back through the motion, which is what "they don't play in reverse
  when he crosses his arms" described.
- **ART-01a, the weak bow bend.** Not tuning. `MAX_BEND_DEGREES` was **40**, and a pose the solver
  cannot reach within the cap is *rejected and rendered dead flat* - so the hardest-drawn frames
  were the flat ones. Cap raised to 95, and the bow is now **braced** (string cut to 93% of the
  unstrung tip span), so every frame of every clip carries **18.1 degrees** and full draw reaches
  **69.8**. Draw poses bending: **7/8**, was 5/8. String error 0.0000.
- **ART-01b/c/d, bow and arrow readability.** Lengthening alone *flattens* the draw, because a
  longer bow takes a longer string that reaches the nock with less travel (limb 1.30 unbraced peaks
  at 51.6 against 1.12's 70.6); the brace pays it back. Limbs x1.30 length, x1.22 cross, strung span
  **212.5** against 200.2. Wood lifted to 1.92/2.05/1.74. The **arrow** gets the sword's remedy:
  its shaft is a 3-sided prism of circumradius 2.17 on a 132-unit arrow, about one pixel at render
  density, so the cross section is x2.00 (fletching x1.55) about the centreline the nock sits on,
  length untouched, same wood lift.
- **ART-07, the empty scabbard.** Reported during this build and fixed before the render, because
  baking a known defect costs an hour twice. The sword was hidden outside melee, so every walk,
  idle, run, draw and death frame showed an **empty scabbard**. There is one sword mesh, so it is
  now placed *in* the scabbard for those poses and still rides the hand in melee - which leaves the
  scabbard correctly empty during an attack. Measuring for it exposed a second defect: the blade is
  **117.5** and the donor scabbard only **107.5**. The sheath goes from x1.06/x1.12 to
  **x1.20/x1.22** (121.7), and the solver refuses to bake a blade that would not fit. Verified:
  point 115.5 deep, guard proud by 2.0, blade parallel to the scabbard axis to 1.0000, radial 4.0
  inside a 7.3 bore.
- **EDITOR-01, the Archer placement ghost.** Previously deferred as Fable-tier native RE; the RE is
  done and the fix is small. The ghost is a pooled cursor sprite painted by `GameMap` draw-record
  case 5 through the same `SetBodySprite` this plugin hooks, but with no unit id, so it never
  reached the per-unit bindings. It is matched by renderer identity now, gated on the mod's own
  Ranger placement being armed - the Ranger shares the Archer's mapper, so a mapper-only gate would
  have repainted ordinary Archers too - and handed back on every disarm path, since the cursor is
  pooled. "Walking up and to the right" is native behaviour for every unit and is left alone.
- **AUDIO-01, the stab death sound.** The victim's death sound is not chosen from the damage: the
  native switches on the **attacker's carrier type**. Archer lands in the spear case
  (`FX_DEATH_SPEAR` 118 / 153, `fx\speardth_*`), Swordsman in the sword case (119 / 154,
  `fx\swdth_*`). The carrier is swapped for exactly the span of the one native melee call and
  restored in a `finally`, re-resolving the unit and checking its global id so a recycled slot can
  never be written. Melee hit sounds become the sword's too.
- **REL-01.** `dev` is now the working branch on both remotes; `main` is the public branch and moves
  only by a release merge the author has confirmed in game. Policy in `CLAUDE.md`.


## 0.5.0 - 2026-09-22 - New world atlas: bending bow, longer and lighter, bigger sheath, fixed idle

First atlas change since the approved bake. Four things the user asked for, in one render rather
than four. Candidate `output/candidates/ranger-complete-01`; both validators pass.

- **The bow bends while drawing (ART-01).** It never did in game: the deformation existed only in
  a preview script and was never connected to the production renderer, so every atlas so far
  carried a rigid, string-less donor bow. Now `ranger_bow_flex.py` runs inside the bake. Verified
  coverage: volley poses 0/4 -> **4/4**, draw peaks **34.9 deg** then relaxes through the loose,
  carried-bow clips bend 0/16 as they must, cord length error **0.0000**.
- **The bow is longer and lighter (ART-01).** Limbs **x1.12**, cross-section left at x1.08 so it
  lengthens without fattening, plus the lighter wood that had also never reached the game.
- **The hip sheath is bigger (ART-02).** Body component 10, the Pelvis-weighted scabbard - not the
  back quiver an earlier preview enlarged - **x1.06 long, x1.12 thick**, 11 vertices moved and
  every other body vertex asserted unchanged.
- **The idle no longer stutters (ART-06).** Fixed from the live frame trace in the user's own
  sessions, which shows the native front idle is **15 frames, not 16**: sprite frames 1..15 on
  indices 689..703, with 688 never displayed. The old plan sampled 16 poses at `duration/16`, so
  only 0.375-5.625s of a 6.0s clip was ever shown and the loop wrap jumped a gap - the stutter -
  skipping the arms uncrossing. Now 15 even slots at 0.4s across the whole clip; the validator
  asserts the loop closes at 6.0s.

Two problems the pipeline caught on the way, both recorded because they cost real time:

- **A longer bow throws a longer shadow.** `death_native_d06_f18` began reaching the canvas border,
  which the finisher rightly refuses since a clipped silhouette would be baked in permanently.
  Re-rendered at 512px with the orthographic scale moved in step (732 -> 976) so pixels-per-world
  is unchanged. The finisher now reports **every** clipping frame in one pass instead of dying on
  the first.
- **The colour validator had to be taught, not bypassed.** Deliberate geometry changes make the
  projected shadow differ, and it only knew about the sword blade. It now takes
  `--allow-bow-and-sheath`, `--allow-idle-retiming` and `--allow-canvas-growth`, each with a real
  assertion: the recorded bow/sheath factors must match, shadow topology may change only by the 24
  added string triangles, idle slots must form an even loop, and a grown canvas must preserve
  pixels-per-world. A pose whose canvas grew records that its pixel comparison was skipped rather
  than pretending it was compared.

## 0.4.3 - 2026-09-22 - The hire line is the right one at last (GUI-08)

- The Ranger now says **"This war is never over."** when hired - `Ranger_S6.wav`, identified by
  the user by ear after two wrong guesses from me (`CHEER`, then the `S` family).
- **Switched from picking an event family to naming one exact clip.** SC2's Ranger bank has no
  recruit event, so there was never a family to cycle: `S` would have landed on this line only
  1 time in 10. `RangerAudioRuntime.RecruitClip` is now the filename.
- Known and inherent: `Ranger_S6` also belongs to the selection family DE uses, so the same line
  can occasionally be heard when clicking a Ranger. That is the cost of reusing a donor clip for an
  event the donor never had.

### Art candidate, not installed: longer bow (ART-01)

- `output/ranger-bow-preview-len112/` holds a candidate with limbs **12% longer** (ART-01's revised
  target) while the cross-section stays at the reviewed 1.08, so the stave lengthens without
  fattening - which is what reads as a longbow. The grip is untouched.
- `prototype_ranger_bow.py` now takes `--limb-length`, `--limb-cross` and `--suffix`, so length and
  thickness are independent and a candidate cannot overwrite another.
- Measured against the original 8% preview: rest string 193.9 -> 200.2, peak tip bend 32.2 -> 30.0
  degrees (a longer limb needs less rotation to reach the same nock), cord length error 0.0000, and
  nock attachment unchanged at 5 of 14 poses - the other 9 are death actions with no arrow.
- Comparison sheet: `output/ranger-bow-preview-len112/bow-length-comparison.png`, built by
  `scripts/preview-bow-length.py`. The two rows are the approved bake and the candidate at the same
  scale but **not frame-matched** - the approved clips (`draw_native`/`release_native`) and the
  preview clips (`bow_preview_draw`/`release`) sample differently.
- **Still not in game.** The flex remains a preview-only deformation: it is not wired into
  `render_ranger_refinement.py`, so the in-game bow is still rigid. Making the bend real needs that
  wiring plus a full eight-facing re-bake, which is a long job and wants approval of this look first.

## 0.4.2 - 2026-09-21 - No button chrome on the cards (GUI-09, GUI-10); hire line retuned

- **Removes the thick bordered rectangle that covered a card while hiring, and the outline left on
  a selected unit.** Both came from the same cause: the cards are plain Noesis `Button`s, so the
  default theme painted its own pressed chrome and a focus rectangle. The stock Barracks has
  neither.
- Fixed by giving the cards the **native `BTN_Image` style**, whose template draws only PropEx
  sprites - which these cards never set - over a transparent hit box, plus `Focusable = false` and
  no focus visual. The portrait moved out of the Button's `Content` to a sibling underneath it,
  because `BTN_Image` has no `ContentPresenter`; the card stays invisible and clickable, the
  portrait shows through, and no chrome can be drawn in any state.
- **The hire line is no longer a cheer.** 0.3.2 guessed `CHEER` (491); the user heard it and
  rejected it as a cheer rather than a "ready for action" acknowledgement. Now uses `S` (510), the
  selection/acknowledgement family - the closest the donor bank has to a "yes, ready" line, with 10
  variants so repeated hiring does not repeat itself. Still a judgement call: the bank genuinely has
  no recruit event. `GUARD`, `AGGRESSIVE`, `DEFENSIVE` and `PATROL` remain if this is wrong too.
- The per-card rally control from 0.4.1 is now **19x19 with a 1px inset**, matching the native
  Barracks rally buttons exactly (`HUD_Buildings.xaml`: 19x19, `BTN_Image`, sprites `UI-Buttons
  L018`/`L019`), and sets `Sprite4` to the normal art as native does so a disabled control still
  looks native.

## 0.4.1 - 2026-09-21 - Per-unit rally control is back, above each card (GUI-07)

- **Restores the per-unit rally point the 14-slot layout removed.** The expanded panel suppresses
  the seven native rally buttons, which left no way to set an assembly point per unit. Each card
  now carries its own control, **centred above the portrait**.
- It fits without covering anything: portraits are bottom-aligned in the 82px viewport and the
  tallest native is 61.1 logical px, so the top ~20px is clear on every card. The control is 16px
  with a 2px inset, added to the card host *after* the card so it sits above it and takes the click.
- **The artwork is the real native rally sprite**, harvested at runtime from one of the suppressed
  native rally buttons, along with its `BTN_Image` style - PropEx sprites only render through that
  control template, so copying the style rather than rebuilding the template is what makes them
  draw at all. Nothing new was authored and nothing is hardcoded.
- **The Ranger's control arms the Archer assembly point**, because a Ranger is an Archer carrier
  and that is the native command that actually governs it. Planned units get no control, having no
  unit to rally. Controls appear only while the expanded panel is usable and the unit's type is
  permitted by the mission, matching the native availability rule.
- The detail-area "Set rally point" button is unchanged; this adds per-card access rather than
  replacing it.

## 0.4.0 - 2026-09-21 - Barracks cards carry no text; every unit reports on hover (GUI-03b)

- **Every card caption is gone.** The stock Barracks cards are artwork only and put a unit's name
  and requirements in the detail area on hover; the per-card captions (`Arch`, `Spear`, `Later`,
  `Spare`, ...) were a mod-ism. `CompactCaption` is deleted with them.
- **All fourteen entries now report through that hover detail**, the Ranger and the six planned
  units included - previously only implemented units showed a cost, so a planned entry hovered to
  nothing. A planned unit is now a bare arch that names itself on hover.
- **Templar and Champion carry their costs** (the user's decision): `4 Heavy Armour + 1 Mace` and
  `4 Heavy Armour + 1 Sword`. Shown under a **"Planned:"** heading, never "Per unit:", so an
  intended requirement can never be misread as a live price. The other four planned units still
  have no cost decided and deliberately show nothing rather than a guess.
- Planned costs are a design statement only: `BarracksRosterEntry.PlannedCost` is not read from the
  game and takes no part in cost sorting, which stays on real configured gold for implemented
  units. Their roster position remains anchor-based and provisional.

## 0.3.3 - 2026-09-21 - Make the hire-voice wiring observable in batch mode

- 0.3.2's headless run could not show the hire line at all: the voice pack is deliberately silent
  in batch mode, so the subscriber returned before logging and the run proved only that the code
  compiled. It now logs `RANGER_HIRE_VOICE suppressed: batch mode is silent; recruitment event
  reached the voice pack`, so a headless run proves the recruiter's event actually reaches the
  audio runtime. Confirmed in `20260921-233045`.

## 0.3.2 - 2026-09-21 - Rangers speak when hired (GUI-08); GUI-05a resolved

- **Fixes "no sound upon being hired".** It was not a broken substitution. Substitution works -
  the play session shows `arch_s1.wav -> Ranger_S1.wav`. The cause is that **DE plays no Archer
  voice on recruitment at all**, so there was no native call to intercept. The installed English
  Archer has exactly **24** voice files
  (`StreamingAssets/EnglishSpeech/Troops/Arch_*.wav`: ATK_EQP1, ATKA1, ATKH1, ATKM1-4, ATKNT,
  Disband1, Light_Pitch1, m1-5, Moat1-3, s1-6) and **none of them is a hire/ready/created line**.
  The hire voice therefore has to be raised by the mod, not swapped in.
- The donor bank does have spare material: SC2's `assets/sound/milspeech.txt` defines **27 Ranger
  events, IDs 484-510**, against the Archer's 24 files, so roughly 27 of the extracted 65 clips are
  orphans DE can never trigger. **No donor event is a recruit/ready/created event either**, so
  `CHEER` (491, 4 variants) is used as the hire line. That is an inference from the event list, not
  a documented recruit event - `RangerAudioRuntime.RecruitEventKey` is one constant to retune, and
  `GUARD`/`AGGRESSIVE` are the next closest candidates.
- Played through the same `MyAudioManager.PlaySpeech` path the substitution hook already uses, with
  **`force: false`**: the audio manager has exactly two speech channels and, unforced, skips the
  call when the chosen channel is busy. So a hire line can never cut off a selection or order
  acknowledgement, and hiring several Rangers at once cannot stack voices. A 1.25s debounce only
  suppresses log spam from a burst.
- Raised from a new `NativeRangerRecruitment.RecruitmentCompleted` event, once per completed batch
  rather than per unit, and wrapped so a presentation subscriber cannot affect payment. Logs
  `RANGER_HIRE_VOICE: clip=... channel=...`. Silent in batch mode, as the rest of the voice pack is.
- **GUI-05a resolved.** The user's 0.3.1 windowed session logs `RANGER_RALLY_ROUTING active`, so the
  detour that broke GUI-05 now installs in the real game and custom rally routing is live. Whether
  the page re-protect fixed it or the original failure was intermittent remains unproven, but the
  degradation path stays as the safety net either way.

## 0.3.1 - 2026-09-21 - Self-diagnosing rally routing; play-session logs preserved

- Every launch now logs `RANGER_RALLY_ROUTING active` **or** `RANGER_RALLY_ROUTING degraded`, so a
  single windowed session settles whether GUI-05's hook failure is environmental or a regression.
- **Process fix: `scripts/test-headless.ps1` no longer destroys play-session evidence.** The game
  truncates `BepInEx/LogOutput.log` on every start, so a test run wiped the user's last real
  session - the live log was found byte-identical to the runner's own copy, i.e. the "user log" was
  the test's. The runner now copies both the pre-existing BepInEx log and Unity's `Player.log` into
  `output/play-sessions/` (dated) before launching. Unity's log survived only because the runner
  redirects it with `-logFile`.
- **The page-protection theory behind 0.3.0's mitigation is refuted by that evidence.** Scoring all
  497 logged hook addresses from the failing session: nothing lands on the target page
  `0x183AEFBF000` and nothing straddles into it. The only straddling hook is the known
  `c_game_building_set_repair_costs_wood_hook` at rva `0xB6FFD`, which spills into the *gatehouse*
  page - a different page. The re-protect is harmless and stays, but it is not the cause.
- **What the evidence does say:** two preserved windowed sessions, identical plugin sets and
  versions (UU-ImGUI 1.6.7, SHCDE-SE 1.44.0.0, Tweaker 2.6.5, Handicap 1.2.1, Lorrdy Subject 1.0.2)
  and the same map - Ranger **0.2.5 installed both detours fine**, Ranger **0.2.9 failed**. Batch
  mode has never reproduced it in any run. Leading hypothesis is now trampoline-allocation
  pressure near the module in a windowed process (the game embeds Chromium via Vuplex plus D3D and
  the ImGui overlay), not page protection; 0.2.6-0.2.9 touched no recruitment code, so a
  non-deterministic allocation is at least as likely as a regression. Unresolved, tracked as GUI-05a.

## 0.3.0 - 2026-09-21 - Rangers are buyable again (GUI-05); card icon lifted (GUI-06)

- **Fixes "I can't buy Rangers, they stay greyed out even with the required resources" (GUI-05).**
  Nothing to do with resources: in a real windowed session the native Archer-state detour failed
  to install -
  `Failed to apply auto-hook for x64 detour at ...AEFBF540` (`archerRva 0x13F540`) - and that threw
  out of `NativeRangerRecruitment.Initialize` **before** `initialized = true`. `CanRecruit` returns
  false the moment `initialized` is false, so the card was greyed out permanently whatever the
  player owned. The purchase path itself was fine; it had already resolved at RVA `0x190CA0`.
- **Root of the design fault:** that detour pair is an *enhancement* - it routes a recruited Ranger
  to its own Barracks' training grounds - yet a failure in it disabled recruitment, identity,
  balance and everything else. It is now wrapped: on failure the plugin logs precisely what was
  lost, falls back to native Archer rally, disposes any half-installed trampoline, and leaves every
  other Ranger feature enabled. `RallyRoutingActive` / `RallyRoutingDiagnostic` expose the state.
- **Attempted root cause too**, rather than only degrading: detours now go through `InstallDetour`,
  which raises the target page to `PAGE_EXECUTE_READWRITE` itself before patching. SHCDE-SE's
  `X64InlineHook` restores the *first* page's protection across its whole range, so a hook whose
  patch straddles a page boundary can leave a neighbouring page `PAGE_EXECUTE_READ` - the
  documented gatehouse-crash mechanism, and the most plausible reason this hook installs in batch
  mode but not windowed. If it still fails, the log now carries the target VA, the RVA, the
  offset-in-page and a `VirtualQuery` dump of the page, so the next occurrence arrives as evidence.
- **The Barracks card icon no longer sits too low (GUI-06).** A side effect of 0.2.9: the Ranger is
  now shorter than every native card (47.9 against 48.1-61.1), and on the natives' exact shared
  foot baseline a shorter figure hugs the bottom of its arch. The Ranger alone is lifted
  `RangerFootLift = 3.6` logical px, putting its optical centre on the natives' mean (54.4 in the
  82px viewport, against 58.1 bottom-aligned); the seven natives keep the exact shared baseline.
  The headless check now asserts that intended lift instead of baseline equality.
- Note: `BepInEx/plugins/RangerEditorUiQA` is an empty leftover directory. It loads nothing, but SE
  logs a `Mod has no info.json` error for it every launch. Harmless; worth removing by hand.

## 0.2.9 - 2026-09-21 - Barracks card Ranger sized against the native figures (GUI-02)

- **The Barracks-screen Ranger icon is no longer taller than every native card.** The seven
  native portraits derive their size from real extracted source dimensions times a shared
  `34/133` scale, but the Ranger was hand-set to `31x58`. Measured at that shared scale, native
  card **bodies** span 34.3 (Knight) to 45.2 (Spearman), mean 39.1, with the Archer at 39.4 -
  while the Ranger's body was rendering at **47.7**, taller than all of them. That is GUI-02.
- Now sized by body height against the native Archer, the Ranger's own carrier: **25.8 x 47.9**
  display, putting its body at 39.4. Same rule as the troop-selection shield in 0.2.8, so the
  Ranger reads at one stature in both places. The Ranger art is measured body-only (rows
  26..197 of 208) because it holds its bow raised, exactly as the native Archer's bow is
  excluded from its body box.
- The shared foot baseline is unaffected: the card image is `VerticalAlignment=Bottom` inside
  the 34x82 viewport, so only the box size changed. The headless assertion moved off the old
  hardcoded 31x58 to the measured values.
- `scripts/build-ranger-troop-shield.py` now refuses an implausible native body box (width
  outside 20-45 or height outside 80-115) instead of silently sliding the Ranger off centre -
  a plate-estimator change was observed moving the box's left edge from 30 to 7.
- No asset change: the 0.2.8 shield sprites are byte-identical.
- **Negative result, recorded so it is not retried:** a row-local "warmer than this row's own
  stone" residue rule was tried against the faint mottle left on the recovered plate. It is
  worse - 1,148 px repaired instead of 116, producing a grey vertical band and a dark smudge,
  because on the worst rows the interpolation source is itself partly covered. The narrow
  hue+saturation rule stands; the remaining mottle sits under the Ranger's body.

## 0.2.8 - 2026-09-21 - Clean shield plate and body-matched Ranger scale (GUI-01, GUI-03)

Corrects 0.2.7's two art defects, found by rendering the sprite at its real 45x86 button size
(`scripts/preview-troop-shield.py`) before handing it over. Same feature, corrected art.

- **The recovered plate no longer carries a red ghost.** A per-pixel *median* over the 34
  native shields returns "average unit" wherever more than half the figures overlap, which
  left a red tabard smear across the plate centre - visible around the Ranger. The atlas has
  no empty shield to copy (all 2,222 sprites were scored; every 100x190 one carries a figure),
  so the plate is now the **densest per-pixel colour cluster**: the stone colour forms one
  tight cluster from the units whose figure misses that pixel, while figure colours scatter.
  Alpha is a majority vote, which also removed a fringe of protruding weapon tips above the
  plate. The small torso remnant the cluster cannot clear - where almost every unit paints
  something - is inpainted horizontally, limited to reddish hues inside an eroded interior so
  the frame's gold rivets are never touched (116 px repaired, down from 7,004 when the test
  was a naive saturation threshold; the stone is itself warm, median saturation 0.176).
- **The Ranger is no longer short and sitting low.** 0.2.7 matched the Ranger image's *whole*
  trimmed height to the native archer's *body* height, but the Ranger art holds its bow raised
  above its head, so its body came out shorter than every native. Both are now measured
  body-to-body, ignoring a weapon held clear of the body, and aligned on body centre and foot
  baseline. The Ranger renders at **28.8 x 53.6** logical px with its body at the native 44.1.
- Verified against native art at button size: plate clean with rivets intact, no clipping
  (`clippedAbovePlate: false`), Ranger silhouette entirely inside the plate.

## 0.2.7 - 2026-09-21 - Selected Ranger keeps its shield (GUI-01, GUI-03)

Installed briefly and superseded by 0.2.8 in the same session; never QA'd by the user. The
runtime work below is unchanged and still current - only the two sprites were rebuilt.

- **The stone shield is back behind a selected Ranger.** Every `*Selected` troop button in
  `HUD_Troops.xaml` is 45x86 with `Sprite1` = a native `UI-Buttons K<odd>` image and
  `Sprite2`/`Sprite3` = the `K<even>` hover image, and each of those sprites is a *single* 100x190
  image holding the stone shield plate **and** the unit figure painted on it - the plate is not a
  separate layer. 0.2.6 replaced those sprites with a transparent full-body Ranger cut-out, which
  deleted the shield.
- **The Ranger now matches native figure size there.** A 112x208 full-body image uniform-fit into
  45x86 rendered at roughly 45x84 - practically the whole button. The Ranger is now composited onto
  the native plate at the native archer's own body height: **23.4 x 44.1 logical px**, against the
  native archer body's 14.4 x 44.1.
- New `scripts/build-ranger-troop-shield.py` derives this from native art only: it extracts all 34
  troop shields, recovers a bare plate by per-pixel median (the frame is identical across units, so
  it survives while each unit's figure cancels out), measures the native archer's **body** box by
  differencing it against that plate - excluding the bow, a 1-2px shaft reaching above the head that
  would otherwise key the scale - then fits the Ranger to that body height, centred on its column
  and sharing its foot baseline. Provenance in `output/ranger-troop-shield/provenance.json`.
- Hover now uses a real hover sprite (`Sprite2` = `Sprite3`) built from the native hover plate,
  instead of one image in all four slots, and is deliberately composited at the *normal* body box so
  the Ranger cannot change size under the cursor.
- `Sprite4` (the disabled-state image) is no longer written. The native XAML leaves it unset on
  every troop button; 0.2.6 set it. The headless audit now asserts this, that the loaded sprite is
  the shield-bearing one, and that hover and pressed match.
- If the shield sprites are missing, the troop button is now left **entirely native** rather than
  overridden with a plateless portrait.
- The single-unit ChimpPanel detail portrait still uses the plateless full-body art; unchanged.
- Also corrects the BepInPlugin attribute version, which 0.2.6 still reported as 0.2.5 (PROC-02),
  and adds `scripts/extract-native-troop-shields.py` for the measurement on its own.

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
