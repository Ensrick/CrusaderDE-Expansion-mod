# Ranger — Archer voice script

Revision 2, 2026-10-03. Replaces the withdrawn custom-bank draft.

A seasoned British bowman. A lean, decisive voice with sharp, strongly projected answers.

Use short English replies, one to three spoken words, with quick, clipped delivery.
Do not stretch syllables, add words, or pause between clauses. Brackets are
nonspoken directions; each prompt has three cues. Each core line maps to an
existing carrier filename, preserving its suffix and capitalization.

## Selection

| New recording | Carrier slot | Recording prompt |
| --- | --- | --- |
| Ranger_s1.wav | Arch_s1.wav | [very loud, firm projection, quick clipped delivery] Orders, sir? |
| Ranger_s2.wav | Arch_s2.wav | [very loud, firm projection, quick clipped delivery] Ready, my lord! |
| Ranger_s3.wav | Arch_s3.wav | [very loud, firm projection, quick clipped delivery] Your command? |
| Ranger_s4.wav | Arch_s4.wav | [very loud, firm projection, quick clipped delivery] Awaiting orders! |
| Ranger_s5.wav | Arch_s5.wav | [very loud, firm projection, quick clipped delivery] Ready, sir! |
| Ranger_s6.wav | Arch_s6.wav | [very loud, firm projection, quick clipped delivery] Where to? |

## Movement

| New recording | Carrier slot | Recording prompt |
| --- | --- | --- |
| Ranger_m1.wav | Arch_m1.wav | [very loud, firm projection, quick clipped delivery] Moving out! |
| Ranger_m2.wav | Arch_m2.wav | [very loud, firm projection, quick clipped delivery] On my way! |
| Ranger_m3.wav | Arch_m3.wav | [very loud, firm projection, quick clipped delivery] Leaving now! |
| Ranger_m4.wav | Arch_m4.wav | [very loud, firm projection, quick clipped delivery] Can't get there! |
| Ranger_m5.wav | Arch_m5.wav | [very loud, firm projection, quick clipped delivery] A long march! |

## Attack commands

| New recording | Carrier slot | Recording prompt |
| --- | --- | --- |
| Ranger_ATKA1.wav | Arch_ATKA1.wav | [shouted at full volume, forceful projection, quick clipped delivery] Arrows away! |
| Ranger_ATKH1.wav | Arch_ATKH1.wav | [shouted at full volume, forceful projection, quick clipped delivery] We shall fight! |
| Ranger_ATKM1.wav | Arch_ATKM1.wav | [shouted at full volume, forceful projection, quick clipped delivery] Arrows ready! |
| Ranger_ATKM2.wav | Arch_ATKM2.wav | [shouted at full volume, forceful projection, quick clipped delivery] Nock arrows! |
| Ranger_ATKM3.wav | Arch_ATKM3.wav | [shouted at full volume, forceful projection, quick clipped delivery] Find their hearts! |
| Ranger_ATKM4.wav | Arch_ATKM4.wav | [shouted at full volume, forceful projection, quick clipped delivery] Take steady aim! |
| Ranger_ATKNT.wav | Arch_ATKNT.wav | [very loud, firm projection, quick clipped delivery] Can't target him! |
| Ranger_ATK_EQP1.wav | Arch_ATK_EQP1.wav | [shouted at full volume, forceful projection, quick clipped delivery] Light them up! |
| Ranger_Light_Pitch1.wav | Arch_Light_Pitch1.wav | [very loud, firm projection, quick clipped delivery] Burn the pitch! |

## Disband

| New recording | Carrier slot | Recording prompt |
| --- | --- | --- |
| Ranger_Disband1.wav | Arch_Disband1.wav | [loud and projected, disappointed and uncertain, brief clipped delivery] Home, then... |

## Moat responses

| New recording | Carrier slot | Recording prompt |
| --- | --- | --- |
| Ranger_Moat1.wav | Arch_Moat1.wav | [very loud, firm projection, quick clipped delivery] Digging, sir! |
| Ranger_Moat2.wav | Arch_Moat2.wav | [very loud, firm projection, quick clipped delivery] Into the moat! |
| Ranger_Moat3.wav | Arch_Moat3.wav | [very loud, firm projection, quick clipped delivery] Shovels ready! |

M1–M3 acknowledge ordinary movement. M4 refuses an inaccessible destination;
M5 acknowledges a long-distance move. Gait changes do not add voice commands.
Attack barks answer orders, not individual hits. No victory or pain bank is added.

## Separate recruitment reply

| New recording | Source | Recording prompt |
| --- | --- | --- |
| Ranger_Recruit1.wav | Custom recruitment callback; not a carrier slot | [very loud, firm projection, quick clipped delivery] Ready for duty! |

## Scope and evidence

24 native replacements, plus one separate recruitment reply.
Use the Archer's native categories, including its separate targeting refusal and pitch/equipment orders. No invented FootWalk or separate SwordMelee bank. This is a command-mapped replacement proposal, not a replacement of the preserved 65-clip approved donor bank. Moat/pitch replies belong only to their native work/fire commands; a script does not enable an ability.

The carrier's installed WAV inventory and native speech column were read from
the pinned DE install without launching the game. Reproduce the table/file audit
with scripts/audit-voice-carriers.py; local evidence is in
output/voice-carrier-audit/. New wording is for author review. Nothing is
recorded or installed by this document. Previously generated takes stay intact.
