# Knight Champion — Knight voice script

Revision 2, 2026-10-03. Replaces the withdrawn custom-bank draft.

A zealous, lordly British knight. Project from the chest and answer sharply. Keep the voice proud and forceful.

Use short English replies, one to three spoken words, with quick, clipped delivery.
Do not stretch syllables, add words, or pause between clauses. Brackets are
nonspoken directions; each prompt has three cues. Each core line maps to an
existing carrier filename, preserving its suffix and capitalization.

## Selection

| New recording | Carrier slot | Recording prompt |
| --- | --- | --- |
| KnightChampion_s1.wav | Knight_s1.wav | [very loud, firm projection, quick clipped delivery] My lord? |
| KnightChampion_s2.wav | Knight_s2.wav | [very loud, firm projection, quick clipped delivery] Your command? |
| KnightChampion_s3.wav | Knight_s3.wav | [very loud, firm projection, quick clipped delivery] Awaiting orders! |
| KnightChampion_s4.wav | Knight_s4.wav | [very loud, firm projection, quick clipped delivery] Ready, sire! |
| KnightChampion_s5.wav | Knight_s5.wav | [very loud, firm projection, quick clipped delivery] Speak, my lord! |
| KnightChampion_s6.wav | Knight_s6.wav | [very loud, firm projection, quick clipped delivery] Command me! |

## Movement

| New recording | Carrier slot | Recording prompt |
| --- | --- | --- |
| KnightChampion_m1.wav | Knight_m1.wav | [very loud, firm projection, quick clipped delivery] We ride! |
| KnightChampion_m2.wav | Knight_m2.wav | [very loud, firm projection, quick clipped delivery] At once, sire! |
| KnightChampion_m3.wav | Knight_m3.wav | [very loud, firm projection, quick clipped delivery] To horse! |
| KnightChampion_m4.wav | Knight_m4.wav | [very loud, firm projection, quick clipped delivery] No passage, sire! |
| KnightChampion_m5.wav | Knight_m5.wav | [very loud, firm projection, quick clipped delivery] Any distance, sire! |

## Attack commands

| New recording | Carrier slot | Recording prompt |
| --- | --- | --- |
| KnightChampion_ATKW1.wav | Knight_ATKW1.wav | [shouted at full volume, forceful projection, quick clipped delivery] God wills it! |
| KnightChampion_ATKW2.wav | Knight_ATKW2.wav | [shouted at full volume, forceful projection, quick clipped delivery] For your honour! |
| KnightChampion_ATKW3.wav | Knight_ATKW3.wav | [shouted at full volume, forceful projection, quick clipped delivery] Charge! |
| KnightChampion_ATKW4.wav | Knight_ATKW4.wav | [shouted at full volume, forceful projection, quick clipped delivery] Cut them down! |

## Disband

| New recording | Carrier slot | Recording prompt |
| --- | --- | --- |
| KnightChampion_Disband1.wav | Knight_Disband1.wav | [loud and projected, disappointed and uncertain, brief clipped delivery] Leave now, sire? |

## Moat responses

| New recording | Carrier slot | Recording prompt |
| --- | --- | --- |
| KnightChampion_Moat1.wav | Knight_Moat1.wav | [very loud, firm projection, quick clipped delivery] Knights don't dig! |
| KnightChampion_Moat2.wav | Knight_Moat2.wav | [very loud, firm projection, quick clipped delivery] Beneath my station! |
| KnightChampion_Moat3.wav | Knight_Moat3.wav | [very loud, firm projection, quick clipped delivery] Find a labourer! |

M1–M3 acknowledge ordinary movement. M4 refuses an inaccessible destination;
M5 acknowledges a long-distance move. Gait changes do not add voice commands.
Attack barks answer orders, not individual hits. No victory or pain bank is added.

## Separate recruitment reply

| New recording | Source | Recording prompt |
| --- | --- | --- |
| KnightChampion_Recruit1.wav | Custom recruitment callback; not a carrier slot | [very loud, firm projection, quick clipped delivery] Your champion, sire! |

## Scope and evidence

19 native replacements, plus one separate recruitment reply.
The planned foot and mounted variants retain this same command structure. Their alternative movement/attack wording needs a confirmed state-specific route before recording. The earlier walking, mount, dismount and four weapon banks are withdrawn; the gameplay plans remain. Knight ATKS1–4 appear in the native table but have no installed WAVs; the audited targeted-attack caller selects ATKW for Knight type 28. Do not request an additional ATKS bank without evidence of an active command.

The carrier's installed WAV inventory and native speech column were read from
the pinned DE install without launching the game. Reproduce the table/file audit
with scripts/audit-voice-carriers.py; local evidence is in
output/voice-carrier-audit/. New wording is for author review. Nothing is
recorded or installed by this document. Previously generated takes stay intact.
