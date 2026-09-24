# Claude handoff — Ranger and Hobilar historical dev candidate

**Current installed addendum (2026-09-24):** `installed.json` records **0.8.55 GuiOnly**.
GUI-14 fixes the ordinary Barracks to the author's exact fourteen-card order; UNIT-05e installs
the selected 75° Hobilar normal/hover card and team mask at native Knight pixel scale. The
headless Barracks/order/hover/rally checks passed `20260924-130940`; the broader recruitment
run then failed on an unrelated Ranger melee audit. Visible Barracks QA is pending. The
historical notes below describe earlier versions and their previous live-price sort.

Snapshot dated 2026-09-23. Read `AGENTS.md`, `CLAUDE.md`, `installed.json`, `QA_PLAN.md` and
`ISSUES.md`. This file describes the **historical 0.8.14 GuiOnly** Hobilar build; read
`installed.json` for the actual installed version and `HOBILAR_STATUS.md` for current
Hobilar evidence. It is not a current-install or visible-acceptance claim.

The author assigned **Claude implementation/3D renders** and **Codex/Astra 2D art/textures**.
Read `HOBILAR_ART_COORDINATION.md` for the two-way request/delivery logs and
`HOBILAR_MOUNTED_CARRY_CLAUDE_HANDOFF.md` for Claude's current offline mounted-carry task.
`HOBILAR_2D_ART_PLAN.md` covers Codex's separate `UNIT-05m` horse coats and `UNIT-05n`
team-color clothing queue.

## Current result

`UNIT-05a` is the current single-change build: Hobilar's idle pennant attaches on the
**back/6 o'clock side** of the 62° upright spear's wooden shaft below the tip. Offline
atlas validation **PASS** checked 96 idle sources and 384 aliases at PPU82; all 1,696
non-idle aliases keep identical decoded pixels, masks and pivots. The install is recorded in
`installed.json`. Hidden editor `20260923-134734` **PASS** preserved placed Hobilar/Knight
identity through map save/reload. Hidden recruitment `20260923-134915` **PASS** confirmed
the native horse receipt. The user's visible pennant/idle-loop verdict is pending; attack
and other art issues remain separate. The 0.8.13 editor and recruitment PASS results belong
to the previous pennant placement. See
`HOBILAR_IDLE_SPEAR_PROOF.md` for the upright-spear history and `QA_PLAN.md` for current checks.

The ordinary European Stone Barracks has **fourteen slots in one row**: seven stock units, Ranger,
the typed Hobilar candidate and five disabled future units. Champion remains the final slot. There
are no reserved slots and no Ranger or Hobilar Barracks build card. Implemented entries sort by live
configured gold, equipment count and stable key; the five future positions remain provisional.
**Standard** restores the original seven-unit interface and its native controls.

The installed Hobilar route uses exact `sh2:hobilar` identity on a Knight carrier, a private file-44
atlas, owner-aware GUI art, one spear, one leather armour, one stable horse and provisional 30 gold.
`installed.json` records the complete atlas plus all twelve Barracks/editor/detail/selection neutral
and mask PNGs. Invalid or incomplete runtime/art preflight fails closed, leaving the card disabled
rather than buying an ordinary Knight.

The compact editor popup remains restricted to the European **Units** tab. When Hobilar readiness
passes it contains Ranger and Hobilar buttons. Each arms its native carrier mapper together with the
exact variant key, and the installed private-sprite hook has separate Ranger and Hobilar placement-
ghost routes. Ordinary Archer and Knight placement remain native. Headless `20260923-034631` PASS
verifies the two-card Units popup before and after reload, typed Hobilar Knight-ghost arming, ordinary
Knight disarm isolation and the established Ranger editor regressions. Separate hidden
`20260923-041302` PASS placed a Hobilar beside an ordinary Knight and retained distinct exact
global IDs across native editor map save/reload. The isolated identity fixture excludes the Ranger
combat audit. Neither fixture inspects visible pixels; that user check remains pending.

## Evidence and pending acceptance

The completed Hobilar v2 bake contains 944 direct poses mapped to 2,080 Knight names; both full
validators and the strict offline atlas pack passed. The 0.8.14 idle overlay passed offline
validation and its atlas hashes match the installed receipt. Headless run
**`20260923-033459` PASS** proves
the isolated native purchase receipt, exact gold/spear/leather/horse payment, bidirectional stable
link, peasant-to-Knight transformation, exact Hobilar identity and private-sprite binding. It does
not prove purchased-Hobilar save/load, stable-link recovery after load, visible facing, cadence,
scale, state transitions or team-colour appearance. The separate editor fixture proves placed-unit
identity across a map reload, not the purchased-unit persistence gate.

`HOBILAR_STATUS.md` and `HOBILAR_CLAUDE_HANDOFF.md` own the changing Hobilar run state and exact next
gate. `HOBILAR_KNIGHT_TARGET_RENDER.md` owns the frozen art contract. Record actual result stamps and
the user's verdict in `ISSUES.md`; do not copy a transient running-test status into this handoff.

## Policies to preserve

Ranger remains an exact global-ID variant on the Archer carrier. Preserve its approved world atlas,
audio and current policy: 24 gold + bow + sword + peasant, 1.5× live Archer health, speed 2, live
Swordsman-versus-defender unit melee, inherited Archer bow behavior and Archer incoming-damage
classification. Ordinary Archers remain unchanged. See `RANGER_STATS.md` for the measured details.

Hobilar currently inherits provisional Knight-carrier combat health, damage, armour and speed. Do
not tune the global Knight tables. AI hiring, final balance and mount/dismount remain separate work.
The staged AI addon and CrusaderDETweaker bridge are inactive in GuiOnly builds.

The user controls visible testing. Do not control the desktop or launch a visible game. Automated
game checks use only `scripts/test-headless.ps1`, which refuses an existing game and owns its hidden
batch process. `scripts/install.ps1` is the only installer. Blender runs hidden with two threads at
BelowNormal priority. Current work targets SHCDE-SE 2.8.x and remains singleplayer-only.

Make one cohesive change per user QA decision. The full expansion scope remains in
`EXPANSION_ROADMAP.md`; do not fold another unit, AI feature or art revision into a Hobilar QA fix.
