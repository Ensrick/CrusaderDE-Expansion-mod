# SH2 Hobilar: installed evidence and remaining gates

**Current Barracks GUI candidate (0.8.55, 2026-09-24):** the author-selected
75° perspective idle icon, with full upright spear and native shield, is installed
as the Barracks normal/hover team-colour pair for UNIT-05e. It uses a 133×300
source and displays at 34×76.7 logical pixels; the Hobilar rally button is
right-aligned to clear the spear. The editor/selected-unit portraits and world
atlas are unchanged. Headless GUI checks passed `20260924-130940` (the broader
recruitment run later failed on a separate Ranger melee audit). Visible in-game
judgment is pending;
`installed.json` and `QA_PLAN.md` take precedence over the historical build
notes below.

Updated 2026-09-23. `installed.json` records **0.8.14 GuiOnly** with the complete Hobilar atlas and
GUI art. `UNIT-05a` places the idle pennant on the **back/6 o'clock side** of the 62° upright
spear's wooden shaft, below the tip, at the accepted PPU82 scale. Offline atlas validation
**PASS** checked 96 idle sources (384 aliases) and preserved all 1,696 non-idle aliases
pixel-identically. Hidden editor `20260923-134734` **PASS** preserved placed Hobilar/Knight
identity through editor map save/reload; hidden recruitment `20260923-134915` **PASS** confirmed
the native horse receipt for this install. Visible idle/pennant approval remains with the user.
The older hidden run
`output/headless-tests/20260923-033459-result.json` is the first passing native Hobilar
purchase/horse-receipt proof. It is automated batch evidence, not a claim that the user has seen
or accepted the unit in game. Ranger remains the first public release; Hobilar remains
development work on `dev`.

**0.8.17 (built, not installed):** the UNIT-05f cost half. The Hobilar recruits for 15 gold +
spear + leather armour with no Stable and no horse; see the "Stable-free cost" row. The user
reported being unable to recruit Hobilars on 0.8.14; from source, its horse marker made the card
unavailable whenever no unused Stables horse existed, with no log line.

**0.8.25 (built, not installed): BAL-03 combat balance.** 16,000 HP (80% Knight), Knight-row
melee (x1.75 vs Arabian Swordsman), melee taken as a Camel Lancer x1.25, missiles taken as a Horse
Archer x0.6, speed 120% of a Knight (= 120% of a Horse Archer; both 0.75 steps/update natively).
Duel table and citations in `HOBILAR_STATS.md`. Untested in game and headless.

**0.8.26 (built, not installed): BAL-03 revision.** Per-type projectile damage (arrow 400, bolt
8000, sling 300, javelin 400), Ranger heavy-arrow bonus excluded for Hobilars, and Ranger melee on
Hobilars x0.83 so the Hobilar narrowly beats the Ranger under BAL-02 options A/B/C.

**UNIT-05l verified; UNIT-05j/05r/05s offline (2026-09-23, not installed).** The author approved
the 0.8.32 upright carry and rear pennant ("The hobilar flag looks great!"). Offline findings: the
frozen v2 prop mounts are the root of both the wrong attack and the floating shield. With the SH2
prop frames (lance-local == `Bip01 Prop1`, shield-local == `Bip01 L Forearm`) `lc_stationary_attack`
is a real downward-forward thrust that starts and ends upright, and the shield sits on the forearm
(0 deg, 12.3u) instead of 37 deg off it and 39u away. The flat pennant is a clipped flat-white
material. `scripts/render-hobilar-rebake-v3.py` bakes the new attack (blended from/to the approved
carry), keeps idle/walk/canter/death geometry identical, adds cloth shading and takes the ART-15
light from `LIGHTING.md`; see `ISSUES.md` UNIT-05j/05r/05s for numbers and paths.
ART-15: `scripts/hobilar-lighting-native-v7c.json` (LIGHTING.md native-v7 with the key moved further
screen-left) measures 129.5 deg on eight Hobilar walk facings (`measure-native-light.py`; native
mean 135.4, installed Hobilar 88.3) at body luminance 85.6 vs 83.1. Full candidate atlas:
`output/sh2-hobilar/candidates/hobilar-knight-atlas-rebake-v3-attack-light-v1`, not installed.

Earlier visible QA on 2026-09-23 reopened the Hobilar art: the user saw the 0.8.12 idle spear nearly horizontal
and the rider's attack-lance motion as incorrect. The installed `lc_stationary_attack` render
rotates the spear up to about 48° in some phases to clear the ground, so its clip and mounting
need a bounded donor-action comparison before rebaking. The user's back-of-shaft pennant request
is now installed for visible QA; they also want its team cross extended end-to-end and a lower,
less side-on Barracks portrait facing the same way as the native Knight reference. The current 20°/yaw 35°
portrait preview is **not installed** and was still judged too high. The user confirmed that the
shield **does** take team color; no shield change is required. They favor a short white flank drape
with team crosses on the existing light-cavalry horse over a full barded Knight mount. Native SH2
`Cavalry_*` speech is not yet routed to Hobilar. The exact current pennant team-mask PNG and UV
guide were copied to `C:/Users/danjo/Downloads/Hobilar_Pennant_Edit_20260923/` for the user's edit.
The user also rejected inherited Knight combat stats. Their latest target is
**15 gold + one spear + one leather armour**, with **no Stable or Stables horse/slot consumption**;
the Hobilar spawns
mounted as light cavalry and Stables remain for Knights. Movement is now slightly faster than a Knight (UNIT-05o, 0.8.20, superseding "Knight movement speed"); set health
just above a Maceman and melee damage only a little above a Spearman. The earlier Camel-Lancer
damage and narrow-Maceman-win targets are superseded. Quantify the revised combat rules against
the current local Tweaker tables before changing exact-ID stats. A movement-based charge bonus
remains a separate design check, not part of the current installed build.

The user briefly questioned both units' world scale, then compared the native Horse Archer and
confirmed **the installed scale is perfect**. `UNIT-05h` and Ranger `ART-12` are closed without
an install. A PPU70 Hobilar candidate and equal-world review sheet remain offline research only;
do not install or use them as the baseline. `UNIT-05a` is now installed for one-change visible QA;
the rider-lance attack is a later, separate `UNIT-05j` build.

| Area | Evidence and current state | Remaining gate |
| --- | --- | --- |
| SH2 donor import | The pinned local Python `blendergranny` importer loads rider, horse, lance, shield, 13 rider/flag action pairings and seven horse actions. The first Knight-carrier atlas uses five clips: `lc_walk`, `lc_canter`, `lc_idle_1`, `lc_stationary_attack`, and `lc_death`. | Donor originals and importer remain local and ignored. Review additional actions before extending the five-clip mapping. |
| Finished art | The corrected target contains **944 unique direct renders** and **2,080 exact Knight names**: 1,568 normal and 512 `x` aliases. The 0.8.14 flag-only overlay retains the PPU82 upright spear and moves the idle pennant to its back/6 o'clock wood edge. The validated idle set has 96 sources with a checked 12-phase loop and team mask. | User judges the installed pennant placement and loop; rider attack remains separate `UNIT-05j`. |
| Packed atlas | The 0.8.14 idle overlay packed as the private file-44 Hobilar atlas. Its `validation.json` confirms 384 idle aliases replaced and **1,696 non-idle aliases pixel-identical**, including masks and pivots. `installed.json` records the three new atlas hashes; vanilla arrays remain unchanged. | Offline scope passed; headless cannot inspect visible pixels. Do not substitute the stopped early midpoint proof or the PPU70 research atlas. |
| GUI art | All **12** Hobilar neutral/mask PNGs are installed: normal/hover Barracks, editor, selected detail, and normal/hover selection shield pairs. The 14-slot Barracks contains seven native units, Ranger, Hobilar and five planned entries; the small editor popup contains Ranger and Hobilar only on the European Units tab. | Barracks portrait camera/turn/scale and the pennant's cross art are reopened by the user. A lower-angle portrait-only render is needed; editor/detail/selection art, hover highlights, owner colours and ghost pixels still need QA. |
| Native purchase and horse receipt | Current hidden stamp `20260923-134915` is **PASS** for `hobilar-native-horse-recruitment`: typed global ID **16** transformed to Knight carrier 28 with exact stable link **15/15**, slot **0**, and unused horses **0**. Earlier `20260923-033459` **PASS** proved exact payment of **30 gold, one spear and one leather armour** and the private sprite route. | These results prove batch purchases only. Save/load, cancellation/death cleanup, repeated purchases, live ordinary-Knight isolation and a user's visible purchase are separate gates. |
| Editor route | Current `-HobilarEditor` stamp `20260923-134734` is **PASS** for `hobilar-editor-identity-save-load`: it preserved the two-card Units popup, placed Hobilar/Knight identity and sprite isolation through map save/reload. Earlier `20260923-034631` **PASS** covered `editor-integration-combat`; `20260923-041302` **PASS** covered the separate placed-unit identity fixture. | The current identity fixture deliberately omits the combat audit. Visible ghost pixels, world motion and user placement still need QA. It does not prove purchased Hobilar save/load or the stable link after load. |
| Batch permission scope | The hidden recruitment fixture temporarily reasserted Knight mission permission across managed game-state refreshes, then restored all **580** captured arrays after the audit. This is fixture-only support for the generated headless map. | Do not infer mission availability changes in normal play. Hobilar still follows the real scenario's Knight permission. |
| Runtime identity | Installed code uses stable key `sh2:hobilar`, exact global-ID identity, private file-44 routing and a typed Knight-carrier route. The passing receipt reports `global=16`, `transformed=True`, `exactStableLink=True`, `slot=0` and `unusedHorses=0`; the separate editor save/load pass retained placed Hobilar global ID **10** and ordinary Knight global ID **12**. | Purchased-unit save/load identity and horse-link recovery are untested: the recruitment result explicitly reports `saveMarked=False`, `loadPost=False`, `identityAfterLoad=False`, and `linkAfterLoad=False`. |
| Ranger preservation | The 0.8.14 install changed only DLL/info and the three Hobilar atlas files. The approved Ranger atlas and Ranger audio pack remained unchanged. | Continue preserving those assets byte-for-byte unless the user opens a Ranger-specific issue. |
| Hobilar audio (UNIT-05d/05q, 0.8.23) | **Built, not installed.** Verified: SH2 `fx/sh2_speech.csv` lines 458-480 list 23 `FXT_CAVALRY_*` events naming the 52 `fx/military speech/Cavalry_*.mp3` clips. Rebuild locally with `py -3.13 scripts/extract-hobilar-audio.py`, a silent FMOD NOSOUND decode to `output/hobilar-audio/` (90.0 s total). Then run `py -3.13 scripts/build-voice-pack.py --input output/hobilar-audio --glob "Cavalry_*.wav" --expect 52 --out output/hobilar-audio/HobilarVoices.dat`. Both outputs stay out of git. Exact-ID Knight speech maps S/M/ATKS/ATKW/DISBAND/MOAT to FXT_CAVALRY SELECT/MOVE/ATTACK_STRONGER/ATTACK_WEAKER/DISBAND/DIG_MOAT. Recruitment plays the `FX_BUILD_UNIT` tic and the `[Hobilar] RecruitVoiceClip` line (default `Cavalry_S1.wav`, not auditioned). The installer requires the DAT with `-HobilarAtlasDirectory` and records its hash. | User QA: hear the tic and a cavalry line on hire, SH2 cavalry lines when a Hobilar is selected, moved or ordered to attack, and unchanged voices for ordinary Knights and Rangers. Horse and combat effects remain separate later checks. |
| Stable-free cost (UNIT-05f, 0.8.17) | **Built, not installed** (game running). Goods slot four is `STORED_NULL`, so native RVA `0x190CA0` no longer checks or links a Stables horse; price is cfg `[Hobilar] RecruitGoldCost` default 15 + spear + leather. `HobilarStableLinkGuard` removes Tweaker's Knight-carrier auto-link from Hobilars bought/placed this session. Offline runtime/UI tests pass. The installed 0.8.14 still needs a Stables horse, which is why the card was unavailable without one. | Install, then run `-HobilarRecruitment` (now stable-free: no Stable, asserts 15 gold, no horse, no link). User check: recruit with no Stable, then with a Stable present (horse count unchanged). Hobilars bought on 0.8.12-0.8.14 keep their native horse link. |
| Speed (UNIT-05o, 0.8.20) | **Built, not installed.** User wants the Hobilar "just a bit faster" than the Knight. The Knight's mounted speed is its FSM `0x1493E0` run bonus +916 = 2 (`0x1496BA`) on top of tier 1: 3 steps per 4 updates. `HobilarSpeedRuntime` shortens exact-Hobilar active speed +9A2 by one update on a credit share of steps; cfg `[Hobilar] SpeedPercentOfKnight` default 112 = 1.12x Knight on flat. Ordinary Knights untouched. | Install; user compares a Hobilar and a Knight moving together; cite a `HOBILAR_SPEED measuredVsKnight` log line. Possible small lerp catch-up on shortened steps is [unverified]. |
| Coat + pennant variants (UNIT-05m/p, 0.8.44) | **Runtime built, not installed; no variant art yet.** Not random: each player's new Hobilars (recruit or editor placement) follow the pennant cycle none, pennant, none, pennant, none (cfg `PennantChance` 0.4), and within each group (pennant / plain, separate counters) every 4th gets the next of grey, white, black, the rest native brown (cfg `SpecialCoatEvery` 4, `SpecialCoatOrder`). The look byte and the per-player counters are saved in identity v6, so a loaded game continues the sequence. The sprite route loads `HobilarAtlas/variants/` lazily and otherwise uses the single base atlas, so installing this build alone changes nothing visible. Offline tests pass. Budget: one 4096x8192 RGBA atlas = 128 MiB in memory and ~28.5 MB PNG; the plan is one shared `atlas.json`, 8 colour atlases + 2 masks (~245 MB on disk, up to 1.25 GiB if all 8 are on the map, loaded non-readable). | Bake 8 variants on the **approved UNIT-05l pose** (944 renders each), pack with `scripts/pack-hobilar-variant-atlases.py`, install, headless `-HobilarEditor` save/load, then the user checks mixed coats/pennants in game. Previews: `scripts/run-hobilar-variant-preview.ps1`. |
| Balance and later systems | Knight combat is still inherited. The user specifies health just above Maceman and damage just above Spearman. | `UNIT-05f` HP and melee/ranged remapping is a separate later build. AI hiring and mount/dismount remain later work. |

The recruitment PASS establishes a narrow fact: one native paid recruitment used the selected Barracks,
one real stable horse and one peasant, then produced the exact typed Hobilar carrier and private
sprite assignment. The separate editor PASS establishes placed Hobilar identity across map save/load
and ordinary-Knight identity isolation in that editor map. Neither run establishes purchased-unit
save/load, stable-link recovery, visible GUI art, renderer motion, final combat balance, AI behavior
or mounting.

The earlier hidden editor run `20260923-034021` failed an obsolete one-card assertion. Run
`20260923-034631` proves two-card Units-only gating and Ranger combat/audio regression; isolated run
`20260923-041302` proves actual Hobilar editor placement and exact-ID save/load without coupling the
result to the separate combat fixture. Neither can show the placement ghost's rendered pixels.

The world-team mask selects the front tabard cross, both sides of the pennant cross and the shield
painted face. The back tabard, white cloth, horse, lance, shield metal and shadow stay neutral. The
Noesis GUI uses separate neutral/R-selection pairs and owner-aware palette composition. Red, blue
and yellow comparisons, mixed selection, non-local ownership and editor-owner changes remain visual
QA tasks.

Reproducible art sources remain in the frozen v2 job and the target-render/packing documents. Do not
resume or pack the stopped pre-v2 job. No visible game or desktop automation is permitted; the user
performs windowed QA. An offline validation, install audit or headless PASS is not the user's in-game
approval.
