# SH2 Hobilar: installed evidence and remaining gates

Updated 2026-09-23. `installed.json` records **0.8.12 GuiOnly** with the complete Hobilar atlas and
GUI art. Hidden headless run `output/headless-tests/20260923-033459-result.json` is the first passing
native Hobilar purchase/horse-receipt proof. It is automated batch evidence, not a claim that the
user has seen or accepted the unit in game. Ranger remains the first public release; Hobilar remains
development work on `dev`.

| Area | Evidence and current state | Remaining gate |
| --- | --- | --- |
| SH2 donor import | The pinned local Python `blendergranny` importer loads rider, horse, lance, shield, 13 rider/flag action pairings and seven horse actions. The first Knight-carrier atlas uses five clips: `lc_walk`, `lc_canter`, `lc_idle_1`, `lc_stationary_attack`, and `lc_death`. | Donor originals and importer remain local and ignored. Review additional actions before extending the five-clip mapping. |
| Finished art | The corrected target contains **944 unique direct renders** and **2,080 exact Knight names**: 1,568 normal and 512 `x` aliases. The validated v2 art has the smaller white pennant with team cross, front-only tabard cross, neutral/team-selectable shield face, narrower boots, smoothing, compact shadow and death-only pennant clearance. | User must judge 1× scale, direction parity, cadence, contrast, team regions and motion in the visible game. |
| Packed atlas | The validated v2 renders were strict-packed and installed as the private file-44 Hobilar atlas. `installed.json` records `HobilarAtlas/atlas.json`, `atlas.png`, and `atlas_m.png`; startup reports 1,568 normal plus 512 alternate frames. Vanilla atlas arrays remain unchanged. | Visible sprite selection and animation remain unapproved. Do not substitute the stopped pre-v2 bake. |
| GUI art | All **12** Hobilar neutral/mask PNGs are installed: normal/hover Barracks, editor, selected detail, and normal/hover selection shield pairs. The 14-slot Barracks contains seven native units, Ranger, Hobilar and five planned entries; the small editor popup contains Ranger and Hobilar only on the European Units tab. | User-visible Barracks/editor/detail/selection art, hover highlights, owner colours and actual ghost pixels still need QA. |
| Native purchase and horse receipt | Headless stamp `20260923-033459` is **PASS**. The paid request deducted exactly **30 gold, one spear and one leather armour**, changed unused horses **1→0**, transformed the reserved peasant into Knight carrier type 28, tagged exact typed global ID **16**, and retained an exact bidirectional link to stable **15/15**, slot **0**. The log then applied the private Hobilar sprite route to that exact unit. | This proves one batch purchase only. Save/load, cancellation/death cleanup, repeated purchases, live ordinary-Knight isolation and a user's visible purchase are separate gates. |
| Editor route | Hidden stamp `20260923-034631` is **PASS** for `editor-integration-combat`: two cards on the European Units tab, keyed Hobilar ghost arming, ordinary-Knight disarming and Ranger combat/audio regressions. The separate 0.8.12 `-HobilarEditor` stamp `20260923-041302` is **PASS** for `hobilar-editor-identity-save-load`. It placed Ranger/Archer and Hobilar/Knight pairs, verified distinct exact global IDs, saved the map and verified the same four identities after reload. The log applied the private Hobilar sprite to the placed unit. | The new fixture deliberately omits the combat audit. Visible ghost pixels, world motion and user placement still need QA. It does not prove purchased Hobilar save/load or the stable link after load. |
| Batch permission scope | The hidden recruitment fixture temporarily reasserted Knight mission permission across managed game-state refreshes, then restored all **580** captured arrays after the audit. This is fixture-only support for the generated headless map. | Do not infer mission availability changes in normal play. Hobilar still follows the real scenario's Knight permission. |
| Runtime identity | Installed code uses stable key `sh2:hobilar`, exact global-ID identity, private file-44 routing and a typed Knight-carrier route. The passing receipt reports `global=16`, `transformed=True`, `exactStableLink=True`, `slot=0` and `unusedHorses=0`; the separate editor save/load pass retained placed Hobilar global ID **10** and ordinary Knight global ID **12**. | Purchased-unit save/load identity and horse-link recovery are untested: the recruitment result explicitly reports `saveMarked=False`, `loadPost=False`, `identityAfterLoad=False`, and `linkAfterLoad=False`. |
| Ranger preservation | The 0.8.12 manifest records the approved Ranger atlas and Ranger audio pack as unchanged across the install. | Continue preserving those assets byte-for-byte unless the user opens a Ranger-specific issue. |
| Balance and later systems | The 30-gold price is still a purchase-plumbing value. The carrier currently inherits Knight health, damage, armour and speed. | Final exact-ID balance, Hobilar AI hiring and mount/dismount are pending. Do not change ordinary Knight tables. |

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
