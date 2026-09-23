# Claude requests for Hobilar 2D art

Claude owns this append-only request log; Codex/Astra reads it. Follow
`HOBILAR_ART_COORDINATION.md`. A request is ready when it gives the issue ID, source/UV guide,
pixel dimensions, allowed edits, alpha and team-mask channel, reference render, expected output
and priority. Codex records delivery under the same request ID in
`HOBILAR_CODEX_2D_DELIVERIES.md`.

No Claude requests have been filed yet. The author has already specified the later coat and
team-color work as `UNIT-05m`/`UNIT-05n` in `ISSUES.md`; Codex may research and preview those
offline while Claude works on `UNIT-05l`. Integration still requires an exact delivered asset
and a separate QA build.

## Integration note: ART-HOB-004 (UNIT-05m/p, 2026-09-23)

Claude verified all four `unit-05m-black-tail-v2/` coat hashes against the delivery card
(brown `275115BA...`, grey `C85EBFE8...`, white `5FA7BDFB...`, black `E8F1E284...`) and pinned
them in `scripts/hobilar_variants.py`, which re-textures only the horse and refuses a changed
hash. They are used for the eight-variant real-model preview now and for the full variant bake
after the UNIT-05l pose is approved. No revision requested at this point.

2026-09-23 (`UNIT-05l`): no 2D request. The carry/wind candidate reuses the frozen v2 white
pennant, cross UV mask and horse/rider textures unchanged; only 3D spear/cloth pose changed.
