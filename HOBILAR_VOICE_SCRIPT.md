# Hobilar — Knight voice script

Revision 2, 2026-10-03. Replaces the withdrawn custom-bank draft.

A practical British light horseman riding a rouncy. A bright, hearty voice with brisk, forceful answers.

Use short English replies, one to three spoken words, with quick, clipped delivery.
Do not stretch syllables, add words, or pause between clauses. Brackets are
nonspoken directions; each prompt has three cues. Each core line maps to an
existing carrier filename, preserving its suffix and capitalization.

## Selection

| New recording | Carrier slot | Recording prompt |
| --- | --- | --- |
| Hobilar_s1.wav | Knight_s1.wav | [very loud, firm projection, quick clipped delivery] Ready, sir! |
| Hobilar_s2.wav | Knight_s2.wav | [very loud, firm projection, quick clipped delivery] Orders? |
| Hobilar_s3.wav | Knight_s3.wav | [very loud, firm projection, quick clipped delivery] Your command? |
| Hobilar_s4.wav | Knight_s4.wav | [very loud, firm projection, quick clipped delivery] Awaiting orders! |
| Hobilar_s5.wav | Knight_s5.wav | [very loud, firm projection, quick clipped delivery] Saddled and ready! |
| Hobilar_s6.wav | Knight_s6.wav | [very loud, firm projection, quick clipped delivery] Where to, sir? |

## Movement

| New recording | Carrier slot | Recording prompt |
| --- | --- | --- |
| Hobilar_m1.wav | Knight_m1.wav | [very loud, firm projection, quick clipped delivery] Riding out! |
| Hobilar_m2.wav | Knight_m2.wav | [very loud, firm projection, quick clipped delivery] At once! |
| Hobilar_m3.wav | Knight_m3.wav | [very loud, firm projection, quick clipped delivery] We ride! |
| Hobilar_m4.wav | Knight_m4.wav | [very loud, firm projection, quick clipped delivery] No way through! |
| Hobilar_m5.wav | Knight_m5.wav | [very loud, firm projection, quick clipped delivery] Any distance, sir! |

## Attack commands

| New recording | Carrier slot | Recording prompt |
| --- | --- | --- |
| Hobilar_ATKW1.wav | Knight_ATKW1.wav | [shouted at full volume, forceful projection, quick clipped delivery] Ride them down! |
| Hobilar_ATKW2.wav | Knight_ATKW2.wav | [shouted at full volume, forceful projection, quick clipped delivery] Run them through! |
| Hobilar_ATKW3.wav | Knight_ATKW3.wav | [shouted at full volume, forceful projection, quick clipped delivery] Charge! |
| Hobilar_ATKW4.wav | Knight_ATKW4.wav | [shouted at full volume, forceful projection, quick clipped delivery] No mercy! |

## Disband

| New recording | Carrier slot | Recording prompt |
| --- | --- | --- |
| Hobilar_Disband1.wav | Knight_Disband1.wav | [loud and projected, disappointed and uncertain, brief clipped delivery] Home, then... |

## Moat responses

| New recording | Carrier slot | Recording prompt |
| --- | --- | --- |
| Hobilar_Moat1.wav | Knight_Moat1.wav | [very loud, firm projection, quick clipped delivery] I don't dig! |
| Hobilar_Moat2.wav | Knight_Moat2.wav | [very loud, firm projection, quick clipped delivery] Ask the footmen! |
| Hobilar_Moat3.wav | Knight_Moat3.wav | [very loud, firm projection, quick clipped delivery] Riders don't dig! |

M1–M3 acknowledge ordinary movement. M4 refuses an inaccessible destination;
M5 acknowledges a long-distance move. Gait changes do not add voice commands.
Attack barks answer orders, not individual hits. No victory or pain bank is added.

## Separate recruitment reply

| New recording | Source | Recording prompt |
| --- | --- | --- |
| Hobilar_Recruit1.wav | Custom recruitment callback; not a carrier slot | [very loud, firm projection, quick clipped delivery] Saddled and ready! |

## Scope and evidence

19 native replacements, plus one separate recruitment reply.
No separate walking-pace command or MountedMelee bank. Knight ATKS1–4 are table entries without installed WAVs; the targeted-attack caller selects ATKW for Knight type 28. Preserve the existing donor bank and its routing; these are replacement recording drafts only.

The carrier's installed WAV inventory and native speech column were read from
the pinned DE install without launching the game. Reproduce the table/file audit
with scripts/audit-voice-carriers.py; local evidence is in
output/voice-carrier-audit/. New wording is for author review. Nothing is
recorded or installed by this document. Previously generated takes stay intact.
