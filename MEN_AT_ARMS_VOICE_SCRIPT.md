# Men at Arms — Bedouin Skirmisher voice script

Revision 2, 2026-10-03. Replaces the withdrawn custom-bank draft.

An ordinary seasoned British infantryman: hearty, direct and practical. Answer loudly and promptly.

Use short English replies, one to three spoken words, with quick, clipped delivery.
Do not stretch syllables, add words, or pause between clauses. Brackets are
nonspoken directions; each prompt has three cues. Each core line maps to an
existing carrier filename, preserving its suffix and capitalization.

## Selection

| New recording | Carrier slot | Recording prompt |
| --- | --- | --- |
| MenAtArms_S1.wav | Bedouin_S1.wav | [very loud, firm projection, quick clipped delivery] Orders, sir? |
| MenAtArms_S2.wav | Bedouin_S2.wav | [very loud, firm projection, quick clipped delivery] Ready, my lord! |
| MenAtArms_S3.wav | Bedouin_S3.wav | [very loud, firm projection, quick clipped delivery] Your command? |
| MenAtArms_S4.wav | Bedouin_S4.wav | [very loud, firm projection, quick clipped delivery] Awaiting orders! |
| MenAtArms_S5.wav | Bedouin_S5.wav | [very loud, firm projection, quick clipped delivery] Ready, sir! |
| MenAtArms_S6.wav | Bedouin_S6.wav | [very loud, firm projection, quick clipped delivery] Where to? |

## Movement

| New recording | Carrier slot | Recording prompt |
| --- | --- | --- |
| MenAtArms_M1.wav | Bedouin_M1.wav | [very loud, firm projection, quick clipped delivery] Moving out! |
| MenAtArms_M2.wav | Bedouin_M2.wav | [very loud, firm projection, quick clipped delivery] At once, sir! |
| MenAtArms_M3.wav | Bedouin_M3.wav | [very loud, firm projection, quick clipped delivery] Onward! |
| MenAtArms_M4.wav | Bedouin_M4.wav | [very loud, firm projection, quick clipped delivery] Can't get there! |
| MenAtArms_M5.wav | Bedouin_M5.wav | [very loud, firm projection, quick clipped delivery] We'll march it! |

## Attack commands

| New recording | Carrier slot | Recording prompt |
| --- | --- | --- |
| MenAtArms_ATKS1.wav | Bedouin_ATKS1.wav | [shouted at full volume, forceful projection, quick clipped delivery] Stand and fight! |
| MenAtArms_ATKS2.wav | Bedouin_ATKS2.wav | [shouted at full volume, forceful projection, quick clipped delivery] Break their ranks! |
| MenAtArms_ATKS3.wav | Bedouin_ATKS3.wav | [shouted at full volume, forceful projection, quick clipped delivery] Drive them back! |
| MenAtArms_ATKS4.wav | Bedouin_ATKS4.wav | [shouted at full volume, forceful projection, quick clipped delivery] No fear, lads! |
| MenAtArms_ATKW1.wav | Bedouin_ATKW1.wav | [shouted at full volume, forceful projection, quick clipped delivery] Cut them down! |
| MenAtArms_ATKW2.wav | Bedouin_ATKW2.wav | [shouted at full volume, forceful projection, quick clipped delivery] No mercy! |
| MenAtArms_ATKW3.wav | Bedouin_ATKW3.wav | [shouted at full volume, forceful projection, quick clipped delivery] Have at them! |
| MenAtArms_ATKW4.wav | Bedouin_ATKW4.wav | [shouted at full volume, forceful projection, quick clipped delivery] Finish them! |

## Disband

| New recording | Carrier slot | Recording prompt |
| --- | --- | --- |
| MenAtArms_Disband1.wav | Bedouin_Disband1.wav | [loud and projected, disappointed and uncertain, brief clipped delivery] Home, then... |

## Moat responses

| New recording | Carrier slot | Recording prompt |
| --- | --- | --- |
| MenAtArms_Moat1.wav | Bedouin_Moat1.wav | [very loud, firm projection, quick clipped delivery] Digging, sir! |
| MenAtArms_Moat2.wav | Bedouin_Moat2.wav | [very loud, firm projection, quick clipped delivery] Shovels ready! |
| MenAtArms_Moat3.wav | Bedouin_Moat3.wav | [very loud, firm projection, quick clipped delivery] Into the mud! |

M1–M3 acknowledge ordinary movement. M4 refuses an inaccessible destination;
M5 acknowledges a long-distance move. Gait changes do not add voice commands.
Attack barks answer orders, not individual hits. No victory or pain bank is added.

## Separate recruitment reply

| New recording | Source | Recording prompt |
| --- | --- | --- |
| MenAtArms_Recruit1.wav | Custom recruitment callback; not a carrier slot | [very loud, firm projection, quick clipped delivery] Reporting for duty! |

## Scope and evidence

23 native replacements, plus one separate recruitment reply.
Carrier 82 is the existing proposed Bedouin Skirmisher carrier, not a completed Men-at-Arms implementation. Do not record until that carrier and moat capability are confirmed. If he cannot dig, replace these same three Moat slots with refusals. No invented walking, SpearThrow, SpearMelee or SwordMelee banks; native ATKS/ATKW attack replies work for his weapons without announcing a weapon change.

The carrier's installed WAV inventory and native speech column were read from
the pinned DE install without launching the game. Reproduce the table/file audit
with scripts/audit-voice-carriers.py; local evidence is in
output/voice-carrier-audit/. New wording is for author review. Nothing is
recorded or installed by this document. Previously generated takes stay intact.
