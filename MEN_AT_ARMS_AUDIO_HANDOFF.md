# Men-at-Arms audio staging for Claude

Status 2026-09-24: donor clips and an event plan are staged **locally**. No Men-at-Arms
audio or unit is installed in DE. This is an offline source/format proof, not an
audible in-game test. Do not launch a visible game or interfere with the author's
desktop to complete this handoff.

## What SC2 actually uses

The installed SC2 `assets.v/scripts/sound/unit_speech_definitions.lua:54` assigns
`usp["Manatarms"] = Sound.Milspeech.Spear;`. Thus Men-at-Arms use the **Spear**
voice shared with SC2 Spearmen; there is no separate `milspeech_manatarms` bank.
Installed `assets/sound/milspeech.txt` lists its 23 events (IDs 625–647).
Installed English `assets/en.v/sound/en/milspeech_spear_def.fsb` is an FSB5 bank
with **56 named clips / 90.41 seconds**. It provides ten selection and ten move
lines, four attack-stronger and four attack-weaker lines, five moat lines, three
ladder lines, four cheers and the remaining command acknowledgements. It does
not have a recruit-specific event.

The installed `assets.v/definitions/animations.xml` places the original
Men-at-Arms walk/run footstep event `sfx/mil/footsteps/fs_manatarms` at 0.25 and
0.75 of each gait. Its attack-front clips use `sfx/mil/swish/sword` at 0.31,
0.29 and 0.27 seconds, with hit events at 0.37, 0.45 and 0.30 seconds. Its
borrowed Spearman throw has `sfx/gen/prj/spear/flight` at 0.56 seconds. These
are **SC2 animation times and event paths, not DE SFX IDs**. The 3D proof's
Lord-derived sword draw/sheath motions mark `sfx/mil/armor_misc/swordpull` at
1.10 seconds of a 2.0-second draw and `swordreplace` at 1.29 seconds of a
1.5-second sheath (`scripts/maa_draw_transition.py`). Treat their normalized
positions, 0.55 and 0.86, as sync candidates when the 2.5D motion is finalized.

## Private assets ready on this machine

Run `py -3.13 scripts/extract-men-at-arms-audio.py` to recreate the 56 private
`Spear_*.wav` clips and `manifest.json` in `output/men-at-arms-audio/`. It
reads the installed XOR-0x55 ZIP archive directly, checks the Manatarms voice
assignment and event table, and decodes with FMOD's **NOSOUND** output. No
playback call is made. The manifest records the source-bank hash, event IDs,
sample names, format, length, RMS/peak and per-WAV hashes. The current bank
SHA-256 is `352132c7fad9222ddbab5781cc10cfafdb0ca74e61eebba5d1f3a354bc01659c`.

The seven optional **draw/sheath effect** samples are staged with
`py -3.13 scripts/extract-men-at-arms-effects.py` into
`output/men-at-arms-audio/effects/`: four `sword_pull_01..04` and three
`sword_replace_01..03`, from the installed `assets/sound/sfx_military.fsb`.
The corresponding SC2 FMOD event IDs are 581/582. Its manifest pins the exact
bank and sample hashes. `scripts/inventory-sc2-sfx-samples.py` inventories
named military/projectile sample banks in NOSOUND mode if another effect needs
investigation; its result stays under ignored `output/`.

Both groups have local packed containers built with the existing
`scripts/build-voice-pack.py` format:

```powershell
py -3.13 scripts/build-voice-pack.py --input output/men-at-arms-audio --glob 'Spear_*.wav' --expect 56 --out output/men-at-arms-audio/MenAtArmsVoices.dat
py -3.13 scripts/build-voice-pack.py --input output/men-at-arms-audio/effects --glob 'MaaSfx_*.wav' --expect 7 --out output/men-at-arms-audio/effects/MenAtArmsEffects.dat
```

The voice DAT currently contains 56 clips (7,976,741 bytes); the effect DAT
contains seven clips (318,365 bytes). Both current reports have matching
container hashes. The packer chooses random nonces on each build, so compare
the DAT against its **same-run** `.json` report, not a hardcoded hash.
All decoded WAVs and both DATs are ignored donor audio; do not commit them or
ship loose source clips. `ASSETS.md` explains the project's asset and release
policy. No plugin file has been changed by these staging commands.

## Recommended exact-unit routing

First prove the Men-at-Arms' native carrier and its actual speech filenames in
the headless fixture (`MEN_AT_ARMS_RUNTIME_AUDIT.md` proposes Bedouin
Skirmisher type 82, **not yet validated**). The installed DE English speech
folder has `Bedouin_S1..6`, `Bedouin_M1..5`, `Bedouin_ATKS1..4`,
`Bedouin_ATKW1..4`, `Bedouin_Disband1`, and `Bedouin_Moat1..3`.
If the verified carrier queues those files, the existing
`VariantVoiceDefinition`/`RangerAudioRuntime.AddVariant` route can map those
six event families to `Spear_S`, `Spear_M`, `Spear_ATKS`, `Spear_ATKW`,
`Spear_DISBAND` and `Spear_MOAT`, respectively. Those donor groups have
10/10/4/4/1/5 clips. Keep unmatched native speech intact. This candidate
mapping is based on matching event semantics; **the carrier-to-prefix hook
still needs a headless native queue proof**. Choose a recruit acknowledgement
from a confirmed selection line only after the author listens to candidates;
there is no source-defined Men-at-Arms hire line.

| Men-at-Arms event | Candidate sound and implementation boundary |
| --- | --- |
| Spear throw | Retain the proven carrier's native projectile launch/flight/impact path if appropriate. The SC2 donor's flight timing is 0.56 s. Confirm a single sound at release and impact; do not add a second copy over the carrier's native effect. |
| Spear thrust | Use the DE spear/pike contact family, with impact only on an actual hit. DE's `FX_PIKE_HIT` is 186 for the audited Camel Lancer pike case (`runtime/UnitVariants.cs`); **do not assume** type 82 emits the same event without tracing it. |
| Draw and resheath | If DE has no equivalent native cue, use the seven locally staged SC2 samples through a private effects pack and the native SFX volume/position route. Queue one pull near normalized motion 0.55 and one replace near 0.86. These are SC2 source-timing candidates and require adjustment against the final sprite action. |
| Sword swing and stab | Use DE Swordsman-like swish 145, target-appropriate steel clashes 65/66 and weapon hit 188, once per real attack phase/hit. `runtime-research/RangerCombatAudioRuntime.cs` proves exact variant state/target filtering and 42-byte native command-16 queue readback. Do not give spear-only attacks a sword clang. |
| Shield block | The donor's `DEFEND_01/02` clips have no explicit sound event. Decide a block cue only after the block animation and actual defensive mechanic exist. A blocked steel impact may merit one native clang; never play a repeated free-standing shield noise merely because the pose changes. |
| Gait and pain/death | Start with the verified native DE carrier's ordinary movement and damage sounds. Consider dedicated SC2 footsteps only if an audible in-game comparison warrants the added pack/runtime work. |

The current variant melee sound helper handles Knight/Camel Lancer profiles,
not Bedouin Skirmisher; the Ranger clash helper handles Archer/Swordsman.
Neither automatically covers this Men-at-Arms. Extend an **exact tagged unit**
route with the chosen carrier's audited phase counters, damage callback and
native cue IDs. Preserve ordinary carrier sounds and prevent duplicate native
plus custom cues. Keep the sword/sheath clips separate from speech-channel
playback so effects obey SFX volume, positional attenuation and pause behavior.

## Claude's next acceptance gates

1. Prove the type-82 (or replacement) carrier's throw, melee, and speech queue
   paths in a silent headless fixture. Record native SFX IDs and phases for
   ordinary controls before adding any custom cue.
2. Register the packed 56-clip speech bank for only `shc2:men-at-arms`, and
   verify each of the six matching speech families plus unchanged ordinary
   carrier voices. A no-recruit-line fallback is preferable to guessing audio.
3. Map a sword cue to the real sword-held attack state and a spear cue to the
   spear-held state; log exact tagged unit ID, actual state phase, target and
   native queue record for each. Validate throw, sword attack, spear thrust,
   draw and sheathe without double sound. Add block audio only if block gameplay
   truly fires.
4. Package one hashed voice DAT and, only if used, the separate seven-clip
   effects DAT in the reversible Men-at-Arms install. Run the headless audio
   fixture first; the author then judges audible mix and chosen hire line in
   their own normal game session.
