# Ranger refinement and first DE balance pass

The lighting/outline candidate below is historical. The user subsequently approved the shadow and
requested no outline and fuller lighting. [COLOUR_REFINEMENT_NOTES.md](COLOUR_REFINEMENT_NOTES.md)
records the current texture-alpha correction, restored team-colored cross/sleeves and brighter render.

The user approved the 30-degree camera, direction mapping and PPU82 body scale. This iteration preserves those settings. Rendering uses the same 192/366 pixels per donor world unit, with larger transparent canvases where needed; it does not resize the character to fit each pose.

## Art and interface

- The editor catalog is now312x76, the gameplay catalog160x76, and the recruit overlay512x126 minimum. Buttons, padding and thumbnails were reduced; costs still wrap.
- The revised atlas maps880 native entries to720 semantic poses. Rest704-719 uses actual Ranger idle02, replacing the kneeling/sitting action unavailable in the donor. Upward volleys and real sword attacks are added. Downward shots reuse level-shot poses. Other missing native Archer frames use a direction-matched Ranger approximation rather than reverting to ordinary Archer art.
- Walking now plays two donor gait cycles per native16-phase cycle, instead of repeating each donor sample twice. This visual change is independent of the slightly slower simulation movement below.
- The actual donor sword is attached to the animated right-hand Prop1; bow remains on left-hand Prop2. Attachment is inferred and visually checked, not a recovered native prop switch implementation.
- Stronger key lighting, lower fill/ambient, and a restrained warm-dark one-pixel outline replace the original soft lighting.
- Shadows come from the union of the actual posed mesh triangles projected onto the ground. Opacity is applied once: black149/255, matching the median measured native shadow. Limbs do not accumulate transparency into darker patches.
- Mask red controls team color. Mask green follows the native screen-height cutaway gradient, independently of team tint. This corrects the old grayscale mask, which inadvertently put team markings into the feet-cutaway channel.

The measured native shadow, shader equations, source links and comparison sheets are in [VANILLA_STYLE_FINDINGS.md](output/vanilla-style-reference/VANILLA_STYLE_FINDINGS.md). No public exact original Stronghold lighting preset was found; the new lighting and projected shadow remain a visually calibrated candidate.

## Balance

The installed Crusader2 `rules.xml` gives Ranger7000HP versus Archer3000, melee20 versus2, equal750 missile damage, and bow+sword equipment. Its run value3 versus Archer5 suggests the slower hybrid role; numeric scales differ from DE. The DE candidate deliberately does not copy donor numbers directly.

| Property | Ordinary DE Archer default | Ranger candidate |
|---|---:|---:|
| Gold |12|24|
| Equipment |1bow|1bow +1sword|
| Peasants |1|1|
| Health |10000|15000|
| Melee versus unarmored Archer |10|40|
| Bow damage, range, rate |native|same native behavior|
| Movement |100%|90% target|

Health and melee scale from the live ordinary carrier values. This gives some durability and sword utility below a dedicated Maceman's75 melee or Swordsman's25000HP/100 melee. The extra sword and gold pay for the hybrid role. It is a first balance pass, not a claim of competitive balance.

Native speed uses integer delays, so simply moving down one tier would slow the Archer by roughly a third. A fractional per-unit delay schedule achieves about90% average movement while keeping native pathfinding and terrain handling. No position or attack-animation clock is fabricated. The ordinary Archer's stats are untouched. Recruitment temporarily scopes the exact custom cost to its synchronous native query/purchase, restoring live ordinary tables in `finally`.

The final installed gameplay check [20260921-000107-result.json](output/headless-tests/20260921-000107-result.json) passed missing-sword rejection without spending, exact 24 gold / bow / sword payment, unchanged ordinary tables, physical arrival at each unit's own barracks, and wounded save/load. It measured 163 native movement intervals at 0.9006 of the baseline update rate. Actual default native melee caused 40 versus 10 damage. This is native timing evidence on the tested route, not a matched-distance race over every terrain type.

Implementation evidence and limitations are in [BALANCE_RUNTIME_AUDIT.md](runtime-research/BALANCE_RUNTIME_AUDIT.md).

## Audio

All65 actual English Ranger recordings were decoded from the donor FSB5 bank to private PCM16 WAVs. The source bank and each clip have recorded hashes. Selection and order speech captures Ranger identity before the native queue and carries a short resolved-clip marker through it. The stock player handles unit speech volume, pause and channel behavior. Mixed Ranger/Archer groups use the native first eligible Archer order anchor; exact single-selection identity takes precedence.

All24 installed Archer speech filenames resolve to Ranger recordings. One event, `ATKH`, has no donor Ranger equivalent and uses a generic Ranger attack acknowledgement. The other23 match event suffixes. Some donor formations/stance lines have no corresponding carrier command and remain available in the pack.

Sword effects use DE Swordsman swish145, applicable clashes65/66, and building hits163/164 at native animation phases. Shared bow, arrow-impact and target-pain effects remain inherited. The helpers do not replace global voice or sound banks.

[AUDIO_FINDINGS.md](output/ranger-audio/AUDIO_FINDINGS.md) documents extraction, exact routing contracts and the intentional event approximation. Batch checks suppress private playback; audible mix and subjective voice timing need the user's normal in-game review.

## Background-only workflow

1. `render_ranger_refinement.py` opens the separate sword/actions Blender scene and renders actual donor poses, team-red masks and projected shadow geometry. Use Blender `--background --threads 2` with a hidden BelowNormal process.
2. For the installed run, three wide alternate sword poses were rerendered on 384-pixel transparent canvases without changing body scale. `merge_ranger_refinement_padding.py` combines those repairs with the original raw manifest. Then `finish_ranger_refinement.py --input output/ranger-refined-raw-merged --update-icon` combines triangle-union shadows, outlines and the measured cutaway green channel. It rejects clipped frames and mismatched mask geometry. Fresh full renders now use the larger canvas for alternate sword poses by default.
3. `pack_ranger_atlas.py --input output/ranger-refined-frames --output output/ranger-atlas-refined --mapping output/feedback-coverage/ranger-feedback-extended-mapping.json --pixels-per-unit 82` packs only the explicit mappings.
4. `validate_ranger_refinement.py` checks all mappings, frame geometry, exact packed pixels/pivots, camera/scale invariants, independent mask channels and doubled walk cadence.
5. `scripts/build-install.ps1 -AtlasDirectory output/ranger-atlas-refined` preflights the65 audio hashes, builds and updates only the private plugin folder. It refuses a running game.
6. `scripts/test-headless.ps1` is the only game launcher used by this work. It refuses an existing game, uses Unity batch mode, verifies no main window, and stops only its own uniquely identified process. No desktop input, focus changes or settings edits are used.

## Final installed verification

The Release build completed with zero warnings and zero errors. [Atlas validation](output/ranger-atlas-refined/validation.json) passed all 880 mappings / 720 semantic poses, exact packed color and mask pixels, pivots, clipping checks, approved camera/scale invariants and doubled walking cadence. The installer verified all 65 audio hashes before updating the private plugin folder.

The combined [gameplay and audio check](output/headless-tests/20260921-000107-result.json) passed recruitment, balance, actual wounded gameplay save/load and native voice routing. A queued Ranger line retained its resolved clip after an ordinary Archer was selected. Ranger-only, ordinary-only and mixed-selection controls passed. In actual native combat, the Ranger queued the stock Swordsman swish 145 at phase 4 and clash 65 at phase 5; an ordinary Archer entered seven melee steps with zero custom effects. All playback was suppressed in batch mode. Building-hit effects are implemented from native evidence but were not exercised by this combat fixture.

The final [editor regression](output/headless-tests/20260921-000313-result.json) used the installed 880-entry atlas. It verified 96 Ranger and 96 ordinary frame/alternate/cutaway selections through the live sprite hook, native map save/load, both barracks placement orders and deletion isolation. Identity unit tests also passed. No visible game launch, desktop input, focus change or audible playback was used.

The installed build is ready for the user's normal in-game review of the compact interface, shadows, outline, lighting, gait and audible mix. Remaining rare actions use Ranger pose approximations, and the Barracks still uses the original Stone Barracks art. Headless checks establish routing and isolation, not subjective visual or audio quality.
