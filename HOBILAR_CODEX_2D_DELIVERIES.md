# Codex/Astra Hobilar 2D deliveries

Codex/Astra owns this append-only delivery log; Claude reads it. Follow
`HOBILAR_ART_COORDINATION.md`. A delivery is ready for Claude only when it includes its request
or issue ID, versioned local candidate directory, exact PNG paths and SHA-256 hashes, dimensions,
source/UV guide, changed regions, neutral/team-mask semantics, preview path and known limits.

## ART-HOB-001 — native coat source set (2026-09-23)

**Status: UV-matched coat sources ready for 3D preview; final hair treatment pending.** Local ignored directory:
`output/sh2-hobilar/2d-candidates/unit-05m-native-coats-v1/`. Its `manifest.json` records
256×256 RGBA source/decode paths and exact SHA-256 hashes. The four UV-matched files are:

| Coat | Local file | SHA-256 |
| --- | --- | --- |
| Current brown | `brown-native.png` | `3F65C49E4E075101917B515990361E65E6AF4953F58D15CB3314796B24BBF400` |
| Black | `black-native.png` | `2CED10C8583672F59A87C607F515F4C593EE853A963CADB241D4618EB0FFAC50` |
| Grey | `grey-native.png` | `017B0FD1BD2B608D713D7523F259E2CF68971400D40F9C98F4CD7A1CCB2A09FF` |
| White | `white-native.png` | `561574095F5D9A5A7D67CA48C0F4DC32CAD7947CB04C71C24362652BA150C93E` |

These are **unedited Stronghold 2 decodes**, not finished all-black-hair deliverables: only the black variant
has dark hair. The brown, grey and white variants still have pale tails; the mane is mostly
obscured by armor in the current render. All four share the same donor UV layout and packed
alpha/specular channel. Claude should export or identify tail/mane face IDs before final
black-hair treatment, because one tail UV triangle overlaps the cloth/tack artwork. A
face-specific black-hair material sampled from `_2` may avoid painting that shared texture
region globally. Claude can use these four sources now for a **bounded coat preview**, but must
apply and verify the black hair treatment before a full atlas or install. No game files or
installed atlas changed. Do not use these source PNGs as a claim that `UNIT-05m` is finished.

`UNIT-05n` sleeves/pants remain in source audit. The packed rider UV requires a semantic
face-ID/UV guide from Claude before a spill-free mask can be delivered.

## ART-HOB-002 — darker red team-cloth look reference (2026-09-23)

**Status: conceptual preview only; never feed this PNG into the sprite bake.** The built-in
`imagegen` edit tool used the real front rider render
`output/sh2-hobilar/candidates/hobilar-gemini-front-20260922-neutral.png` as its edit target.
It produced local ignored `output/sh2-hobilar/2d-candidates/unit-05n-look-reference-v1/
rider-dark-red-concept.png` (1254×1254 RGB; SHA-256
`9E18FF35D5BC373B9EFD9477DA68FE2BC6AE63253314A6905EDBBB3D0B0DED84`). The prompt asked
to recolor **only black fabric sleeves and pants** to muted, dark crimson while preserving
the real pose, face, white tabard/red cross, brown boots/gloves, lighting and background.
The result gives a visible color direction, but the image model altered proportions and did
not preserve pixel geometry exactly. It has no UV mapping or alpha and is **not** a 2D texture,
mask, render source or approved in-game look. The production deliverable still needs Claude's
semantic sleeve/pants UV selection, a neutral texture adjustment and the exact team mask.

## ART-HOB-003 — native-coat black-tail 2D candidates (2026-09-23)

**Issue `UNIT-05m`; status: bounded 2D candidate for a 3D coat preview, not finished or installed.**
Local ignored directory: `output/sh2-hobilar/2d-candidates/unit-05m-black-tail-v1/`.
The source is the installed Stronghold 2 `horse_light_cavalry.GR2` horse mesh and its UV-matched
`horse_light_cavalry.dds`, `_2.dds`, `_3.dds` and `_5.dds` diffuse variants. The pinned
`Rasetsuu/blendergranny` importer noted in `HOBILAR_PREVIEW.md` supplies the pure-Python GR2
parser under `output/hobilar-gr2-importer/`. The reproducible offline builder is
`scripts/build-hobilar-horse-black-tail.py`; it checks exact donor hashes and refuses to
overwrite a candidate directory. No Blender or game launch is needed for this 2D step.

| Coat | 256×256 RGBA texture | SHA-256 |
| --- | --- | --- |
| Brown, black hanging tail | `horse-brown-black-tail.png` | `31A5CA5F493A9BD7690B81CB728F128689B2E4872898C2DF8AB03FE3873693F1` |
| Black, native dark tail | `../unit-05m-native-coats-v1/black-native.png` | `2CED10C8583672F59A87C607F515F4C593EE853A963CADB241D4618EB0FFAC50` |
| Grey, black hanging tail | `horse-grey-black-tail.png` | `0D274110629AA767BC09D7800C90C0E7BB671C2C9BBBDBD70B1EF3A1D8D9C9DF` |
| White, black hanging tail | `horse-white-black-tail.png` | `A2750DC90A2C15435BD49FF51C75024D56A2E8774AA337F9411763BB37AA069A` |

The builder transfers RGB from the native black donor within eight native tail-face UV
triangles (zero-based faces 78–83, 85–86). It changes 3,473 brown pixels, 3,478 grey pixels
and 3,478 white pixels; no target alpha/specular pixel changes. The changed RGB bounding box
is x24–59, y112–253. `native-tail-safe-uv-mask.png` is the exact source-resolution region mask;
`manifest.json` records all source/output hashes and the audited scope. The labeled
`coat-tail-contact.png` is a **UV texture contact sheet, not a 3D or in-game preview**.

Native tail-tip face 84 maps to x177–212, y20–35 on a blue-painted atlas patch and is
intentionally untouched in **v1**. A later independent mesh audit found this region is not
shared by another face (11+ texels of clearance), correcting the overlap concern in
`ART-HOB-001`; it can receive a bounded dark tail-tip patch in a new candidate. The native
black donor is blue at this same UV, so copying its face-84 pixels would not work. The
armored neck crest has no separate visible mane UV island, so the mane remains untouched.
Claude should render these four coats on the real horse for an offline
turntable/normal-sprite-scale check. After that, the complete four
coats still need full action/facing sprites and an identity-stable random variant route.
No game files, installed atlas, or team-color mask changed.

## ART-HOB-004 — four complete native horse-tail textures (2026-09-23)

**Issue `UNIT-05m`; status: UV-complete 2D coat/tail candidates for Claude's real-model preview;
not installed or visually approved in game.** This supersedes the partial tail treatment in
`ART-HOB-003` while preserving its immutable files. Directory:
`output/sh2-hobilar/2d-candidates/unit-05m-black-tail-v2/`.

| Coat | 256×256 RGBA file | SHA-256 |
| --- | --- | --- |
| Brown | `horse-brown-black-tail-v2.png` | `275115BAAEB4C0E16F7667ADE7B0951D0188CF716EB028B8C8A4F6D887F981F0` |
| Black | `horse-black-black-tail-v2.png` | `E8F1E284EC0D44C3A49F67760918E7B910A18D910BBA210F274C52CB54437EA5` |
| Grey | `horse-grey-black-tail-v2.png` | `C85EBFE8D758254BB144ADC77F0726CBB542D44052E81462C900E7F39D117165` |
| White | `horse-white-black-tail-v2.png` | `5FA7BDFB3CE5B65A7617C425E2885BBE9B64E611759F204093D9BB8B309594A9` |

The new `scripts/build-hobilar-horse-black-tail-v2.py` pins the v1 UV helper by hash. It
transfers native black-coat hair RGB into the main tail UVs, then maps a textured part of that
hair into face 84's otherwise blue-painted UV triangle. The geometry audit found **zero UV
overlap** between all nine tail faces and the rest of the horse; even a two-pixel expansion
around face 84 remains clear. Serialized-image verification found zero changed RGB pixels
outside the nine tail UV footprints and zero changed alpha/specular pixels. Exact donor,
builder, candidate and UV-mask hashes are in `manifest.json`.

`coat-tail-contact.png` (SHA-256
`8B502CA7F5E67E07C6A7EB35DD975CAEB5E0EB0B7C028EDB95127EE4084501BE`) shows all four
original/candidate texture pairs; `tail-tip-contact.png` (SHA-256
`2C985AAA7A918DCA95FB8D2AA68A36ACC6712CF4620534E1AAA678777C3DBEDD`) enlarges
the corrected tip. Both are **UV sheets**, not proof of the model's appearance. The native
horse mesh has no separate visible mane material or UV island: its neck crest is armored.
The mane was left untouched to preserve that armor; Claude should confirm on the actual
horse render whether any exposed mane is visible. Claude's next step is a bounded real-model
turntable and normal-sprite-size preview for four coats, including tail seams/lighting, before
any atlas or random-variant integration. `installed.json` remains the installation authority.

## ART-HOB-005 — lower-angle Hobilar UI icon candidate (2026-09-23)

**Issue `UNIT-05e`; status: offline review candidate only, not installed.** The installed
Barracks portrait is still the earlier 30° elevation/yaw 300° art. This candidate uses the
actual Stronghold 2 rider, horse, shield, lance and cloth meshes in stationary-attack phase
4/17, with a **12° camera elevation**, **45° yaw** toward the native Knight's side, and an
icon-only **0.50 lance-length factor** so the whole horse reads at the 34×82 logical card size.
The pennant root is on the shaft's back edge below the tip (`shaft-back`), turned 90° around
the shaft; the white pennant has a red-team-preview cross. This changes only the portrait
render, not the installed world atlas, model or lance length in game.

The versioned ignored render is
`output/sh2-hobilar/portrait-pose-unit05e-y045-e12-l050-rear-v1/`.
Its `neutral-color.png` SHA-256 is
`81CC89E24742079E9C6B6FD71972409C6EC4EC211FC613241C2BF42C4110F515`;
the paired `team-mask.png` is
`ABDFD9452A8003079789E6512B5F7A0561BCB64317320AC3061CA2421080BE59`.
Rebuild with the guarded `scripts/run-hobilar-v2-portrait-pose.ps1` using
`-Name unit05e-y045-e12-l050-rear-v1 -Candidate output/sh2-hobilar/candidates/hobilar-knight-target-v2-20260923 -Phase 4 -Yaw 45 -Elevation 12 -ForwardLean 0.2 -LanceLength 0.5 -FlagTurnDegrees 90 -FlagAnchor shaft-back`.
The worker completed and wrote both files and `manifest.json`; the PowerShell wrapper
nevertheless reported a blank `ExitCode`, so inspect the manifest and output hashes rather
than treating that wrapper message as a failed bake.

The recommended untreated-neutral Barracks/editor normal, hover and R-only team-mask pairs
are in `output/sh2-hobilar/gui-icon-candidate-unit05e-y045-e12-l050-rear-v1/`.
The source canvas is 133×220; measured complete silhouette is 125×214 on it, displayed
at about 32×55 logical pixels. `icon-contact-sheet.png` compares it with the DE Knight
and Ranger, and `icon-actual-1x.png` shows the 34×82 card view. The normal Barracks
neutral/mask hashes are `443667F77289B9EB944D331A53121B56BAF926C00F33002E6BEA3F68B63499EF`
and `1BF8D6767323A09713DA45A5D82DA10A9AE370031660795DDB01D7011D85CA19`.
The builder verified six matching-alpha neutral/R-only mask files; its
`provenance.json` pins every output hash and the exact crop and scale. A separate
`gui-icon-candidate-unit05e-y045-e12-l050-rear-tone-v1/` shows a modest
gamma-0.88/60%-unsharp icon-only alternative from the same render; compare before choosing.

An optional selected-unit proof is in
`output/sh2-hobilar/selected-art-unit05e-y045-e12-l050-rear-v1/` with a
native-Knight, red, blue and detail contact sheet. Its normal and detail masks passed the
alpha/R-only checks. **Do not install its generated troop-hover PNG as-is:**
`HOBILAR_SELECTED_ART_PIPELINE.md` requires the approved GUI-12 native glow pass after
copying a chosen normal pair, and that should be a separate selected-unit QA change.
The author has not yet judged this icon in game; keep `UNIT-05e` in review.

## ART-HOB-006 — neutral-riding Hobilar Barracks icon review (2026-09-24)

**Issue `UNIT-05e`; status: three offline portrait camera candidates for author QA, not installed.**
This supersedes the *pose and banner attachment* in `ART-HOB-005`, while leaving that
historical candidate intact. The earlier portrait used `lc_stationary_attack` phase 4/17,
which twisted the rider's torso and showed the shield nearly edge-on. The new portraits
use the Stronghold 2 `lc_idle_1` rider/horse/flag at phase 0/12, with the real shield
mounted to the left forearm. There is no AI-edited figure or independent shield rotation.
The UI-only spear remains at its real `Bip01 Prop1` hand socket at 0.50 length, and the
frozen world atlas and installed game assets are untouched.

The recommended **comparison for review**, including the DE Knight and approved native
idle front/+45° references, is
`output/sh2-hobilar/gui-icon-candidate-unit05e-idle-y045-e08-flag075-z175-ortho1133-pad8-v1/front-side-pose-comparison.png`.
Its bottom row shows
complete silhouettes at true 34×56 logical Barracks icon size. The contact sheet in each
candidate folder additionally compares the DE Knight, Ranger and that Hobilar candidate.
The final bounded camera comparison is
`output/sh2-hobilar/gui-icon-candidate-unit05e-idle-y040-e07-flag075-z175-ortho1133-pad5-v1/camera-size-comparison.png`;
it puts yaw
35°/40°/45° and 3/5/6/8 px framing beside the Knight, with true 1× icons below.

| Candidate | Raw render directory | Barracks/editor UI directory | Camera | Complete figure at 1× |
| --- | --- | --- | --- | --- |
| More frontal, larger horse | `output/sh2-hobilar/portrait-pose-unit05e-idle-y035-e06-flag075-z175-fov850-v2/` | `output/sh2-hobilar/gui-icon-candidate-unit05e-idle-y035-e06-flag075-z175-fov850-pad8-v2/` | yaw 35°, elevation 6° | about 30×52 px; shield face narrow |
| **Middle view, provisional QA choice** | `output/sh2-hobilar/portrait-pose-unit05e-idle-y040-e07-flag075-z175-ortho1133-coexist-v1/` | `output/sh2-hobilar/gui-icon-candidate-unit05e-idle-y040-e07-flag075-z175-ortho1133-pad5-v1/` | yaw 40°, elevation 7° | about 31×50 px; shield more apparent, horse remains close to Knight scale |
| Middle view, wider margin | same yaw 40° raw render | `output/sh2-hobilar/gui-icon-candidate-unit05e-idle-y040-e07-flag075-z175-ortho1133-pad6-v1/` | same | about 31×49 px; slightly more border |
| Shield-facing, wider margin | `output/sh2-hobilar/portrait-pose-unit05e-idle-y045-e08-flag075-z175-ortho1133-coexist-v1/` | `output/sh2-hobilar/gui-icon-candidate-unit05e-idle-y045-e08-flag075-z175-ortho1133-pad8-v1/` | yaw 45°, elevation 8° | about 30×44 px; shield face wider |
| Shield-facing, larger figure | same yaw 45° raw render | `output/sh2-hobilar/gui-icon-candidate-unit05e-idle-y045-e08-flag075-z175-ortho1133-pad3-v1/` | same | about 32×48 px; only 3 px source-canvas margin |

The source renderer is `scripts/render-hobilar-icon-angle-unit05e.py`, called through
`scripts/run-hobilar-icon-angle-unit05e.ps1` with a **fresh** `-Name` and the frozen
`output/sh2-hobilar/candidates/hobilar-knight-target-v2-20260923` job. Example:
`-PoseClip lc_idle_1 -Phase 0 -Yaw 40 -Elevation 7 -CameraDistance 850
-LanceLength 0.5 -FlagAnchorZ 175 -FlagScale 0.75 -WaitForFree`. The camera is
orthographic: the 850/750 setting scales its orthographic window by 1.1333 to 1106.13;
mere camera translation would not widen the projection. The alpha-crop UI builder
`scripts/build-hobilar-barracks-icon-candidate.py` should use `--body-pad 5` for the
middle view (or the named 3/6/8 px comparisons), because its proportional fit otherwise cancels the
camera's extra transparent framing. The builder emits six neutral/R-only team-mask
Barracks/editor PNGs with identical alpha, plus hover, 133×220 source-size and 1× sheets.

All three banners use the approved **opposite-surface** wood edge (donor vertices 15→6),
never the earlier +Y/`shaft-back` attachment. The portrait-only cloth is scaled 0.75;
its tie moves down that *same* −Y surface to lance-local
`[5.980748, -3.014274, 175]` to keep the larger root edge beneath the shortened
spearhead. The `lc_idle_1` cloth is rolled toward the horse rear and draped with root
vertices **0, 4, 19, 20** pinned. For yaw 45°, both seam endpoint errors are at most
`7.9e-6` model units and the maximum baked shaft-contact error is `1.6e-5`.
The white banner has an end-to-end team-colored cross in the R-only mask; at 1× the
yaw 35°/8 px candidate retains about **14** selected flag pixels, yaw 40°/5 px about
**10**, and yaw 45°/8 px about **7**. Their painted shield regions retain about
**27**, **23**, and **26** selected pixels respectively. The middle view balances
shield visibility and horse/rider size, though its shield cross is still less clear
than the approved elevated native idle reference.

The yaw 35° raw neutral/mask SHA-256 pair is
`1266E13794D852A298A8DEC7E1FC5B0061D1414AF4B7D43F7E6E1A4B19DDC0AB` /
`49D23DED2685BF598915FE1294BE195A2E0C5DAC40D1DA614A5FBEF1707FA6F2`;
its UI neutral/mask pair is
`4F62610C64D933385E1A643BC2BC8EE2199996B9990EE49E590CE10E287B4858` /
`06ED80F42A4DAB57BB28D6D8E17553278E72B3E3798ABF7228C7C4A8A39717B9`.
The yaw 45° raw pair is
`3732EB3150BF1D1784C9A7891A0FCAF35B0EA4AD3DEF25C0A4BD23F6140326A9` /
`DBCAAD3B0060EB2DF8A9FDC95BFF03321D29627DCA792A76D3B15C26ADBC3E5F`;
its 8 px UI neutral/mask pair is
`CDCF78B2CCB1AAA1508921FA8434158568FBD5BEB9772F9A05420AA1AC47D80F` /
`B7A26E5392100BA077BD72F946FDE493B0848C4ED696911B7F18E3E8586D0DBE`.
The yaw 40° raw pair is
`FEAD4DBCC5CDAA09B9E17F8D7369842DC57B6757D596CB729644955B7DAEB344` /
`ED28B8D9AB3D22C1BA532735FE1ADACF9CAEF39B5613A29EC5D03216BCF35E3E`;
its 5 px UI neutral/mask pair is
`ED92311B6ECA4987EA45D5541E65C83062F49718318629380F551A64E29397EF` /
`F1C3E00490FE55E1FD23E1B25B232F8F1E6484CFBE3238F75D7DC032EF26789A`.
Each candidate's `manifest.json`/`provenance.json` pins the remaining hashes and
measurements. **Author visual QA is still needed** to choose the shield/size tradeoff;
none of these candidates has been copied into the GUI or selected-unit panel.

## ART-HOB-007 — author-selected y35/e6 icon with native shield (2026-09-24)

**Issue `UNIT-05e`; status: revised offline Barracks/editor art for author QA, not installed.**
The author selected yaw **+35°**, elevation **6°**, and observed that the earlier
shield appeared detached. This revision keeps the same neutral Stronghold 2
`lc_idle_1` frame 0/12, shortened upright spear, and rear-side pennant, but places
the real shield in its native `Bip01 L Forearm` frame with a two-donor-unit
outward offset, matching the approved mounted-world shield transform. It does
not move or repaint the rider's arm or independently rotate the shield.

The review image is
`output/sh2-hobilar/gui-icon-candidate-unit05e-idle-y035-e06-native-shield2-pad6-v1/old-new-framing-comparison.png`.
It shows the DE Knight, the previous narrow/floating-shield y35 portrait, and
the new 5/6/8-source-pixel body-padding variants at source size, enlarged
logical size, and true 34×56 size. **Pad 6** is the provisional QA choice:
the complete silhouette occupies **119×208** pixels of the 133×220 source
canvas (about **30.4×53.2** logical pixels). The pad-5 variant is slightly
larger and the pad-8 variant leaves more breathing room. The revised shield
reads as a broad team-colored face on the forearm at true 1×; with the same
34×56 mask downsampling and visibility threshold, team-selected pixels rise
from **52** on the earlier y35 icon to **103** on pad 6. The pennant is still
small enough that its cross is hard to distinguish at true 1×, although the
white cloth and R-only team mask are present in source art.

Raw 3D source: `output/sh2-hobilar/portrait-pose-unit05e-idle-y035-e06-native-shield2-ortho1133-v1/`.
Chosen 2D/runtime pair: `output/sh2-hobilar/gui-icon-candidate-unit05e-idle-y035-e06-native-shield2-pad6-v1/`.
The latter holds `hobilar-barracks-neutral.png`, `hobilar-barracks-mask.png`,
matching hover and editor pairs, plus `icon-contact-sheet.png`,
`icon-actual-1x.png`, and `provenance.json`. Its red-team preview is a
simulation; the neutral/R-only pair is the runtime art. The raw neutral/mask
SHA-256 pair is
`05D3B44A99A79D90412A358D2BDC05FF654B9BD7DEDDD671E9286B4AF64D7F0F` /
`3390FE3A056B88688F794CD75A8B1ACB4643CF952259407614C1D648E953E61F`;
the chosen Barracks neutral/mask pair is
`DA6FD7BA845FA839A2405C67182CAE0886D8E8C2DA92CB004F85666A47462C96` /
`E70D5AE8FB6441A5C1EC6C54AD4A9301F7DB084996646DABFB740C2AFE7DFC3D`.

The source manifest records shield strap-to-forearm-axis separation of **2.0**
donor units. The opposite-surface pennant root stays at lance-local
`[5.980748, -3.014274, 175]`; both root-edge endpoints are within
`7.9e-6` donor units of the shaft after scaling, and baked contact error is
below `1.6e-5`. The perspective is **orthographic**, scale **1106.13**
(the `-CameraDistance 850` compatibility parameter multiplies the original
orthographic window by 850/750). Body padding controls overall icon size
after the alpha crop. Neither setting changes the near-front versus far-rump
size *within* the horse at fixed yaw. A different horse flank view would
require changing yaw; this revision preserves the author's +35° choice.

To reproduce from the frozen v2 job, run the guarded
`scripts/run-hobilar-icon-angle-unit05e.ps1` with a **fresh** `-Name` and
`-PoseClip lc_idle_1 -Phase 0 -Yaw 35 -Elevation 6 -CameraDistance 850
-LanceLength 0.5 -FlagAnchorZ 175 -FlagScale 0.75 -ShieldMount native-offset2
-WaitForFree`, then use `scripts/build-hobilar-barracks-icon-candidate.py`
on its paired `neutral-color.png`/`team-mask.png` with `--body-pad 6
--runtime-art` and a fresh output folder. The guarded wrapper launches
Blender hidden only when the game and other Blender workers are absent.
This proof used a separate, one-thread Idle-priority worker in a known
coexistence slot; it did not start the game. **Do not copy this candidate into
the game before author QA.**

## ART-HOB-008 — full native carry spear, using the Barracks card height (2026-09-24)

**Issue `UNIT-05e`; status: art and layout proof for author QA, not installed.**
The author observed that the previous icon's lance looked low and squeezed.
That portrait used only **0.50** of the Stronghold 2 lance even though its rider
already used `lc_idle_1`. The new portrait keeps the author-selected camera
(yaw **+35°**, elevation **6°**), native forearm shield with outward offset 2,
and the same idle frame 0/12. It mounts the **full 1.0 donor spear** at the
actual `Bip01 Prop1` grip and uses the approved mounted carry direction:
**62° elevation, −1.66654° azimuth**. The measured hand error is `4e-6`
donor units. The spear now reaches well above the helmet, like the native
Knight's long lance, while the horse and rider stay at their accepted size.

The comparison to review is
`output/sh2-hobilar/gui-icon-candidate-unit05e-idle-y035-e06-native-carry-full-canvas284-pad6-v2/full-spear-card-comparison.png`.
It places the Knight, previous half-length Hobilar, full spear squeezed into
the *current* UI height, and full spear using a taller UI portrait in the real
**34×82 logical card viewport**. The last two columns show why art alone is
insufficient: keeping the current 34×56 Hobilar UI size shrinks the horse;
the proposed 34×73 size preserves it. Red outline marks the old rally-button
location that would overlap the taller spear. The separate
`icon-contact-sheet.png` and `icon-actual-1x.png` show source and true-size
art beside the Knight and Ranger.

Raw render:
`output/sh2-hobilar/portrait-pose-unit05e-idle-y035-e06-native-carry-full-shield2-v1/`.
Finished review pair:
`output/sh2-hobilar/gui-icon-candidate-unit05e-idle-y035-e06-native-carry-full-canvas284-pad6-v2/`.
The builder uses a **133×284** transparent source canvas with 6 px body
padding. Raw alpha bounds moved from `(198,200,296,371)` to
`(198,153,296,371)`: the same 98 px width and bottom, with 47 px of new
spear above. The finished complete silhouette is **121×269** source pixels,
about **30.9×68.8** logical pixels. The previous portrait was 119 px wide;
the horse/rider thus retains almost exactly the same card scale. The 284 px
source canvas corresponds to **72.6** logical px at the native 34/133 scale,
leaving about 9.4 px within the 82 px viewport. Feet remain bottom aligned.

The native white pennant is tied on the approved opposite/rear wood edge at
lance-local `[7.329280, -3.042078, 200]`, scaled **0.65** and draped toward
gravity with all four root-edge vertices pinned. Root-edge endpoint errors
are below `3.9e-5` and final shaft-contact error below `9.7e-5` donor units.
The end-to-end cross is in the R-only team mask; at true size it is only a few
pixels but visible in the enlarged card proof. The neutral/team-mask alpha is
identical across normal, hover, and editor files. The red-team contact sheets
are simulated previews, not captured game screenshots.

**UI dependency before installing:** `ui-research/EuropeanBarracksCatalog.cs`
currently sets the Hobilar portrait to `34 × (220×34/133)` ≈ **34×56** inside
the 34×82 viewport. Change *only the Hobilar* portrait height to
`284×34/133` ≈ **72.6** logical px while retaining width 34 and bottom
alignment. The 19 px rally control currently sits at card-relative top 1;
the taller spear would overlap it. Move that Hobilar control into the empty
panel band above the card, approximately **card-relative top −22**, still
centered over the Hobilar slot. This layout work belongs to the UI owner and
is **not applied** by this art candidate. The automatically emitted editor
pair is also review-only: the compact 48×38 editor button may prefer the
previous shorter crop rather than the tall Barracks art. The selected-unit
portrait is a separate asset and is unchanged.

To recreate the raw render from the frozen v2 job, use
`scripts/run-hobilar-icon-angle-unit05e.ps1` with a fresh `-Name`,
`-PoseClip lc_idle_1 -Phase 0 -Yaw 35 -Elevation 6 -CameraDistance 850
-SpearMode native-carry -LanceLength 1 -FlagAnchorZ 200 -FlagScale 0.65
-ShieldMount native-offset2 -WaitForFree`. Then run
`scripts/build-hobilar-barracks-icon-candidate.py` against its
`neutral-color.png` and `team-mask.png` with `--canvas-height 284 --body-pad 6
--runtime-art` and a fresh output folder; run
`scripts/preview-hobilar-full-spear-card.py` for the UI comparison. The raw
neutral/mask SHA-256 pair is
`9CEDF45D4CB29E7095DEF7CE6C7429FF46140B677EE7CB25C46F04EAC1B98518` /
`B96B45CF9D65DD7029FB32EACD32E4A2EDEB41CA029329CC4C49B2CF80075215`;
the 133×284 Barracks neutral/mask pair is
`5E2965E9B40C70E79CBAC09373CFF79659923AB7AC24FBB8486A1423BEEDA083` /
`7EABE4CF666FDF07AB41676224A56DA414B5650C325326FDF1ED0BF0702B7971`.
Do not install until the author judges the full-spear view and the UI layout
change is ready.

## ART-HOB-009 — real lens-depth Hobilar Barracks portrait (2026-09-24)

**Issue `UNIT-05e`; status: perspective A/B art proof, no GUI installation.**
The author requested a wider field of view so the nearer horse head/forequarters
look larger and the farther rump recedes. The previous camera was
orthographic, so adjusting its distance or art padding could never create
that front-to-rear size change. The portrait renderer now has an optional
**real perspective** projection. It retains the author-selected yaw **+35°**,
elevation **6°**, native idle frame 0/12, full 1.0 spear at the approved
62° carry angle, native shield offset 2, and rear pennant attached at Z200
with scale 0.65. All trials inherit the same frozen source meshes/textures;
the world atlas and installed GUI are untouched.

Review both
`output/sh2-hobilar/gui-icon-perspective-review-unit05e-v1/perspective-comparison.png`
and
`output/sh2-hobilar/gui-icon-perspective-review-unit05e-v1/perspective-comparison-actual-1x.png`.
They show DE Knight, orthographic Hobilar and three perspective lenses at
source size, enlarged logical pixels, and a **true 34×82** Barracks card.
Each Hobilar uses a **133×296** source canvas, 6 px padding, the same
**121 px** complete-silhouette width, and the same bottom/foot baseline.
The art occupies about **31 logical px** in width and **69–72 logical px** in
height; the icon image itself is about **34×76** in the card. This equal-scale
comparison leaves lens depth as the material visual difference.

| Camera | Distance | 36 mm sensor lens | FOV, both axes | Raw alpha bounds | Source silhouette |
| --- | ---: | ---: | ---: | --- | --- |
| Orthographic baseline | 850 | none | none | `(198,153,296,371)` | 121×269 |
| Mild perspective | 1400 | 45.82 mm | 42.90° | `(191,141,293,376)` | 121×279 |
| Medium perspective | 1100 | 36.00 mm | 53.13° | `(189,137,293,377)` | 121×279 |
| **Provisional author-QA choice** | **850** | **27.82 mm** | **65.81°** | `(186,132,292,379)` | **121×282** |

The **65.81°** candidate is the first that makes the near horse head and
forequarters clearly larger and the far rump smaller at true card size,
without clipping the spear, pennant, horse or shield. It still needs the
author's visual judgment; this is not installed art. The other two lenses
remain available for comparison. The perspective lens was calculated using
the existing accepted orthographic target-plane span **1106.13** donor units:
with square pixels and 36 mm sensor width, `lens = 36 × target_distance /
1106.13`. Changing distance and lens together therefore matches target-plane
framing while changing only perspective depth. The raw manifests record the
actual Blender lens, both FOV angles, camera projection and source hashes.

Provisional **65.81°** raw 3D pair:
`output/sh2-hobilar/portrait-pose-unit05e-idle-y035-e06-persp-d850-full-shield2-v1/`.
Finished neutral/R-only team-mask, hover, and editor review pairs:
`output/sh2-hobilar/gui-icon-candidate-unit05e-idle-y035-e06-persp66-full-canvas296-pad6-v1/`.
The raw neutral/mask SHA-256 pair is
`184D2FEDF80EF55647F27BC282450C1903073E5E37533707E294984F1BA7CB6A` /
`94EA103CBC18A30E34825CFF1CD6FB8BF804D7A5ABCD1F079B91DC0E8E56782C`;
the finished Barracks neutral/mask pair is
`19CA7560F5BDD3919831CD1C36CB03BA62BCE9A3B362BE14C5CF2E4202471AB1` /
`8EFC57EEF362D2613966DD3AB9D4ED8CADD05661CC05A46EAD57C92605950C3D`.
Every normal/hover/editor pair passed the same-alpha and R-only-mask builder
checks. The pennant's two edge endpoints stay within `3.9e-5` donor units of
the shaft; the final four-pin drape contact error is below `9.7e-5`.

Reproduce a raw trial with `scripts/run-hobilar-icon-angle-unit05e.ps1`, a
fresh `-Name`, and `-PoseClip lc_idle_1 -Phase 0 -Yaw 35 -Elevation 6
-Projection perspective -CameraDistance 850 -SpearMode native-carry
-LanceLength 1 -FlagAnchorZ 200 -FlagScale 0.65 -ShieldMount native-offset2
-Threads 1 -Priority Idle -WaitForFree`; use distances 1100 and 1400 for
the alternate lenses. Feed each raw neutral/mask PNG pair into
`scripts/build-hobilar-barracks-icon-candidate.py` with
`--canvas-height 296 --body-pad 6 --runtime-art` and a fresh output folder;
run `scripts/preview-hobilar-perspective-icons.py` to recreate the sheets.
Before any candidate can appear in-game, the UI owner must set the *Hobilar*
portrait height to `296×34/133` ≈ **75.7 logical px** within the 34×82 card
and move the 19 px Hobilar rally control into the band above it (around
card-relative top **−22**). The compact editor and selected-unit portraits
remain separate QA decisions.

The author later selected the 75° lens from the wider comparison in
`ART-HOB-010`; the 65.81° choice above is a historical A/B result.

## ART-HOB-010 — wider-than-66° real lens comparison (2026-09-24)

**Issue `UNIT-05e`; status: author selected the 75° art from the 75°/80°/85°
offline comparison; its Barracks normal/hover neutral-mask pairs were installed
in 0.8.55 for in-game QA.** The author explicitly asked for a wider
field of view than the 65.81° proof in `ART-HOB-009`. The perspective-only camera-distance guard
now permits **600–1600** donor units while the orthographic 700–1000 range
stays unchanged. Three hidden, one-thread, Idle-priority Blender proofs use
the same actual Stronghold 2 idle rider/horse, full native carry spear, native
shield offset 2, Z200 rear-mounted 0.65-scale pennant and +35°/6° camera.
Only camera position and lens change. The game and world atlas were not run or
modified.

Review
`output/sh2-hobilar/gui-icon-perspective-wide-review-unit05e-v1/perspective-comparison.png`
and its `perspective-comparison-actual-1x.png`. Both compare the DE Knight,
orthographic baseline, 65.81° baseline, and the 75°/80°/85° views at native
source and **true 34×82** card size. Every new icon uses a **133×300** source
canvas, 6 px padding, **121 px** complete-silhouette width (about 31 logical
px), and the same foot baseline. This keeps the horse/rider at the previous
accepted card scale rather than shrinking the whole unit to fit the spear.

| Lens choice | Horizontal camera distance | Actual 36 mm-sensor lens | Actual square-frame FOV | Raw alpha bounds | Fitted silhouette |
| --- | ---: | ---: | ---: | --- | ---: |
| Earlier baseline | 850 | 27.8163 mm | 65.814° | `(186,132,292,379)` | 121×282 |
| **Author-selected 75°** | **716.82206** | **23.4581 mm** | **75.000°** | `(183,127,291,381)` | **121×285** |
| 80° comparison | 655.50846 | 21.4516 mm | 80.000° | `(181,124,291,382)` | 121×284 |
| 85° | 600.25996 | 19.6436 mm | 85.000° | `(179,121,290,383)` | 121×286 |

All four complete silhouettes and their pennants remain inside the 512 px
raw frame and the 133×300 icon source, with no nontransparent cropping.
At true card size all three create the requested larger near horse
head/forequarters and smaller far rump. The author chose **75°** after
reviewing the comparison; its full spear, rider, shield and legs remain
readable. The 80° and 85° images remain A/B references, with the 85° horse
head appearing increasingly large relative to its hindquarters.

Selected 75° raw neutral/mask:
`output/sh2-hobilar/portrait-pose-unit05e-idle-y035-e06-persp75-full-shield2-v1/`.
Its SHA-256 pair is
`4799BFA84FDDF6C20C186177CBD63133627A45558AD75148B0B7785FB20A760D` /
`5361593E8BB4FD972B7F2B2F14187EA71F409ECAFE068C881FA86F0289B649BF`.
The corresponding finished Barracks neutral/R-only team-mask, hover and
editor review files are in
`output/sh2-hobilar/gui-icon-candidate-unit05e-idle-y035-e06-persp75-full-canvas300-pad6-v1/`;
the Barracks neutral/mask SHA-256 pair is
`39E62DFF84EE75B76427242C6AE3F7AECD8AEEF5B2BBD3CC25C230B983BFA7AE` /
`D4C1F5EDF46335AF0D774FB181B89C5C4941513EED5C0DEE1345440C1C82C5E1`.
The chosen normal/hover team-preview icons are `hobilar-persp75-normal.png`
and `hobilar-persp75-hover.png` in that folder; the 80° and 85° comparison
candidate folders have parallel names ending `persp80-full-canvas300-pad6-v1`
and `persp85-full-canvas300-pad6-v1`.
All paired alpha and R-only-mask assertions passed. The lens does not alter
the geometry: the pennant's root-edge endpoint errors remain below `3.9e-5`
donor units and its four-pin baked shaft contact remains below `9.7e-5`.

To reproduce the selected 75° raw portrait, run
`scripts/run-hobilar-icon-angle-unit05e.ps1` with a fresh `-Name`,
`-PoseClip lc_idle_1 -Phase 0 -Yaw 35 -Elevation 6 -Projection perspective
-CameraDistance 716.82206 -SpearMode native-carry -LanceLength 1
-FlagAnchorZ 200 -FlagScale 0.65 -ShieldMount native-offset2 -Threads 1
-Priority Idle -WaitForFree`. Use distances 655.50846 and 600.25996 for
the other lens choices. Build each paired PNG with
`scripts/build-hobilar-barracks-icon-candidate.py --canvas-height 300
--body-pad 6 --runtime-art`, then run
`scripts/preview-hobilar-perspective-icons.py --wide` for the review sheets.
The installed Hobilar GUI portrait height is `300×34/133` ≈ **76.7 logical
px** in its 34×82 viewport. The 19 px rally button is right-aligned inside
Hobilar's arch: the selected icon's upper spear and pennant occupy the left
side, so the button clears their visible pixels without leaving the native
frame. The editor and selected-unit portraits require separate QA.
