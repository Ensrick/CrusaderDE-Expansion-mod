# Hobilar private sprite route

This is the route developed in the 0.8.5 candidate and installed with the complete v2 atlas on
`dev` by 0.8.7. The hidden horse audit applied the private sprite after Knight transformation;
normal-scale visual and motion QA by the user remain pending. See `HOBILAR_STATUS.md`.

This branch adds an optional Knight atlas to the existing `PrivateSpriteRuntime` hook. `Plugin.cs`
now constructs `new PrivateSpriteRuntime(Logger, IsRanger, IsHobilar)` and, only when a Hobilar atlas
directory exists, calls `Initialize(assetDirectory, hobilarAtlasDirectory)`. Invalid Hobilar art is
rejected while Ranger visuals remain available. `installed.json` records the installed v2 atlas.

`IsHobilar(int unitId)` looks up the live unit's **global ID** in the typed `sh2:hobilar` identity
store; it never classifies by the reusable native slot or by Knight carrier alone. The live-unit
route also checks that the carrier is `CHIMP_TYPE_KNIGHT` and the body file is `GM_BODY_KNIGHT` (44).
Ordinary Knights retain their native sprites. The optional atlas must contain the complete 1,568
normal plus 512 `x` `body_knight-N[x]` frames, `atlas.png`, `atlas_m.png`, and matching `atlas.json`;
partial art candidates are rejected at initialization.

The same hook has a separate `HobilarEditorGhostArmed` predicate for the editor placement preview.
`Plugin.cs` now wires it to the small Units-tab HUD's exact armed Hobilar key. Only an **unbound**,
actual pooled `GameMap` cursor renderer requested with body file 44 is eligible. When unarmed,
ordinary Knight ghosts and every other UI sprite keep native art. The existing Ranger predicate and
file-18 ghost route remain separate. After each native repaint, the hook discards prior cursor
ownership and captures that draw before applying either overlay; changing carrier or disarming
cannot restore a stale earlier preview. Clearing the map or disposing the runtime also releases
either ghost. The button and typed placement identity are staged in source, pending atlas and QA.

The hook calls native `SetBodySprite` first, preserving the game's renderer color, alpha, sort order and cutaway input, then substitutes a Hobilar-only sprite and `Unlit/TeamColour` material with its own mask. It never changes the global Knight atlas. For a typed Hobilar in native state 3, it selects `index-1` for requested ranges 481–576 and 1201–1296. State 1's overlap at 1200–1207 and attack states 106/107 at 576/1296 remain unchanged. The interpolation hook forces a repaint when the native state changes even if the requested image number does not, or when a reused native slot now has a different global unit ID.

Offline validation covers the entire remap ranges, the overlapping native states and same-image
state transitions. Earlier GuiOnly/Full builds and runtime tests passed, but those are **not** an
in-game validation of 0.8.5. Typed save identity, recruitment and editor wiring are now present in
source. The complete packed v2 atlas, headless frame trace of native state/image coherence and
the user's visible verdict are still pending. No Hobilar installation is recorded.
