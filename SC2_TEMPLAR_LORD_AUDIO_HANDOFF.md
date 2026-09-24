# SC2 Templar lord speech: offline handoff

The owner's Crusader 2 install supplies **43 Templar overlord lines**. Run
`py -3.13 scripts/extract-sc2-templar-lord-audio.py` to reproduce the staged
`output/sc2-templar-lord-audio/` folder. It contains 43 source-named PCM16
mono WAVs at 44.1 kHz and a `manifest.json` with event IDs, English source
captions, durations, SHA256 hashes and the proposed DE role crosswalk. The
recordings total **146.05 seconds** and 12,883,556 WAV bytes. All 43 file
hashes were checked after writing. FMOD ran with explicit `NOSOUND`; neither
the recordings nor the game were played. No donor audio is tracked in Git.

The script verifies three installed SC2 indexes against each other: the 43
`/overlord/te_*` event names and IDs in `assets/sound/speech.txt`, their FEV
source paths in `assets/sound/speech.fev`, and the matching sample names in
`en.v/sound/en/speech_overlord_def.fsb`. It also checks the English captions
from `en.v/interface/i18n/en.xml`. The FSB has 688 overlord samples overall;
the script decodes only the 43 Templar samples. The source captions support
the proposed semantic map but **do not replace listening to the recordings**.

The installed DE `Stronghold Crusader Definitive Edition_Data/StreamingAssets/
CustomMediaExample/ReadMe.txt` says “30 speech files” while explicitly listing
**32 distinct WAV filenames**. The crosswalk covers all 32 actual filenames.
Its adjacent `text.txt` has **30 dialogue keys** corresponding to those WAVs
except `add_player.wav` and `kick_player.wav`, plus eight `NICKNAME` keys. The
extractor verifies both lists against the installed examples.
“Direct” means the SC2 event and caption fit the DE purpose; “approximate”
means the line is related but loses a detail in the DE trigger; “gap” means no
defensible Templar line was found. These labels are pre-review suggestions,
not an installed media pack.

| DE filename | SC2 Templar event | Status |
| --- | --- | --- |
| `about2siege.wav` | `te_siege_01` | Direct |
| `add_player.wav` | `te_add_player` | Direct |
| `ally_need_help.wav` | `te_need_help_01` | Direct |
| `angry_castle_damaged.wav` | — | Gap |
| `angry_siege_lost.wav` | `te_anger_01` | Approximate |
| `boast_of_kill.wav` | `te_boast_01` | Approximate |
| `cant_attack.wav` | `te_noattack_01` | Approximate |
| `cant_help.wav` | `te_nohelp_01` | Approximate |
| `congrats_on_kill.wav` | `te_congrats_01` | Direct |
| `defeat.wav` | `te_defeat_01` | Direct |
| `die_ally.wav` | `te_ally_death_01` | Direct |
| `kick_player.wav` | `te_kick_player` | Direct |
| `kill_npc.wav` | `te_vict_04` | Approximate |
| `kill_player.wav` | `te_vict_02` | Approximate |
| `nerv_pre_siege.wav` | — | Gap |
| `nerv_weak.wav` | `te_weak_01` | Direct |
| `not_sending_goods.wav` | `te_notsent_01` | Direct |
| `request_goods.wav` | `te_req_01` | Direct |
| `sent_goods.wav` | `te_sent_01` | Direct |
| `taunt1.wav` | `te_taunt_01` | Direct |
| `taunt2.wav` | `te_taunt_02` | Direct |
| `taunt3.wav` | `te_taunt_03` | Direct |
| `taunt4.wav` | `te_taunt_04` | Direct |
| `team_losing.wav` | `te_team_losing_01` | Direct |
| `team_winning.wav` | `te_team_winning_01` | Direct |
| `thank_goods.wav` | `te_thanks_01` | Direct |
| `victory_good.wav` | `te_vict_03` | Approximate |
| `victory_harass.wav` | — | Gap |
| `will_attack_enemy.wav` | `te_willattack_01` | Direct |
| `will_send_troops.wav` | `te_helpsent_01` | Direct |
| `wont_attack.wav` | `te_noattack_02` | Approximate |
| `wont_help.wav` | `te_nohelp_02` | Approximate |

There are **20 direct, 9 approximate and 3 gap** roles. Fourteen source events
remain unused in this single-line-per-role proposal, including additional
anger, defeat, taunt and victory variants. They can provide variation later;
the manifest retains all of them.

The three gaps are specific: SC2 has no Templar line about **castle damage**,
none about feeling threatened **before a siege**, and none that celebrates a
successful **harassment raid**. The nine approximate roles likewise need
review: the existing victory lines do not specify a player or NPC kill,
the refusal lines do not distinguish the DE reasons (needing help versus
lacking enough troops), and the siege-loss and boast lines are generic.
Do not silently assign those as exact matches or synthesize new speech.

For Claude's implementation, keep the source-named WAVs intact until the
mapping is approved. Then copy approved clips under the DE filenames in a
new candidate `CustomMedia/<exact lord name>/` folder and write the 30
dialogue `text.txt` keys from reviewed captions;
the eight nickname keys need independent choices. Match audio loudness to DE
media. Decide the three missing roles separately (new recording, an explicitly
approved generic substitute, or documented omission after a DE fallback test).
The installed example also requires four WebM reactions, handled separately
in `SC2_TEMPLAR_LORD_DONOR_INVENTORY.md`. A package load and audio/portrait
QA still need a headless game test through `scripts/test-headless.ps1` and then
the author's visible review. No installed game files or mod package were
changed by this staging step.
