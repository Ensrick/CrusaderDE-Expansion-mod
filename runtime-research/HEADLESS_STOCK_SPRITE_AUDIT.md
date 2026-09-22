# Headless stock sprite initialization audit

## Cause and stock contract

Both fixtures used `MainViewModel.viewModelLoaded` plus UI singleton availability as their startup barrier, then immediately called `InitNewScene(MapEditor)`. Those properties establish UI readiness, not resource readiness.

The installed managed source shows:

1. `GameMap.Start` enters the Intro scene (except the separate pending-multiplayer branch).
2. `FatControler.Update` calls `MainViewModel.Intro_Sequence.Update()` only while `Show_IntroSequence` is true.
3. `IntroSequence.Update`, initial private stage−2, calls the original sound/customization/avatar initialization and `spriteLoader.instance.loadSprites()`, then advances its stage.
4. `spriteLoader.SpriteLoad` is a coroutine. It loads actual stock Resources sprites and mask textures, builds `gmSprites`, `gmAltSprites`, `gmMaterials` and `gmColors`, and finally sets public `spritesLoaded=true`.
5. The stock frontend explicitly waits on `spritesLoaded` before exposing its normal main menu.

Thus the fixture could hide the Intro before its first startup update. The original loader was never started. The run logs contain missing sprites across landscape, buildings and people, not merely a missing Archer frame. The early log has no `No Sprites for body_archer` failure from the original mapping pass, consistent with the coroutine not reaching that pass.

`GetGMMaterial` explicitly returns white (with native transparency) plus `defaultMaterial` when its `gmMaterials[file]` entry is null. `SetBodySprite` still calls it even if `GetGMSprite` returned null. That exactly explains the all-white palette reference. The private Ranger hook subsequently supplies its own texture, which hid the missing stock-art prerequisite in earlier headless tests.

This is a headless fixture startup omission, not evidence that the installed game's stock palette is white or that resource colors must be injected. Ordinary death rendering also required an independent camera-position fix; the absent stock atlas and the distant ordinary unit were separate possible blockers.

## Minimal correction

`HeadlessEditorTest.cs` defines shared `HeadlessStockSpriteReadiness`. Both editor and recruitment fixtures call it before changing scenes. It leaves the normal Intro startup intact and waits at most45seconds, logging `RANGER_STOCK_SPRITES_WAIT` every5seconds. It does not call the loader twice, edit Intro flags, set colors, replace resources, or change user settings.

After `spritesLoaded`, it requires:

- Genuine native `body_archer-0` and zero-based death frame1368, each with a real texture.
- The original `Unlit/TeamColour` material and its loaded `_TeamMask`.
- Two distinct colors returned by the installed stock material API for offsets1 and2.

`RANGER_STOCK_SPRITES_READY` records the actual sprite names, shader, RGBA values and elapsed time. The visual agent separately strengthened every ordinary audit case to require a real stock sprite and texture, and retained the distinct eight-owner palette check. Neither side can now pass solely by comparing two null/white fallbacks.

Build verification:0warnings/0errors. Runtime acceptance awaits the parent-controlled silent editor and gameplay runs; this subagent did not install or launch the game.

## Primary local evidence

- `vendor/runtime-research/Serpens66/_inspect/AssemblyCSharp/GameMap.cs` aroundline478.
- `.../FatControler.cs` aroundline484.
- `.../CrusaderDE/IntroSequence.cs` aroundline446.
- `output/team-color-audit/spriteLoader.cs.txt`, methods`SpriteLoad`, `addGMFile`, `GetGMMaterial`.
- `output/team-color-audit/SpriteMapping.cs.txt`, method`SetBodySprite`.
- `output/headless-tests/20260921-012114-result.json`: strict palette failure before the editor-combat substage.

## Parent-controlled runtime verification

Run `20260921-012820` verified the missing startup barrier as the cause. Its log records normal Intro progress0→13, then `RANGER_STOCK_SPRITES_READY` after5.72seconds with actual `body_archer-0`/`body_archer-1368`, `Unlit/TeamColour`, and the stock red/blue RGBA values. The strict editor sprite audit then passed96Ranger+96ordinary frame/alternate/cutaway cases and144native-palette/transparency cases with **8distinct native RGB colors**. Both building orders, native ordinary registry, custom deletion and editor map save/reload also passed.

That run's overall result remained false for a separate fresh-editor regression setup condition: its earlier editor map reload had already set the managed gameplay-session flag, and creating another editor map did not clear that flag. The sound regression helper correctly refused to count such a session as `CanInteract=false`. The correct point for that test is before the first editor save/reload, not a forced flag reset. This does not invalidate the independently recorded stock-resource/palette pass.

The corrected pre-save arrangement subsequently passed its actual fresh-editor sound regression in run`20260921-013223`: stock assets loaded normally in5.88seconds, the original sprite/palette checks passed, and the combat helper produced15verified Ranger steel-clash records while `CanInteract=false` and `CanEdit=true`. Its original unit identities/HP were retained before resuming the normal editor save/reload checks.

Final run result: `output/headless-tests/20260921-013223-result.json` is `pass=true`, scope`editor-integration-combat`. The complete chain passed, including96Ranger+96ordinary real-stock sprite cases,144palette cases with8distinct owner colors, fresh-editor combat, native ordinary registry, both building placement orders, custom deletion, and exact editor map save/reload identities.
