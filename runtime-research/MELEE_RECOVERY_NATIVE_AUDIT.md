# Ranger alternate melee recovery: native audit

The correction lengthens only an exact tagged Ranger's alternate melee recovery. It does not change the Archer damage table, native hit calculation, movement clock, or other unit types. Static evidence below is for installed `CrusaderDE.dll` SHA256 `FBCB93195FC7EFCA9BDAC5204852EFDD76F9818F59A6711750D77C9CEF2831E2`. The gameplay and fresh-editor acceptance runs below passed.

## Native timing and damage

`native-decomp-182b00.txt:669` increments each eligible unit's animation clock, then advances the phase only when `lastClock + delay < currentClock`. Thus delay3 means four native unit updates per phase; delay15 means sixteen. The same loop calls `195170` at line755 before the unit-type FSM at line775, regardless of whether the animation-advanced flag is set.

`native-decomp-195170.txt:382` resets the phase when entering melee, but neither its target acquisition nor its damage eligibility reads the animation phase, delay, clock or animation-advanced flag. At line390 it calls `199110(attacker,target,0)`. `native-decomp-199110.txt:27` resolves zero/default damage from the attacker/defender table and subtracts the result at line52. There is no animation-phase gate in that calculation. Lengthening recovery therefore does not defer native melee damage calls while the target remains valid.

`native-decomp-13f540.txt:928` is Archer state106. It writes delay3 on every call, calls the target's `196D30` pain/material feedback at phase4 only when animation advanced, chooses the primary or alternate pose table, and increments the variant/reset phase at the table end. `196D30` is a sound-only routine, not the damage function. `1853F0` at the table end resumes the previous order only if the attacker no longer has a target; it does not apply a hit.

The intended exact-Ranger alternate timing is:

| Phases | Native delay | Duration |
|---|---:|---:|
| 0–3, windup/strike | 3 | 16 native unit updates |
| 4–5, recovery | 15 | 32 native unit updates |
| Full alternate cycle | — | 48 native unit updates |

The primary twelve-phase cycle remains 48 updates. A post-FSM observer must reapply delay15 while state106/alternate1/phase4–5 still match; setting it only once would be overwritten by the native FSM's delay3 assignment.

## State exit and identity requirements

The recovery helper must retain the exact unit global ID, reject ordinary Archer instances and multiplayer, and write only the per-instance delay. On leaving its tracked recovery it may restore3 only if the current value is still15. In particular, `native-decomp-199110.txt:122–124` explicitly resets lastClock/currentClock, phase0 and delay2 on death. Replacing that native2 with3 would slow the death sequence incorrectly. Other native state changes and slot reuse must also retain their own writes.

Editor observation uses the existing separate `CanInteract() || CanEdit()` observer gate. Recruitment and other gameplay mutation gates stay unchanged. No new native detour is necessary: the existing audited Archer FSM detour supplies the pre/post observer context.

## Preserving original steel-clash timing

The existing Ranger weapon sound uses the stock Swordsman schedule: swish145 at phase4 and clang65/66 at phase5. After extending alternate phase4 to sixteen updates, waiting for phase5 would delay clang66 by twelve updates.

`RangerCombatAudioRuntime` instead observes the original per-unit clock and queues the alternate66 at phase4 with `currentClock - lastClock == 4` and live delay15. It retains exact unit global, target global and phase-start clock to emit once; it suppresses the later phase5 duplicate. Primary Ranger effects, stock Swordsman effects and ordinary Archer behavior keep their original paths. This observer does not change clocks, phases, targets or damage.

`HeadlessCombatAudioAudit` reads the actual native command16 queue record. A recovery-timed record must prove exact source/target globals, state106, alternate1, phase4, live delay15, elapsed4, SFX66 and native tile coordinates. If an actor exhibits extended recovery, its steel-clash acceptance additionally requires this timed record. A phase5 clang with delay15 fails the audit as a duplicate/late sound. The ordinary Archer must retain live delay3 throughout positive melee phases; phase0's first entry is excluded because it occurs before the native FSM replaces the prior state's delay. The four natural fight pairs and ordinary Archer/stock Swordsman controls remain required.

Combined source build passed with 0 warnings/errors using `dotnet build runtime/RangerPrototype.csproj -v:q --no-restore`.

## Historical hit16 runtime acceptance

`output/headless-tests/20260921-120947-result.json` passed the full gameplay/recruitment/audio/motion chain. A complete naturally executed alternate cycle measured **48 native updates total, 32 in recovery**. All 24 donor poses appeared in order during that one cycle; the final pose remained observed for 4 updates before transition. Actual native melee damage intervals stayed exactly one update apart: 30 recovery intervals, 62 Ranger baseline intervals and 98 ordinary-Archer intervals. Ranger and ordinary death each produced all 24 fall poses and a corpse, retaining native death delay2.

The three Ranger attackers across Ranger↔Swordsman and Ranger↔Ranger each produced one verified recovery-timed clang66 at phase4/elapsed4. The ordinary Archer retained delay3 in 84 live checks, with zero custom effects; stock Swordsman controls retained native effects only. No delayed phase5 duplicate was accepted.

`output/headless-tests/20260921-121216-result.json` also passed the fresh unsaved editor chain with actual `CanInteract=false`/`CanEdit=true`. Its three Ranger attackers each produced the same correctly timed recovery clang; the ordinary Archer retained delay3 in 81 checks. Sprite/palette isolation, original identities, building coexistence/deletion and editor save/reload also passed.

Both parent-controlled runs used silent batch mode. Native queue delivery and measured rendered poses are verified; audible playback/mixing and subjective smoothness were not assessed by these tests.

## Final hit8 resampling and matched installation

The final balanced atlas keeps the same 24-pose count and private IDs but resamples their source times: the donor's 0.5-second strike marker is now sample8 rather than sample16, and sample23 remains the full 1.1666667-second endpoint. `atlas.json` declares `alternateMeleeHitSample:8`; absent metadata retains the historical hit16 contract. The matching selector maps native phases0–3 to samples0–7 and phases4–5 to samples8–23. Every sample now receives 2 native updates, giving the recovery 16 distinct poses instead of 8 without changing its 32-update duration or the full 48-update cycle. The earlier 4-update final-pose observation is specific to hit16; the expected final hold for hit8 is 2 updates.

The matched final DLL and balanced atlas passed `output/headless-tests/20260921-123309-result.json`, scope `gameplay-recruitment-audio-motion`. The log explicitly loaded hitSample8 and measured an ordered 24-pose cycle with **48 total/32 recovery updates and final pose held for 2 updates**. Native damage remained once per update across 30 recovery, 63 Ranger baseline and 98 ordinary-Archer intervals. All three Ranger attackers emitted exactly one accepted recovery-timed clang; the ordinary Archer retained delay3 in 84 checks. Both original recruits showed all 24 death poses and native delay2, and ended as corpses. Paid construction/recruitment, shortages, balance, exact identity, rally origins and wounded save/load checks also passed.

The same installation passed `output/headless-tests/20260921-123448-result.json`, scope `editor-integration-combat`: 96 Ranger/96 ordinary sprite cases, 144 palette/transparency cases with 8 distinct native colors, both barracks placement orders, custom deletion and map save/reload. Fresh unsaved editor fights retained actual `CanInteract=false`/`CanEdit=true`; each of the three Ranger attackers produced its timed recovery clang, with 84 ordinary delay3 checks and zero ordinary custom effects.

The final results supersede the historical hit16 run as proof of the installed sampling contract. They remain silent native-queue/render observations, not audible mixing or user approval of animation feel.
