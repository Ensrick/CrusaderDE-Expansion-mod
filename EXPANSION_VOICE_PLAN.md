# Expansion voice recording plan

Corrected 2026-10-03 after the author's rejection of the earlier drafts.

Every new unit must follow the voice commands of its existing DE carrier.
Core recordings map one-for-one to verified native filenames. Use short,
clipped replies, normally one to three spoken words, with three direction cues.
Four cues are the absolute maximum. Loudness must come from projection, not
drawn-out syllables or long war cries.

| Unit | Carrier | Native replacements | Separate recruitment | Script |
| --- | --- | ---: | ---: | --- |
| Knight Champion | Knight | 19 | 1 | [Champion](KNIGHT_CHAMPION_VOICE_SCRIPT.md) |
| Hobilar | Knight | 19 | 1 | [Hobilar](HOBILAR_VOICE_SCRIPT.md) |
| Ranger | Archer | 24 | 1 | [Ranger](RANGER_VOICE_SCRIPT.md) |
| Men at Arms | Bedouin Skirmisher, provisional | 23 | 1 | [Men at Arms](MEN_AT_ARMS_VOICE_SCRIPT.md) |
| Mameluk Rider | Horse Archer, author-assigned | 19 | 1 | [Mameluk](MAMELUK_RIDER_VOICE_SCRIPT.md) |

109 prompts replace the withdrawn 159-prompt plan. These remain author-review
drafts. Men at Arms must have its proposed carrier and moat capability confirmed
before recording. The Mameluk draft remains Arabic with English review meanings;
the Crusaders use English. No Lord-unit voicelines.

Selection acknowledges readiness for the player's command. M1–M3 answer ordinary
movement; M4 refuses an inaccessible destination; M5 acknowledges a long move.
Native attack suffixes identify commands, not weapon-specific combat animations.
Disband sounds disappointed or uncertain. Cavalry's Moat lines refuse digging.
Recruitment is one pithy reply handled by a separate mod callback; it is not a
native troop-speech slot.

The earlier invented walking, weapon-specific melee, and target-specific banks
are withdrawn. A walking animation does not imply a walking voice command.
The requested Champion foot/mounted flavour remains planned, but any alternatives
must reuse audited carrier command slots and have a verified state-specific
route before requesting more recordings. Preserve both equipment variants and
the paid-horse mount/dismount design; this voice correction does not change them.

The Knight table contains ATKS entries without installed WAVs. The audited
targeted-attack caller selects ATKW for type 28; do not request an extra Knight
ATKS bank merely because strings exist in the table. Ranger keeps the Archer's
targeting-refusal and pitch/equipment categories; Men at Arms follows the
proposed Skirmisher's ATKS/ATKW categories. Names alone do not grant capabilities.

## Mameluk gameplay brief

The Arabian heavy horseman combines horse archery with Knight-strength melee,
with the requested Cataphract-style ranged vulnerability. Its ranged bonus
against Crossbowmen and Byzantine Sentinels remains a gameplay requirement.
That bonus does not introduce a voice command or request target-specific lines.
Exact stats, recruitment building and melee equipment remain undecided.

## Evidence and preservation

The local installed troop WAVs and the pinned CrusaderDE.dll speech table were
audited without starting the game. Run scripts/audit-voice-carriers.py to reproduce
the file inventory and table rows; evidence is in output/voice-carrier-audit/.
A silent, machine-assisted check of original recordings supported the movement
refusal distinction. Machine transcripts are provisional and are not published
as exact dialogue; the native table provides the command-slot evidence.

Previously generated recordings and installed Ranger, Hobilar and Byzantine
voices stay intact. Superseded drafts are copied under
output/voice-carrier-audit/withdrawn-drafts/. The previous 31-line Mameluk prompts
remain recoverable from that saved inventory. No audio or runtime change is
installed by these documents.

Before requesting more paid generation: verify the exact carrier filenames,
command meanings and abilities; show the revised script for author review.
Do not describe a proposed bank or a file count as proof of in-game playback.
