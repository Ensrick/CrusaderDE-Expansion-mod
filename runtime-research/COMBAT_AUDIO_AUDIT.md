# Ranger steel-clash correction and validation

## Concrete defects found in the previous implementation

1. `NativeRangerRecruitment.UpdateArcherState` returned before its `ArcherStateExecuting` event whenever the gameplay `CanInteract()` predicate was false. The editor accepts unit placement through `CanEdit()` and can run natural fights without `OnStartMap` setting `inMap`. The user's current `BepInEx/LogOutput.log` contains Ranger editor placements and combat damage but no “Ranger session ready” or “Ranger save loaded” marker. Thus the installed sound helper never received those editor fight steps. The earlier `20260921-000107` test exercised loaded gameplay only.
2. The copied Swordsman steel-clash filter excludes native type22 (Archer), which is the Ranger's carrier. Consequently Ranger→Ranger never qualified. Stock Swordsman→Ranger also failed its own original type filter. This is an exact target-class issue, not a missing sound asset.
3. The earlier test observed one call into `2960`; it did not read back its native queue record, did not include Ranger targets, and did not compare a stock Swordsman pairing.

## Native evidence

Audited installed `CrusaderDE.dll` SHA256: `FBCB93195FC7EFCA9BDAC5204852EFDD76F9818F59A6711750D77C9CEF2831E2`.

- `native-decomp-1483f0.txt`: Swordsman FSM, `void(void)`, reads current unit RVA`9302C4`. In state106 and an actual animation advance, counter4 queues SFX145 (swish); counter5 queues65 for primary or66 for alternate. Primary target mask is `0xA00008000001F` shifted by `targetType-24`; alternate permits24–28 or73. Both exclude22 and include27 (Swordsman).
- `native-decomp-13f540.txt`: Archer state106 emits target pain at counter4, but no sword/punch weapon sound. Archer projectile impact148 belongs to the separate projectile damage path. Its bow sound5 and target pain remain native.
- The common unit loop advances `AnimationTimer` and sets `GameUnit+0x4C` before the FSM. This flag means animation advanced this step, not visibility. Pre-FSM counters are therefore the actual counters used by stock effects.
- `native-decomp-1a41e0.txt`: `2960` calls `1A41E0`, which appends an unconditional positional sound record to return-queue descriptor RVA`A98820`. Descriptor offset0 is the buffer pointer; offset8 is its count. Each record is42bytes: command WORD16 at0; tileX/Y WORDs at2/4; SFX ID at6; volume/pan WORDs `-1` at`0x16/0x18`; positional mode0 at`0x1A`.
- Managed `GameMap.cs` command16 consumes that original queue record and applies camera attenuation before `SFXManager.playSound`. A silent headless run verifies queue delivery, not audible playback or subjective mixing.

## Implemented correction

- Added a separate optional `canObserveUnitState` predicate to the Archer observer. Parent wires `CanInteract() || CanEdit()`. Purchases and recruitment rally mutations retain the original gameplay-only predicate; multiplayer still falls straight through native.
- Ranger attackers classify an exact tagged Ranger defender as sword-bearing **only for selecting an SFX ID**. No native type, damage, target, animation timer, movement or combat table is changed.
- A fingerprint-checked, rooted Swordsman FSM detour invokes its original exactly once. It supplements only the missing counter5 steel clash against an exact tagged Ranger22. Stock ordinary-versus-ordinary behavior stays original. Native Swordsman swishes and ordinary clangs are merely observed for the baseline.
- Custom sound counters increment only after the expected command16 record is read back from the real native buffer with matching ID/position and original positional flags. Stock Swordsman effects are captured from the original FSM's queue delta. No direct managed sound playback bypass is used.
- Deduplication now records a phase only after the animation-advanced flag is true, avoiding a suppressed later advance if the same counter was first observed without that flag.

## Expanded disposable headless acceptance

`HeadlessCombatAudioAudit` creates eight fresh soldiers with stock spawn/tribe APIs and reciprocal stock attack orders:

| Pair | Required evidence |
|---|---|
| Ranger ↔ Swordsman | Repeated native145; both65 and66 from Ranger; stock Swordsman145 plus exact-Ranger-defender65/66 |
| Ranger ↔ Ranger | Repeated145 and both65/66 from each exact Ranger |
| Swordsman ↔ Swordsman | Original native145 and both65/66 from both actors; zero custom effects |
| Ordinary Archer ↔ Swordsman | Actual ordinary melee steps; zero custom Archer effects; original Swordsman swishes, no invented steel target classification |

Each record must carry the pair's exact source/target global IDs, actual phase, actual animation-advance flag, native tile position and queue index. Both original paid recruits remain outside these fights; their identities and wounded HP are verified unchanged afterward. Only the eight added audit actors are deleted through the stock native deletion API before the separate visual-motion test. No AI-state, timer, position or HP repair is used.

Source build: succeeded with0warnings/0errors. Initial expanded run `output/headless-tests/20260921-011403-result.json` passed the paid recruitment, balance, voice and save/load stages, then failed its strict fixture-target guard: disposable Swordsman17 acquired existing peasant13 instead of ordinary Archer16. No native sound record had yet been accepted, so that run neither proved nor disproved the corrected sound route. The corrected fixture separates new pair anchors by at least35tiles from **all** existing live/initializing units, waits8native ticks before constructing and verifying explicit tribes, and excludes pre-order callbacks from acceptance. Exact source/target identity checks remain unchanged. Subsequent four-pair gameplay/editor passes are recorded below; no game was launched or installed by this subagent.

## Fresh-editor regression stage

`HeadlessEditorCombatAudit.cs` now runs on the **existing unsaved** editor fixture, immediately after strict sprite/palette checks and before its first save/reload. This distinction is required: a `.map` reload raises `OnLoadSave`, setting the gameplay session flag and masking the original gate failure. Merely creating another map afterward does not clear that managed flag; run `20260921-012820` correctly rejected that earlier test arrangement instead of producing a false pass.

The corrected helper requires actual `CanInteract=false`, `CanEdit=true` and native editor mode throughout the natural fights. `HeadlessEditorTest` asynchronously owns/ticks/disposes it through optional `createFreshCombatAudit`, and cannot pass without verified Ranger steel command16 records under those gates. The four-pair helper removes only its eight disposable actors, verifies the original editor-placed unit HP/global IDs, and the parent editor fixture independently verifies all original unit/building identities before resuming save/reload, both barracks placement orders and custom deletion. No predicate is manually forced and no native combat state is patched.

## Corrected gameplay sound proof

The corrected parent-controlled run `20260921-011921` reached `RANGER_COMBAT_AUDIO_AUDIT_PASS` (BepInEx line5055 while the subsequent visual stage was still running). This is a passed **audio substage**, independent of the later visual death result:

- Ranger14/global40→Swordsman15/global41: three145 swishes, two65 clashes and one66 clash, all custom; reverse stock Swordsman produced its own two145 swishes plus the two missing Ranger-defender clashes (65 and66).
- Ranger18/global44↔Ranger19/global45: each produced three145 swishes, two65 clashes and one66 clash against the exact opposite global.
- Stock Swordsman20/global46↔Swordsman21/global47: each produced two145 swishes, one65 and one66 from the original native FSM; **zero custom effects**.
- Ordinary Archer16/global42 took23 actual melee animation steps and received **zero custom records**. Its Swordsman opponent retained two ordinary swishes and no invented steel clang against Archer22.
- Every accepted event was read from a native command16 record with its exact phase and tile coordinates. Original paid recruits' globals and wounded HP remained unchanged. All eight disposable actors were then deleted through the native API.

Silent native queue evidence does not constitute an audible playback/mixing assessment.

## Fresh-editor sound proof

Run `20260921-013223` directly reproduced the original gate condition before the first editor save/reload: its line1141 records `CanInteract=false`, `CanEdit=true`, native editor mode and MEMode1. Lines6876–6877 record the full four-pair native-queue PASS and **15verified Ranger steel-clash records** while those gates remained in force. Ranger↔Swordsman and Ranger↔Ranger each emitted both65 and66. The ordinary Archer executed48natural melee animation steps with zero custom sound records; both stock Swordsman controls emitted only their original native145/65/66 records. Original editor-placed unit HP/global IDs were preserved, the eight temporary actors were deleted natively, and the regular editor fixture resumed its save/reload/building checks.

The passed fresh-editor stage validates the observer-gate correction independently of loaded-gameplay behavior. No game or audible playback was launched by this subagent; the parent ran the isolated `-nosound` batch fixture.

Final run result: `output/headless-tests/20260921-013223-result.json` is `pass=true`, scope`editor-integration-combat`. The complete chain passed, including96Ranger+96ordinary real-stock sprite cases,144palette cases with8distinct owner colors, fresh-editor combat, native ordinary registry, both building placement orders, custom deletion, and exact editor map save/reload identities.

## Historical hit16 extended-recovery sound acceptance

The later Ranger alternate-recovery change extends phases4–5 to 16 native updates each. Its sound helper preserves the original clang time by queuing66 during phase4 at native elapsed4, once per exact unit global/target global/phase-start clock, and suppressing the later phase5 duplicate. Primary effects and stock Swordsman timings retain their existing paths.

Both `output/headless-tests/20260921-120947-result.json` (full gameplay/audio/motion) and `output/headless-tests/20260921-121216-result.json` (fresh unsaved editor) passed. In each run, all three Ranger attackers across Ranger↔Swordsman and Ranger↔Ranger produced one actual command16 recovery clang with the required phase4/delay15/elapsed4 context. All four natural fight pairs passed; ordinary Archers emitted zero custom effects and retained live delay3 in 84 gameplay checks and 81 editor checks. Stock Swordsman controls retained only native effects.

The gameplay run additionally measured a complete 48-update alternate cycle with 32-update recovery, ordered 24 donor poses and 4 observed updates of the final pose. Native damage intervals remained exactly one update apart for 30 recovery, 62 Ranger baseline and 98 ordinary-Archer intervals. Details are in `MELEE_RECOVERY_NATIVE_AUDIT.md`.

These were silent parent-controlled batch tests. Actual native sound queue records are verified; audible playback and mixing were not played or evaluated.

## Final hit8 installation acceptance

The final balanced atlas resamples the alternate donor clip around hitSample8 instead of16, giving 8 lead-in poses and 16 recovery poses at 2 native updates each. The native 16-update lead-in, 32-update recovery, 48-update cycle and phase4+4-update clang timing are unchanged. This art/selector contract is explicit in atlas metadata and does not change the combat-audio helper's native timing.

The matched final DLL/atlas passed gameplay `output/headless-tests/20260921-123309-result.json` and fresh editor `output/headless-tests/20260921-123448-result.json`. Each run verified all four natural fight pairs and exactly one recovery-timed command16 clang66 from each of its three Ranger attackers. The gameplay log records phase4, variant1, delay15 and elapsed4 for all three records (lines4091/4104/4121). The ordinary Archer retained native delay3 in 84 checks in each run and emitted zero custom effects; stock Swordsman controls emitted only native effects. Neither run accepted a delayed phase5 duplicate.

The final gameplay renderer observed all 24 ordered alternate poses over 48/32 updates, including the hit8 contract's 2-update final-pose hold. Actual damage intervals were 30 recovery, 63 Ranger baseline and 98 ordinary control, all exactly one native update. The editor also passed 96 Ranger/96 ordinary sprite cases, 144 native-palette cases with 8 distinct colors, exact identities and building/save/load checks under the fresh-editor observer gates.

The older hit16 evidence above remains historical; the final hit8 pair is the installed-version acceptance. Both final runs were silent. Native queue delivery was measured, while audible playback/mixing was not evaluated.
