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
