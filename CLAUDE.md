# CrusaderDE-Expansion-mod - operating manual

> **PAUSED 2026-09-24:** Firefly refused the asset-permission request (canned reply); the author
> stopped the project ("the project is dead for now"). Do not resume work, bakes, installs or releases
> unless the author says so. See FIREFLY_PERMISSION.md. The mod is DISABLED in the game: the plugin
> folder was moved (not deleted) to `BepInEx\disabled-plugins\RangerPrototype.v0.8.55` (plus
> `RangerEditorUiQA`). To re-enable, move it back to `BepInEx\plugins\RangerPrototype`.

> **Collaboration:** the author assigned Claude implementation and 3D model/pose/render/atlas
> work, and Codex/Astra 2D textures, masks and icon/portrait finishing. For concurrent Hobilar
> work read `HOBILAR_ART_COORDINATION.md`: Claude writes `HOBILAR_CLAUDE_REQUESTS_FOR_2D.md`,
> Codex writes `HOBILAR_CODEX_2D_DELIVERIES.md`, and neither overwrites the other's candidate.

> **Installed state:** always read `installed.json`. The Hobilar snapshot below was recorded at
> **0.8.14 GuiOnly** and is historical. Its validated private atlas, twelve GUI files,
> typed Knight-carrier route, ordinary-Barracks card and Units-tab editor entry are installed.
> `UNIT-05a` now puts the pennant on the **back/6 o'clock side** of the upright idle spear's
> wooden shaft below the tip, at the accepted PPU82 size. Offline atlas validation passed for
> 96 idle sources/384 aliases and preserved 1,696 non-idle aliases pixel-identically. Hidden
> editor `20260923-134734` passed (`hobilar-editor-identity-save-load`); recruitment
> `20260923-134915` passed (`hobilar-native-horse-recruitment`). The author's visible
> pennant/idle-loop verdict is pending. Installation and headless passes do not establish
> visible acceptance.
> The prior 0.8.13 editor `20260923-130830` and recruitment `20260923-130948` passed for that
> earlier atlas. They remain historical evidence, not a 0.8.14 recruitment result.
> Headless `20260923-033459` proves one exact native purchase, equipment/horse payment, stable link,
> transformation, typed identity and private-sprite binding. Editor `20260923-034631` proves the
> two-card Units popup, typed ghost arming/isolation and Ranger combat/audio regressions. Isolated
> `20260923-041302` proves an actual Hobilar editor placement and its exact identity through native
> map save/reload beside an ordinary Knight. None of these runs proves visible pixels or purchased-Hobilar
> save/load. Use `HOBILAR_STATUS.md` for changing evidence and `QA_PLAN.md` for current
> checks and `ISSUES.md` for work; only the user's displayed-game verdict establishes visual QA.
> **Lesson worth keeping:** an auxiliary hook must never gate a core feature, and headless runs
> cannot see this class of bug - four clean runs missed what the user's first windowed session hit. Remotes: GitHub `Ensrick/CrusaderDE-Expansion-mod` (`github`) and GitLab
> `ensrick7/CrusaderDE-Expansion-mod` (`origin`), both **public since 2026-12-16**, MIT (`LICENSE`); push both on every commit.
> **Author's rule 2026-12-16:** all created art goes in the repo. Third-party art keeps its own licence and is
> recorded in `CREDITS.md`; only raw downloads whose licence forbids redistribution stay out. The older
> privacy rules in `ASSETS.md` and `HISTORY_PURGE_PLAN.md` are withdrawn.

Stronghold Crusader DE (SHCDE) mod that ports 3D unit models from Stronghold Crusader 2 / Stronghold 2 /
Stronghold 3 into 2.5D sprite units on top of SHCDE-SE + BepInEx. First unit: the SC2 **Ranger**.
Plugin GUID/folder is still `RangerPrototype` (rename is a migration, tracked as PROC-01).

Read in this order, nothing else is required to start: this file -> `ISSUES.md` (the tracker) ->
`installed.json` (what is in the game right now) -> `CHANGELOG.md`. Then the issue you are on.

## Where things are

| Path | Role |
|---|---|
| `runtime/` | The plugin. `Plugin.cs` entry, `PluginInfo.cs` = single version source, `info.json` (stamped by the installer), `RangerPrototype.csproj` (compiles files from `ui-research/` and `runtime-research/` by explicit include). |
| `ui-research/*.cs`, `runtime-research/*.cs` | Live plugin sources despite the folder names: HUD adapter, Barracks catalog, recruitment, placement, selected-unit portrait, balance, melee, audio, headless test stages. |
| `ui-research/Assets/*.png` | GUI art that gets installed (Barracks frame plus Ranger and Hobilar icons/portraits). Every PNG here is installed. |
| `output/ranger-atlas-balanced/`, `output/ranger-audio/` | The two APPROVED asset packs (world sprite atlas, 65 voice/combat clips). Tracked in git as the only exceptions under `output/`. Do not regenerate or edit in place; a new bake goes to a new folder and is switched by installer parameter after user approval. |
| `scripts/install.ps1` | The ONLY install path (build + audit + backup + verify + manifest + rollback). The older `install-*.ps1` / `build-install.ps1` are kept for history, do not run them. |
| `scripts/test-headless.ps1` | The only way to run the game from a session: batch mode, hidden, refuses an existing game, stops only its own PID. |
| `installed.json` (root, tracked) | Manifest of the last install: version, per-file SHA256, backup dir, change line. Source of truth for "what does the user have". |
| `output/backups/<ver>-<stamp>/` | Installer backups (`backup.json` inside). Roll back with `scripts/install.ps1 -Rollback <dir>`. |
| `output/headless-tests/<stamp>-*.{json,log}` | Headless run evidence. Cite the stamp when claiming a stage passed. |
| `*.py` at root, `scripts/*.py` | Blender / PIL asset pipeline (render, pack atlas, review sheets). Only relevant for ART-* and UNIT-* work. |
| `source-assets/`, `vendor/`, `.deps/` | Local game extractions, donor models, importer plugins, tools. Ignored by git; never commit. |

Docs: `ISSUES.md` is the tracker (stable IDs, status column is the truth). `CHANGELOG.md` per version.
`RANGER_STATS.md` current balance. `EXPANSION_ROADMAP.md` roster + design decisions. `QA_PLAN.md` the
user's check list for the installed build. `GRAPHICS_PIPELINE.md` is the entry point for reproducible
world-sprite and GUI-art recipes. `HOBILAR_PREVIEW.md` preserves the early SH2 GR2 and white-tabard
proofs. `HOBILAR_STATUS.md` and `HOBILAR_CLAUDE_HANDOFF.md` own the installed Hobilar candidate's
changing automated and visible QA state. `CLAUDE_HANDOFF.md` is a concise installed-state handoff;
always verify it against `installed.json`.
For `UNIT-02` Men-at-Arms source art, UVs and optional shield/sword candidates, read
`MEN_AT_ARMS_ART_HANDOFF.md`; `THIRD_PARTY_ASSET_CREDITS.md` records the external asset
licenses and release-credit text. These are offline art candidates, not an installed unit.
For Men-at-Arms donor voice and combat cues, read `MEN_AT_ARMS_AUDIO_HANDOFF.md`.
For `UNIT-04` SC2 Templar and SH3 Champion mounted/foot source assets and rig risks,
read `KNIGHT_DONOR_HANDOFF.md`; `KNIGHT_2D_TEXTURE_HANDOFF.md` covers donor
alpha, potential team-colour regions and the later mask gate;
`KNIGHT_MOUNT_RUNTIME_HANDOFF.md` covers the one-horse mount/dismount state and
headless proof. For SC2 lords, castle XML and DE AIV feasibility,
read `AI_LORD_CASTLE_PORT_HANDOFF.md` and `SC2_CASTLE_AIV_CONVERSION_FEASIBILITY.md`;
`SC2_TEMPLAR_LORD_DONOR_INVENTORY.md` inventories one lord's portrait, speech,
model and video donors; `SC2_TEMPLAR_AIC_CROSSWALK.md` maps his SC2 economy and
troop policy to candidate DE fields; `SC2_TEMPLAR_LORD_AUDIO_HANDOFF.md` stages
his 43 speech clips and DE role map; `SC2_TEMPLAR_LORD_VIDEO_HANDOFF.md` stages
four local DE-format reaction videos. `AI_LORDS.md` covers native AI recruitment,
roster and attack/defense policy.
Everything else at root (`WORK_LOG_*`, `WORK_TRACKER`, `MORNING_REVIEW`, `FOLLOWUP_REVIEW`, `*_NOTES`,
`*_RESEARCH`, `RUNTIME_FINDINGS`, `ASSET_PROGRESS`, `README`) is historical research: read when an issue
points at it, never treat its "current state" lines as current.

## The loop: one issue per build, one build per user QA

The user works through `ISSUES.md` one ID at a time and does all visible testing. A session's job is:

1. **Pick the ID** the user named. Read its row and the code it points at. Do not batch a second ID
   into the same build unless the user says so.
2. **Change the code / asset.** Keep the diff scoped to that ID. Approved atlas, audio and any art the
   user has signed off stay byte-identical unless the ID is about them.
3. **Bump** `runtime/PluginInfo.cs` `Version` (patch for fixes, minor for a new unit/feature) and add the
   `CHANGELOG.md` entry naming the ID. Same commit as the code. No exceptions, even for a one-line fix.
4. **Install:** `.\scripts\install.ps1 -Change "<ID>: <one line>"`. It fails on warnings, on a stale
   attribute version, on a non-bump, on AI/settings code leaking into a GuiOnly build, and on any hash
   mismatch. Do not work around a failure with `-AllowWarnings` / `-AllowSameVersion` without saying so
   in the reply.
5. **Headless gate:** `.\scripts\test-headless.ps1 -Recruitment` for Ranger GUI/runtime work,
   `-Editor` for the full Ranger editor/combat regression, `-HobilarRecruitment` for a native horse
   receipt, and `-HobilarEditor` for focused Hobilar placement and map save/load. Use each switch by
   itself and cite the result stamp and scope. In the broad recruitment suite, the trailing
   **visual-motion audit always fails in batch mode** (`renders=0, bound=False`, no renderer without
   a display): that is a known false negative, not a regression, and not a reason to launch a
   visible game. Every earlier stage must PASS.
6. **Update the tracker:** ISSUES.md row -> `Installed <version>; QA pending` with the stamp;
   `QA_PLAN.md` gets the one thing the user should look at. Keep `CLAUDE_HANDOFF.md` to a short
   installed-state paragraph.
7. **Commit** on `dev`: `<version>: <ID> <one line>`, and push both remotes. Never commit to `main`
   directly - see the branch policy below.
8. **Stop and hand off.** Reply with: version installed, what changed, the one thing to check, the
   headless stamp. Then wait for the user's verdict.
9. **Record the verdict** in ISSUES.md (`Verified <version>` or `Reopened: <user's words>`). Nothing is
   "fixed" until the user says so in game; build success and headless PASS are not proof.

Rollback when the user reports a broken build: `.\scripts\install.ps1 -Rollback output\backups\<dir>`
(game closed), then note it in ISSUES.md and CHANGELOG.md.

## Branches: `dev` works, `main` ships (REL-01)

The author's rule: "we are going to Release the Ranger fully and completely finished first, so
we'll need a dev branch and a public branch."

| Branch | What it is | What may land |
|---|---|---|
| **`dev`** | The working branch. Every issue, bake, version bump and development candidate—including installed but unverified Hobilar work—lives here. This is where a session works unless told otherwise. | Anything. |
| **`main`** | The public branch, and the default branch both remotes show. It represents **a release a stranger could install and enjoy**, so it only ever moves by merging `dev` at a version the author has confirmed in game. | Only a finished, author-verified release. |

Rules that follow, and the reason each exists:

* **Never commit to `main` directly.** It moves by merge, at release time, on the author's word.
* **One unit per release** (author's decision): the first release on `main` is the Ranger alone,
  fully finished. Hobilar work continues on `dev` throughout and does not hold up that release.
* **A release merge is tagged** `v<version>` and matches `runtime/PluginInfo.cs` exactly.
* **"Finished" means the author said so in game.** A green headless gate is not a release signal;
  the same rule that governs "fixed" governs "shippable".
* Until the first release merge, `main` still points at pre-split history. That is expected - it
  is not a release yet, and the repositories are private.

The build split mirrors the branch split: a dev build may carry diagnostics and staged-but-inert
work, a public build must not. `RangerBuildScope` is the existing lever and the installer's IL
audit already enforces it (see below).

## Hard constraints (user rules, do not negotiate)

- **No desktop control.** No OS UI automation, focus changes, keyboard/mouse input, screenshots of the
  user's desktop, audible playback, or visible app/game launches. Only `scripts/test-headless.ps1` may
  start the game, and only when none is running. Never attach to, minimise, or stop the user's game.
  Do not use the Tweaker repo's `launch_game.ps1` (it opens a normal window).
- **Blender only hidden:** `--background`, two threads, BelowNormal priority. Machine usability beats
  throughput.
- **Never recursive-delete** anything. Rename to `.bak.v<old>` or leave it; the installer never deletes.
- **Singleplayer only** until NET-01 proves replication. Keep the singleplayer gate in every new path.
- **Always target the latest SHCDE-SE** (author's rule, 2026-09-22: "We must always be on the latest
  version!"). The old 1.44 pin is retracted; the game runs SE 2.8.0. When SE changes under the mod,
  port the mod forward using `vendor/runtime-research/SHCDESE-<version>` sources - never roll SE back.
  APIShared (needs SE 2.3+) is now usable where it helps.
- **All original units and buildings stay available.** Ranger identity is by global unit ID; never
  infer identity from proximity, native type ID, or "the next Archer spawned".
- **Don't invent internals.** RVAs, Noesis element names, native enum values and event phases come
  from the decompiled source (`vendor/runtime-research/SHCDESE-2.8.0`, ILSpy output under
  `ui-research/`, Ghidra) or are labelled [unverified].
- **Camera/light and native animation mapping stay labelled provisional** until verified in game.
- Overnight automation is paused; do not resume it.

## Build scope and the inactive work

`RangerPrototype.csproj` defaults to `RangerBuildScope=GuiOnly`, which defines `RANGER_GUI_QA` and
excludes `RangerAiAddon.cs`. Two pieces of work are staged and deliberately inert until their ISSUES.md
row is picked up: the AI-lord recruitment addon (MVP-04, `runtime/RangerAiAddon.cs`) and the Tweaker
modded-unit settings bridge (MVP-05, `runtime/RangerModdedUnitSettings.cs` + the untracked
`Config/ModdedUnits/` in `repos/crusader-de-tweaker`). The installer's IL audit enforces that neither
ships in a GuiOnly build; when one is activated, change `-Scope` deliberately and update the audit.

The AI-lord purchase conversion (AI-05..AI-09, 0.8.54: `runtime/AiCarrierConversionRuntime.cs`,
`AiRosterEdits.cs`, `AiVariantPolicy.cs`, `AiVariantConfig.cs`; design in `AI_LORDS.md`) is a different
kind of thing: it is compiled in every scope (the Hobilar carrier only outside Release) and is inert
unless `[AI] Enabled = true` in the cfg, which is the author's decision, never a build's. It supersedes
the MVP-04 timer addon (retirement is AI-10). Its headless stage has its own runner,
`scripts/test-headless-ai.ps1`, so the SE-01 harness stays untouched.

**Public build (REL-01, 0.8.52): `RangerBuildScope=Release`** = GuiOnly + `RANGER_RELEASE`, the Ranger
alone. It compiles out every headless stage, the voice diagnostics (a no-op), the AI addon (until
AI-02 lands) and every Hobilar runtime service; `Plugin` wires nothing Hobilar. Shared Hobilar data/UI
types that Ranger code compiles against stay in, dormant, on an explicit allow-list in
`scripts/audit-release-dll.ps1`, which `install.ps1 -Scope Release` and `scripts/package-release.ps1`
both run. New Hobilar-named types fail that audit until someone places them. The dev default stays
GuiOnly. Only `scripts/package-release.ps1` makes a public package (Nexus zip + Workshop layout under
`output/release/`; it never uploads). The history must be purged before either remote goes public:
`HISTORY_PURGE_PLAN.md`. Description draft: `RELEASE_NOTES_DRAFT.md`.

## Evidence standard

Claims in replies and docs name their artefact: an `installed.json` hash, a headless result stamp, a
`LogOutput.log` line, a git commit. A screenshot the user describes is their evidence, not ours.
Numbers in `RANGER_STATS.md` cite the log line or code path they came from.

## Which model for what

- Opus 5 is the working model for the GUI/QA loop, asset re-sizing, Noesis binding fixes, balance
  tweaks, AI-lord profile wiring and Tweaker config plumbing: the machinery exists, the harness catches
  regressions.
- Escalate to Fable for new native reverse engineering: fresh hooks/RVAs, a new unit that is not an
  Archer-carrier (UNIT-04 mount/dismount, UNIT-06 mounted archer), new buildings (BUILD-01/02), AI
  lords with new AIC/AIV logic (AI-01), siege engines (SIEGE-01) and replication (NET-01). Say so in
  the reply when an issue crosses that line instead of guessing at internals.
