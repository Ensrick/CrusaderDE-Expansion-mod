# Ranger lighting, sword and stab recovery follow-up

The user has now approved this artwork and behavior. The subsequent Swordsman-melee request and full stats are tracked separately in [RANGER_STATS.md](RANGER_STATS.md); the approved artwork stays fixed.

The selected middle-height lighting, deeper outfit shadows and clearer sword are installed. The full export contains 1,232 poses / 1,392 atlas entries. The matching runtime gives the second attack a complete, more densely sampled recoil. Final gameplay and editor acceptance both passed. The next normal launch uses this version.

![Native Swordsman, previous Ranger and selected Ranger](output/ranger-balanced-review/ranger-final-followup.png)

[Team-colour comparison](output/ranger-balanced-review/ranger-final-native-palette.png) · [Side-view stab preview](output/ranger-balanced-animation-review/melee_smooth_alternate_d03_neutral.gif)

These are asset previews at a fixed world scale. The animation models 50 native updates/second; it is not a gameplay recording.

## Appearance

- The key light is approximately 55 degrees above the ground, between the original 42-degree and higher 65-degree rigs. Key position (-195, -280, 615), energy 3,250,000, size 160; fill 700,000; ambient .18. The existing 512-pixel cloth texture, packed team alpha, clean white hue and interior sharpening are retained. No outline is added.
- The selected four-facing preview has shaded front-cloth RGB 141/140/144 and bright cloth 223/223/228. These sit between the previous and higher-light candidates. The Swordsman's corresponding shaded sample is 140/141/147; the donor's geometry and authored folds are different, so this is not an exact material match.
- Only the sword blade is widened: width ×1.45 and thickness ×1.20. Length, grip, guard, attachment, bow, body size and camera stay fixed. Its actual 512-pixel donor texture retains the longitudinal light/dark facets with neutral/cool reflectance and a less rough surface. Higher metalness trials darkened weak views; selected `readable-v3` is clearer across the tested angles.
- The approved ground-shadow projection and opacity remain. Blade geometry changes recompute the blade's projection; other mesh shadows stay exact.

## Stab recovery

The second attack previously squeezed its longer donor recovery into 8 native updates, versus 32 for the first attack. Seeing every pose once did not establish a smooth or sufficiently long recovery.

The correction keeps the 16-update wind-up and extends recoil to 32 updates: 48 total, matching primary. Exact Ranger instances receive the changed recovery delay; ordinary units keep their native clocks. Damage is calculated by a separate native path, and measured damage intervals remain unchanged. The steel clash retains its original offset four updates after the stab marker, with no delayed duplicate.

The final alternate export also reallocates its 24 poses: eight before the source 0.5-second stab marker and sixteen through recovery. All poses then last two native updates, matching primary and doubling the old recovery's visual sampling. The atlas declares `alternateMeleeHitSample:8`; missing metadata selects the older hit16 schedule, so an older atlas does not silently acquire incompatible timing.

## Evidence

Final-art gameplay `20260921-123309` passed with `atlasHitSample=8`: a completed 48-update attack with 32 recovery updates, all 24 poses in order and the actual final pose held for two updates. Measured native damage intervals stayed one update apart (30 recovery, 63 Ranger baseline and 98 ordinary-Archer intervals). Both 24-pose deaths reached corpses with the original native death delay. Paid recruitment, missing-sword rejection, movement/health/melee balance, exact identity and wounded save/load also passed.

All four combat pairings passed actual native positional sound-record checks. Each of the three Ranger attackers produced the correctly timed recovery clang; the ordinary Archer retained its native delay in 84 checks and received no custom effects.

Final-art editor `20260921-123448` passed custom/ordinary placement, both building orders, deletion and save/reload; 96 Ranger / 96 ordinary sprite cases; 144 native team-palette cases across all eight owners; and fresh unsaved-editor combat with the same correct steel-clash timing. Ordinary delay stayed unchanged in 84 checks.

The initial recovery runtime's gameplay `20260921-120947` and editor `20260921-121216` remain historical evidence for the older hit16 artwork. They are not substituted for final-art acceptance.

Asset validation passed exact packed pixels, pivots, masks and cutaway data, with no clipping or added outline. Every alternate timestamp matches the new plan; all 1,040 other frame times are unchanged. The full-export maximum fully-white body fraction is 1.672%, and near-white fraction 1.895%; small highlight saturation is retained and reported rather than claimed absent.

An independent audit resolved all seven silhouette flags: they follow only the deliberately widened blade. Compared with the prior 64-sample bake, body alpha outside the blade is byte-exact, as are every non-blade shadow triangle. The worst highlight is localized to raised cloth, with 45 fully-white pixels versus 47 in the same previous pose. See `output/balanced-risk-audit/REVIEW.md`.

The first diagnostic run `20260921-120552` was stopped after repetitive zero-target-ID logging. Positive-ID guards fixed that diagnostic error. The final-pose hold check now reads the actual unchanged renderer sprite; it does not manufacture assignment events for held frames.

No desktop input, visible app/game launch or audible playback is used. A normal in-game review still determines subjective animation quality and sound mixing. Unidentified occasional twitchiness remains an observation item; this change specifically addresses the reported stab and sword readability.

## Reproduction and retained state

Run `prepare_ranger_recovery_resampling.py`, then `scripts/render-balanced.ps1`. The latter uses hidden Blender with four CPU workers at BelowNormal priority, resumes only records whose actual source timestamps/settings match, and regenerates masks/shadows for changed poses and blades. It finishes, packs and validates locally without installing.

Final paths: `output/ranger-balanced-raw`, `output/ranger-balanced-frames`, `output/ranger-atlas-balanced`. Preview helpers: `review_ranger_cloth_contrast.py --profile balanced`, `review_sword_readability.py --profiles readable-v1 readable-v3 readable-v4`, and `review_ranger_followup.py`. Animation review uses `output/stab-recovery-review/recovery-visual-contract.json`, `--alternate-recovery resampled` and `--simulation-rate 50`.

The catalog icon was refreshed from the selected standing frame. Installation uses `scripts/build-install.ps1 -AtlasDirectory output/ranger-atlas-balanced`. It verifies all 65 donor audio files, builds the Release DLL, refuses an existing game, and copies the matched atlas/runtime/icon. Silent acceptance uses separate `scripts/test-headless.ps1 -Recruitment` and `-Editor` runs.

`output/followup-installed-manifest.json` records source/installed SHA256 equality for all 72 installed files, including all 65 original voice clips, and hashes the final asset/test evidence. Build completed with zero warnings/errors. No render or test process remains running.

The original installed DLL/atlas backup is `output/pre-stab-recovery-install`. The complete earlier requirements remain in WORK_TRACKER.md, including additive identities/buildings, compact custom GUI, equipment/balance, original voices, native bow effects, team palette, approved camera/body size, no outline, proper death and singleplayer limits. No new ragdoll has been introduced.
